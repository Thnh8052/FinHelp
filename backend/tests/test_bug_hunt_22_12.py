"""The backend bugs found on 22/12/2026 outside the answer pipeline (emails, storage, limits, lists, ingestion). No database, no network, no model."""
import asyncio
import io
import time
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.core.config import settings
from app.infrastructure.database.mongodb import get_database
from app.infrastructure.database.qdrant import get_qdrant_client
from app.infrastructure.storage.local_fs import StorageService
from app.modules.auth import auth as auth_api
from app.modules.documents import documents as documents_api
from app.modules.documents.document import DocumentRecord
from app.modules.ingestion import pipeline as pipeline_module
from app.modules.ingestion import recatalog
from app.modules.ingestion.catalog import fiscal_label, interim_quarter
from app.modules.ingestion.chunk import ChunkDocument
from app.modules.ingestion.ingestion_job import IngestionJobRecord
from app.modules.ingestion.pipeline import IngestionPipeline, _Job, flag_hidden_text
from app.modules.notebooks import purge
from app.modules.notebooks.notebook import NotebookRecord
from app.modules.notebooks.notebook_repo import NotebookRepository
from app.services.email_service import EmailService
from app.shared import deps
from app.shared.deps import get_current_user, get_optional_user_id
from app.shared.rate_limit import client_ip


# ---------------------------------------------------------------- A1, A7: emails
@pytest.fixture
def mails(monkeypatch):
    sent = []
    service = EmailService()
    monkeypatch.setattr(service, "send_email", lambda to, subject, html, text=None: sent.append(types.SimpleNamespace(to=to, html=html, text=text)) or True)
    return service, sent


EVIL = '<a href="https://evil.example/login">Bấm để nhận quà</a>'


@pytest.mark.parametrize("broken_template", [False, True])
def test_a_name_never_becomes_markup_in_an_email(mails, monkeypatch, broken_template):
    service, sent = mails
    if broken_template:
        monkeypatch.setattr(service, "_render_template", lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError()))
    service.send_account_confirmation("a@b.co", "victim", full_name=EVIL)
    service.send_password_changed_notification("a@b.co", full_name=EVIL)
    assert len(sent) == 2 and not any("evil.example" in m.html or "evil.example" in m.text for m in sent)  # the link would be made by the mail program too
    service.send_account_confirmation("a@b.co", "thanh", full_name="Vũ <b>Thành</b> & Co")
    assert "<b>Thành" not in sent[2].html and "Vũ &lt;b&gt;Thành&lt;/b&gt; &amp; Co" in sent[2].html
    service.send_account_confirmation("a@b.co", "jk", full_name="J.K. Rowling")
    assert "J.K. Rowling" in sent[3].html  # an ordinary name with dots stays


def test_the_links_of_an_email_open_the_right_page(mails):
    service, sent = mails
    service.send_password_reset_otp("an+test@b.co", "123456")
    service.send_account_confirmation("an+test@b.co", "an")
    assert "/reset-password?email=an%2Btest@b.co" in sent[0].html and "/login?email=an%2Btest@b.co" in sent[1].html and "email=an%2Btest@b.co" in sent[1].text
    service.send_password_changed_notification("a@b.co", full_name="An")
    assert "None" not in sent[2].text and "/reset-password" in sent[2].text


# ---------------------------------------------------------------- A8: the address behind a proxy
def test_an_address_the_visitor_wrote_does_not_count(monkeypatch):
    def seen(forwarded, host="127.0.0.1"):
        return client_ip(types.SimpleNamespace(client=types.SimpleNamespace(host=host), headers={"x-forwarded-for": forwarded}))

    monkeypatch.setattr(settings, "TRUSTED_PROXY_IPS", ["127.0.0.1", "10.0.0.1"])
    assert seen("1.2.3.4, 203.0.113.9") == "203.0.113.9"  # a proxy adds the address it saw at the end; what is before it came from the visitor
    assert seen("1.2.3.4, 203.0.113.9, 10.0.0.1") == "203.0.113.9"  # two proxies of ours
    assert seen("203.0.113.9") == "203.0.113.9"
    assert seen("1.2.3.4, nonsense") == "127.0.0.1"
    assert seen("10.0.0.1, 127.0.0.1") == "127.0.0.1"  # only our own proxies: nobody else to name


