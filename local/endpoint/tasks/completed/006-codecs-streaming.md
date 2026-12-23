# 006 — Codecs and streaming

Status: accepted 2026-12-21; implemented in the working tree.
Source: NWS, FRED, Minecraft, Stripe.

## Problem

Responses are not always JSON and not always small.

## Existing behavior

JSON through an adapter, or raw bytes held in memory. `media_type=` was stored
and ignored.

## Proposed behavior

A codec per media type turns bytes into plain values, and the adapter builds
the model. `Stream` hands over an unread body.

## Architectural responsibilities

Codecs know formats, adapters know models, and the pipeline joins them.

## Public interface changes

New: `Codec`, `XMLCodec`, `CSVCodec`, `FormCodec`, `CODECS`, `Stream`,
`AsyncStream`.

## Implementation options

For a mismatched label: 1. ignore it, 2. warn, 3. raise.

## Recommended implementation

Option 3. Decoding the wrong format gives a confusing error later. A missing
label or `application/octet-stream` is accepted.

## Compatibility

An operation with `media_type=` rejects a mislabelled response.

## Testing strategy

Captured NWS and FRED bodies; stream closing over a real socket.

## Acceptance criteria

- One model is built from two formats.
- An abandoned stream releases its connection.

## Owner decision

Accepted: media types are strict. Parameters such as `version=1` are sent but
not compared (B-13).
