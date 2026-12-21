# Code Placement: Upgrade Proposal

Snapshot taken 2026-12-15, against `domain-namespace` at `db30089`.

> **Note on the starting point.** The prompt names
> `.local/branches/code-placement/code-placement.md`. No such file exists;
> the hypothesis document in that folder is `notes.md`, and that is what
> this proposal tests. Every reference below to "the notes" means
> `.local/branches/code-placement/notes.md`.

## 1. Summary

The layout's shape is right and the evidence says so: across 241 modules and
695 import edges there are **zero** edges from a shared folder into a game
domain on the architecture's own classification, **zero** edges between game
domains, **zero** runtime import cycles between distinct packages, and
**zero** cross-package deep imports in `src/` — every one of them goes
through a package facade. What is wrong is narrower and three-fold: the
notes recognise only two categories, kind and feature, while the code has a
third — a **surface** that legitimately composes several features, which is
what `clients/` is and what `vision/` is not yet (`vision/` is the one
rule-breaker in the tree, with eight runtime imports into four game domains
and no client to justify them);
shared code of one kind sits at two different depths in two differently-named
folders (`lib/models/` vs `models/`, `lib/common/` vs `lib/`); and two of the
notes' own tests are unusable as written — test 2 has no history to run on
(36 commits, 20 usable after dropping restructures, no file pair co-changing
more than three times), and the size rule is violated in both directions at
once. I propose keeping the shape, naming the third category, merging the two
model folders and the two shared-enum depths, collapsing `vision/`, and
moving eleven other specific items — **23 moves and 10 deletions**, all of
them cheap because the facades absorb the churn: the largest single move
rewrites 36 mechanical import lines, and exactly one move (21, conditional on
Q1) changes a public import path.

## 2. Current state

Twenty-three top-level entries under `src/scrydex/`. Line counts are `.py` only,
excluding `__pycache__`, measured 2026-12-15.

```text
src/scrydex/
├── __about__.py      kind     3 lines; `__version__`, the one declaration
├── __init__.py       surface  175 lines; the flat public namespace, 70 names
├── errors.py         kind     648 lines; 24 exception classes, no game-specific one
├── images.py         feature  449 lines; ImageClient + cache helpers + 5 constants
├── py.typed          marker   0 bytes; PEP 561
│
├── clients/          surface  3 files, 227 lines; Scrydex, LocalScrydex
├── vision/           unplaced 8 files, 140 lines; models only, client.py is empty,
│                              nothing imports it (see F1, F13, rule 7)
│
├── pokemon/          feature  35 files, 2439 lines; the only domain with a repository
├── one_piece/        feature  24 files, 1236 lines
├── lorcana/          feature  21 files, 673 lines
├── gundam/           feature  20 files, 765 lines
├── mtg/              feature  19 files, 1468 lines
├── riftbound/        feature  17 files, 684 lines
├── account/          feature  4 files, 310 lines; AccountNamespace, Plan, Feature
├── events/           feature  4 files, 1153 lines; webhook models, dispatch, receiver
│
├── core/             kind     8 files, 3376 lines; what a game namespace inherits
├── storage/          kind     22 files, 3634 lines; repositories, schema, migrations
├── api/              kind     4 files, 672 lines; the metered httpx client
├── query/            kind     6 files, 1360 lines; the query AST and two renderers
├── config/           kind     9 files, 1154 lines; ScrydexConfig and its sections
├── lib/              kind     21 files, 962 lines; enum base, aliases, TCG, 10 shared
│                              enums under common/, 4 model bases under models/
├── models/           kind     7 files, 301 lines; 6 concrete shared models
└── utils/            kind     5 files, 433 lines; datetime, includes, logging, validation
```

Three observations the notes do not account for:

- **`clients/` is neither kind nor feature.** It composes features:
  `clients/unified.py` imports all six game namespaces by design
  (`src/scrydex/clients/unified.py:6-11`), which is why `core/` exists below
  the games rather than beside `Scrydex` (`docs/architecture.md:34-40`).
  The notes have no word for this and would classify `clients/` as a feature
  that imports six other features — a violation of its own rule 3.
  `vision/` reaches into four domains the same way but composes nothing (it
  holds only its own models and an empty client), so it is not a surface
  either: it is a feature that has not been placed yet. Rule 7 below.
- **`account/` and `events/` are features absent from the architecture
  tree.** `docs/architecture.md:76-121` lists `vision/` ("named, not
  implemented") but neither `account/` nor `events/`, both of which
  `src/scrydex/__init__.py:45,63` imports.
- **Facade discipline is total in `src/`.** A grep for a cross-package deep
  import (`from scrydex.<pkg>.<module> import`, absolute or relative, across
  `lib models utils query config core storage api account events`) returns
  **0 hits** in `src/` and 49 in `tests/`. Every move below therefore costs
  facade lines plus a countable number of test lines. One move — 21,
  `ListingEntity`, and only if Q1 says to make it — also unbinds a name from
  the root facade (`src/scrydex/__init__.py:150`) and so does change a public
  import path; no other move does.

### What is sound and is not being reworked

`query/` holds the direction in both senses, exactly as
`docs/architecture.md:21-24` claims: zero imports of a game domain,
`clients/`, or `core/`, verified over all six modules. `storage/` is
game-agnostic in code — table names are composed from `TCG.package`
(`src/scrydex/storage/repositories/cards.py:190`) and the schema loader
iterates `TCG` rather than naming games
(`src/scrydex/storage/storage.py:200-212`). No exception in `errors.py` is
raised by a single game package. The six game packages are structurally
identical and none imports another. The notes' rule 1 and rule 3, as
principles, are confirmed by the graph; it is their *categories* that are
short one entry.

## 3. Findings

Evidence is a file, an import edge, or a script output. Scripts are in
`.local/branches/code-placement/scripts/` and the invocations are in §8.

### Breaks a rule

**F1 — `vision/` imports four game domains at runtime.** Eight edges, from
two modules:

```python
# src/scrydex/vision/types.py:4-7, repeated verbatim at models/matches.py:6-9
import scrydex.riftbound as riftbound
import scrydex.lorcana as lorcana
import scrydex.pokemon as pokemon
import scrydex.mtg as mtg
```

`import_graph.py`, with `vision` added to `--shared` alongside every other
non-feature folder, reports these eight as `shared folder imports a feature
folder` and exits 1. Under the notes' two categories this is unfixable:
`VisionSupertype` (`src/scrydex/vision/types.py`) is by construction a union
across games, so whichever box `vision/` goes in, rule 3 breaks. The category
is missing, not the code. One aggravation: the four aliases at
`models/matches.py:6-9` are **unused** — the union arrives via
`VisionSupertype`, imported at `matches.py:11`. The 4-of-6 coverage is *not*
a defect: `src/scrydex/vision/models/matches.py:4` says why — "one_piece and
gundam have no Supertype" — and `duplication.py` confirms it (`Supertype` is
defined in lorcana, mtg, pokemon and riftbound only).

**F2 — nothing guards F1.** `tests/unit/test_surface.py:225` parametrises
the direction test over `("core", "query")` only, so a kind folder importing
a game domain is caught for two of the ten kind folders in the tree
(`core/`, `storage/`, `api/`, `query/`, `config/`, `lib/`, `models/`,
`utils/`, `errors.py`, `__about__.py`).

**F3 — `errors.py` imports from the SDK, contradicting two documents.**

```python
# src/scrydex/errors.py:14-15, inside `if TYPE_CHECKING:`
    from .storage import Migration
    from .account import Plan
```

`src/scrydex/errors.py:1` says "the exception hierarchy, which imports
nothing else from the SDK"; `docs/architecture.md:20` says "`errors.py`
imports nothing from the project at all". Both are false as written. There
is no runtime cycle — `import_graph.py` separates TYPE_CHECKING edges (37 of
695) and reports 0 runtime cycles between distinct packages — so the defect
is in the claim, not the behaviour.