# ---------------------------------------------------------------- A4: guessing the current password
def test_guessing_the_current_password_stops_after_ten_tries(monkeypatch):
    class Users:
        def __init__(self, db):
            pass

        async def update_password(self, *a):
            return True

    monkeypatch.setattr(auth_api, "UserRepository", Users)
    monkeypatch.setattr(auth_api, "verify_password", lambda typed, stored: typed == "right-password")
    monkeypatch.setattr(auth_api, "get_password_hash", lambda p: "h")
    monkeypatch.setattr(auth_api, "email_service", types.SimpleNamespace(send_password_changed_notification=lambda **k: True))
    app = FastAPI()
    app.include_router(auth_api.router)
    app.dependency_overrides[get_database] = lambda: None
    app.dependency_overrides[get_current_user] = lambda: types.SimpleNamespace(user_id="usr_1", email="a@b.co", username="a", full_name="", hashed_password="h", token_version=0)
    client = TestClient(app)

    def change(old):
        return client.post("/auth/change-password", json={"old_password": old, "new_password": "another-password"}).status_code

    assert [change("wrong") for _ in range(9)] == [400] * 9
    assert change("right-password") == 200  # the right one clears the count
    assert [change("wrong") for _ in range(11)] == [400] * 10 + [429]
    assert change("right-password") == 429  # also for the right one, else the limit would tell which one it is


# ---------------------------------------------------------------- A5: a member with many chats
async def test_every_chat_of_a_member_is_listed():
    asked = {}

    class Cursor:
        def skip(self, n):
            return self

        def limit(self, n):
            asked["limit"] = n
            return self

        def sort(self, by):
            return self

        async def __aiter__(self):
            for i in range(150):
                yield {"notebook_id": f"nb_{i}", "owner_id": "alice", "title": ""}

    db = {"notebooks": types.SimpleNamespace(find=lambda q: Cursor())}
    assert len(await NotebookRepository(db).get_by_owner("alice")) == 150 and asked["limit"] == 0  # 0: no limit


# ---------------------------------------------------------------- A2, A6, I7: files
class R2:
    def __init__(self, objects=(), broken=False):
        self.objects, self.broken = set(objects), broken

    def upload_file(self, Key, **kw):
        self.objects.add(Key)

    def download_file(self, Key, Filename, **kw):
        if Key not in self.objects:
            raise FileNotFoundError(Key)
        Path(Filename).write_bytes(b"%PDF from r2")

    def delete_object(self, Key, **kw):
        if self.broken:
            raise ConnectionError("r2 down")
        self.objects.discard(Key)

    def get_paginator(self, _):
        return types.SimpleNamespace(paginate=lambda **kw: [])


