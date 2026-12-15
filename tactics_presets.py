"""Persistent tactical presets (Stage 2).

A preset bundles a formation name, a ``TacticsConfig`` (team mentality /
tempo / pressing / transition / focus / opposition instructions…),
per-player roles and per-player instructions. Presets are unlimited and
stored as JSON under ``~/Documents/FootballGameSaves/TacticsPresets.json``
so they survive restarts and are shared by the career/TUI flows.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from spatial_engine import TacticsConfig
from tui.pitch_view import FORMATIONS


def presets_path() -> Path:
    return Path.home() / "Documents" / "FootballGameSaves" / "TacticsPresets.json"


@dataclass
class TacticalPreset:
    name: str
    formation: str = "4-3-3"
    tactics: dict = field(default_factory=dict)          # TacticsConfig fields
    roles: dict = field(default_factory=dict)            # XI idx (str) -> role or [role, duty]
    instructions: dict = field(default_factory=dict)     # XI idx or player name -> instructions

    def to_dict(self) -> dict:
        return {"name": self.name, "formation": self.formation,
                "tactics": dict(self.tactics), "roles": dict(self.roles),
                "instructions": {k: dict(v) for k, v in self.instructions.items()}}

    @classmethod
    def from_dict(cls, data: dict) -> "TacticalPreset":
        return cls(name=str(data.get("name", "Untitled")),
                   formation=str(data.get("formation", "4-3-3")),
                   tactics=dict(data.get("tactics") or {}),
                   roles=dict(data.get("roles") or {}),
                   instructions={k: dict(v) for k, v in (data.get("instructions") or {}).items()})

    def validate(self) -> list[str]:
        errors = []
        if not self.name.strip():
            errors.append("preset name is empty")
        if self.formation not in FORMATIONS:
            errors.append(f"unknown formation: {self.formation}")
        allowed = set(TacticsConfig.__dataclass_fields__)
        for key in self.tactics:
            if key not in allowed:
                errors.append(f"unknown tactics field: {key}")
        return errors

    def config(self) -> TacticsConfig:
        return TacticsConfig.from_dict(self.tactics)

    def apply_to(self, match, side: str) -> None:
        match.apply_tactics(side, self.config(), self.roles, self.instructions)


def load_presets(path: Path | None = None) -> dict[str, dict]:
    p = path or presets_path()
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if isinstance(data, dict) and "presets" in data:
        data = data["presets"]
    if not isinstance(data, dict):
        return {}
    return {str(k): v for k, v in data.items() if isinstance(v, dict)}


def save_preset(preset: TacticalPreset, path: Path | None = None) -> Path:
    errors = preset.validate()
    if errors:
        raise ValueError("; ".join(errors))
    p = path or presets_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    data = load_presets(p)
    data[preset.name] = preset.to_dict()
    p.write_text(json.dumps({"presets": data}, indent=2, ensure_ascii=False),
                 encoding="utf-8")
    return p


def delete_preset(name: str, path: Path | None = None) -> bool:
    p = path or presets_path()
    data = load_presets(p)
    if name not in data:
        return False
    del data[name]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"presets": data}, indent=2, ensure_ascii=False),
                 encoding="utf-8")
    return True


def get_preset(name: str, path: Path | None = None) -> TacticalPreset | None:
    data = load_presets(path).get(name)
    return TacticalPreset.from_dict(data) if data else None
