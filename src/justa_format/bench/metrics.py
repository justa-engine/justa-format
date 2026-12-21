"""Withdrawal metrics for the multi-agent benchmark (plan section 10).

Given the set of items (claims or actions) that *should* be withdrawn after a
premise falls, and the set a system actually withdrew, report:

recall          share of the items that should fall which did fall
precision       share of the items that fell which should have fallen
wrongly_dropped useful items (that should have survived) that were dropped,
                as a share of all items that should have survived
"""

from __future__ import annotations

from collections.abc import Set as AbstractSet
from dataclasses import dataclass


@dataclass(frozen=True)
class WithdrawalScores:
    recall: float
    precision: float
    wrongly_dropped: float
    tp: int
    fp: int
    fn: int


def withdrawal_scores(
    gold: AbstractSet[str], predicted: AbstractSet[str], universe: AbstractSet[str]
) -> WithdrawalScores:
    if not gold <= universe or not predicted <= universe:
        raise ValueError("gold and predicted must be subsets of universe")
    tp = len(gold & predicted)
    fp = len(predicted - gold)
    fn = len(gold - predicted)
    survivors = len(universe - gold)
    return WithdrawalScores(
        recall=tp / len(gold) if gold else 1.0,
        precision=tp / len(predicted) if predicted else 1.0,
        wrongly_dropped=fp / survivors if survivors else 0.0,
        tp=tp,
        fp=fp,
        fn=fn,
    )
