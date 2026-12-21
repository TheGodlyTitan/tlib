# Reusing results

Reuse an observation when you can say why it would come out the same on the
current target. Otherwise rerun only the affected checks.

## Decide

Compare the old observation with the current target on each point. One
unexplained difference means rerun or `unverified`.

| Point | Question |
|---|---|
| Criterion | Did the old check exercise this requirement, or a nearby one? |
| Contents | Is everything the check reads identical, including uncommitted files? |
| Dependencies | Did a lockfile, shared module, schema, fixture or generated file change? |
| Configuration | Same flags, settings and environment variables? |
| Environment | Same interpreter, platform and service version where they matter? |

## Common cases

- **Two changes passed separately.** Neither result covers their combination.
  Rerun the checks that the combination can affect on the integrated target.
- **Clean revision, then a dirty checkout.** The result belongs to the clean
  target. It carries over only if no changed or untracked file is an input.
- **Rebase or cherry-pick.** A new revision with an identical tree can reuse
  results under the same conditions. Compare tree IDs, not messages.
- **Documentation-only change.** Code results usually carry over. Checks that
  read the documentation do not.
- **Newer interpreter than the supported minimum.** The result says nothing
  about the minimum. Keep that gap visible.

## Record it

Keep the original `observed_target`. Add an `equivalence_reason` that names the
fact making it apply, such as "the only change since is `CHANGELOG.md`, which
this test does not read". "Small change" and "should still pass" are not
reasons.

Copy the evidence into the criterion's result row. Listing it only under
`prior_evidence` in the request does not support a status.
