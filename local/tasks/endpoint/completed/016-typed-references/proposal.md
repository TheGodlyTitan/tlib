# 016: Typed References Proposals

- **Priority:** medium
- **Status:** implemented 2026-12-21. See "Result" under Remarks.
- **Source:** backlog entry B-03; written as proposal 008.

## Overview

Many APIs answer with links to other records: a Pokémon names its species by
URL. Endpoint can follow the link, but the link does not know what it leads
to, so every caller has to say. A caller who says the wrong model gets a
validation error at best.

This proposal (B-03) lets a reference carry its model in its type, as
`Reference[Species]`, and adds one function that reads the model back while the
program runs. `api.resolve(pikachu.species)` then returns a `Species`, and a
type checker knows it. Endpoint changes by one function and one line.

### Alignment
**Goal:** Follow a link in a response without naming the model it leads to.
**Done when:** `api.resolve(pikachu.species)` returns a `Species` and both type checkers infer it; the same works for a reference found in a listing; tests cover the standard-library, Pydantic and msgspec adapters.
**Assumptions:** A second real API was the condition for building this. The two in §1 are evidence of need; neither is an example in this repository yet.

## §1 - Current State Summary

`PokeAPI.resolve` takes a reference and a model
(`endpoint/examples/pokemon/client.py:92`). `Reference` holds a name and a URL
(`endpoint/examples/pokemon/models.py:28`), and ten fields and the listing use
it. The field's name is the only hint of what it leads to.

### A second API needs it

| API | What its documentation says | What it means here |
|---|---|---|
| [HL7 FHIR R4](https://hl7.org/fhir/R4/references.html), the health-records standard | A reference holds a relative or absolute URL. Each field names its allowed targets: [Observation.subject](https://hl7.org/fhir/R4/observation.html) is `Reference(Patient \| Group \| Device \| Location)` | The specification itself types its references. A client has nowhere to put that type |
| [D&D 5e API](https://www.dnd5eapi.co/docs/) ([source](https://github.com/5e-bits/5e-srd-api)) | Entities link to each other as `index`, `name` and `url` | The PokéAPI pattern again |

Checked live on 2026-12-21, the D&D class `wizard` alone linked to
proficiencies, ability scores, equipment, equipment categories and subclasses.

### Why the model is lost

A generic `Reference[Species]` can be declared today. What each adapter returns
for it was tested on 2026-12-21:

| Adapter | The decoded reference | Model kept |
|---|---|---|
| Pydantic | An instance of a class made for `Reference[Species]` | Yes |
| Standard library | A plain `Reference`, because `build_dataclass` constructs the class without its arguments (`endpoint/src/endpoint/adapters/structure.py:137`) | No |
| msgspec | A plain `Reference` | No |

Under msgspec, a named subclass such as `class SpeciesLink(Reference[Species])`
does keep it. The existing `type_arguments`
(`endpoint/src/endpoint/binding/generics.py:32`) reads it from the class.

`follow` is sound and stays as it is. It sends credentials only to the client's
own origin (`endpoint/src/endpoint/engine/requests.py:172-189`).

## §2 - Principle Evaluations

| Criterion | Now | Proposed | Why |
|---|---|---|---|
| The caller does not repeat what the API documents | violates | meets | The model moves from each call to one field declaration |
| A type checker knows the result | partially meets | meets | Today it believes whatever model the caller names |
| All three model libraries work | meets | partially meets | msgspec needs a named subclass for each target |
| No API's reference shape is built in | meets | meets | The SDK still owns the class and says where the URL is |
| Smallest change that works | meets | meets | One public function and one changed line |

## §3 - Proposed Upgrade

**Shape.** A new public function, `type_argument(value, generic)`, returns the
type that fills `generic`'s parameter for one decoded value. It raises
`DefinitionError` if nothing does. `build_dataclass` constructs the declared
`Reference[Species]` rather than the bare class, and Python then records the
argument on the instance.

**What an SDK writes.**

```python
@dataclass
class Reference[T]:
    name: str
    url:  str

@dataclass
class Pokemon:
    species: Reference[Species]

class PokeAPI(Client):
    def resolve[T](self, reference: Reference[T]) -> T:
        model = type_argument(reference, Reference)
        return self.follow(reference.url, model)
```

An async client writes the same with `await`. A listing declared as
`Page[EntityT]` works too: `for ref in api.species.list.items()` gives
references that already know their model. A prototype of this ran, and mypy and
pyright both inferred `Species`.

**Behaviour.** Existing models decode as before. A generic dataclass built by
the standard-library adapter gains Python's `__orig_class__` attribute, which
equality ignores.

**Data.** Nothing to convert.

**Cost.** A dataclass with `slots=True` cannot hold that attribute. It
needs a named subclass, as msgspec does. The error must say so.

### Rejected alternatives

| Alternative | Why it lost |
|---|---|
| Leave it as it is | The caller must know facts the API documents, and FHIR documents them for every field |
| A `Reference` class in Endpoint | PokéAPI, D&D and FHIR use three different sets of fields |
| A table from URL path to model | A type checker cannot read it, and it repeats the paths already mounted |
| A decoding hook for msgspec | It would make msgspec treat the reference as a foreign type and give up its own validation |

### Excluded on purpose

- **Relative URLs.** `follow` needs an absolute one, and D&D and FHIR send
  relative ones. Each joins to a different base, so the SDK's `resolve` adds it.
- **Fetching linked records automatically.** It would hide requests.
- **References inside the same document**, which FHIR allows. They need no
  request.

## §4 - Upgrade Roadmap

| Field | Phase 1: the function | Phase 2: the example |
|---|---|---|
| **Goal** | A decoded value can say what fills its type parameter | PokéAPI callers stop naming models |
| **Touches** | `binding/generics.py`, `adapters/structure.py`, the package exports, the models guide | `examples/pokemon/`, `tests/test_pokemon.py` |
| **Depends on** | None | Phase 1 |
| **Run** | Sequential | Sequential |
| **Gate** | Tests for all three adapters, a subclass, a slotted dataclass, an unfilled parameter, and two models that refer to each other | `resolve(pikachu.species)` and a walk over a listing pass, and both type checkers infer the model |
| **Breaks** | Nothing | The example's `resolve` loses its second argument |

## §5 - Risks and Open Questions

| Risk | Mitigation |
|---|---|
| A field typed with several models, such as FHIR's four, needs the adapter to choose | Pydantic and msgspec choose by a tag such as `resourceType`. Add a test before documenting it |
| A msgspec user meets the error first | The message names the fix: a subclass for each target |

**Open question: should PokéAPI stay the only example that uses this?** Only
the owner can decide how many examples to maintain. Default: yes. The D&D API
would repeat it, and a FHIR example would be much larger.

## Remarks

Not checked: a FHIR client built on Endpoint. Its documentation and a public
test server's responses were read.

### Result

Built as designed, with three additions found while testing:

- A frozen dataclass keeps its argument too. Python's own way of recording it
  fails there, so the adapter sets it directly.
- A subclass may name a model defined further down, as
  `Reference["Species"]`. msgspec models that link to each other need this.
- A reference to a record with no model is `Reference[Any]`, and resolves to
  plain data.

PokéAPI is the only example that uses it, as the open question proposed.
