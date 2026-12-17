from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from battle_bot.engine import ARENA_MAX, ARENA_MIN, Frame
from battle_bot.spec import BotSpec


@dataclass
class RenderConfig:
    width: int = 900
    height: int = 420
    margin: int = 30
    tick_ms: int = 120


def _arena_square(config: RenderConfig) -> Tuple[float, float, float]:
    side = min(config.width, config.height) - 2 * config.margin
    left = (config.width - side) / 2
    top = (config.height - side) / 2
    return left, top, side


def _map_position(value: float, start: float, side: float) -> float:
    span = ARENA_MAX - ARENA_MIN
    if span <= 0:
        return float(start)
    normalized = (value - ARENA_MIN) / span
    return start + normalized * side


def _bot_radius(weight_class: str) -> int:
    if weight_class == "light":
        return 12
    if weight_class == "middle":
        return 16
    return 20


def _palette(index: int) -> Tuple[str, str]:
    colors = [
        ("#4dd0e1", "#1a7f8c"),
        ("#ffb74d", "#a35f0a"),
        ("#81c784", "#2e7d32"),
        ("#ba68c8", "#6a1b9a"),
        ("#e57373", "#b71c1c"),
        ("#64b5f6", "#0d47a1"),
    ]
    return colors[index % len(colors)]


def render_fight(
    bots: List[BotSpec],
    frames: List[Frame],
    config: RenderConfig,
    size_map: Optional[Dict[str, int]] = None,
) -> None:
    try:
        import tkinter as tk
    except ModuleNotFoundError as exc:
        raise SystemExit(
            "tkinter is not available in this Python build. "
            "Install a Python with Tk support or use --headless."
        ) from exc

    root = tk.Tk()
    root.title("Battle Bot Arena")
    canvas = tk.Canvas(root, width=config.width, height=config.height, bg="#111")
    canvas.pack()

    left, top, side = _arena_square(config)
    canvas.create_rectangle(
        left,
        top,
        left + side,
        top + side,
        outline="#444",
        fill="#1c1c1c",
    )

    if size_map is None:
        size_map = {}

    bot_ids: Dict[str, int] = {}
    bot_radius: Dict[str, int] = {}
    bot_outline: Dict[str, str] = {}

    for index, bot in enumerate(bots):
        fill, outline = _palette(index)
        radius = size_map.get(bot.name, _bot_radius(bot.chassis.weight_class))
        bot_radius[bot.name] = radius
        bot_outline[bot.name] = outline
        bot_ids[bot.name] = canvas.create_oval(0, 0, 0, 0, fill=fill, outline=outline, width=2)

    hud = canvas.create_text(
        config.width // 2,
        config.margin // 2,
        fill="#ddd",
        font=("Helvetica", 12),
        text="",
    )

    def draw_frame(index: int) -> None:
        if index >= len(frames):
            return
        frame = frames[index]
        for bot in bots:
            pos = frame.positions.get(bot.name)
            if pos is None:
                continue
            x = _map_position(pos[0], left, side)
            y = _map_position(pos[1], top, side)
            radius = bot_radius[bot.name]
            canvas.coords(
                bot_ids[bot.name],
                x - radius,
                y - radius,
                x + radius,
                y + radius,
            )

            outline = frame.highlights.get(bot.name, bot_outline[bot.name])
            canvas.itemconfigure(bot_ids[bot.name], outline=outline)

        event_text = " | ".join(frame.events) if frame.events else ""
        canvas.itemconfigure(
            hud,
            text=f"Round {frame.round_index} | Tick {frame.tick} | {event_text}",
        )

        root.after(config.tick_ms, lambda: draw_frame(index + 1))

    draw_frame(0)
    root.mainloop()
