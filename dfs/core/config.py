from __future__ import annotations

import os
import pathlib
import tempfile
import tomllib
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, Field

from dfs.core.exceptions import ConfigError


class DfsConfig(BaseModel):
    log_level: str = Field(default="INFO")
    log_format: str = Field(default="console")
    adb_path: str | None = Field(default=None)
    rate_limit_per_device: int = Field(default=10, description="Operations per second per device")
    rate_limit_global: int = Field(default=50, description="Operations per second globally")
    active_case_id: str | None = Field(default=None)
    active_case_dir: str | None = Field(default=None)


@dataclass(frozen=True)
class LoadedConfig:
    config: DfsConfig
    path: pathlib.Path | None


def _candidate_config_paths() -> list[pathlib.Path]:
    home = pathlib.Path.home()
    return [
        pathlib.Path.cwd() / "dfs.toml",
        home / ".config" / "dfs" / "dfs.toml",
        home / ".dfs.toml",
        pathlib.Path("/etc/dfs.toml"),
    ]


def _candidate_legacy_paths() -> list[pathlib.Path]:
    home = pathlib.Path.home()
    return [
        pathlib.Path.cwd() / "dfs.conf",
        home / ".config" / "dfs" / "dfs.conf",
        home / ".dfs.conf",
        pathlib.Path("/etc/dfs.conf"),
    ]


def _parse_legacy_kv(text: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        key = k.strip().lower()
        val = v.strip().strip("'").strip('"')
        out[key] = val
    return out


def load_config() -> LoadedConfig:
    override = os.environ.get("DFS_CONFIG")
    if override:
        path = pathlib.Path(override).expanduser()
        if not path.exists():
            raise ConfigError(f"DFS_CONFIG points to missing file: {path}")
        return LoadedConfig(config=_load_from_path(path), path=path)

    for path in _candidate_config_paths():
        if path.exists():
            return LoadedConfig(config=_load_from_path(path), path=path)

    for path in _candidate_legacy_paths():
        if path.exists():
            data = _parse_legacy_kv(path.read_text(encoding="utf-8"))
            mapped = {
                "log_level": data.get("log_level") or data.get("loglevel"),
                "log_format": data.get("log_format") or data.get("logformat"),
                "adb_path": data.get("adb_path") or data.get("adb"),
            }
            cleaned = {k: v for k, v in mapped.items() if v is not None}
            return LoadedConfig(config=DfsConfig.model_validate(cleaned), path=path)

    return LoadedConfig(config=DfsConfig(), path=None)


def save_config(
    config: DfsConfig,
    path: pathlib.Path,
    *,
    create_parent: bool = True,
) -> pathlib.Path:
    """Atomically write a ``dfs.toml`` config using the engine schema."""
    if path.suffix.lower() != ".toml":
        raise ConfigError(f"Config persistence requires a TOML path: {path}")
    if create_parent:
        path.parent.mkdir(parents=True, exist_ok=True)

    values = config.model_dump(exclude_none=True)
    lines = ["[dfs]"]
    for key, value in values.items():
        if isinstance(value, bool):
            encoded = "true" if value else "false"
        elif isinstance(value, str):
            encoded = _toml_string(value)
        else:
            encoded = str(value)
        lines.append(f"{key} = {encoded}")
    lines.append("")
    payload = "\n".join(lines)

    temporary: pathlib.Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
        ) as handle:
            handle.write(payload)
            temporary = pathlib.Path(handle.name)
        os.replace(temporary, path)
    except OSError as exc:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise ConfigError(f"Unable to save config: {path}") from exc
    return path


def _toml_string(value: str) -> str:
    """Encode a string as a TOML basic string."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _load_from_path(path: pathlib.Path) -> DfsConfig:
    if path.suffix == ".toml":
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and "dfs" in data and isinstance(data["dfs"], dict):
            data = data["dfs"]
        if not isinstance(data, dict):
            raise ConfigError(f"Invalid TOML config structure in {path}")
        return DfsConfig.model_validate(data)

    data = _parse_legacy_kv(path.read_text(encoding="utf-8"))
    mapped = {
        "log_level": data.get("log_level") or data.get("loglevel"),
        "log_format": data.get("log_format") or data.get("logformat"),
        "adb_path": data.get("adb_path") or data.get("adb"),
    }
    cleaned = {key: value for key, value in mapped.items() if value is not None}
    return DfsConfig.model_validate(cleaned)
