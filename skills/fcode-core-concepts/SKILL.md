---
name: fcode-core-concepts
description: Factorial Code platform architecture and core concepts — processes, modules, execution context, variables, inheritance from parent workspaces, datastore, file storage, workspace structure, and naming conventions. Use when building, editing, or reasoning about any Factorial Code (fcode) process, module, or workspace; start here before writing process or module code.
license: MIT
metadata:
  category: factorial-code
---

# Factorial Code core concepts

Factorial Code (fcode) is an enterprise integration and automation platform.
You write **processes** (and reusable **modules**) in JavaScript or Python; the
platform handles sandboxing, dependencies, secrets, scheduling, and execution.

This skill is the mental model. For writing actual code, also use
`fcode-javascript` or `fcode-python`; for the CLI workflow, `fcode-cli`.

## Gotchas

These defy reasonable assumptions — get them wrong and the process breaks:

- **Datastore stores only strings and numbers.** Serialize objects with
  `JSON.stringify` / `json.dumps` before `set`, and parse on `get`.
- **Module files are named after their slug, not `index`/`main`.** A module
  lives at `modules/<slug>/<slug>.js` (or `.py`) — e.g.
  `modules/shopify-client/shopify-client.js`. **Never** `modules/<slug>/index.js`
  or `main.py` (those names are reserved for *process* entry files), and never
  put a module file directly under `modules/` without its own folder.
- **Never overwrite the whole `variables.env`.** Read it first and append/patch
  only the specific variable(s); rewriting the file drops every variable not in
  the new content and can break other processes.
- **Never edit inherited resources** (`variables.inherited.env`,
  `i18n/<locale>.inherited.yaml`, inherited processes/modules) — they are owned
  by parent workspaces and regenerated on every pull. Override a variable or
  locale key by defining it in this workspace's own file; edit processes and
  modules in the workspace that owns them.
- **Never hardcode or log secrets.** Use variables/env vars; mask or omit
  secrets from logs.
- **Sensitive data is only ever stored protected.** Sensitive data is any
  credential (API key, password, client secret, signing or webhook secret,
  private key), any OAuth access or refresh token or session cookie, and
  personal data (bank details, national IDs, salaries, health data). It goes
  in exactly one of two places: a **sensitive variable** (`isSensitive: true`)
  or a **datastore entry written with the encrypted flag**. A plain variable
  or a plain datastore `set` stores it in clear, and the release validation
  blocks the app. When unsure whether a value is sensitive, treat it as
  sensitive. Which place to use is in Datastore vs Storage below.
- **Runtimes are pinned:** JavaScript = **Node.js v22**, Python = **3.13**.
- **Syncing payroll, HR, worked-time or finance data with an external
  system is an integrations-framework use case, in either direction**: a
  push out of Factorial (a `record-sync` vertical and delivery mode) or an
  import into it (`InboundRecordSync`), even when that system is the
  customer's own API. The customer sees each item's outcome in Factorial.
  Recommend it over a hand-built design with polling and idempotency keys.
  The rule and the opt-in are in `fcode-ama`; the outbound and inbound
  examples are in `fcode-examples`.
- **Limits are fixed per workspace** — 12 h per execution, 50 concurrent
  executions, 50 req/s, 500 KB return value, 50 KB per datastore entry. Raising
  one means asking us, not changing a plan. See Plans & limits.

## Key concepts

| Concept | What it is | Key point |
|---|---|---|
| **Process** | The unit of execution (business logic) | Defines input parameters, returns structured results |
| **Module** | Reusable code library | Shared across processes, can be versioned |
| **Workspace version** | One tag (e.g. `v1.0.0`) published on every process, module and locale the team owns, with each process's exposure to Factorial and four workspace settings | Published from the web UI; retrying the same tag is safe |
| **Version alias** | Movable pointer to a version | `stable` always exists — pin consumers to it; moving it is rollout/rollback |
| **Variables** | Configuration & secrets | Env vars; inherited from parent workspaces; never hardcode secrets |
| **Datastore** | Persistent key-value store | **Strings and numbers only**; sensitive values must be written encrypted |
| **Storage** | File storage | Binary files, documents, large payloads |
| **Locales** | Per-language translation files (`i18n/<locale>.yaml`) | Resolved by `fcode.i18n`; inherited key by key from parents — see `fcode-i18n` |
| **Email** | Built-in transactional email | `fcode.sendMail` / `send_mail`; no SMTP setup, credentials live in the manager; file attachments up to 10 MB per email |

