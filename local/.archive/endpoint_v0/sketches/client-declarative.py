from endpoint import Client, Namespace, Resource, resource, scope

class MyClient(Client):
    # 1. Default base namespace for the client
    namespace = Namespace(version="v1")

    # Uses default namespace -> /v1/users
    @resource("users")
    def users(self) -> UsersResource: ...

    # 2. Static override -> /billing/v2/invoices (ignores client default)
    @resource("invoices", namespace=Namespace(prefix="billing", version="v2"))
    def invoices(self) -> InvoicesResource: ...

    # 3. Dynamic / Parameterized scope -> /games/<game_id>/v1/...
    @scope("games/{game_id}")
    def game(self, game_id: str) -> GameScope: ...


class GameScope(Client):
    # Inherits transport and "games/{game_id}" prefix from MyClient!
    namespace = Namespace(version="v1")

    @resource("users")
    def users(self) -> UsersResource: ...

    @resource("leaderboards")
    def leaderboards(self) -> LeaderboardsResource: ...
