# Releasing a global workspace

Reference for `fcode-release`: releasing a **global workspace**, a shared base
such as `base-app-js` or `base-integration-app-py`, instead of an App. The
commands are the same (`fcode releases:request` / `view` / `discard` /
`list`); this file has what differs. The versioning and alias model is in
`fcode-core-concepts`.

## The three steps

There is no `dev-…` / `prod-…` pair: one workspace holds the live code and
its released versions.

1. **Request.** `fcode releases:request <version>` tags the workspace, as it
   is in the cloud, as a candidate `X.Y.Z-rc.N.<id>`.
2. **Promote**, on the review page in the dashboard. This publishes `X.Y.Z`
   as an alias to the candidate's tag. Nothing is copied or deleted, and
   `stable` does not move.
3. **Set as stable**, on the same page. The `stable` alias moves, and every
   workspace that pins `stable` runs that release from its next execution. To
   roll back, set an earlier release as stable.

Requesting takes an operator, or a developer or admin of the team that owns
the workspace. Promoting and setting as stable take an operator or a
Factorial admin of that team. A workspace without an owning team is the
operators' alone. Only the latest tagged candidate can be promoted, and its
requester may promote it.

## Gotchas

- **A push already reaches the live consumers.** A workspace that inherits
  the base without a version gets every `fcode push`, before any release. Only
  consumers that pin a version or `stable` wait for one.
- **Promoting is not the rollout.** After it, consumers on `stable` still run
  the previous release. Never tell the user that a promoted release reached
  them until someone sets it as stable.
- **Run `fcode pull` after requesting, and again after promoting or setting as
  stable, before the next `fcode push`.** Those steps add versions and move
  aliases that the local `settings.json` does not list. Pushing an outdated
  and edited `settings.json`, or using `--force`, can delete them or move
  `stable` back. If the pull says that `settings.json` has unpushed local
  changes, ignore its hint to run `settings:push`: set the edit aside, run
  `fcode settings:pull --force`, and make the edit again.
- **A released version keeps its `-rc.` tag.** `fcode settings:aliases:list`
  shows `1.8.0` and `stable` pointing at `1.8.0-rc.N.<id>`: that tag is the
  release, not an unreleased candidate. Never delete it as a leftover.
- **The CLI cannot create a version or move an alias directly.**
  `fcode settings:versions:list` / `settings:aliases:list` only list them;
  releasing a global workspace always goes through `fcode releases:request` and
  the review.
- **Versions are plain `X.Y.Z`**, higher than the highest deployed release of
  the same major. A new major must be higher than every deployed release.
- **Patching an older major publishes the live code.** After 2.0.0 the
  dashboard accepts 1.8.1, but a candidate is always a snapshot of the live
  content, so 1.8.1 would ship 2.x code. Its 1.x code has to be pushed live
  first, and that push reaches at once every workspace that inherits the base
  without a version. Before you request a version of an older major, tell the
  user both things and stop until they decide.
- **The request shows no production lists and no translations check.** The
  summary only says whether the local folder differs from the cloud. The
  candidate's translations are checked when it is tagged; `releases:view`
  shows the result, and a blocking one stops Promote for everyone but
  operators.
- **A tagging error is not final.** `releases:view` shows the error of the
  last attempt while the dashboard may still retry, for about 15 minutes.
  Wait before you add another candidate.

## Procedure

1. **Go to the workspace's folder**: a `fcode clone <slug>`, or
   `global-workspaces/<slug>` in a team checkout. The commands act on the App
   when they run inside an App folder, and otherwise on the workspace checked
   out there.
2. **Test and push.** The candidate tags the cloud, not the local files. Run
   the workspace's own tests, then `fcode push` once the user agrees. The App
   validation gate does not apply: `fcode-code-validation` reviews Apps.
3. **Check the state** with `fcode releases:view` and `fcode releases:list`.
   With a release under review, a request adds a candidate to it.
4. **Preview, confirm, request:**

   ```sh
   fcode releases:request 1.8.0 --notes "Adds the date helpers" --dry-run
   fcode releases:request 1.8.0 --notes "Adds the date helpers" --yes
   ```

   Show the user the version, the notes and whether the local folder differs,
   and wait for an explicit yes between the two.
5. **Run `fcode pull`** and report the candidate tag, the review page, and the
   two steps left for a person: promote, then set as stable. Both are the
   user's decision, never the agent's.
6. **After promotion**, run `fcode pull` again and, when the folder is in a
   repository, commit the updated `settings.json`.

To close a release under review, confirm with the user and run
`fcode releases:discard`. The person who opened it, an operator or a Factorial
admin of the owning team can.

## Errors

- **`<slug> is not a global workspace you have access to`**: the folder holds
  another kind of workspace, or the user is not in the owning team. If they
  joined it after logging in, run `fcode login` and retry.
- **`This release does not exist, or this dashboard does not support releases
  of global workspaces yet`**: the dashboard is older than the CLI.
- **`Version X is not higher than Y`**: see "Versions are plain" above.
