"""Check that generated templates round-trip without saving secrets."""
from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import timedelta
import json

import pytest

from scrydex import ScrydexConfig

if TYPE_CHECKING:
    from typing import Any


SECRETS = ("SCRYDEX_API_KEY", "SCRYDEX_TEAM_ID", "SCRYDEX_WEBHOOK_SECRET")


@pytest.fixture(autouse=True)
def no_secrets(monkeypatch, tmp_path):
    """No key in the environment, and no `.env` beside the process."""
    for name in SECRETS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


def populated(tmp_path) -> ScrydexConfig:
    """A configuration with every section set away from its defaults."""
    return ScrydexConfig(
        api_key = "SENTINEL-KEY",
        team_id = "SENTINEL-TEAM",
        http    = {"timeout": 5.0, "max_retries": 1},
        storage = {
            "db_path":            tmp_path / "cards.db",
            "entity_ttl":         "PT6H",
            "max_response_bytes": 2048,
        },
        images  = {"directory": tmp_path / "art", "timeout": 15.0},
        webhook = {"secret": "whsec_SENTINEL", "port": 9001},
    )


def without_secrets(config: ScrydexConfig) -> dict[str, Any]:
    """Everything a round trip has to preserve."""
    return config.model_dump(
        mode = "json",
        exclude = {
            "api_key": True,
            "team_id": True,
            "webhook": {"secret"},
        },
    )


# The round trip


@pytest.mark.parametrize("build", (lambda _: ScrydexConfig(), populated))
def test_what_is_written_loads_back_as_the_same_configuration(
    tmp_path, build,
):
    """Round-trip nonsecret values for default and populated settings."""
    config = build(tmp_path)
    path   = tmp_path / "scrydex.json"
    config.generate_json(path)

    assert without_secrets(ScrydexConfig.from_json(path)) == (
        without_secrets(config)
    )


def test_a_written_ttl_survives_as_a_duration(tmp_path):
    """Preserve a storage TTL as a duration after reloading the template."""
    path = tmp_path / "scrydex.json"
    populated(tmp_path).generate_json(path)

    assert ScrydexConfig.from_json(path).storage.entity_ttl == (
        timedelta(hours=6)
    )


# Secrets


def test_no_secret_reaches_the_file(tmp_path):
    """Write null secrets and omit their values and masked forms."""
    path = tmp_path / "scrydex.json"
    populated(tmp_path).generate_json(path)
    written = path.read_text(encoding="utf-8")

    assert "SENTINEL" not in written
    # Nor pydantic's own mask, which would load back as a literal key.
    assert "*" not in written

    values = json.loads(written)
    assert values["api_key"] is None
    assert values["team_id"] is None
    assert values["webhook"]["secret"] is None


def test_a_null_secret_still_resolves_from_the_environment(
    tmp_path, monkeypatch,
):
    """Resolve each null secret from its environment variable on reload."""
    path = tmp_path / "scrydex.json"
    populated(tmp_path).generate_json(path)

    monkeypatch.setenv("SCRYDEX_API_KEY", "key-from-env")
    monkeypatch.setenv("SCRYDEX_TEAM_ID", "team-from-env")
    monkeypatch.setenv("SCRYDEX_WEBHOOK_SECRET", "whsec_from_env")

    config = ScrydexConfig.from_json(path)
    assert config.api_key.get_secret_value() == "key-from-env"
    assert config.team_id.get_secret_value() == "team-from-env"
    assert config.webhook.secret.get_secret_value() == "whsec_from_env"


def test_a_null_secret_still_resolves_from_a_dotenv(tmp_path):
    """Resolve null API and webhook secrets from a local dotenv file."""
    path = tmp_path / "scrydex.json"
    populated(tmp_path).generate_json(path)
    # `no_secrets` already chdir'd here, which is where the fallback
    # looks for the file.
    (tmp_path / ".env").write_text(
        "SCRYDEX_API_KEY=key-from-file\n"
        "SCRYDEX_TEAM_ID=team-from-file\n"
        "SCRYDEX_WEBHOOK_SECRET=whsec_from_file\n",
        encoding="utf-8",
    )

    config = ScrydexConfig.from_json(path)
    assert config.api_key.get_secret_value() == "key-from-file"
    assert config.webhook.secret.get_secret_value() == "whsec_from_file"


