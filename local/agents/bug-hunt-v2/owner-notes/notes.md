# Skill: Bug-Hunt Improvements

## Improved Workspace Directory
**Issue** 
- Every hunt depends on its own working directory
- hunt 001 -> hunt/001/, etc
- This is a problem, because tracking solved issues, bugs, etc, and there fixes means going through
multiple directories.
**Solution**
- A single directory, and a single container for bugs.
- Scoped to the project its with. So a hunt within endpoint/ does not interfere with a hunt within scrydex/
- The can also be seperated easily when one project becomes its own repository
```text
project/
- src/
- issues/
    - reports/
        - BUG-L0001.md
        - BUG-L0002.md
        ...
    - hunts/
        - hunt-001.md
        - hunt-002.md
    - index.md
```
**reports/** - Individial bug/issue reportings, named by ID
**hunts/** - working memory for each hunting run (Baseline, Areas, Lanes)
**index.md** - Full index of reports, and there status, derived from the frontmatter of each report.

## Hunting Logging
Each hunt run should be within `hunts/hunt-NNN.md`
This defines the context for the agent hunt run.
- Baseline
- Questions
- Area Definitions
This is what is reviewed after a hunt is planned, once accepted this is what is used
for the context for the hunt.
It does not define what it finds, rather findings are always put into `reports/`

## Single Bug Reportings
**Issue**
- Every report is written by module name, so a file can have multiple bug reports within it.
- This is a problem because its difficult to manage and some specific bugs when its scoped with other ones that may not relate to the issue.
**Solution**
- Every issue gets its own file
- Based on a specific schema, and sections
- Each report can be easily read and indexed by a maintainer/agent.
- A included frontmatter to retrieve metadata quickly with scripts.

## Bug Tracking Index
**Issue**
- findings.md is currently within each hunt run.
- This is a problem because finding specific errors means going through multiple files.
**Solution**
- A single index.md should contain them them all, with there status, etc.

## Fixing Bug Findings
**Issue**
- Currently, issues are consistantly found while fixing another bug
- We need to be able to handle reporting the bugs independly from the fixing
- We dont not want to end up going down a rabbit hole of fixing, finding, fixing within the same run
**Solution**
- Newly found bugs are reported, and indexed.
- They should not be fixed on the working session, unless told to do so.

## Areas, Lanes & Plans
**Areas**
- During a sweeping hunt, it divides areas of the codebase to specific agents to work through.
- Allowing for parrallel 



## Better Issue IDs

A issue should be classified by its type, and a incremental number and its severity

`BUG-0001` -> Bug Issue #0001
`BUG-0002` -> Bug Issue #0002
`SECURITY-0001` -> Security Issue #0001

## Better Lifecycle (Report Status)
- `unverified`  Reported, not checked yet
- `open`        Confirmed, waiting to be fixed
- `blocked`     Something is in the way
- `deferred`    Real, but not now
- `fixed`       The fix is committed
- `stale`       No longer applies
- `duplicate`   Already reported
- `rejected`    Not a real bug

## Better Index