**F4 — the transport imports a namespace feature.**
`src/scrydex/api/http.py:27` reads `from scrydex.account import USAGE_PATH`,
while `src/scrydex/account/namespace.py:70` calls back into
`self._client._http.get(USAGE_PATH)`. `docs/architecture.md:34-36` states
the rule as "no package a game namespace imports may import a game
namespace", and `account/` is placed nowhere in that document's strata table
(`docs/architecture.md:10-16`), so the edge is neither sanctioned nor
forbidden in writing.

### Inconsistent

**F5 — two folders named "models", at two depths, holding one hierarchy.**
`src/scrydex/lib/models/` holds the four base modules (`base.py`, `tcg.py`,
`entity.py`, `shared.py`); `src/scrydex/models/` holds the six concrete
shared models that subclass them — `src/scrydex/models/card_image.py:6` is
`from scrydex.lib import TCGModel, SharedModel`. `lib/models/` imports
nothing outside itself (verified over all four modules), so the split buys
no insulation. `docs/architecture.md:124` compounds it by stating "Shared
models live in `models/common/`" — a directory that does not exist.

**F6 — shared enums are one tier deeper than shared models.** Ten shared
enum modules sit in `src/scrydex/lib/common/`, while six shared models sit
directly in `src/scrydex/models/`. Both are "shared code, by kind"; they are
filed at different depths under differently-named parents. `common/` holds
no code of its own beyond its `__init__.py` and insulates nothing — the same
argument `docs/architecture.md:198-203` makes when it removed the `domains/`
tier.

**F7 — `lib/common/` modules import their own package facade.** Each of the
ten does `from scrydex.lib import ScrydexEnum` (e.g.
`src/scrydex/lib/common/card_condition.py:3`), which resolves only because
`src/scrydex/lib/__init__.py:8` imports `.enums` before `.common` at line
11. `import_graph.py` reports this as one of 8 package-facade cycles. It is
legal Python, but it makes a facade's line order load-bearing.

**F8 — two enums have identical member sets in two domains.**
`duplication.py` exits 1 on:

| Enum | Sites | Members |
|---|---|---|
| `LegalityStatus` | `src/scrydex/lorcana/enums/legalities.py:20`, `src/scrydex/pokemon/enums/legalities.py:21` | 2, identical |
| `ProductCondition` | `src/scrydex/one_piece/enums/product_condition.py:11`, `src/scrydex/pokemon/enums/product_condition.py:11` | 1, identical (`U = "U"`) |

Both are the notes' rule-1 case verbatim: used by two features, so they
belong in the shared folder for their kind.

**F9 — a shared folder holds one-domain code.** `ListingEntity`
(`src/scrydex/lib/models/entity.py:50`) has exactly one consumer in `src/`:
`src/scrydex/pokemon/models/listing.py:14`. Its three siblings each serve
two or more domains (`ProductEntity`: pokemon and one_piece;
`CardEntity`/`ExpansionEntity`: all six). `StrList`
(`src/scrydex/lib/aliases.py:51`) is the weaker twin — its only model
consumer is `src/scrydex/pokemon/models/card.py:25,47,71`; the one other
reference, `src/scrydex/query/query.py:397`, is a comment.

**F10 — two storage helpers live in `utils/`.** `src/scrydex/utils/includes.py`
is storage code end to end: `_COLUMNS` (`:17-20`) names cards-table columns
and `includes_filter` emits `AND <col> = 1`. Its only production importer is
`src/scrydex/storage/repositories/cards.py:18-19`. `fresh_filter`
(`src/scrydex/utils/datetime.py:19`) is a SQL `WHERE` fragment builder whose
every caller is a storage repository — 19 call sites across `cards.py`
(8), `products.py` (6), `expansions.py` (4), `coverage.py` (1). `utcnow` in
the same module is genuinely cross-cutting (api, core, events, pokemon) and
should not move.

**F11 — `PAGE_SIZE = 100` is defined twice.** `src/scrydex/core/collection.py:14`
and `src/scrydex/pokemon/listings.py:40`, the latter in a class that already
imports from `scrydex.core` at `listings.py:24`.

**F12 — two config rules are implemented twice.** `_zero_ttl_is_forever` at
`src/scrydex/config/storage.py:126-134` and
`src/scrydex/config/images.py:115-123` have **identical function bodies**;
they differ only in the `@field_validator` field list (`"ttl"` vs
`"endpoint_ttl", "entity_ttl"`) and in the comment wording. The "path without
the switch" rule at `src/scrydex/config/storage.py:150-161`
(`_path_needs_storage`) and `src/scrydex/config/images.py:125-136`
(`_folder_needs_a_cache`) is the weaker case — same shape, different field
names and messages, not a shared body. `config/images.py:118` names the
relationship in a comment: "The same rule the storage TTLs follow".

**F13 — `vision/client.py` is a 0-byte file and the only orphan in the
tree.** `wc -c` returns 0; `import_graph.py`'s orphan list contains exactly
one entry, `scrydex.vision.client`, and `src/scrydex/vision/__init__.py`
does not load it.

### Cosmetic

**F14 — five stale docstrings.** `src/scrydex/lib/__init__.py:1` credits
`lib/` with "plans" (`Plan` is at `src/scrydex/account/plan.py:46`);
`src/scrydex/images.py:12` says "nothing imports it but `core/client.py`"
(`src/scrydex/__init__.py:52` and two test files also do);
`src/scrydex/gundam/__init__.py:4-9` and
`src/scrydex/one_piece/__init__.py:4-9` promise "one module per resource
beside them" after commits `724788e` and `06c5993` removed every resource
module; `src/scrydex/core/collection.py:4` names `BaseResource.sweep` as the
walk, but the walk callers use is `_sweep` (`src/scrydex/core/resource.py:323`).

**F15 — `docs/architecture.md` is behind the code in four places:** `lib/`
credited with `Plan`/`Feature` (`:119`), `models/common/` named (`:118,124`),
`account/` and `events/` absent from the tree (`:76-121`), and the game
package described as holding a `repository` (`:13`) when only `pokemon/`
has one.

**F16 — the packaging manifest lists a deleted module.**
`src/scrydex.py.egg-info/SOURCES.txt:29` still names
`src/scrydex/core/domain.py`, removed in `8644cdb`.

### The size rule

The notes say a feature is one module until it needs several. The tree
violates it in both directions at once, which means the rule has no
measurable trigger:

- **Too big for one module:** `src/scrydex/images.py` is 449 lines — one
  class with nine methods, two module-level helpers (`write_atomic:56`,
  `prune_folder:80`) that are public-named, absent from `__all__`
  (`images.py:34-36`), and imported by nothing, and five constants.
- **Too small for a folder:** `src/scrydex/vision/` is 8 modules for 140
  lines with zero importers; `src/scrydex/core/collection.py` is a 15-line
  file for one integer with two importers; `src/scrydex/lib/sync.py` holds
  one NamedTuple.

"Several modules" cannot be applied: `images.py` has several things in one
module and `vision/` has one thing in several modules, and the rule as
written approves of both.

### Test 2 cannot be run on this repository

`co_change.py` over the full history: **32 commits touch `src/`**, 12 of
them are restructures dropped at the 15-file threshold (the largest touched
297 files, `45d14d8 minor fixes - aka massive redo on the codebase (2)`),
leaving **20 usable commits** over 62 distinct files. The most-touched file
appears in **4** of them. **No file pair co-changes 4 times or more** — not
one, in either direction, within or across groups. The group totals that do
appear name folders that no longer exist (`other:cache`, `other:resources`,
`other:usage`), which dates them to before the restructure.

The whole history is 36 commits beginning 2026-11-11, five weeks ago. Test 2
is not weakly supported here; it has no data at all, and nothing in this
proposal rests on it.

## 4. Rules

A revision of the notes' three tests plus the size rule. `<root>`,
`<feature>`, `<kind>` and `<surface>` are placeholders; scrydex names appear
only as examples.

### Kept unchanged

**Rule 1 — who uses it.** One feature → that feature's folder. Two or more
features → the shared folder for its kind. Never copied, never imported
across features; when a second feature needs it, it *moves*.