@pytest.fixture
def storage(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "PDF_STORAGE_DIR", tmp_path / "pdfs")
    monkeypatch.setattr(settings, "ARTIFACTS_STORAGE_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(settings, "STORAGE_LOCAL_DIR", tmp_path)
    service = StorageService()
    service.backend, service._s3_client = "r2", R2()
    return service


@pytest.fixture
def uploads(storage, monkeypatch):
    """The upload route over fakes: `docs` is what the notebook holds; `race` makes the unique index refuse the record."""
    state = types.SimpleNamespace(docs=[], race=False, storage=storage, role="user")

    class Notebooks:
        def __init__(self, db):
            pass

        async def get_by_id(self, _id):
            return NotebookRecord(notebook_id="nb", owner_id="alice")

        async def touch(self, _id):
            return True

    class Documents:
        def __init__(self, db):
            pass

        async def get_by_notebook(self, _id):
            return list(state.docs)

        async def save_document(self, doc):
            if state.race:
                from pymongo.errors import DuplicateKeyError
                raise DuplicateKeyError("notebook + hash")
            state.docs.append(doc)

    class Jobs:
        def __init__(self, db):
            pass

        async def save_job(self, job):
            return "id"

    async def allowed(*a, **k):
        return state.role

    monkeypatch.setattr(deps, "NotebookRepository", Notebooks)
    monkeypatch.setattr(documents_api, "NotebookRepository", Notebooks)
    monkeypatch.setattr(documents_api, "DocumentRepository", Documents)
    monkeypatch.setattr(documents_api, "IngestionJobRepository", Jobs)
    monkeypatch.setattr(documents_api, "StorageService", lambda: storage)
    monkeypatch.setattr(documents_api, "_check_upload", allowed)
    monkeypatch.setattr(documents_api, "IngestionPipeline", lambda db, qdrant: types.SimpleNamespace(run=AsyncMock()))
    app = FastAPI()
    app.include_router(documents_api.router)
    app.dependency_overrides[get_database] = lambda: None
    app.dependency_overrides[get_qdrant_client] = lambda: None
    app.dependency_overrides[get_optional_user_id] = lambda: "alice"
    client = TestClient(app, raise_server_exceptions=False)
    state.post = lambda name, content=b"%PDF-1.4": client.post("/documents/upload/nb", files={"file": (name, content, "application/pdf")})
    return state


def _files(storage):
    return [p for p in storage.pdf_dir.rglob("*") if p.is_file()]


@pytest.mark.parametrize("race", [False, True])
def test_a_refused_duplicate_leaves_no_file_anywhere(uploads, race):
    assert uploads.post("a.pdf").status_code == 200
    kept = (set(uploads.storage.s3_client.objects), _files(uploads.storage))
    assert len(kept[0]) == len(kept[1]) == 1
    if race:
        uploads.race, uploads.docs = True, []  # both uploads passed the check, the index refuses the second
    assert uploads.post("b.pdf").status_code == 409
    assert (uploads.storage.s3_client.objects, _files(uploads.storage)) == kept


# ---------------------------------------------------------------- A3: files a member may upload in a day (owner 23/12: 20)
def _upload_new(uploads, n):
    uploads.docs.clear()  # another chat: the limit of 5 documents per chat is a different one
    return uploads.post(f"{n}.pdf", b"%PDF-1.4 " + str(n).encode())


def test_a_member_uploads_twenty_files_a_day_at_most(uploads):
    assert settings.USER_DAILY_UPLOADS == 20
    assert [_upload_new(uploads, n).status_code for n in range(20)] == [200] * 20
    refused = _upload_new(uploads, 20)
    assert refused.status_code == 429 and refused.json()["detail"]["code"] == "daily_upload_limit" and refused.json()["detail"]["params"] == {"max": 20}
    assert len(_files(uploads.storage)) == 20  # nothing of the refused file is stored


def test_a_refused_duplicate_does_not_use_up_the_day(uploads, monkeypatch):
    monkeypatch.setattr(settings, "USER_DAILY_UPLOADS", 2)
    assert uploads.post("a.pdf").status_code == 200
    assert [uploads.post(f"copy{i}.pdf").status_code for i in range(3)] == [409] * 3
    assert _upload_new(uploads, 1).status_code == 200 and _upload_new(uploads, 2).status_code == 429


def test_the_admin_has_no_daily_upload_limit(uploads, monkeypatch):
    monkeypatch.setattr(settings, "USER_DAILY_UPLOADS", 1)
    uploads.role = "admin"
    assert [_upload_new(uploads, n).status_code for n in range(3)] == [200] * 3


async def test_a_file_the_bucket_did_not_delete_keeps_its_record(storage, monkeypatch):
    storage._s3_client = R2({"pdfs/nb/doc_r.pdf"}, broken=True)
    removed = []

    class Repo:
        def __init__(self, db):
            pass

        def __getattr__(self, name):
            async def call(*a):
                removed.append(name)
            return call

    async def no_vectors(*a):
        return None

    monkeypatch.setattr(purge, "delete_document_vectors", no_vectors)
    monkeypatch.setattr(purge, "StorageService", lambda: storage)
    for name in ("ChunkRepository", "IngestionJobRepository", "DocumentRepository"):
        monkeypatch.setattr(purge, name, Repo)
    doc = DocumentRecord(document_id="doc", notebook_id="nb", file_name="r.pdf", file_size_bytes=1, file_path="pdfs/nb/doc_r.pdf", status="ready")
    with pytest.raises(ConnectionError):
        await purge.purge_document(None, None, doc)
    assert "delete_document" not in removed  # the reader can try again; before, "deleted" was said and the PDF stayed for ever
    storage.s3_client.broken = False
    await purge.purge_document(None, None, doc)
    assert "delete_document" in removed and not storage.s3_client.objects


@pytest.mark.parametrize("name", ["what?.pdf", '10-K: "Apple".pdf', "a" * 260 + ".pdf", "Báo cáo tài chính hợp nhất " * 12 + ".pdf", "ordinary report 2023.pdf"])
def test_any_file_name_can_be_uploaded_and_read_back(uploads, name):
    r = uploads.post(name)
    assert r.status_code == 200, r.text
    (doc,), (path,) = uploads.docs, _files(uploads.storage)
    assert path.stat().st_size == len(b"%PDF-1.4") and path.name.endswith(".pdf") and len(path.name.encode()) <= 255
    assert uploads.storage.get_pdf_path("nb", doc.document_id, doc.file_name) == path
    path.unlink()  # another machine: only the bucket has it
    assert uploads.storage.get_pdf_path("nb", doc.document_id, doc.file_name).read_bytes() == b"%PDF from r2"
    if name.startswith("ordinary"):
        assert path.name == f"{doc.document_id}_{name}"  # as before


def test_a_file_stored_under_its_long_name_before_is_still_found(storage):
    long_name = "x" * 200 + ".pdf"
    old = storage.pdf_dir / "nb" / f"doc_{long_name}"
    old.parent.mkdir(parents=True)
    old.write_bytes(b"%PDF")
    assert storage.get_pdf_path("nb", "doc", long_name) == old
    old.unlink()
    storage.s3_client.objects.add(f"pdfs/nb/doc_{long_name}")
    assert storage.get_pdf_path("nb", "doc", long_name).read_bytes() == b"%PDF from r2"


async def test_a_pdf_kept_by_the_browser_belongs_to_one_sign_in(storage, monkeypatch):
    async def document(*a, **k):
        return types.SimpleNamespace(notebook_id="nb", document_id="doc", file_name="r.pdf")

    monkeypatch.setattr(documents_api, "_document", document)
    monkeypatch.setattr(documents_api, "StorageService", lambda: storage)
    (storage.pdf_dir / "nb").mkdir(parents=True)
    (storage.pdf_dir / "nb" / "doc_r.pdf").write_bytes(b"%PDF")
    response = await documents_api.get_document_file("doc", None, "alice")
    assert "cookie" in response.headers["vary"].lower()  # the session is a cookie since 11/2026: signed out, the copy must not open


# ---------------------------------------------------------------- I1: hidden text
def _chunk(page, content):
    return ChunkDocument(chunk_id=f"c{page}_{hash(content)}", notebook_id="nb", document_id="doc", page=page, content=content, chunk_index=0)


def _crowded(pages=3):
    """Pages of repeated words with many hidden lines, each page cut into three chunks (what froze the server for 18 s at 10 pages)."""
    import random
    rng = random.Random(2)
    words = "revenue income assets liabilities company fiscal year ended december cash flows operations interest tax note equity shares".split()
    chunks, hidden = [], {}
    for page in range(1, pages + 1):
        lines = [" ".join(rng.choice(words) for _ in range(14)) for _ in range(95)]
        hidden[page] = lines[55:]
        chunks += [_chunk(page, "\n".join(lines[i:i + 32])) for i in range(0, 95, 32)]
    return chunks, hidden


def test_many_hidden_lines_are_checked_quickly():
    chunks, hidden = _crowded()
    start = time.perf_counter()
    flag_hidden_text(chunks, hidden)
    assert time.perf_counter() - start < 1.5
    assert [bool(c.flags) for c in chunks] == [False, True, True] * 3


async def test_the_hidden_text_check_does_not_hold_the_server(monkeypatch):
    monkeypatch.setattr(settings, "REMOTE_GPU_URL", "http://gpu")
    monkeypatch.setattr(pipeline_module, "flag_hidden_text", lambda chunks, hidden: time.sleep(0.4))
    pipeline, job = _indexing("processing")

    async def hidden():
        return {}

    job.hidden_text = asyncio.ensure_future(hidden())
    task, longest, last = asyncio.create_task(pipeline._index(job)), 0.0, time.perf_counter()
    while not task.done():
        await asyncio.sleep(0.01)
        longest, last = max(longest, time.perf_counter() - last), time.perf_counter()
    assert longest < 0.25


# ---------------------------------------------------------------- I2, I4: jobs
def _indexing(status):
    class Pipeline(IngestionPipeline):
        def __init__(self):
            self.doc_repo, self.job_repo, self.qdrant, self.chunk_repo, self.dense_service = (AsyncMock() for _ in range(5))
            self.dense_service.embed_documents_with_sparse.return_value = ([[0.0]], [{}])
            self.job_repo.get_by_id.return_value = status and types.SimpleNamespace(status=status)

    pipeline = Pipeline()
    job = _Job(pipeline, "job", "doc", "nb", Path("file.pdf"))
    job.chunks, job.pages = [_chunk(1, "Net income rose.")], [{"page_number": 1}]
    return pipeline, job


@pytest.mark.parametrize("status", ["failed", None])
async def test_a_job_that_was_given_up_writes_nothing(monkeypatch, status):
    monkeypatch.setattr(settings, "REMOTE_GPU_URL", "http://gpu")
    pipeline, job = _indexing(status)
    await pipeline._index(job)
    assert not pipeline.chunk_repo.save_chunks.called and not pipeline.qdrant.upsert.called  # nobody would ever remove them
    assert not pipeline.job_repo.finish.called and not pipeline.doc_repo.update_one.called


async def test_a_job_still_wanted_is_finished(monkeypatch):
    monkeypatch.setattr(settings, "REMOTE_GPU_URL", "http://gpu")
    pipeline, job = _indexing("processing")
    await pipeline._index(job)
    assert pipeline.chunk_repo.save_chunks.called and pipeline.job_repo.finish.called


async def test_a_job_given_up_while_it_was_writing_takes_back_what_it_wrote(monkeypatch):
    monkeypatch.setattr(settings, "REMOTE_GPU_URL", "http://gpu")
    pipeline, job = _indexing("processing")
    pipeline.job_repo.get_by_id.side_effect = [types.SimpleNamespace(status="processing"), None]
    await pipeline._index(job)
    assert pipeline.chunk_repo.delete_by_document.called and not pipeline.job_repo.finish.called


class Rows:
    """A collection of a few rows; understands the filters the recovery uses."""

    def __init__(self, rows):
        self.rows = rows

    def _match(self, row, query):
        def ok(value, want):
            if not isinstance(want, dict):
                return value == want
            return all({"$in": lambda: value in w, "$nin": lambda: value not in w, "$lt": lambda: value < w, "$gte": lambda: value >= w, "$ne": lambda: value != w}[op]() for op, w in want.items())
        return all(ok(row.get(k), want) for k, want in query.items())

    async def find_one(self, query):
        return next((r for r in self.rows if self._match(r, query)), None)

    def find(self, query, projection=None):
        found = [r for r in self.rows if self._match(r, query)]

        async def cursor():
            for r in found:
                yield r
        return cursor()

    async def update_many(self, query, update):
        found = [r for r in self.rows if self._match(r, query)]
        for r in found:
            r.update(update["$set"])
        return types.SimpleNamespace(modified_count=len(found))


@pytest.mark.parametrize("recover", ["fail_interrupted", "fail_stalled"])
async def test_a_document_without_a_running_job_is_freed(recover):
    now = datetime.now(timezone.utc)
    old = now - timedelta(days=1)
    docs = Rows([{"document_id": "no_job", "status": "pending", "updated_at": old}, {"document_id": "job_failed", "status": "processing", "updated_at": old},
                 {"document_id": "ready", "status": "ready", "updated_at": old}, {"document_id": "running", "status": "processing", "updated_at": old},
                 {"document_id": "just_saved", "status": "pending", "updated_at": now}])
    jobs = Rows([{"document_id": "job_failed", "status": "failed", "updated_at": old}, {"document_id": "running", "status": "processing", "updated_at": now}])
    assert await getattr(IngestionPipeline, recover)({"documents": docs, "ingestion_jobs": jobs}) == (4 if recover == "fail_interrupted" else 2)
    status = {d["document_id"]: d["status"] for d in docs.rows}
    assert status["no_job"] == status["job_failed"] == "failed" and status["ready"] == "ready"
    # while the server runs, a job at work and an upload whose job is about to be written are left alone; at a start nothing can be at work
    assert (status["running"], status["just_saved"]) == (("failed", "failed") if recover == "fail_interrupted" else ("processing", "pending"))
    assert all(d["file_hash"] is None and d["error_message"] for d in docs.rows if d["status"] == "failed")


def test_a_job_with_refused_page_readings_can_be_read():
    job = IngestionJobRecord(job_id="j", document_id="d", notebook_id="n", timings={"parse": 1.5, "ocr_rejected": {"foreign_numbers": 1}})
    assert job.timings["ocr_rejected"] == {"foreign_numbers": 1}


# ---------------------------------------------------------------- I3: Vietnamese quarters
@pytest.mark.parametrize("label, expected", [("Quý 2 năm 2025", (2025, 2)), ("Quý II/2025", (2025, 2)), ("QUÝ IV NĂM 2024", (2024, 4)), ("quí 3 năm 2025", (2025, 3)), ("Quý I/2025", (2025, 1)),
                                             ("Quý hai năm 2025", (2025, 2)), ("Q2 2025", (2025, 2)), ("Second Quarter 2025", (2025, 2)), ("Năm 2025", (2025, None)), ("Quý này năm 2025", (2025, None))])
def test_the_quarter_of_a_vietnamese_label_is_read(label, expected):
    assert fiscal_label(label) == expected
    import unicodedata
    assert fiscal_label(unicodedata.normalize("NFD", label)) == expected  # some PDFs store the accents apart


@pytest.mark.parametrize("text, quarter", [("Cho kỳ kế toán chín tháng kết thúc ngày 30 tháng 9 năm 2025", 3), ("cho giai đoạn 6 tháng kết thúc ngày 30/6/2025", 2), ("Kỳ ba tháng kết thúc ngày 31 tháng 3", 1),
                                           ("Nine months ended September 30, 2025", 3), ("Cho năm tài chính kết thúc ngày 31 tháng 12", None), ("ngày 26 tháng kết thúc", None)])
def test_the_quarter_of_a_vietnamese_interim_report_is_read_from_its_columns(text, quarter):
    assert interim_quarter({1: text}) == quarter


# ---------------------------------------------------------------- I6: the catalog read again
class Docs:
    def __init__(self, n):
        self.rows = [{"document_id": f"d{i}", "metadata": {}} for i in range(n)]

    def find(self, query, projection=None):
        self.query = query
        found = [d for d in self.rows if all(d["metadata"].get(k.split(".", 1)[1]) != want["$ne"] for k, want in query.items() if k.startswith("metadata.") and isinstance(want, dict))]
        cursor = types.SimpleNamespace()
        cursor.sort = lambda *a: cursor
        cursor.limit = lambda n: types.SimpleNamespace(to_list=AsyncMock(return_value=found[:n]))
        return cursor

    async def update_one(self, query, update):
        row = next(d for d in self.rows if d["document_id"] == query["document_id"])
        row["metadata"].update({k.split(".", 1)[1]: v for k, v in update["$set"].items()})


async def _rounds(monkeypatch, n, reply, rounds=3):
    docs, calls = Docs(n), []

    async def model(pages):
        calls.append(pages[0]["text"])
        return reply(pages[0]["text"])

    class Chunks:
        def find(self, query, projection=None):
            return types.SimpleNamespace(to_list=AsyncMock(return_value=[{"page": 1, "chunk_index": 0, "content": query["document_id"]}]))

    monkeypatch.setattr(settings, "CATALOG_ENABLED", True)
    monkeypatch.setattr(recatalog, "read_catalog", model)
    for _ in range(rounds):
        await recatalog.recatalog_rule_documents({"documents": docs, "chunks": Chunks()})
    return calls


async def test_a_report_without_a_company_name_is_read_again_once_not_for_ever(monkeypatch):
    calls = await _rounds(monkeypatch, 7, lambda doc: {"company_name": None})
    assert sorted(calls) == [f"d{i}" for i in range(7)]  # one paid call each, and the newer ones get their turn


async def test_one_report_the_model_cannot_answer_does_not_stop_the_others(monkeypatch):
    calls = await _rounds(monkeypatch, 3, lambda doc: None if doc == "d0" else {"company_name": None})
    assert calls == ["d0", "d1", "d2"]  # the model is up (it answered the others): d0 is not asked again either


async def test_a_model_that_is_down_is_asked_again_later(monkeypatch):
    calls = await _rounds(monkeypatch, 5, lambda doc: None)
    assert calls == ["d0", "d1"] * 3  # two silences in a row: down, the round ends and nothing is marked


# ---------------------------------------------------------------- F8: "Search deeper"
def test_only_clicks_on_search_deeper_are_counted():
    from app.modules.admin.steps_summary import summarize

    trace = {"timings": {"generate": 1.0}, "intent": "retrieval_rag"}
    out = summarize([{**trace, "click": kind} for kind in ("deeper", "again", "chooser", "everywhere", "deeper", "")])
    assert out["search_deeper"]["clicks"] == 2 and out["questions"] == 6
