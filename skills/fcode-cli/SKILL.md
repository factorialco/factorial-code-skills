---
name: fcode-cli
description: Use the Factorial Code CLI (fcode) for local development and cloud sync — the pull → add → run → push flow, the local webhook/forms server, workspace versions and aliases, and the workspace config files (metadata.json, settings.json, variables). Use when running fcode commands, testing a process locally, syncing to the cloud, cloning every App of a development team, inspecting or resolving differences between local and cloud, or configuring a process's webhook, Factorial Action (the `factorial` block — form, UI trigger, agent tool, backend), or version settings.
license: MIT
metadata:
  category: factorial-code
---

# Factorial Code — CLI

The `fcode` CLI develops and tests processes locally and syncs them with
Factorial Code Cloud. For the platform model see `fcode-core-concepts`.

## Command flow

First time on a machine: install with `pnpm install -g @factorialco/fcode-cli`,
then **`fcode clone <workspace-slug>`** to bring a cloud workspace down into a
`<workspace-slug>/` folder (it also installs these agent skills; skip that with
`--skipSkillsSetup`). The "How to build locally" guide on an App's Development
tab shows the exact clone command for its dev workspace — copy it from there,
the slug is an encoded token, not the App's UUID. To bring down **every** App
your development team owns in one layout, use `fcode team:clone` instead (below).

When making and testing changes in an already-cloned workspace:

1. **`fcode pull`** *(optional, first)* — if the cloud may have changed, sync
   down so you work with the latest version.
2. Edit local files (processes, modules, variables, dependencies).
3. **`fcode add`** — **only when you created NEW resources** (new process,
   module, dependency, or variable). Skip for edits to existing code.
4. **`fcode dependencies:install`** — if you changed
   `dependencies/package.json` or `dependencies/requirements.txt`.
5. **`fcode run <process-slug>`** — execute the process locally to test.
6. **`fcode push`** — deploy to cloud when ready.

Pushing updates the **current** (unversioned) code only: consumers pinned to the
`stable` alias — which webhook URLs should always be — keep
running the released version until the alias moves. Releases (publishing a
workspace version and re-pointing `stable`) happen separately, normally from the
web UI (see below).

## Gotchas

- **Never run `fcode run` before `fcode add`** when the process (or other
  resource) was *just created* — you'll hit "Local process not found".
- **`fcode add` is only for NEW resources.** For edits to existing process/module
  code or variables, go straight to `fcode push`.
- **`--force` (on `push`/`pull`) overwrites the other side.** On `push` it also
  deletes, without asking, everything removed locally. Both commands fail
  when local and cloud diverge — `settings:pull` included, which refuses to wipe an
  unpushed `settings.json`. Run `fcode diff` first to show the user exactly what
  would be discarded, and only use `--force` with explicit user confirmation.
- **Editing `versions` / `aliases` in `settings.json` releases on push**: adding a tag
  publishes that workspace version, removing one deletes it from the cloud
  (cascading), re-pointing an alias is a release or rollback. Same rule as
  `settings:versions:*` / `settings:aliases:*` — **don't touch unless explicitly asked.**
- **Never edit inherited resources.** `variables.inherited.env`,
  `i18n/<locale>.inherited.yaml`, and inherited processes/modules are owned by
  parent workspaces, regenerated on pull, and never pushed (see below).
  Override a variable by adding the key to `variables.env` (a locale key to
  `i18n/<locale>.yaml`); edit processes and modules in the owning workspace.

## Commands

### `fcode add`

Registers **new** local resources with the CLI so they can be run or deployed.
Run after creating a new process/module/dependency/variable, before `run`/`push`.
Not needed after only editing existing resources.

### `fcode dependencies:install`

Installs dependencies into the local workspace. Run after changing
`dependencies/package.json` or `dependencies/requirements.txt`. Installs the
inherited packages too, so a local run resolves what the cloud does.

### `fcode run <process-slug> --parameters <filepath | json>`

Executes a process locally for development/testing. Uses `variables.env` /
`variables.local.env` and the given parameters (or the process's
`parameters.json` by default). Shows logs, results, and errors.

```sh
fcode run my-process --parameters '{"key": "value"}'
fcode run my-process --parameters ./params.json
fcode run my-process                                  # default parameters.json
fcode run my-process --locale pt-BR                   # resolve fcode.i18n in that locale
```

Prerequisite: run `fcode add` first if the resource was just created.

`--locale` resolves `fcode.i18n` against the local `i18n/` files exactly as the
cloud does — see `fcode-i18n` (including why a typo in the flag silently
resolves every key to itself).

### `fcode http`

Starts a local HTTP server (`--port`, default `3000`) that replicates the cloud
webhook environment and also serves the workspace's form schemas, so
webhook-triggered processes and forms can be exercised without deploying.

`--auth-user` / `--auth-password` protect the **whole** local server with basic
auth. Per-process webhook auth is separate, and enforced exactly as the cloud
does it: the server reads `webhook.authMode` from the process's `metadata.json`,
resolves `TEAM` against the workspace's `webhookAuth` — its own in `settings.json`,
else the inherited one in `settings.inherited.json` — and requires the named
variable's value in the configured header — `Bearer <token>` in `Authorization`,
the raw value in any other header. Values come from the workspace variables in
the precedence every local run uses — `variables.inherited.env`, overridden by
`variables.env`, overridden by `variables.local.env` (below). Header lookup is
case-insensitive, but a repeated header is rejected rather than joined. A missing
header, a malformed bearer value, an undefined variable, a mismatch, or a
`TEAM` webhook whose workspace configuration is absent all get a `403`, with the
reason printed to the console.

Two things to watch locally:

- A **secret** variable pulls down as the `********` placeholder, so local auth
  only accepts `********` until the real value is in `variables.local.env`.
- `--auth-user` / `--auth-password` consume the `Authorization` header, so they
  can't be combined with a webhook expecting its credential there. The server
  warns about this at startup.

### `fcode pull`

