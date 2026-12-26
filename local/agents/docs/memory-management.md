# Memory Management Rules

[Topic]: How does my agent interact with its persistant memory



## Overview

- Store agent-generated operational knowledge under `.claude/memory/`.
- Perform a retrospective before concluding each work session.
- Distinguish observed facts from assumptions.
- Consolidate related findings rather than duplicating knowledge.
- Preserve traceability between lessons, evidence and proposed improvements.
- Do not load historical memory unless relevant to the current task.
- Promote reusable workflows into skills.
- Promote deterministic operations into scripts.
- Promote mandatory standards into rules.
- Remove or supersede obsolete knowledge.
- Do not store secrets, credentials or sensitive execution data.
- Obtain owner approval before modifying shared agent infrastructure.


## Directory
```text
```

.claude/memory/
 index.md

Memory discovery

 retrospectives/

Historical experience

sessions/
branches/
 lessons/

Reusable knowledge

codebase.md
workflow.md
tooling.md
context.md
 improvements/

Proposed changes

backlog.md
in-progress/
complete/
 decisions/

Established decisions

architecture.md
owner-preferences.md
agent-infrastructure.md