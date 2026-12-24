---
number: "022"
name: "Component Unification"
status: complete
commit: e69ba45
---
# 022: Component Unification Proposals

- **Priority:** medium. Cheapest before `0.1.0`, because it removes public names.

## Overview

An SDK author declares each part of an API as a component and mounts it on a
client or on another component. Today that means choosing one of four classes
(`Namespace`, `Resource`, `AsyncNamespace`, `AsyncResource`) and one of two
decorators (`@namespace`, `@resource`). The decorator is checked against where
it is used, the class never is, and the four classes hold no code. The author
states one fact three times, and two of the three can disagree with no error.

**Recommendation: build all three phases.** This proposal keeps the split
between blocking and awaited components, merges
`Namespace` into `Resource` in each mode, and replaces the two decorators with
one `@mount` that works on a client and on a component. It also closes a gap
where a declaration can replace `request` or `follow`, and stops parsing the
same path each time a mount is read.

The payoff is one class per mode and one decorator to learn, a placement rule
that no longer exists to be broken, and mount reads that cost less than half
as much.

It answers the owner's request to examine whether blocking and awaited classes
should merge, what separates a namespace from a resource, and whether a design
exists that is easier to use and costs no speed. The first version of this
proposal was rejected on implementation defects; on Dec 23, 2026 the owner
asked for a rewrite "keeping the idea and reevaluating the implementation".

### Alignment
**Goal:** Make Endpoint's component classes easier to choose and use, with no loss of speed.
**Done when:** A mount named `request` or `follow` on a client, and an operation or mount named `request` on a component, raise `DefinitionError` at definition in both modes; a mount on a mixin does the same for any name reserved on a client or a component; a test shows that a second read of a mount never calls `PathTemplate.parse`; `endpoint` exports `Resource`, `AsyncResource` and `mount`, and not `Namespace`, `AsyncNamespace`, `namespace` or `resource`; from `endpoint/` with the `dev` extras, `pytest`, `mypy`, `pyright`, `ruff check src tests examples scripts` and `python scripts/check_package.py` pass; `python -m endpoint.twin --check aio.py client.py` passes in `examples/github`, `examples/httpbin` and `examples/minecraft`; the search in the phase 3 gate finds nothing.
**Assumptions:** Endpoint is unreleased (`endpoint/CHANGELOG.md:3`), so a rename needs no deprecation period. `scrydex`, `integrity` and `icollect` do not import it yet (searched for `from endpoint` and `import endpoint`, Dec 23, 2026), so only `endpoint/` and one note under `local/` change.

## §1 - Current State Summary

### What a component is

`BaseComponent` holds the declared state (`PATH`, `MODEL`, `ERRORS`, `AUTH`,
`HOST`), binding, URL building and the error and credential lookups
(`endpoint/src/endpoint/components/base.py:37-277`). `SyncComponent` and
`AsyncComponent` each add one method, `request`, and differ only in how it
sends (`endpoint/src/endpoint/components/component.py:89-95`,
`endpoint/src/endpoint/components/async_component.py:89-95`). The four public
classes are subclasses of those two holding only a docstring
(`endpoint/src/endpoint/components/namespace.py:11`,
`endpoint/src/endpoint/components/resource.py:11`,
`endpoint/src/endpoint/components/async_namespace.py:11`,
`endpoint/src/endpoint/components/async_resource.py:11`).

### The blocking and awaited split is sound

`endpoint/docs/execution.md:33-66` records why components are written once per
mode. A component may hold ordinary methods that call its operations, and one
body cannot both block and await. `Mount.check_mode` refuses a blocking
component under an awaited parent and the reverse
(`endpoint/src/endpoint/mounts/mount.py:211-221`). Nothing here changes that.

### The kind is stated three times and enforced once

`check_mount` compares the decorator's kind with the class that owns the mount
and never looks at the class being mounted
(`endpoint/src/endpoint/mounts/rules.py:17-45`). Run on Dec 23, 2026, this
gives no error:

