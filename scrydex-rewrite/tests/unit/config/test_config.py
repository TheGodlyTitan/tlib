"""Exercise configuration and section validation without API calls."""
from __future__ import annotations
from datetime import timedelta
import json

from pydantic import (
    ValidationError,
    SecretStr,
)
import pytest

from scrydex.errors import ConfigError
from scrydex.config import (
    StorageConfig,
    WebhookConfig,
    HTTPConfig,
)
from scrydex import ScrydexConfig


def _config(tmp_path, **overrides) -> ScrydexConfig:
    """A configuration whose database is a throwaway file."""
    storage = {"db_path": tmp_path / "test.db", **overrides.pop("storage", {})}
    return ScrydexConfig(
        api_key = "k", team_id="t", storage=storage, **overrides,
    )


# The sections


def test_the_two_always_on_sections_are_built_with_their_defaults(tmp_path):
    """Build the HTTP and storage defaults without explicit sections."""
    config = _config(tmp_path)
    assert isinstance(config.http, HTTPConfig)
    assert isinstance(config.storage, StorageConfig)
    assert config.http.timeout == 10.0
    assert config.http.max_retries == 3
    base_url = config.http.base_url
    assert str(base_url) == "https://api.scrydex.com/"


def test_webhooks_are_off_until_a_section_is_given(tmp_path):
    """Leave webhooks unset when no receiver settings are supplied."""
    assert _config(tmp_path).webhook is None


def test_an_empty_webhook_section_turns_them_on_with_every_default(
    tmp_path, monkeypatch,
):
    """Enable webhooks with the default address, route and port."""
    monkeypatch.delenv("SCRYDEX_WEBHOOK_SECRET", raising=False)
    monkeypatch.chdir(tmp_path)

    webhook = _config(tmp_path, webhook={}).webhook
    assert isinstance(webhook, WebhookConfig)
    assert (webhook.host, webhook.port, webhook.path) == (
        "127.0.0.1", 8080, "/scrydex",
    )
    assert webhook.secret is None


def test_a_section_takes_a_mapping_or_its_own_model(tmp_path):
    """Accept HTTP settings as a model or a mapping."""
    built = _config(tmp_path, http=HTTPConfig(timeout=30))
    assert built.http.timeout == 30
    assert _config(tmp_path, http={"timeout": 30}).http.timeout == 30


# Credentials


def test_the_credentials_are_secrets(tmp_path):
    """Wrap the API key in a secret and redact credentials in repr."""
    config = ScrydexConfig(
        api_key = "SENTINEL-KEY",
        team_id = "SENTINEL-TEAM",
        storage = {"db_path": tmp_path / "test.db"},
    )
    assert config.api_key.get_secret_value() == "SENTINEL-KEY"
    assert "SENTINEL" not in repr(config)


def test_a_configuration_with_no_credentials_is_legal(
    monkeypatch, tmp_path,
):
    """Allow a local configuration with both credential fields unset."""
    # Nothing here is required. A local client runs on exactly this, and
    # `credentials` is what refuses, to a client that asks. The chdir is
    # because the fallback also reads a local `.env`.
    monkeypatch.delenv("SCRYDEX_API_KEY", raising=False)
    monkeypatch.delenv("SCRYDEX_TEAM_ID", raising=False)
    monkeypatch.chdir(tmp_path)

    config = ScrydexConfig()
    assert config.api_key is None
    assert config.team_id is None


def test_credentials_names_every_variable_it_could_not_fill(
    monkeypatch, tmp_path,
):
    """Name both missing credential variables in the error."""
    monkeypatch.delenv("SCRYDEX_API_KEY", raising=False)
    monkeypatch.delenv("SCRYDEX_TEAM_ID", raising=False)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ConfigError) as raised:
        ScrydexConfig().credentials()
    assert "SCRYDEX_API_KEY" in str(raised.value)
    assert "SCRYDEX_TEAM_ID" in str(raised.value)


def test_credentials_returns_both_when_both_are_there(tmp_path):
    """Return the API key and team ID in that order."""
    assert _config(tmp_path).credentials() == ("k", "t")


