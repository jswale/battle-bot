from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List

from battle_bot.spec import BotSpec


@dataclass(frozen=True)
class ScoreBreakdown:
    base: float
    features: float
    actions: float
    reactions: float

    @property
    def total(self) -> float:
        return self.base + self.features + self.actions + self.reactions


FEATURE_WEIGHT = 2.0
ACTION_WEIGHT = 1.5
REACTION_WEIGHT = 1.5


def score_bot(bot: BotSpec) -> ScoreBreakdown:
    base = bot.chassis.armor + bot.chassis.mobility + bot.weapon.power + bot.weapon.reach
    features = len(bot.features) * FEATURE_WEIGHT
    actions = len(bot.actions) * ACTION_WEIGHT
    reactions = len(bot.reactions) * REACTION_WEIGHT
    return ScoreBreakdown(base=base, features=features, actions=actions, reactions=reactions)


def score_table(bots: Iterable[BotSpec]) -> Dict[str, ScoreBreakdown]:
    return {bot.name: score_bot(bot) for bot in bots}


@dataclass(frozen=True)
class RangeCheck:
    min_score: float
    max_score: float
    ratio: float
    allowed_ratio: float

    @property
    def ok(self) -> bool:
        return self.ratio <= self.allowed_ratio


def check_score_range(scores: Iterable[ScoreBreakdown], allowed_ratio: float) -> RangeCheck:
    values = [score.total for score in scores]
    if not values:
        return RangeCheck(min_score=0, max_score=0, ratio=1.0, allowed_ratio=allowed_ratio)
    min_score = min(values)
    max_score = max(values)
    ratio = max_score / min_score if min_score > 0 else float("inf")
    return RangeCheck(min_score=min_score, max_score=max_score, ratio=ratio, allowed_ratio=allowed_ratio)


def normalize_scores(scores: Dict[str, ScoreBreakdown]) -> Dict[str, float]:
    totals = {name: breakdown.total for name, breakdown in scores.items()}
    if not totals:
        return {}
    avg = sum(totals.values()) / len(totals)
    return {name: (avg / total) if total > 0 else 1.0 for name, total in totals.items()}

