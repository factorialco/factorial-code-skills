# App validation — check catalog

Every check is a one-line assertion; the full rule lives with the **owner**
skill cited on the row — read it there when a finding needs more context or
the fix isn't obvious. Evaluate every check against the whole workspace and
record `file:line` evidence for each hit. When one check fires in several
places, report it as **one finding with a location list**, not one finding
per site.

**Scope: owned resources only.** Inherited modules, processes, variables
(`variables.inherited.env`), and locales (`i18n/<locale>.inherited.yaml`)
were validated when their owning workspace was published — never audit
their content or report findings inside them. Checks apply to what this
workspace owns, including how its code *uses* inherited resources
(e.g. STRUCT-04's shadowing copies, LIFE-05's no-op deletes).

Severity legend: **B** Blocker (any one → ❌), **W** Warning, **S**
Suggestion. A row's severity is the default; escalate or downgrade only when
the row itself says so, and state the reason in the finding.

**Reviewing a candidate tag.** The tag holds the code (process source,
`README.md` and `parametersSchema.json`, module source, dependency manifests)
and what the version pins. That is each process's `form`, `uiTrigger`,
`factorial` and `webhook` blocks in
`processes/<slug>/versions/<tag>/metadata.json`, and the four pinned
workspace settings in `versions/<tag>/settings.json`. Any part of a check
that reads those blocks or settings reads the tag's files, and is not marked
as read from live. So when the files exist, SEC-12 (`requiredPolicies`),
REL-04 (`errorHandlerConfig`) and REL-06 (`agentDescription`) read only the
tag, and SEC-05 and SEC-10 read the process's webhook there (the workspace
`webhookAuth` and the variables stay live). A `metadata.json` without
`webhook` comes from a version published before webhooks were pinned: read
the webhook from live. When the tag lacks them (a CLI that
does not pull them yet, or a version published before they were pinned),
read them from live like the rest. The checks below also read inputs the tag
does not hold, so their evidence comes partly or wholly from the live
working copy; mark such a finding as read from live:

- STRUCT-04, STRUCT-05, STRUCT-06 (variable names), STRUCT-07
  (process-scoped dependency files)
- FORM-01, FORM-03, FORM-04, FORM-05, FORM-06, FORM-07, FORM-14, FORM-15,
  FORM-16, FORM-20 (whether a form is public)
- I18N-02, I18N-03, I18N-06
- SEC-03, SEC-04, SEC-05, SEC-10, SEC-12, SEC-13
- MAIL-01, MAIL-02, MAIL-05 (whether an entry point is public)
- REUSE-04
- REL-04, REL-05 (locale size), REL-06

STRUCT-01 and STRUCT-02 are "N/A — candidate tag": the CLI names the entry
file when it writes a version (`<slug>.js|py` for a module, `index.js` or
`main.py` for a process), so the tag folder always has the right one. REL-02
is "N/A — candidate tag" too: nothing local is compared with the cloud. So is
I18N-07: the dashboard checks each candidate's translations itself and shows
them on the review page.
REL-01 counts the processes under `processes/<slug>/versions/<tag>/`, not
the live ones.

## STRUCT — structure & platform rules

Layout checks (01, 02, 06, 07) only apply fully when reviewing a
**pre-existing local workspace** that may hold unpushed changes; a fresh
clone mirrors the cloud state, so on a fresh clone give them a quick sanity
pass and mark the category "N/A — fresh clone" when clean. Code-level checks
(03, 04, 05, 09) always run. With a candidate tag this note does not apply,
although the workspace is a fresh clone: STRUCT-01 and STRUCT-02 are N/A,
and STRUCT-06 and STRUCT-07 run in full, reading each input from the side
*Reviewing a candidate tag* above gives.