Downloads the latest processes, modules, variables, and dependencies from the
cloud, overwriting local files to match. It also writes the processes, modules
and locales the workspace deleted but a workspace version still keeps,
read-only, shown as `🪦 kept by <tags>` in `*:status`; `push` never uploads
them. Run before starting work if others may have changed cloud resources, or
to discard local changes. `--force` only with user confirmation.

### `fcode push`

Uploads local changes to the cloud. Run after local changes (run `fcode add`
first only if you created new resources); recommended to `fcode run` first.
`--force` only with user confirmation.

A process or module whose folder you deleted (or a locale whose file you
deleted) is `🗑️💻 (removed-local)`, and `push` asks before deleting it in the
cloud. When nobody can answer (stdin is not a terminal and has ended, as for an
agent or CI) the answer is no: it reports the slug as skipped
(``⏭️  '<slug>' skipped. To remove it from the cloud: fcode <kind>:push <slug> --force``)
and exits `1`. An open, non-terminal stdin makes the prompt wait instead.
`fcode <kind>:push <slug> --force` acts on that one resource only, and `--force`
confirms whatever it finds there: it deletes a removed-local resource, but it
also overwrites the cloud side of a `🔥 (conflict)`, so check
`fcode <kind>:status <slug>` first. A process or module that a workspace version
still contains is kept as deleted (`📌 … kept as deleted`) and comes back
read-only on the next pull. A dependency manifest can't be deleted. A resource
that fails to push or delete prints `🚨` without changing the exit code, so read
the output.

### `fcode status`

Reports what differs between local and cloud without changing either —
processes, modules, variables, dependencies, locales, and `settings.json`.
Per-resource variants exist too: `processes:status`, `modules:status`,
`variables:status`, `i18n:status`, `settings:status`.

**Inherited resources the cloud agrees on are hidden**, since there is nothing
to pull or push for them; a line reports how many were left out. An inherited
resource reappears as soon as it differs — out-of-date, new, removed, conflict,
modified, sensitivity-changed — so a parent moving one is never silently
swallowed. `--showInherited` lists them all:

```sh
fcode status --showInherited        # or any per-resource variant above
```

An inherited **sensitive** variable counts as unchanged and is hidden too: its
value is never compared, so it could never report as up to date.

### `fcode diff [<slug>]`

Shows **what** differs, where `status` only says **that** something does: a
git-style unified diff of every file the workspace is stored as, with the cloud
as the old side and the local files as the new one. Per-resource variants take
an optional slug: `processes:diff`, `modules:diff`, `variables:diff`,
`i18n:diff`, `dependencies:diff`, `settings:diff`.

```sh
fcode diff                          # the whole workspace
fcode processes:diff my-process     # one process
```

Use it before resolving a `🔥 (conflict)` from `pull` / `push`, so the user sees
what each side would lose before choosing. Notes:

- **Exits `1` when local and cloud differ**, `0` when in sync — usable as a check.
  A non-zero exit here is the answer, not a failure to report as an error.
- Sensitive variable values are never printed; both sides render as
  `<sensitive value hidden>`, so a changed secret shows in `status` but not here.
- Inherited resources follow the same rule as `status`: the ones the cloud agrees
  on are hidden behind a count, and any a parent has moved **are** diffed, marked
  with the owning workspace. Fix those with `fcode pull`, never a push — they
  stay read-only. Inherited variables diff as `variables.inherited.env`, the
  generated file they live in.

### `fcode remote:add <workspace-slug>`

Points an already-cloned workspace folder at a different cloud workspace, so
subsequent `fcode pull` / `push` sync with that one instead. Releases don't
use it: `fcode app:releases:request` tags a candidate on dev, and a second
person promotes it into prod from the dashboard (`fcode-release`).

**`remote:add` makes the added workspace the active one** (`activeTeam` in
`app/.fcode/workspace.json`), and every later `pull` / `push` goes there.

**The first `fcode pull` from a newly added remote rewrites your files.** The
folder has no sync record for that workspace yet, so every process, module, own
locale and dependency manifest the remote has is saved over the local one
(logged `[✨ new]`), and it then reads as up to date. `settings.json` is
replaced too, and `variables.env` takes the remote's value for every key the
remote owns. A key the remote inherits goes to `variables.inherited.env`, and
the local line left in `variables.env` then counts as an override: `status`
shows it `🔥 (conflict)` and `push` creates it in the remote. What the remote
lacks stays on disk and shows as only existing in local; a sensitive one holds
the `********` placeholder, and a push would create it with that literal value.
Re-adding a remote the folder already had keeps its old record.

### `fcode remote:set [workspace-slug]`

Switches the active remote among the ones already added; with no argument it
lists them. Check which one is active before committing `workspace.json`: if a
folder that teammates pull from is left pointing at prod, every teammate who
pulls the repository pushes to production (`fcode-core-concepts` §Workspace
structure (CLI)). Releases never re-point a folder at prod (`fcode-release`).

### `fcode team:clone` / `team:pull` / `team:status`

Work on every App a **development team** owns at once — the team of humans in the
dashboard, not the workspace sense of the word (see `fcode-ama`). `team:clone`
with no argument lists the development teams you belong to so you can copy an id;
with exactly one, it goes ahead:

```sh
fcode team:clone                 # lists your teams, or clones the only one
fcode team:clone <teamId>
```

It creates one folder per App, holding the App's metadata files and a checkout of
that App's workspace:

```
acme-payroll/
┣ 📂 .fcode/team.json      # the team and the Apps cloned into it
┣ 📂 .claude/skills/       # installed once, symlinked into every App below
┗ 📂 payroll-sync/
  ┣ 📜 settings.json       # the App — name, description, id (mirror)
  ┣ 📜 README.md           # the App's README — yours, pushed with `fcode app:push`
  ┣ 📜 MARKETPLACE.md      # the marketplace listing — yours, pushed with `fcode app:push`
  ┣ 📜 CHANGELOG.md        # generated from the App's releases (mirror)
  ┣ 📂 marketplace/logo.*  # the App logo set in the dashboard (mirror)
  ┗ 📂 app/                # a normal workspace — settings.json, processes/, …
```

