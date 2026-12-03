# -*- coding: utf-8 -*-
"""Inter-rater agreement for HITL rubric reviews (percent agreement + quadratic-weighted Cohen's kappa).

Scores on the 1.0–4.0 rubric scale are mapped to ordinal levels 1..4 by rounding to the nearest
integer (clamped). Kappa is ``None`` when it is mathematically undefined (expected disagreement 0,
e.g. both raters used one single category).
"""
from typing import Dict, List, Optional, Sequence, Tuple

CATEGORIES = (1, 2, 3, 4)


def to_level(score: Optional[float]) -> Optional[int]:
    if score is None:
        return None
    return int(min(4, max(1, round(float(score)))))


def quadratic_weighted_kappa(a: Sequence[int], b: Sequence[int], categories: Sequence[int] = CATEGORIES) -> Optional[float]:
    if len(a) != len(b) or not a:
        return None
    k = len(categories)
    idx = {c: i for i, c in enumerate(categories)}
    n = len(a)
    obs = [[0.0] * k for _ in range(k)]
    for x, y in zip(a, b):
        obs[idx[x]][idx[y]] += 1
    ha = [sum(row) for row in obs]
    hb = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    num = den = 0.0
    for i in range(k):
        for j in range(k):
            w = ((i - j) ** 2) / ((k - 1) ** 2)
            num += w * obs[i][j]
            den += w * ha[i] * hb[j] / n
    if den == 0:
        return None
    return round(1.0 - num / den, 4)


def percent_agreement(a: Sequence[int], b: Sequence[int]) -> Optional[float]:
    if not a:
        return None
    return round(100.0 * sum(1 for x, y in zip(a, b) if x == y) / len(a), 2)


def agreement_report(pairs: List[Tuple[Dict[str, Optional[float]], Dict[str, Optional[float]]]],
                     domains: Sequence[str] = ("D1", "D2", "D3", "D4", "D5", "D6")) -> Dict[str, Dict]:
    """pairs: [(primary_scores, secondary_scores), ...] for submissions with both reviews."""
    out = {}
    for dom in domains:
        a, b = [], []
        for p, s in pairs:
            la, lb = to_level(p.get(dom)), to_level(s.get(dom))
            if la is not None and lb is not None:
                a.append(la)
                b.append(lb)
        out[dom] = {"n": len(a), "percent_agreement": percent_agreement(a, b),
                    "quadratic_weighted_kappa": quadratic_weighted_kappa(a, b)}
    return out
