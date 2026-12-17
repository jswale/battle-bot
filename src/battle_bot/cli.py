from __future__ import annotations

import argparse
import json
import pathlib
from typing import Dict, List

from jsonschema import Draft202012Validator

from battle_bot.engine import simulate_fight, simulate_ffa, tournament
from battle_bot.scoring import check_score_range, normalize_scores, score_table
from battle_bot.spec import BotSpec, parse_bot_spec


def load_schema(schema_path: pathlib.Path) -> Dict:
    with schema_path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_bot(data: Dict, schema: Dict, source: pathlib.Path) -> None:
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(data), key=lambda error: error.path)
    if errors:
        details = "\n".join(f"- {list(error.path)}: {error.message}" for error in errors)
        raise ValueError(f"Invalid bot spec {source.name}:\n{details}")


def load_bots(bots_dir: pathlib.Path, schema: Dict) -> List[BotSpec]:
    bots: List[BotSpec] = []
    for path in sorted(bots_dir.glob("*.json")):
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        validate_bot(data, schema, path)
        bots.append(parse_bot_spec(data))
    if not bots:
        raise ValueError(f"No bot files found in {bots_dir}")
    return bots


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Battle Bot Simulator")
    parser.add_argument("--bots", required=True, help="Folder containing bot JSON files")
    parser.add_argument("--schema", default="schemas/bot.schema.json", help="Path to JSON schema")
    parser.add_argument("--seed", type=int, default=1, help="Random seed (reserved for future use)")
    parser.add_argument("--max-score-ratio", type=float, default=1.3, help="Max allowed score ratio")
    parser.add_argument("--auto-balance", action="store_true", help="Normalize scores if out of range")
    parser.add_argument("--tournament", action="store_true", help="Run round-robin tournament")
    parser.add_argument("--duel", action="store_true", help="Run a two-bot duel using the first two bots")
    parser.add_argument("--verbose", action="store_true", help="Print detailed per-tick match log")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    bots_dir = pathlib.Path(args.bots)
    schema = load_schema(pathlib.Path(args.schema))
    bots = load_bots(bots_dir, schema)

    scores = score_table(bots)
    range_check = check_score_range(scores.values(), allowed_ratio=args.max_score_ratio)
    if not range_check.ok and not args.auto_balance:
        raise SystemExit(
            "Bot scores out of range. "
            f"min={range_check.min_score:.2f} max={range_check.max_score:.2f} "
            f"ratio={range_check.ratio:.2f} allowed={range_check.allowed_ratio:.2f}. "
            "Use --auto-balance to normalize."
        )

    modifiers = normalize_scores(scores) if args.auto_balance else {name: 1.0 for name in scores}

    if args.tournament:
        results = tournament(bots, modifiers)
        for bot_a, bot_b, result in results:
            print(f"{bot_a} vs {bot_b}: winner={result.winner}")
        return

    if len(bots) < 2:
        raise SystemExit("Need at least two bots to fight")

    if args.duel:
        result = simulate_fight(bots[0], bots[1], modifiers, rounds=3, ticks_per_round=10, verbose=args.verbose)
        print(f"{bots[0].name} vs {bots[1].name}")
    else:
        result = simulate_ffa(bots, modifiers, rounds=3, ticks_per_round=10, verbose=args.verbose)
        print("Free-for-all:")
        print(", ".join(bot.name for bot in bots))

    for line in result.summary:
        print(line)
    if args.verbose and result.events:
        print("Match log:")
        for line in result.events:
            print(line)
    print("Judge scores:")
    for name, scores in result.judge_scores.items():
        total = sum(scores.values())
        print(
            f"- {name}: damage={scores['damage']:.1f} control={scores['control']:.1f} "
            f"aggression={scores['aggression']:.1f} total={total:.1f}"
        )
    print(f"Winner: {result.winner}")


if __name__ == "__main__":
    main()

