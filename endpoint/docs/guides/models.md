# Models and formats

Two steps turn a body into a result. A **codec** reads the wire format and
an **adapter** builds the model. Neither knows about the other.

## Choosing an adapter

| Adapter | Builds | Validates | Install |
|---|---|---|---|
| `DictAdapter` | Parsed JSON; **ignores the annotation** | Nothing | none |
| `StdlibAdapter` (default) | Dataclasses, `TypedDict`, containers | Structure and required fields, **not scalar types** | none |
| `PydanticAdapter` | Anything a `TypeAdapter` accepts | Fully, with coercion | `endpoint[pydantic]` |
| `MsgspecAdapter` | `Struct`, dataclasses, containers | Fully; JSON is strict | `endpoint[msgspec]` |
| `AdapterRegistry` | A mix, chosen per type | As the chosen adapter does | as needed |

The guarantees differ. With `StdlibAdapter`, a string where an `int` was
declared arrives as a string. Values from XML and CSV are text, so the
other adapters convert them to the declared scalar.

`StdlibAdapter` reads a wire name from `field(metadata={"alias": ...})`.
The other libraries use their own aliases. When a model is sent, a
Pydantic or dataclass field holding `None` is omitted; use
`omit_defaults=True` on a msgspec struct.

## Formats

| Media type | Codec |
|---|---|
| JSON and `+json` | the adapter parses it directly |
| `application/xml`, `text/xml`, `+xml` | `XMLCodec` |
| `text/csv`, `application/csv` | `CSVCodec` |
| `application/x-www-form-urlencoded` | `FormCodec` |

The response's `Content-Type` chooses. Name a format with `media_type=`,
which sends it as `Accept` and refuses a response labelled otherwise.
Parameters such as `version=1` are sent but not compared:

```python
@operation(OpMethod.GET, "/", media_type="application/atom+xml")
def feed(self) -> AlertFeed: ...
```

To choose per call, declare a `Header(alias="Accept")` parameter and
return `Response`.

XML cannot tell one item from a list of one, so name the lists:

```python
CODECS = {"application/atom+xml": XMLCodec(lists=("entry",))}
```

`XMLCodec` refuses any document with a `DOCTYPE`, which is what entity
expansion attacks need.

## Skipping the model

Annotate `bytes`, `str`, `Response`, `Result[Model]` for the model and its
response together, or `Stream` and `AsyncStream` for a body read as it
arrives:

```python
with api.worlds.export("srv_1", "wld_1") as stream:
    for chunk in stream:
        file.write(chunk)
```
