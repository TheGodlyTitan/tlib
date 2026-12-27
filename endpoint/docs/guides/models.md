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

A JSON number with a fraction is read as a `float` first, so `StdlibAdapter`
and `PydanticAdapter` may round a `Decimal` of more than 15 digits, with no
error. To keep every digit, have it sent as text or use `MsgspecAdapter`.

With `StdlibAdapter`, `int | None` is read as `int` is. In a union of several
dataclasses or `TypedDict` types, the one naming most of the object's keys is
built, and the first of them on a tie.

`StdlibAdapter` reads a wire name from `field(metadata={"alias": ...})`.
The other libraries use their own aliases. A stdlib dataclass does not
send an alias set with `pydantic.Field`; a Pydantic dataclass does. When a model is sent, a
Pydantic or dataclass field holding `None` is omitted; use
`omit_defaults=True` on a msgspec struct. `MsgspecAdapter` writes a dataclass
as it does a struct, so there the field is sent as `null`.

A Pydantic dataclass inside a stdlib one is read and sent by Pydantic, along
with all it holds, whichever of `StdlibAdapter`, `PydanticAdapter` and
`AdapterRegistry` is used. Its values are validated, its settings for unknown
keys apply, and its computed fields are sent. A typed field holding a subclass
sends only the declared type's fields.

The exception is an untyped field of a Pydantic model or dataclass: `Any`,
`object`, a bare `list`, or a type parameter, even when named as in
`Box[Price]`. Pydantic
sends a stdlib dataclass held there by its Python names, not its `metadata`
alias, and with `null` for `None`. Name its class in the field's type to keep
the alias. Newer Pydantic sends a NaN in such a field as `null`; 2.4.2 refuses it.

## Formats

| Media type | Codec |
|---|---|
| JSON and `+json` | the adapter parses it directly |
| `application/xml`, `text/xml`, `+xml` | `XMLCodec` |
| `text/csv`, `application/csv` | `CSVCodec` |
| `application/x-www-form-urlencoded` | `FormCodec` |

A CSV row longer or shorter than its header is refused, as are a column
named twice, a quote that is never closed, and text after a closing
quote in a row that runs over several lines. A request body is
written by the codec for its own media type, in the charset that type names.

The response's `Content-Type` chooses. Name a format with `media_type=`,
which sends it as `Accept` and refuses a response labelled otherwise, a
stream included. Parameters such as `version=1` are sent but not compared,
and a response with no label or `application/octet-stream` passes:

```python
@operation.get("/", media_type="application/atom+xml")
def feed(self) -> AlertFeed: ...
```

To ask for a format without requiring it, send the header alone. A file host
may label each file with its real type:

```python
@operation.get("/{asset_id}",
           headers={"Accept": "application/octet-stream"})
def download(self, asset_id: int) -> Stream: ...
```

With both, `headers` says what to ask for and `media_type` what to require.

Where the same arguments can ask for several shapes, list the others as
`formats=`, each with its model. A caller picks one with `.using(...)`:

```python
FEED = Format("application/atom+xml", AlertFeed)

@operation.get("/", media_type=GEO_JSON, formats=(FEED,))
def active(self, area: str) -> AlertCollection: ...

api.alerts.active("LA")                 # AlertCollection
api.alerts.active.using(FEED)("LA")     # AlertFeed
```

A format not listed raises `DefinitionError`. `unwrap=` and `next_page=` read
the operation's own model, so neither applies to a format. Some APIs label the
answer as something else, as GitHub does; say so with
`Format(OBJECT_JSON, Folder, label="application/json")`. Declare a separate
operation where the arguments differ.

To let a caller name any format, declare a `Header(alias="Accept")` parameter
and return `Response`.

XML cannot tell one item from a list of one, so name the lists:

```python
CODECS = {"application/atom+xml": XMLCodec(lists=("entry",))}
```

An element mixing text with children keeps all its text under `text`, the
children's included: `<p>Why <em>it</em> works</p>` gives
`{"em": "it", "text": "Why it works"}`.

`XMLCodec` refuses any document with a `DOCTYPE`, which is what entity
expansion attacks need.

## Links that know their model

An API whose records link to each other can say in the type what a link leads
to. `type_argument` reads it back:

```python
@dataclass
class Reference[T]:
    name: str
    url:  str

@dataclass
class Pokemon:
    species: Reference[Species]

class PokeAPI(Client):
    def resolve[T](self, reference: Reference[T]) -> T:
        model: type[T] = type_argument(reference, Reference)
        return self.follow(reference.url, model)

poke = PokeAPI()
poke.resolve(pikachu.species)           # Species
```

`follow` reads a relative URL from the client's host. A msgspec
struct and a dataclass with `slots=True` cannot remember the argument, and
`PydanticAdapter` and `MsgspecAdapter` build any dataclass without it. Give
each target a subclass there: `class SpeciesLink(Reference[Species])`. A
Pydantic generic model remembers it.

## Skipping the model

Annotate `bytes`, `str`, `Response`, `Result[Model]` for the model and its
response together, or `Stream` and `AsyncStream` for a body read as it
arrives:

```python
with api.worlds.export("srv_1", "wld_1") as stream:
    for chunk in stream:
        file.write(chunk)
```

`iter_lines()` reads one by line, as newline-delimited JSON and server-sent
events need. It decodes the text, joins lines cut in two, and yields an empty
line as `""`:

```python
with api.worlds.watch("srv_1") as stream:
    for line in stream.iter_lines():
        if line.startswith("data:"):
            handle(json.loads(line[5:]))
```

`bytes | None` gives `None` for an empty body, where `bytes` gives `b""`. `Result` must name
what it holds, and may not hold a stream, which has its own `response`.
