"""A parallel draft merge must neither duplicate nor lose examples/features."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location('merge_t1_shards', Path(__file__).parents[1] / 'scripts/merge_t1_shards.py')


def module():
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_merge_preserves_canonical_order_and_corresponding_hidden_states():
    merge = module().merge_parts
    parts = [([{'id': 'b'}], {'b': np.full((1, 4), 2)}),
             ([{'id': 'a'}], {'a': np.ones((1, 4))})]
    rows, hidden = merge(parts, ['a', 'b'])
    assert [r['id'] for r in rows] == ['a', 'b']
    assert np.array_equal(hidden['a'], np.ones((1, 4)))
    assert np.array_equal(hidden['b'], np.full((1, 4), 2))


def test_merge_rejects_overlapping_missing_and_misaligned_parts():
    merge = module().merge_parts
    part = ([{'id': 'a'}], {'a': np.ones((1, 4))})
    with pytest.raises(ValueError, match='duplicate'):
        merge([part, part], ['a'])
    with pytest.raises(ValueError, match='missing|unexpected'):
        merge([part], ['a', 'b'])
    with pytest.raises(ValueError, match='hidden'):
        merge([([{'id': 'a'}], {})], ['a'])
