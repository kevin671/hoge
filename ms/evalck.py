"""Evaluate saved policies again: python -m ms.evalck TASK N TAG [TAG ...]"""
import os
import sys
from pathlib import Path

from ms import common as C

def main():
    task, n = sys.argv[1], int(sys.argv[2])
    out = {}
    for tag in sys.argv[3:]:
        p = Path(os.environ["MS_RUNS"]) / tag / "last.pt"
        if not p.exists():
            C.log(tag, "no checkpoint"); continue
        ev = C.evaluate(task, p, n=n)
        out[tag] = ev
        C.log(f"[{tag}] success {ev['success_rate']:.3f} over {ev['n']} ({ev['ever']})")
        C.save_json(out, f"evalck_{task}.json")


if __name__ == "__main__":
    main()
