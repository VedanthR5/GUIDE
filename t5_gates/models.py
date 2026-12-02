"""Draft gates and line models: inputs, logistic regression, gradient-boosted trees, GRU and transformer.

Settings are fixed in docs/tasks/T5-draft-gates.md (Models). Line features come from `guide.router_data`.
"""
from __future__ import annotations

import copy
import json
import signal
from contextlib import contextmanager

import numpy as np

from .common import FEATURE_SECONDS, SEED

SEQ_GRID = [(1e-3, 0.0), (1e-3, 0.5), (3e-3, 0.0), (3e-3, 0.5)]  # (learning rate, extra-target weight)
LOGREG_GRID = [1e-4, 1e-3, 1e-2, 1e-1, 1.0]
TREE_GRID = [{"max_iter": it, "max_leaf_nodes": lv} for it in (100, 200, 400) for lv in (7, 15, 31)]
L2_GRID = [0.01, 0.1, 1.0, 10.0]
MAX_EPOCHS, PATIENCE, BATCH = 80, 10, 64

# The 16 draft-level gate inputs. No router scores: every gate is a standalone model.
SUMMARY_NAMES = ["entropy_max", "entropy_mean", "entropy_max_last_line", "logprob_min", "top2_gap_min",
                 "checker_any", "checker_count", "checker_share", "n_lines", "n_tokens", "near_token_cap",
                 "no_answer", "numeric_share"]  # plus one indicator per common extraction method (3)


# ---------------------------------------------------------------- line features with a time limit
class _Stall(Exception):
    pass


def _alarm(*_):
    raise _Stall()


class LineFeatures:
    """Line features computed once per draft. The arithmetic checker can hang on a degenerate draft, so a
    draft whose features fail or take over FEATURE_SECONDS is recorded and left unscored."""

    def __init__(self):
        self.feats: dict[str, list | None] = {}
        self.errors: dict[str, str] = {}

    def screen(self, drafts) -> dict[str, str]:
        import threading

        from guide.router_data import line_features
        timed = threading.current_thread() is threading.main_thread()  # alarms only work in the main thread
        previous = signal.signal(signal.SIGALRM, _alarm) if timed else None
        try:
            for r in drafts:
                if r["id"] in self.feats:
                    continue
                if timed:
                    signal.alarm(FEATURE_SECONDS)
                try:
                    self.feats[r["id"]] = line_features(r)
                except _Stall:
                    self.feats[r["id"]], self.errors[r["id"]] = None, "stall"
                except Exception as e:  # noqa: BLE001
                    self.feats[r["id"]], self.errors[r["id"]] = None, f"{type(e).__name__}: {e}"[:200]
                finally:
                    if timed:
                        signal.alarm(0)
        finally:
            if timed:
                signal.signal(signal.SIGALRM, previous)
        return {r["id"]: self.errors[r["id"]] for r in drafts if self.feats[r["id"]] is None}

    def __call__(self, row):
        f = self.feats.get(row["id"])
        if f is None:
            raise RuntimeError(f"no line features for {row['id']}")
        return f

    @contextmanager
    def routed(self):
        """Route `guide.router` and `guide.router_data` through these cached features while fitting."""
        from guide import router as R
        from guide import router_data as RD
        saved = R.line_features, RD.line_features
        R.line_features = RD.line_features = self
        try:
            yield
        finally:
            R.line_features, RD.line_features = saved


# ---------------------------------------------------------------- metrics
def auroc(y, s) -> float:
    from scipy.stats import rankdata
    y = np.asarray(y, float)
    s = np.asarray(s, float)
    finite = s[np.isfinite(s)]
    s = np.where(np.isposinf(s), (finite.max() if finite.size else 0.0) + 1.0, s)
    r = rankdata(s)
    n1 = y.sum()
    n0 = len(y) - n1
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def logloss(y, p) -> float:
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


# ---------------------------------------------------------------- logistic regression and trees
def common_methods(drafts) -> list:
    """The three most common answer-extraction methods on train, ties broken by name."""
    from collections import Counter
    counts = Counter(r.get("extract_method") for r in drafts)
    return [m for m, _ in sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0])))[:3]]


