from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

from battle_bot.scoring import ScoreBreakdown
from battle_bot.spec import BotSpec


ARENA_MIN = 0.0
ARENA_MAX = 100.0
EDGE_OFFSET = 5.0
RANGE_SCALE = 1.0
ESCAPE_MARGIN = 0.0


@dataclass
class BotState:
    bot: BotSpec
    health: float
    energy: float
    position: float


@dataclass
class FightResult:
    winner: str
    rounds: int
    summary: List[str]
    judge_scores: Dict[str, Dict[str, float]]
    events: List[str]


def initial_health(bot: BotSpec) -> float:
    return 100 + bot.chassis.armor * 5


def initial_energy(bot: BotSpec) -> float:
    return 50 + bot.chassis.mobility * 2


def initial_position(bot: BotSpec, side: str) -> float:
    if side == "left":
        return ARENA_MIN + EDGE_OFFSET
    if side == "right":
        return ARENA_MAX - EDGE_OFFSET
    raise ValueError(f"Unknown side: {side}")


def damage_roll(attacker: BotState, defender: BotState) -> float:
    aggression = attacker.bot.strategy.aggression / 10
    control = attacker.bot.strategy.control / 10
    action_bonus = 0.2 * len(attacker.bot.actions)
    base = attacker.bot.weapon.power * (0.8 + aggression) + attacker.bot.weapon.reach * 0.3
    accuracy = 0.7 + control * 0.3
    mitigation = defender.bot.chassis.armor * 0.25 + len(defender.bot.reactions) * 0.3
    return max(0.5, base * accuracy + action_bonus - mitigation)


def judge_score(bot: BotSpec, dealt: float, control_ticks: int, aggression_ticks: int) -> Dict[str, float]:
    damage = min(5.0, dealt / 20.0)
    control = min(5.0, control_ticks / 5.0)
    aggression = min(5.0, aggression_ticks / 5.0)
    return {"damage": damage, "control": control, "aggression": aggression}


def move_speed(bot: BotSpec) -> float:
    return 1.0 + bot.chassis.mobility / 5.0


def wants_escape(bot: BotSpec) -> bool:
    return bot.chassis.mobility >= 7 and bot.strategy.risk <= 4


def escape_multiplier(bot: BotSpec) -> float:
    if bot.chassis.weight_class == "light":
        return 1.1
    if bot.chassis.weight_class == "middle":
        return 0.9
    return 0.7


def clamp(value: float, min_value: float, max_value: float) -> float:
    return max(min_value, min(max_value, value))


def move_step(state: BotState, opponent: BotState) -> float:
    direction = -1.0 if opponent.position < state.position else 1.0
    speed = move_speed(state.bot)
    if wants_escape(state.bot):
        direction *= -1.0
        speed *= escape_multiplier(state.bot)
    return state.position + direction * speed


def in_range(attacker: BotState, defender: BotState) -> bool:
    return abs(attacker.position - defender.position) <= attacker.bot.weapon.reach * RANGE_SCALE


def escaped(state: BotState) -> bool:
    if not wants_escape(state.bot):
        return False
    return state.position <= ARENA_MIN + ESCAPE_MARGIN or state.position >= ARENA_MAX - ESCAPE_MARGIN


