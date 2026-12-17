# Battle Bot

JSON-driven battle bot simulator inspired by the BattleBots show.

## Quick start

1. Create a virtual environment and install dependencies.
2. Run a battle against the sample bots in `battle/`.

```sh
python -m venv .venv
. .venv/bin/activate
pip install -e .
python -m battle_bot.cli --bots ./battle --seed 42
```

## 2D renderer

Render a single match in a simple 2D arena view:

```sh
python -m battle_bot.render_cli --bots ./battle --auto-balance
```

Matplotlib renderer (no Tk dependency):

```sh
python -m battle_bot.render_mpl_cli --bots ./battle --auto-balance
```

Headless trace (no window):

```sh
python -m battle_bot.render_mpl_cli --bots ./battle --auto-balance --headless
```

## Bot JSON spec

See `schemas/bot.schema.json` for the JSON Schema and `battle/*.json` for examples.

Key ideas:
- Each bot defines chassis, weapon, features, actions, and reactions.
- Each feature/action/reaction increases the bot score.
- The engine checks that bot scores are in the same range (or auto-balances).

## CLI

```sh
python -m battle_bot.cli --help
```

## Notes

- The simulator is deterministic with a seed.
- Extend `battle_bot/scoring.py` and `battle_bot/engine.py` to add new actions.
