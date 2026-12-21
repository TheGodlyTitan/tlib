**Suite-wide**
| Suggestion | Verdict | Reason or replacement |
| --- | --- | --- |
| Make saved references outlive the session | **Accept** | Before a durable gate or checkpoint cites evidence, put it on an authorized surface the successor can access. Recovery checks reachability when saving the handoff. |
| Define one dirty-state target label | **Modify** | Use an immutable snapshot ID for the exact in-scope contents, including relevant untracked files, with a reachable evidence reference. Leave snapshot mechanics to Git and fix the generic “local edits” example. |
| Keep a short plan history | **Modify** | Use the authoritative plan’s existing revision history when available. Otherwise retain a minimal transition log for gates and material item changes. Clear current bindings when reopening a gate. |
| Add observable mid-task loading cues | **Modify** | Add the cues to the map and owning workflows. Put only discriminating cues in trigger descriptions and test them. A routine code move stays below Refactoring’s threshold. |
| Separate adopted and agent-proposed criteria | **Modify** | Define adopted criteria and require provenance for gate-bound criteria. Keep `source` optional for ordinary checks. Any proposed criterion needs adoption before it can satisfy a gate. |
| Unify project, task, and criterion identity | **Modify** | Use `project_id` consistently, with a stable project-configured or task-system value shared across worktrees. Qualify exported references with task context and preserve readable local IDs such as `CSV-1`. |
| Say who closes a task and in what order | **Modify** | The acting agent records the authorized closure decision, preserves evidence, resolves or records dispositions for pending operations, and coordinates archival and cleanup. Git cleanup can remain pending independently. |
| List what each migration keeps, moves, and drops | **Modify** | Document decisions that affect behavior, parity, or path dependencies for all four incumbents. Keep the inventory focused on consequential rules and tooling. |
| Compare each skill with working without it | **Modify** | Compare one representative failure per skill under equivalent conditions and record outcome and overhead. Use the result to size the build and judge its value. |
| Settle requests that match two skills | **Modify** | Carry the existing defect-versus-verdict distinction into descriptions. Make stopped-run continuation lead with Recovery and limit Retrospection to execution-process failures. |
| Unify exit codes and JSON shape | **Modify** | Standardize exit-code meanings and define emitted status values. Keep tool-specific payloads so validators and storage commands can return the fields their callers need. |
| Track integration as a plan item | **Accept** | In scenario 4, integration consumes both accepted artifacts and produces the combined target required by the integration gate. |
| Link assignments to plan items and rename worker `done` | **Accept** | Add an optional `plan_item_id` and use `submitted` for a worker’s completed return. Parent acceptance and plan completion remain separate. |

**Better Memory**
| Suggestion | Verdict | Reason or replacement |
| --- | --- | --- |
| Add scoped `list` | **Modify** | Add `list` with the existing scope rules, explicit state filtering, and a result limit. Add an age filter only if there is a concrete maintenance use. |
| Define a default database path | **Owner decision** | A user-level store changes the persistence and access default. |
| Warn when a project ID is unknown | **Reject** | A store can establish that it has no entries for an ID. Recognizing a project would require a separate authoritative registry. |
| Add optional `verified_at` | **Accept** | Evidence freshness is distinct from edit time. Update it only after a documented evidence check, and define it in the shared entry format. |
| Add searchable tags | **Reject** | Tags add classification and maintenance before the simpler matching rules have been tested on real retrieval misses. |
| Define search term matching | **Accept** | Use case-folded whole tokens with punctuation boundaries and no stemming. Test `job`, `job,`, and `jobs`. |
| Define duplicates on `set` | **Accept** | Reject an update that collides with another visible unarchived entry and return that entry’s ID. Exclude the entry being updated from the comparison. |
| Clarify provisional `get` | **Accept** | Allow explicit `--include-provisional` under the same scope rules as search. Keep history lookup distinct. |