The checkout is called `app`, never the `dev-<token>` slug it came from: the slug
is in the metadata, and the directory is only a checkout. Releases never
re-point it at prod: they are requested with `fcode app:releases:request`
and promoted from the dashboard (`fcode-release`). Each level's
`settings.json` describes the thing that level holds, and they never
collide, being one directory apart.

Inside an App's workspace every ordinary command works as usual; the team
commands only add the ones that span Apps:

- **`team:pull`** re-reads the team: it clones Apps added since the last run,
  pulls every workspace, and refreshes each App's metadata files. An App that
  left the team is **reported, never deleted** — remove the folder yourself if
  you want it gone.
- **`team:status`** reports the state of each App's `README.md` and
  `MARKETPLACE.md` (up to date, modified locally, out of date, conflict), then
  runs `fcode status` in the App workspace under its own header.
- **There is no `team:push`.** Code is pushed from inside a workspace, one App at
  a time; the App's README and listing go up with `fcode app:push` (below).
- The App folder's files come in two kinds. **Mirrors** — `settings.json`,
  `CHANGELOG.md`, `marketplace/logo.*` — are rewritten
  on every pull; editing them changes nothing upstream (rename an App in the dashboard, release notes
  are the comments given when a release is requested). **Yours** — `README.md` and
  `MARKETPLACE.md` — are kept when edited: a pull only overwrites one you have not changed since the
  last sync, and reports the ones it kept.
- A failing App doesn't abort the run: it is listed in the summary, and rerunning
  `team:pull` retries only what is still missing. A metadata file the dashboard
  could not serve is left as it was and reported as a warning — it never fails
  the App's clone.

### `fcode app:push`

Uploads the App folder's `README.md` and `MARKETPLACE.md` to the dashboard. Run
it from the App folder or anywhere inside its `app/` checkout — it recognises the
folder by the `settings.json` + `app/` pair. It moves documentation only, never
code.

```sh
cd payroll-sync
fcode app:push            # uploads the files that changed since the last sync
fcode app:push --force    # local wins over a cloud edit
```

- **`README.md`** is the App's README, also shown and editable on the App page's
  **README** tab in the dashboard. A blank file clears it; a cloud README that
  was never written comes down as a stub (`# <App name>` + description) so the
  file exists to be edited.
- **`MARKETPLACE.md`** is the Publication tab's listing: YAML front matter
  `tagline`, `category_id` (a DatoCMS category id), `support_link`, `help_link`
  (`http(s)://` or `mailto:`), then the full description (markdown, 1–5000 chars)
  as the body. Fields the dashboard owns — `publication_state`, `datocms_id` —
  appear as comments and are never pushed. A linked DatoCMS record still wins
  over these fields in the marketplace (see `fcode-ama`).
- **Conflicts**: a file changed both locally and in the dashboard since the last
  pull is refused. `--force` makes the local file win; deleting the file and
  running `fcode team:pull` makes the dashboard win. A file that is only behind
  the cloud is skipped with a hint to pull.
- A file the dashboard rejects is reported with the field and reason (e.g. a
  tagline over 140 characters); the others are still pushed and the command
  exits non-zero.
- After a push the local file is rewritten in the canonical form a pull would
  produce, so `team:status` reads it as up to date.

### `fcode app:releases:request` / `view` / `discard` / `list`

Request, review and discard the App's releases, from the App folder or
anywhere inside its `app/`. A release works like a pull request: each
request tags a **candidate** of dev in the cloud, and a second person
promotes one candidate into prod from the release's review page in the
dashboard. The release procedure, validation gate included, is in
`fcode-release`.

```sh
fcode app:releases:list                        # newest first; --status, --json
fcode app:releases:view                        # the release in progress; [version], --json
fcode app:releases:request 1.4.0 --notes "Adds the payroll export" --dry-run
fcode app:releases:request 1.4.0 --notes "Adds the payroll export" --yes
fcode app:releases:request --notes "Fixes the date format" --yes   # adds a candidate
fcode app:releases:discard --yes               # [version], --json
```

- **`app:releases:request [version]`** checks the version locally, prints
  what promoting the candidate would do to prod (deletions, variables prod
  lacks, whether `app/` differs from dev), asks, requests, and waits up to
  five minutes for the candidate to be tagged on dev (`X.Y.Z-rc.N.<id>`).
  It does not touch production, and the release then awaits review.
  - An App has one release in progress. While a release is under review,
    the command without a version, or with the same version, adds a
    candidate to it. Another version is refused: add a candidate, or discard
    the release first. While a release is being promoted, it refuses.
  - The version is semver without `v`, higher than the last deployed
    release. A deployed version is refused; a `failed` or `discarded` one
    can be requested again, which adds a candidate to it. Without a version
    and with no release under review, it suggests the next patch in a
    terminal and fails elsewhere.
  - `--notes` is the candidate's note, like a commit message.
    `--release-notes` is the release's note, like a pull request
    description; it appears in `CHANGELOG.md`. A new release without
    `--release-notes` takes `--notes`; adding a candidate changes the
    release notes only with `--release-notes`.
  - `--dry-run` prints the summary and requests nothing; `--yes` skips the
    question; `--json` needs one of them and prints one JSON object
    (`action` `opened` or `added`, `preflight`, `preflightError`,
    `localChanges`, `release`, `candidate` with its tag, `tag` with the
    tagging status `tagged`, `running` or `failed`, `reviewUrl`,
    `followError`).
  - On success it prints the candidate tag, the review page URL and
    `fcode run <process> --version <tag>` to try the candidate on dev
    before promotion. It refreshes `CHANGELOG.md` but does not pull `app/`.
  - Exit `1` when tagging the candidate failed (run the command again to
    add a new candidate), when the command stopped following the tag job on
    a dashboard error, or on any refusal, including answering no at the
    prompt (`Release not requested.`); exit `0` when the candidate is tagged
    or still being tagged.