*Kept because the graph confirms it.* 0 shared→feature edges and 0
feature→feature edges on the architecture's own classification. F8 and F9
are rule-1 violations, not evidence against rule 1.

**Rule 3 — which way the imports point.** Feature folders import kind
folders; kind folders never import feature folders. Features never import
each other.

*Kept, with the clarifications below.*

### Changed

**Rule 2 — was "do the parts change together?", now "what forces them to
change?"**

Read the reason for change out of the code, not out of `git log`. Two pieces
belong together when the same external fact changes both: a game's models and
params both change when that game's API payload changes; `CardImage` changes
when the image payload changes and `ImageClient` changes when caching
behaviour changes, so they live apart.

*Changed because the original is unrunnable here and will be unrunnable on
any young or recently-restructured repository.* See §3: 20 usable commits,
max 4 touches on any file, zero qualifying pairs. `co_change.py` stays in
the toolkit, and its first job is to print how much usable history there is;
below roughly 50 usable commits with pairs reaching 4 or more, the answer is
"no data", and rule 2 is a tiebreaker that defers to rules 1 and 3 rather
than a test that decides.

**Rule 3a — the direction is the *runtime* direction.** A TYPE_CHECKING
import creates no runtime dependency and cannot form a runtime cycle, so it
does not break the direction. It does break a claim that a module "imports
nothing", and such a claim must then say "at runtime".

*Changed because F3 is otherwise reported as a layering break when it is a
documentation break.* 37 of 695 edges are TYPE_CHECKING-only, and
`import_graph.py` now tags every edge.

**The size rule — was "one module until it needs several", now a trigger
rather than a count.**

A feature is one module while everything in it is one kind of thing. It
becomes a folder when it holds code of **two or more kinds that would each
be named separately** — a model *and* a client, an enum *and* a resource.
Conversely, a folder whose modules are all one kind, or that holds fewer
modules than it has kinds, collapses back to a module. Line count decides
nothing.

*Changed because the old wording approves of both failures in §3 at once.*
Applied: `vision/` is 8 modules of one kind (models) and collapses to one
(moves 22-23);
`images.py` holds a client, two filesystem helpers and five path constants —
two kinds — and so is the one real candidate for a folder (Q3).

### New

**Rule 0 — three categories, not two. A folder that *composes* features is
a surface, and a surface may import features.**

A surface holds no domain code of its own; it exists to put several features
behind one object. Nothing in the tree may import a surface except the
root facade.

*New because the code has always had one (`clients/`) and the notes have no
word for it.* Without it, `clients/unified.py` is a rule-3 violation. The
useful consequence is that the property worth testing is narrower than "no
folder imports a feature": it is "a **kind** folder never imports a
feature", which is what `tests/unit/test_surface.py:225` already enforces —
for two of the ten kind folders. It should enforce it for all ten, and for
no surface.

`vision/` does **not** qualify under this definition: it holds only its own
models and puts no feature behind any object, so rule 0 does not license its
eight edges. It is governed by rule 7 instead, and F1 stays open until the
vision client exists — at which point the folder becomes a surface by this
rule and the edges become legal. Q2 is the decision about the interim.

**Rule 4 — one shared folder per kind, at one depth.**

All shared models in one folder; all shared enums in one folder; and a
nested `common/` under either is a tier holding no code, so it is not one of
them.

*New because nothing in the notes forbids F5 and F6.* The notes' own
"consistency over local tidiness" section argues for this and then does not
state it as a test.

**Rule 5 — identical vocabulary means one definition; a narrowing is a
different type.**

Two enums of the same name with the **same member set** in two features are
one enum in the wrong place: it moves to the shared folder. Two enums of the
same name whose member sets differ — including where one is a strict subset
of the other — are two types, and they stay apart.

*New because F8 needs deciding mechanically.* The subset half of the rule is
the recorded decision at `docs/architecture.md:182-184`, where `Language`
exported from two games "is the mistake that settled it"; this proposal does
not reopen it. `duplication.py` reports identical, near-identical and
strict-subset pairs separately so the three cases are never confused.

**Rule 6 — a helper lives with the data it shapes, not with the type it
takes.**

A function that emits SQL for one table belongs with that table's
repository, however general its arguments look.

*New because F10 has no home under the existing rules.* `fresh_filter` takes
a `datetime` and so landed in `utils/datetime.py`; what it actually does is
build a `WHERE` fragment for the storage tables, and all 19 of its call
sites are storage repositories.

**Rule 7 — a feature nothing imports is not placed yet.**

A feature with no importer and no public export is a sketch. Keep it as one
module until something imports it; do not give it a folder, a facade, and a
client slot in advance.

*New because F13 and the size-rule evidence need a rule to hang on.*
`vision/` has 8 modules, an empty `client.py`, and one reference anywhere —
`tests/unit/test_surface.py:176` asserts it stays importable, and `:165`
lists it among the names withdrawn from the root. Applied, it collapses to
`vision.py`: moves 22 and 23.

**Rule 8 — the kind-folder rule is a test, not a convention.**

Every folder classified as a kind is checked for an import of a feature
folder. Run in CI, not read in review.

*New because F2 shows the existing test covers 2 of the 10 kind folders.*
`import_graph.py` exits 1 on the first such edge and takes the folder lists
as arguments.

### Decision tree

```text
Does it compose several features (holds no domain code, puts features
behind one object)?
├── yes → a surface at the top level, beside clients/
└── no  → is it used by only one feature?
          ├── yes → that feature's folder, sorted by kind inside
          │         (one module until it holds two kinds of thing)
          └── no  → is it the same thing a second feature already defines?
                    ├── identical member set / body → one definition in the
                    │   shared folder for its kind, at that kind's one depth
                    ├── a narrowing of it → two types; leave both in place
                    └── not a duplicate → does a kind folder import it?
                              ├── yes → the shared folder for its kind
                              └── no  → does it shape one subsystem's data?
                                        ├── yes → with that subsystem
                                        └── no  → the shared folder for its kind
```

## 5. Proposed layout

Changes are marked; everything unmarked stays exactly where it is.

```text
src/scrydex/
├── __about__.py            kind
├── __init__.py             surface
├── errors.py               kind      docstring corrected to "at runtime" (F3)
├── images.py               feature    unchanged pending Q3
├── py.typed
│
├── clients/                surface   named as a surface, code unchanged
├── vision.py               feature   <- vision/ collapsed: one module, the four
│                                     models and VisionSupertype; client.py and
│                                     the unused aliases deleted. Pending Q2.
│
├── pokemon/                feature   + ListingEntity (pending Q1)
├── one_piece/              feature   - enums/product_condition.py
├── lorcana/                feature   - LegalityStatus
├── gundam/                 feature
├── mtg/                    feature
├── riftbound/              feature
├── account/                feature   - USAGE_PATH
├── events/                 feature
│
├── core/                   kind      - collection.py (PAGE_SIZE folded in)
│   ├── client.py
│   ├── namespace.py
│   ├── resource.py         + PAGE_SIZE
│   ├── cards.py
│   ├── expansions.py
│   └── products.py
│
├── storage/                kind
│   ├── repositories/
│   │   ├── base.py         + fresh_filter
│   │   ├── includes.py     <- utils/includes.py
│   │   └── …
│   └── …
│
├── api/
│   └── utils.py            + USAGE_PATH
│
├── query/                  kind      unchanged; sound
├── config/                 kind      the two duplicated validators merged onto
│                                     ConfigModel
│
├── lib/                    kind      shared enums and aliases, one depth
│   ├── enums.py                      ScrydexEnum, the base
│   ├── aliases.py
│   ├── tcgs.py
│   ├── sync.py
│   ├── card_condition.py   <- lib/common/
│   ├── currency_code.py    <- lib/common/
│   ├── grade_value.py      <- lib/common/
│   ├── grading_company.py  <- lib/common/
│   ├── image_size.py       <- lib/common/
│   ├── image_type.py       <- lib/common/
│   ├── language.py         <- lib/common/
│   ├── marketplace.py      <- lib/common/
│   ├── price_type.py       <- lib/common/
│   ├── trend_period.py     <- lib/common/
│   ├── legality_status.py  + merged from lorcana + pokemon
│   └── product_condition.py + merged from one_piece + pokemon
│
├── models/                 kind      shared MODELS only, one depth
│   ├── base.py             <- lib/models/
│   ├── tcg.py              <- lib/models/
│   ├── entity.py           <- lib/models/  (minus ListingEntity, pending Q1)
│   ├── shared.py           <- lib/models/
│   ├── card_image.py
│   ├── card_marketplace.py
│   ├── card_price.py
│   ├── card_variant.py
│   ├── pop_report.py
│   └── price_trend.py
│
└── utils/                  kind      - includes.py, - fresh_filter
    ├── datetime.py                   utcnow only
    ├── logging.py
    └── validation.py
```

