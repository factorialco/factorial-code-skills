# Reference: custom app with lifecycle ("Linear integration")

A complete custom app that connects Factorial to **Linear**: a two-step setup
flow across two processes, a webhook-driven outbound push, a scheduled inbound poll, and a clean
uninstall. This is the pattern for any app that must be *installed* by an
end user (collect credentials, map entities, create webhooks/schedules) and
later *uninstalled* without leaving residue.

## Architecture

```
SETUP (user-facing forms)
  install ──flow step "Map teams"──▶ settings
     │                                 │ form rendered with data from
     │ stores LINEAR_API_KEY           │ settings-prerender
     ▼                                 ▼
                               stores mapping, creates webhook + schedule,
                               records their ids in the datastore

SETTINGS (the settings form re-opened after install)
  its pre-render reads variables + datastore so the form shows the current
  configuration; a credential is reported as set, never echoed back

RUNTIME
  linear-users-push     ◀── Factorial webhook (employee created)
  linear-projects-poll  ◀── hourly schedule (created at setup)

TEARDOWN
  uninstall — deletes webhook, schedule, variable, datastore keys
```

Workspace layout:

```
processes/install/              # step 1: validate + store API key
processes/settings/             # step 2: map teams, activate
processes/settings-prerender/   # renders step 2's dropdowns + current values
processes/linear-users-push/    # webhook: Factorial employee → Linear user
processes/linear-projects-poll/ # schedule: Linear projects → Factorial
processes/uninstall/            # teardown
modules/linear-client/          # vendor API client (wraps @linear/sdk)
```

## Triggers per process — `metadata.json`

Each process declares how it's invoked in its `metadata.json` (full field
reference in `fcode-cli`). The setup entry point is a form, and its reserved
slug `install` is what makes it the app's install form; the runtime push process
is webhook-only:

`processes/install/metadata.json` — the app's install form:

```json
{
  "name": "Connect Linear",
  "tags": ["linear", "setup"],
  "factorial": { "enabled": true, "form": { "enabled": true } }
}
```

Both setup forms are opened from inside Factorial, but that doesn't protect
them: a submission's parameters are caller-controlled, so each of these processes authorizes the caller
itself and never trusts a submitted `company_id` (see `fcode-forms`).

`processes/settings/metadata.json` — step 2 of install, a `process` step of
the flow `install` declares. It also doubles as the app's post-install settings
screen (re-map teams later), which is what the reserved slug `settings` marks:

```json
{
  "name": "Map Linear teams",
  "tags": ["linear", "setup"],
  "factorial": { "enabled": true, "form": { "enabled": true } }
}
```

`processes/linear-users-push/metadata.json` — webhook target, never a form:

```json
{
  "name": "Linear users push",
  "tags": ["linear"],
  "webhook": { "enabled": true, "authMode": "TEAM" },
  "form": { "enabled": false }
}
```

`authMode: TEAM` inherits the workspace `webhookAuth` from `settings.json` — the
same challenge token `setupWebhook` embeds in the subscription at install (see
below), checked by the platform before the process runs, so webhook processes
carry no auth code and never read the header or the token themselves
(`authMode: CUSTOM` with the same pair in the process `webhook.auth` works the
same way). Setup in `references/integration-acme.md`; field reference
in `fcode-cli`.

`linear-projects-poll` needs neither webhook nor form — it's invoked by the
schedule created at install time. Edit these files and `fcode push`; no
dashboard clicking needed.

## The vendor client module

One module encapsulates every vendor call; processes never touch the vendor
SDK directly. Dependencies are declared inline:

```javascript
// modules/linear-client/linear-client.js
// @add-package @linear/sdk
const { LinearClient } = require("@linear/sdk");

class LinearApiClient {
  constructor(apiKey) {
    if (!apiKey) throw new Error("Linear API key is required");
    this.client = new LinearClient({ apiKey });
  }
  async userExists(email) { /* ... */ }
  async updateUser(userData) { /* ... */ }
  async inviteUser(userData) { /* ... */ }
  async getProjects({ includeArchived = false, updatedAfter = null } = {}) { /* ... */ }
  async getTeams() { /* ... */ }
}

module.exports = { LinearApiClient };
```

