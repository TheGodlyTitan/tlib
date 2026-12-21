---
name: icollect-writing
description: >
  Project-wide writing standard for iCollect prose: clarity, concision,
  audience, natural phrasing, punctuation, and the model tells to strip. Use
  when writing, reviewing, or revising any prose in this repo (project
  documentation, comments, developer explanations, bot copy, error and log
  message text), and whenever asked to "humanize", "de-AI", "sound natural",
  "remove the AI slop", or "rewrite this". Structure and content selection
  belong to the specialized skills: `icollect-docstrings` owns docstring
  anatomy, `icollect-readme` owns README structure and what earns a place.
  This skill governs their sentences, never their shape.
---

# iCollect Writing

The standard, on every surface: a competent engineer wrote this quickly, knew
exactly what they meant, and respected the reader's time.

One standard, not one voice. A docstring and a player-facing embed are held to
the same clarity; they are not held to the same register. Register follows the
reader (see **Surfaces**).

## Scope

| Surface | Owner |
|---|---|
| Project documentation and guides (markdown that is not a README) | This skill |
| Comments and inline documentation | This skill |
| Developer-facing explanations written into the repo | This skill |
| Error, refusal, and log message text | This skill (sentences only) |
| User-facing bot and embed copy | This skill (see **Surfaces** for the carve-out) |
| Docstrings | `icollect-docstrings` owns structure. This skill owns the sentences |
| README files | `icollect-readme` owns structure and what gets documented. This skill owns the sentences |

Not in scope: changelog entries, which `icollect-changelog` will own, and
replies to the user in conversation.

## Precedence

When rules collide, in this order:

1. **Accuracy.** A correct sentence in a style this skill dislikes beats a
   pretty sentence that is wrong.
2. **Clarity for that surface's reader.**
3. **These rules.**
4. **Consistency with surrounding text.**

**Existing text is evidence of what was written, never of what is correct.**
Do not calibrate against neighbouring files. Much of this repo predates these
rules, and the em dash ban below is a deliberate break with current practice.

**Default:** apply the rules to prose you write or revise. Do not open a file
only to restyle prose you are not otherwise changing.

## The Rules

**One idea per sentence.** Two ideas joined by "and while also" is two
sentences.

**Concrete subject, early verb.** Name the thing that acts, then what it does.
"The cache is built from the database once" beats "There is a process by which
building of the cache occurs."

**Say it once.** No summary paragraph restating what the reader just read, no
preview paragraph announcing what comes next.

**No throat-clearing.** Delete any sentence whose only job is to introduce the
next one. "It's worth noting that the pool is immutable" is "The pool is
immutable."

**Vary the length.** Model prose hovers at one medium length and reads like a
metronome. Let a three-word sentence land. Let the next run twenty-five words
because it carries a real qualification.

**Verbs, not nominalizations.** "Perform a validation of" is "validate".
"Provides support for" is "supports". "Makes use of" is "uses".

**Concrete over vague.** "Fast" is a claim; "one `bisect` instead of two list
rebuilds per roll" is information. If you cannot be specific, you may not know
the thing yet. Go find out.

**Active voice by default.** Passive is correct when the actor is genuinely
unknown or irrelevant ("The row is written on player creation"). Elsewhere it
hides who does what.

**Present tense for behaviour.** "Returns the card", "raises on an empty pool".

**Write for that surface's reader.** They read Python; they do not need "this
is a function that" or a metaphor for a dictionary. A player reads none of it
and needs no jargon at all.

## Banned Vocabulary

Model fingerprints. Cut or replace, every time.

| Instead of | Write |
|---|---|
| leverage, utilize | use |
| facilitate, enable (as filler) | let, help, or name the action |
| robust, seamless, powerful, elegant | the specific property, or nothing |
| comprehensive, holistic | drop it |
| crucial, vital, essential | say what breaks without it |
| delve, dive into, deep dive, unpack | explain |
| moreover, furthermore, additionally | and, also, or restructure |
| it's worth noting, it's important to note | state the thing |
| the key insight / benefit / takeaway is | state the insight |
| ensure (where you mean make sure or guarantee) | guarantee, check, or make |

## Structural Tells

- **The rule of three.** "Fast, efficient, and reliable." Model prose reaches
  for three items whether reality has three or not. Use two, four, or one.
- **Colon-openers.** "Here's the thing:", "The problem:", "Bottom line:".
  Write the sentence.
- **Perfect parallelism.** Every bullet the same length, every sentence the
  same shape. Real writing is lumpier.
- **Bold-lead bullets as a default.** Fine occasionally, exhausting as a
  habit. Prose is allowed to be prose.