```python
class Leaf(Namespace[dict]): ...
class Top(Resource[dict]):
    @resource()
    def leaf(self) -> Leaf: ...       # a Namespace, mounted with @resource

class C(Client):
    HOST = "https://example.com"
    @namespace()
    def top(self) -> Top: ...         # a Resource, mounted with @namespace
```

The decorator carries no information either: the owner already decides which
one is legal. After the check, `Mount.__get__` treats both alike and reads the
parent's prefix from the owner (`endpoint/src/endpoint/mounts/mount.py:167-178`).
`endpoint/src/endpoint/components/__init__.py:10-11` says `check_mount`
enforces the difference between the kinds, which reads as a check on the class
and is not one.

### Keeping both kinds was a recorded decision

The pre-implementation outline says "DECIDED: keep both"
(`local/endpoint/legacy/outline.md:184`) and has the two decorators enforce
where each kind mounts (`local/endpoint/legacy/outline.md:209-212`). It also
says that apart from placement "Nothing else differs"
(`local/endpoint/legacy/outline.md:187-190`), and to revisit the rule
if a component usable at both depths forces duplication
(`local/endpoint/legacy/outline.md:214-218`).

### A declaration can replace `request` and `follow`

I-010 (`local/endpoint/issues.md:296`, closed) reserved the names Endpoint uses
so that no declaration hides them. Both sets are built from the shared base
class: `COMPONENT_NAMES` from `BaseComponent`
(`endpoint/src/endpoint/components/base.py:280-283`) and `CLIENT_NAMES` from
`BaseClient` plus names listed by hand, `close` among them
(`endpoint/src/endpoint/clients/base.py:310-313`). Methods added by the mode
classes are missed: `request` on components, `request` and `follow` on
clients. Comparing `dir()` of the four classes with the two sets on Dec 23,
2026 found no other gap. Reproduced: an operation named `request` on a
component, and a mount named `request` on a client, are both accepted and
replace the method.

The test that guards the sets reads instance attributes only
(`endpoint/tests/test_binding.py:370-373`), so it cannot see this.

### A mixin's mounts are checked when declared

A mixin is neither a client nor a component. `Mount.__set_name__` picks the
reserved set from the decorator's kind
(`endpoint/src/endpoint/mounts/mount.py:72-78`), so a bad name on a mixin
raises at once. The placement rule is checked again on each read, which I-050
added (`endpoint/src/endpoint/mounts/mount.py:164`). Removing the kind removes
what `__set_name__` uses to choose.

### Each mount read parses the same paths again

A mount returns a fresh component on every read, by design
(`endpoint/src/endpoint/components/base.py:42-43`). Doing so parses strings
that never change: `"/"` in `BaseComponent.__init__`
(`endpoint/src/endpoint/components/base.py:79`), `"/"` for a client parent
(`endpoint/src/endpoint/mounts/mount.py:169`), and the mount's path or its
child's `PATH` (`endpoint/src/endpoint/mounts/mount.py:132-137`). A profile of
3,000 two-level reads put `PathTemplate.parse` at 55% of the time. The request
plan is already built once and cached
(`endpoint/src/endpoint/operations/base.py:243-247`).

### Baseline

On Dec 23, 2026, Windows, Python 3.14.7, `dev` extras: 2,036 passed and 1
skipped. `mypy` and `pyright` pass. `mypy` does not read `typecheck.py` as
configured, and naming that file reports 12 `unused-coroutine` errors, because
it leaves coroutines unused on purpose. `pyright` reads it and passes.

## §2 - Principle Evaluations

The criteria come from what components are for: stating, with one clear
choice, how an API's paths nest, without letting a declaration break the
framework or adding cost to each call.

