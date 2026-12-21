# CLAUDE.md

Read `AGENTS.md` first -- the workspace rules live there and all of them apply.
This file is only what is specific to Claude Code.

## Skills

The real skill files are in `.agents/skills/`, where Codex finds them.
`.claude/skills/` is a directory junction pointing at that folder, which is how
Claude Code discovers the same files. The junction is gitignored, so a fresh
clone does not have it -- recreate it from the workspace root:

```
mklink /J .claude\skills .agents\skills
```

`/J` is a junction, not a symlink: it needs no administrator rights. Write
skill paths in docs and hooks as `.agents/skills/...`, the real location, since
that one resolves in a clone without the junction.

## Settings

`.claude/settings.json` is committed and portable: the `deny`/`ask` permissions
and the `PostToolUse` hooks that run the python-standards checks on edited
Python. `.claude/settings.local.json` holds machine-specific values (the
interpreter path) and is gitignored.
