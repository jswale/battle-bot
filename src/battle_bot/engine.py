from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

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
    position: Tuple[float, float]


@dataclass
class FightResult:
    winner: str
    rounds: int
    summary: List[str]
    judge_scores: Dict[str, Dict[str, float]]
    events: List[str]


@dataclass
class Frame:
    round_index: int
    tick: int
    positions: Dict[str, Tuple[float, float]]
    healths: Dict[str, float]
    events: List[str]
    highlights: Dict[str, str]


def initial_health(bot: BotSpec) -> float:
    return 100 + bot.chassis.armor * 5


def initial_energy(bot: BotSpec) -> float:
    return 50 + bot.chassis.mobility * 2


def _perimeter_point(index: int, total: int) -> Tuple[float, float]:
    side = ARENA_MAX - ARENA_MIN
    if total <= 0 or side <= 0:
        return (ARENA_MIN + EDGE_OFFSET, ARENA_MIN + EDGE_OFFSET)
    perimeter = 4 * side
    step = perimeter / total
    dist = step * index
    if dist < side:
        x = ARENA_MIN + dist
        y = ARENA_MIN
    elif dist < 2 * side:
        x = ARENA_MAX
        y = ARENA_MIN + (dist - side)
    elif dist < 3 * side:
        x = ARENA_MAX - (dist - 2 * side)
        y = ARENA_MAX
    else:
        x = ARENA_MIN
        y = ARENA_MAX - (dist - 3 * side)

    if x <= ARENA_MIN:
        x = ARENA_MIN + EDGE_OFFSET
    elif x >= ARENA_MAX:
        x = ARENA_MAX - EDGE_OFFSET
    if y <= ARENA_MIN:
        y = ARENA_MIN + EDGE_OFFSET
    elif y >= ARENA_MAX:
        y = ARENA_MAX - EDGE_OFFSET
    return (x, y)


def spawn_positions(bots: List[BotSpec]) -> Dict[str, Tuple[float, float]]:
    return {bot.name: _perimeter_point(index, len(bots)) for index, bot in enumerate(bots)}


def damage_roll(attacker: BotState, defender: BotState) -> float:
    aggression = attacker.bot.strategy.aggression / 10
    control = attacker.bot.strategy.control / 10
    action_bonus = 0.2 * len(attacker.bot.actions)
    base = attacker.bot.weapon.power * (0.8 + aggression) + attacker.bot.weapon.reach * 0.3
    accuracy = 0.7 + control * 0.3
    mitigation = defender.bot.chassis.armor * 0.25 + len(defender.bot.reactions) * 0.3
    return max(0.5, base * accuracy + action_bonus - mitigation)


def judge_score(dealt: float, control_ticks: int, aggression_ticks: int) -> Dict[str, float]:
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


def _vector(from_pos: Tuple[float, float], to_pos: Tuple[float, float]) -> Tuple[float, float, float]:
    dx = to_pos[0] - from_pos[0]
    dy = to_pos[1] - from_pos[1]
    dist_sq = dx * dx + dy * dy
    return dx, dy, dist_sq


