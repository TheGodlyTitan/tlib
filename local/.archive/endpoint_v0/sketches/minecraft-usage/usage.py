
from .client import MinecraftClient

minecraft = MinecraftClient()


world = minecraft.servers.worlds.get("example-world-id")
server_players = minecraft.servers.players.list()


# Parameterized namespace binding
server = minecraft.servers.bind(server_id="srv_001")

server.worlds.list()
server.worlds.retrieve("wld_001")
server.worlds.download("wld_001")