## Setup step 1 — validate credentials, declare the flow

`install`'s form is the entry of a **multi-process flow**: its `ui:steps`
declares both steps of the install, the second one served by `settings`
(rules in `fcode-forms` § Multi-step forms). One
credential field with `"isSensitive": true` renders a password input (see
`fcode-json-schema`):

```json
{
  "title": "Connect to Linear",
  "type": "object",
  "properties": {
    "linear_api_key": { "title": "Linear API Key", "type": "string", "isSensitive": true }
  },
  "required": ["linear_api_key"],
  "ui": {
    "ui:steps": {
      "steps": [
        { "title": "Connect", "description": "Enter your Linear API key", "fields": ["linear_api_key"] },
        { "title": "Map teams", "description": "Map each Linear team to a Factorial team", "process": "settings" }
      ]
    }
  }
}
```

The process validates the key with a real API call and persists it as a team
variable. It returns no `nextProcessId` — after a successful submit the SDK
moves on to "Map teams" by itself — and no "Next" button text either: the flow
labels every submit but the last with `config.nextLabel`.

```javascript
async function main() {
  const { linear_api_key } = fcode.context.parameters;
  if (!linear_api_key) throw new Error("linear_api_key is required");

  // 1. Validate by making a real call.
  const { LinearApiClient } = fcode.import("linear-client");
  try {
    await new LinearApiClient(linear_api_key).getTeams();
  } catch (error) {
    throw new Error(`Invalid Linear API key or network error: ${error.message}`);
  }

  // 2. Persist for the pre-render and runtime processes (sensitive by default).
  //    Overwriting makes a re-run safe: the user can go back to "Connect" and
  //    submit a different key.
  await fcode.variables.set("LINEAR_API_KEY", linear_api_key);

  return {};
}
```

`install` is the app's install form, so its success is what makes the
installation `active`, before "Map teams" has run. The webhook and schedule
come from step 2, so an admin who stops after step 1 has an active
installation that syncs nothing until the mapping is saved from the settings
screen. That is acceptable here; an App that can't run at all without its
second step should do that setup in the entry step instead.

Why a flow rather than one form: the mapping dropdowns are built from Linear
data that only the submitted key can fetch, so the key must be stored by a
process *before* the second form is served. A `preRenderProcess` on
`install` itself could not do it — it runs before the user has typed
anything.

## Setup step 2 — dynamic dropdowns via `preRenderProcess`

Step 2's form maps each Linear team to a Factorial team. The dropdown options
don't exist at authoring time — they're produced at **render time** by a
helper process wired through the schema's `preRenderProcess` attribute.

The schema `$ref`s nodes under `#/variables`; the pre-render process returns
those nodes:

```json
{
  "title": "Map Linear teams to Factorial teams",
  "type": "object",
  "preRenderProcess": "settings-prerender",
  "embedFormOptions": {
    "variables": {
      "linearTeamField": { "title": "Linear team", "type": "string" },
      "factorialTeamField": { "title": "Factorial team", "type": "string" },
      "teamMappingsScaffold": []
    }
  },
  "properties": {
    "team_mappings": {
      "type": "array",
      "minItems": 1,
      "default": { "$ref": "#/variables/teamMappingsScaffold" },
      "items": {
        "type": "object",
        "properties": {
          "linear_team_id": { "$ref": "#/variables/linearTeamField" },
          "factorial_team_id": { "$ref": "#/variables/factorialTeamField" }
        },
        "required": ["linear_team_id", "factorial_team_id"]
      }
    }
  },
  "required": ["team_mappings"]
}
```