def test_an_empty_credential_counts_as_missing(monkeypatch, tmp_path):
    """Treat an empty team ID as missing before checking credentials."""
    monkeypatch.delenv("SCRYDEX_TEAM_ID", raising=False)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ConfigError) as raised:
        ScrydexConfig(api_key="k", team_id="").credentials()
    assert "SCRYDEX_TEAM_ID" in str(raised.value)
    assert "SCRYDEX_API_KEY" not in str(raised.value)


def test_a_credential_comes_from_the_environment(monkeypatch, tmp_path):
    """Load an omitted API key from the environment."""
    monkeypatch.setenv("SCRYDEX_API_KEY", "from-env")
    monkeypatch.setenv("SCRYDEX_TEAM_ID", "team-from-env")
    config = ScrydexConfig(storage={"db_path": tmp_path / "test.db"})
    assert config.api_key.get_secret_value() == "from-env"


# Where the database goes, and whether there is one


@pytest.mark.parametrize("storage", ({}, {"db_path": None}))
def test_an_unset_db_path_resolves_to_the_cache_directory(storage):
    """Resolve a missing or null database path without filling the field."""
    # Missing and `null` are the same answer: the per-user folder. The
    # field itself stays `None`, which is what keeps a written template
    # free of this machine's own path.
    config = ScrydexConfig(api_key="k", team_id="t", storage=storage)
    assert config.storage.db_path is None
    assert config.storage.resolve_db_path().name == "scrydex.db"


def test_db_path_given_is_the_file_used(tmp_path):
    """Use the supplied database file path."""
    config = _config(tmp_path)
    assert config.storage.db_path == tmp_path / "test.db"
    assert config.storage.resolve_db_path() == tmp_path / "test.db"


def test_storage_is_on_unless_it_is_turned_off(tmp_path):
    """Open in-memory storage only when storage is explicitly disabled."""
    assert _config(tmp_path).storage.enabled is True
    assert ScrydexConfig(storage={"enabled": False}).storage.enabled is False


def test_a_disabled_storage_naming_a_path_is_refused(tmp_path):
    """Reject a disk path paired with disabled storage."""
    # Two answers to one question. Guessing which was meant is how a run
    # silently stores nothing.
    with pytest.raises(ValidationError, match="storage.enabled is false"):
        ScrydexConfig(storage={"enabled": False, "db_path": tmp_path / "x.db"})


def test_a_db_path_whose_parent_is_missing_is_refused(tmp_path):
    """Require the parent directory of an explicit database path."""
    with pytest.raises(ValidationError, match="parent directory"):
        _config(tmp_path, storage={"db_path": tmp_path / "gone" / "x.db"})


# Where the images go, and whether they are cached


@pytest.mark.parametrize("images", ({}, {"directory": None}))
def test_an_unset_images_directory_resolves_to_the_cache_directory(
    tmp_path, images,
):
    """Resolve a missing or null image directory without filling the field."""
    # The rule `db_path` follows: missing and `null` are the same
    # answer, and the field itself stays `None` so a written template
    # carries no absolute path.
    config = _config(tmp_path, images=images)
    assert config.images.directory is None
    assert config.images.resolve_directory().name == "images"


def test_images_directory_given_is_the_folder_used(tmp_path):
    """Use the supplied image cache directory."""
    config = _config(tmp_path, images={"directory": tmp_path / "art"})
    assert config.images.directory == tmp_path / "art"
    assert config.images.resolve_directory() == tmp_path / "art"


def test_the_image_cache_is_on_unless_it_is_turned_off(tmp_path):
    """Keep image caching enabled unless explicitly disabled."""
    assert _config(tmp_path).images.enabled is True
    assert _config(
        tmp_path, images={"enabled": False},
    ).images.enabled is False


def test_a_disabled_image_cache_naming_a_folder_is_refused(tmp_path):
    """Reject a cache directory paired with disabled image caching."""
    with pytest.raises(ValidationError, match="images.enabled is false"):
        _config(
            tmp_path,
            images={"enabled": False, "directory": tmp_path / "art"},
        )