| Criterion | Current | Proposed | Evidence |
|---|---|---|---|
| One choice per fact | violates: class, decorator and owner all state the kind | meets: the owner alone decides | `endpoint/src/endpoint/mounts/rules.py:17-45` |
| Documentation matches behaviour | partially meets: the package docstring implies a check on the class | meets: the kinds and the check are gone | `endpoint/src/endpoint/components/__init__.py:10-11` |
| No declaration hides a framework method | partially meets: `request` and `follow` are missed | meets: both are reserved, and a test compares the sets with the public classes | `endpoint/src/endpoint/clients/base.py:310-313` |
| A mixin may use any name its inheritor allows | meets: the kind picks the set | partially meets: a mixin mount is refused names reserved only on the other kind | `endpoint/src/endpoint/mounts/mount.py:72-78` |
| Mount reads add little to a call | partially meets: over half of a read is repeated parsing | meets: a repeated read parses nothing | Timing in §3 |

Exact types in both modes, the mode check, and the shared request logic are
sound and stay as they are.

## §3 - Proposed Upgrade

### Reserve the missed names

Add `"request"` and `"follow"` to the names listed by hand in `CLIENT_NAMES`,
and `"request"` to `COMPONENT_NAMES`. The sets live beside the base classes,
which the mode classes import, so they cannot be computed from the mode
classes there.

Extend `test_the_kept_names_are_every_attribute_there_is` to check that each
name in `dir()` of `Client`, `AsyncClient` and the public component classes,
those starting with `__` aside, is in its set. A method added later then fails
the test until it is reserved.

### Parse each declared path once

- Add `ROOT_PATH = PathTemplate("/")` to
  `endpoint/src/endpoint/messages/template.py`, exported from `messages`. Use
  it at `endpoint/src/endpoint/components/base.py:79` and
  `endpoint/src/endpoint/mounts/mount.py:169`.
- Keep the parsed path on the `Mount`, beside the child class it already keeps:

```python
def template(self) -> PathTemplate:
    if self.path is None:
        child     = self.resolve_child()
        self.path = (
            child.path_template() if self.declared is None
            else PathTemplate.parse(self.declared)
        )
    return self.path
```

`__init__` sets `self.path: PathTemplate | None = None`. `PathTemplate` is
frozen (`endpoint/src/endpoint/messages/template.py:35-36`), so sharing one is
safe. `path_template` needs no cache of its own, since only
`Mount.template` calls it.

### One class per mode and one decorator

**This reverses the outline's decision to keep both kinds.** That decision
rested on a rule authors could apply without guessing, enforced so that it
never became a question. As built, the rule is enforced on the decorator only,
where the owner already gives the answer, so it can reject a mistake but never
tells the author or the framework anything new. The class, which is what
authors choose first, is not checked. The duplication the outline said to watch
for has not been shown and is not the reason. Approving this proposal replaces
that decision.

Remove `Namespace`, `AsyncNamespace`, `namespace`, `resource`, `check_mount`
and `mounts/rules.py`. `Resource` and `AsyncResource` stay as they are but for
their docstrings. `mount` takes the arguments `namespace` takes now.

```python
class Bills(AsyncResource[BillPage]):
    PATH = "/bill"

    @mount(path="/{congress}/{bill_type}/{bill_number}/actions")
    def actions(self) -> Actions: ...


class Congress(AsyncClient):
    HOST = "https://api.congress.gov"

    @mount(path="/v3/bill")
    def bills(self) -> Bills: ...
```

`Mount` loses its `kind` argument and attribute. Its messages say `@mount`,
and its `repr` becomes `<Mount bills /v3/bill>`. The reserved set comes from
the owner:

```python
if issubclass(owner, BaseClient):
    reserved = CLIENT_NAMES
elif issubclass(owner, BaseComponent):
    reserved = COMPONENT_NAMES
else:
    # Either kind may inherit a mixin, so it keeps clear of both.
    reserved = CLIENT_NAMES | COMPONENT_NAMES
check_name(owner, name, reserved)
```

