from guide.align import transfer_scores


def test_max_over_overlaps():
    phi = [(0, 3), (3, 6), (6, 9)]
    s = [0.1, 0.9, 0.2]
    llada = [(0, 4), (4, 9)]
    out = transfer_scores(phi, s, llada)
    assert list(out) == [0.9, 0.9]
