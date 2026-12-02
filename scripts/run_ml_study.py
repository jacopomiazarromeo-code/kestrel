"""Run the pre-registered study on the frozen data. One command, every number.

Refuses to run if the data files do not match data/crypto/MANIFEST.sha256.
Writes results/ml/results.json and results/ml/results.md.
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kestrel.research.data import sha256_file       # noqa: E402
from kestrel.research.run import run_study, to_markdown  # noqa: E402

DATA = ROOT / "data" / "crypto"
FILES = {"BTC/USD": "BTCUSD_1h.json", "ETH/USD": "ETHUSD_1h.json"}


def verify_manifest() -> None:
    expected = dict(line.split("  ")[::-1] for line in (DATA / "MANIFEST.sha256").read_text().split("\n") if line)
    for name in FILES.values():
        if sha256_file(DATA / name) != expected[name]:
            raise SystemExit(f"{name} does not match MANIFEST.sha256; refusing to run")


def main() -> None:
    verify_manifest()
    rows = {asset: json.loads((DATA / name).read_text()) for asset, name in FILES.items()}
    res = run_study(rows)
    out = ROOT / "results" / "ml"
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(res, indent=2, default=float))
    (out / "results.md").write_text(to_markdown(res))
    print(to_markdown(res))


if __name__ == "__main__":
    main()