A mixin is checked when it is declared, not when a mount is read. In
`class C(Resource, Mixin)`, a mixin mount named `attach` loses to the method
`Resource` inherits, so its `__get__` never runs and a check there would
never fire.

**Module name.** Rename `mounts/mount.py` to `mounts/declared.py`. The package
will export a function named `mount`, which would hide a module of that name.
`operations/declared.py` beside `operations/decorators.py` already follows
this pattern.

**What callers see.** Renamed classes and decorator. Every URL, binding, error
map, credential choice and mode check is unchanged. A mixin's mount may now be
inherited by a client or a component, where one of the two raised before.

**Data.** No stored data, configuration or file format changes.

**Cost.**

- A class name no longer hints whether a component is top level. An SDK that
  wants the hint can put it in its own class names.
- A mixin mount can no longer use a name reserved only on the other kind. That
  is 15 more names for a mixin meant for clients, such as `bind`, and 17 more
  for one meant for components, such as `host` or `close`. The error appears
  at definition, and declaring the mount on the class itself avoids it.
- The rename is wide: 71 tracked files name a removed class or decorator
  (`git grep`, Dec 23, 2026).

### Trial

The whole design was built in a scratch copy of `endpoint/` at `e69ba45` on
Dec 23, 2026, and nothing in this repository was changed. 2,076 tests passed
and 1 was skipped. `mypy`, `pyright`, `ruff`, the three twin checks and
`scripts/check_package.py` passed. `src/` lost 188 lines and gained 52. Phases
1 and 2 also passed the tests and `mypy` without phase 3.

Three alternating runs of the old and new code gave these ranges for a client
two mounts deep, with a mock transport:

| Measure | Before | After |
|---|---|---|
| One mount read | 14.0 to 14.9 µs | 5.0 to 6.1 µs |
| `client.top.leaf.get` | 34.9 to 36.4 µs | 13.3 to 15.7 µs |
| Whole mocked call | 127 to 151 µs | 99 to 119 µs |

The machine was noisy, so read the ratios, not the times. Next to a real
network round trip the saving is small.

### Rejected alternatives

| Alternative | Property that lost it |
|---|---|
| Merge blocking and awaited classes too | A component method that calls its own operations still needs two trees (`endpoint/docs/execution.md:33-66`) |
| Enforce the class kind in `check_mount` | Three markers would still have to agree, and one class could not be mounted both on a client and on a component |
| Merge the classes, keep both decorators | The author still picks a decorator whose answer the owner gives |
| Add `mount` beside the old names, move callers, then delete the old names | Protects callers outside the repository, and there are none. It costs two extra changes to the public interface record |
| Check a mixin's mounts from `__init_subclass__` on the client and component | Keeps every name a mixin can use today, but must walk each class in the MRO, since a hidden mount is absent from the merged members. That is more machinery than the lost names justify |
| Cache child components on their parent | `bind` copies a component shallowly (`endpoint/src/endpoint/components/base.py:147`), so the copy would share children holding old values |
| Cache every `PathTemplate.parse` | `request()` parses paths given at run time (`endpoint/src/endpoint/messages/addresses.py:56`), so the cache would grow with caller input |
| Do nothing | Leaves two public classes whose only difference is unchecked, and two framework methods a declaration can replace |

### Deliberately excluded

- **Folding `SyncComponent` into `Resource`.** `Resource` would then be the only
  subclass, but the base is what `check_mode` and `Operation.__get__` test
  against, and merging them helps no caller.
- **The other places that parse `"/"`**
  (`endpoint/src/endpoint/clients/base.py:281`,
  `endpoint/src/endpoint/testing/inventory.py:81`). Neither is on the mount
  path.
- **Old names in `local/endpoint/legacy/` (the outline included),
  `local/endpoint/issues.md`, `tasks/` and `.trail/learnings/`.**
  They record what was true when written.

## §4 - Upgrade Roadmap

