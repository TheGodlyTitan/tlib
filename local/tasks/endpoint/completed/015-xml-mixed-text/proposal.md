# 015: Keep all text when decoding XML

- **Priority:** low
- **Status:** proposed 2026-12-21

## Problem

`XMLCodec.read_element` reads an element's leading text and ignores the text after
each child (`src/endpoint/codecs/xml_codec.py:64`). httpbin's own document contains
`<item>Why <em>WonderWidgets</em> are great</item>`, which decodes to:

```python
{"em": "WonderWidgets", "text": "Why"}
```

"are great" is lost without an error. In the same way, an attribute called `text` is
overwritten: `<a text="attr">body</a>` decodes to `{"text": "body"}`.

## Examples affected

- [httpbin](../../httpbin.md): its real `/xml` document loses text. The test hides this
  by serving a simplified one.
- [NWS](../../nws.md) and [FRED](../../fred.md) also decode XML. No loss was found in
  their fixtures or in the live NWS feed, so neither records an improvement.

## Proposed change

- Where text follows a child element, set `text` to all of the element's text in reading
  order, children included: `"Why WonderWidgets are great"`. The children's own keys stay.
- Where an attribute or child is also called `text`, collect both into a list, as the
  codec already does for any repeated name.

Both rules are about XML and not about an API.

## Alternatives

- **Leave it to each example.** The text is gone before an example sees the value.
- **Raise on mixed content.** Safe, but one `<em>` would make a whole document unreadable.
- **Keep the order of text and children as a list.** Complete, but changes the shape of
  every element for a rare case. Such a caller can read `response.content` directly.
- **Document the loss only.** The cheapest choice, and reasonable if no planned API sends
  mixed content.

## Compatibility

Elements without text after a child decode exactly as before. For mixed content, `text`
becomes longer. The class docstring needs the new rule.

## Review

**Overall:** proceed with changes. Losing text silently is wrong and the fix is small.
The rule for mixed content should not depend on where the text sits, and the name
clash has a crash the proposal missed.

Paths are relative to `endpoint/`. With the changes below applied to a copy of the
package, the suite (without `test_docs.py`) and strict `mypy` passed.

### Recommendations

#### Keep text that follows a child

- **Verdict:** improve
- **Reason:** the loss is confirmed. But the proposed rule gives `text` two meanings.
  `Why <em>W</em> are great` would give the whole sentence, while `Why <em>W</em>`
  would still give only `"Why"`. An SDK could not tell whether `text` includes its
  children without knowing how the sentence ended.
- **Change:** use one rule. If an element has children and any text of its own, before
  or after a child, `text` is all of its text in reading order:
  `"".join(element.itertext()).strip()`. Whitespace used only for indentation does not
  count. The second example becomes `"Why W"`.

#### Collect clashing names into a list

- **Verdict:** improve
- **Reason:** the overwrite is confirmed for both an attribute and a child called
  `text`, and a list matches what the codec already does for an attribute and a child
  that share a name. The same code also crashes. When `lists` names a child and an
  attribute has that name, `read_element` appends to a string:
  `XMLCodec(lists=("entry",))` on `<f entry="q"><entry>1</entry></f>` raises
  `AttributeError` (`src/endpoint/codecs/xml_codec.py:66`).
- **Change:** move the "add, or turn into a list" step into one method, and use it for
  children and for `text`. This fixes both problems. The crashing document then gives
  `{"entry": ["q", "1"]}`.

### Required cascading changes

- `XMLCodec`'s class docstring: state both rules. It says text "beside attributes" is
  kept under `text`, and does not mention children.
- `docs/guides/models.md`: add one sentence beside the note on lists.
- `tests/test_formats.py`: test text before, after and around a child, both clashes, the
  `lists` crash, and an indented document that must not gain a `text` key.
- `tests/loopback.py:25`: serve httpbin's real document, so the example stops hiding the
  problem.
- `CHANGELOG.md`: list it under Fixed.

The compatibility section also needs a correction when this is implemented: an element
with text only before a child changes too. That is acceptable, since 0.1.0 is
unreleased.

### Out of scope

- Keeping the order of text and children as a structure. The proposal is right that
  such a caller should read `response.content`.
- Writing XML.

### Conflicts and dependencies

- Do it before **010**, which starts decoding error bodies with this codec.

### Open questions

- None.
