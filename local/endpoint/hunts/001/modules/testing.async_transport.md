# Module: testing.async_transport

- Stage: verified
- File: endpoint/src/endpoint/testing/async_transport.py

## Considered

- messages.async_stream-E2 (now testing.transport-01) is confirmed here too. The change to this module is part of testing.transport-01.
- The head-content test gap is testing.transport-02.
- It repeats `MockTransport` rather than sharing a base: the docstring's reason (neither may stand in for the other) holds, and the shared part is already `MockRouter`.

Every mutation tried is in `../original/modules/testing.async_transport.md`.

## Minor

- none

## Unproven

- none
