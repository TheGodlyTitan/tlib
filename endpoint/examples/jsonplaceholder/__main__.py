"""Show a few JSONPlaceholder calls: ``python -m jsonplaceholder``."""
from .client import JSONPlaceholder


def main() -> None:
    
    with JSONPlaceholder() as api:
        user = api.users.retrieve(1)
        posts = api.users.posts(1)
        todos = api.todos.list(user_id=1, completed=False)

        print(f"User: {user['name']}")
        print(f"Posts: {len(posts)}")
        print(f"Incomplete todos: {len(todos)}")


if __name__ == "__main__":
    main()
