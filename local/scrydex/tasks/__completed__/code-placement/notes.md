# Code Placement: Kind vs Feature

## Overview

Every new file raises the same question: where does it go? There are two
ways to group code, and the SDK uses both.

- **By kind**: group things by *what they are*. All models together, all
  enums together, all config together.
- **By feature**: group things by *what they're for*. Everything one game
  needs together, whatever kind of thing each piece is.

Neither works alone. Grouping only by kind scatters a feature across the
tree, so one change to Pokémon touches six folders. Grouping only by
feature has nowhere to put code that several features share, so it gets
copied or bolted onto whichever feature came first.

This document says where the line falls, so "where does this go?" is
answered by rules rather than by taste.

## The layout

```text
src/scrydex/
├── config/          kind     every config section
├── lib/             kind     shared enums and helpers
├── models/          kind     shared models (CardImage, CardPrice, …)
├── query/           kind     shared query machinery
├── errors.py        kind     every exception
├── images.py        feature  the image client (one module, so not a folder)
├── pokemon/         feature  everything only Pokémon needs
│   ├── client.py
│   ├── domain.py
│   ├── enums/       kind, inside the feature
│   └── models/      kind, inside the feature
├── lorcana/         feature
└── …                feature  one folder per game
```

The shape is: **features at the top level for things that are used
alone, kinds at the top level for things that are shared, and kinds again
inside each feature.** A domain folder is a small copy of the SDK's own
layout, containing only what that one game needs.

## The three tests

Apply them in order. The first one that gives a clear answer decides.

### 1. Who uses it?

| Used by | Goes in |
|---|---|
| **One** feature | That feature's folder |
| **Several** features | The shared folder for its kind |

`PokemonCardModel` is only used by Pokémon, so it lives in
`pokemon/models/`. `CardImage` and `ImageSize` are used by every domain,
so they live in `models/` and `lib/`.

This test settles most cases. When something that was used by one
feature starts being used by a second, it **moves** to the shared folder.
It is never imported across features (domains are isolated), and never
copied.

### 2. Do the parts change together?

If changing one piece usually means editing the others in the same
commit, they belong together as a feature.

A domain's client, domain, query, repository and models all change when
the Scrydex API changes for that game, so they live together.
`CardImage` changes when the API's image shape changes; the image client
changes when caching behaviour changes. Different reasons, different
schedules, so they live apart.

### 3. Which way do the imports point?

**Feature folders import from kind folders. Kind folders never import
from feature folders.**

```text
pokemon/  ──imports──▶  models/, lib/, config/, errors.py
images.py ──imports──▶  lib/, config/, errors.py
models/   ──imports──▶  lib/
models/   ──✗──────▶  pokemon/, images.py
```

If putting something in a feature would force shared code to import from
that feature, it isn't part of the feature. This is the test that keeps
`ImageSize` out of an `images/` package: `models/card_image.py` needs it,
and a shared model must not import from a client.

## The size rule

A feature gets a **folder** once it has several modules of its own. Until
then it is a single **module**.

- `pokemon/` has a client, a domain, a query, a repository, enums and
  models: a folder.
- The image client is one class plus about forty lines of helpers: a
  module, `images.py`.

A package holding one module is a package for its own sake. When a
feature module outgrows one file, it becomes a folder then, not before.

## Worked examples

| Thing | Test that decides | Placement |
|---|---|---|
| `PokemonCardModel` | 1: only Pokémon uses it | `pokemon/models/` |
| `PokemonSupertype` | 1: only Pokémon uses it | `pokemon/enums/` |
| `CardImage` | 1: every domain uses it | `models/card_image.py` |
| `ImageSize` | 1: shared; 3: `models/` needs it | `lib/common/image_size.py` |
| `ImageClient` | 2: changes alone; 3: nothing shared imports it | `images.py` |
| `ImagesConfig` | 1: shared kind (config) | `config/images.py` |
| `ImageError` | 1: shared kind (error) | `errors.py` |
| A `Supertype` both Pokémon and Lorcana need | 1: now shared | Moves to `lib/`; each domain imports it from there |

## Single point of entry

Wanting "everything about X in one place" is reasonable, but it is a need
of **readers**, not of the folder tree. Meet it without moving files:

- **End users** get it from the top-level package:
  `from scrydex import ImageClient, CardImage, ImageSize`.
- **Maintainers** get it from a "where everything lives" table in the
  feature's design doc or reference page, listing each piece and its
  file.

Moving files to make one feature look tidy breaks the tests above for
every other feature.

## Consistency over local tidiness

The rules matter less than applying the same rules everywhere. A layout
where `CardImage` is in `models/` but `CardPrice` is in a `prices/` package
is worse than either choice made consistently, because no one can predict
where the next thing lives.

If grouping by feature is ever wanted for shared concepts (a `prices/`,
an `images/`), that is an **architecture change for the whole SDK**,
decided once and applied to every feature, not a one-off for the feature
being worked on.

## Quick reference

```text
Is it used by only one feature?
├── yes → that feature's folder (inside it, sorted by kind)
└── no  → is it shared code that a kind folder would import?
          ├── yes → the shared kind folder (models/, lib/, config/, errors.py)
          └── no  → does it change on its own and only get imported from above?
                    ├── yes → a feature at the top level
                    │         one module until it needs several, then a folder
                    └── no  → shared kind folder
```

Two rules hold throughout:

- Kind folders never import from feature folders.
- Features never import from each other; shared code moves to a kind
  folder instead.