def summary(row, feats, methods) -> list[float]:
    """The 16 draft-level inputs (SUMMARY_NAMES plus one indicator per common extraction method)."""
    n = len(feats)
    tok = sum(f["tokens"] for f in feats) or 1
    flags = sum(bool(f["checker_flag"]) for f in feats)
    v = [max((f["entropy_max"] for f in feats), default=0.0),
         sum(f["entropy_mean"] * f["tokens"] for f in feats) / tok,
         feats[-1]["entropy_max"] if feats else 0.0,
         min((f["logprob_min"] for f in feats), default=0.0),
         min((f["top2_gap_min"] for f in feats), default=0.0),
         float(flags > 0), float(flags), flags / max(1, n), float(n), float(len(row["token_ids"])),
         float(len(row["token_ids"]) >= 380), float(row.get("extracted_answer") is None),
         sum(f["numeric_tokens"] for f in feats) / tok]
    return v + [float(row.get("extract_method") == m) for m in methods]


def fit_logreg(X, y, l2):
    from scipy.optimize import minimize
    from scipy.special import expit
    mu, sd = X.mean(0), X.std(0)
    sd[sd == 0] = 1.0
    Z = (X - mu) / sd

    def loss(w):
        z = Z @ w[:-1] + w[-1]
        value = np.mean(np.logaddexp(0, z) - y * z) + 0.5 * l2 * (w[:-1] @ w[:-1])
        r = (expit(z) - y) / len(y)
        return value, np.append(Z.T @ r + l2 * w[:-1], r.sum())
    fit = minimize(loss, np.zeros(Z.shape[1] + 1), jac=True, method="L-BFGS-B")
    return {"mu": mu, "sd": sd, "w": fit.x}


def pred_logreg(m, X):
    from scipy.special import expit
    return expit(((X - m["mu"]) / m["sd"]) @ m["w"][:-1] + m["w"][-1])


def fit_trees(X, y, g):
    from sklearn.ensemble import HistGradientBoostingClassifier
    return HistGradientBoostingClassifier(learning_rate=0.05, min_samples_leaf=20, l2_regularization=1.0,
                                          early_stopping=False, random_state=SEED, **g).fit(X, y.astype(int))


def pred_trees(m, X):
    return m.predict_proba(X)[:, 1]


def cv_select(X, y, fidx, grid, fit, pred):
    """Pick the grid setting with the lowest out-of-fold log loss. Returns (setting, losses, its OOF scores)."""
    losses, oofs = {}, {}
    for g in grid:
        oof = np.zeros(len(y))
        for k in range(5):
            m = fit(X[fidx != k], y[fidx != k], g)
            oof[fidx == k] = pred(m, X[fidx == k])
        losses[json.dumps(g)] = logloss(y, oof)
        oofs[json.dumps(g)] = oof
    best = min(grid, key=lambda g: losses[json.dumps(g)])
    return best, losses, oofs[json.dumps(best)]


# ---------------------------------------------------------------- per-line inputs for the GRU and transformer
def d_in() -> int:
    from guide.router import TOKEN_FEATURES
    return len(TOKEN_FEATURES) + 1 + 32 + 2  # token features, checker flag, 32 PCA components, last line, index


def fit_pca(rows_, hidden, feats: LineFeatures, k=32) -> dict:
    from guide.router_data import hidden_for_features
    mats = [hidden_for_features(r, feats(r), hidden[r["id"]]).astype(np.float64) for r in rows_ if feats(r)]
    X = np.concatenate(mats)
    mean = X.mean(0)
    C = np.cov(X - mean, rowvar=False)
    vals, vecs = np.linalg.eigh(C)
    comp = vecs[:, np.argsort(vals)[::-1][:k]].T
    return {"mean": mean, "comp": comp, "n_lines": int(X.shape[0])}


def line_matrix(row, feats, hid_row, pca) -> np.ndarray:
    from guide.router import TOKEN_FEATURES
    from guide.router_data import hidden_for_features
    if not feats:
        return np.zeros((1, d_in()), np.float32)
    base = np.array([[float(f[k]) for k in TOKEN_FEATURES] + [float(f["checker_flag"])] for f in feats])
    z = (hidden_for_features(row, feats, hid_row).astype(np.float64) - pca["mean"]) @ pca["comp"].T
    n = len(feats)
    extra = np.array([[float(i == n - 1), min(i, 31) / 31] for i in range(n)])
    return np.column_stack([base, z, extra]).astype(np.float32)


def line_inputs(train_rows, hidden, feats: LineFeatures, pca):
    """Per-draft line matrices, standardized by the train lines' mean and spread."""
    Xs = [line_matrix(r, feats(r), hidden[r["id"]], pca) for r in train_rows]
    stack = np.concatenate(Xs)
    mu, sd = stack.mean(0), stack.std(0)
    sd[sd == 0] = 1.0
    return [((x - mu) / sd).astype(np.float32) for x in Xs], mu, sd