After the moves: `lib/` is the enum base, the shared enums, the annotated
aliases and `SyncResult`, importing nothing of the SDK;
`models/` is the whole shared-model hierarchy, importing `lib/`; `utils/` is
three genuinely cross-cutting helpers. The direction `models/ → lib/` is
unchanged and no new edge is created — verified: `lib/models/*` imports
nothing outside itself, so nothing follows it out of `lib/`.

## 6. Move list

Risk is the number of import lines that must change, counted by grep on
2026-12-15. Every count excludes the moved file's own facade line.

### Moves

| # | Current path | New path | Rule | Importers to change |
|---|---|---|---|---|
| 1 | `src/scrydex/lib/models/base.py` | `src/scrydex/models/base.py` | 4 (F5) | see below: 36 lines for moves 1-4 combined |
| 2 | `src/scrydex/lib/models/tcg.py` | `src/scrydex/models/tcg.py` | 4 (F5) | — |
| 3 | `src/scrydex/lib/models/entity.py` | `src/scrydex/models/entity.py` | 4 (F5) | — |
| 4 | `src/scrydex/lib/models/shared.py` | `src/scrydex/models/shared.py` | 4 (F5) | — |
| 5 | `src/scrydex/lib/common/card_condition.py` | `src/scrydex/lib/card_condition.py` | 4 (F6) | 3 lines for moves 5-14 combined |
| 6 | `src/scrydex/lib/common/currency_code.py` | `src/scrydex/lib/currency_code.py` | 4 (F6) | — |
| 7 | `src/scrydex/lib/common/grade_value.py` | `src/scrydex/lib/grade_value.py` | 4 (F6) | — |
| 8 | `src/scrydex/lib/common/grading_company.py` | `src/scrydex/lib/grading_company.py` | 4 (F6) | — |
| 9 | `src/scrydex/lib/common/image_size.py` | `src/scrydex/lib/image_size.py` | 4 (F6) | — |
| 10 | `src/scrydex/lib/common/image_type.py` | `src/scrydex/lib/image_type.py` | 4 (F6) | — |
| 11 | `src/scrydex/lib/common/language.py` | `src/scrydex/lib/language.py` | 4 (F6) | — |
| 12 | `src/scrydex/lib/common/marketplace.py` | `src/scrydex/lib/marketplace.py` | 4 (F6) | — |
| 13 | `src/scrydex/lib/common/price_type.py` | `src/scrydex/lib/price_type.py` | 4 (F6) | — |
| 14 | `src/scrydex/lib/common/trend_period.py` | `src/scrydex/lib/trend_period.py` | 4 (F6) | — |
| 15 | `src/scrydex/utils/includes.py` | `src/scrydex/storage/repositories/includes.py` | 6 (F10) | 1 src (`storage/repositories/cards.py:18-19`), 1 test (`tests/unit/utils/test_includes.py:19`) |
| 16 | `src/scrydex/utils/datetime.py:19` `fresh_filter` | `src/scrydex/storage/repositories/base.py` | 6 (F10) | 4 src repositories, 1 test (`tests/unit/utils/test_datetime.py:21`) |
| 17 | `src/scrydex/core/collection.py:14` `PAGE_SIZE` | `src/scrydex/core/resource.py` | size rule (F11, F15) | 2 (`core/resource.py:16`, `core/__init__.py:11`) |
| 18 | `src/scrydex/account/namespace.py:26` `USAGE_PATH` | `src/scrydex/api/utils.py` | 3 (F4) | 6 lines: `api/http.py:27` (rewritten, not deleted — `:142` reads the name), `account/namespace.py:5` (docstring), `:22` (`__all__`), `:68`, `:70`, and the facade comment at `account/__init__.py:11-13` |
| 19 | `src/scrydex/lorcana/enums/legalities.py:20` + `src/scrydex/pokemon/enums/legalities.py:21` `LegalityStatus` | `src/scrydex/lib/legality_status.py` | 5 (F8) | 2 domain enum facades, 2 model modules |
| 20 | `src/scrydex/pokemon/enums/product_condition.py` + `src/scrydex/one_piece/enums/product_condition.py` | `src/scrydex/lib/product_condition.py` | 5 (F8) | 2 domain enum facades, 2 product-price models |
| 21 | `src/scrydex/lib/models/entity.py:50` `ListingEntity` | `src/scrydex/pokemon/models/listing.py` | 1 (F9) | 4 lines: `pokemon/models/listing.py:14`, the root export at `src/scrydex/__init__.py:150`, `lib/models/__init__.py`'s `__all__`, 1 test — **the only move that changes a public import path. Pending Q1.** |
| 22 | `src/scrydex/vision/types.py` + `vision/models/*.py` | `src/scrydex/vision.py` (one module) | 7 (F13) | 0 src; 2 test lines (`tests/unit/test_surface.py:165,176`) — **pending Q2** |
| 23 | `src/scrydex/vision/models/matches.py:11` | import from the collapsed module, not the parent package | import convention | 1 — folded into move 22 |

**Moves 1-4 cost 36 import lines, all in `src/`, all mechanical.** The grep
is `from scrydex.lib import` lines naming any of `ScrydexModel`, `TCGModel`,
`EntityModel`, `SharedModel`, `CardEntity`, `ExpansionEntity`,
`ProductEntity`, `ListingEntity`, `is_tcg_base`: 36 hits in `src/`, 0 in
`tests/` for that form, and **0 of the 36 also name an enum**, so no line
needs splitting. Six of the 36 are *inside* `src/scrydex/models/` itself
(`card_image.py:6`, `card_marketplace.py:6`, `card_price.py:13`,
`card_variant.py:6`, `pop_report.py:4`, `price_trend.py:3`); those must
become relative imports (`from .tcg import TCGModel`, `from .shared import
SharedModel`), not `from scrydex.models import …`, or phase 4 recreates F7
inside `models/` and makes `models/__init__.py`'s line order load-bearing.
Two test files import the package deeply and change too:
`tests/unit/models/test_model_hierarchy.py:35` and
`tests/unit/test_surface.py:43`.

**Moves 5-14 cost 3 import lines.** Deep imports of `lib.common` across
`src/` and `tests/`: 3 (`tests/unit/lib/test_common.py:37`,
`tests/unit/models/test_tcg_models.py:23`, and `lib/__init__.py:11`). The
ten modules' own `from scrydex.lib import ScrydexEnum` lines should become
`from .enums import ScrydexEnum` in the same pass, which retires F7.

### Deletions

