"""Reciprocal Rank Fusion para combinar rankings (full-text + vectorial)."""


def rrf(rankings: list[list[str]], k: int = 60) -> list[str]:
    puntajes: dict[str, float] = {}
    for ranking in rankings:
        for pos, doc in enumerate(ranking, start=1):
            puntajes[doc] = puntajes.get(doc, 0.0) + 1.0 / (k + pos)
    return sorted(puntajes, key=lambda d: (-puntajes[d], d))
