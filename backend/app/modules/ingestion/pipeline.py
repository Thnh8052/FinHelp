import asyncio
from difflib import SequenceMatcher
import socket
import time
import unicodedata
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from qdrant_client import AsyncQdrantClient
from qdrant_client.http import models

from app.core.config import settings
from app.core.error_codes import Code
from app.core.exceptions import DomainException, IngestionError
from app.core.logging import logger
from app.infrastructure.database import collections
from app.infrastructure.database.qdrant import QdrantManager, delete_document_vectors
from app.modules.ingestion.chunk_repo import ChunkRepository
from app.modules.documents.document_repo import DocumentRepository
from app.modules.ingestion.ingestion_job_repo import IngestionJobRepository
from app.modules.ingestion.chunker import FinancialChunkerService
from app.modules.ingestion.catalog import needs_vlm, read_catalog, read_catalog_vlm, years_covered, years_printed
from app.modules.ingestion.doc_header import company_candidates, extract_document_header
from app.modules.ingestion.fair_slots import FairSlots
from app.modules.ingestion.hidden_text import MIN_LETTERS as HIDDEN_MIN_LETTERS, hidden_pages_safely, letters
from app.modules.ingestion.image_regions import read_regions_if_enabled
from app.modules.ingestion.page_quality import rescue_if_enabled, start_early_ocr
from app.modules.ingestion.parse_check import check_safely
from app.modules.ingestion.parser import DoclingSession, PDFParserService
from app.modules.query_router.input_policy import instruction_like
from app.modules.retrieval.embeddings import DenseEmbeddingService
from app.modules.retrieval.gpu import run_on_gpu
from app.modules.retrieval.reranker import QwenRerankerService
from app.modules.retrieval.warmup import warm_models

UPSERT_BATCH = 64
REMOTE_PARALLEL_FILES = 2  # the remote worker runs one Docling process per GPU (Kaggle T4 x2); it queues anything beyond its GPUs
WORKER_ID = socket.gethostname()
ACTIVE_JOBS = {"status": {"$in": ["pending", "processing"]}}
MAX_SPAN_COMPARISONS = 20_000  # approximate comparisons of hidden text per document (about 3 s); past it only exact matches are looked for


def flag_instruction_like(chunks) -> None:
    """Adds "suspicious_instruction" to the chunks that address an assistant, next to the flags they already carry (a page read by OCR is "ocr")."""
    for chunk in chunks:
        if instruction_like(chunk.content):
            chunk.flags = [*chunk.flags, "suspicious_instruction"]


def _norm_alnum(text: str) -> str:
    """NFKC, strip invisible format chars (soft hyphens, zero-width chars), lowercase, keep letters and digits."""
    return "".join(ch for ch in unicodedata.normalize("NFKC", text).lower() if ch.isalnum())


def _digits(text: str) -> str:
    return "".join(ch for ch in text if ch.isdigit())