### Processes

The basic unit of execution, in JavaScript (`index.js`) or Python (`main.py`).
Processes may declare input parameters via JSON Schema (`parametersSchema.json`,
see `fcode-json-schema`) and read them through `fcode.context.parameters`.
Return structured JSON; for webhook-style responses return
`{ status, headers, body }`.

### Modules

Reusable libraries shared across processes — use them to avoid duplication,
encapsulate API clients/integrations, keep process code small, and support
versioning. See the module-naming gotcha above.

### Execution context

Each process runs isolated, with access to:

- **Input parameters**: `fcode.context.parameters`
- **Environment variables**: `process.env.*` / `os.getenv(...)` (or `fcode.env.*`)
- **Execution metadata**: `fcode.execution.*`
- **Request data** (webhooks): request body/headers when applicable

### Variables (configuration & secrets)

Store base URLs, timeouts, API keys, and tokens as variables (never hardcode).
`variables.env` holds team variables (`KEY=VALUE`); `variables.local.env` holds
local-only overrides. See the overwrite gotcha above.

`variables.meta.json` marks each variable's `isSensitive` flag. Sensitive
values never leave the cloud — locally they appear as a `********` placeholder
in `variables.env`; put real values in `variables.local.env`. Details in
`fcode-cli`.

When a secret's real value is needed for local runs, ask the user for it — or
have them put it in `variables.local.env` themselves if they prefer not to
share it. `FACTORIAL_TOKEN` comes from the OAuth flow in the Factorial Code app
details page and is only needed locally (auto-populated remotely); procedure in
`fcode-cli`.

A team variable is also how a webhook is protected: the process names the
variable holding the token it expects, and callers send that value as
`Authorization: Bearer <token>`. Only the variable *name* is stored with the
process, so the token stays out of exports and out of committed files.

Read them at runtime via `fcode.env.*`. To create/update/delete them
programmatically from a process, use the `fcode.variables` helper
(`set`/`get`/`list`/`delete`) — scoped to your team, no API token needed. See
`fcode-javascript` / `fcode-python`.

### Inheritance from parent workspaces

A workspace uses the **processes, modules, variables, i18n locales, and
dependencies** of its `parentTeams` parents as if they were its own.
Resolution is the same for all of them: the workspace first, then its
**direct** parents in the order they are configured, capped at 5 — so it is
**not transitive** (a grandparent's resources don't reach a grandchild).

In short — the full rules, and how a pin works, are in `references/inheritance.md`:

- **Inherited resources are read-only where they're inherited** — read, call and
  import them freely, but change them in the workspace that owns them.
- **Variables, locales and dependencies are overridden by redefining them
  locally**, key by key (package by package); processes and modules have no
  override. Don't re-create a parent's variables in a child — they already
  resolve.
- **Secrets inherit too, and their real values reach the sandbox**; locally they
  are the `********` placeholder.
- **Eight workspace settings inherit** (timezone, parameters validation, error
  handler, `webhookAuth`, primary locale, required locales, agent description,
  Available in Factorial One) unless the workspace sets or clears them.
- **A parent link can be pinned** to a tag or alias of that parent's workspace
  versions; then the child gets that release, not the parent's working copy.
  Don't add or change a pin unless explicitly asked.

On-disk layout, gitignoring, and push/pull behaviour of inherited resources are
in `fcode-cli`.

### Schedules

Run a process on a cron or one-off date/time. Manage schedules from process code
with the `fcode.schedule` helper (`create`/`list`/`get`/`update`/`pause`/
`resume`/`delete`/`deleteForProcess`) — same out-of-the-box auth as the other
helpers. See `fcode-javascript` / `fcode-python`.

### Datastore vs Storage

