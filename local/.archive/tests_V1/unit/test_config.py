"""The precedence chain and the file rules of docs/reference/config.md."""

from __future__ import annotations

import json
import sys

import pytest

from scrydex_v1.cache import CacheConfig
from scrydex_v1.config import ENVIRONMENT, ScrydexConfig
from scrydex_v1.errors import ConfigError

try:  # the real module, captured before the autouse fixture hides it
    import dotenv
except ImportError:  # pragma: no cover - python-dotenv is optional
    dotenv = None

needs_dotenv = pytest.mark.skipif(dotenv is None, reason="python-dotenv is optional")

CREDENTIALS = {"api_key": "k", "team_id": "t"}


@pytest.fixture(autouse=True)
def no_ambient_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """A developer's own SCRYDEX_* variables must not decide these tests."""
    for variable in ENVIRONMENT.values():
        monkeypatch.delenv(variable, raising=False)
    # resolve() loads .env, which would put straight back what the loop just
    # cleared: run from the repository root, the repository's own .env holds
    # real credentials. A None in sys.modules makes the import fail, which is
    # the branch an installation without python-dotenv takes anyway.
    monkeypatch.setitem(sys.modules, "dotenv", None)


def write(tmp_path, **values) -> str:
    path = tmp_path / "scrydex.json"
    path.write_text(json.dumps(values), encoding="utf-8")
    return str(path)


# --- Precedence, one test per level -----------------------------------------

