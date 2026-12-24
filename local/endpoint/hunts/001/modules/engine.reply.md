# Module: engine.reply

- Stage: verified
- File: endpoint/src/endpoint/engine/reply.py

## Considered

- `head_of` asks `isinstance(reply, Response)`, not for the two stream classes. There are three kinds of reply, and two share `.response`.

Every mutation tried is in `../original/modules/engine.reply.md`.

## Minor

- none

## Unproven

- none