**Better Agents**
| Suggestion | Verdict | Reason or replacement |
| --- | --- | --- |
| Expand dispatch states | **Modify** | Separate dispatch eligibility, observed lifecycle, and write reservation. `submitted` serves the return contract, while terminal or unknown host outcomes can be recorded without turning every outcome into a scheduling state. |
| Reserve write scope until safe release | **Accept** | Blocked or returned work can still leave writes in flight or unresolved edits. Release requires a confirmed stop and a disposition for the edits. |
| Define worker replacement | **Accept** | Cancellation is a request. Confirm the original worker stopped and its reservation was released before dispatching a replacement on the same resources. |
| Confirm prerequisites reached dependent workers | **Accept** | Before dispatch, check that the accepted output is available in the worker’s actual baseline or supplied artifact inputs. |
| Carry over the correction limit | **Modify** | Preserve the incumbent’s one-retry rule during migration. For portable use, set a bounded limit and carry the attempt count through handoff. |
| List the replacement parent’s inputs | **Accept** | Add the optional Agents → Recovery handoff for brief, worker status, workspace, artifact, and reservation references. The successor re-observes uncertain state. |
| Add exclusions and inherited limits to briefs | **Accept** | Explicit exclusions and inherited authority constraints make the brief match its success criteria. |
| Report what workers did not check | **Accept** | Add known limits and untested areas so acceptance can distinguish missing checks from blockers. |
| Widen dispatch checker use | **Accept** | Check any dispatch that can overlap an active or proposed writer, including a single worker dispatched while the parent edits. |
| Add `reads` to the checker | **Reject** | Directory overlap alone cannot establish a harmful read/write conflict. Keep this in the agent’s readiness check and use immutable inputs where consistency matters. |

**Better Skills**
| Suggestion | Verdict | Reason or replacement |
| --- | --- | --- |
| Test with the whole suite installed | **Accept** | Pair standalone runs with suite-installed prompts covering the expected lead, near misses, and prompts that need no skill. |
| Define trigger-test pass rules | **Accept** | Declare the number of runs and pass criteria before testing. Use fresh sessions and report results by host and fixture. |
| Treat `description` edits as trigger changes | **Accept** | The description participates in loading, so even a wording edit there needs routing checks. |
| Define declared resource paths | **Modify** | Check local Markdown links and explicit inline bundled paths in the entry point and reachable references. Exclude clearly marked examples and placeholders. |
| Identify suite packages in the checker | **Accept** | An explicit `--suite` option can enforce the suite naming rule without imposing it on other packages. |
| Resolve the unavailable-host case | **Owner decision** | An uncovered host can be reported accurately. Whether that permits retirement is a migration policy choice. |
| Add migration rollback | **Accept** | Preserve a restorable incumbent and define how to disable the replacement and re-enable the incumbent after a failed cutover. |
| Bind results to a package version | **Modify** | Record the exact tested revision or package artifact identity and verify that identity at cutover. A release version can supplement it. |
| Carry over portability checks | **Accept** | Review machine-specific paths, project assumptions, local commands, and potential secret material before packaging. |
| Detect stale contract excerpts | **Modify** | Compare packaged excerpts with canonical text at build time and record the source revision. Use a suite release identifier when one exists. |
| Scale tests to the change | **Accept** | Match checks to the affected surface. Description changes get routing tests, behavioral changes get relevant fixtures, and migrations get parity tests. |
| Warn about unreferenced files | **Modify** | Warn only for runtime resources unreachable from the entry point or its references. Exclude tests and explicitly designated assets. |

**Better Alignment**
| Suggestion | Verdict | Reason or replacement |
| --- | --- | --- |
| Handle silence, partial answers, and delegated choices | **Accept** | Silence leaves the decision pending, a partial answer settles only its part, and explicit delegation authorizes choices within the delegated scope. |
| Handle several material questions | **Accept** | Ask the decision that unblocks the most work first. Group independent questions when that saves a round trip. |
| Set a bar for plausible interpretations | **Accept** | Require support from the request or inspected evidence before raising a material ambiguity. |
| Define a checkable criterion | **Accept** | Give each criterion an observable outcome, relevant conditions, and a way to distinguish satisfaction from failure. |
| Handle conflicts with project rules | **Modify** | Identify the conflict and its governing source. Seek an exception only from an authority entitled to grant it and record the outcome. |
| Address completed work after a scope change | **Accept** | Identify invalidated artifacts and evidence. Ask whether to keep, revise, or revert completed work when that choice is material. |
| Include consequences and a recommendation | **Accept** | Ground consequential options in their expected effects and recommend one when the evidence supports it. |

