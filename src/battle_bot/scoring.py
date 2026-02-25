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


FEATURE_WEIGHT = 1.6
FEATURE_DETAIL_BONUS = 0.5
ACTION_WEIGHT = 1.2
ACTION_ENERGY_WEIGHT = 0.25
ACTION_EFFECT_WEIGHT = 0.6
REACTION_WEIGHT = 1.0
REACTION_TRIGGER_WEIGHT = 0.6
REACTION_EFFECT_WEIGHT = 0.4


def score_bot(bot: BotSpec) -> ScoreBreakdown:
    base = bot.chassis.armor + bot.chassis.mobility + bot.weapon.power + bot.weapon.reach
    feature_details = sum(1 for feature in bot.features if feature.get("description"))
    features = len(bot.features) * FEATURE_WEIGHT + feature_details * FEATURE_DETAIL_BONUS
    action_energy = sum(action.get("energy_cost", 0) for action in bot.actions)
    action_effects = {action.get("effect") for action in bot.actions if action.get("effect")}
    actions = (
        len(bot.actions) * ACTION_WEIGHT
        + action_energy * ACTION_ENERGY_WEIGHT
        + len(action_effects) * ACTION_EFFECT_WEIGHT
    )
    reaction_triggers = {reaction.get("trigger") for reaction in bot.reactions if reaction.get("trigger")}
    reaction_effects = {reaction.get("effect") for reaction in bot.reactions if reaction.get("effect")}
    reactions = (
        len(bot.reactions) * REACTION_WEIGHT
        + len(reaction_triggers) * REACTION_TRIGGER_WEIGHT
        + len(reaction_effects) * REACTION_EFFECT_WEIGHT
    )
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
