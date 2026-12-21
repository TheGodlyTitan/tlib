# Task: Validate and improve the Domain Namespace notes against the codebase

The design doc is `.local/branches/domain-namespace/notes.md`. It was written
without full access to the code, so some of its names, paths, and claims are
guesses.

Your job is to check the doc against the code and improve it, so that it
matches the codebase exactly before anyone implements it.

**Do not change any code.** The only file you edit is the doc, and you also
write a review report (see "Output").

## Ground rules

- **Scope is fixed: this is a rename only.** Don't widen it. If the code
  shows that a rename can't be done without changing behavior, don't
  redesign anything. Flag it in the report as a decision for me.
- **Don't decide open design questions.** That includes exposing resources
  directly (`client.pokemon.cards.search`) and changing the base-class
  hierarchy. Record what you find; leave the decision to me.
- **Every correction you make needs evidence:** the file path, and the line
  or symbol, in the report.
- Keep the doc's existing structure and tone. Fix and extend it; don't
  rewrite it from scratch.

## 1. Verify the doc's claims

Check each of these against the code. Mark each one as confirmed, corrected,
or not applicable:

1. **The enum.** `scrydex.lib.Domain`: its members, their values, and
   whether each value is the API's URL path segment for that game.
2. **The class rename tables.** Do `BaseDomain`, `CardDomain`, and
   `ProductDomain` exist under those names, and in which modules? List
   **every** `<Game>Domain` class and its base classes.
3. **The modules.** Does every game have a `domain.py`? List every module or
   package whose name contains `domain`.
4. **The class attribute.** Is `domain: ClassVar[Domain]` how every
   namespace declares its game? List everything that reads `.domain`.
5. **The resource hierarchy.**
   - What are the abstract resource classes actually called?
   - Is there a `BaseResource`?
   - Which concrete resources exist for each game?
   - Correct the "Two Hierarchies" diagram and tables to match.
6. **The resource slots.** Which slots does each namespace base declare
   (`cards_resource`, `expansions_resource`, `products_resource`, ...),
   which methods does each base provide, and does each method hand off to a
   resource the way the doc says?
7. **URL path and version.** Where do a namespace's URL path segment and
   API version come from today? Are they derived from the enum, hard-coded,
   or defined somewhere else? Make the Ownership section say what actually
   happens, and note any gap between that and what the doc claims.
8. **The clients.** Which namespaces does `Scrydex` expose, and which do the
   game-restricted clients expose? Does `client.account` exist yet, and on
   which clients? Check `LocalScrydex` too.
9. **The knock-on renames.** Confirm or correct each item in "Other uses of
   'domain' meaning a game": the webhook `domain=` filter,
   `NotFoundError.domain`, the `scrydex_coverage` column, the import
   convention, and the docs and log messages.

## 2. Find what the doc is missing

Search the whole repository (`src/`, `tests/`, `docs/`, `.local/`, and any
config or packaging files) for `domain`, `Domain`, and `DOMAIN`. Search case
by case, and include strings, SQL, docstrings, comments, log messages, and
error messages.

Sort every hit into one of these:

- **Means a game.** It renames, so make sure the doc covers it.
- **Means a host** (e.g. `api.scrydex.com`). It stays, so list it in the
  doc as an intended keep.
- **Something else.** List it in the report and explain what it is.

Add any group of renames the doc is missing to the doc. Put the full list of
individual hits in the report, not the doc.

Also look for:

- `__all__` entries, top-level `scrydex` exports, and re-exports that name
  the old classes.
- Type hints, generics (e.g. `CardDomain[PokemonCard, PokemonExpansion]`),
  `TYPE_CHECKING` imports, and `typing.cast` calls that name them.
- Test files, fixtures, and test names that use the old names.
- Anything that builds names dynamically, through string lookups,
  `getattr`, a registry, or entry points. A plain find-and-replace would
  miss these, so call them out in the doc.
- Public names users would see change. The SDK is unreleased, so no
  compatibility aliases are needed, but list them.

## 3. Check consistency with the other notes

Compare the doc with:

- `.local/v5/account-usage/notes.md`: `AccountNamespace` and its
  `namespace.py` should follow the same naming the doc sets out.

## 4. Improve the doc

Then edit `.local/branches/domain-namespace/notes.md`:

- Correct every name, path, and claim that the checks above disproved.
- Replace guessed names with the real ones, and delete hedges like "if they
  are named differently today" once you know the answer.
- Complete the rename tables so an implementer could work from them alone.
- Add an **Implementation Order** section, ordered so the codebase stays
  importable at each step:
  1. the enum
  2. the base classes
  3. the game namespaces
  4. the attribute and its readers
  5. the knock-on renames
  6. the tests and docs

  Note any step that has to happen together with another.
- Add an **Open Questions** section for anything the code couldn't answer,
  and for any place where the rename would change behavior.

## Output

1. The updated `.local/branches/domain-namespace/notes.md`.
2. A report at `.local/branches/domain-namespace/review.md` containing:
   - Each claim from section 1 and its status (confirmed / corrected /
     not applicable), with evidence.
   - Every `domain` hit from section 2, with its file, line, and category.
   - Conflicts with the other notes.
   - Each question for me, with what you found and the options. Don't
     choose for me.
3. In your final message: a short summary of what changed in the doc, and
   the questions that need my answer before implementation.