def _span_in_chunk(span: str, content: str, budget: Optional[List[int]] = None) -> bool:
    """Whether normalized alphanumeric `span` appears in `content`. Exact match handles soft hyphens, ligatures, punctuation,
    markdown formatting and spacing; for longer spans (>= 12 chars), also tolerates a 1-2 char parser mismatch when digits match.
    `budget` holds the approximate comparisons left."""
    if span in content:
        return True
    n = len(span)
    if n < 12 or len(content) < n - 2:
        return False
    probe_len = 6
    probes = (
        (0, span[:probe_len]),
        ((n - probe_len) // 2, span[(n - probe_len) // 2:(n - probe_len) // 2 + probe_len]),
        (n - probe_len, span[-probe_len:]),
    )
    span_digits = _digits(span)
    checked = set()
    for offset, probe in probes:
        start = 0
        while True:
            pos = content.find(probe, start)
            if pos < 0:
                break
            start = pos + 1
            aligned = max(0, pos - offset)
            if aligned in checked:
                continue
            checked.add(aligned)
            for delta in (0, -1, 1):
                w0 = max(0, aligned + delta)
                w1 = min(len(content), w0 + n)
                win = content[w0:w1]
                if span_digits and span_digits not in _digits(win):
                    continue
                if budget is not None:
                    if budget[0] <= 0:
                        return False
                    budget[0] -= 1
                matcher = SequenceMatcher(None, span, win)
                if matcher.quick_ratio() >= 0.90 and matcher.ratio() >= 0.90:  # quick_ratio is never below ratio
                    return True
    return False


def flag_hidden_text(chunks, hidden: Dict[int, List[str]]) -> None:
    """Adds "hidden_text" to the chunks of a page with hidden text (hidden_text.py) that hold some of it: the hidden spans of 4 letters or more found in the
    chunk must make 10 letters together; case, whitespace, soft hyphens, punctuation and single-character parser differences do not lose the flag."""
    normalized = {page: {n for n in map(_norm_alnum, spans) if len(n) >= 4} for page, spans in hidden.items()}
    budget = [MAX_SPAN_COMPARISONS]
    for chunk in chunks:
        page_spans = hidden.get(chunk.page)
        if not page_spans or "hidden_text" in chunk.flags:
            continue
        content = _norm_alnum(chunk.content)
        exact = {s for s in normalized[chunk.page] if s in content}  # the fast look first: it settles nearly every chunk that holds hidden text
        letters_found = sum(map(len, exact))
        for span in sorted(normalized[chunk.page] - exact):
            if letters_found >= HIDDEN_MIN_LETTERS:
                break
            letters_found += len(span) if _span_in_chunk(span, content, budget) else 0
        if letters_found >= HIDDEN_MIN_LETTERS:
            chunk.flags = [*chunk.flags, "hidden_text"]


@dataclass
class _Job:
    pipeline: "IngestionPipeline"
    job_id: str
    document_id: str
    notebook_id: str
    pdf_path: Path
    queued: float = field(default_factory=time.perf_counter)
    pages: List[Dict[str, Any]] = field(default_factory=list)
    engine: str = ""
    chunks: list = field(default_factory=list)
    catalog: Optional[asyncio.Task] = None
    early_ocr: Optional[asyncio.Future] = None  # scanned pages read by OCR while Docling parses (page_quality.start_early_ocr)
    hidden_text: Optional[asyncio.Future] = None  # {page: hidden texts}, looked for while Docling parses (hidden_text.py); awaited before the chunks are flagged
    timings: Dict[str, float] = field(default_factory=dict)  # seconds per stage, stored on the job record
    issues: Dict[str, List[int]] = field(default_factory=dict)  # pages for the user to check (parse_check.py), saved on the document


# One worker drains the uploads in batches (Docling and the embedding model share one small GPU):
# phase 1 parses every queued file with ONE Docling worker (models loaded once; files uploaded meanwhile join the batch) while the
# catalog of each parsed file is read through the API; phase 2 ends Docling and embeds the batch with BGE-M3 loaded once.
_QUEUE: Optional[asyncio.Queue] = None
_WORKER: Optional[asyncio.Task] = None


async def _drain() -> None:
    while _QUEUE is not None and not _QUEUE.empty():
        batch: List[_Job] = []
        session = DoclingSession(settings.ARTIFACTS_STORAGE_DIR / "docling_session.log") if settings.PARSER_ENGINE == "docling" else None
        if session is not None:  # Docling needs the whole card: the resident models go (they reload once in phase 2)
            DenseEmbeddingService.unload()
            QwenRerankerService.unload()
        try:
            while not _QUEUE.empty():
                job = _QUEUE.get_nowait()
                if await job.pipeline._prepare(job, session):
                    batch.append(job)
        finally:
            if session is not None:
                await asyncio.to_thread(session.close)
        for job in batch:
            await job.pipeline._index(job)
        logger.info(f"Ingestion batch of {len(batch)} file(s) done.")
    await warm_models()  # the next question should not pay the model load


# With a remote GPU no local model needs the card, so batching buys nothing: each file goes parse -> index on its own and can be
# asked about as soon as it is done, whatever the other files are doing.
_REMOTE_SLOTS = FairSlots(REMOTE_PARALLEL_FILES)  # handed out in turn between notebooks (O1-b, 26/11): one chat's 13 files no longer hold up another's
_REMOTE_TASKS: set = set()  # asyncio only keeps weak references to running tasks


async def _ingest_remote(job: _Job) -> None:
    if await job.pipeline._prepare(job, None):
        await job.pipeline._index(job)


class IngestionPipeline:
    """End-to-end ingestion: parse (Docling + postprocess) -> chunk (st1024) -> BGE-M3 embeddings -> MongoDB + Qdrant, in batches
    (see _drain), with the seconds of every stage on the job record."""

    @staticmethod
    async def fail_interrupted(db: AsyncIOMotorDatabase) -> int:
        """Ingestion runs inside the API process, so a restart kills it mid-way. Mark such documents/jobs failed at
        startup instead of leaving them 'processing' forever (the UI would poll them for ever)."""
        failed = await IngestionPipeline._fail_jobs(
            db, ACTIVE_JOBS, "Interrupted by a server restart.",
            Code.INGESTION_INTERRUPTED,
        )
        return failed + await IngestionPipeline._fail_without_job(db, ACTIVE_JOBS, Code.INGESTION_INTERRUPTED)

    @staticmethod
    async def fail_stalled(db: AsyncIOMotorDatabase) -> int:
        """Fail the jobs that stopped moving: a document that can neither finish nor be deleted would lock its notebook for ever."""
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=settings.INGESTION_STALL_SECONDS)
        # a file waiting its turn does not move: it is only stalled when nothing else moved either (the queue itself is stuck)
        moving = await db[collections.INGESTION_JOBS_COLLECTION].find_one({"status": {"$ne": "pending"}, "updated_at": {"$gte": cutoff}})
        stuck = {"status": "processing"} if moving else ACTIVE_JOBS
        failed = await IngestionPipeline._fail_jobs(
            db, {**stuck, "updated_at": {"$lt": cutoff}}, "No progress within INGESTION_STALL_SECONDS.",
            Code.INGESTION_STALLED,
        )
        return failed + await IngestionPipeline._fail_without_job(db, {**ACTIVE_JOBS, "updated_at": {"$lt": cutoff}}, Code.INGESTION_STALLED)

    @staticmethod
    async def _fail_without_job(db: AsyncIOMotorDatabase, query: Dict[str, Any], message: str) -> int:
        """Fail the documents still "in progress" that no job works on (the server stopped between the two records, or the job ended first): nothing else
        would ever free them."""
        waiting = [d["document_id"] async for d in db[collections.DOCUMENTS_COLLECTION].find(query, {"document_id": 1})]
        if not waiting:
            return 0
        at_work = {j["document_id"] async for j in db[collections.INGESTION_JOBS_COLLECTION].find({**ACTIVE_JOBS, "document_id": {"$in": waiting}}, {"document_id": 1})}
        lost = [d for d in waiting if d not in at_work]
        if lost:
            await db[collections.DOCUMENTS_COLLECTION].update_many(
                {**ACTIVE_JOBS, "document_id": {"$in": lost}},  # still in progress: it may have become ready meanwhile
                {"$set": {"status": "failed", "file_hash": None, "error_message": message, "updated_at": datetime.now(timezone.utc)}},
            )
        return len(lost)

    @staticmethod
    async def _fail_jobs(db: AsyncIOMotorDatabase, query: Dict[str, Any], error_log: str, message: str) -> int:
        jobs = db[collections.INGESTION_JOBS_COLLECTION]
        stuck = [j["document_id"] async for j in jobs.find(query, {"document_id": 1})]
        if stuck:
            now = datetime.now(timezone.utc)
            await jobs.update_many({"document_id": {"$in": stuck}}, {"$set": {"status": "failed", "error_log": error_log, "finished_at": now, "updated_at": now}})
            await db[collections.DOCUMENTS_COLLECTION].update_many(
                {"document_id": {"$in": stuck}},
                {"$set": {"status": "failed", "file_hash": None, "error_message": message, "updated_at": now}},
            )
        return len(stuck)

    def __init__(self, db: AsyncIOMotorDatabase, qdrant: AsyncQdrantClient):
        self.db = db
        self.qdrant = qdrant
        self.doc_repo = DocumentRepository(db)
        self.chunk_repo = ChunkRepository(db)
        self.job_repo = IngestionJobRepository(db)
        self.dense_service = DenseEmbeddingService()

    async def run(self, job_id: str, document_id: str, notebook_id: str, pdf_path: Path) -> None:
        """Start the document (remote GPU: on its own, see _ingest_remote; local GPU: queued for the batch worker, see _drain) and return."""
        global _QUEUE, _WORKER
        job = _Job(self, job_id, document_id, notebook_id, pdf_path)
        if settings.REMOTE_GPU_URL:
            task = asyncio.create_task(_ingest_remote(job))
            _REMOTE_TASKS.add(task)
            task.add_done_callback(_REMOTE_TASKS.discard)
            return
        if _QUEUE is None:
            _QUEUE = asyncio.Queue()
        await _QUEUE.put(job)
        if _WORKER is None or _WORKER.done():
            _WORKER = asyncio.create_task(_drain())

    async def _fail(self, job: _Job, exc: Exception) -> None:
        logger.error(f"Ingestion job {job.job_id} failed: {exc!r}", exc_info=True)
        for task in (job.catalog, job.early_ocr, job.hidden_text):
            if task is not None and not task.done():
                task.cancel()
        await self._cleanup(job.document_id)
        await self.job_repo.fail(job.job_id, repr(exc)[:1000])
        reason = exc.code if isinstance(exc, DomainException) else Code.INGESTION_UNEXPECTED
        # file_hash goes back to null so that the same file can be uploaded again (unique index on notebook + hash)
        await self.doc_repo.update_one(
            {"document_id": job.document_id},
            {"status": "failed", "file_hash": None, "error_message": reason[:500], "updated_at": datetime.now(timezone.utc)},
        )

    async def _parse(self, job: _Job, session: Optional[DoclingSession], info: Dict[str, Any]):
        """Remote GPU: the slot covers the Docling call only, so the next file parses while this one is chunked, embedded and saved."""
        if not settings.REMOTE_GPU_URL:
            return await PDFParserService.extract_pages(job.pdf_path, job.document_id, session, info)
        t0 = time.perf_counter()
        async with _REMOTE_SLOTS.slot(job.notebook_id):
            info["slot_wait_s"] = round(time.perf_counter() - t0, 2)
            await self._start(job)
            return await PDFParserService.extract_pages(job.pdf_path, job.document_id, session, info)

    async def _start(self, job: _Job) -> None:
        await self.doc_repo.update_status(job.document_id, "processing")
        await self.job_repo.start(job.job_id, WORKER_ID)

    async def _prepare(self, job: _Job, session: Optional[DoclingSession]) -> bool:
        """Phase 1: parse (the batch's Docling worker), start the catalog call, chunk. False when the document failed."""
        try:
            job.timings["queue_wait"] = round(time.perf_counter() - job.queued, 2)
            if not settings.REMOTE_GPU_URL:  # remote: once the file has a parse slot (see _parse), it stays "pending" while it waits
                await self._start(job)
            # 0. Fail in seconds, not after minutes of parsing, if the vector store is unreachable or lacks the collection.
            if not await self.qdrant.collection_exists(settings.QDRANT_COLLECTION_NAME):
                await QdrantManager.ensure_collection()
                if not await self.qdrant.collection_exists(settings.QDRANT_COLLECTION_NAME):
                    raise IngestionError(Code.SYSTEM_NOT_READY)
            # 1. Parsing; the scanned pages (known from the PDF alone) are read by OCR meanwhile (owner 22/11)
            job.early_ocr = start_early_ocr(job.pdf_path)
            if settings.HIDDEN_TEXT_CHECK_ENABLED:  # text a reader cannot see, from the PDF alone: runs in a thread meanwhile, flags the chunks in _index
                job.hidden_text = asyncio.ensure_future(hidden_pages_safely(job.pdf_path, job.timings))
            await self.job_repo.update_progress(job.job_id, "docling", 20)
            t0, info = time.perf_counter(), {}
            job.pages, job.engine = await self._parse(job, session, info)
            job.timings["parse"] = round(time.perf_counter() - t0, 2)  # remote: includes docling_slot_wait_s
            job.timings.update({f"docling_{k}": v for k, v in info.items()})  # start_s (model load, first file only), convert_s, postprocess_s
            # 1a. OCR fallback (page_quality.py): the pages Docling read badly are read again by the OCR backend (Chandra), those pages only
            t0 = time.perf_counter()
            job.pages = await rescue_if_enabled(job.pdf_path, job.pages, job.timings, job.early_ocr)
            if "ocr_bad_pages" in job.timings:
                job.timings["ocr"] = round(time.perf_counter() - t0, 2)
            # 1a'. Images pasted on a page with a text layer outside every Docling picture box (a table pasted as a picture) are read by the vision model
            # (image_regions.py, owner 25/11: the one model reader kept), behind its own switch
            t0 = time.perf_counter()
            job.pages = await read_regions_if_enabled(job.pdf_path, job.pages, job.timings)
            if "regions_chosen" in job.timings:
                job.timings["regions"] = round(time.perf_counter() - t0, 2)
            # 1a''. What the OCR step could not repair, and the pictures no step read, are listed for the user (parse_check.py); the chunks of those pages are flagged
            job.pages, job.issues = await check_safely(job.pdf_path, job.pages, job.timings)
            # 1b. Catalog: the API call runs while the next file parses
            job.catalog = asyncio.create_task(self._catalog(job))
            # 2. Chunking (CPU-bound: tokenizer)
            await self.job_repo.update_progress(job.job_id, "chunking", 40)
            t0 = time.perf_counter()
            job.chunks = await asyncio.to_thread(FinancialChunkerService.chunk_document, job.notebook_id, job.document_id, job.pages)
            job.timings["chunk"] = round(time.perf_counter() - t0, 2)
            if not job.chunks:
                raise IngestionError(Code.NO_TEXT_EXTRACTED)
            return True
        except Exception as exc:
            await self._fail(job, exc)
            return False

    async def _catalog(self, job: _Job) -> None:
        """Catalog line (company, aliases, document type, period, years with figures), read from the text: the multi-document
        planner, the routing and the period rules tell documents apart by it. CATALOG_BACKEND first (catalog.py); when it is missing
        or its name / period is unverified, the image fallback; without either the rule header (SEC covers). Best effort: a document
        whose catalog cannot be read still works (the catalog form asks the user)."""
        t0 = time.perf_counter()
        pages = job.pages
        try:
            header = await read_catalog(pages)
            if needs_vlm(header):
                vlm = await read_catalog_vlm(job.pdf_path, pages)
                if vlm is not None and (header is None or len(vlm["catalog_unverified"]) < len(header["catalog_unverified"])
                                        or (not header.get("company_name") and vlm.get("company_name"))):
                    header = vlm
            if header is None:
                header = {k: v for k, v in (await asyncio.to_thread(extract_document_header, pages)).items() if k != "header"}
                header.update(years_covered=years_covered({int(p["page_number"]): p.get("text") or "" for p in pages}, header.get("period_end") or ""),
                              catalog_source="rule")
            header["name_candidates"] = await asyncio.to_thread(company_candidates, pages)  # the choices of the catalog form
            header["years_printed"] = years_printed({int(p["page_number"]): p.get("text") or "" for p in pages})  # the period rule's years
            await self.doc_repo.update_one({"document_id": job.document_id}, {f"metadata.{k}": v for k, v in header.items()})
        except Exception as exc:
            logger.warning(f"Document catalog not extracted for {job.document_id}: {type(exc).__name__}: {str(exc)[:120]}")
        job.timings["catalog"] = round(time.perf_counter() - t0, 2)

    async def _given_up(self, job: _Job) -> bool:
        """Whether the job was failed (fail_stalled) or its document deleted while it was working: what it would write now, nobody would ever remove."""
        record = await self.job_repo.get_by_id(job.job_id)
        if record is not None and record.status != "failed":
            return False
        logger.warning(f"Ingestion job {job.job_id} was given up meanwhile: its result is dropped")
        return True

    async def _index(self, job: _Job) -> None:
        """Phase 2: embeddings (BGE-M3 loaded once for the batch), MongoDB + Qdrant, completion."""
        try:
            chunks, document_id, job_id = job.chunks, job.document_id, job.job_id
            t0 = time.perf_counter()
            if job.catalog is not None:
                await job.catalog
            job.timings["catalog_wait"] = round(time.perf_counter() - t0, 2)
            # 3. Embeddings (all before any write, so a failure leaves nothing half-indexed)
            await self.job_repo.update_progress(job_id, "embedding", 60)
            if not settings.REMOTE_GPU_URL and DenseEmbeddingService._model is None:
                t0 = time.perf_counter()
                await run_on_gpu("embedder", DenseEmbeddingService._get_model)
                job.timings["embed_load"] = round(time.perf_counter() - t0, 2)
            t0 = time.perf_counter()
            vectors, sparse = await self.dense_service.embed_documents_with_sparse([c.content for c in chunks])
            job.timings["embed"] = round(time.perf_counter() - t0, 2)
            for chunk, weights in zip(chunks, sparse):
                chunk.sparse_weights = weights
            flag_instruction_like(chunks)  # indirect prompt injection: kept as content, flagged for the trace and the answer prompt
            if job.hidden_text is not None:
                await asyncio.to_thread(flag_hidden_text, chunks, await job.hidden_text)  # text the page does not show: kept, flagged the same way
            if await self._given_up(job):
                return
            # 4. Persist: MongoDB is the source of truth for text, Qdrant only holds vectors + filters
            t0 = time.perf_counter()
            await self.chunk_repo.save_chunks(chunks)
            await self.job_repo.update_progress(job_id, "indexing", 85)
            points = [
                models.PointStruct(
                    id=str(uuid.uuid5(uuid.NAMESPACE_DNS, c.chunk_id)),
                    vector=vec,
                    payload={
                        "chunk_id": c.chunk_id,
                        "notebook_id": c.notebook_id,
                        "document_id": c.document_id,
                        "page": c.page,
                        "chunk_type": c.chunk_type,
                        "text_type": c.text_type,
                    },
                )
                for c, vec in zip(chunks, vectors)
            ]
            for start in range(0, len(points), UPSERT_BATCH):
                await self.qdrant.upsert(
                    collection_name=settings.QDRANT_COLLECTION_NAME, points=points[start:start + UPSERT_BATCH], wait=True
                )
            job.timings["persist"] = round(time.perf_counter() - t0, 2)
            job.timings["total"] = round(time.perf_counter() - job.queued, 2)
            if await self._given_up(job):
                await self._cleanup(document_id)
                return
            # 5. Complete (the document last: `ready` is what unlocks the chat)
            await self.job_repo.finish(job_id, len(chunks), job.timings)
            await self.doc_repo.update_one(
                {"document_id": document_id},
                {"page_count": len(job.pages), "parsing_engine": job.engine, "parse_issues": job.issues, "status": "ready", "updated_at": datetime.now(timezone.utc)},
            )
            logger.info(f"Ingestion job {job_id}: {len(job.pages)} pages, {len(chunks)} chunks, engine={job.engine}, timings={job.timings}")
        except Exception as exc:
            await self._fail(job, exc)

    async def _cleanup(self, document_id: str) -> None:
        """Remove the chunks and vectors a failed run already wrote, so a failed document holds no searchable data (a new upload
        of the same file gets a new document id)."""
        try:
            await self.chunk_repo.delete_by_document(document_id)
            await delete_document_vectors(self.qdrant, document_id)
        except Exception as exc:
            logger.warning(f"Cleanup after failed ingestion of {document_id} was incomplete: {exc}")
