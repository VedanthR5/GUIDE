"""Guards for the experimental protocol (docs/protocol.md)."""
from pathlib import Path

import pytest
import yaml

from guide.config import load_config
from guide.data import load_split_ids

ROOT = Path(__file__).resolve().parents[1]


def test_splits_fixed_and_disjoint():
    s = load_split_ids()
    assert len(s["dev"]) == 500 and len(s["train"]) == 6973
    assert not set(s["dev"]) & set(s["train"])


@pytest.mark.parametrize("cfg", sorted((ROOT / "configs").glob("*.yaml")))
def test_no_config_tunes_on_test(cfg):
    if cfg.name in {"base.yaml", "compute_prices.yaml"}:
        return
    c = load_config(cfg)
    assert c["tune_on"] != "test"


def test_tuning_on_test_is_rejected(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text(yaml.safe_dump({"tune_on": "test"}))
    with pytest.raises(ValueError):
        load_config(p)
