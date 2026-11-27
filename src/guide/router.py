"""Train-only weighted L2 line router on the frozen Phi-2 feature contract."""

from __future__ import annotations

from collections.abc import Mapping, Sequence, Set
from dataclasses import dataclass

import numpy as np

from .data import problem_ids
from .router_data import hidden_for_features, line_features, qualified_training_labels

TOKEN_FEATURES = (
    "entropy_mean", "entropy_max", "logprob_min", "top2_gap_min",
    "tokens", "numeric_tokens", "relative_position",
)


@dataclass(frozen=True)
class LineRouter:
    feature_names: tuple[str, ...]
    hidden_mean: np.ndarray
    hidden_components: np.ndarray
    mean: np.ndarray
    scale: np.ndarray
    weights: np.ndarray
    intercept: float


def _token_matrix(features: list[dict], names: tuple[str, ...]) -> np.ndarray:
    return np.asarray([[line[name] for name in names] for line in features], dtype=np.float64).reshape(-1, len(names))


def fit_router(
    drafts: Sequence[dict],
    verified_arithmetic: Mapping[str, Set[str]],
    *,
    l2: float,
    include_checker: bool,
    hidden: Mapping[str, np.ndarray] | None = None,
    pca_components: int = 128,
    token_features: tuple[str, ...] = TOKEN_FEATURES,
) -> tuple[LineRouter, dict]:
    """Fit train-only scaling, optional PCA and weighted regularized logistic regression."""
    from scipy.optimize import minimize
    from scipy.special import expit

    ids = {row["id"] for row in drafts}
    if not ids or len(ids) != len(drafts) or not ids <= set(problem_ids("train")):
        raise ValueError("Router fit requires distinct drafts from the frozen train split")
    if verified_arithmetic.keys() - ids:
        raise ValueError("Verified arithmetic lines must belong to supplied training drafts")
    if not np.isfinite(l2) or l2 <= 0:
        raise ValueError("Router L2 penalty must be finite and positive")

    if not set(token_features) <= set(TOKEN_FEATURES):
        raise ValueError("Router token features must come from the frozen feature contract")
    names = tuple(token_features) + (("checker_flag",) if include_checker else ())
    features, labels, sample_weights, hidden_rows = [], [], [], []
    drafts_with_positive = 0
    for row in drafts:
        pid = row["id"]
        decisions = qualified_training_labels(row, verified_arithmetic.get(pid, set()))
        by_line = {line["line_id"]: line for line in line_features(row)}
        if decisions.keys() - by_line.keys():
            raise ValueError(f"Qualified label has no aligned Phi-2 features for {pid}")
        selected = [feature for lid, feature in by_line.items() if lid in decisions]
        features.extend(selected)
        decisions_in_order = [decisions[line["line_id"]] for line in selected]
        labels.extend(label for label, _ in decisions_in_order)
        sample_weights.extend(weight for _, weight in decisions_in_order)
        drafts_with_positive += any(label for label, _ in decisions_in_order)
        if hidden is not None:
            hidden_rows.append(hidden_for_features(row, selected, hidden[pid]))
    if set(labels) != {0, 1}:
        raise ValueError("Router fit requires both classes from qualified training labels")

    matrix = _token_matrix(features, names)
    hidden_mean = np.empty(0)
    basis = np.empty((0, 0))
    if hidden is not None:
        values = np.concatenate(hidden_rows, axis=0, dtype=np.float64)
        if not 1 <= pca_components <= min(values.shape[0] - 1, values.shape[1]):
            raise ValueError("Too few qualified train rows or dimensions for the requested PCA rank")
        hidden_mean = values.mean(axis=0)
        centered = values - hidden_mean
        basis = np.linalg.svd(centered, full_matrices=False)[2][:pca_components]
        matrix = np.column_stack((matrix, centered @ basis.T))

    mean = matrix.mean(axis=0)
    scale = matrix.std(axis=0)
    scale[scale == 0.0] = 1.0
    normalized = (matrix - mean) / scale
    y = np.asarray(labels, dtype=np.float64)
    weight = np.asarray(sample_weights, dtype=np.float64)
    denominator = weight.sum()

    def loss(params):
        coefficients, intercept = params[:-1], params[-1]
        logits = normalized @ coefficients + intercept
        value = weight @ (np.logaddexp(0, logits) - y * logits) / denominator
        value += 0.5 * l2 * (coefficients @ coefficients)
        residual = weight * (expit(logits) - y) / denominator
        grad = normalized.T @ residual + l2 * coefficients
        return value, np.append(grad, residual.sum())

    fit = minimize(loss, np.zeros(matrix.shape[1] + 1), method="L-BFGS-B", jac=True)
    if not fit.success:
        raise RuntimeError(f"Router optimizer did not converge: {fit.message}")
    positive = y == 1
    stats = {
        "drafts_supplied": len(ids), "drafts_with_qualified_positive": drafts_with_positive,
        "positive_lines": int(positive.sum()), "negative_lines": int((~positive).sum()),
        "positive_weight": float(weight[positive].sum()), "negative_weight": float(weight[~positive].sum()),
        "pca_components": basis.shape[0], "optimizer_iterations": int(fit.nit),
    }
    model = LineRouter(names, hidden_mean, basis, mean, scale, fit.x[:-1], float(fit.x[-1]))
    return model, stats


def predict_router(model: LineRouter, row: dict, hidden: np.ndarray | None = None) -> list[dict]:
    """Score every aligned line with the saved training transformation."""
    from scipy.special import expit

    features = line_features(row)
    matrix = _token_matrix(features, model.feature_names)
    if model.hidden_components.size:
        if hidden is None:
            raise ValueError("This router requires aligned frozen Phi-2 hidden states")
        state = hidden_for_features(row, features, hidden)
        if state.shape[1] != model.hidden_mean.size:
            raise ValueError("Hidden-state width differs from training")
        matrix = np.column_stack((matrix, (state - model.hidden_mean) @ model.hidden_components.T))
    logits = ((matrix - model.mean) / model.scale) @ model.weights + model.intercept
    return [
        {"line_id": feature["line_id"], "probability": float(probability)}
        for feature, probability in zip(features, expit(logits))
    ]
