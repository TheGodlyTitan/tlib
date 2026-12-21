
from endpoint import Namespace, operation, OpMethod

from ..exceptions import (
    ServerNotFoundError, 
    ServerConflictError,
)
from ..models import (
    Server,
    CreateServer,
    UpdateServer,
    ServerJob,
    ServerStatus,
    Page,
)

from .resources import (
    ServerWorlds,
    ServerPlayers,
    ServerSettings,
    ServerStatistics,
)


class Servers(Namespace[Server]):
    # Generic resource attachment provides the default model.
    path = "/servers"

    # Resource-level error mappings apply to all child operations.
    errors = {
        404: ServerNotFoundError,
    }

    worlds = ServerWorlds()
    players = ServerPlayers()
    settings = ServerSettings()
    statistics = ServerStatistics()
    
    # Query parameter inference and generic paginated response models.
    @operation(OpMethod.GET, "/", auth=False)
    def list(
        self,
        status: ServerStatus | None = None,
        limit: int = 20,
        cursor: str | None = None,
    ) -> Page[Server]:
        """List public servers"""
        ...

    # Request body inference and explicit success status.
    @operation(
        OpMethod.POST,
        "/",
        auth=True,
        status_code=201,
        errors={409: ServerConflictError},
    )
    def create(self, body: CreateServer) -> Server:
        ...

    # Imperative execution using the resource's default response model.
    def retrieve(self, server_id: str) -> Server:
        return self.execute(
            method=OpMethod.GET,
            path="/{server_id}",
            path_params={"server_id": server_id},
            auth=False,
        )

    # Combined path parameter and partial-update body binding.
    @operation(OpMethod.PATCH, "/{server_id}", auth=True)
    def update(self, server_id: str, body: UpdateServer) -> Server:
        ...

    # Empty response handling without resource model fallback.
    @operation(
        OpMethod.DELETE,
        "/{server_id}",
        auth=True,
        status_code=204,
    )
    def delete(self, server_id: str) -> None:
        ...

    # Action operation returning a different model from the resource.
    @operation(
        OpMethod.POST,
        "/{server_id}/start",
        auth=True,
        status_code=202,
        errors={409: ServerConflictError},
    )
    def start(self, server_id: str) -> ServerJob:
        ...

    # Method-specific decorator as an alternative to operation().
    @operation.post(
        "/{server_id}/stop",
        auth=True,
        status_code=202,
    )
    def stop(self, server_id: str) -> ServerJob:
        ...

    # Operation-specific retry policy for a non-idempotent action.
    @operation(
        OpMethod.POST,
        "/{server_id}/restart",
        auth=True,
        status_code=202,
        retry=False,
    )
    def restart(self, server_id: str) -> ServerJob:
        ...
    
    # Complex imperative example
    def restart_if_online(self, server_id: str) -> ServerJob | None:
        server = self.retrieve(server_id)

        if server.status != ServerStatus.ONLINE:
            return None

        return self.execute(
            method=OpMethod.POST,
            path="/{server_id}/restart",
            path_params={"server_id": server_id},
            response=ServerJob,
            status_code=202,
        )