```javascript
// processes/settings-prerender/index.js — runs while the form is served
async function main() {
  const { selectField, toOptions } = fcode.import("fcode-forms");

  const linearApiKey = process.env.LINEAR_API_KEY; // stored by step 1
  if (!linearApiKey) throw new Error("LINEAR_API_KEY is not set. Run install first.");

  const { LinearApiClient } = fcode.import("linear-client");
  const linearTeams = (await new LinearApiClient(linearApiKey).getTeams())
    .map((t) => ({ id: t.id, name: t.name }));

  const { createFactorialClient } = fcode.import("factorial-sdk");
  // Listing every team is fine: teams stay in the tens even for large accounts.
  // Never list every employee this way (see fcode-json-schema §Gotchas).
  const factorialTeams = (await createFactorialClient().teams.teams.all())
    .map((t) => ({ id: t.id, name: t.name }));

  // The same process is the settings form, so it is re-opened after
  // install — scaffold the rows from the mapping already saved, not blank ones.
  const saved = JSON.parse((await fcode.datastore.get("linear.teams.mappings")) || "{}");

  return {
    // Merged into the form schema's #/variables before rendering.
    variables: {
      linearTeamField: selectField("Linear team", "Linear team.", toOptions(linearTeams)),
      factorialTeamField: selectField("Factorial team", "Maps to.", toOptions(factorialTeams)),
      // One row per Linear team, pre-filled with the current mapping where there
      // is one. On first install `saved` is {} and the rows come out unmapped.
      teamMappingsScaffold: linearTeams.map((t) => ({
        linear_team_id: String(t.id),
        ...(saved[String(t.id)] ? { factorial_team_id: saved[String(t.id)] } : {}),
      })),
    },
  };
}
```

See `fcode-forms` for the full pre-render contract.

## Setup step 2 — activate: webhook + schedule + install records

The activation process persists the mapping and creates the runtime plumbing.
**Everything it creates is recorded in the datastore so uninstall can find
it later** — this is the core lifecycle discipline:

```javascript
const MAPPINGS_KEY = "linear.teams.mappings";
const SUBSCRIPTIONS_KEY = "linear.install.subscriptions";
const SCHEDULES_KEY = "linear.install.schedules";
// Set on every schedule install creates, so uninstall finds it without the id.
const SCHEDULE_MARKER = "linear-install:projects-poll";

async function main() {
  const { team_mappings } = fcode.context.parameters;

  // Safe to re-run: a user can go back in the setup flow and submit again, and
  // the same form is re-opened as the settings screen. Overwrite the mapping and
  // create the webhook and schedule only when no earlier run recorded them.
  const recorded = async (key) => JSON.parse((await fcode.datastore.get(key)) || "[]");

  // 1. Persist the mapping (datastore = strings only → JSON.stringify).
  const mapping = {};
  for (const row of team_mappings) {
    mapping[String(row.linear_team_id)] = String(row.factorial_team_id);
  }
  await fcode.datastore.set(MAPPINGS_KEY, JSON.stringify(mapping));

  // 2. Create the Factorial webhook (employee created → linear-users-push).
  if ((await recorded(SUBSCRIPTIONS_KEY)).length === 0) {
    const { createFactorialClient } = fcode.import("factorial-sdk");
    const { getCompanyId, setupWebhook } = fcode.import("factorial-utils");
    const factorialClient = createFactorialClient();
    const companyId = await getCompanyId(factorialClient);

    // setupWebhook embeds FACTORIAL_CHALLENGE_TOKEN as the subscription's
    // challenge, and throws when the variable is unset.
    const subscription = await setupWebhook({
      factorialClient,
      subscriptionType: "employees/employee/create_with_contract",
      processSlug: "linear-users-push",
      companyId,
      name: `${fcode.team.slug}-linear-users-push`,
    });
    // Gotcha: the API response field is "type", not "subscription_type".
    const subscriptionType = subscription.type ?? subscription.subscription_type;
    await fcode.datastore.set(SUBSCRIPTIONS_KEY,
      JSON.stringify([{ id: subscription.id, subscription_type: subscriptionType }]));
  }

  // 3. Schedule the hourly poll, marked; record its id.
  if ((await recorded(SCHEDULES_KEY)).length === 0) {
    const created = await fcode.schedule.create("linear-projects-poll", {
      cron: "0 0 */1 * * *",
      allowConcurrentExecutions: false,
      input: { comment: SCHEDULE_MARKER },
    });
    await fcode.datastore.set(SCHEDULES_KEY,
      JSON.stringify([{ id: created.id, process_slug: "linear-projects-poll" }]));
  }

  return { success: true };
}
```