# Storage


def test_an_unset_db_path_is_written_as_null(tmp_path):
    """Keep the storage path null so templates can move between machines."""
    path = tmp_path / "scrydex.json"
    ScrydexConfig().generate_json(path)

    storage = json.loads(path.read_text(encoding="utf-8"))["storage"]
    # The resolved folder is this machine's; the template is not.
    assert storage == {
        "enabled":            True,
        "db_path":            None,
        "endpoint_ttl":       None,
        "entity_ttl":         None,
        "max_response_bytes": None,
    }


def test_a_disabled_storage_survives_the_round_trip(tmp_path):
    """Preserve disabled storage after reloading the template."""
    path = tmp_path / "scrydex.json"
    ScrydexConfig(storage={"enabled": False}).generate_json(path)

    assert ScrydexConfig.from_json(path).storage.enabled is False


# Images


def test_an_unset_images_directory_is_written_as_null(tmp_path):
    """Keep the image directory null in a portable template."""
    path = tmp_path / "scrydex.json"
    ScrydexConfig().generate_json(path)

    images = json.loads(path.read_text(encoding="utf-8"))["images"]
    assert images == {
        "enabled":         True,
        "directory":       None,
        "ttl":             None,
        "max_cache_bytes": None,
        "timeout":         30.0,
    }


def test_a_disabled_image_cache_survives_the_round_trip(tmp_path):
    """Preserve disabled image caching after reloading the template."""
    path = tmp_path / "scrydex.json"
    ScrydexConfig(images={"enabled": False}).generate_json(path)

    assert ScrydexConfig.from_json(path).images.enabled is False


def test_a_default_template_carries_no_absolute_path(tmp_path):
    """Keep per-user absolute cache paths out of a default template."""
    # The whole reason `db_path` and `directory` default to `null`: a
    # template copied to another machine, or another OS, still points
    # somewhere that exists there.
    path = tmp_path / "scrydex.json"
    ScrydexConfig().generate_json(path)
    written = path.read_text(encoding="utf-8")

    assert str(tmp_path) not in written
    for marker in ("AppData", "/home/", "Library/Caches", ".cache", ":\\\\"):
        assert marker not in written, f"{marker} reached the template"


# Webhooks


def test_an_unset_webhook_is_written_as_one_null(tmp_path):
    """Write disabled webhooks as null and preserve that state on reload."""
    path = tmp_path / "scrydex.json"
    ScrydexConfig().generate_json(path)

    values = json.loads(path.read_text(encoding="utf-8"))
    # Not an object of `null` fields, which would load as webhooks on.
    assert values["webhook"] is None
    assert ScrydexConfig.from_json(path).webhook is None


# The schema


def check_against_schema(values: dict[str, Any], schema: dict[str, Any]) -> None:
    """Assert every key in `values` is declared, recursing into objects.

    A stand-in for a JSON Schema validator, which is not a dependency
    here. What it catches is the failure this pairing actually has: a
    key written into the template that ``additionalProperties: false``
    forbids.
    """
    properties = schema["properties"]
    for key, value in values.items():
        assert key in properties, f"{key} is not declared in the schema"
        if not isinstance(value, dict):
            continue
        # An optional section is `anyOf: [{$ref}, {null}]`; a required
        # one is a bare `$ref`.
        options = properties[key].get("anyOf", [properties[key]])
        ref     = next(o["$ref"] for o in options if "$ref" in o)
        check_against_schema(value, schema["$defs"][ref.rsplit("/", 1)[-1]])


def test_the_template_validates_against_the_generated_schema(tmp_path):
    """Check each template key against the schema it references."""
    path = tmp_path / "scrydex.json"
    populated(tmp_path).generate_json(path)

    check_against_schema(
        json.loads(path.read_text(encoding="utf-8")),
        json.loads(
            (tmp_path / "scrydex.schema.json").read_text(encoding="utf-8"),
        ),
    )