- **Datastore** — persistent key-value state across runs (last-run timestamps,
  cursors, dedup IDs, small caches). It belongs to one workspace: each
  installation has its own, and no other app reads it (to share data between
  apps, see Shared data below). Strings/numbers only. A value can be
  encrypted at rest with a key owned by the workspace by passing `true` as the
  third argument of `set`; reading it back is transparent. That is where a
  secret the process itself must persist between runs (an OAuth token it
  obtained) belongs — see `fcode-javascript` / `fcode-python`.
- **Where a secret goes.** One credential for the whole workspace that an
  admin or the developer sets (a vendor API key, a client secret, a webhook
  signing secret) is a sensitive variable. Secrets the process obtains and
  keeps by itself, especially one per user, employee or connection (OAuth
  tokens, refresh tokens that rotate), are encrypted datastore entries.
- **Encryption is per write, and only the value is encrypted.** Every `set`
  of a sensitive value passes the flag, including the write that refreshes a
  token: a later plain `set` on the same key stores it in clear again. A JSON
  object that holds a secret among other fields is encrypted as a whole, or
  the secret moves to its own encrypted entry. Entry keys are never
  encrypted, so a key never contains a token, an email or another personal
  value; use an opaque id.
- **Keys built from outside data** (a file path, a URL, a vendor id) can break
  the key rule in Plans & limits: use a hash of that data as the key, and keep
  the original in the entry if you need it back. Personal data still needs an
  opaque id, since a hash of an email can be guessed.
- **Pass a key as it is, never percent-encoded.** `fcode.datastore` encodes it,
  and refuses one that already looks encoded (`a%2Fb`).
- **A `keys()` pattern accepts fewer characters than a key**: up to 64 letters,
  digits, `-`, `_`, `.`, `*` and `?`. Match `:` and other symbols with `?`, which
  also matches anything else (`user?1` finds `user:1` and `user-1`), so check the
  keys it returns before deleting them. Match an accented letter with `*`.
- **Single-use values** (login tickets, one-time codes, invitations) are read
  with `getAndDelete` (`get_and_delete` in Python), which is atomic: of
  several simultaneous executions one gets the value and the rest get
  `null` / `None`. `get` followed by `del` lets two executions use the same
  value. Never read such a key with `get`, and if the call throws, treat the
  value as used and issue a new one. Over REST and the SDK an encrypted entry
  is refused and kept, since only a process can read it.
  - Make the ticket long and random, and use its SHA-256 hash in the key,
    never the ticket itself. A short code can be guessed from its hash.
  - Call `expire(key, seconds)` right after `set`, or an unused ticket stays
    valid forever. Local runs don't have `expire`.
- **Storage** — files that don't belong in datastore (reports, exports, images,
  PDFs, data extracts).

### Shared data and common apps

When several apps of one company need the same data (a Social Security
certificate, the settings of an accounting tool), the company enters it once,
in a **common app**, and the other apps use it. The data belongs to the
company, not to one installation.

| Term | What it is |
|---|---|
| **Common app** | The app that shares data: the data is stored under it, usually from its own forms. An app needs no setting to be one |
| **Related app** | An app that declares the common app as a **required app**: it is installed after it and reads and writes the data it shares |

- **Requiring the app is what gives access.** There is nothing else to declare
  or grant: add the common app to the related app's required apps and its code
  can read and write; remove it and the access ends, with the data kept.
- **Removing one of several required apps gives no clear error.**
  `fcode.datastore.required` goes on with the apps that are left: an entry of the
  removed one reads as an empty string, or as the entry another app has under the
  same key, and a write of that key goes to the apps that are left. Only a write
  of a key that none of several has is refused. Look in the code for every key of
  the removed app instead of waiting for errors.
- **Only between apps of the same development team.** An app cannot require one
  of another team, with no exception, and an app linked to another by a
  requirement cannot be transferred to another team.
- **The code says whose data it uses** (`fcode-javascript` / `fcode-python`),
  and no setting ever changes what each one points at:

  | Helper | Data |
  |---|---|
  | `fcode.datastore` | This installation's own, private |
  | `fcode.datastore.shared` | What **this app** shares. The common app uses this one |
  | `fcode.datastore.required` | What **the apps it requires** share. Related apps use this one |

  An app that requires others can write to its own `shared` too, but nobody else
  reads it: no app can require one that has requirements. Keep its private state
  in `fcode.datastore`.