def test_an_image_ttl_of_zero_or_none_is_forever(tmp_path):
    """Treat null and both zero duration forms as an unlimited image TTL."""
    # `ImagesConfig.ttl` reads `0` the way the storage TTLs do.
    for given in (None, 0, timedelta(0)):
        assert _config(tmp_path, images={"ttl": given}).images.ttl is None


# The two TTLs


@pytest.mark.parametrize(
    "given, expected",
    (
        (3600, timedelta(hours=1)),
        ("PT1H", timedelta(hours=1)),
        (timedelta(hours=1), timedelta(hours=1)),
    ),
)
def test_a_ttl_takes_seconds_a_duration_string_or_a_timedelta(
    tmp_path, given, expected,
):
    """Normalise three equivalent duration formats to one storage TTL."""
    config = _config(tmp_path, storage={"entity_ttl": given})
    assert config.storage.entity_ttl == expected


@pytest.mark.parametrize("given", (None, 0, timedelta(0)))
def test_a_ttl_of_zero_or_none_is_forever(tmp_path, given):
    """Treat null and both zero durations as unlimited storage TTLs."""
    config = _config(
        tmp_path, storage={"endpoint_ttl": given, "entity_ttl": given},
    )
    assert config.storage.endpoint_ttl is None
    assert config.storage.entity_ttl is None


def test_the_default_ttls_are_forever(tmp_path):
    """Use unlimited lifetimes for default endpoint and entity storage."""
    config = _config(tmp_path)
    assert config.storage.endpoint_ttl is None
    assert config.storage.entity_ttl is None


@pytest.mark.parametrize("field", ("endpoint_ttl", "entity_ttl"))
def test_a_negative_ttl_is_rejected(tmp_path, field):
    """Reject negative endpoint and entity TTLs."""
    with pytest.raises(ValidationError):
        _config(tmp_path, storage={field: -1})


def test_a_cap_below_zero_is_refused(tmp_path):
    """Reject a negative ceiling on stored response bytes."""
    with pytest.raises(ValidationError):
        _config(tmp_path, storage={"max_response_bytes": -1})


# The transport section


@pytest.mark.parametrize("given", (0, -1, float("inf"), float("nan")))
def test_a_timeout_must_be_finite_and_above_zero(tmp_path, given):
    """Reject nonpositive and nonfinite request timeouts."""
    with pytest.raises(ValidationError):
        _config(tmp_path, http={"timeout": given})


def test_a_retry_budget_below_zero_is_refused(tmp_path):
    """Reject a negative number of retries."""
    with pytest.raises(ValidationError):
        _config(tmp_path, http={"max_retries": -1})


def test_a_base_url_that_is_not_a_url_is_refused(tmp_path):
    """Require a valid URL for the API base address."""
    with pytest.raises(ValidationError):
        _config(tmp_path, http={"base_url": "not a url"})


# The webhook section


@pytest.mark.parametrize(
    "given", ("scrydex", "/scrydex", "/scrydex/", "  /scrydex  "),
)
def test_a_webhook_path_is_normalised(tmp_path, given):
    """Normalise webhook routes to one leading slash and no trailing slash."""
    config = _config(tmp_path, webhook={"secret": "s", "path": given})
    assert config.webhook.path == "/scrydex"


@pytest.mark.parametrize("given", ("/a b", "/a?b=1", "/a#b"))
def test_a_webhook_path_carrying_more_than_a_path_is_refused(tmp_path, given):
    """Reject whitespace, queries and fragments in a webhook route."""
    with pytest.raises(ValidationError):
        _config(tmp_path, webhook={"path": given})


@pytest.mark.parametrize("given", (0, 65536))
def test_a_port_outside_the_range_is_refused(tmp_path, given):
    """Reject TCP ports outside the usable range."""
    with pytest.raises(ValidationError):
        _config(tmp_path, webhook={"port": given})


