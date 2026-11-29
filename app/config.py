import os
import re
from dataclasses import dataclass
from pathlib import Path


class ConfigurationError(RuntimeError):
    pass


@dataclass(frozen=True)
class DatabricksSettings:
    host: str
    http_path: str
    token: str
    ca_bundle: str | None = None


def _from_connection_file(path: Path) -> DatabricksSettings:
    if not path.is_file():
        raise ConfigurationError(
            "Configure DATABRICKS_HOST, DATABRICKS_HTTP_PATH, and DATABRICKS_TOKEN."
        )

    lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
    values: dict[str, str] = {}
    if lines:
        first = lines[0].lstrip("\ufeff")
        for separator in (":", "="):
            if separator in first:
                key, value = first.split(separator, 1)
                if key.strip().lower() in {"hostname", "host", "server_hostname"}:
                    values["host"] = value.strip()
                break

    remaining = [line for line in lines[1:] if line]
    if len(remaining) >= 2:
        http_path_start = remaining[0].find("/sql/")
        if http_path_start >= 0:
            values["http_path"] = remaining[0][http_path_start:].strip()
        token_match = re.search(r"(dapi[A-Za-z0-9_-]+|[A-Za-z0-9_-]{20,})", remaining[1])
        if token_match:
            values["token"] = token_match.group(1)

    if not all(values.get(key) for key in ("host", "http_path", "token")):
        raise ConfigurationError(
            "Connection details must contain a hostname line followed by the HTTP path and token."
        )

    return DatabricksSettings(
        host=values["host"],
        http_path=values["http_path"],
        token=values["token"],
    )


def get_databricks_settings() -> DatabricksSettings:
    env_values = {
        "host": os.getenv("DATABRICKS_HOST", "").strip(),
        "http_path": os.getenv("DATABRICKS_HTTP_PATH", "").strip(),
        "token": os.getenv("DATABRICKS_TOKEN", "").strip(),
    }

    if any(env_values.values()):
        if not all(env_values.values()):
            raise ConfigurationError(
                "Set all three Databricks environment variables or none of them."
            )
        return DatabricksSettings(
            **env_values,
            ca_bundle=os.getenv("DATABRICKS_CA_BUNDLE") or None,
        )

    settings = _from_connection_file(
        Path(__file__).resolve().parents[1] / "Connection details.txt"
    )
    return DatabricksSettings(
        host=settings.host,
        http_path=settings.http_path,
        token=settings.token,
        ca_bundle=os.getenv("DATABRICKS_CA_BUNDLE") or None,
    )

