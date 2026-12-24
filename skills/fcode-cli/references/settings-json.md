# Workspace settings — `settings.json`, versions and aliases

Reference for `fcode-cli`: every field of the workspace `settings.json` (`parentTeams`, `zoneId`, `errorHandlerConfig`, `webhookAuth`, `factorial`, `primaryLocale`, `requiredLocales`, `versions`, `aliases`), the error handler process and its parameters, inherited settings and `settings.inherited.json`, the Factorial One description, and the `settings:*`, `settings:versions:*` and `settings:aliases:*` commands that publish workspace versions and move the `stable` alias.

## Fields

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
| `factorial` | object, optional | `{ agentDescription?, availableInOne?, integration? }` — the App's description for Factorial One, and an integration App's catalogue (both below) |
| `primaryLocale` | string, optional | The workspace's main language: the locale used when a caller names none, and the key-level fallback for untranslated keys (see `fcode-i18n`) |
| `requiredLocales` | array of strings, optional | The locales every App release must translate its copy into before it can be promoted, at most 100 (see `fcode-i18n` §Choosing the App's languages); `null` or `[]` for none. Ask the user which languages before setting it |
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
`settings:push` applies them, with the diff semantics in `settings:pull` / `settings:push` / `settings:status` below. Only the set of tags and
the `name` → `tag` pairings are compared — a published version's `comment` can
no longer be changed, and `createdAt` is server-assigned.

## The error handler process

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
- It is an inherited and versioned setting (below): an installation workspace
  uses the handler its App's stable version published unless it sets its
  own. Set an App's handler in `dev-…`; how a release carries it into
  `prod-…`, and when it refuses to, is in `fcode-ama`. If the handler has a parameters schema, it
  must describe this shape — above all with parameters validation on.

## Inherited settings

Eight settings inherit through `parentTeams`: the timezone (`zoneId`), parameters
schema validation (console only, not in the file), the error handler
(`errorHandlerConfig`), `webhookAuth`, `primaryLocale`, `requiredLocales`, and
`factorial.agentDescription` / `factorial.availableInOne`. Each is in one of three
states:

- **Absent ⇒ inherit**: the value comes from the first direct parent (in
  `parentTeams` order) that sets one of its own, else the platform default
  (`Europe/Madrid`, validation off, no handler, no webhook auth, the first
  locale, no required locales, no description, available in One). A parent that itself inherits or
  cleared the setting is skipped. Not transitive. A pinned parent answers the
  four versioned settings below with the values its version published; the
  others always resolve live.
- **A value ⇒ own**, which wins over every parent.
- **`null` ⇒ none**: neither a value nor inheritance. Only `errorHandlerConfig`,
  `webhookAuth`, `requiredLocales` (where `[]` means the same) and
  `factorial.agentDescription` accept it; the others always have a value.

`fcode pull` writes only the workspace's own values (and `null`s) to
`settings.json`, and the inherited ones to `settings.inherited.json` —
read-only, gitignored, never pushed, removed when nothing is inherited. Local
runs read it: `fcode http` takes the inherited `webhookAuth` and the locale
resolver the inherited `primaryLocale` when `settings.json` has none. Removing
a parent keeps every setting the workspace took from it as its own, at the same
value — except an error handler whose process came from that parent, which goes
back to inheriting.

**Versioned settings.** `primaryLocale`, `errorHandlerConfig`,
`factorial.agentDescription` and `factorial.availableInOne` are published
with each workspace version — only the workspace's own values — and a
workspace pinned to that version reads them from it (model in
`fcode-core-concepts`). For an App, edit them in `dev-…` and push: a release
copies them into `prod-…` (`fcode-ama`), and installations get them when that
release is stable. The others are not versioned and act at once where they
are set, so production's are set in `prod-…` itself, except an integration
App's catalogue, which ships with the release (below).

## Factorial One (`factorial`)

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
- **Set them in `dev-…`; customers get them with the stable release.** Both
  are versioned settings (above): a release copies them into `prod-…`, and
  the marketplace catalogue and Factorial One read them from the version the
  stable release published — only the team's own demo companies read `dev-…`
  live. Editing them in `prod-…` changes nothing for customers and is
  overwritten by the next release. A change may take about a minute to show
  in the catalogue once its release is stable.

## The integration catalogue (`factorial.integration`)

An App built on `base-integration-app` declares what it syncs here: one
capability per data type, each with a direction, a mode and its syncable types.

```json
{
  "parentTeams": ["base-integration-app-js"],
  "factorial": {
    "integration": {
      "schemaVersion": 1,
      "capabilities": [
        { "direction": "outbound", "mode": "file", "syncableTypes": [{ "type": "compensations/compensation" }] },
        { "direction": "inbound", "mode": "api", "syncableTypes": [{ "type": "expenses/expense" }] },
        { "direction": "inbound", "mode": "api", "processor": "factorial_code", "syncableTypes": [{ "type": "finance/vendor" }] }
      ]
    }
  }
}
```

- **An outbound `mode` must match the code**: `api` for an `ApiSync` class,
  `file` for a `FileSync` one (`fcode-examples`). It tells Factorial how to
  start and show the sync, and never changes what the code does: change both
  together. An inbound capability is always `api`.
- **All of an App's exports share one `mode`.** Factorial reads a single one per
  App, so with a mix some exports run in the wrong mode. `fcode push` does not
  check it.
- **Take each `type` from a list, never from the code.** Some differ from the
  resource the class reads: worked time is `employee_updates/worked_time` here
  and `attendance/worked_time` there. Exports: the "Catalogue type" column in
  `fcode-examples` `references/integration-acme.md`. Imports: the registered
  types in its `references/integration-inbound.md`. `fcode push` checks only the
  shape, and Factorial skips a capability with a type it doesn't know: the sync
  never shows up and nothing says why.
- **Vendor and tax code imports need `"processor": "factorial_code"`.** Factorial
  has a page that starts them, and without it an inbound capability is taken as
  started by the App, so Factorial never calls the App. Leave `processor` out of
  every other capability.
- **An App created in the dashboard as an integrations-framework App starts
  with one**, from the data types and the mode picked there. Run
  `fcode settings:pull` to get it before writing one by hand.
- **It is also edited in the console**, in the development workspace's
  **Settings › Integrations framework** tab. When the user changed something
  there, run `fcode settings:pull` before you edit `settings.json`: a push
  uploads the whole file.
- **Never inherited.** Absent leaves the cloud workspace's as it is; `null`
  removes it.
- **Set it only in `dev-…`.** Unlike the variables, it ships with the release:
  a candidate takes the catalogue the development workspace has when it is
  tagged. Factorial never reads the one of `prod-…`. Customers get the catalogue
  of the App's `stable` release; the team's demo companies read `dev-…` live.
- Declaring a capability does not register the integration with Factorial, which
  is still needed before its first sync run (`fcode-ama`).

Every other field and limit:
`https://code.factorialhr.com/docs/cli#declare-an-integration-apps-catalogue`.

## `fcode settings:pull` / `settings:push` / `settings:status`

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

**When the settings changed on both sides, `settings:push` asks before
replacing the cloud's**; with no terminal to answer it leaves them as they are
and exits 1. Show the user `fcode settings:diff`, then run
`fcode settings:pull --force` and redo the local change. `settings:push --force`
discards what someone saved in the cloud and deletes the versions and aliases
missing from the file, a release's included: only with explicit user
confirmation. When only versions or aliases changed in the cloud, as after a
release, the push keeps them and uploads the settings without asking; run
`fcode settings:pull` to get them into the file.

## `fcode settings:versions:*` / `fcode settings:aliases:*`

Workspace versioning publishes a version of the **whole workspace**: every
process, module and locale the team owns gets a version with the same tag. The
source is snapshotted as written; executions at the tag resolve the workspace's
own modules and locales at it (model in `fcode-core-concepts`).

**An App and a global workspace** (a shared base such as `base-app-js`) publish
versions through a release: `fcode releases:request`, then review and promotion
in the dashboard (`fcode-release`). Don't use the commands below for them: they
skip the review.

For any other workspace, versions are published from the web UI (team settings →
**Versions** tab). These commands are the imperative equivalent, and editing
`settings.json`'s `versions` / `aliases` then pushing is the declarative one.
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
- **What each version pins is pulled read-only, never pushed.**
  - `fcode settings:pull` writes `versions/<tag>/settings.json` at the
    workspace root with the workspace settings that version pins. Its shape
    is the root file's: `primaryLocale`, `errorHandlerConfig` by slug,
    `factorial.agentDescription`, `factorial.availableInOne`. An unset key is
    left out, because it is inherited.
  - `fcode pull` writes `processes/<slug>/versions/<tag>/metadata.json` with
    the process's pinned `form`, `uiTrigger`, `factorial` and `webhook` blocks, and
    fills it into version folders pulled earlier.
  - A version published before these were pinned has neither file, and reads
    the current values.

  Read these files, not the live ones, to know what installations on that
  version see.
- **`settings:versions:delete` cascades**: every owned process, module, locale and
  dependency version with the tag is deleted, together with the aliases,
  executions, and schedules referencing them.
- **`settings:aliases:set` upserts** — it creates the alias or re-points an existing
  one on every owned entity that has the target tag published (entities without
  it are skipped and reported). Re-pointing `stable` at an older tag **is** the
  rollback: every consumer pinned to `stable` switches in one operation.
