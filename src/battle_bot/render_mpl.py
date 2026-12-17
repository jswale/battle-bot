from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from battle_bot.engine import ARENA_MAX, ARENA_MIN, Frame
from battle_bot.spec import BotSpec


@dataclass
class RenderConfig:
    width: int = 10
    height: int = 6
    tick_ms: int = 120


def _map_position(value: float) -> float:
    span = ARENA_MAX - ARENA_MIN
    if span <= 0:
        return 0.0
    return (value - ARENA_MIN) / span


def _bot_size(weight_class: str) -> float:
    if weight_class == "light":
        return 70
    if weight_class == "middle":
        return 90
    return 110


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
    size_map: Optional[Dict[str, float]] = None,
) -> None:
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation

    fig, ax = plt.subplots(figsize=(config.width, config.height))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_facecolor("#111")
    ax.set_xticks([])
    ax.set_yticks([])

    arena = plt.Rectangle((0.05, 0.05), 0.9, 0.9, fill=True, color="#1c1c1c", ec="#444")
    ax.add_patch(arena)

    if size_map is None:
        size_map = {}

    dots = []
    outlines: Dict[str, str] = {}
    for index, bot in enumerate(bots):
        fill, outline = _palette(index)
        size = size_map.get(bot.name, _bot_size(bot.chassis.weight_class))
        outlines[bot.name] = outline
        dot = ax.scatter([], [], s=size, c=fill, edgecolors=outline)
        dots.append((bot.name, dot))

    hud = ax.text(
        0.5,
        0.97,
        "",
        color="#ddd",
        ha="center",
        va="top",
        fontsize=10,
        transform=ax.transAxes,
    )

    def update(index: int):
        frame = frames[index]
        for name, dot in dots:
            pos = frame.positions.get(name)
            if pos is None:
                continue
            x = 0.05 + _map_position(pos[0]) * 0.9
            y = 0.05 + _map_position(pos[1]) * 0.9
            dot.set_offsets([[x, y]])
            dot.set_edgecolor(frame.highlights.get(name, outlines[name]))

        event_text = " | ".join(frame.events) if frame.events else ""
        hud.set_text(f"Round {frame.round_index} | Tick {frame.tick} | {event_text}")
        return [dot for _, dot in dots] + [hud]

    interval = max(10, config.tick_ms)
    animation = FuncAnimation(fig, update, frames=len(frames), interval=interval, blit=True, repeat=False)

    def _cleanup(event):
        del animation

    fig.canvas.mpl_connect("close_event", _cleanup)
    plt.show()
