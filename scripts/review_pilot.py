"""Export a single-seed pilot for blind reading, then compare the returned answers.

python scripts/review_pilot.py export --run results/RUN --drafts cache/TAG/drafts.jsonl
python scripts/review_pilot.py compare --run results/RUN --drafts cache/TAG/drafts.jsonl --model MODEL

Give the reviewer only review_input.jsonl. Save its five-field records as review_output.jsonl.
For answer use a numeric string and a verbatim quote containing that value. For incomplete,
ambiguous, or none use JSON null and a verbatim supporting quote (empty only for empty text).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from guide.answers import normalize_number  # noqa: E402

FIELDS = ["id", "kind", "issue", "question", "text", "extractor_answer", "status", "answer", "evidence",
          "validation_error", "human_confirm"]
STATUSES = {"answer", "incomplete", "ambiguous", "none"}
INTEGER = r"(?:\d{1,3}(?:,\d{3})+|\d+)"
NUMBER = re.compile(rf"[+\-−]?\$?(?:\\frac\{{\d+\}}\{{\d+\}}|{INTEGER}\s*/\s*{INTEGER}|{INTEGER}(?:\.\d+)?|\.\d+)")
SMALL = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()


def rows(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream if line.strip()]


def index(records, *fields):
    indexed = {}
    for row in records:
        key = tuple(row[f] for f in fields)
        if key in indexed:
            raise ValueError(f"duplicate {key}")
        indexed[key] = row
    if not indexed:
        raise ValueError("empty input")
    return indexed


def blind_records(drafts, run):
    edits = index(rows(run / "per_problem.jsonl"), "id")
    if drafts.keys() != edits.keys():
        raise ValueError("pilot IDs differ between cache and results")
    blind = []
    for key, row in edits.items():
        draft = drafts[key]
        seeds = row["seed_edits"]
        if len(seeds) != 1:
            raise ValueError("blind pilot requires exactly one edit per problem")
        for kind, text in [("draft", draft["draft"]), ("edit", seeds[0]["edited"])]:
            blind.append(dict(id=row["id"], kind=kind, question=draft["question"], text=text))
    return blind


def cardinal(n):
    """English spelling for integer evidence."""
    if n < 0:
        return "minus " + cardinal(-n)
    for scale, name in [(10**12, "trillion"), (10**9, "billion"), (10**6, "million"), (1000, "thousand"), (100, "hundred")]:
        if n >= scale:
            lead, rest = divmod(n, scale)
            return cardinal(lead) + " " + name + (" " + cardinal(rest) if rest else "")
    if n < 20:
        return SMALL[n]
    return TENS[n // 10 - 2] + (" " + SMALL[n % 10] if n % 10 else "")


WORD = "|".join([*SMALL, *TENS, "hundred", "thousand", "million", "billion", "trillion"])
WORD_NUMBERS = re.compile(rf"\b(?:(?:minus|negative)[ -]+)?(?:{WORD})(?:[ -]+(?:and[ -]+)?(?:{WORD}))*\b", re.I)


def supported(text, quote, value):
    """Match whole values in the original text so a quote cut out of '218' cannot support '18'."""
    spans = []
    for m in NUMBER.finditer(text):
        raw = re.sub(r"\\frac\{(\d+)\}\{(\d+)\}", r"\1/\2", m[0]).replace("−", "-")
        if normalize_number(raw.replace(" ", "")) == value:
            spans.append(m.span())
    if value.denominator == 1:
        words = cardinal(value.numerator)
        for m in WORD_NUMBERS.finditer(text):
            normalized = m[0].lower().replace("-", " ").replace(" and ", " ").replace("negative ", "minus ")
            if normalized == words:
                spans.append(m.span())
    return any(pos <= start and end <= pos + len(quote)
               for pos in range(len(text) - len(quote) + 1) if text.startswith(quote, pos)
               for start, end in spans)


def validate(review, text):
    status, raw, quote = (review[f] for f in ["status", "answer", "evidence"])
    if status not in STATUSES:
        return None, "unknown status"
    if not isinstance(quote, str) or quote not in text or (text.strip() and not quote.strip()):
        return None, "missing verbatim evidence"
    if status != "answer":
        return None, "" if raw is None else "non-answer status requires null"
    value = normalize_number(str(raw)) if isinstance(raw, (str, int, float)) else None
    if value is None or not supported(text, quote, value):
        return None, "quoted passage does not contain the claimed value"
    return value, ""


def label(draft, edit, gold):
    if draft == gold:
        return "retained_correct" if edit == gold else "break"
    return "fix" if edit == gold else "retained_wrong"


def changes_fix_or_break(first, second):
    return first != second and bool({first, second} & {"fix", "break"})


def write_disagreements(path, disagreements):
    # Match the full case so stale sign-offs cannot transfer to a changed judgment.
    previous = {}
    if path.exists():
        with path.open(newline="") as stream:
            previous = {tuple(r[f] for f in FIELDS[:-1]): r["human_confirm"] for r in csv.DictReader(stream)}
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        for r in disagreements:
            r["human_confirm"] = previous.get(tuple(str(r[f]) for f in FIELDS[:-1])) or r.get("human_confirm", "")
            writer.writerow(r)


def compare(drafts, blind, run, model):
    inputs = index(rows(run / "review_input.jsonl"), "id", "kind")
    if inputs != index(blind, "id", "kind"):
        raise ValueError("review input differs from current pilot texts or contains extra fields")
    reviews = index(rows(run / "review_output.jsonl"), "id", "kind")
    if inputs.keys() != reviews.keys():
        raise ValueError("review output IDs/kinds do not match the blind input")
    # Compare the exact predictions recorded by the run, even if a later
    # checkout has changed the extraction rules.
    predictions = {}
    for row in rows(run / "per_problem.jsonl"):
        predictions[row["id"], "draft"] = normalize_number(row["draft_extracted_answer"])
        predictions[row["id"], "edit"] = normalize_number(row["seed_edits"][0]["extracted_answer"])
    answers, issues, errors = {}, {}, {}
    for key, row in inputs.items():
        review = reviews[key]
        if set(review) != {"id", "kind", "status", "answer", "evidence"}:
            raise ValueError(f"unexpected review schema for {key}")
        answers[key], errors[key] = validate(review, row["text"])
        if errors[key]:
            issues[key] = "invalid_evidence"
        elif answers[key] != predictions[key]:
            issues[key] = "answer_disagreement"

    # Join references only after every blind reading has been compared.
    disagreements = []
    comparable = flips = individual_flips = 0
    for (pid,), draft in drafts.items():
        gold = normalize_number(draft["gold"])
        if gold is None:
            raise ValueError(f"missing numeric gold for {pid}")
        keys = [(pid, "draft"), (pid, "edit")]
        parser_pair = label(*(predictions[k] for k in keys), gold)
        if not any(errors[k] for k in keys):
            comparable += 1
            reviewer_pair = label(*(answers[k] for k in keys), gold)
            flips += changes_fix_or_break(parser_pair, reviewer_pair)
        for k in keys:
            if k in issues:
                if not errors[k]:
                    alternate = label(*(answers[j] if j == k else predictions[j] for j in keys), gold)
                    individual_flips += changes_fix_or_break(parser_pair, alternate)
                r = reviews[k]
                disagreements.append(dict(id=pid, kind=k[1], issue=issues[k], question=draft["question"],
                                          text=inputs[k]["text"], extractor_answer=predictions[k] if predictions[k] is not None else "",
                                          status=r["status"], answer="" if r["answer"] is None else r["answer"],
                                          evidence=r["evidence"], validation_error=errors[k]))
    write_disagreements(run / "review_disagreements.csv", disagreements)
    invalid = sum(bool(e) for e in errors.values())
    valid = len(inputs) - invalid
    disputed = sum(v == "answer_disagreement" for v in issues.values())
    summary = dict(reviewer_model=model, total_outputs=len(inputs), valid_outputs=valid, invalid_outputs=invalid,
                   valid_status_counts=dict(Counter(reviews[k]["status"] for k in inputs if not errors[k])),
                   answer_agreements=valid - disputed, answer_disagreements=disputed,
                   agreement_rate=(valid - disputed) / valid if valid else None,
                   total_pairs=len(drafts), comparable_pairs=comparable, excluded_pairs=len(drafts) - comparable,
                   individual_disagreements_changing_fix_or_break=individual_flips,
                   fix_or_break_flips=flips, fix_or_break_flip_rate=flips / comparable if comparable else None,
                   interpretation="Agreement uses valid outputs. Non-answer statuses abstain and score incorrect. "
                                  "A flip changes whether a valid pair is a fix or a break under the reviewer's "
                                  "unadjudicated reading. Invalid evidence excludes the pair from this rate. "
                                  "The individual count substitutes one valid disputed text at a time.")
    (run / "review_summary.json").write_text(json.dumps(summary, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ["export", "compare"]:
        cmd = commands.add_parser(name)
        cmd.add_argument("--run", type=Path, required=True)
        cmd.add_argument("--drafts", type=Path, required=True)
        if name == "compare":
            cmd.add_argument("--model", required=True)
    args = parser.parse_args()
    manifest = args.run / "manifest.json"
    if manifest.exists():
        digest = hashlib.sha256(args.drafts.read_bytes()).hexdigest()[:12]
        if json.loads(manifest.read_text())["drafts_sha256"] != digest:
            raise ValueError("draft cache hash differs from the run manifest")
    drafts = index(rows(args.drafts), "id")
    blind = blind_records(drafts, args.run)
    if args.command == "export":
        (args.run / "review_input.jsonl").write_text("".join(json.dumps(r) + "\n" for r in blind))
    else:
        compare(drafts, blind, args.run, args.model)


if __name__ == "__main__":
    main()