def test_the_webhook_secret_is_read_from_the_environment(
    tmp_path, monkeypatch,
):
    """Fill the secret from the environment when webhooks are enabled."""
    monkeypatch.setenv("SCRYDEX_WEBHOOK_SECRET", "whsec_from_env")
    config = _config(tmp_path, webhook={})
    assert config.webhook.secret.get_secret_value() == "whsec_from_env"


def test_the_webhook_secret_is_not_read_without_the_section(
    tmp_path, monkeypatch,
):
    """Keep webhooks disabled when only the secret variable is set."""
    # An account that receives no webhooks has no secret to give, so the
    # variable being set is not what turns the receiver on.
    monkeypatch.setenv("SCRYDEX_WEBHOOK_SECRET", "whsec_from_env")
    assert _config(tmp_path).webhook is None


def test_a_webhook_secret_is_a_secret(tmp_path):
    """Expose the webhook secret through its accessor and redact it in repr."""
    config = _config(tmp_path, webhook={"secret": "whsec_shh"})
    assert config.webhook.secret.get_secret_value() == "whsec_shh"
    assert "whsec_shh" not in repr(config)


# Loading, merging and the model's own rules


def test_from_dict_refuses_anything_but_a_mapping():
    """Report a non-dict input as a configuration error."""
    with pytest.raises(ConfigError, match="must be a dict"):
        ScrydexConfig.from_dict(["api_key", "k"])  # type: ignore[arg-type]


def test_from_json_reads_a_file(tmp_path):
    """Parse a JSON file with nested storage settings and a duration."""
    path = tmp_path / "scrydex.json"
    path.write_text(
        json.dumps({
            "api_key": "k",
            "team_id": "t",
            "storage": {"enabled": False, "entity_ttl": "PT6H"},
        }),
        encoding="utf-8",
    )
    config = ScrydexConfig.from_json(path)
    assert config.storage.entity_ttl == timedelta(hours=6)


def test_from_json_refuses_a_file_that_is_not_an_object(tmp_path):
    """Reject JSON arrays as configuration input."""
    path = tmp_path / "scrydex.json"
    path.write_text("[]", encoding="utf-8")
    with pytest.raises(ConfigError, match="must contain a JSON object"):
        ScrydexConfig.from_json(path)


def test_an_override_merges_into_a_section(tmp_path):
    """Override one section value while retaining its sibling settings."""
    config = ScrydexConfig.from_dict(
        {
            "api_key": "k",
            "team_id": "t",
            "storage": {"enabled": False, "entity_ttl": 60},
        },
        storage={"entity_ttl": 30},
    )
    # The sibling key survives the override, which is what makes one
    # checked-in file serve a run that needs a single value changed.
    assert config.storage.enabled is False
    assert config.storage.entity_ttl == timedelta(seconds=30)


def test_a_non_mapping_override_replaces_the_section(tmp_path):
    """Replace a section when the override is a model instance."""
    config = ScrydexConfig.from_dict(
        {"api_key": "k", "team_id": "t", "http": {"timeout": 60}},
        http=HTTPConfig(),
    )
    assert config.http.timeout == 10.0


def test_a_misspelled_key_is_refused(tmp_path):
    """Reject unknown keys inside a configuration section."""
    with pytest.raises(ValidationError, match="timout"):
        _config(tmp_path, http={"timout": 30})


def test_a_configuration_cannot_be_changed_after_it_is_built(tmp_path):
    """Prevent mutation of both top-level and nested settings."""
    config = _config(tmp_path)
    with pytest.raises(ValidationError):
        config.plan = None  # type: ignore[misc]
    with pytest.raises(ValidationError):
        config.storage.endpoint_ttl = timedelta(hours=1)  # type: ignore[misc]


def test_a_copy_is_how_a_value_changes(tmp_path):
    """Change a setting through copies of the model and its section."""
    config = _config(tmp_path)
    changed = config.model_copy(
        update={
            "storage": config.storage.model_copy(
                update={"entity_ttl": timedelta(hours=1)},
            ),
        },
    )
    assert config.storage.entity_ttl is None
    assert changed.storage.entity_ttl == timedelta(hours=1)


