"""Settings from the environment. The key is never part of repr() or any message."""
import os
from dataclasses import dataclass, field
from urllib.parse import urlparse

DEFAULT_URL = "http://127.0.0.1:8000"
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")


class ConfigError(Exception):
    pass


def _flag(env, name: str) -> bool:
    return (env.get(name) or "").strip().lower() in ("1", "true", "yes")


def check_url(url: str) -> str:
    try:
        u = urlparse(url)
        host, _ = u.hostname, u.port
    except ValueError:
        raise ConfigError("HALRADAR_API_URL is not a valid URL.") from None
    if u.scheme not in ("http", "https") or not host or u.username or u.password:
        raise ConfigError("HALRADAR_API_URL must be http(s)://host[:port] with no credentials.")
    if u.scheme == "http" and host not in LOCAL_HOSTS:  # exact host match, never a prefix
        raise ConfigError("HALRADAR_API_URL must use https unless the host is localhost, 127.0.0.1 or ::1.")
    return url.rstrip("/")


@dataclass(frozen=True)
class Config:
    api_key: str | None = field(default=None, repr=False)
    api_url: str = DEFAULT_URL
    timeout: float = 10.0
    registry_check: bool = False
    require_elicitation: bool = False

    @classmethod
    def from_env(cls, env=None) -> "Config":
        env = os.environ if env is None else env
        try:
            timeout = float(env.get("HALRADAR_TIMEOUT_SECONDS") or 10)
        except ValueError:
            raise ConfigError("HALRADAR_TIMEOUT_SECONDS must be a number.") from None
        if not 0 < timeout <= 120:
            raise ConfigError("HALRADAR_TIMEOUT_SECONDS must be between 0 and 120.")
        return cls(
            api_key=(env.get("HALRADAR_API_KEY") or "").strip() or None,
            api_url=check_url((env.get("HALRADAR_API_URL") or DEFAULT_URL).strip()),
            timeout=timeout,
            registry_check=_flag(env, "HALRADAR_REGISTRY_CHECK"),
            require_elicitation=_flag(env, "HALRADAR_REQUIRE_ELICITATION"),
        )