| Path / lines | Proof nothing imports it |
|---|---|
| `src/scrydex/vision/client.py` (whole file, 0 bytes) | `import_graph.py` orphan list has exactly one entry, `scrydex.vision.client`; `src/scrydex/vision/__init__.py` loads only `types` and `models` |
| `src/scrydex/vision/models/matches.py:6-9` (4 import lines) | The four aliases `riftbound`, `lorcana`, `pokemon`, `mtg` are bound and never read in the module; the union arrives via `VisionSupertype` imported at `:11` |
| `src/scrydex/core/collection.py` (whole file, after move 17) | 2 importers, both rewritten by move 17: `core/resource.py:16` and the star-import at `core/__init__.py:11` |
| `src/scrydex/pokemon/listings.py:40` (`PAGE_SIZE = 100`) | Used once, at `listings.py:143`, in a class already importing from `scrydex.core` at `:24` |
| `src/scrydex/one_piece/enums/product_condition.py` (whole file, after move 20) | Exports one name, `ProductCondition`, consumed only inside `one_piece/` |
| one of `src/scrydex/lorcana/enums/legalities.py:20` / `src/scrydex/pokemon/enums/legalities.py:21` (`LegalityStatus`, after move 19) | Identical member sets, `duplication.py` `identical_enum_pairs` |
| `src/scrydex/lib/common/__init__.py` (after moves 5-14) | Re-export only; its names move to `lib/__init__.py` |
| `src/scrydex/lib/models/__init__.py` (after moves 1-4) | Re-export only; its names move to `models/__init__.py` |
| `src/scrydex/config/images.py:115-123` (`_zero_ttl_is_forever`) | Identical body to `src/scrydex/config/storage.py:126-134` (only the `@field_validator` field list differs); replaced by one validator on `ConfigModel` (F12) |
| `src/scrydex/vision/models/` and `vision/types.py` (the package, after move 22) | 0 importers outside `vision/` itself; `import_graph.py --importers-of scrydex.vision` returns only the facade |

**23 moves, 10 deletions.** Not counted as deletions, because they are
untracked build output rather than source: the `__pycache__/*.pyc` files for
modules deleted in `8644cdb`, `724788e` and `06c5993` (present under
`core/`, `pokemon/`, `lorcana/`, `gundam/`, `one_piece/` and
`storage/repositories/`), and the stale `src/scrydex.py.egg-info/SOURCES.txt:29`.

## 7. Shared vs per-domain

`duplication.py` finds 19 names defined in more than one module and 79 enum
classes. Verdicts, with the member counts that decide them:

### Should become shared

| Item | Sites | Why |
|---|---|---|
| `LegalityStatus` | lorcana (2), pokemon (2) | **Identical** member sets (rule 5). "Legal / Not Legal" is not a game's vocabulary; it is the answer shape for every game's legality field. |
| `ProductCondition` | one_piece (1), pokemon (1) | **Identical** — both are `U = "U"`, and both docstrings admit the value is undocumented. One unknown, defined once. Carries Q6. |

### A real per-domain difference — stays put