The phases run in order. Paths without a line number are relative to
`endpoint/`. Phases 1 and 2 are worth landing even if phase 3 is not.

| Field | Phase 1: reserved names | Phase 2: parse once | Phase 3: one class, one decorator |
|---|---|---|---|
| **Goal** | No declaration can replace `request` or `follow` | A repeated mount read parses no path | One class per mode, one decorator, and no trace of the old names |
| **Touches** | `src/endpoint/clients/base.py`, `src/endpoint/components/base.py`, `tests/test_binding.py`, `CHANGELOG.md` | `src/endpoint/messages/template.py`, `src/endpoint/messages/__init__.py`, `src/endpoint/components/base.py`, `src/endpoint/mounts/mount.py`, `tests/test_binding.py` | See "Phase 3 in detail" |
| **Gate** | The extended kept-names test passes, and fails if either new name is taken back out. The two tests parametrized over the sets cover each name. `pytest` and `mypy` pass | The new parse-count test passes (see below). `pytest` and `mypy` pass | Every "Done when" check, and the searches below |
| **Breaks** | A class that declares one of those names raises. Rename it | Nothing | `Namespace` becomes `Resource`, `AsyncNamespace` becomes `AsyncResource`, `@namespace` and `@resource` become `@mount`. The exported `Mount` class no longer takes `kind`. A mixin mount using a name reserved on either kind raises |

### The phase 2 test

It replaces `PathTemplate.parse` with a counter and reads two mounts twice, one
using the child's `PATH` and one passing `path=`. The first read parses and the
second does not. Declare the test's components at module level, since Endpoint
cannot resolve a return annotation naming a class local to a function.

### Phase 3 in detail

**Files.**

- `src/endpoint/`: `components/`, `mounts/` and `__init__.py`; and messages or
  docstrings in `clients/`, `operations/`, `engine/runtime.py` and
  `errors/configuration.py`.
- `examples/`, with each `client.py` that has an `aio.py` regenerated by
  `endpoint.twin`; `tests/`, `tests/typing/` included; `docs/`; `README.md`;
  `scripts/user_check.py`.
- `tests/public_interface.txt`, rewritten by
  `python tests/test_public_interface.py`.
- `CHANGELOG.md`: a new entry, and the unreleased entries at lines 90 and
  122-123, which describe the old decorators.
- `../local/endpoint/prompts/scrydex-rewrite.md`, line 22.

**Not mechanical.** A search and replace gets these wrong:

- `endpoint/tests/test_reliability.py:48` defines a helper named `mount`, which would
  hide the decorator. Rename the helper and its two uses.
- Files that import both kinds end up importing one name twice.
- `endpoint/tests/test_core.py:333` and `:344` test the placement rule. Delete them.
  `endpoint/tests/test_binding.py:333` tests it for mixins. Replace it with one test
  that a mixin's mount works on a client and on a component, and one that it
  is refused every name in either reserved set.
- `endpoint/tests/test_core.py:371`, `endpoint/tests/test_generics.py:379` and
  `endpoint/tests/test_client.py:307` match message or `repr` text that changes.
- `endpoint/tests/test_samples.py:52` and `:66` recognise the decorators by name.
- `endpoint/src/endpoint/errors/configuration.py:17` gives a `@resource`
  mounted on a `Client` as an example of an error. Renamed, it describes
  legal code. Remove the example.
- Prose that explains the two kinds needs rewriting, not renaming:
  `endpoint/README.md:98-125`, `endpoint/docs/architecture.md:16-17`, the start of
  `docs/guides/components.md`, `endpoint/docs/reference.md:18-30`, and the docstrings
  of `components/__init__.py`, `Resource` and `AsyncResource`.

**Searches.** From `endpoint/`, this finds nothing:

```
git grep -nE '\b(Async)?Namespace\b|@(namespace|resource)\b|\bcheck_mount\b' -- . ':!CHANGELOG.md'
```