| ID | Check | Sev | Owner |
|---|---|---|---|
| STRUCT-01 | Module entry file is `modules/<slug>/<slug>.js\|py` — never `index.js`/`main.py`, never a file directly under `modules/` | B | `fcode-core-concepts` §Gotchas |
| STRUCT-02 | Process entry file is `index.js` (JS) or `main.py` (Python) inside `processes/<slug>/` | B | `fcode-core-concepts` §Workspace structure |
| STRUCT-03 | Datastore `set` calls store only strings/numbers (objects serialized first) | B | `fcode-core-concepts` §Gotchas |
| STRUCT-04 | No parent variables copied into `variables.env` (they shadow the parent — incl. untouched `********` shadowing a secret); flag, don't delete | W | `fcode-cli` `references/variables.md` |
| STRUCT-05 | No blank-value keys in `variables.env`: a blank key is unset, not `""`, so it can't switch an inherited value off, and on a key the cloud already has it is `LOCAL_REMOVED`, so the next push deletes the variable or override | W | `fcode-cli` `references/variables.md` |
| STRUCT-06 | Naming conventions: kebab-case slugs, SCREAMING_SNAKE_CASE variables, camelCase (JS) / snake_case (Py) functions | W | `fcode-core-concepts` §Naming conventions |
| STRUCT-07 | `dependencies/package.json` holds only the inner dependencies object; `@add-package` comment present where import name ≠ package name | W | `fcode-core-concepts` §Workspace structure, `fcode-javascript`/`fcode-python` §Dependencies |
| STRUCT-08 | Local temp files written under `TMP_DATA_DIR`, not arbitrary paths | S | `fcode-javascript`/`fcode-python` §Datastore & storage |
| STRUCT-09 | No code takes a person from the App's own Factorial connection: the installation's `FACTORIAL_TOKEN` is a company token, so `GET /api_public/credentials` (SDK `apiPublic.credentials`) never returns an `employee_id`, and any `author_id`, owner or "on behalf of" value read from it fails on every installation. The person comes from the data (the employee the record is about) or a `SETTINGS` choice. Reading the credential for the company's own fields (`company_id`, name) is fine | B | `fcode-cli` `references/variables.md` |

## LANG — language rules

Detect the language per process (`index.js` vs `main.py`) and apply that
language's skill; a mixed workspace is fine — review each process with its
own rules and note the mix in the report header.

| ID | Check | Sev | Owner |
|---|---|---|---|
| LANG-01 | JS exports `module.exports = { main }`; Python defines top-level `main()`; neither ever calls `main()` itself | B | `fcode-javascript`/`fcode-python` §Gotchas |
| LANG-02 | `fcode.import(...)` / `fcode.import_module(...)` names are hardcoded string literals, never variables | B | `fcode-javascript`/`fcode-python` §Gotchas |
| LANG-03 | `fcode.i18n` is never aliased — every call is literal (aliasing throws "i18n is disabled" at runtime) | B | `fcode-i18n` §Gotchas |
| LANG-04 | Return values match a supported shape: `{message}`, `{status, headers, body}`, `{isTransient: true, body}` (with `status` and `headers` at most), `{nextProcessId}`, `{redirect}`, `{close: true}` beside a `message`, `{keepForm: true}` | W | `fcode-javascript`/`fcode-python` §Return values |
| LANG-05 | Main flow wrapped in `try/catch` (`try/except`); code doesn't read `fcode.env` expecting a value it `fcode.variables.set` in the same run (snapshot at start) | W | `fcode-javascript`/`fcode-python` §Gotchas, §Variables, schedules & OAuth |
| LANG-06 | Idiom: `const`/`let` never `var`; `async/await` for async work; PEP 8 + type hints in Python | S | `fcode-javascript`/`fcode-python` §Gotchas |
| LANG-07 | No explicit version on imports or translations: `fcode.import`/`fcode.import_module` take only the module name, and `fcode.i18n` options never carry `version` (calls follow the workspace version the execution runs at) | W | `fcode-core-concepts` §Versioning & aliases, `fcode-i18n` §Versioning locales |
| LANG-08 | Code that needs a whole Factorial API list reads every page with the SDK's `all()` / `paginate()`; in JavaScript a cursor loop on `list()` that sends `after_id` = `meta.end_cursor` until `meta.has_next_page` is false also does (Python's `list()` takes neither `limit` nor `after_id`). A single `list()` returns one page (100 records at most, fewer on some resources), so treating its result as the full list (all employees, all leaves, …) loses the rest with no error. Not a finding: one page read on purpose — a probe (`list({ query: { limit: 1 } })` in JavaScript, a plain `list()` in Python) or a filter that returns at most one page (100 records, fewer on some resources) — and a list the API does not paginate (its `meta.paginateable` is `false`, e.g. `attendance.shifts` before API version 2027-04-01), where `list()` already returns every record; `all()` stays the safer call there, but no record is lost | W | `factorial-api-sdks` §Pagination |