def test_the_template_points_at_the_schema_beside_it(tmp_path):
    """Put the relative schema path first and write the schema beside it."""
    path = tmp_path / "scrydex.json"
    ScrydexConfig().generate_json(path)

    values = json.loads(path.read_text(encoding="utf-8"))
    assert values["$schema"] == "./scrydex.schema.json"
    # First, so it is the first thing a reader of the file sees.
    assert next(iter(values)) == "$schema"
    assert (tmp_path / "scrydex.schema.json").is_file()


def test_from_json_ignores_the_schema_key(tmp_path):
    """Load the template even when its schema reference points elsewhere."""
    path = tmp_path / "scrydex.json"
    path.write_text(
        json.dumps({"$schema": "./nowhere.json", "http": {"timeout": 7.0}}),
        encoding="utf-8",
    )
    # `ConfigModel` forbids extra keys, so this is the whole test.
    assert ScrydexConfig.from_json(path).http.timeout == 7.0


def test_the_schema_can_be_left_unwritten(tmp_path):
    """Keep the schema reference when schema generation is disabled."""
    path = tmp_path / "scrydex.json"
    ScrydexConfig().generate_json(path, schema=False)

    assert not (tmp_path / "scrydex.schema.json").exists()
    # Still pointed at, because the user may already keep one there.
    values = json.loads(path.read_text(encoding="utf-8"))
    assert values["$schema"] == "./scrydex.schema.json"


def test_the_schema_carries_the_field_descriptions(tmp_path):
    """Include descriptions for top-level and nested schema properties."""
    ScrydexConfig().generate_json(tmp_path / "scrydex.json")
    schema = json.loads(
        (tmp_path / "scrydex.schema.json").read_text(encoding="utf-8"),
    )

    described = [
        name for name, field in schema["properties"].items()
        if "description" not in field
    ]
    assert described == []
    for section in schema["$defs"].values():
        for name, field in section.get("properties", {}).items():
            assert "description" in field, f"{name} has no description"


# Overwriting


def test_an_existing_file_is_refused_and_left_alone(tmp_path):
    """Preserve an edited template when overwrite is off."""
    path = tmp_path / "scrydex.json"
    path.write_text("edited by hand", encoding="utf-8")

    with pytest.raises(FileExistsError, match="already exists"):
        ScrydexConfig().generate_json(path)

    assert path.read_text(encoding="utf-8") == "edited by hand"
    assert not (tmp_path / "scrydex.schema.json").exists()


def test_an_existing_schema_refuses_the_whole_write(tmp_path):
    """Refuse both writes when the schema exists and overwrite is off."""
    # Both are checked before either is opened, so a half-written pair
    # is not a state this can leave behind.
    schema_path = tmp_path / "scrydex.schema.json"
    schema_path.write_text("{}", encoding="utf-8")

    with pytest.raises(FileExistsError, match="already exists"):
        ScrydexConfig().generate_json(tmp_path / "scrydex.json")

    assert not (tmp_path / "scrydex.json").exists()
    assert schema_path.read_text(encoding="utf-8") == "{}"


def test_overwrite_replaces_both_files(tmp_path):
    """Replace existing output when overwrite is enabled."""
    path = tmp_path / "scrydex.json"
    path.write_text("edited by hand", encoding="utf-8")

    ScrydexConfig().generate_json(path, overwrite=True)
    assert json.loads(path.read_text(encoding="utf-8"))["storage"]["enabled"]


# The file itself


def test_the_file_is_utf8_json_indented_by_two_with_a_final_newline(
    tmp_path,
):
    """Write UTF-8 JSON with two-space indentation and a final newline."""
    path = tmp_path / "scrydex.json"
    ScrydexConfig().generate_json(path)
    written = path.read_bytes().decode("utf-8")

    assert written.endswith("}\n")
    assert '\n  "api_key": null' in written
