from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class ReproducibilitySnapshot:
    config_version: str
    git_commit: str | None
    storage_root: str
    model_provider: str
    model_name: str
    deterministic_fallback: bool


class ReproducibilityService:
    def build_snapshot(self, config_version: str = "dev", git_commit: str | None = None, storage_root: str = "/data", model_provider: str = "polza", model_name: str = "unknown", deterministic_fallback: bool = True) -> dict[str, object]:
        return asdict(
            ReproducibilitySnapshot(
                config_version=config_version,
                git_commit=git_commit,
                storage_root=storage_root,
                model_provider=model_provider,
                model_name=model_name,
                deterministic_fallback=deterministic_fallback,
            )
        )