## Re-opened as the settings screen — show what is configured now

`settings` is the app's settings form, so the *same* form is opened
again long after install, to re-map teams or rotate the key. **It must render the
current state**, or the user is asked to re-enter configuration they cannot
see.

The pre-render above already does this for the mapping. Extending it to cover the
credential and a poll interval is the whole pattern:

```javascript
// processes/settings-prerender/index.js (continued)
const MAPPINGS_KEY = "linear.teams.mappings";
const SETTINGS_KEY = "linear.settings";

// …linearTeams / factorialTeams loaded as above…

// Never read a secret's value to echo it — only test whether one exists.
// process.env sees inherited variables too, so the key may be configured in a
// parent workspace (see fcode-core-concepts) and still count as configured.
const apiKeyConfigured = Boolean(process.env.LINEAR_API_KEY);

// Default missing state rather than throwing: a pre-render that throws makes the
// settings form unopenable, which is exactly when it is needed most.
const settings = JSON.parse((await fcode.datastore.get(SETTINGS_KEY)) || "{}");
const mapping = JSON.parse((await fcode.datastore.get(MAPPINGS_KEY)) || "{}");

return {
  variables: {
    linearTeamField: /* … as above … */,
    factorialTeamField: /* … as above … */,
    teamMappingsScaffold: /* … pre-filled from `mapping`, as above … */,

    // Plain config round-trips straight into the field default.
    pollIntervalDefault: settings.pollIntervalHours ?? 1,
    // The credential is reported, not returned.
    apiKeyLabel: apiKeyConfigured
      ? "Linear API key (configured — leave blank to keep the current one)"
      : "Linear API key",
    statusMarkdown: {
      before: apiKeyConfigured
        ? `Connected. ${Object.keys(mapping).length} team(s) mapped.`
        : "**Not connected yet.** Enter an API key to finish setup.",
    },
  },
};
```

The schema points its `default`s, its label and a status line at those nodes. Only
the added nodes are shown below — `team_mappings` and its variables from the
previous section stay as they are. The API-key field is **not** `required` —
otherwise a user who only wants to re-map a team cannot submit:

```json
{
  "preRenderProcess": "settings-prerender",
  "embedFormOptions": {
    "variables": {
      "pollIntervalDefault": 1,
      "apiKeyLabel": "Linear API key",
      "statusMarkdown": {}
    }
  },
  "properties": {
    "linear_api_key": {
      "type": "string",
      "isSensitive": true,
      "title": { "$ref": "#/variables/apiKeyLabel" },
      "markdown": { "$ref": "#/variables/statusMarkdown" }
    },
    "poll_interval_hours": {
      "type": "integer",
      "title": "Poll every (hours)",
      "default": { "$ref": "#/variables/pollIntervalDefault" }
    }
  }
}
```

The activation process then treats a blank credential as "unchanged", which is
what makes leaving it optional safe:

```javascript
const { linear_api_key, poll_interval_hours } = fcode.context.parameters;

// Blank → keep the stored key. Never overwrite a working credential with "".
if (linear_api_key) {
  const { LinearApiClient } = fcode.import("linear-client");
  await new LinearApiClient(linear_api_key).getTeams();        // validate before storing
  await fcode.variables.set("LINEAR_API_KEY", linear_api_key); // rotate
}

await fcode.datastore.set(
  SETTINGS_KEY,
  JSON.stringify({ pollIntervalHours: poll_interval_hours })
);
```

The rules this encodes — a secret is reported, never echoed; blank on submit
means "keep the current value"; the credential field is not `required`; a
pre-render defaults missing state instead of throwing — are the pre-fill
contract in `fcode-forms` (`references/advanced.md`).

The no-throw rule changes the install-flow snippet above. Throwing on a missing
`LINEAR_API_KEY` is fine while the form is only ever reached from step 1, which
just stored it — but the moment the same form is also the `SETTINGS` screen, that
throw makes it unopenable in precisely the state where the user needs it to enter
a key. Degrade instead:

