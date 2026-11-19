"""Evaluate first-line finders against independent or adjudicated human judgments."""

from __future__ import annotations

from .finding import ERROR_TYPES, LABEL_STATUSES, validate_line_decision

HUMAN_PROVENANCE = {"human_independent": "reviewer", "human_adjudicated": "adjudicator"}
JUDGE_STATUSES = LABEL_STATUSES - {"extraction_only"}


def human_reference(packet: dict, label: dict, provenance: str) -> dict:
    """Accept one locked human judgment on the exact packet text."""
    author = label.get(HUMAN_PROVENANCE[provenance])
    if label.get("verification") != provenance or not isinstance(author, str) or not author.strip():
        raise ValueError(f"{packet['id']} requires a named {provenance} label")
    if label["status"] == "extraction_only" and provenance != "human_adjudicated":
        raise ValueError("Extraction-only classification requires human adjudication")
    validate_line_decision(packet, label)
    reviewed = label.get("dependencies_reviewed")
    if label["status"] == "localized":
        if not isinstance(reviewed, bool) or (not reviewed and label["dependent_line_ids"]):
            raise ValueError(f"{packet['id']} requires a dependency review decision")
    elif reviewed is not None:
        raise ValueError(f"{packet['id']} has a dependency decision without a localized error")
    return {key: label[key] for key in ("status", "first_wrong_line_id", "error_type")}


def judge_prediction(packet: dict, row: dict) -> dict:
    """Validate a saved blind judge prediction before joining it to human labels."""
    prediction = row["prediction"]
    if set(prediction) != {"status", "first_wrong_line_id", "error_type", "rationale"}:
        raise ValueError(f"Unexpected judge prediction fields for {packet['id']}")
    if prediction["status"] not in JUDGE_STATUSES:
        raise ValueError(f"Unexpected judge status for {packet['id']}")
    validate_line_decision(packet, {
        **prediction, "id": row["id"], "draft_sha256": row["draft_sha256"],
        "dependent_line_ids": [], "other_error_line_ids": [],
    })
    return {
        "line_id": prediction["first_wrong_line_id"],
        "error_type": prediction["error_type"],
        "status": prediction["status"],
    }


def _fraction(numerator: int, denominator: int) -> dict:
    return {
        "numerator": numerator, "denominator": denominator,
        "rate": numerator / denominator if denominator else None,
    }


def _metrics(cases: list[dict], methods: tuple[str, ...]) -> dict:
    by_status = {status: [case for case in cases if case["gold"]["status"] == status]
                 for status in sorted(LABEL_STATUSES)}
    localized = by_status["localized"]
    clean = by_status["no_error"]
    extraction = by_status["extraction_only"]
    scorer_correct = [case for case in cases if case["scorer_correct"]]
    human_status_cases = [case for case in cases if case["gold"]["status"] in JUDGE_STATUSES]
    per_method = {}
    for method in methods:
        def fires(case, method=method):
            return case["predictions"][method]["line_id"] is not None

        def matches(case, method=method):
            return case["predictions"][method]["line_id"] == case["gold"]["first_wrong_line_id"]

        matched = [case for case in localized if matches(case)]
        metrics = {
            "first_error_recall": _fraction(len(matched), len(localized)),
            "fires_on_localized": _fraction(sum(fires(case) for case in localized), len(localized)),
            "human_clean_false_alarm": _fraction(sum(fires(case) for case in clean), len(clean)),
            "extraction_only_flag_rate": _fraction(sum(fires(case) for case in extraction), len(extraction)),
            "scorer_correct_flag_rate": _fraction(sum(fires(case) for case in scorer_correct), len(scorer_correct)),
        }
        if method == "judge":
            metrics["human_status_agreement"] = _fraction(sum(
                case["predictions"][method]["status"] == case["gold"]["status"] for case in human_status_cases
            ), len(human_status_cases))
            metrics["first_error_line_and_type"] = _fraction(sum(
                case["predictions"][method]["error_type"] == case["gold"]["error_type"] for case in matched
            ), len(localized))
            metrics["predicted_unlocalizable"] = sum(
                case["predictions"][method]["status"] == "unlocalizable" for case in cases
            )
        per_method[method] = metrics
    return {
        "n": len(cases),
        "n_human_localized": len(localized),
        "n_human_clean": len(clean),
        "n_extraction_only": len(extraction),
        "n_human_unlocalizable": len(by_status["unlocalizable"]),
        "n_scorer_correct": len(scorer_correct),
        "checker_any_flag_contains_first_error": _fraction(sum(
            case["gold"]["first_wrong_line_id"] in case["checker_lines"] for case in localized
        ), len(localized)),
        "methods": per_method,
    }


def compare_finders(cases: list[dict], methods: tuple[str, ...]) -> dict:
    """Use the intersection of available predictions for every method and stratum."""
    common = [case for case in cases if all(case["predictions"][name] is not None for name in methods)]
    strata = {
        "all": common,
        "scorer_correct": [case for case in common if case["scorer_correct"]],
        "scorer_wrong": [case for case in common if not case["scorer_correct"]],
        "checker_flagged": [case for case in common if case["checker_lines"]],
        "checker_missed": [case for case in common if not case["checker_lines"]],
    }
    for kind in sorted(ERROR_TYPES):
        strata[f"error_type:{kind}"] = [case for case in common if case["gold"]["error_type"] == kind]
    return {
        "n_annotated": len(cases),
        "n_common": len(common),
        "missing_predictions": {
            name: sum(case["predictions"][name] is None for case in cases) for name in methods
        },
        "strata": {name: _metrics(group, methods) for name, group in strata.items()},
    }
