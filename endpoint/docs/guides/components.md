# Namespaces and resources

Can it be reached directly from the client? Then it is a namespace.
Otherwise it is a resource.

```python
class Worlds(Resource[World]):
    PATH = "/{server_id}/worlds"

    @operation(OpMethod.GET, "/{world_id}")
    def retrieve(self, server_id: str, world_id: str) -> World: ...


class Servers(Namespace[Server]):
    PATH = "/servers"

    @resource()
    def worlds(self) -> Worlds: ...
```

A mount's path is the component's own `PATH`, unless the mount passes
`path=`. One component may be mounted many times at different paths; the
mounts share nothing.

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
@namespace(path="/bill/{congress}/{bill_type}", congress=119, bill_type="hr")
def house_bills(self) -> HouseBills: ...

api.house_bills.bind(congress=118)      # DefinitionError
api.house_bills.request(
    "GET", "/1", Bill, path_params={"congress": 118},
)                                       # RequestValidationError
```

An operation declares only the parameters a caller must still supply. A
placeholder that a mount or `bind` fills needs no parameter.

## Inherited settings

`ERRORS`, `AUTH` and `HOST` apply to a component and everything beneath
it. The nearest declaration wins. `HOST` is for an API split over several
hosts; credentials are sent to it because the SDK named it.

```python
class Uploads(Resource[Asset]):
    HOST = "https://uploads.github.com"
```