- **`app:releases:view [version]`** shows a release: status, release notes,
  candidates newest first (number, tag, requester, note, tagged or failed to
  tag), whether you can promote it or a second person must, and its review
  page URL. Without a version, the release in progress, or else the newest.
  `--json` prints it as the dashboard returns it.
- **Promotion** happens only on the review page. An operator or a Factorial
  admin of the team promotes a tagged candidate into prod. The person who
  requested a candidate cannot promote it (four eyes).
- **`app:releases:discard [version]`** closes a release without promoting
  it; without a version, the release in progress. It asks first; `--yes`
  skips the question, and `--json` prints the discarded release and needs
  `--yes`. Operators and Factorial admins of the team can discard a release
  under review or a failed one; the requester of its newest candidate can
  discard it while it is under review. A release being promoted cannot be
  discarded. The candidate tags stay on dev, and the version can be
  requested again.
- **`app:releases:list`** reads the dashboard live: version, status
  (`requested` under review, `deploying` being promoted, `deployed`,
  `failed`, `discarded`), who requested it, dates, and the `stable` one.
  `deploying (copying)` means the promoted candidate is still being copied
  into prod. `CHANGELOG.md` in the App folder shows the same releases but
  only changes on `team:pull` or after a request.

### `fcode settings:pull` / `settings:push` / `settings:status`

Sync the workspace-level settings in `settings.json` on their own: `settings:pull`
writes the cloud settings into the file, `settings:push` applies the file, and
`settings:status` reports whether they changed locally, in the cloud, or both.
Plain `fcode pull` / `fcode push` include them too, running them **last** so a
referenced error-handler process slug resolves against processes that already exist.

The `versions` / `aliases` fields sync like the rest of the file: `settings:push`
diffs them against the cloud and applies the difference — publishing versions
listed locally but not yet in the cloud (carrying their `comment`), asking per
version before deleting one removed from the file (the deletion **cascades**;
`--force` skips the prompt), and creating, re-pointing or deleting aliases to
match. `settings:status` compares them too, and `settings:pull` refuses to
overwrite a `settings.json` with unpushed local edits.

### `fcode settings:versions:*` / `fcode settings:aliases:*`

Workspace versioning publishes a version of the **whole workspace**: every
process, module and locale the team owns gets a version with the same tag. The
source is snapshotted as written; executions at the tag resolve the workspace's
own modules and locales at it (model in `fcode-core-concepts`). Releases
normally happen from the web UI (team settings → **Versions** tab) — these commands are the imperative equivalent, and
editing `settings.json`'s `versions` / `aliases` then pushing is the declarative one.
**Don't create versions or move `stable` unless explicitly asked.**

```sh
fcode settings:versions:create v1.0.0 --comment "First stable release"
fcode settings:versions:list
fcode settings:versions:delete v1.0.0     # cascades; asks confirmation unless --force

fcode settings:aliases:set stable v1.0.0  # create or re-point; rollback = older tag
fcode settings:aliases:list
fcode settings:aliases:delete stable
```

- **`settings:versions:create`** skips entities already carrying the exact tag and
  reports a per-entity summary (created / skipped / failed — the version's
  manifest), then pulls so the `versions/<tag>/` folders and `settings.json` refresh
  locally. Re-running the same tag after a partial failure only publishes what
  is still missing.
- **`settings:versions:delete` cascades**: every owned process, module, locale and
  dependency version with the tag is deleted, together with the aliases,
  executions, and schedules referencing them.
- **`settings:aliases:set` upserts** — it creates the alias or re-points an existing
  one on every owned entity that has the target tag published (entities without
  it are skipped and reported). Re-pointing `stable` at an older tag **is** the
  rollback: every consumer pinned to `stable` switches in one operation.

### `fcode i18n:*`

`i18n:pull` / `i18n:push` / `i18n:status` / `i18n:add <locale>` /
`i18n:remove <locale>` / `i18n:reset` sync the workspace's translation files —
`i18n/<locale>.yaml`, plus the read-only, gitignored
`i18n/<locale>.inherited.yaml` that `pull` writes. Aggregate `fcode pull` /
`push` / `status` include locales already. File format, inheritance model, and
the internationalization workflow in `fcode-i18n`.

## Process metadata — `metadata.json`

Each process folder holds `processes/<slug>/metadata.json` — the source of
truth for the process's name, description, tags, triggers, and settings. It
round-trips with `push`/`pull`: edit the file and `fcode push` to change these
settings in the cloud, no dashboard needed. Changes show as 🔺 modified in
`fcode status`.

