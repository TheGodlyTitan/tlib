from __future__ import annotations

from endpoint import (
    Client,
    Namespace,
    Resource,
)


class MyClient(Client):

    def __init__(self, api_key: str, game_id: str | None = None) -> None:
        super().__init__(host="https://example.com", api_key=api_key)

        prefix = f"games/{game_id}" if game_id else ""
        self._ns = Namespace(prefix=prefix, version="v1")

        self.users = UsersResource(transport=self._transport, namespace=self._ns, path="users")
        self.groups = GroupsResource(transport=self._transport, namespace=self._ns, path="groups")


# --- Users & User Sub-Resources ---

class UsersResource(Resource):

    def __call__(self, user_id: str) -> UserItemResource:
        """Binds a specific user ID and exposes nested sub-resources."""
        return self._bind(user_id, UserItemResource)

    def get(self, id: str) -> User:
        return self._get(id)


class UserItemResource(Resource):
    """Represents /users/<user_id> and its child collections."""

    @property
    def inventory(self) -> UserInventoryResource:
        return self._child("inventory", UserInventoryResource)

    @property
    def groups(self) -> Resource:
        return self._child("groups")

    @property
    def settings(self) -> UserSettingsResource:
        return self._child("settings", UserSettingsResource)


class UserInventoryResource(Resource):
    def get(self) -> UserInventory:
        return self._get()


class UserSettingsResource(Resource):
    def get(self) -> UserSettings:
        return self._get()

    def update(self, payload: dict) -> UserSettings:
        return self._update(payload)


# --- Groups & Group Sub-Resources ---

class GroupsResource(Resource):

    def __call__(self, group_id: str) -> GroupItemResource:
        """Binds a specific group ID and exposes nested sub-resources."""
        return self._bind(group_id, GroupItemResource)

    def get(self, id: str) -> Group:
        return self._get(id)


class GroupItemResource(Resource):
    """Represents /groups/<group_id> and its child collections."""

    @property
    def users(self) -> Resource:
        return self._child("users")

    @property
    def settings(self) -> GroupSettingsResource:
        return self._child("settings", GroupSettingsResource)


class GroupSettingsResource(Resource):
    def get(self) -> GroupSettings:
        return self._get()


# --- End-User Usage ---
client = MyClient(api_key="secret", game_id="gamealpha")

USER_ID = "user-1"
GROUP_ID = "group-1"

# Top-level calls -> GET /games/gamealpha/v1/users/user-1
user = client.users.get(USER_ID)

# Stacked sub-resource calls -> GET /games/gamealpha/v1/users/user-1/inventory
inventory = client.users(USER_ID).inventory.get()

# Stacked update -> PATCH /games/gamealpha/v1/users/user-1/settings
client.users(USER_ID).settings.update({"theme": "dark"})

# Group members -> GET /games/gamealpha/v1/groups/group-1/users
members = client.groups(GROUP_ID).users.list()