Then read what `git grep -niE '\bnamespaces?\b' -- . ':!CHANGELOG.md'` lists.
Only XML namespaces, a game's namespace in the scrydex example, and the shared
scope in `tests/test_samples.py` should remain.

## §5 - Risks and Open Questions

### Risks

| Risk | Mitigation |
|---|---|
| The rename leaves broken text that still runs, such as "a Resource or Resource" | Phase 3 lists the prose to rewrite, and the diff of `docs/` and `README.md` is read in full |
| A test passes against the installed or original package, not the changed one | Run `pytest` from inside `endpoint/`, which puts its own `src` first |
| Code changes under this proposal before it is built, since task 021 is reviewing the same package | `check_proposal.py --changed` before starting |

### Open questions

None. The owner answered these on Dec 23, 2026:

1. **What is the merged class called?** `Resource` and `AsyncResource`.
2. **What is the decorator called?** `mount`, matching `Mount` as `operation`
   matches `Operation`.
3. **Build all three phases, or only 1 and 2?** "Which ever is the best". That
   is all three: phase 3 is the ease-of-use change and is cheapest while
   Endpoint is unreleased. It reverses the outline's decision to keep both
   kinds.

## Review

### First version, rejected 2026-12-23

Reviewer: agent (Claude Sonnet 5.6), which rejected it at the owner's request
to approve or reject. It found the direction sound and the implementation not.
The answers below are the author's.

- [x] F1: A mount named `request` on a client is still accepted.
  Answer: `CLIENT_NAMES` gains `request`, and `follow`, which had the same gap.
- [x] F2: Checking a mixin's names in `Mount.__get__` loses the error.
  Answer: a mixin is checked at definition against both sets.
- [x] F3: "`mypy` passes on `typecheck.py`" cannot pass.
  Answer: the gate is now the configured `mypy` and `pyright` runs.
- [x] F4: Phase 3 leaves out the public interface record and the `Mount`
  signature.
  Answer: the rename is one phase that lists both.
- [x] F5: The rename phases miss files, and their search matches `build/`.
  Answer: phase 3 lists them from a trial run and uses `git grep`.

### Second version, 2026-12-23

Reviewer: agent (Claude Opus 5.6), 2026-12-23, not the author.
Checked: opened every citation and corrected four line ranges (the mixin
re-check and the parent lookup in `mount.py`, the plan cache in
`operations/base.py`, and `reference.md`, whose range left out the
`AsyncNamespace` row). Reran the counts (71 files, 15 and 17 names, 2,036
passed and 1 skipped, 12 `typecheck.py` errors) and reproduced the kind
mismatch, the replaced `request` and `follow`, and the 55% profile. Built all
three phases separately from the author, in a copy at `e69ba45`. Phases 1 and 2
passed `pytest` and `mypy` alone. With phase 3, `pytest`, `mypy`, `pyright`,
`ruff`, the three twin checks and `check_package.py` passed. Most explanatory
prose was not rewritten there, so the phase 3 searches were not brought to
their final state. A mount read took about a quarter of the old time, two
mounts and an operation under half, and a mocked call about a fifth less. F1 to
F5 are answered in the body and ticked. The line counts of the author's trial
were not checked.

- [x] F6: The proposal reverses a recorded decision without saying so.
  `local/endpoint/legacy/outline.md:184` reads "DECIDED: keep both", and
  `local/endpoint/legacy/outline.md:209-212` decides that the placement rule is
  enforced by the two decorators. The skill requires a proposal that
  contradicts a documented decision to say so, and why, and the owner should
  see it before approving. The same section accepts that a component usable at
  both depths must be declared or mounted twice, and says to revisit if that
  forces duplication (`local/endpoint/legacy/outline.md:214-218`). Cite it, give
  the reason for reversing it, and add the outline to the files left unchanged
  under "Deliberately excluded".
  Answer: §1 cites the decision, §3 says it is reversed
  and why, open question 3 puts it to the owner, and the outline is listed as
  left unchanged. The note below is now in the "Not mechanical" list.