def test_a_credential_given_as_a_secret_is_taken_as_given(tmp_path):
    """Accept a wrapped credential and retain the team ID."""
    config = ScrydexConfig(
        api_key = SecretStr("k"),
        team_id = SecretStr("t"),
        storage = {"db_path": tmp_path / "test.db"},
    )
    assert config.team_id.get_secret_value() == "t"


def test_a_webhook_path_that_is_not_a_string_is_refused(tmp_path):
    """Require the webhook route to be a string."""
    with pytest.raises(ValidationError):
        _config(tmp_path, webhook={"path": 8080})


def test_anything_but_a_mapping_is_refused_by_the_model(tmp_path):
    """Reject scalar input at the model validation boundary."""
    with pytest.raises(ValidationError):
        ScrydexConfig.model_validate("api_key=k")


@pytest.mark.parametrize("end", ["?a=1", "#f"])
def test_a_base_url_with_a_query_or_fragment_is_refused(end: str):
    with pytest.raises(ValidationError, match="query or a fragment"):
        HTTPConfig(base_url=f"https://example.invalid/{end}")


# Blank and Hidden Secrets


@pytest.mark.parametrize("blank", ["", "  "])
def test_a_blank_variable_does_not_hide_the_file(
    monkeypatch, tmp_path, blank: str,
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SCRYDEX_API_KEY", blank)
    (tmp_path / ".env").write_text(
        "SCRYDEX_API_KEY=from-file\nSCRYDEX_TEAM_ID=t\n", "utf-8-sig",
    )
    assert ScrydexConfig(team_id=blank).credentials() == ("from-file", "t")


def test_blank_lines_everywhere_are_missing_credentials(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("SCRYDEX_API_KEY=\nSCRYDEX_TEAM_ID=''\n")
    with pytest.raises(ConfigError, match="api_key and team_id"):
        ScrydexConfig().credentials()


@pytest.mark.parametrize("given", [{}, {"secret": ""}, {"secret": " "}])
def test_a_blank_webhook_secret_is_no_secret(
    monkeypatch, tmp_path, given: dict,
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SCRYDEX_WEBHOOK_SECRET", "")
    (tmp_path / ".env").write_text("SCRYDEX_WEBHOOK_SECRET=\n")
    assert WebhookConfig(**given).secret is None

    monkeypatch.setenv("SCRYDEX_WEBHOOK_SECRET", "real")
    assert WebhookConfig(**given).secret.get_secret_value() == "real"


@pytest.mark.parametrize("wrong", [
    {"api_kye": "SENTINEL"},
    {"api_key": ["SENTINEL"]},
    {"api_key": "SENTINEL", "http": {"timeout": -1}},
    {"webhook": {"secert": "SENTINEL"}},
    {"webhook": "SENTINEL"},
])
def test_an_error_never_quotes_a_secret(wrong: dict):
    with pytest.raises(ValidationError) as caught:
        ScrydexConfig(**wrong)
    assert "SENTINEL" not in str(caught.value)


def test_an_unreadable_file_is_named_and_not_quoted(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_bytes(b"NAME=caf\xe9\nSCRYDEX_TEAM_ID=SENTINEL")
    with pytest.raises(ConfigError, match=r"\.env is not UTF-8") as caught:
        ScrydexConfig(api_key="SENTINEL")
    assert "SENTINEL" not in str(caught.value)


def test_an_empty_webhook_host_is_refused():
    # It would listen on every interface.
    with pytest.raises(ValidationError):
        WebhookConfig(host="")


def test_a_blank_secret_object_reads_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("SCRYDEX_API_KEY", "from-env")
    config = ScrydexConfig(
        api_key = SecretStr(" "), team_id = "t",
        storage = {"db_path": tmp_path / "test.db"},
    )
    assert config.api_key.get_secret_value() == "from-env"


def test_a_value_that_is_no_mapping_is_a_validation_error():
    with pytest.raises(ValidationError):
        ScrydexConfig.model_validate(["k"])
