"""The schema changes themselves, one module each.

Each ``vNNN_<what_it_does>.py`` holds one `Migration` as ``MIGRATION``,
numbered one past the last, and is listed in `registry.MIGRATIONS`. A
step that refuses a file raises `StorageError`; the runner reports it to
the caller as a `StorageMigrationError` naming the step.
"""