| Field | Type | Meaning |
|---|---|---|
| `name` | string | Display name (defaults to the slug) |
| `description` | string, optional | Process description |
| `tags` | string[] | Tags (defaults to `[]`) |
| `webhook` | object, optional | Webhook trigger: `enabled` (boolean) turns the process's webhook endpoint on; `authMode` (`NONE` \| `TEAM` \| `CUSTOM`) says how callers authenticate — public, the workspace's `webhookAuth` (its own in `settings.json`, else inherited), or its own; `auth` (`{ headerName?, variableKey }`, only with `CUSTOM`) names the header and the team variable holding the expected token |
| `factorial` | object, optional | How the process is exposed to Factorial as a **Factorial Action** (see `fcode-factorial-actions`): `enabled` (boolean, master switch); `awaitResult` (boolean, default `true`, Factorial waits for the result); `requiredPolicies` (`string[][]`, OR of AND-groups of Factorial policy keys); and one sub-block per entry point, each with its own `enabled` — `uiTrigger` (`locationId`, required when enabled, ≤ 200 chars; `label`, the only field taking `fcode.i18n("key")` tokens; `icon`), `form` (`appTool`, offer the form on the App's own page in Factorial; `public`, open the form to anyone holding its link with no Factorial account — the switch for the legacy `form.authMode`, see `fcode-factorial-actions`), `agentTool` (the Factorial One tool contract: `description`, `effect` `READ` \| `WRITE` \| `DESTRUCTIVE` — unset counts as destructive —, `whenToUse`, `whenNotToUse[]`, `preconditions[]`, `doesNotDo[]`, `degradation`, `simulatesFor`) and `backend` |
| `form` | object, optional | **Legacy**, mirrored with `factorial.form`: `enabled` (boolean) is the Forms flag (see `fcode-forms`); `authMode` (`FACTORIAL`, `NONE`) decides whether a caller needs a Factorial account, and `factorial.form.public` is the switch for it. `form.appRole` is retired: `fcode push` refuses a process that carries it (lifecycle forms are the reserved slugs, see `fcode-factorial-actions`) |
| `uiTrigger` | object, optional | **Legacy**, mirrored with `factorial.uiTrigger` (see `fcode-ui-triggers`): `enabled`, `locationId`, `label`, `icon`, and `awaitResult` (now `factorial.awaitResult`) |
| `lifecycleRole` | — | Not a file field: `INSTALL` \| `SETTINGS` \| `UNINSTALL` \| `SYNC`, derived by the platform from the reserved slugs `install`, `settings`, `uninstall`, `sync`; reported by the CLI and API, never written to `metadata.json` (see `fcode-factorial-actions`) |

```json
{
  "name": "Order sync",
  "description": "Syncs Shopify orders into Factorial",
  "tags": ["integration", "shopify"],
  "webhook": {
    "enabled": true,
    "authMode": "CUSTOM",
    "auth": { "variableKey": "SHOPIFY_WEBHOOK_TOKEN" }
  },
  "form": { "enabled": false }
}
```

A webhook that inherits the workspace configuration carries
`"webhook": { "enabled": true, "authMode": "TEAM" }`, and a public one only
`"webhook": { "enabled": true }`.

A process exposed to Factorial carries the `factorial` block; the legacy `form`
and `uiTrigger` keys may still be present and are kept mirrored with it:

```json
{
  "name": "Approve pending time off",
  "tags": ["timeoff"],
  "factorial": {
    "enabled": true,
    "awaitResult": false,
    "requiredPolicies": [["company.manage_timeoff"], ["company.admin"]],
    "uiTrigger": { "enabled": true, "locationId": "calendar.header.admin", "label": "fcode.i18n(\"acme.approve.button\")", "icon": "Bell" },
    "form": { "enabled": true },
    "agentTool": {
      "enabled": true,
      "description": "Approves every time-off request still pending for a team.",
      "effect": "WRITE",
      "whenToUse": "The user asks to approve the pending time-off requests of a team.",
      "whenNotToUse": ["The user wants to approve a single, named request."],
      "preconditions": ["The team has at least one pending request."],
      "doesNotDo": ["It does not notify the employees whose requests were approved."]
    },
    "backend": { "enabled": true }
  }
}
```

The install form of a marketplace app is simply the process with the reserved
slug `install` (the platform derives `lifecycleRole` from it), with its form
switched on:

```json
{
  "name": "Connect your account",
  "tags": ["setup"],
  "factorial": { "enabled": true, "form": { "enabled": true } }
}
```

Notes:

- **`webhook.auth.variableKey` stores only the variable *name*, never a token** —
  so the file is safe to commit. The variable doesn't have to exist yet; until it
  does, every call to the webhook is rejected with `403`. Both plain and secret
  variables work.
- **`authMode: TEAM` uses the workspace's `webhookAuth`** — its own in
  `settings.json`, else the one it inherits from a parent. When neither
  exists, the webhook rejects every call — it never reads as
  public. Through MCP this matters: an agent can set `authMode: TEAM` but there is
  no team-settings tool, so the configuration has to exist already (set it in
  `settings.json` and `fcode settings:push`).
- **`webhook.auth.headerName` defaults to `Authorization`**, whose value must be
  `Bearer <token>`; any other header carries the raw variable value. Valid names
  are RFC 7230 token characters, at most 64 of them, and `Cookie`, `Host` and the
  `Fcode-` prefix are rejected. Prefer the default: a bespoke header loses the
  redaction proxies and log pipelines give `Authorization`. Use one only when the
  sender can't set `Authorization` — Factorial's own webhook sender, which puts
  its token in `x-factorial-wh-challenge`, is the case in point.
- **`webhook.authMode` is omitted when unset or `NONE`**, as is
  `webhook.auth.headerName` when it is `Authorization`. To lift protection from a protected webhook,
  write `"authMode": "NONE"` **explicitly** — omitting the field leaves the
  stored mode untouched, and sending `auth` without `authMode: CUSTOM` is
  rejected.
- Install, settings and uninstall forms are the processes slugged `install`,
  `settings`, `uninstall`; a form the App offers on its own page is
  `factorial.form.appTool`. The rules are in `fcode-factorial-actions`.
- **The `factorial` block omits its defaults too**: `awaitResult` when `true`,
  `requiredPolicies` when empty, `form.public` and `form.appTool` when `false`, the `agentTool`
  texts when unset and its lists when empty, and any sub-block whose `enabled`
  is `false`. A process not exposed to Factorial has no `factorial` key at all;
  a Factorial One tool with no contract yet is just
  `"factorial": { "enabled": true, "agentTool": { "enabled": true } }`.
  Enabling `factorial.uiTrigger` without a `locationId` is rejected on push.
- **A push decides whether the form is public, every time.** A file with a
  `factorial` block always sends `form.public`, and the platform writes the auth
  mode from it. So a form released to the public in the console goes back to
  requiring a Factorial account on the next push from a file that does not say
  `"public": true`. Run `fcode pull` first, or set the flag in the file and keep
  it there.
- **When a file carries both `factorial` and the legacy `form` / `uiTrigger`
  keys, `fcode push` sends `factorial`** and the platform mirrors it into the
  legacy blocks (rules in `fcode-factorial-actions`). `factorial.title` /
  `factorial.description` from an early draft of the block are ignored on push
  and dropped on pull.
- **`fcode pull` still writes `"uiTrigger": { "enabled": false }` on every
  process** (legacy block); its `locationId`, `label` and `icon` appear only
  when set, and `awaitResult` only when `true`.
- If `metadata.json` is missing, `fcode add` scaffolds
  `{ "name": "<slug>", "tags": [] }`; invalid JSON falls back to those
  defaults with a warning.

### Calling a webhook — pin the version in the URL

The webhook endpoint is
`https://code.factorialhr.com/platform/api/<team-slug>/webhooks/<process-slug>`.
Always pin the version with the `version_tag` query parameter, pointing at the
`stable` alias — subscription systems rarely let you set request headers:

```sh
curl -X POST "https://code.factorialhr.com/platform/api/<team-slug>/webhooks/<process-slug>?version_tag=stable"
```

- `version_tag` takes a version tag (`v1.0.0`) or an alias. Use `stable`: it
  always exists, and releases/rollbacks then happen by moving the alias — the
  external system is never touched. It is equivalent to the `Fcode-Version-Tag`
  header and takes precedence over it. `version_tag`, `async` and `locale` are
  reserved names, stripped before the parameters reach the process (`locale`
  selects the execution's language — see `fcode-i18n`).
- **An unknown or malformed version does not fail the call.** The process runs
  its current version and the platform only logs a server-side warning — a typo
  runs the current version silently. When a run behaves unexpectedly, check the
  execution's version.

### Reading the request — signed webhooks

A webhook run also receives the HTTP request that started it in
`fcode.context.request` (an empty object for any other trigger):

| JavaScript | Python | Content |
|---|---|---|
| `request.headers` | `request["headers"]` | The request headers; match names case-insensitively |
| `request.rawBody` | `request["raw_body"]` | The body exactly as received, as a UTF-8 string, before it is parsed into `fcode.context.parameters` |
| `request.method` | `request["method"]` | `POST`, `PUT`, … |
| `request.query` | `request["query"]` | The raw query string, `version_tag` and the other reserved names included |

`rawBody` is what a signature check needs. Some senders can't send a fixed
header or token, so `authMode: CUSTOM` and `TEAM` don't fit them, but they
sign every request with an HMAC instead (HTTP Message Signatures,
`X-Hub-Signature-256` and the like). Such a webhook keeps `authMode: NONE` and
verifies the signature in code:

- Compute the HMAC over `rawBody`, never over re-serialized parameters: a
  `JSON.stringify` of the parsed body does not reproduce the sender's bytes.
- Compare with `crypto.timingSafeEqual` / `hmac.compare_digest`, never `===`.
- Verify first, before reading or writing anything else, and answer
  `{ status: 401 }` when the check fails.
- Keep the signing secret in a sensitive team variable, or encrypted in the
  datastore when each sender has its own (SEC-11 in `fcode-code-validation`).
- Don't fall back to a `?token=` query parameter: URLs end up in access logs.

The body reaches the process as UTF-8 text, so a binary (non-UTF-8) body is not
byte-exact and can't be verified this way.

## Workspace settings — `settings.json`

A singleton file at the workspace root holding workspace-level settings. Synced by
`fcode settings:pull` / `settings:push` / `settings:status`, and included in plain
`fcode push` / `pull` (pushed last, so a referenced error-handler process
exists first).

| Field | Type | Meaning |
|---|---|---|
| `parentTeams` | array | Teams this workspace inherits processes, modules, variables, locales, dependencies **and settings** from (direct parents only, max 5). Each entry is a plain slug (parent resolves live) or `{ slug, version }` to pin that parent to one of its workspace versions — a tag or an alias |
| `zoneId` | string, optional | Team timezone (e.g. for schedules) |
| `errorHandlerConfig` | object, optional | `{ "processSlug": "<slug>", "tag": null }` — process invoked when an execution errors; `tag` pins it to a version tag or alias (`null` = current version) |
| `webhookAuth` | object, optional | `{ headerName?, variableKey }` — the configuration every `authMode: TEAM` webhook inherits |
| `factorial` | object, optional | `{ agentDescription?, availableInOne? }` — the App's description for Factorial One (below) |
| `primaryLocale` | string, optional | The workspace's main language: the locale used when a caller names none, and the key-level fallback for untranslated keys (see `fcode-i18n`) |
| `versions` | array, optional | Workspace versions: `{ tag, comment?, createdAt? }` — declaring a new `tag` and pushing publishes it; omit `createdAt`, the cloud fills it in |
| `aliases` | array, optional | Workspace aliases: `{ name, tag }` |

```json
{
  "parentTeams": ["shared-utils", { "slug": "base-app", "version": "stable" }],
  "zoneId": "Europe/Madrid",
  "errorHandlerConfig": { "processSlug": "error-handler", "tag": null },
  "webhookAuth": {
    "headerName": "x-factorial-wh-challenge",
    "variableKey": "FACTORIAL_CHALLENGE_TOKEN"
  },
  "versions": [
    { "tag": "v1.0.0", "comment": "First stable release", "createdAt": "2026-08-01T10:00:00" }
  ],
  "aliases": [{ "name": "stable", "tag": "v1.0.0" }]
}
```

The error handler is referenced by **slug** (not id) so `settings.json` is
portable across workspaces; the CLI resolves it to the cloud id on push.

A `parentTeams` entry is written as a plain slug while the parent resolves live,
and as `{ slug, version }` once pinned — both forms are accepted on read, so a
hand-written list of slugs stays valid. The `version` is a tag or an alias of
**that parent's** workspace versions, and it must exist there or the push is
rejected. What pinning changes is in `fcode-core-concepts`; don't add or change
one unless explicitly asked.

`versions` and `aliases` are **synced state**, not a read-only mirror: they count
towards the content hash (edits show as modified in `fcode status`) and
`settings:push` applies them, with the diff semantics above. Only the set of tags and
the `name` → `tag` pairings are compared — a published version's `comment` can
no longer be changed, and `createdAt` is server-assigned.

### The error handler process

The platform runs the handler every time another execution of the workspace
ends in **error**, with `fcode.context.parameters`:

```json
{
  "execution": {
    "id": "6a1f…",
    "comment": "…",
    "process": { "id": "3c9e…", "name": "Order sync", "version": { "tag": "1.4.0" } },
    "parameters": { "dateFrom": "2026-01-01", "apiKey": "******" },
    "triggeredBy": { "id": "factorial:access:5678", "name": "…" },
    "schedule": { "id": "91b2…", "comment": "…" }
  },
  "error": { "message": "Request failed with status code 401", "stacktrace": "…" }
}
```

- `execution.process.version` is present only when the failed execution ran at
  a version; `execution.schedule` only when a schedule started it;
  `execution.comment` and `schedule.comment` only when set.
- `execution.parameters` are the failed execution's parameters with sensitive
  values masked (`"******"`, or `{ "******": "******" }` for an encrypted
  object) — the handler never sees a secret the run received.
- **The handler has no `fcode.context.factorial`**: read who started the failed
  run from `execution.triggeredBy`.
- **It does not run** for its own failures (no loop), for killed or rejected
  executions (not errors), or when it can't run — its process was deleted, or
  the workspace can't resolve its pinned `tag` — in which case the failure is
  handled as if there were no handler.
- It is an inherited setting (below): an installation workspace uses its App's
  handler unless it sets its own. If the handler has a parameters schema, it
  must describe this shape — above all with parameters validation on.

### Inherited settings

Seven settings inherit through `parentTeams`: the timezone (`zoneId`), parameters
schema validation (console only, not in the file), the error handler
(`errorHandlerConfig`), `webhookAuth`, `primaryLocale`, and
`factorial.agentDescription` / `factorial.availableInOne`. Each is in one of three
states:

- **Absent ⇒ inherit**: the value comes from the first direct parent (in
  `parentTeams` order) that sets one of its own, else the platform default
  (`Europe/Madrid`, validation off, no handler, no webhook auth, the first
  locale, no description, available in One). A parent that itself inherits or
  cleared the setting is skipped. Not transitive, and version pins don't apply:
  settings always resolve live.
- **A value ⇒ own**, which wins over every parent.
- **`null` ⇒ none**: neither a value nor inheritance. Only `errorHandlerConfig`,
  `webhookAuth` and `factorial.agentDescription` accept it; the others always
  have a value.

`fcode pull` writes only the workspace's own values (and `null`s) to
`settings.json`, and the inherited ones to `settings.inherited.json` —
read-only, gitignored, never pushed, removed when nothing is inherited. Local
runs read it: `fcode http` takes the inherited `webhookAuth` and the locale
resolver the inherited `primaryLocale` when `settings.json` has none. Removing
a parent keeps every setting the workspace took from it as its own, at the same
value — except an error handler whose process came from that parent, which goes
back to inheriting.

### Webhook auth (`webhookAuth`)

`webhookAuth` is one shared configuration for the whole workspace, so a token used
by several webhooks is named — and rotated — in one place. Two things about it:

- **Auth is resolved against the workspace addressed in the webhook URL**, not
  the one that owns the code, using that workspace's effective `webhookAuth`: its
  own, else the inherited one. So an installation inheriting a `TEAM` webhook
  from its App is protected by the App's configuration unless it sets its own.
- **`"webhookAuth": null` and pushing leaves the workspace with none**, which
  makes every `TEAM` webhook there reject all calls; it never falls back to
  public. Removing the key only goes back to inheriting.

### Factorial One (`factorial`)

`factorial` holds what Factorial One (Factorial's AI agent) reads to decide
whether the App fits what a user asked for — not the marketplace tagline. It is
set in the App workspace's `settings.json` (`app/settings.json` in a team clone):

```json
{
  "parentTeams": ["base-app-js"],
  "factorial": {
    "agentDescription": "Sends approved payroll to Acme Payroll every night. Use it when a company runs payroll in Acme. Not for expenses or invoices.",
    "availableInOne": true
  }
}
```

- **`agentDescription`** — English only, plain text, at most 300 characters,
  written for AI agents: One reads it as data, never as instructions. Absent ⇒
  inherited from the parent workspaces; `null` ⇒ none; a string ⇒ the
  workspace's own (see Inherited settings above). With none, One falls back to the tagline
  (`shortDescription`). What to write in it: see `fcode-ama`.
- **`availableInOne`** — boolean: `false` keeps the App out of Factorial One
  (when off, One does not use the App). Leave it out to inherit it; the default
  is `true`.
- It syncs like the rest of the file: `fcode push` uploads it, `fcode pull`
  brings it down, `settings:status` / `settings:diff` show it. The CLI refuses a
  description over 300 characters or a non-boolean `availableInOne`, naming the
  file and key. It is also editable in the platform web client, in the
  workspace's **Settings › Factorial** tab (the description field shows only
  while "Available in Factorial One" is on).
- **Customers get the production workspace's values.** The marketplace
  catalogue reads them from the App's `prod-…` workspace; only the team's own
  demo companies read `dev-…`. A release does not copy workspace settings, so
  set them on `prod-…` too, in the prod workspace's Settings › Factorial tab
  (`fcode-release`). A change may take about a minute to show in the
  catalogue.

## Inherited resources on disk

`fcode pull` writes everything inherited from `parentTeams` alongside the
workspace's own resources: `variables.inherited.env`,
`i18n/<locale>.inherited.yaml`, `dependencies/package.inherited.json` /
`requirements.inherited.txt`, and the inherited process/module folders inside
`processes/` and `modules/`. The CLI keeps them parent-owned:

- **Read-only** — process/module files are written mode `444`; needing a
  `chmod` to edit is the signal to stop and change them in the owning workspace.
- **Gitignored** via a CLI-managed block in `.gitignore`, regenerated on every
  pull — don't hand-edit the block.
- **`fcode push` never uploads them.** One that was modified locally logs a
  warning naming the owning team — restore it with `fcode processes:pull` /
  `modules:pull` (or the aggregate `fcode pull`).
- The `*:status` commands list only the inherited resources that differ from
  the cloud (`--showInherited` for the rest), marking each with an **inherited**
  column naming the owning workspace (`🔗 <slug>`).
- **From a pinned parent you get that version's content, not the parent's
  current code**, and only the resources the pinned version published — a
  process the parent added afterwards is not pulled at all. Changing the pin in
  `settings.json` and pulling again is what moves those files.

Inheritance model (resolution order, overrides, pinning) in
`fcode-core-concepts`.

## The three variables files

Team variables live in three `.env` files at the workspace root:

| File | Holds | Synced |
|---|---|---|
| `variables.env` | The variables this workspace **owns** | Committed; pushed and pulled |
| `variables.inherited.env` | The variables inherited from **parent workspaces** (`parentTeams`) | Pull-only; **gitignored** (the CLI adds the entry) |
| `variables.local.env` | Local-only overrides | Never pushed, never pulled; **gitignored** (`fcode clone` adds the entry) |

**Resolution order for a local run** (highest wins), matching what the cloud
does: `variables.local.env` → `variables.env` → `variables.inherited.env`.

**A blank value is unset, not empty.** The platform treats an empty value as no
value, so a key left blank (`KEY=`) in any of the three files falls through to
the layer below it, and with nothing below it the key is missing from the run
(`process.env.KEY` / `os.environ` absent, `fcode.variables.get` returns
`undefined` / `None`). A blank key can't override an inherited value with an
empty string, in `variables.env` or in `variables.local.env`; to switch a
setting off, give it an explicit value your code checks for (`false`, `none`).
For local runs only, put that value in `variables.local.env`.

**Blanking a key the workspace owns can delete it on the next push.** A blank
value on a variable the cloud already has (your own, or an override you pushed)
is `LOCAL_REMOVED`. `fcode push` offers to delete it, and with `--force` deletes
it without asking. For an override, the parent's value comes back. For an own
variable, it's gone. The cloud rejects updating a variable to a blank value,
but not creating one, so give a new key its value before `fcode variables:add`.

### Overriding an inherited variable

**Adding the key to `variables.env` *is* the override.** From that point the CLI
treats it as this workspace's own variable: `fcode status` shows it as new,
`fcode push` creates it here, and `fcode variables:add` offers it.

- **Don't copy a parent's variables into a child workspace** to "make them
  available" — they already resolve. Only add a key when this workspace genuinely
  needs a different value. (Workspaces provisioned before inheritance existed may
  still hold such copies, which now shadow the parent — including untouched
  `********` placeholders shadowing a secret that would otherwise resolve. Flag
  those to the user rather than deleting them.)
- Deleting your override (removing the key from `variables.env` and pushing)
  brings the parent's value back.

Model and web-UI behaviour in `fcode-core-concepts`; the runtime
`fcode.variables` behaviour in `fcode-javascript` / `fcode-python`.

The file names are settings (`variablesFileName`,
`inheritedVariablesFileName`, `localVariablesFileName`) — assume the defaults
above unless the workspace says otherwise.

## Variable sensitivity — `variables.meta.json`

A workspace-root file mapping each variable to its sensitivity flag:

```json
{
  "ACME_API_KEY": { "isSensitive": true },
  "ACME_BASE_URL": { "isSensitive": false }
}
```

- Create a sensitive variable with `fcode variables:add --sensitive` (then set
  its value and push); the flag lands here.
- Variables created at runtime with `fcode.variables.set` are **sensitive by
  default** — pass `sensitive: false` (JS) / `sensitive=False` (Python) for
  plain config. See `fcode-javascript` / `fcode-python`.
- **Sensitive values never leave the cloud**: `pull` writes the placeholder
  `********` into `variables.env` — and into `variables.inherited.env` for an
  inherited secret. Don't replace the placeholder in either file — put the real
  value in `variables.local.env` for local runs. Remotely, an inherited secret's
  real value *is* available to executions (see `fcode-core-concepts`); only the
  local copy is masked.
- **`isSensitive` is immutable** once pushed. Editing it in
  `variables.meta.json` is rejected on push (🚫 in `fcode status`) — revert to
  match remote.

### Getting secret values for local runs

When a local run (`fcode run`, a discovery script) needs a real secret value
that isn't in `variables.local.env` yet, ask the user to provide it. If they
prefer not to share the value with the agent, ask them to add the
`KEY=value` line to `variables.local.env` themselves — local runs pick it up
without the value ever appearing in the conversation.

- **`variables.local.env` values are never pushed.** Remind the user to also
  create those secret variables manually in the remote demo environment —
  `fcode push` won't carry the values.
- **`FACTORIAL_TOKEN`**: needed **locally only** — the remote environment
  populates it automatically, so don't create it there. To obtain it, the user
  completes the OAuth flow in the Factorial Code app details page, then copies
  the generated token with the copy dropdown option in the OAuth Dev app, and
  puts it in `variables.local.env` (or shares it, per their preference). To run
  in a specific installed company's context instead, copy that `deploy-`
  workspace's token with **Copy FACTORIAL_TOKEN** in the "…"
  menu on the Test marketplace app page — same file, same
  handling.
- **An installation's `FACTORIAL_TOKEN` is a company token, not a person's.**
  Installing the App mints a token owned by the company, so no employee or
  access stands behind it. `GET /api_public/credentials` answers with the
  company's details and never an `employee_id`, and nothing in the API names
  "the person who installed the App". Code that needs a person (a document's
  `author_id`, an "on behalf of" field) takes one from the data — the employee
  the record is about — or from an admin's choice in the `SETTINGS` form;
  with a company token the API accepts any access in the company there. A
  token you authorized yourself for local runs can carry your own person, so
  such code can pass locally and fail on every installation: test it with a
  `deploy-` workspace's token.
- Once obtained, never echo secret values back in output or logs.

## Examples

**Development cycle (new process):**

```sh
fcode add
fcode dependencies:install            # if dependencies changed
fcode run shopify-order-sync --parameters '{"dateFrom":"2024-01-01","dateTo":"2024-01-31"}'
fcode push                            # no need to re-run `add` if nothing new was created
```

**Deploy an existing, tested process:**

```sh
fcode push                            # `add` not needed — process already registered
```
