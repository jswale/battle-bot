from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class Chassis:
    weight_class: str
    armor: int
    mobility: int


@dataclass(frozen=True)
class Weapon:
    type: str
    power: int
    reach: int


@dataclass(frozen=True)
class Strategy:
    aggression: int
    control: int
    risk: int


@dataclass(frozen=True)
class BotSpec:
    version: str
    name: str
    chassis: Chassis
    weapon: Weapon
    features: List[Dict[str, Any]]
    actions: List[Dict[str, Any]]
    reactions: List[Dict[str, Any]]
    strategy: Strategy


def parse_bot_spec(data: Dict[str, Any]) -> BotSpec:
    chassis = Chassis(**data["chassis"])
    weapon = Weapon(**data["weapon"])
    strategy = Strategy(**data["strategy"])
    return BotSpec(
        version=data["version"],
        name=data["name"],
        chassis=chassis,
        weapon=weapon,
        features=list(data.get("features", [])),
        actions=list(data.get("actions", [])),
        reactions=list(data.get("reactions", [])),
        strategy=strategy,
    )

