# Module: engine.log

- Stage: verified
- File: endpoint/src/endpoint/engine/log.py

## Considered

- No `NullHandler` is added to the logger. The Python logging HOWTO suggests one for libraries, but it would hide the warnings `exchange` logs when a cache fails, in an application that configured no logging.

Every mutation tried is in `../original/modules/engine.log.md`.

## Minor

- none

## Unproven

- none