def scaled_inputs(rows_, hidden, feats: LineFeatures, pca, mu, sd):
    return [((line_matrix(r, feats(r), hidden[r["id"]], pca) - mu) / sd).astype(np.float32) for r in rows_]


def line_targets(row, feats, labels_for):
    labels = labels_for(row)
    lab = np.zeros(max(1, len(feats)), np.float32)
    wt = np.zeros(max(1, len(feats)), np.float32)
    for i, f in enumerate(feats):
        if f["line_id"] in labels:
            lab[i], wt[i] = labels[f["line_id"]]
    return lab, wt


def nets():
    import torch
    import torch.nn as nn
    from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence
    D_IN = d_in()

    class GRUNet(nn.Module):
        def __init__(self, d=32, p=0.2):
            super().__init__()
            self.proj = nn.Linear(D_IN, d)
            self.drop = nn.Dropout(p)
            self.gru = nn.GRU(d, d, batch_first=True, bidirectional=True)
            self.head = nn.Sequential(nn.Linear(6 * d, d), nn.ReLU(), nn.Dropout(p), nn.Linear(d, 1))
            self.line_head = nn.Linear(2 * d, 1)

        def forward(self, x, mask, lengths):
            h = self.drop(torch.relu(self.proj(x)))
            packed = pack_padded_sequence(h, lengths.cpu(), batch_first=True, enforce_sorted=False)
            out, _ = self.gru(packed)
            out, _ = pad_packed_sequence(out, batch_first=True, total_length=x.shape[1])
            m = mask.unsqueeze(-1)
            mx = out.masked_fill(~m, -1e4).max(1).values
            mean = (out * m).sum(1) / m.sum(1).clamp(min=1)
            last = out[torch.arange(x.shape[0], device=x.device), lengths - 1]
            return self.head(torch.cat([mx, mean, last], -1)).squeeze(-1), self.line_head(out).squeeze(-1)

    class TfNet(nn.Module):
        def __init__(self, d=32, heads=2, ff=64, layers=2, p=0.2, max_lines=32):
            super().__init__()
            self.max_lines = max_lines
            self.proj = nn.Linear(D_IN, d)
            self.pos = nn.Embedding(max_lines + 1, d)  # position 0 is the summary token
            self.cls = nn.Parameter(torch.zeros(1, 1, d))
            layer = nn.TransformerEncoderLayer(d, heads, ff, p, batch_first=True)
            self.enc = nn.TransformerEncoder(layer, layers, enable_nested_tensor=False)
            self.head = nn.Linear(d, 1)
            self.line_head = nn.Linear(d, 1)

        def forward(self, x, mask, lengths):
            B, L, _ = x.shape
            pos = torch.arange(L, device=x.device).clamp(max=self.max_lines - 1) + 1
            h = self.proj(x) + self.pos(pos)[None]
            cls = self.cls.expand(B, 1, -1) + self.pos.weight[0]
            seq = torch.cat([cls, h], 1)
            pad = torch.cat([torch.zeros(B, 1, dtype=torch.bool, device=x.device), ~mask], 1)
            out = self.enc(seq, src_key_padding_mask=pad)
            return self.head(out[:, 0]).squeeze(-1), self.line_head(out[:, 1:]).squeeze(-1)

    return {"gru": GRUNet, "transformer": TfNet}


def batch(Xs, idx, device, aux=None):
    import torch
    D_IN = Xs[idx[0]].shape[1]
    L = max(Xs[i].shape[0] for i in idx)
    x = np.zeros((len(idx), L, D_IN), np.float32)
    mask = np.zeros((len(idx), L), bool)
    lab = np.zeros((len(idx), L), np.float32)
    wt = np.zeros((len(idx), L), np.float32)
    for b, i in enumerate(idx):
        n = Xs[i].shape[0]
        x[b, :n], mask[b, :n] = Xs[i], True
        if aux is not None:
            lab[b, :n], wt[b, :n] = aux[i]
    t = lambda a: torch.from_numpy(a).to(device)  # noqa: E731
    lengths = torch.from_numpy(mask.sum(1)).long().to(device)
    return t(x), t(mask), lengths, t(lab), t(wt)


