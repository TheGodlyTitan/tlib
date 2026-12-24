# Module: params.path

- Stage: verified
- File: endpoint/src/endpoint/params/path.py

## Considered

- The name `Path` is also `pathlib.Path`. It matches `Query`, `Header` and `Body`, and it is public. Files that need both are rare and can use `import pathlib`.
- `path.py` checks nothing about its placeholder. The check needs the template, so `binding.resolve.resolve_marker` does it and raises `DefinitionError`.
- `location` is a property that returns a constant. It overrides the abstract hook on `Param`, like the other three markers.

Every mutation tried is in `../original/modules/params.path.md`.

## Minor

- none

## Unproven

- none
