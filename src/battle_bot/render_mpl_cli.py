from __future__ import annotations

import argparse
import json
import pathlib
from typing import Dict, List

from jsonschema import Draft202012Validator

from battle_bot.engine import simulate_ffa_with_trace
from battle_bot.render_mpl import RenderConfig, render_fight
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
    parser = argparse.ArgumentParser(description="Battle Bot 2D Renderer (Matplotlib)")
    parser.add_argument("--bots", required=True, help="Folder containing bot JSON files")
    parser.add_argument("--schema", default="schemas/bot.schema.json", help="Path to JSON schema")
    parser.add_argument("--max-score-ratio", type=float, default=1.3, help="Max allowed score ratio")
    parser.add_argument("--auto-balance", action="store_true", help="Normalize scores if out of range")
    parser.add_argument("--speed", type=int, default=120, help="Milliseconds per tick")
    parser.add_argument("--headless", action="store_true", help="Skip UI and print trace summary")
    return parser.parse_args()


def _size_map(bots: List[BotSpec], min_size: float, max_size: float) -> Dict[str, float]:
    scores = score_table(bots)
    totals = {name: breakdown.total for name, breakdown in scores.items()}
    if not totals:
        return {}
    min_score = min(totals.values())
    max_score = max(totals.values())
    if min_score == max_score:
        mid = (min_size + max_size) / 2.0
        return {name: mid for name in totals}
    return {
        name: min_size + (total - min_score) / (max_score - min_score) * (max_size - min_size)
        for name, total in totals.items()
    }


def main() -> None:
    args = parse_args()
    bots_dir = pathlib.Path(args.bots)
    schema = load_schema(pathlib.Path(args.schema))
    bots = load_bots(bots_dir, schema)

    if len(bots) < 2:
        raise SystemExit("Need at least two bots to fight")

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
    result, frames = simulate_ffa_with_trace(bots, modifiers, rounds=3, ticks_per_round=10)

    if args.headless:
        print(f"winner={result.winner}")
        print(f"frames={len(frames)} rounds={result.rounds}")
        return

    size_map = _size_map(bots, min_size=60.0, max_size=140.0)
    config = RenderConfig(tick_ms=max(10, args.speed))
    render_fight(bots, frames, config, size_map=size_map)


if __name__ == "__main__":
    main()

