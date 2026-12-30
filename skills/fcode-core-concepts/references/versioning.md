# Versioning and aliases — how executions resolve a version

Reference for `fcode-core-concepts`. What a workspace version and the `stable` alias are is in `SKILL.md`; this file has how an execution at a version resolves modules, locales, parents and sub-processes, why imports and `fcode.i18n` calls are written without a version, what else a version pins (each process's exposure to Factorial and four workspace settings), aliases and rollback, deleting a version, and protected versions.

A workspace version snapshots the source exactly as written: imports,
`fcode.i18n` calls and form schema tokens are never rewritten. What makes a release reproducible is how an **execution at
that version** (a tag, or an alias such as `stable`) reads them:

- The workspace's **own** modules and locales resolve at that version, at every
  nesting level (a module imported by a module, an `fcode.i18n` call inside a
  module). A module the version does not contain is looked up in the parents;
  a locale the version does not contain contributes nothing of its own.
- **Parent workspaces** keep following their parent-link version pin, or their
  current content when the link is not pinned. An inherited process run at the
  executing workspace's version resolves the same way.
- A form or action schema served at a version resolves its `fcode.i18n` tokens
  at that version.
- When the workspace has no version under that tag, only its **own modules and
  locales** fall back to their current content. A process published on its own
  under that tag still runs its own snapshot, and parents still follow their
  pin. Executions without a version read everything live.
- **Sub-processes do not inherit the version.** `fcode.processes.run("b")` runs
  `b` live unless the call passes `tag` (`{ tag: "stable" }`). A released
  process that calls another one without `tag` runs that process's working
  copy after the next push. Keep passing `tag` to sub-process runs: the
  "no version" rule is for imports and `fcode.i18n` only.

So **write imports and `fcode.i18n` calls without a version** — your code then
follows the version it runs at, and a release needs no source change. The
explicit version argument (`fcode.import("m", "v1")`, `{ version: ... }`) still
works only so old snapshots keep running; never write it. Inside a module
imported with an explicit version, its own bare imports and `fcode.i18n` calls
follow the caller's execution version, not the module's tag.

A version pins more than code. For **every process** it keeps the
`factorial` block as it was when published (field meanings in
`fcode-factorial-actions`):

- the master `enabled` switch, `awaitResult` and `requiredPolicies`;
- `uiTrigger` (switch, location, label, icon), `form` (switch, `public`,
  `appTool`, `title`), `agentTool` and `backend`;
- the legacy `uiTrigger` / `form` mirrors (`form.enabled`, `form.authMode`),
  including a retired `form.appRole` an older App still carries.

It also keeps the process's `webhook` block: `enabled`, `allowedOrigins`,
`rateLimit`, `authMode` and, for `CUSTOM`, the header and the variable name
(never the token, which is a variable and stays live).

For the **workspace** it keeps four settings: `primaryLocale`,
`factorial.agentDescription`, `factorial.availableInOne` and
`errorHandlerConfig` — only the values the workspace sets itself; one it
leaves unset comes from the pinned workspace's other parents, or the default.

A version published before Factorial Code versioned these kept none of them,
and Factorial Code filled in what it could:

- **The four settings of a `prod-` workspace:** on every older version, with
  the values prod had at that moment.
- **Processes' `factorial` and `webhook` blocks, and any other workspace's
  settings:** only where nothing had changed since the version was published,
  in practice its latest version. A workspace pinned to any other older
  version reads them live, as before.

A workspace pinned to the version reads all of this from it, with that
version's code and translations. For an App that is every installation pinned
to `stable` on `prod-{appId}`, as new ones are: its buttons, labels, forms,
Factorial One tools, required policies, lifecycle forms, webhooks (on/off and
how calls authenticate), agent description, availability in One, primary
locale and error handler come from the stable version. A process or entry point a later version adds does not reach it, and
one a later version turns off stays on, until the pin moves. An action, a
public form, a webhook or a process listing served at a tag or alias reads
that version's too — a webhook called at an old tag answers as that tag
published it, even after the live one is closed. So **changing these in `prod-{appId}` does not reach
a pinned installation**; they change when a release carrying them becomes
stable (the release flow is in `fcode-ama`). An installation that inherits
`prod-{appId}` unpinned (Live) reads all of it live, code included, so the same
change reaches it at once.

Still **live**, whatever version runs: variables; a process's rate limits (not
its `webhook.rateLimit`) and execution timeout; and the other workspace settings (timezone,
required locales, parameters validation, `webhookAuth`, parent teams). They
decide how the platform runs, protects and connects the workspace, and some
must change at once (rotating a webhook token, which is a variable). A version published
before the platform kept exposure and settings has none, and a workspace
pinned to it still reads the current ones; publishing a new version and
making it stable pins them.

A **version alias** is a movable pointer to a version. The `stable` alias
always exists and points at the workspace's stable version. Webhooks, forms and
schedules accept an alias wherever they accept a tag, so
moving `stable` to another version re-points the whole workspace in one
operation — **rollout and rollback are a single alias change**. Always pin
external consumers (webhook URLs) to `stable`; how in `fcode-cli`.

Two consequences of that model:

- **`fcode push` never affects consumers pinned to `stable`.** Pushing updates
  the current (unversioned) code; pinned consumers keep running the released
  version until the alias moves.
- **Deleting a workspace version cascades** — every owned process, module,
  locale and dependency version carrying the tag is deleted, together with the
  aliases, executions, and schedules referencing them.
- **A version or alias another workspace pins is protected.** Deleting it is
  rejected, naming the workspaces that would break; they have to unpin first.
  Re-pointing an alias stays allowed — that is how a release is promoted.

An App or a global workspace (`base-app-js`) publishes versions and moves
`stable` through a release (`fcode-release`), also when the user asks for a
version explicitly. For any other workspace, versions are published and aliases
linked from the web UI (team settings → **Versions** tab). The CLI equivalents (`fcode settings:versions:*` /
`settings:aliases:*`) are documented in `fcode-cli` — don't create versions or move
`stable` unless explicitly asked.

A **version tag** (`v1.0.0`) is unrelated to `metadata.json` `tags` — those are
process labels (used e.g. for MCP-tool exposure, see `fcode-agent`).