- Note: `endpoint/src/endpoint/errors/configuration.py:17` gives "a `@resource`
  mounted on a `Client`" as an example of an error. Renamed, it describes legal
  code. The file is under **Touches**, but belongs in the "Not mechanical" list.

Recheck: agent (Claude Sonnet 5.6), 2026-12-23, not the author.
Checked: F6 is answered and ticked. The body cites the decision, says Proposed
Change reverses it and gives a reason that matches `check_mount` and
`Mount.__get__`; the outline is listed as left unchanged, and the
`endpoint/src/endpoint/errors/configuration.py:17` item is in "Not mechanical". Corrected one citation:
"Nothing else differs" is at `local/endpoint/legacy/outline.md:187-190`, not in
the range that followed it. Read the whole proposal once as an implementer and
found nothing to open. Did not rebuild the design, rerun tests or timings, or
reopen the citations the earlier review covered.

- Note: "never tells the author or the framework anything new" is slightly
  strong. For a mixin, the decorator's kind is what picks the reserved set
  (`endpoint/src/endpoint/mounts/mount.py:77-78`), which the proposal covers
  under "A mixin's mounts are checked when declared".

### Layout change, 2026-12-23

The author moved the text to the numbered layout and recorded the owner's
answers. The design, scope and goal are unchanged.

## Decision

approved by the owner, 2026-12-23. All three phases. The merged classes are
`Resource` and `AsyncResource`, and the decorator is `mount`.

## Result

Implemented by an agent (Claude Sonnet 5.6), 2026-12-23, all three phases, on
branch `endpoint-restructure` from `95c9dde`, left uncommitted. Windows, Python
3.14, `dev` extras, run from `endpoint/`.

**Gates.** Phase 1: 2,039 passed and 1 skipped, `mypy` clean; taking `request`
or `follow` out of `CLIENT_NAMES`, or `request` out of `COMPONENT_NAMES`, each
made the kept-names test fail. Phase 2: 2,040 passed and 1 skipped, `mypy`
clean.

**Done when.**

| Check | Outcome |
|---|---|
| `request` and `follow` refused in both modes, and every reserved name on a mixin | Passed: all 49 declarations raised `DefinitionError` in a one-off script (4 on clients, 4 on components, 41 on a mixin) |
| A second read of a mount never calls `PathTemplate.parse` | Passed: `test_a_second_read_of_a_mount_parses_no_path` |
| `endpoint` exports `Resource`, `AsyncResource`, `mount` and none of the old names | Passed |
| `pytest` | Passed: 2,076 passed, 1 skipped |
| `mypy` | Passed: 229 source files |
| `pyright` (with `--pythonpath`) | Passed: 0 errors |
| `ruff check src tests examples scripts` | Passed |
| `python scripts/check_package.py` | Passed: wheel and sdist, three installs each |
| Twin `--check` in `github`, `httpbin`, `minecraft` | Passed |
| First phase 3 search, untracked files included | Passed: nothing |
| Second phase 3 search | Passed: only XML namespaces, a game's namespace in the scrydex example, and the shared scope in `tests/test_samples.py` |

**Built differently.** As proposed, with these details it did not spell out:

- The helper in `tests/test_reliability.py` is `mounted_as`.
- `tests/test_samples.py` now puts every bare `@mount` sample on a `Client`,
  since the decorator no longer says which parent it had.
- Two test names and a variable in the scrydex example say "resource" where
  they said "namespace".
- `docs/guides/components.md` is titled "Resources", and links to it say so.

**Left as is.** Example classes named `SeriesNamespace`, `GraphNamespace`,
`ForecastNamespace`, `ArchiveNamespace`, `PokemonNamespace` and
`SpeciesNamespace` keep their names. Neither search matches them.

**Not run.** Integration and live tests. The timings in §3 were not measured
again.
