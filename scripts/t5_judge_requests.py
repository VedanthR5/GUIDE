"""Build frozen-format judge requests (question and numbered scoring-prefix lines only).

The rows match data/labels/rq6/judge_pilot_requests.jsonl: id, draft_sha256 and the
allowlisted input. Use `--check-pilot` to confirm the builder reproduces the frozen
pilot requests byte for byte before building new ones.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide.finding import blind_draft, judge_request  # noqa: E402

PILOT = ROOT / "data/labels/rq6/judge_pilot_requests.jsonl"


def request_row(draft: dict) -> dict:
    packet = blind_draft(draft)
    return {"id": packet["id"], "draft_sha256": packet["draft_sha256"], "input": judge_request(packet)}


def line(row: dict) -> str:
    return json.dumps(row, ensure_ascii=False) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drafts", type=Path, required=True)
    parser.add_argument("--ids", type=Path, help="JSON list of IDs, in output order (default: every draft)")
    parser.add_argument("--exclude", type=Path, nargs="*", default=[],
                        help="request JSONL files whose IDs are left out")
    parser.add_argument("--check-pilot", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    drafts = {row["id"]: row for row in map(json.loads, args.drafts.read_text().splitlines())}
    if args.check_pilot:
        frozen = PILOT.read_text().splitlines(keepends=True)
        rebuilt = [line(request_row(drafts[json.loads(text)["id"]])) for text in frozen]
        if rebuilt != frozen:
            raise SystemExit("Builder does not reproduce the frozen pilot requests")
        print(f"Reproduced all {len(frozen)} frozen pilot requests")
        return
    ids = json.loads(args.ids.read_text()) if args.ids else list(drafts)
    excluded = {json.loads(text)["id"] for path in args.exclude for text in path.read_text().splitlines()}
    rows = [request_row(drafts[pid]) for pid in ids if pid not in excluded]
    with args.out.open("x", encoding="utf-8") as stream:
        stream.writelines(line(row) for row in rows)
    print(f"Wrote {len(rows)} requests to {args.out}")


if __name__ == "__main__":
    main()