def predict(nets_, Xs, idx, device) -> np.ndarray:
    """Draft-level probability, averaged over the given copies."""
    import torch
    out = np.zeros(len(idx))
    for net in nets_:
        net.eval()
    with torch.no_grad():
        for b in range(0, len(idx), 256):
            bi = idx[b:b + 256]
            x, m, ln, _, _ = batch(Xs, bi, device)
            out[b:b + len(bi)] = np.mean([torch.sigmoid(net(x, m, ln)[0]).cpu().numpy() for net in nets_], 0)
    return out


def line_probs(nets_, Xs, idx, device) -> list[np.ndarray]:
    """Per-line probability, averaged over the given copies."""
    import torch
    out = []
    for net in nets_:
        net.eval()
    with torch.no_grad():
        for b in range(0, len(idx), 256):
            bi = idx[b:b + 256]
            x, m, ln, _, _ = batch(Xs, bi, device)
            p = np.mean([torch.sigmoid(net(x, m, ln)[1]).cpu().numpy() for net in nets_], 0)
            for j, i in enumerate(bi):
                out.append(p[j, :Xs[i].shape[0]])
    return out


def train_gate(arch, Xs, y, aux, tr, va, lr, aux_w, seed, device):
    """Draft-wrong target, optional judge line-label target. Early stopping on the held-out fold's log loss."""
    import torch
    import torch.nn.functional as F
    torch.manual_seed(seed)
    net = nets()[arch]().to(device)
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=1e-2)
    yt = torch.tensor(y, dtype=torch.float32, device=device)
    rng = np.random.default_rng(seed)
    best, state, bad, epochs = float("inf"), None, 0, 0
    for ep in range(MAX_EPOCHS):
        net.train()
        perm = rng.permutation(tr)
        for b in range(0, len(perm), BATCH):
            bi = perm[b:b + BATCH]
            x, m, ln, lab, wt = batch(Xs, bi, device, aux)
            out, lo = net(x, m, ln)
            loss = F.binary_cross_entropy_with_logits(out, yt[torch.as_tensor(bi, device=device)])
            if aux_w:
                per = F.binary_cross_entropy_with_logits(lo, lab, reduction="none")
                loss = loss + aux_w * (per * wt).sum() / wt.sum().clamp(min=1.0)
            opt.zero_grad()
            loss.backward()
            opt.step()
        val = logloss(y[va], predict([net], Xs, va, device))
        epochs = ep + 1
        if val < best - 1e-4:
            best, state, bad = val, copy.deepcopy(net.state_dict()), 0
        else:
            bad += 1
            if bad >= PATIENCE:
                break
    net.load_state_dict(state)
    return net, best, epochs


def train_line(arch, Xs, y, aux, tr, va, lr, draft_w, seed, device):
    """Judge line-label target, optional draft-wrong target. Early stopping on the held-out fold's line loss."""
    import torch
    import torch.nn.functional as F
    torch.manual_seed(seed)
    net = nets()[arch]().to(device)
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=1e-2)
    yt = torch.tensor(y, dtype=torch.float32, device=device)
    rng = np.random.default_rng(seed)
    best, state, bad = float("inf"), None, 0

    def val_loss():
        net.eval()
        tot = wsum = 0.0
        with torch.no_grad():
            for b in range(0, len(va), 256):
                bi = va[b:b + 256]
                x, m, ln, lab, wt = batch(Xs, bi, device, aux)
                lo = net(x, m, ln)[1]
                tot += float((F.binary_cross_entropy_with_logits(lo, lab, reduction="none") * wt).sum())
                wsum += float(wt.sum())
        return tot / max(wsum, 1e-9)
    for _ in range(MAX_EPOCHS):
        net.train()
        perm = rng.permutation(tr)
        for b in range(0, len(perm), BATCH):
            bi = perm[b:b + BATCH]
            x, m, ln, lab, wt = batch(Xs, bi, device, aux)
            out, lo = net(x, m, ln)
            per = F.binary_cross_entropy_with_logits(lo, lab, reduction="none")
            loss = (per * wt).sum() / wt.sum().clamp(min=1.0)
            if draft_w:
                loss = loss + draft_w * F.binary_cross_entropy_with_logits(out, yt[torch.as_tensor(bi, device=device)])
            opt.zero_grad()
            loss.backward()
            opt.step()
        v = val_loss()
        if v < best - 1e-4:
            best, state, bad = v, copy.deepcopy(net.state_dict()), 0
        else:
            bad += 1
            if bad >= PATIENCE:
                break
    net.load_state_dict(state)
    return net, best
