from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict

import yaml


class ConfigError(RuntimeError):
    pass


class ConfigLoader:
    def __init__(self, config_dir: str | Path | None = None) -> None:
        self.config_dir = Path(config_dir or os.getenv("ALPHAFORGE_CONFIG_DIR", "configs"))

    def load_yaml(self, name: str) -> Dict[str, Any]:
        path = self.config_dir / name
        if not path.exists():
            raise ConfigError(f"Config file not found: {path}")
        with path.open("r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        if not isinstance(data, dict):
            raise ConfigError(f"Config must be a mapping: {path}")
        return data

    def load_all(self) -> Dict[str, Dict[str, Any]]:
        result: Dict[str, Dict[str, Any]] = {}
        for path in self.config_dir.glob("*.yaml"):
            result[path.stem] = self.load_yaml(path.name)
        return result


def resolve_data_dir(configs: Dict[str, Dict[str, Any]] | None = None) -> Path:
    configs = configs or {}
    env_value = os.getenv("ALPHAFORGE_DATA_DIR")
    configured = env_value or configs.get("competition", {}).get("storage_root") or "/data"
    candidate = Path(configured)
    try:
        candidate.mkdir(parents=True, exist_ok=True)
        test_file = candidate / ".write_test"
        test_file.write_text("ok", encoding="utf-8")
        test_file.unlink(missing_ok=True)
        return candidate
    except OSError:
        fallback = Path(configs.get("competition", {}).get("local_storage_root", "./storage"))
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback
