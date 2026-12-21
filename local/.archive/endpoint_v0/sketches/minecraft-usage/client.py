from __future__ import annotations

# Endpoint

class Client:
    
    def __init__(
        self,
        base_url: str 
    ) -> None:
        self.base_url = base_url

class namespace:
    pass        

# End User

from .servers import Servers

class MinecraftClient(Client):
        
    
    # Static path bindings resolved during client initialization.
    @namespace(
        path="/{region}/servers/{version}",
        region="us",
        version="v1",
    )
    def us_servers(self) -> Servers:
        ...

    # Partially bound namespace; region is supplied dynamically.
    @namespace(
        path="/{region}/servers/{version}",
        version="v1",
    )
    def servers(self) -> Servers:
        ...
        
    # Fully static path.
    @namespace(path="/servers/v1")
    def global_servers(self) -> Servers:
        ...

    # Parameterized path with static bindings.
    @namespace(
        path="/{region}/servers/{version}",
        region="us",
        version="v1",
    )
    def us_servers(self) -> Servers:
        ...

    # Partially resolved path.
    @namespace(
        path="/{region}/servers/{version}",
        version="v1",
    )
    def regional_servers(self) -> Servers:
        ...

    # Fully dynamic path.
    @namespace(path="/{region}/servers/{version}")
    def servers(self) -> Servers:
        ...

    # Mounting an alternative namespace version.
    @namespace(
        path="/{region}/servers/{version}",
        region="us",
        version="v2",
    )
    def us_servers_v2(self) -> ServersV2:
        ...
        

client = MinecraftClient(
    base_url =  "https://api.minecraft.com/v1"
)