```javascript
// Replaces `if (!linearApiKey) throw ...` once the form doubles as SETTINGS.
const linearTeams = apiKeyConfigured
  ? (await new LinearApiClient(process.env.LINEAR_API_KEY).getTeams())
      .map((t) => ({ id: t.id, name: t.name }))
  : []; // no key yet → empty dropdowns, and statusMarkdown explains why

// Also guard the vendor call itself: an expired key must render the form with a
// "reconnect" status, not fail the load.
```

The rule of thumb: a pre-render backing an `INSTALL`-only form may throw, because
a broken install is a dead end anyway. A pre-render backing a `SETTINGS` form
should render *something* for every state, since fixing the broken state is what
the user came to do.

## Runtime — scheduled poll with cursor + idempotency

`linear-projects-poll` pulls Linear projects into Factorial. Two datastore
keys make it incremental and idempotent:

- a **cursor** (ISO timestamp of the last run) so each run only fetches
  what changed, and
- a **dedup map** (`{ linearProjectId: factorialProjectId }`) so re-delivered
  items are skipped.

```javascript
const CURSOR_KEY = "linear:projects:last_poll_timestamp";
const SYNCED_KEY = "linear.projects.synced";

async function main() {
  const lastPollTimestamp = await fcode.datastore.get(CURSOR_KEY); // null → full sync
  const projects = await linearClient.getProjects({ updatedAfter: lastPollTimestamp || null });
  const runTimestamp = new Date().toISOString();

  const synced = JSON.parse((await fcode.datastore.get(SYNCED_KEY)) || "{}");
  for (const project of projects) {
    if (synced[project.id]) continue; // already created
    const { data, error, response } = await factorialClient.projectManagement.projects.create({
      body: { name: project.name, code: project.id }, // code = vendor id, for traceability
    });
    if (error || (response && !response.ok)) { /* collect error, continue */ }
    synced[project.id] = (data && data.data ? data.data : data).id;
  }

  await fcode.datastore.set(SYNCED_KEY, JSON.stringify(synced));
  await fcode.datastore.set(CURSOR_KEY, runTimestamp);
}
```

Per-item failures are collected and returned, never allowed to abort the run.

The dedup map is needed here because the target (the Factorial API) has no
native upsert. **When the target API offers a server-side upsert, prefer it**
and drop the dedup state entirely — idempotency becomes a property of the API
call (e.g. Airtable's `PATCH` with `performUpsert.fieldsToMergeOn`, 1–3
non-computed fields). Keep the cursor either way; keep the dedup map only for
targets without upsert.

## Runtime — webhook push

`linear-users-push` receives the employee-created webhook and upserts the
user in Linear (update if the email exists, invite otherwise):

```javascript
async function main() {
  // The platform already authenticated the caller (workspace webhookAuth) —
  // validate the payload, not the credential.
  const { id, login_email, full_name, preferred_name } = fcode.context.parameters;
  if (!login_email) {
    // Bad payload → webhook-style HTTP response, not a crash.
    return { status: 400, body: { error: { message: "Missing login_email" } } };
  }

  const linearClient = new LinearApiClient(process.env.LINEAR_API_KEY);
  if (await linearClient.userExists(login_email)) {
    await linearClient.updateUser({ email: login_email, full_name, preferred_name });
    return { action: "updated", email: login_email };
  }
  await linearClient.inviteUser({ email: login_email, full_name, preferred_name });
  return { action: "invited", email: login_email };
}
```

## Uninstall — best-effort teardown

Reverses setup using the install records, plus a sweep that needs no id: a
record write can fail after the create, and the id is then lost. Schedules
are found by the marker install put in their `comment`; Factorial
subscriptions by their `target_url`, which is `webhookUrl(<process slug>)`.
Both match exactly, so a schedule or subscription install did not create
stays. Do not sweep with `fcode.schedule.deleteForProcess(fcode.execution.process.id)`:
that id is the uninstall process's own, not the poll's, and a script has no
call that turns a slug into another process's id. Every step is wrapped in its own
try/catch and logged, so a **partial** install can still be cleaned; a
`confirm` parameter guards against accidental runs. The form asks for it as a
checkbox that keeps the red **Disconnect** button disabled until it is ticked
(`enabledWhen`, `fcode-forms` `references/buttons.md`) — no second
confirmation dialog:

