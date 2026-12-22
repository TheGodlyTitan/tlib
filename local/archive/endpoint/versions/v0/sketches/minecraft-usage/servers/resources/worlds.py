from typing import Annotated

from endpoint import Resource, operation, OpMethod
from endpoint.params import Path, Query, Body

from .models import World, CreateWorld, UpdateWorld
from .exceptions import WorldNotFoundError
from ...models import Page


class Worlds(Resource[World]):
    # Resource path contains a parameter inherited from the server context.
    path = "/{server_id}/worlds"

    # Scoped authentication inherited by all operations.
    auth = True

    # Automatic path binding and explicit query parameter declarations.
    @operation(OpMethod.GET, "/")
    def list(
        self,
        server_id: str,
        limit: Annotated[int, Query()] = 20,
        cursor: Annotated[str | None, Query()] = None,
    ) -> Page[World]:
        ...

    # Explicit request body binding and inferred response model.
    @operation(OpMethod.POST, "/", status_code=201)
    def create(
        self,
        server_id: Annotated[str, Path()],
        body: Annotated[CreateWorld, Body()],
    ) -> World:
        ...

    # Multiple path parameters resolved across component and operation paths.
    @operation(
        OpMethod.GET,
        "/{world_id}",
        errors={404: WorldNotFoundError},
    )
    def retrieve(
        self,
        server_id: str,
        world_id: str,
    ) -> World:
        ...

    # Imperative execution with explicit request bindings.
    def update(
        self,
        server_id: str,
        world_id: str,
        body: UpdateWorld,
    ) -> World:
        return self.execute(
            method=OpMethod.PATCH,
            path="/{world_id}",
            path_params={
                "server_id": server_id,
                "world_id": world_id,
            },
            body=body,
        )

    # Empty response overrides the resource's default model.
    @operation(
        OpMethod.DELETE,
        "/{world_id}",
        status_code=204,
    )
    def delete(
        self,
        server_id: str,
        world_id: str,
    ) -> None:
        ...

    # Binary response handling without structured model deserialization.
    @operation(
        OpMethod.GET,
        "/{world_id}/download",
        response_media_type="application/zip",
    )
    def download(
        self,
        server_id: str,
        world_id: str,
    ) -> bytes:
        ...