- **Several common apps read as one.** An app that requires more than one gets
  each entry from the first of them, in install order, that has the key. Nothing
  warns about a key two common apps of a team both use, so give the keys a prefix
  when there may be more than one (`datev_token`).
- **With several, a new entry is refused.** A write changes the entry where it
  is, in the common app a read would answer from. A key that none of them has
  could belong to any, so the write fails: the common app it belongs to creates
  the entry first, for example in its `install`. With one required app there is
  no doubt, and a related app can create entries.
- **Each entry has one app that writes it.** The platform does not enforce it:
  two apps can write the same key, the last write wins, and nothing locks an
  entry. So decide who writes each one and say it in the contract below. It
  matters most for whatever is renewed, such as a shared OAuth token: if two apps
  refresh it at once, one of them can store a token that is no longer valid.
- **Set it with the CLI**: `fcode app:settings:set` for the required apps and the
  `unlisted` state (`fcode-cli` › `references/team-and-app.md`), or in the
  dashboard. Either way it takes a Factorial operator or a Factorial admin of the
  App's team. If the command refuses, ask one of them to run it: don't look for
  another way.
- **None of it is versioned.** It belongs to the App, not to a release: a change
  reaches every installation at once. A process that is running keeps the access
  it started with; the next execution gets the new one.
- **In the cloud it works only in an installed app** (a `deploy-` workspace), not
  in a `dev-` one. `fcode run` uses a local file and checks no access, so a run
  that passes locally does not prove that the requirement is set.
- **Data of one company never reaches another**: the platform takes the company
  from the installation, and code cannot name it.
- **`active` does not mean the data is there.** The common app is active once
  the first process of its install form succeeds, and an entry nobody wrote reads as an
  empty string, not as an error. A related app checks every entry it needs.
- **Requiring no app at all is an error**, never empty data: every call to
  `required` fails with `this App requires no other App`. Check the required apps
  with `fcode app:settings:view`.
- **The entries are a contract between apps too.** Document the keys, their
  format and which app writes each one in the common app's `README.md`, and add
  a key rather than changing the meaning of one that other apps already read.
- **Encrypt sensitive values here too**, with the same flag. The shared data has
  its own key per company, so each app reads what another one encrypted.
- **Uninstalling keeps the shared data**: apps installed again later find it.
  There is no automatic deletion yet, so never tell a customer that
  uninstalling erased it.

"Scope" always means a scope of Factorial's API, which is about consent. Shared
data has none.

How the apps are installed and removed together is in `fcode-release`, what the
customer sees in `fcode-forms`, and a worked pair of apps in `fcode-examples`
(`references/shared-company-data.md`).

### Sending email

Send email with the built-in `fcode.sendMail` (`fcode.send_mail` in Python) —
pre-authenticated, no SMTP configuration. The mail server and credentials live in
the executor manager, never in your process. Each execution can send up to 3
emails by default. Each email carries at most 10 attachments, 10 MB each and
10 MB in total; a send over a limit throws before anything is sent. See
`fcode-javascript` / `fcode-python` for usage.

Every app sends from the same fixed Factorial address, so one abusive app is a
phishing vector for its recipients and a deliverability problem for every other
app. The built-in mailer is reserved for **transactional mail** to:

- people the customer's Factorial account already knows;
- a system inbox an admin configured for the installation (for example an
  accounting tool's OCR/scanner address);
- the App's own team, about this installation's failures (an error handler, an
  alert that an import keeps failing), at an address the developer wrote in the
  code or in a team variable of the workspace or a parent workspace that no
  process of the App writes. The caller never chooses that address, and the
  reader is the developer, so this mail is not translated. For a partner App
  that team is a third party to the customer: the mail carries failure details
  (process, step, error code, counts), never personal data of the customer's
  employees copied from records or error payloads.

App validation (`fcode-code-validation`) blocks a release on anything else.
Sending a batch of documents to a system inbox stays inside the envelope only
within the per-execution cap — splitting a batch across executions is still
forbidden.

Mail outside that envelope — customer-facing campaigns, volume, a custom
sender — needs a dedicated email provider called with the app's own
credentials (`fcode-agent` shows the choice) or a request to raise the cap;
never work around the cap with the built-in mailer.

### Versioning & aliases

Processes, modules and locales can be versioned individually, and a
**workspace version** publishes one tag (e.g. `v1.0.0`) on **every process,
module and locale the team owns** at once — resources inherited through
`parentTeams` are never touched. Each entity's outcome (created / skipped / failed) is recorded in the version's
**manifest**, so re-creating the same tag after a partial failure only publishes
what is still missing.

The rules that matter when writing code — detail in `references/versioning.md`:

- **Write imports and `fcode.i18n` calls without a version**: the code then
  follows the version it runs at. Never write the explicit version argument.
- **Sub-processes do not inherit the version** — keep passing `tag` to
  `fcode.processes.run` (`{ tag: "stable" }`).
- **The `stable` alias always exists**; moving it is rollout and rollback in one
  operation. Always pin external consumers (webhook URLs) to `stable`.
- **`fcode push` never affects consumers pinned to `stable`**, and **deleting a
  workspace version cascades**.
- **A version also pins exposure and four settings**: each process's
  `factorial` block (buttons, forms, One tools, required policies, lifecycle
  forms) and the workspace's `primaryLocale`, `agentDescription`,
  `availableInOne` and error handler. Installations read them from the version
  they run, so a change made in `prod-{appId}` reaches only the
  unpinned (Live) ones; variables and the other settings stay live. The full
  list is in `references/versioning.md`.
- An App or a global workspace (`base-app-js`) publishes versions through a
  release (`fcode-release`); any other workspace, from the web UI (team
  settings → **Versions** tab) or `fcode settings:versions:*` (`fcode-cli`).
  Don't create versions or move `stable` unless explicitly asked.
- A **version tag** (`v1.0.0`) is unrelated to `metadata.json` `tags`.

### Plans & limits

Every workspace runs on the **same fixed plan**, so the limits below apply
everywhere — there is no plan to pick and no self-service upgrade. Design the
app to fit them. If a real need doesn't fit, ask us to raise that limit for the
workspace (internal Factorial users: Slack `#factorial-code-users`; others:
see `fcode-ama` › Escalation) — never work around a limit, e.g. by splitting
one job across many executions or chaining datastore keys to dodge a cap.

| Limit | Value | When exceeded |
|---|---|---|
| Time per execution | 12 hours | The execution is terminated |
| Concurrent executions per workspace | 50 | New executions are queued |
| Queued executions per workspace | 1,000 | New executions are rejected |
| Requests to webhooks | 50 req/s per workspace | HTTP 429 with `Retry-After` |
| Requests to forms and OAuth endpoints | 50 req/s per process and caller | HTTP 429 with `Retry-After` |
| Input parameters — text | 500 KB | HTTP 413, execution not created |
| Input parameters — files | 15 MB in total | HTTP 413, execution not created |
| Return value | 500 KB | The execution fails — put large results in storage and return a reference |
| Execution log | 500 lines and 500 KB | Further log entries are dropped |
| Datastore entries | 20,000 per workspace | Writes fail (HTTP 403) |
| Datastore entry size | 50 KB, key and value together | The write fails (HTTP 413) |
| Datastore key | 1–100 characters; no `/`, `\`, `?`, `#`, `%` or control characters, no trailing space, not `.` or `..` | `set` throws `Invalid datastore key`; older entries can still be read and deleted |
| Shared data entries | 1,000 per company and common app | Writes of new keys fail |
| Shared data entry size | 256 KB, key included | The write fails |
| Storage files | 1,000 files, 50 MB each | The upload fails |
| Emails per execution | 3 (see Sending email) | Further sends throw |
| Email attachments | 10 per email, 10 MB each, 10 MB per email | The send throws |
| Processes, forms, dependencies, executions per day/month | Unlimited | — |

## Decision guidelines

**Module vs inline code**

| Scenario | Recommendation |
|---|---|
| API client used by multiple processes | Create a module |
| Utility helpers used 2+ times | Create a module |
| One-off transformation / single-use logic | Keep inline |

**Datastore vs Variables vs Storage**

| Need | Use |
|---|---|
| Config that rarely changes; secrets/credentials | **Variables** |
| State that changes between runs; cached API responses | **Datastore** |
| A secret the process obtains and must keep between runs (OAuth tokens) | **Datastore**, `set(key, value, true)` |
| Company data that several apps need | **Shared data**, in a common app |
| Binary files / large exports | **Storage** |

## Naming conventions

| Resource | Convention | Example |
|---|---|---|
| Process slug | kebab-case | `order-sync-shopify` |
| Module slug | kebab-case | `shopify-client` |
| Variables | SCREAMING_SNAKE_CASE | `SHOPIFY_API_KEY` |
| JavaScript functions | camelCase | `fetchOrders()` |
| Python functions | snake_case | `fetch_orders()` |

## Workspace structure (CLI)

A local workspace managed by the `fcode` CLI (see `fcode-cli`):

```
📦 <workspace-name>
┣ 📂 dependencies          # shared deps: package.json (JS) / requirements.txt (Py)
┃ ┗ 📜 package.inherited.json    # inherited deps (read-only, gitignored); .txt for Py
┣ 📂 i18n
┃ ┣ 📜 <locale>.yaml       #   translations this workspace owns (see fcode-i18n)
┃ ┗ 📜 <locale>.inherited.yaml  # inherited translations (read-only, gitignored)
┣ 📂 modules
┃ ┗ 📂 <module-slug>       # one folder per module
┃   ┗ 📜 <module-slug>.js  #   entry file named after the slug (NOT index.js)
┣ 📂 processes
┃ ┗ 📂 <process-slug>      # one folder per process
┃   ┣ 📜 index.js          #   or main.py — the process entry file
┃   ┣ 📜 parametersSchema.json   # input parameter schema (the form)
┃   ┣ 📜 parameters.json   #   default test parameters for `fcode run`
┃   ┣ 📜 metadata.json     #   name, description, tags, webhook + the `factorial` action block
┃   ┣ 📜 README.md
┃   ┗ 📜 package.json      #   optional process-scoped dependencies
┣ 📜 datastore.json
┣ 📜 settings.json         # workspace settings: inheritance, timezone, error handler, webhook auth
┣ 📜 settings.inherited.json # settings taken from parent workspaces (read-only, gitignored)
┣ 📜 variables.env         # team variables this workspace owns (KEY=VALUE)
┣ 📜 variables.inherited.env  # variables from parent workspaces (read-only, gitignored)
┣ 📜 variables.local.env   # local overrides (not shared)
┣ 📜 variables.meta.json   # per-variable isSensitive flags
┗ 📂 .fcode
```
A whole development team checks out one level up, one folder per App
(`fcode team:clone`). **In git, commit `app/.fcode/`** — `workspace.json` and
the `remote.<hash>.json` sync baseline — and **check `activeTeam` in
`workspace.json` before committing it**: it decides where every teammate's
`fcode push` goes. The team layout, resolving conflicts in those files, and an
overview of what `metadata.json` configures (webhook auth modes, the
`factorial` block, the reserved lifecycle slugs `install`, `settings`,
`uninstall`, `sync`) are in `references/workspace-git-and-team.md`.

Processes and modules also carry `versions/<tag>/` subfolders (e.g.
`versions/v1.0.0/`) holding their published version snapshots — see the
versioning section above. A process's version folder also has a read-only
`metadata.json` with the `form`, `uiTrigger`, `factorial` and `webhook` blocks the
version pins. The workspace root has `versions/<tag>/settings.json` with the
workspace settings each version pins. Both are what installations on that
version run; the live files are only what the next release will publish. `dependencies/package.json` holds only the inner
`dependencies` object (e.g. `{ "axios": "^1.6.0" }`).
## General rules

- Validate inputs early — check required parameters and types at the start.
- Handle errors explicitly; throw meaningful, actionable errors, and log every
  caught error with context (what operation, which inputs) before re-throwing.
- Use timeouts/retries for external calls; mind rate limits.
- Log generously through the shared `fcode-logs` module — level-gated logging via
  the `LOG_LEVEL` team variable (default `info`). Log start/end, major decisions,
  and external calls at `info`, and detail (payloads, intermediate state) at
  `debug` (gated off in production). Never log secrets. Usage in
  `fcode-javascript` / `fcode-python`.
- Keep outputs structured (JSON that's easy to consume and debug).