```json
{
  "title": "Disconnect Linear",
  "type": "object",
  "properties": {
    "confirm": {
      "title": "I understand that disconnecting stops the sync with Linear",
      "type": "boolean"
    }
  },
  "required": ["confirm"],
  "ui": {
    "ui:submitButtonOptions": {
      "submitText": "Disconnect",
      "variant": "critical",
      "enabledWhen": "confirm",
      "disabledReason": "Tick the box to confirm"
    }
  }
}
```

The button only gates the form on screen, so the process still checks the
flag:

```javascript
async function main() {
  const { confirm } = fcode.context.parameters;
  if (!confirm) throw new Error("Set confirm = true to uninstall the Linear integration");

  // 1. Delete webhooks: recorded ids, then any subscription still pointing here.
  const { deleteWebhookSubscription, listWebhookSubscriptions } = fcode.import("factorial-utils");
  const { webhookUrl } = fcode.import("fcode-utils");
  const subscriptionIds = new Set(
    JSON.parse((await fcode.datastore.get(SUBSCRIPTIONS_KEY)) || "[]").map((sub) => sub.id));
  try {
    const target = webhookUrl("linear-users-push");
    for (const sub of await listWebhookSubscriptions(factorialClient)) {
      if (sub.target_url === target) subscriptionIds.add(sub.id);
    }
  } catch (error) { /* log, continue with the recorded ids */ }
  for (const id of subscriptionIds) {
    try { await deleteWebhookSubscription(factorialClient, id); }
    catch (error) { console.error(`Failed to delete webhook ${id}: ${error.message}`); }
  }

  // 2. Delete schedules: recorded ids, then any schedule with the install marker.
  const scheduleIds = new Set(
    JSON.parse((await fcode.datastore.get(SCHEDULES_KEY)) || "[]").map((s) => s.id));
  try {
    for (const s of await fcode.schedule.list({ keywords: SCHEDULE_MARKER })) {
      if (s.comment === SCHEDULE_MARKER) scheduleIds.add(s.id);
    }
  } catch (error) { /* log, continue with the recorded ids */ }
  for (const id of scheduleIds) {
    try { await fcode.schedule.delete(id); } catch (error) { /* log, continue */ }
  }

  // 3. Delete the credential variable, then all app datastore keys.
  try { await fcode.variables.delete("LINEAR_API_KEY"); } catch (error) { /* log */ }
  for (const key of [MAPPINGS_KEY, SUBSCRIPTIONS_KEY, SCHEDULES_KEY, CURSOR_KEY]) {
    try { await fcode.datastore.del(key); } catch (error) { /* log */ }
  }

  return { success: true };
}
```

## Adapting to another vendor — checklist

1. Replace `linear-client` with a module wrapping the vendor's SDK/API
   (`@add-package` for the dependency).
2. Step 1: swap the credential field(s) and the validation call; keep the
   store-variable step and the flow declared in its `ui:steps` — no
   `nextProcessId`.
3. Pre-render: load whatever collections the mapping needs (teams, projects,
   ledgers, …) and return them as `#/variables` nodes with
   `selectField`/`toOptions`, **plus the values already configured** so the form
   shows current state when re-opened as the settings screen — reporting whether
   a credential is set, never echoing it.
4. Step 2: keep the discipline — persist config, create webhooks/schedules,
   **record every created id in the datastore**, mark each schedule with a
   `comment` install alone sets, and create only what isn't recorded yet, so a re-run (the user going back in the flow, or the settings
   screen) adds nothing twice.
5. Runtime processes: keep cursor + dedup for polling (vendor-native upsert
   instead of the dedup map when the target API has one); keep `authMode: TEAM` +
   HTTP-style error returns for webhooks.
6. Uninstall: delete what the install records say plus what the marker
   sweep finds (schedule `comment`, subscription `target_url`; a vendor
   object needs its recorded id unless the vendor can list it by a marker),
   best-effort, behind a `confirm` flag.