**Better Verification**
| Suggestion | Verdict | Reason or replacement |
| --- | --- | --- |
| Re-observe the target before returning a verdict | **Accept** | Check the live target again before reporting. Recheck or mark affected rows unverified if the state moved. |
| Score conflicting observations | **Modify** | Preserve both observations. An applicable failure of a deterministic requirement is a fail. Unresolved applicability or inconsistent evidence is unverified. Neither can yield a pass by selecting the green run. |
| Report omitted requirements | **Accept** | Compare the request with its authoritative source and identify required behavior excluded from the reported scope. |
| Define the checker’s `verdict` output | **Accept** | Emit the computed verdict on exit `0` and `null` on checker errors, using the same response fields. |
| List every enforced contract rule | **Modify** | Validate at least one required criterion, resolve all prior-evidence IDs, and reject unknown fields by name in the structured schema. Add fixtures for each. |
| Prefer seeing the regression fail first | **Modify** | Demonstrate the original failure when a safe baseline is cheaply available. State the coverage limit when it is absent. |

**Better Recovery**
| Suggestion | Verdict | Reason or replacement |
| --- | --- | --- |
| Add work-in-progress references | **Accept** | An optional `artifact_refs` array lets the successor locate partial work without copying Git or plan state. |
| Save intent before retrying | **Accept** | Record each authorized retry as a fresh `unknown` attempt before issuing it, linked to the earlier operation. |
| Define proof the old run stopped | **Modify** | Require an authoritative host observation or a reliable owner confirmation. An optional run reference helps identify what to check. A save time cannot establish liveness. |
| Check the closure rule in the helper | **Accept** | Reject a closed checkpoint with an unknown operation lacking an owner disposition reference. |

**Better Planning**
| Suggestion | Verdict | Reason or replacement |
| --- | --- | --- |
| Recheck a passed gate before relying on it | **Accept** | Re-observe the relevant target before starting dependent work. Reopen the gate when the evidence no longer applies. |
| Record closed plans and dropped work | **Modify** | Use a closure marker and a decision-backed `dropped` state. Require every undropped item needed for closure to finish, and revise dependencies on dropped items. |
| Record a waiver | **Modify** | Retire the waived gate in the current plan revision, preserve its earlier result in history, and use a decision-backed approval item for the expressly waived prerequisite. |
| Cover active items when reopening a gate | **Accept** | Pause affected work, mark it blocked with a reason, and notify any assigned worker. Independent items can continue. |
| Return ready items from the checker | **Modify** | Return structurally ready item IDs on valid input. The acting agent still confirms live target applicability before starting them. |
| Let the checker compare gates with results | **Modify** | Validate an explicitly supplied authorized local result against scope, target, and passed criterion IDs. Treat other result references as agent checks and preserve live observation requirements. |

**Better Git**
| Suggestion | Verdict | Reason or replacement |
| --- | --- | --- |
| Check for unfinished operations first | **Modify** | Inspect unfinished operations and detached state before mutation and preserve any in-progress work. Inspect stashes when relevant to the requested preservation or resumption. |
| Add a commit step | **Accept** | Inspect staged scope, apply project commit conventions, and re-observe state after hooks. Specify who commits an accepted worker artifact before integration. |
| Define failed integration state | **Modify** | Report the last known-good target, what was integrated, and any unresolved destination state. Abort only this run’s operation when safe and authorized, preserving useful conflict work. |
| Define worktree and branch cleanup | **Accept** | Record what the run created and clean up only after preservation or integration, leftover-file inspection, and authorization. |
| Inspect host-created worktrees | **Accept** | Verify the observed full baseline and write location before allowing the worker to edit. |
| Assign pushing and pull requests | **Owner decision** | The suite has a repository-operations owner. Including remote publication and PR creation changes its scope and authorization policy. |

**Better Reviewing**
| Suggestion | Verdict | Reason or replacement |
| --- | --- | --- |
| Define the overall review response | **Accept** | Return the target, inspected scope, limits, open questions, and findings. An explicit empty findings list distinguishes clean inspection from missing coverage. |
| Close or dispute findings | **Accept** | Preserve the original finding and have the caller record disposition by ID with the supporting result, reason, or owner decision. |
| Correct parser example severity | **Accept** | A demonstrated failure of required null handling is blocking for that acceptance scope. |
| Disclose reviewer involvement | **Accept** | State whether the reviewer contributed to the artifact so the caller can enforce any independent-review requirement. |
| Clarify read-only checks | **Modify** | Protect the reviewed target. Permit scratch writes or an isolated reproduction, and identify any changed candidate separately. |