def test_1_constructor_argument_beats_environment(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("SCRYDEX_PLAN", "from-environment")
    config = ScrydexConfig.resolve(
        file=write(tmp_path, plan="from-file"),
        plan="from-argument",
        **CREDENTIALS,
    )
    assert config.plan == "from-argument"


def test_2_environment_beats_file(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("SCRYDEX_PLAN", "from-environment")
    config = ScrydexConfig.resolve(
        file=write(tmp_path, plan="from-file"),
        **CREDENTIALS,
    )
    assert config.plan == "from-environment"


def test_3_file_beats_default(tmp_path) -> None:
    config = ScrydexConfig.resolve(file=write(tmp_path, timeout=15.0), **CREDENTIALS)
    assert config.timeout == 15.0


def test_4_default_when_nothing_is_given() -> None:
    config = ScrydexConfig.resolve(**CREDENTIALS)
    assert config.timeout == 10.0
    assert config.max_retries == 3
    assert config.allow_overage is False
    assert config.cache == CacheConfig()
    assert config.plan is None
    assert config.base_url == "https://api.scrydex.com"


def test_credentials_come_from_the_environment(monkeypatch) -> None:
    monkeypatch.setenv("SCRYDEX_API_KEY", "env-key")
    monkeypatch.setenv("SCRYDEX_TEAM_ID", "env-team")
    config = ScrydexConfig.resolve()
    assert (config.api_key, config.team_id) == ("env-key", "env-team")


def test_cache_disabled_by_environment(monkeypatch) -> None:
    monkeypatch.setenv("SCRYDEX_CACHE_ENABLED", "false")
    assert ScrydexConfig.resolve(**CREDENTIALS).cache is False


def test_unparseable_cache_flag_names_the_variable(monkeypatch) -> None:
    monkeypatch.setenv("SCRYDEX_CACHE_ENABLED", "perhaps")
    with pytest.raises(ConfigError) as caught:
        ScrydexConfig.resolve(**CREDENTIALS)
    assert caught.value.field == "cache"


def test_cache_path_from_the_environment(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("SCRYDEX_CACHE_PATH", str(tmp_path / "db.sqlite"))
    cache = ScrydexConfig.resolve(**CREDENTIALS).cache
    assert cache == CacheConfig(path=tmp_path / "db.sqlite")


@pytest.mark.parametrize("flag", ["true", None])
def test_the_cache_path_survives_an_unset_or_true_flag(
    monkeypatch, tmp_path, flag: str | None
) -> None:
    monkeypatch.setenv("SCRYDEX_CACHE_PATH", str(tmp_path / "db.sqlite"))
    if flag is not None:
        monkeypatch.setenv("SCRYDEX_CACHE_ENABLED", flag)
    assert ScrydexConfig.resolve(**CREDENTIALS).cache.path == tmp_path / "db.sqlite"


def test_off_is_off_whatever_the_path_says(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("SCRYDEX_CACHE_PATH", str(tmp_path / "db.sqlite"))
    monkeypatch.setenv("SCRYDEX_CACHE_ENABLED", "false")
    assert ScrydexConfig.resolve(**CREDENTIALS).cache is False


def test_the_environment_path_merges_into_the_file_cache_block(
    monkeypatch, tmp_path
) -> None:
    """config.md maps SCRYDEX_CACHE_PATH to cache.path, one key of the block."""
    monkeypatch.setenv("SCRYDEX_CACHE_PATH", str(tmp_path / "db.sqlite"))
    source = write(
        tmp_path,
        cache={
            "path": "./ignored.db",
            "short_ttl": 1800,
            "tier_overrides": {"prices": 60},
        },
    )
    cache = ScrydexConfig.from_file(source, **CREDENTIALS).cache
    assert cache.path == tmp_path / "db.sqlite"
    assert cache.short_ttl == 1800
    assert cache.tier_overrides == {"prices": 60}


# --- Files -------------------------------------------------------------------

def test_unknown_file_key_raises_and_names_the_field(tmp_path) -> None:
    with pytest.raises(ConfigError) as caught:
        ScrydexConfig.from_file(write(tmp_path, tiemout=15.0), **CREDENTIALS)
    assert caught.value.field == "tiemout"
    assert "tiemout" in str(caught.value)


@pytest.mark.parametrize("secret", ["api_key", "team_id"])
def test_a_file_may_not_carry_a_secret(tmp_path, secret: str) -> None:
    with pytest.raises(ConfigError) as caught:
        ScrydexConfig.from_file(write(tmp_path, **{secret: "leaked"}), **CREDENTIALS)
    assert caught.value.field == secret


def test_a_dict_is_accepted_in_place_of_a_file() -> None:
    assert ScrydexConfig.from_file({"timeout": 2.5}, **CREDENTIALS).timeout == 2.5


def test_invalid_json_names_the_path(tmp_path) -> None:
    path = tmp_path / "scrydex.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ConfigError, match="not valid JSON"):
        ScrydexConfig.from_file(str(path), **CREDENTIALS)


def test_a_missing_file_is_an_error(tmp_path) -> None:
    with pytest.raises(ConfigError, match="cannot read"):
        ScrydexConfig.from_file(str(tmp_path / "absent.json"), **CREDENTIALS)


# --- Validation --------------------------------------------------------------

@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("api_key", "   "),
        ("team_id", ""),
        ("max_credits", 0),
        ("max_credits", -1),
        ("timeout", 0),
        ("timeout", -5.0),
        ("max_retries", -1),
        ("language", " "),
    ],
)
def test_validation_failure_names_the_field(field: str, value: object) -> None:
    arguments = {**CREDENTIALS, field: value}
    with pytest.raises(ConfigError) as caught:
        ScrydexConfig.resolve(**arguments)
    assert caught.value.field == field


def test_credentials_are_stripped() -> None:
    config = ScrydexConfig.resolve(api_key="  k  ", team_id="  t  ")
    assert (config.api_key, config.team_id) == ("k", "t")


def test_a_missing_credential_is_a_config_error() -> None:
    with pytest.raises(ConfigError) as caught:
        ScrydexConfig.resolve(api_key="k")
    assert caught.value.field == "team_id"


def test_config_imports_only_errors_from_the_project() -> None:
    from scrydex_v1 import config

    foreign = {
        name: value.__module__
        for name, value in vars(config).items()
        if isinstance(value, type)
        and value.__module__.startswith("scrydex")
        # cache.config joined the list in stage 4: config.md gives
        # ScrydexConfig one nested model, and cache/config.py imports only
        # errors.py, so the edge is acyclic.
        and value.__module__
        not in ("scrydex.config", "scrydex.errors", "scrydex.cache.config")
    }
    assert not foreign, foreign


# --- .env, which config.md promises and resolve() delivers ------------------

@needs_dotenv
def test_a_dotenv_value_is_read(monkeypatch, tmp_path) -> None:
    monkeypatch.setitem(sys.modules, "dotenv", dotenv)
    (tmp_path / ".env").write_text("SCRYDEX_PLAN=from-dotenv", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert ScrydexConfig.resolve(**CREDENTIALS).plan == "from-dotenv"


@needs_dotenv
def test_a_constructor_argument_beats_a_dotenv_value(monkeypatch, tmp_path) -> None:
    monkeypatch.setitem(sys.modules, "dotenv", dotenv)
    (tmp_path / ".env").write_text("SCRYDEX_PLAN=from-dotenv", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    config = ScrydexConfig.resolve(plan="from-argument", **CREDENTIALS)
    assert config.plan == "from-argument"


def test_a_missing_python_dotenv_is_not_an_error(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "dotenv", None)
    assert ScrydexConfig.resolve(**CREDENTIALS).api_key == "k"