## FORM — forms & lifecycle

| ID | Check | Sev | Owner |
|---|---|---|---|
| FORM-01 | At most one process per install / settings / uninstall slot: the process with the reserved slug, plus any other process the console or CLI reports with that `lifecycleRole` (a legacy role stored in the cloud). On a clash the first slug alphabetically wins, and the catalogue reports a `duplicate_role_warnings` entry | B | `fcode-ama` references/troubleshooting.md §Demo companies & Test marketplace |
| FORM-02 | A stored secret is never echoed back to a form — pre-render reports only *whether* it is set, blank submit keeps the value. The platform strips `default`/`examples`/`const` from `isSensitive` fields when it serves the schema, but not a value placed in a label, a markdown block, a non-sensitive field or a `variables` node; escalation: echoing the value anywhere the platform doesn't strip is **B**, marking the secret field `required` (locking users out of partial edits) is **W** | B/W | `fcode-forms` references/advanced.md §Pre-filling current values |
| FORM-03 | A process behind a form takes the company and the person from `fcode.context.factorial`, never from a submitted parameter (`company_id`, `access_id`, `triggered_from_location` or any other): reading or writing company data for an identity taken from a parameter is **B**, also when it is only the fallback for an absent `fcode.context.factorial`. A form served from its public link (no `fcode.context.factorial`, no `requiredPolicies` applied) that changes or deletes existing company records a submitted parameter picks is **B** too; creating a new record from the submission (an application, a request) is fine. A submission result or a pre-render `variables` node that returns more than a holder of the action's `requiredPolicies` may see, or that returns company data when `fcode.context.factorial` is absent, is **W**. Not a finding, and never the fix: repeating the checks Factorial makes before the process or its pre-render runs (`fcode-factorial-actions`, "What is live today"). That holds only when `fcode.context.factorial` is present: a public form, lifecycle ones included, has no checked viewer. A pre-render cannot check policies, so a fix never asks it to. A submitted Storage reference is not identity (FORM-20); empty `requiredPolicies` is SEC-13 | B/W | `fcode-forms` §What a form may trust |
| FORM-04 | No secrets in the schema or its `embedFormOptions.variables` — they reach the browser | B | `fcode-forms` §Gotchas |
| FORM-05 | `SETTINGS` (and re-openable `INSTALL`) forms pre-fill current values via `preRenderProcess` + `#/variables/<name>` refs, reading through `fcode.env`, not an empty form. The fix adds or restores the pre-fill; it never asks the pre-render to check the viewer's policies or role, which Factorial checked before it ran when `fcode.context.factorial` is present (FORM-03). When it is absent (a public form), the pre-render returns no current values | W | `fcode-forms` references/advanced.md §Pre-filling current values |
| FORM-06 | Work behind a form finishes well inside the ~1-minute request timeout, or goes async (`async: true` / `fcode.processes.run` + quick ack) | W | `fcode-forms` §Keep it fast, or go async |
| FORM-07 | The workspace owns configuration-like variables (credentials, mappings, per-customer settings) **and** an `INSTALL`/`SETTINGS` form exists to set them — fire this only when such variables exist with no form path; a utility app with neither is fine | W | `fcode-forms` §Enable a form, `fcode-cli` §Process metadata |
| FORM-08 | `preRenderProcess` defaults missing state (`?? 60`, `\|\| "{}"`) instead of throwing — a throw makes the form unopenable | W | `fcode-forms` references/advanced.md §Server-side pre-render |
| FORM-09 | Form-uploaded files only needed transiently are deleted at the end of the process | W | `fcode-forms` §Automatic file uploads |
| FORM-10 | Result `message`/`errorMessage` and schema markdown blocks are markdown, not HTML (HTML is dropped, never rendered) | W | `fcode-forms` §Handle submission results |
| FORM-11 | Schema quality: secret inputs use `isSensitive: true` — `"ui:widget": "password"` alone only hides the value on screen, and the CLI warns on push about a password widget or a secret-looking name without the mark; `nextProcessId` and every `ui:steps` `process` step carry a slug, not a UUID; schema follows `fcode-json-schema` | S | `fcode-json-schema`, `fcode-forms` §Multi-step forms |
| FORM-12 | A long form (≈10+ fields) declares `ui:steps` to group fields into steps; a `nextProcessId` chain whose intermediate processes do no real work exists only for visual steps — replace it with `ui:steps` in a single process; a chain whose processes always return the same fixed `nextProcessId` is a fixed wizard — declare it as a multi-process flow in the entry form's `ui:steps` | S | `fcode-forms` §Multi-step forms |
| FORM-13 | Every process in a multi-process flow is safe to re-run (the user can go back and re-submit): it overwrites variables and datastore keys rather than appending, and looks up webhooks/schedules or their recorded ids before creating them | W | `fcode-forms` §Multi-step forms |
| FORM-14 | Lifecycle forms are the processes slugged `install`/`settings`/`uninstall`; no process declares `form.appRole` (the CLI refuses the push); the `install` and `uninstall` forms don't set `factorial.form.appTool: true` (the platform refuses it; `settings` may) | B | `fcode-factorial-actions` §Reserved lifecycle slugs |
| FORM-15 | Every process in a multi-process flow has its form enabled with the same access as the entry form (a step that isn't a form answers not found mid-flow). Not a finding: a later step without `uiTrigger`, even when the flow starts from one — every step after the entry runs as a plain form | B | `fcode-forms` §Multi-step forms |
| FORM-16 | An `install`/`settings`/`uninstall` process with `agentTool` enabled sets `effect` explicitly: `WRITE` for install and settings, `DESTRUCTIVE` for uninstall — unset means `DESTRUCTIVE`, so One would warn that installing cannot be undone | W | `fcode-factorial-actions` §Reserved lifecycle slugs |
| FORM-17 | No choice field (`enum`, `oneOf` of `{ const, title }`, `selectField` / `multiSelectField`) is built from a directory that grows with the company (employees, projects, cost centers) — e.g. every employee from an unfiltered `.all()` in a `preRenderProcess`. Small organisational lists (roles, allowances, leave types) are fine, and people, teams, workplaces and legal entities have native pickers (FORM-19); it becomes unusable for large companies and crashes validation on older forms SDKs | W | `fcode-json-schema` §Gotchas |
| FORM-18 | A `ui:steps` step that needs an answer before moving on ("tick at least one" under a checkboxes or cards list, an authorisation box) holds its "Next" with its own `enabledWhen` + `disabledReason` rather than `required` and an error after the click; in a multi-process flow, a later form needing a confirmation before moving on sets it in its own `ui:submitButtonOptions.enabledWhen`; the process still checks the value | S | `fcode-forms` `references/multi-step.md` |
| FORM-19 | A field that picks Factorial records never asks for their IDs as text (a string or number field titled or described as a Factorial ID). Employees, teams, workplaces and legal entities use the native picker, with both `x-fcode-entity` and the `ui:widget` of the same name; any other record, or only some records of those kinds, is a select a `preRenderProcess` fills, and the submit process re-checks each ID | W | `fcode-json-schema` §Field types & widgets, `fcode-forms` references/advanced.md §A select of Factorial records |
| FORM-20 | A process that takes a file parameter reads, copies or deletes only a reference the platform can have given it: `fcode.storage://upload-grants/<id>/<file>` for a file uploaded through an upload grant (a form opened from Factorial), `fcode.storage://<process-slug>/<id>/<file>` for a form served from its link, where the slug is a process of the same form flow. Acting on any other path of the workspace's Storage taken from a parameter is **W**, and so is a check that only tests the start of the string: `..` reaches other files, also percent-encoded (`%2e%2e`), so `upload-grants/%2e%2e/x` reads `x`. The platform records no person or submission for an upload, so the fix matches the whole shape the platform writes — that prefix, a UUID, then a file name of `A-Za-z0-9._-` that does not start with a dot; for a public form, the flow's own process slugs written out, never a slug pattern (`[A-Za-z0-9._-]+` accepts `..`) — rather than excluding `.` and `..`, and never asks the process to verify a grant, a receipt or an owner; the file's content stays untrusted input | W | `fcode-forms` §Automatic file uploads |

## I18N — internationalization

Lack of i18n is **never a Blocker** — a private app may legitimately ship in
one language. I18N-01 blocks as a reserved-name runtime issue, and I18N-07
only for the locales the App itself requires.

| ID | Check | Sev | Owner |
|---|---|---|---|
| I18N-01 | No form field or webhook body field named `locale` (reserved — stripped before parameters are built, like `version_tag` and `async`) | B | `fcode-i18n` §Gotchas |
| I18N-02 | When locales exist: the primary locale covers every key referenced in code and schemas (it is the fallback; a gap ships raw dotted keys to end users) | W | `fcode-i18n` §How the execution locale is chosen |
| I18N-03 | User-visible strings go through `fcode.i18n`: form titles/descriptions/placeholders, result messages, email subjects/bodies, user-visible webhook bodies; not mail to the App's own team about this installation's failures (I18N-05) — **W** when the workspace has locales, **S** when it has none | W/S | `fcode-i18n` §Internationalizing existing code |
| I18N-04 | Dynamic parts use `%{placeholders}` — never concatenated translated fragments; form-token args are a flat object of scalars | W | `fcode-i18n` §Internationalizing existing code, §Gotchas |
| I18N-05 | Logs, developer-facing errors, mail to the App's own team about this installation's failures, datastore keys, variable names, and slugs are NOT translated | S | `fcode-i18n` §Internationalizing existing code |
| I18N-06 | Keys named `<process-slug>.<area>.<name>` with shared strings under `common.*` | S | `fcode-i18n` §Internationalizing existing code |
| I18N-07 | Every locale `settings.json` requires (`requiredLocales`, own or inherited) translates the copy changed since the last release: `fcode app:i18n:changes --json` reports `report.blocking: false`. **B** when the workspace requires locales (promotion refuses it anyway), **S** listing the gaps when it requires none | B/S | `fcode-i18n` §Translating for a release |

## SEC — security & secrets

| ID | Check | Sev | Owner |
|---|---|---|---|
| SEC-01 | No hardcoded secrets, tokens, or credentials anywhere: code, schemas, `metadata.json`, `parameters.json`, READMEs, committed files | B | `fcode-core-concepts` §Gotchas |
| SEC-02 | No secrets in log calls at any level (incl. payload dumps at `debug` that carry credentials) | B | `fcode-javascript`/`fcode-python` §Logging |
| SEC-03 | No real sensitive value in any synced or committed file — masked `********` entries in `variables.env` are the normal state; real values belong only in `variables.local.env` (never pushed) | B | `fcode-cli` `references/variables.md` |
| SEC-04 | Variables holding sensitive data (credentials, tokens, personal data — the definition is in `fcode-core-concepts` §Gotchas) are `isSensitive: true` in `variables.meta.json` (immutable once pushed — the fix is recreating the variable) | B | `fcode-core-concepts` §Gotchas, `fcode-cli` `references/variables.md` |
| SEC-05 | Webhook auth is correct: `authMode: TEAM` has a `webhookAuth` in `settings.json` (per-workspace, not inherited — missing = every call rejected, **B**); an enabled webhook with `authMode: NONE` doing sensitive work is **B**, unless the process verifies a per-sender signature over `fcode.context.request.rawBody` with a constant-time compare before it reads or writes anything and answers `401` on failure (for senders that sign requests but can't send a fixed header; name the sender and the scheme in the report); a bespoke `headerName` without a sender constraint is **S** (loses `Authorization` redaction) | B/S | `fcode-cli` §Process metadata, §Workspace settings, `references/webhooks.md` |
| SEC-06 | Sensitive data returned to callers uses `{isTransient: true, body}` so it is not persisted in execution results; any other key beside those, `status` and `headers` (`{transient: true, data}`, or a `redirect` or `nextProcessId` outside `body`) stores the whole result | W | `fcode-javascript`/`fcode-python` §Return values |
| SEC-07 | Runtime `fcode.variables.set` flags are right: secrets stay default-sensitive, plain config passes `sensitive: false` — a secret created non-sensitive (`sensitive: false` / `sensitive=False` on a credential, token or personal value) is **B**, config created sensitive is **S** | B/S | `fcode-javascript`/`fcode-python` §Variables, schedules & OAuth |
| SEC-08 | No eval-like execution of user-controlled input (`eval`, `Function`, `exec`, dynamic `require` of user data) — child workspaces run this code with the parents' credentials | W | `fcode-core-concepts` §Inheritance from parent workspaces |
| SEC-09 | OAuth scopes match the API calls actually made — request only what the app needs (static approximation; note uncertainty). Exposing One tools does not justify `one:read` / `one:write`; only One API calls in the code do | S | `fcode-ama` references/journey.md §2, §4 |
| SEC-10 | Every Factorial webhook subscription the app creates (`setupWebhook` from `factorial-utils`, or a direct API call) carries a challenge token, and the platform verifies it before the receiving process runs: `authMode: CUSTOM` with `auth: { headerName: "x-factorial-wh-challenge", variableKey: "FACTORIAL_CHALLENGE_TOKEN" }`, or `authMode: TEAM` with that pair as the workspace `webhookAuth` — no platform auth on such a process is **B**. The process code never reads `x-factorial-wh-challenge` or `FACTORIAL_CHALLENGE_TOKEN` itself: an in-code check is **W** — with platform auth it is redundant, and it broke when header names changed case (2026-10-29). A call to the deprecated `checkWebhookChallenge()` / `check_webhook_challenge()` helper is **W** too (it logs a deprecation warning on every call): add `authMode: CUSTOM` first, then remove the call. A process whose only protection is that call is **B** until it has platform auth. Reading the token to pass it to `setupWebhook` is fine | B/W | `fcode-cli` §Workspace settings, `fcode-examples` §The base workspaces |
| SEC-11 | Sensitive data kept in the datastore (OAuth/API tokens, credentials, personal data) is written with the encrypted flag — `set(key, value, true)` / `True` — on **every** write of that key, refreshes included. **B** when any write of such a value is plain: a direct `set`, a JSON object that carries a secret among other fields, or a helper or module wrapping `set` that drops the flag. **B** too when a key embeds a sensitive value (keys are never encrypted). When a value's sensitivity can't be told statically (a generic helper writing a caller's value), **W** naming the call sites to confirm | B/W | `fcode-core-concepts` §Datastore vs Storage, `fcode-javascript`/`fcode-python` §Datastore & storage |
| SEC-12 | Every `factorial.requiredPolicies` key in a `metadata.json` is one `fcode policies:list --json` prints — any other (e.g. `company.admin`, stored before the check existed) is never granted, so its group can never pass and the next push or release of that process is refused. Name the key and the process | B | `fcode-factorial-actions` §Gotchas |
| SEC-13 | An action whose process reads or writes data that not every employee of the company may see (payroll, other people's records, the App's settings or credentials) lists `factorial.requiredPolicies`: an empty list there is **W**, and **B** when the action is offered to every user of the company — `form.appTool` or `agentTool.enabled`. Not a finding: `install`, `settings` and `uninstall` that are not `form.public` (Factorial requires the permission to install integrations for them, whatever the list says; a public one is FORM-03) and an action exposed only on the `backend` entry point. Name the process and the data it reaches; the keys come from `fcode policies:list` (SEC-12) | B/W | `fcode-factorial-actions` §Gotchas |

## MAIL — email delivery

Every app sends through the same fixed Factorial address, so abuse of
`fcode.sendMail` / `fcode.send_mail` is a phishing vector for recipients and a
domain-reputation problem for every other app. Every row is a Blocker. Trusted
recipient sources are: employee/company records read through `factorial-sdk`,
team variables an admin set through an `INSTALL`/`SETTINGS` form (including a
system inbox address, such as an accounting tool's OCR scanner), a submitted
address only after it is resolved against one of those, and, only for mail to
the App's own team about this installation's failures, an address the
developer set: written in the code, or a team variable (`variables.env`,
`variables.inherited.env`) that no process of the App writes with
`fcode.variables.set`. A variable a process writes is trusted only when an
`INSTALL`/`SETTINGS` form supplies the value. When a recipient's or a body's
provenance cannot be traced statically, still report the Blocker and state
what evidence would clear it. Mark the category "N/A — no email" when the
workspace sends none.

| ID | Check | Sev | Owner |
|---|---|---|---|
| MAIL-01 | Every recipient (`to`) comes from a trusted source (above); an address taken from a form parameter or an `authMode: NONE` webhook body and mailed unresolved is an open relay | B | `fcode-core-concepts` §Sending email |
| MAIL-02 | Subject and body are authored by the app: no verbatim free text from a public entry point, and every link targets Factorial, the app's own vendor, or a signed Storage URL — never a caller-supplied URL. Mail to the App's own team carries failure details (process, step, error code, counts), never personal data of the customer's employees copied from records or error payloads | B | `fcode-core-concepts` §Sending email |
| MAIL-03 | Mail is transactional — tied to an event in the customer's account; no newsletters, campaigns, external mailing lists, or fan-out (`fcode.processes.run`, schedules, large `to` arrays) that exists to get past the 3-per-execution cap | B | `fcode-core-concepts` §Sending email |
| MAIL-04 | Content never poses as Factorial system mail (password reset, login alert, billing), as another company, or as a person; the app is named in the subject or heading | B | `fcode-core-concepts` §Sending email |
| MAIL-05 | Attachments are files the app produced, read from Factorial, or read from the app's own storage for a reason the app owns; a file uploaded through a public entry point (`authMode: NONE` webhook, public form) is never forwarded to a recipient the caller can influence. Sending documents to an admin-configured system inbox (for example an OCR scanner) is legitimate. The code stays within 10 attachments, 10 MB each and 10 MB per email by construction, not by catching the error. This row does not relax MAIL-03: a batch that does not fit the per-execution cap is not split across executions | B | `fcode-core-concepts` §Sending email |

## REUSE — base-app reuse

Reimplementations of the core base modules block because the platform
release gate checks template reuse (`fcode-ama` references/journey.md §8).
The base-module table is in `fcode-examples` §The base workspaces.

| ID | Check | Sev | Owner |
|---|---|---|---|
| REUSE-01 | Factorial API calls go through the `factorial-sdk` module (`createFactorialClient()`), not a hand-rolled HTTP client against the Factorial API. A relative path to the Factorial API (a literal, or built only from ids) sent through the SDK client's own transport (for example the httpx client from `_client.get_httpx_client()`) is not hand-rolled, since credentials and host come from the SDK: report it as a **W** when the call is confined to that path and commented with the reason, with the fix "update `factorial-api-client` in the App's own dependencies, which replace the base's, and use the typed resource once one covers the call; private SDK attributes can break on any update". An absolute URL, or a host taken from input, through that transport stays a **B**: the client sends the Factorial credential to whatever host the URL names. Exception: an endpoint the SDK can't call as the API needs it (e.g. a multipart file upload the API spec declares as JSON) may use `fetch` / `requests` with `FACTORIAL_BASE_URL` and the same credentials, when the call is confined to that endpoint and commented with the reason — report it as a **W** naming the endpoint, so it moves to the SDK once the spec is fixed | B/W | `fcode-examples` §The base workspaces |
| REUSE-02 | Email goes through `fcode.sendMail` / `fcode.send_mail`, never a custom SMTP/mail library (**B**); loops that can exceed the 3-emails-per-execution cap are **W** | B/W | `fcode-core-concepts` §Sending email |
| REUSE-03 | An outbound integration ships its sync class as the module slugged `sync` and never overrides `run()` (only the mode's hooks: `process()` or `mapRecord()`/`render()`, plus `beforeSync`/`validate`); no `processes/sync`, `processes/validate` or `processes/digests` of its own, and no module named after a base one (`sync-api`, `api-sync`, `file-sync`, `record-sync`) | B | `fcode-examples` references/integration-acme.md §The inherited entry points |
| REUSE-04 | Webhook auth relies on platform `authMode`, not token-checking code inside the process; a signature check for a sender that can't send a fixed header (the SEC-05 exception) is fine | W | `fcode-examples` §Pattern index |
| REUSE-05 | `factorial-utils` helpers (`getCompanyId`, `setupWebhook`, `listWebhookSubscriptions`, `deleteWebhookSubscription`) are imported, not reimplemented | W | `fcode-examples` §The base workspaces |
| REUSE-06 | Where they fit, the `fcode-forms` module (schema builders), `mail-helper` (`brandedHtml`), and `error-handler` are used instead of hand-built equivalents | S | `fcode-examples` §The base workspaces |

## LOG — logging

The user-facing bar is twofold: enough logging to diagnose future errors,
and not so much that production output floods.

| ID | Check | Sev | Owner |
|---|---|---|---|
| LOG-01 | Logging goes through the shared `fcode-logs` module (`LOG_LEVEL`-gated), not bare `console.*` / `print` | W | `fcode-javascript`/`fcode-python` §Logging |
| LOG-02 | Coverage: start/end of the main flow, every external call, and major decisions at `info`; every `catch` logs the error with context (operation, inputs) before re-throwing | W | `fcode-javascript`/`fcode-python` §Logging |
| LOG-03 | No flooding: payload/state dumps sit at `debug`, not `info`; no per-item `info` logs inside large loops (aggregate counts at `info` instead) | S | `fcode-javascript`/`fcode-python` §Logging |
| LOG-04 | `fcode-logs` is imported once per file and that `log` is reused everywhere, `catch`/`except` included — no second import | S | `fcode-javascript`/`fcode-python` §Logging |

## LIFE — install/uninstall hygiene

Applies to apps with an install lifecycle (an `install` or `uninstall` process, or code
creating external webhooks/schedules). For a pure utility app, mark the
category "N/A — no lifecycle".

| ID | Check | Sev | Owner |
|---|---|---|---|
| LIFE-01 | Uninstall can find everything install created, by an id install recorded in the datastore or by a marker install set on the resource (a schedule's `comment`, a Factorial subscription's `target_url`). `fcode.schedule.deleteForProcess(fcode.execution.process.id)` in uninstall sweeps only uninstall's own schedules, not those of the process install scheduled: check that the UUID or marker uninstall uses is the one install set before reporting no finding. A resource uninstall has no way to find (no recorded id, no marker) is **B** (silent residue). An id that can be lost (the record write fails after the create) with no marker to fall back on is **W**: set the marker at create and sweep by it. Install not recording ids with no uninstall yet is **W** | B/W | `fcode-examples` references/custom-app-linear.md §Uninstall |
| LIFE-02 | Uninstall is best-effort (per-step try/catch, reports what it removed) behind an explicit confirm flag | W | `fcode-examples` references/custom-app-linear.md §Uninstall |
| LIFE-03 | An app that creates external webhooks or schedules has an `UNINSTALL` process to tear them down | W | `fcode-examples` references/custom-app-linear.md §Architecture |
| LIFE-04 | Polling uses a datastore cursor plus idempotency (dedup map or vendor upsert) | S | `fcode-examples` references/custom-app-linear.md §Runtime — scheduled poll |
| LIFE-05 | Cleanup code knows `fcode.variables.delete` on an inherited key is a silent no-op (check `resolvingTeamSlug` when reporting removals) | S | `fcode-javascript`/`fcode-python` §Inherited variables |

## REL — release readiness

| ID | Check | Sev | Owner |
|---|---|---|---|
| REL-01 | The workspace has at least one process — an empty workspace has nothing to promote | B | `fcode-core-concepts` §Processes |
| REL-02 | `fcode status` / `settings:status` / `variables:status` / `i18n:status` show local and cloud in sync — on divergence, note in the report header which state was reviewed | W | `fcode-cli` §Command flow |
| REL-03 | Consumers found in code/READMEs pin the `stable` alias: `?version_tag=stable` on webhook URLs | W | `fcode-cli` `references/webhooks.md` |
| REL-04 | An own `errorHandlerConfig` in `settings.json` survives the release copy: its `processSlug` is a process the workspace owns, with `tag: null`, or one of a parent's (which prod must inherit too). On `dev-`, a process that neither the workspace nor its parents hold, or an own process with a `tag`, is **B** — the release fails before copying; on other workspaces a missing process is **W** | B/W | `fcode-cli` §Workspace settings, `fcode-ama` references/journey.md §8 |
| REL-05 | Slugs are settled (renaming breaks every webhook URL already handed out); each locale file is under 256 KB | S | `fcode-cli` `references/webhooks.md`, `fcode-i18n` §Locale files |
| REL-06 | The workspace `settings.json` sets its own `factorial.agentDescription`: English, ≤ 300 characters, saying what it does / use it when / not for — without it (absent or `null`) One picks the App from its tagline | S | `fcode-ama` references/journey.md §9, `fcode-cli` §Workspace settings |
