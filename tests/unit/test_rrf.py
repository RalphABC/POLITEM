from politem.rag.rrf import rrf


def test_rrf_prioriza_consenso():
    assert rrf([["a", "b", "c"], ["b", "a", "d"]])[:2] == ["a", "b"]