def _distance(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    dx = a[0] - b[0]
    dy = a[1] - b[1]
    return (dx * dx + dy * dy) ** 0.5


def move_step(state: BotState, target: BotState, escape: bool) -> Tuple[float, float]:
    dx, dy, dist_sq = _vector(state.position, target.position)
    if dist_sq == 0:
        return state.position
    dist = dist_sq ** 0.5
    direction = -1.0 if escape else 1.0
    speed = move_speed(state.bot)
    if escape:
        speed *= escape_multiplier(state.bot)
    new_x = state.position[0] + direction * speed * (dx / dist)
    new_y = state.position[1] + direction * speed * (dy / dist)
    return (
        clamp(new_x, ARENA_MIN, ARENA_MAX),
        clamp(new_y, ARENA_MIN, ARENA_MAX),
    )


def in_range(attacker: BotState, defender: BotState) -> bool:
    return _distance(attacker.position, defender.position) <= attacker.bot.weapon.reach * RANGE_SCALE


def escaped(state: BotState) -> bool:
    if not wants_escape(state.bot):
        return False
    x, y = state.position
    return (
        x <= ARENA_MIN + ESCAPE_MARGIN
        or x >= ARENA_MAX - ESCAPE_MARGIN
        or y <= ARENA_MIN + ESCAPE_MARGIN
        or y >= ARENA_MAX - ESCAPE_MARGIN
    )


def _simulate(
    bots: List[BotSpec],
    score_modifiers: Dict[str, float],
    rounds: int,
    ticks_per_round: int,
    verbose: bool,
    with_trace: bool,
) -> Tuple[FightResult, List[Frame]]:
    positions = spawn_positions(bots)
    states = {
        bot.name: BotState(
            bot=bot,
            health=initial_health(bot),
            energy=initial_energy(bot),
            position=positions[bot.name],
        )
        for bot in bots
    }
    summary: List[str] = []
    events: List[str] = []
    frames: List[Frame] = []

    dealt: Dict[str, float] = {bot.name: 0.0 for bot in bots}
    control: Dict[str, int] = {bot.name: 0 for bot in bots}
    aggression: Dict[str, int] = {bot.name: 0 for bot in bots}

    round_index = 0
    while True:
        alive = [name for name, state in states.items() if state.health > 0]
        if len(alive) <= 1:
            break
        round_index += 1
        if round_index == rounds + 1:
            summary.append("Sudden death")

        summary.append(f"Round {round_index}")
        if verbose:
            events.append(f"Round {round_index} start")

        for tick in range(1, ticks_per_round + 1):
            alive = [name for name, state in states.items() if state.health > 0]
            if len(alive) <= 1:
                break

            new_positions: Dict[str, Tuple[float, float]] = {}
            for name in alive:
                state = states[name]
                targets = [states[target] for target in alive if target != name]
                if not targets:
                    new_positions[name] = state.position
                    continue
                target = min(targets, key=lambda other: _distance(state.position, other.position))
                escape = wants_escape(state.bot)
                new_positions[name] = move_step(state, target, escape=escape)

            for name in alive:
                states[name].position = new_positions[name]

            frame_events: List[str] = []
            highlights: Dict[str, str] = {}

            attack_order: List[Tuple[int, str, str]] = []
            for name in alive:
                state = states[name]
                targets = [states[target] for target in alive if target != name]
                if not targets:
                    continue
                target = min(targets, key=lambda other: _distance(state.position, other.position))
                if in_range(state, target):
                    initiative = state.bot.chassis.mobility + state.bot.strategy.control
                    attack_order.append((initiative, name, target.bot.name))

            attack_order.sort(key=lambda item: (-item[0], item[1]))
            for _, attacker_name, target_name in attack_order:
                attacker = states.get(attacker_name)
                target = states.get(target_name)
                if attacker is None or target is None:
                    continue
                if attacker.health <= 0 or target.health <= 0:
                    continue
                if not in_range(attacker, target):
                    continue

                damage = damage_roll(attacker, target) * score_modifiers.get(attacker_name, 1.0)
                target.health -= damage
                dealt[attacker_name] += damage
                control[attacker_name] += 1
                aggression[attacker_name] += 1

                frame_events.append(f"{attacker_name} hits {target_name} for {damage:.1f}")
                highlights[attacker_name] = "#00e676"
                highlights[target_name] = "#e53935"

                if target.health <= 0:
                    frame_events.append(f"{target_name} KO")
                    highlights[target_name] = "#ff5252"

            if verbose and frame_events:
                for entry in frame_events:
                    events.append(f"  T{tick}: {entry}")

            if with_trace:
                frames.append(
                    Frame(
                        round_index=round_index,
                        tick=tick,
                        positions={n: s.position for n, s in states.items()},
                        healths={n: s.health for n, s in states.items()},
                        events=frame_events,
                        highlights=highlights,
                    )
                )

            if len([name for name, state in states.items() if state.health > 0]) <= 1:
                break

        summary.append(
            "  hp: " + ", ".join(f"{name}={states[name].health:.1f}" for name in states)
        )

    alive = [name for name, state in states.items() if state.health > 0]
    winner = alive[0] if len(alive) == 1 else "draw"

    judge_scores = {name: judge_score(dealt[name], control[name], aggression[name]) for name in states}

    return (
        FightResult(
            winner=winner,
            rounds=round_index,
            summary=summary,
            judge_scores=judge_scores,
            events=events,
        ),
        frames,
    )


def simulate_fight(
    bot_a: BotSpec,
    bot_b: BotSpec,
    score_modifiers: Dict[str, float],
    rounds: int,
    ticks_per_round: int,
    verbose: bool = False,
) -> FightResult:
    return _simulate(
        [bot_a, bot_b],
        score_modifiers,
        rounds,
        ticks_per_round,
        verbose=verbose,
        with_trace=False,
    )[0]


def simulate_fight_with_trace(
    bot_a: BotSpec,
    bot_b: BotSpec,
    score_modifiers: Dict[str, float],
    rounds: int,
    ticks_per_round: int,
) -> Tuple[FightResult, List[Frame]]:
    return _simulate(
        [bot_a, bot_b],
        score_modifiers,
        rounds,
        ticks_per_round,
        verbose=False,
        with_trace=True,
    )


def simulate_ffa(
    bots: List[BotSpec],
    score_modifiers: Dict[str, float],
    rounds: int,
    ticks_per_round: int,
    verbose: bool = False,
) -> FightResult:
    return _simulate(
        bots,
        score_modifiers,
        rounds,
        ticks_per_round,
        verbose=verbose,
        with_trace=False,
    )[0]


def simulate_ffa_with_trace(
    bots: List[BotSpec],
    score_modifiers: Dict[str, float],
    rounds: int,
    ticks_per_round: int,
) -> Tuple[FightResult, List[Frame]]:
    return _simulate(
        bots,
        score_modifiers,
        rounds,
        ticks_per_round,
        verbose=False,
        with_trace=True,
    )


def tournament(bots: List[BotSpec], modifiers: Dict[str, float]) -> List[Tuple[str, str, FightResult]]:
    results: List[Tuple[str, str, FightResult]] = []
    for i in range(len(bots)):
        for j in range(i + 1, len(bots)):
            result = simulate_fight(bots[i], bots[j], modifiers, rounds=3, ticks_per_round=10)
            results.append((bots[i].name, bots[j].name, result))
    return results