**Better Retrospection**
| Suggestion | Verdict | Reason or replacement |
| --- | --- | --- |
| Locate earlier reports | **Modify** | Look up related reports through a stable project-level location or index, reusing the incumbent location where appropriate. Keep Memory as an optional discovery aid. |
| Give proposals identity, status, and a home | **Accept** | Keep the ID, target owner, evidence, comparison, and lifecycle status on the retrospective record. Link approvals, implementation, and verification to their sources. |
| Evaluate downstream outcomes | **Modify** | Measure improvement on adopted proposals when there is an applicable before/after comparison. Report no usable follow-up as pending evidence rather than skill failure. |

**Better Python**
| Suggestion | Verdict | Reason or replacement |
| --- | --- | --- |
| Preserve project rules when the incumbent retires | **Accept** | Keep `python-standards` as this project’s source and preserve its checker paths. Any future relocation must inventory and update callers before retirement. |
| Avoid both skills loading on one change | **Accept** | The project Python skill leads where present. Use portable Better Python on request or for an uncovered question. |
| Distinguish new and existing findings | **Modify** | Compare against a compatible baseline when available. Attribute only proven deltas to the change and report pre-existing failures or unknown provenance separately. |
| Record interpreter version | **Modify** | Record the actual runtime and configured analysis target. Claim compatibility only to the extent shown by supported-runtime tests or a suitable compatibility check. |
| Align the catalog entry | **Accept** | Describe supported guidance on conventions, compatibility, typing, and scoped checks. Avoid promising a general error-handling or maintainability method. |

**Better Refactoring**
| Suggestion | Verdict | Reason or replacement |
| --- | --- | --- |
| Create a restore point per move | **Modify** | Capture a scoped reversible boundary before each material move using an authorized commit, patch, or equivalent. Preserve unrelated edits and report the last checked state if work stops. |
| Handle failing or flaky baselines | **Accept** | Record existing failures before changing code and preserve uncertainty. A flaky baseline cannot establish preserved behavior. |
| Exempt simple moves at invocation | **Accept** | Skip routine renames or extractions already covered by ordinary checks and add a substantial restructuring example and a near miss. |

**Better Performance**
| Suggestion | Verdict | Reason or replacement |
| --- | --- | --- |
| Define what happens when the target is missed | **Modify** | Report the best supported result and any functional regression. Preserve useful experiments or unwind only the run’s own changes when safe. Seek approval before accepting a partial gain or widening scope. |
| Set run count and discard rules in advance | **Accept** | Declare the comparison plan before measuring and report exclusions with reasons to prevent sampling until the threshold passes. |
| Keep the baseline runnable | **Accept** | Use separate workspaces or isolated builds when interleaving needs both states. Add Git as an optional collaborator and keep build artifacts and caches distinguishable. |
| Account for cost and side effects | **Accept** | Use a representative local stand-in where possible. Obtain an agreed budget and authorization before repeating costly or state-changing runs. |
| Reconsider `compare_samples.py` | **Modify** | Put the formula and sign convention in the measurement reference first. Add the helper only if evaluation shows repeated errors or a recurring tooling gap, and bind summaries to both targets. |

**Owner Decisons**
| Decision | Recommendation |
| --- | --- |
| **Default Memory location** | Allow an explicitly configured, private user default with a per-call override. Continue requiring an explicit path until a default is configured, and use separate stores for different access audiences. |
| **Cutover when a host is unavailable** | Allow design and testing to continue. Require parity on both intended hosts before retiring overlap unless you explicitly approve a narrower cutover. Keep the incumbent restorable through a defined trial period. |
| **Git’s remote scope** | Include fetch and push as authorized Git operations, with destination and effects explicit for push. Keep pull-request creation outside the Git skill as a separate host operation requiring authorization. |

## Approved changes

- Accept all three owner recommendations for Memory location, unavailable-host cutover, and Git remote scope.
- Defer Planning's checker comparing gates with results. Keep the current design.
- The [P-007 reservation rule](docs/better-agents.md#workflow-and-handoff) supersedes the worker replacement triage. A reservation belongs to the assignment and stays held through correction or replacement on that assignment. Confirm the original worker stopped and record a disposition for its edits before replacement. Other assignments wait for release.