def simulate_fight(
    bot_a: BotSpec,
    bot_b: BotSpec,
    score_modifiers: Dict[str, float],
    rounds: int,
    ticks_per_round: int,
    verbose: bool = False,
) -> FightResult:
    state_a = BotState(
        bot=bot_a,
        health=initial_health(bot_a),
        energy=initial_energy(bot_a),
        position=initial_position(bot_a, "left"),
    )
    state_b = BotState(
        bot=bot_b,
        health=initial_health(bot_b),
        energy=initial_energy(bot_b),
        position=initial_position(bot_b, "right"),
    )
    summary: List[str] = []
    events: List[str] = []
    a_dealt = 0.0
    b_dealt = 0.0
    a_control = 0
    b_control = 0
    a_aggression = 0
    b_aggression = 0

    for round_index in range(1, rounds + 1):
        summary.append(f"Round {round_index}")
        if verbose:
            events.append(f"Round {round_index} start")
        for tick in range(1, ticks_per_round + 1):
            state_a.position = clamp(move_step(state_a, state_b), ARENA_MIN, ARENA_MAX)
            state_b.position = clamp(move_step(state_b, state_a), ARENA_MIN, ARENA_MAX)
            if verbose:
                events.append(
                    f"  T{tick}: positions {state_a.bot.name}={state_a.position:.1f} "
                    f"{state_b.bot.name}={state_b.position:.1f}"
                )

            if escaped(state_a) or escaped(state_b):
                if verbose:
                    escaper = state_a.bot.name if escaped(state_a) else state_b.bot.name
                    events.append(f"  T{tick}: {escaper} escapes the arena")
                break

            a_initiative = state_a.bot.chassis.mobility + state_a.bot.strategy.control
            b_initiative = state_b.bot.chassis.mobility + state_b.bot.strategy.control
            a_can_hit = in_range(state_a, state_b)
            b_can_hit = in_range(state_b, state_a)

            if a_initiative >= b_initiative and a_can_hit:
                damage = damage_roll(state_a, state_b) * score_modifiers.get(state_a.bot.name, 1.0)
                state_b.health -= damage
                a_dealt += damage
                a_control += 1
                a_aggression += 1
                if verbose:
                    events.append(
                        f"  T{tick}: {state_a.bot.name} hits {state_b.bot.name} "
                        f"for {damage:.1f} (hp {state_b.health:.1f})"
                    )
            elif b_can_hit:
                damage = damage_roll(state_b, state_a) * score_modifiers.get(state_b.bot.name, 1.0)
                state_a.health -= damage
                b_dealt += damage
                b_control += 1
                b_aggression += 1
                if verbose:
                    events.append(
                        f"  T{tick}: {state_b.bot.name} hits {state_a.bot.name} "
                        f"for {damage:.1f} (hp {state_a.health:.1f})"
                    )
            elif verbose:
                events.append(f"  T{tick}: no contact")

            if state_a.health <= 0 or state_b.health <= 0:
                if verbose:
                    events.append("  KO detected")
                break

        summary.append(
            f"  {state_a.bot.name} hp={state_a.health:.1f} | {state_b.bot.name} hp={state_b.health:.1f}"
        )
        if state_a.health <= 0 or state_b.health <= 0 or escaped(state_a) or escaped(state_b):
            break

    if escaped(state_a) and not escaped(state_b):
        winner = state_a.bot.name
    elif escaped(state_b) and not escaped(state_a):
        winner = state_b.bot.name
    elif state_a.health > state_b.health:
        winner = state_a.bot.name
    elif state_b.health > state_a.health:
        winner = state_b.bot.name
    else:
        winner = "draw"

    judge_scores = {
        bot_a.name: judge_score(bot_a, a_dealt, a_control, a_aggression),
        bot_b.name: judge_score(bot_b, b_dealt, b_control, b_aggression),
    }

    if winner == "draw":
        total_a = sum(judge_scores[bot_a.name].values())
        total_b = sum(judge_scores[bot_b.name].values())
        if total_a > total_b:
            winner = bot_a.name
        elif total_b > total_a:
            winner = bot_b.name

    return FightResult(
        winner=winner,
        rounds=rounds,
        summary=summary,
        judge_scores=judge_scores,
        events=events,
    )


def tournament(bots: List[BotSpec], modifiers: Dict[str, float]) -> List[Tuple[str, str, FightResult]]:
    results: List[Tuple[str, str, FightResult]] = []
    for i in range(len(bots)):
        for j in range(i + 1, len(bots)):
            result = simulate_fight(bots[i], bots[j], modifiers, rounds=3, ticks_per_round=10)
            results.append((bots[i].name, bots[j].name, result))
    return results