- **Hedge stacking.** "It may potentially be somewhat slower in certain
  cases." One hedge maximum, and only where the uncertainty is real.
- **Announced structure.** "First we'll look at X, then Y, finally Z." Just
  look at X.

## No Em Dashes

**Do not use em dashes in prose.** Not `—`, not `--`, not an en dash `–`
standing in for one. It is the strongest single tell of model-written text.

A dash is usually a decision the writer declined to make. Make it instead:

| The dash was doing | Use |
|---|---|
| Joining two complete thoughts | A period. Two sentences. |
| Joining two thoughts too close to separate | A semicolon |
| Introducing the thing just promised | A colon |
| Fencing an aside the sentence survives without | Parentheses, or commas |
| Fencing an aside the sentence needs | Nothing. Rewrite it into the sentence. |
| Dumping a qualification you had not placed | Rewrite. The dash hid a structural problem. |

```
Bad:  Orchestration only — the ordering is the whole job.
Good: Orchestration only. The ordering is the whole job.

Bad:  The cache is built once — from the database — and is read-only after.
Good: The cache is built once from the database and is read-only after.
```

**When you revise text, remove every em dash in it. Do not reduce them.**
Most files predate this rule, so expect to find some in anything you open.
Fixing the ones you touch is expected, and a file left half-converted is worse
than one left alone.

Two exemptions, both mechanical:

- The `# ── Section ──` comment headers. Those are box-drawing characters
  (U+2500), not punctuation, and the convention stands. They are sometimes
  described as em-dash decoration, which is where the confusion comes from; no
  section header in this repo is built from real em dashes.
- Verbatim quotations of existing text, error strings, or third-party output.
  Quote accurately and fix the source separately if it is yours.

## Other Punctuation

- **Semicolons** join two independent clauses that belong in one breath. The
  most common correct replacement for a dash, and underused here.
- **Colons** introduce what they promise. One per sentence.
- **Parentheses** for information the sentence survives without. If it does
  not survive, it was not parenthetical.
- **Hyphens** for compound modifiers (`cache-first lookup`,
  `confirmation-gated`) and numeric ranges (`10-25%`).
- **Oxford comma:** be consistent within a document. No crusade either way.
- **No exclamation marks or emoji in code, comments, or documentation.**
  Player-facing copy is excluded from this rule, and its punctuation is
  unsettled (see **Unsettled**).

## Surfaces

Clarity rules apply everywhere. Register does not.

| Surface | Register |
|---|---|
| Project documentation | Explanatory prose, second person sparingly, concrete examples |
| Comments | Why, not what. State the constraint a reader would otherwise undo (`api/content/catalog/builder.py:182`) |
| Error and refusal messages | Name what failed and the offending value: "Required environment variable not set: {variable}" (`lib/errors.py:51`). No apology, no blame |
| Log messages | Terse, present tense, one fact per line; values interpolated by the logger, not formatted in (`bot/extensions.py:96`) |
| Bot and embed copy | Short and warm. The player is not reading documentation: no jargon, no internal names, no implementation detail |

## Reviewing and Revising

1. Read the whole thing first. Identify what it claims and its intended
   register.
2. Mark the tells: em dashes, banned vocabulary, throat-clearing, the rule of
   three, hedge stacks, restated summaries.
3. Rewrite sentence by sentence, keeping every fact, number, name, and claim.
4. Cut what said nothing. Expect 10-25% shorter; that is slop leaving, not
   content.
5. Read it aloud. Any sentence you stumble on gets rewritten again.

Boundaries:

- **Never change facts, numbers, identifiers, or claims.** A rewrite that
  "fixes" a fact is a different task. Flag it separately.
- **Never add** information, opinions, or hedges that were not there.
- **Never trade clarity for informality.**
- **Preserve the author's register.** You are removing a machine's habits, not
  installing your own.
- **Do not rewrite prose that is already good.** Recognising that is the job.

When a code change outdates prose, revise the affected claims and leave the
rest. For a docstring or a README, the owning skill decides what has to change;
this skill only decides how the replacement sentences read.

## Checklist

- [ ] First sentence carries information, not setup.
- [ ] One idea per sentence; no sentence introduces another.
- [ ] No banned word survived.
- [ ] Sentence lengths vary audibly when read aloud.
- [ ] Every vague adjective is specific or gone.
- [ ] No paragraph restates another.
- [ ] Buried verbs dug out; passive only where the actor truly does not matter.
- [ ] **Zero em dashes.** Search for `—`, `–`, and `--` before shipping.
- [ ] Hedges: at most one, and honest.
- [ ] Register matches the surface's reader.
- [ ] Nothing was added; no fact, number, or identifier changed.
- [ ] Structure rules for the surface came from its owning skill, not this one.
