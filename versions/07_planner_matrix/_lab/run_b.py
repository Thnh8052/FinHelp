"""Part B on the real and the wrong plans:  python run_b.py B0 B1 B2"""
import sys
import lab
import parts

for cfg in sys.argv[1:]:
    for name, src in parts.SETS.items():
        tag = f"{cfg}_{name}"
        if not (lab.WORK / f"{tag}.jsonl").exists():
            lab.run(tag, parts.plans(cfg, name), ids=list(src))
