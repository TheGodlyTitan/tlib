# --- Wrapper Author's Code (Using Pydantic OR msgspec) ---
import msgspec
from endpoint import Client, Namespace, Resource, resource, MsgspecAdapter

class User(msgspec.Struct):
    id: str
    username: str

class UsersResource(Resource[User]):
    # Resource[User] automatically knows _get() returns `User` and _list() returns `list[User]`!
    def get(self, id: str) -> User:
        return self._get(id)

    def list(self) -> list[User]:
        return self._list()

class MyClient(Client):
    namespace = Namespace(version="v1")
    adapter = MsgspecAdapter()  # Swap to PydanticAdapter() anytime with zero Resource changes!

    @resource("users", model=User)
    def users(self) -> UsersResource: ...
