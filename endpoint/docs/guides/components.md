# Resources

A resource is one part of an API's path. It declares operations and mounts
other resources beneath it, and `@mount` places it on a client or on
another resource.

```python
class Worlds(Resource[World]):
    PATH = "/{server_id}/worlds"

    @operation.get("/{world_id}")
    def retrieve(self, server_id: str, world_id: str) -> World: ...


class Servers(Resource[Server]):
    PATH = "/servers"

    @mount()
    def worlds(self) -> Worlds: ...
```

A mount's path is the component's own `PATH`, unless the mount passes
`path=`. One component may be mounted many times at different paths; the
mounts share nothing.

A path ends as it is written. For an API that needs a trailing slash, as
Django's often do, write `"/{user_id}/"`. An operation at `"/"` has the
component's own path, so `PATH = "/users/"` gives it the slash.

Pass the path by position to fix a placeholder named `path` itself:
`@mount("/{path}", path="readme")`.

A mounted component is made afresh each time it is read, so state set on one
does not last. A declaration may not take a name Endpoint uses, such as
`bind` or `prefix` on a component, or `host` or `close` on a
client. It raises `DefinitionError`.

## A shared base

Kinds of record that offer the same operations share one generic base. Each
subclass names its model, and every operation returning `T` answers in it:

```python
class Records[T](Resource[T]):
    @operation.get("/{key}")
    def retrieve(self, key: str) -> T: ...

    @operation.get("/")
    def list(self) -> Page[T]: ...


class Worlds(Records[World]):
    PATH = "/worlds"

api.worlds.retrieve("wld_1")            # World
```

A base may have several parameters, and a base of its own. One a subclass
leaves out raises `DefinitionError` on the first call, unless it has a
default. Name `Any` for a record with no model.

A subclass that would add only a path need not be written. Name the model
where the base is mounted:

```python
@mount(path="/actions")
def actions(self) -> Listing[ActionsPage]: ...
```

## Binding

```python
worlds = api.servers.worlds.bind(server_id="srv_1")
worlds.retrieve(world_id="wld_1")
```

`bind` returns a copy and sends nothing. It accepts any placeholder in the
mount path or declared beneath it, and may be partial. Binding a parent
binds its children.

A value fixed by the declaration cannot be changed later:

```python
@mount(path="/bill/{congress}/{bill_type}", congress=119, bill_type="hr")
def house_bills(self) -> HouseBills: ...

api.house_bills.bind(congress=118)      # DefinitionError
api.house_bills.request(
    "GET", "/1", Bill, path_params={"congress": 118},
)                                       # RequestValidationError
```

A mount that fixes a value already bound above it to another raises
`DefinitionError` too.

An operation declares only the parameters a caller must still supply. A
placeholder that a mount or `bind` fills needs no parameter.

Declaring one anyway has a cost. `bind` cannot change a signature, so a type
checker still asks for the argument that was bound. The `worlds.retrieve` call
above runs, but mypy reports `server_id` as missing, because `Worlds`
declares it. Choose for each component:

| `server_id` in the signature | `retrieve("srv_1", "wld_1")` | `bind(server_id="srv_1").retrieve("wld_1")` |
|---|---|---|
| Declared | Runs and type-checks | Fails: `"wld_1"` fills `server_id` |
| Left out | Fails: too many arguments | Runs and type-checks |

`examples/minecraft` declares it, so no call needs `bind`. `examples/github` and
`examples/congress` leave it out, so every call is bound.

## Inherited settings

`ERRORS`, `AUTH` and `HOST` apply to a component and everything beneath
it. The nearest declaration wins. `HOST` is for an API split over several
hosts; credentials are sent to it because the SDK named it.

```python
class Uploads(Resource[Asset]):
    HOST = "https://uploads.github.com"
```