| Item | Member counts | Why |
|---|---|---|
| `Rarity` | gundam 9, lorcana 10, mtg 6, one_piece 9, pokemon 64, riftbound 5 | Six disjoint vocabularies. Pokemon's 64 and MTG's 6 share the word and almost nothing else. |
| `Variant` | gundam 5, lorcana 3, mtg 7, one_piece 184, pokemon 411, riftbound 2 | Same. Riftbound's `{normal, foil}` is a strict subset of MTG's 7 and of One Piece's 184, which is rule 5's subset case: a narrowing, not a copy. |
| `Subtype` | lorcana 47, one_piece 167, pokemon 50, riftbound 137 | Entirely disjoint; no two share a member. |
| `CardType` | gundam 8, mtg 45, one_piece 6, riftbound 7 | Disjoint. |
| `Supertype` | lorcana 4, mtg 6, pokemon 3, riftbound 4 | Disjoint, despite being the notes' own worked example of a name that might go shared. The notes' example is hypothetical; the code says these four never collide. |
| `ExpansionType` | gundam 6, lorcana 3, mtg 24, one_piece 5, riftbound 2 | Disjoint. |
| `Color` | gundam 5, mtg 5, one_piece 7 | Disjoint (MTG's are WUBRG letters). |
| `ProductType` | one_piece 10, pokemon 18 | Overlapping but not identical; the overlap is 0 under `duplication.py`'s 0.8 threshold. |
| `RarityCode` | gundam 8, one_piece 8, pokemon 50 | Disjoint. |
| `LegalityFormat` | lorcana 3, pokemon 4 | Disjoint (Core/Standard/Infinity vs Standard/Expanded/GLC/Unlimited). |
| `Language`, `LanguageCode` | lib 19, pokemon 2, lorcana 1 | Both domain copies are **strict subsets** of the shared one. This is the recorded decision at `docs/architecture.md:182-184` — exporting `Language` from two games is named there as "the mistake that settled it" — and rule 5's subset clause encodes it. Not reopened. Lorcana's 1-member copy carries Q5. |
| `ProductVariant` | one_piece 1, pokemon 6 | One Piece's `{normal}` is a strict subset of Pokemon's 6. Subset, not copy. |
| `_clause`, `_render`, `_text` | 3, 2, 2 sites in `query/` | Private renderer functions, one per output dialect (lucene, sql, routing). Same name because they are the same step of three different renderings; sharing them would mean sharing the dialect. |
| `apply` | 7 sites in `storage/migrations/steps/` | The `Migration` protocol method, once per step. Correct by construction. |

### Not an enum, but duplicated across domains

`ProductPrice` — `src/scrydex/one_piece/models/product_price.py:20-45`
differs from `src/scrydex/pokemon/models/product_price.py` only in the base
class, the class name, and which `ProductCondition` it imports. Once move 20
shares the condition enum, the two bodies become identical but for the
marker base. **Open question Q7**: whether a `ProductPrice` generic in
`models/` (the mechanism `CardVariant[Model, Variant]` already uses at
`src/scrydex/lorcana/models/card_variant.py:13`) is worth the one extra type
parameter, or whether two nine-line models are cheaper than the generic. The
evidence does not decide it: the generic machinery exists and is used, but
two models is also the smallest possible diff.

### Unclear — listed, not decided

- `ListingEntity` (Q1). Pokemon-only today. If the API will serve listings
  for other games it is head-room and stays in `models/entity.py`; if not,
  rule 1 moves it into `pokemon/`. Nothing in the code says which.
- `StrList` (`src/scrydex/lib/aliases.py:51`). One model consumer, in
  pokemon. Weaker than `ListingEntity` because `query/` mentions it in a
  comment at `query/query.py:397`, suggesting intended cross-game use that
  has not happened. Recommended default: leave it, and revisit if a second
  game does not adopt it.
- `Marketplace` (`src/scrydex/lib/marketplace.py` after the move) has one
  member, `TCG_PLAYER`. Shared and correct by rule 1 — five src files use
  it — but a one-member vocabulary either way.

## 8. Migration plan

Each phase leaves `python -c "import scrydex"` working and `pytest
tests/unit` green on its own. Phases are ordered cheapest-first and
independent except where noted. No phase was run; the checks are what to
run.

The three scripts are the regression check for every phase. Baseline
invocations, from the repo root:

```sh
P=.local/branches/code-placement/scripts
F="pokemon lorcana mtg gundam one_piece riftbound"
S="models lib config query utils errors core api storage account events images vision"

python $P/import_graph.py --src src --root scrydex --features $F --shared $S
python $P/co_change.py   --root scrydex --src src --features $F --shared $S
python $P/duplication.py --src src --root scrydex --features $F --shared $S
```

`vision` is in `$S` deliberately: with it omitted the script classifies the
folder as neither feature nor shared, checks nothing about it, and exits 0 —
which is how F1 went unnoticed. As invoked above, `import_graph.py` exits 1
today on the eight `vision/` edges and `duplication.py` exits 1 on the two
identical enum pairs. After phase 7, `duplication.py` should exit 0 — that is
a hard acceptance test. `import_graph.py` with `vision` in `$S` will keep
exiting 1 until the vision client exists and the folder legitimately becomes
a surface; phase 6 reduces the finding to one declared, documented exception
rather than removing it, and Q2 is the decision about how long that lasts.
`clients/` is left out of `$S` on purpose: it is a surface, and rule 0
licenses its six edges.

**Phase 0 — documentation only, no code.** Fix F14's five stale docstrings,
F15's four stale `docs/architecture.md` claims, and F3's two false "imports
nothing" sentences (to "imports nothing at runtime"). Add `account/`,
`events/` and the surface category to the strata table.
*Check:* none needed; no Python changes. Reread `docs/architecture.md:12-40`
against `import_graph.py`'s group listing.

**Phase 1 — delete the orphan and the dead aliases.** Delete
`src/scrydex/vision/client.py`; delete the four unused aliases at
`vision/models/matches.py:6-9`, keeping the comment at `:4` ("one_piece and
gundam have no Supertype"), which documents `VisionSupertype` and not the
aliases; change `vision/models/matches.py:11` to import from `.types` rather
than from its own parent package.
*Check:* `python -c "import scrydex.vision"`; `pytest tests/unit/test_surface.py`
(it asserts `vision/` stays importable at `:165,176`); `import_graph.py`
orphan list is empty.

**Phase 2 — fold `PAGE_SIZE`.** Move the constant into
`src/scrydex/core/resource.py`, delete `src/scrydex/core/collection.py`,
add `"PAGE_SIZE"` to `core/resource.py`'s `__all__` (`:38-43`) — `core/__init__.py:24`
already lists the name and a star-import honours `__all__`, so omitting this
unbinds it — drop the `from .collection import *` at `core/__init__.py:11`,
delete `pokemon/listings.py:40` and point `:143` at the `core` constant.
*Check:* `python -c "from scrydex.core import PAGE_SIZE"`;
`pytest tests/unit/core tests/unit/pokemon`; `grep -rn "PAGE_SIZE = " src`
returns one definition.

**Phase 3 — reverse the `api/ → account/` edge.** Move `USAGE_PATH` to
`src/scrydex/api/utils.py`, re-export it from `api/__init__.py`, and have
`account/namespace.py` import it from there. **Rewrite** `api/http.py:27` to
`from .utils import USAGE_PATH` rather than deleting it — `api/http.py:142`
reads the name. Also update `account/namespace.py:5` (the docstring naming
the direction), `:22` (`__all__`), and the facade comment at
`account/__init__.py:11-13`; `:68` and `:70` keep working through the new
import.
*Check:* `python -c "from scrydex.api import USAGE_PATH"`;
`pytest tests/unit/api tests/unit/account`; `import_graph.py --json`
shows no `scrydex.api.* -> scrydex.account` edge.

**Phase 4 — merge `lib/models/` into `models/` (F5).** Script-driven; 36
import lines. The deterministic rewrite:

```sh
# 1. move the four modules
git mv src/scrydex/lib/models/base.py   src/scrydex/models/base.py
git mv src/scrydex/lib/models/tcg.py    src/scrydex/models/tcg.py
git mv src/scrydex/lib/models/entity.py src/scrydex/models/entity.py
git mv src/scrydex/lib/models/shared.py src/scrydex/models/shared.py
git rm src/scrydex/lib/models/__init__.py

# 2. rewrite only the lines naming a base, verified to name no enum
BASES='ScrydexModel|TCGModel|EntityModel|SharedModel|CardEntity|ExpansionEntity|ProductEntity|ListingEntity|is_tcg_base'
grep -rlE "^from scrydex\.lib import .*($BASES)" src --include='*.py' \
  | xargs sed -i -E "/^from scrydex\.lib import .*($BASES)/ s/scrydex\.lib/scrydex.models/"
```

Step 2 rewrites six files that are themselves *inside* `src/scrydex/models/`,
which would leave them importing their own facade — F7 recreated. Step 3
fixes that in the same pass:

```sh
# 3. the six files now inside models/ must not import their own facade
cd src/scrydex/models
sed -i -E 's/^from scrydex[.]models import TCGModel, SharedModel$/from .tcg import TCGModel\nfrom .shared import SharedModel/' \
  card_image.py card_marketplace.py card_price.py card_variant.py pop_report.py price_trend.py
cd -
```

Then by hand: drop `from .models import *` from `lib/__init__.py:13` and the
base names from its `__all__`; add the four star-imports to
`models/__init__.py` **before** the six existing ones at `:8-13`, because
`card_image` and its siblings bind `TCGModel` at import time and a star-import
appended after them raises `ImportError`; fix the two deep test imports
(`tests/unit/models/test_model_hierarchy.py:35`,
`tests/unit/test_surface.py:43`). The four relative imports *inside* the moved
modules (`entity.py:4`, `tcg.py:4`, `shared.py:18`, `shared.py:19`) resolve
unchanged and need no edit.

*Check before running:* `grep -rhE "^from scrydex[.]lib import .*($BASES)" src --include='*.py' | wc -l`
prints 36 (note `-rh`, not `-rc`, which prints per-file counts), and the same
grep piped through `grep -cE "ScrydexEnum|ApiDate|TCG\b"` prints 0 (the lines
are unmixed). *After:* `python -c "import scrydex"`; `pytest tests/unit`;
`grep -rn "scrydex.lib.models" src tests` is empty; and
`grep -rn "^from scrydex.models import" src/scrydex/models` is empty, proving
F7 was not recreated.

**Phase 5 — flatten `lib/common/` (F6, F7).** Script-driven; 10 `git mv`s
plus 3 import lines.

```sh
for m in card_condition currency_code grade_value grading_company image_size \
         image_type language marketplace price_type trend_period; do
  git mv "src/scrydex/lib/common/$m.py" "src/scrydex/lib/$m.py"
done
git rm src/scrydex/lib/common/__init__.py
# retire F7 in the same pass: the ten no longer reach their own facade
sed -i 's/^from scrydex\.lib import ScrydexEnum$/from .enums import ScrydexEnum/' \
  src/scrydex/lib/{card_condition,currency_code,grade_value,grading_company,image_size,image_type,language,marketplace,price_type,trend_period}.py
```

Then replace `from .common import *` at `lib/__init__.py:11` with the ten
star-imports, and fix `tests/unit/lib/test_common.py:37` and
`tests/unit/models/test_tcg_models.py:23`.
*Check:* `python -c "import scrydex"`; `pytest tests/unit/lib tests/unit/models`;
`import_graph.py` reports fewer package-facade cycles (the `scrydex.lib`
component is gone).

**Phase 6 — collapse `vision/`, or delete it (Q2, moves 22-23).** Rule 7
says a feature nothing imports stays one module, so the folder's eight
modules become `src/scrydex/vision.py`: the four model classes, the four
`Vision*` types and `VisionSupertype`, with the union's four domain imports
kept and the comment at the old `matches.py:4` with them. If Q2 answers
"delete until built", remove the folder and the two test references at
`tests/unit/test_surface.py:165,176` instead.

Either way, **do not add `vision` to the parametrise list at
`tests/unit/test_surface.py:225`.** That test asserts the named package
imports no game, which `vision` does eight times by construction, so adding
it makes this phase red. Add the eight kind folders the test does not yet
cover — `storage`, `api`, `config`, `lib`, `models`, `utils`, `errors`,
`__about__` — and leave `vision` to `import_graph.py`, which classifies by
argument rather than by name.
*Check:* `python -c "import scrydex.vision"`;
`pytest tests/unit/test_surface.py`; `import_graph.py` with `--shared`
listing all ten kind folders exits 0, and with `vision` added it reports
**four** edges rather than eight — phase 1 deleted the four dead ones in
`matches.py`, and the four in `types.py` that carry `VisionSupertype` survive.
That is correct and expected until the vision client exists and the folder
becomes a surface under rule 0. F1 is **halved and reduced to one declared
exception, not closed**, by phases 1 and 6; F2 is closed.

**Phase 7 — share the two identical enums (F8).** Create
`src/scrydex/lib/legality_status.py` and
`src/scrydex/lib/product_condition.py`; re-export both from `lib/__init__.py`;
delete `one_piece/enums/product_condition.py` and the two duplicate class
bodies; point the two domain `enums/__init__.py` facades at `scrydex.lib`, the
way they already re-export `Language`/`LanguageCode`
(`src/scrydex/mtg/enums/__init__.py:2-5` is the pattern).
*Check:* `pytest tests/unit/pokemon tests/unit/one_piece tests/unit/models`;
`duplication.py` exits 0.

**Phase 8 — the storage helpers (F10).** `git mv utils/includes.py
storage/repositories/includes.py`; move `fresh_filter` out of
`utils/datetime.py` into `storage/repositories/base.py`, leaving `utcnow`.
Move `tests/unit/utils/test_includes.py` to `tests/unit/storage/` and split
the `fresh_filter` cases out of `tests/unit/utils/test_datetime.py`.
*Check:* `pytest tests/unit/storage tests/unit/utils`; `grep -rn "fresh_filter\|includes_filter" src` names only storage modules.

**Phase 9 — the config validators (F12).** Lift `_zero_ttl_is_forever` and the
path-without-the-switch check onto `src/scrydex/config/model.py`'s
`ConfigModel`, or onto the `TTL` annotated type in `config/types.py`.
*Check:* `pytest tests/unit/config`.

**Phase 10 — `ListingEntity` (Q1).** Only if Q1 answers "pokemon-only". Move
the class body into `pokemon/models/listing.py`, rewrite
`pokemon/models/listing.py:14`, and — this is the one move that touches the
public surface — drop `"ListingEntity"` from `src/scrydex/__init__.py:150`,
since `from .lib import *` at `:50` will no longer bind it. Leaving the name
in `__all__` fails
`tests/unit/test_surface.py::test_every_exported_name_is_bound` for the root
package. Removing an exported name is a major-version change under
`docs/architecture.md`'s `__all__` rule, which is a second reason Q1 is yours
and not mine.
*Check:* `pytest tests/unit/models tests/unit/pokemon tests/unit/test_surface.py`.

Phases 0-3 and 6-10 are independent of each other. Phases 4 and 5 both touch
`lib/__init__.py` and must run in that order.

## 9. Rejected options

**Grouping shared concepts by feature — `prices/`, `images/`,
`population/`.** This was the most tempting alternative, because the
arithmetic flatters it: of the ten modules in `lib/common/`, **seven** are
price or grading vocabulary (`card_condition`, `currency_code`,
`grade_value`, `grading_company`, `marketplace`, `price_type`,
`trend_period`), two are image vocabulary (`image_size`, `image_type`), and
one is `language`. Of the six modules in `models/`, four are price or
population shapes. A `prices/` package would collect eleven of the sixteen
shared modules, and it would read well.

It loses on rule 1 and on the import graph. Every one of those eleven is a
field type on all six games' card models, and `CardPrice` is additionally
imported by `query/sql.py` and `storage/repositories/cards.py`. So `prices/`
would be imported by six features and two kind folders — which makes it a
kind folder with a feature's name, and renames the problem rather than
solving it. The cost is sixteen file moves; the benefit, measured on the
graph, is **zero changed edges**. It also leaves `language` homeless (it
belongs to no concept), and it would re-split the model bases from the
concrete models that F5 exists to reunite. The notes' own closing
argument applies and is correct: a layout where `CardImage` is in `models/`
and `CardPrice` is in `prices/` is worse than either choice made
consistently.

**Keeping `lib/common/` and nesting the shared models to match, as
`models/common/`.** This is the genuine alternative to phase 5 and the
evidence does not decide between them. It is what `docs/architecture.md:124`
already claims is true, it costs six moves instead of ten, and it keeps the
word "common" meaning "the shape is the same across every game". Against it:
`common/` holds no code, and `docs/architecture.md:198-203` already removed
a tier (`domains/`) on exactly that reasoning, so nesting re-adds what the
project decided to drop. **What would decide it:** whether anything is ever
expected to sit in `models/` that is *not* common to every game. If the
answer is no, `common/` is a word for "everything in this folder" and should
go; if a game-varying shared model is coming, `common/` earns the tier. Q4.

**Splitting `images.py` into `images/`.** 449 lines is the largest single
module outside `core/` and `storage/`, and the revised size rule says it
holds two kinds (a client, and filesystem/path helpers). Rejected for now
because the split produces `images/client.py` and `images/cache.py` with one
importer each, and because `write_atomic` and `prune_folder` have no
importer at all — the honest first step is deciding whether those two are
private (Q3), which may remove the second kind and with it the reason to
split.

**Reintroducing a `domains/` tier.** Already rejected by the project with a
recorded reason (`docs/architecture.md:198-203`): the facade in
`pokemon/__init__.py` provides the insulation, so the tier grouped without
insulating. Nothing in this survey contradicts that; the six domains import
only `core`, `lib`, `models`, `query` and, for pokemon, `storage` and
`utils`.

**Making the direction rule a review convention instead of a test.**
Rejected on F2's evidence: the convention held for `core/` and `query/`,
where a test enforces it, and failed for `vision/`, where none does.

## 10. Open questions

Each needs your decision; each has a recommended default so nothing blocks.

**Q1 — Is `ListingEntity` head-room?** `src/scrydex/lib/models/entity.py:50`
has one consumer, `src/scrydex/pokemon/models/listing.py:14`, while its three
siblings serve two or more games. Does the API serve completed-sale listings
for any other game, now or planned? *Default if unanswered:* leave it in
`models/entity.py` and drop move 21 — a shared base with one user is a
smaller problem than a base that has to move back.

**Q2 — `vision/`: collapse to one module, or delete until built?** 8 modules,
140 lines, zero importers, an empty `client.py`, and a cross-domain union over
the four games that have a `Supertype`. It is not a surface under rule 0 — it
composes nothing — so its eight domain edges have no licence until a vision
client exists. *Recommended:* collapse to `vision.py` (moves 22-23) and keep
it: the models encode real API-response knowledge that would have to be
rewritten, and one module with a declared exception is cheaper than deleting
and re-deriving them. *The alternative:* delete the folder now and let the
feature arrive whole, as a surface, with its own client — which closes F1
outright. **What would decide it:** whether the vision endpoint is on the
roadmap this quarter.

**Q3 — Are `write_atomic` and `prune_folder` private?**
`src/scrydex/images.py:56,80` are public-named, absent from `__all__`, and
imported by nothing. If private, they become `_write_atomic`/`_prune_folder`
and `images.py` holds one kind of thing, which settles the size rule for it.
*Recommended:* private.

**Q4 — Flatten `lib/common/`, or nest `models/` to match?** See §9. The
deciding question is whether a shared model that is *not* common to every
game is expected. *Recommended:* flatten, on the `domains/` precedent.

**Q5 — Lorcana's one-member `Language`/`LanguageCode`.**
`src/scrydex/lorcana/enums/language.py:12,18` each hold one member while
`tests/unit/pokemon/test_languages.py:193-194` asserts
`LorcanaNamespace.supported == ()`. Is the API expected to serve more
Lorcana languages? *Recommended:* keep — the narrowing is the recorded
convention — but the test says the namespace exposes no language path at
all, so the enum may be unreachable.

**Q6 — What is `ProductCondition`'s vocabulary?** Both copies hold `U = "U"`
and both docstrings say the value is undocumented
(`src/scrydex/pokemon/enums/product_condition.py:16`). Move 20 shares the
unknown; it does not resolve it. If the real set is larger, sharing it now is
still right, and the members land in one place.

**Q7 — `ProductPrice`: generic, or two models?** After move 20 the
one_piece and pokemon bodies differ only by marker base and class name
(`src/scrydex/one_piece/models/product_price.py:20-45`). The generic
mechanism already exists (`CardVariant[Model, Variant]`). *Recommended:*
leave both — two nine-line models are cheaper to read than a second generic,
and a third game serving products would change the arithmetic.

**Q8 — Is `api/ → account/` sanctioned?** `docs/architecture.md` places
`account/` in no stratum, so phase 3 reverses an edge that may have been
deliberate. *Recommended:* reverse it — a URL path is transport knowledge,
and the reversal costs two lines.

## Remarks

The following findings are outside this proposal's scope.

- **`schema/*.sql` is not declared as package data.** `pyproject.toml:71-72`
  lists only `scrydex = ["py.typed"]`, while
  `src/scrydex/storage/storage.py:193` loads the schema with
  `importlib.resources`. The last build under `build/lib/` contains no
  `.sql` file. This is a packaging break, not a placement one, and it is the
  most serious thing in this survey.
- **`Color._missing_` in gundam breaks its base's contract.**
  `src/scrydex/gundam/enums/color.py:20-27` overrides
  `ScrydexEnum._missing_` and returns `None` without delegating, so an
  unknown colour lands in `colors: list[Color]`
  (`src/scrydex/gundam/models/card.py:54`) as a raw `str`.
  `src/scrydex/lib/common/grade_value.py:57-65` does the same. Both want
  `__aliases__` (`src/scrydex/lib/enums.py:72`), which is the mechanism they
  are reimplementing.
- **`sweep` has one caller.** `src/scrydex/core/resource.py:626` is a
  ten-parameter public generic (`scope`, `model`, `write`, `nested`,
  `params`, `query`, `limit`, `stored_ok`, `meta`, `served`) called from
  exactly one place: `:360`, inside `_sweep`, which begins at `:323` — 266
  lines above the definition. Whether the two collapse into one method is a
  `core/` question, not a placement question.

- **Phase 4 found three pre-existing unused imports.** Ruff reports F401 for
  `Variant` in `mtg/models/card.py:9` and `AsyncIterator` in
  `storage/repositories/cards.py:29` and `storage/repositories/products.py:24`.
- **The architecture tree needs a follow-up.** `docs/architecture.md:128-129`
  still places model bases under `lib/`. Phase 4 moved them to `models/`,
  and phase 5 will flatten the `common/` entry on the same line.

## Review

A fresh subagent reviewed this document against the codebase after the first
draft, re-ran all three scripts, and spot-checked roughly forty citations. It
confirmed the quantitative core reproduces exactly — 241 modules / 695 edges /
391 runtime / 37 TYPE_CHECKING, 8 facade cycles, 1 orphan, the 36-line grep
and its 0-of-36 unmixed check, the 3 `lib.common` deep imports, the 19
`fresh_filter` call sites split 8/6/4/1, every §7 member count, and the whole
co-change section (32/20/12/297/62/4) — and that no kind folder imports a
feature under the proposed layout, no domain imports another, no move creates
a feature-to-feature edge, and every deletion's "no importer" proof holds. It
found the following, all of which are now fixed.

### Phases that would not have left the package importable

| Point | How it was handled |
|---|---|
| **Phase 4 breaks `import scrydex`.** Six of the 36 rewritten files are inside `src/scrydex/models/`, so the `sed` turned them into self-facade imports (F7 recreated), and appending the four star-imports after `models/__init__.py:8-13` raises `ImportError`. | Fixed. Phase 4 gained a step 3 rewriting those six to relative imports (`from .tcg import …` / `from .shared import …`), the ordering constraint on `models/__init__.py` is now stated explicitly, the six files are named in the move-list note, and a new post-check greps `src/scrydex/models` for `^from scrydex.models import`. |
| **Phase 3 leaves a `NameError`.** "Delete `api/http.py:27`" removes the only binding of `USAGE_PATH`, which `api/http.py:142` reads. | Fixed. Phase 3 now says **rewrite**, not delete, and names `:142`. Move 18's importer count went from 2 to 6, listing `account/namespace.py:5,22,68,70` and `account/__init__.py:11-13`. |
| **Phase 2 orphans an `__all__` entry.** `core/__init__.py:24` lists `"PAGE_SIZE"`; dropping the `collection` star-import without adding the name to `core/resource.py`'s `__all__` unbinds it. | Fixed. Phase 2 now names `resource.py:38-43` and adds a `python -c "from scrydex.core import PAGE_SIZE"` check. |
| **Move 21 does change a public import path.** `ListingEntity` is bound at the root via `__init__.py:50` and exported at `:150`; the proposal claimed no move touches a public path. | Fixed. §2's facade bullet now carries the exception, the summary says "exactly one move … changes a public import path", move 21's cost went from 2 lines to 4, and phase 10 spells out the `__all__` removal and that it is a major-version change — a second reason Q1 is the owner's. |

### Rules that contradicted the layout

| Point | How it was handled |
|---|---|
| **The size rule and rule 7 said `vision/` collapses; §5 kept the folder.** | Fixed by making the layout obey the rules rather than the reverse: `vision/` collapses to `vision.py` as moves 22 and 23, §5 shows the module, and the totals rose to 23 moves and 10 deletions. |
| **Rule 0's definition excludes `vision/`** — it holds only its own models and composes nothing — yet §5 relied on calling it a surface. | Fixed, and this was the substantive correction. Rule 0 now explicitly says `vision/` does not qualify and is governed by rule 7; §2 and the summary say the same; F1 is reclassified as **reduced, not closed**, by the migration, becoming legal only when a vision client exists. |
| **Phase 6 added `vision` to a test that rule 0 says it must fail.** | Fixed. Phase 6 now says explicitly not to add it, names the eight kind folders to add instead, and explains that `import_graph.py` classifies by argument rather than by name. |
| **`lib/` labelled "shared ENUMS only" while keeping `aliases.py` and `sync.py`.** | Fixed; the header and the following paragraph now both say enums, aliases and `SyncResult`. |
| **Kind-folder count given as 11, then 10.** | Fixed to 10 throughout, with the ten enumerated in F2. |

### Evidence that was not real

| Point | How it was handled |
|---|---|
| **F1's "no comment saying why" is false** — `vision/models/matches.py:4` reads "one_piece and gundam have no Supertype", and phase 1 would have stranded it. | Fixed. F1 now cites that comment and states the 4-of-6 coverage is *not* a defect, corroborated by `duplication.py` (`Supertype` exists in four games only). Phase 1 says to keep the comment. Q2 no longer asks about the gap. |
| **"Byte-identical" overstated** for the config validators; the second pair shares a shape, not a body. | Fixed. F12 now says "identical function bodies, differing `@field_validator` field list and comment wording" and marks the second pair as the weaker case; the deletion table matches. |
| **§8's baseline claim contradicted its own command** — with the printed `$S`, `vision` is unclassified and the script exits 0. | Fixed. `vision` is now in `$S`, with a paragraph explaining why its omission is how F1 went unnoticed, and the acceptance claim is split: `duplication.py` reaching 0 is a hard test; `import_graph.py` keeps exiting 1 until vision has a client. |
| **The `Language` decision was cited to `docs/architecture.md:113-120`** (inside the directory tree) instead of `:182-184`. | Fixed in both places (rule 5's rationale and §7). |
| **"Nineteen top-level entries"** against a tree of 23. | Fixed to twenty-three. |
| **The `sweep` remark** said nine parameters and "twenty lines below"; it is ten parameters and the caller is 266 lines above the definition. | Fixed, with all ten parameters named and `_sweep`'s own start line given. |
| **"a 15-module file for one integer."** | Fixed to 15-line. |
| **Phase 4's pre-check `grep -rc` prints per-file counts, not 36;** "those three relative imports" is both self-contradictory and miscounted (there are four). | Fixed: `grep -rh … | wc -l`, with a parenthetical on why `-rc` is wrong, and the four relative imports named individually. |

### Line-number corrections

Thirteen citations pointed at the right file and the wrong line. All were
re-verified against the source and corrected: `fresh_filter` (`:19`, not
`:28`), `PAGE_SIZE` (`:14`), `_zero_ttl_is_forever` (`config/storage.py:126-134`,
`config/images.py:115-123`), the path rule (`:150-161` / `:125-136`), the
"same rule" comment (`config/images.py:118`), the root's account/events imports
(`:45,63`), `clients/unified.py:6-11`, the strata table
(`docs/architecture.md:10-16`), `models/common/` (`:118,124`), `lib/`'s
`Plan`/`Feature` (`:119`), the `domains/` removal (`:198-203`), package-data
(`pyproject.toml:71-72`), and the vision importability assertion
(`test_surface.py:176`, with `:165` being the withdrawn-from-root entry).

### Not changed

The reviewer raised nothing that the evidence did not support, and nothing was
left unaddressed. The one judgement call taken differently from the
reviewer's framing: it described F1 as resolvable by classifying `vision/` as
a surface, which was this proposal's first draft position. On rereading rule
0's own definition that classification does not hold, so the proposal now
declines its own earlier answer and leaves F1 open as a declared exception
with Q2 attached, rather than defining the category loosely enough to admit
`vision/`.
