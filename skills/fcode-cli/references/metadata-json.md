# Process metadata — `metadata.json`

Reference for `fcode-cli`: every field of `processes/<slug>/metadata.json` (name, tags, `webhook`, `factorial`, legacy `form` / `uiTrigger`), worked examples, and the push/pull rules for each field.

## Fields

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
| `webhook` | object, optional | Webhook trigger: `enabled` (boolean) turns the process's webhook endpoint on; `authMode` (`NONE` \| `TEAM` \| `CUSTOM`) says how callers authenticate — public, the workspace's `webhookAuth` (its own in `settings.json`, else inherited), or its own; `auth` (`{ headerName?, variableKey }`, only with `CUSTOM`) names the header and the team variable holding the expected token; `allowedOrigins` (string[]) and `rateLimit` (`{ maxRequests, periodInSeconds }`) limit which websites call it and how often |
| `factorial` | object, optional | How the process is exposed to Factorial as a **Factorial Action** (see `fcode-factorial-actions`): `enabled` (boolean, master switch); `awaitResult` (boolean, default `true`, Factorial waits for the result); `requiredPolicies` (`string[][]`, OR of AND-groups of Factorial policy keys, only the supported keys `fcode policies:list` prints — any other fails the push, see `fcode-factorial-actions`); and one sub-block per entry point, each with its own `enabled` — `uiTrigger` (`locationId`, required when enabled, ≤ 200 chars; `label`, the only field taking `fcode.i18n("key")` tokens; `icon`), `form` (`appTool`, offer the form on the App's own page in Factorial; `public`, open the form to anyone holding its link with no Factorial account — the switch for the legacy `form.authMode`, see `fcode-factorial-actions`), `agentTool` (the Factorial One tool contract: `description`, `effect` `READ` \| `WRITE` \| `DESTRUCTIVE` — unset counts as destructive —, `whenToUse`, `whenNotToUse[]`, `preconditions[]`, `doesNotDo[]`, `degradation`, `simulatesFor`) and `backend` |
| `form` | object, optional | **Legacy**, mirrored with `factorial.form`: `enabled` (boolean) is the Forms flag (see `fcode-forms`); `authMode` (`FACTORIAL`, `NONE`) decides whether a caller needs a Factorial account, and `factorial.form.public` is the switch for it. `form.appRole` is retired: `fcode push` refuses a process that carries it (lifecycle forms are the reserved slugs, see `fcode-factorial-actions`) |
| `uiTrigger` | object, optional | **Legacy**, mirrored with `factorial.uiTrigger` (see `fcode-ui-triggers`): `enabled`, `locationId`, `label`, `icon`, and `awaitResult` (now `factorial.awaitResult`) |
| `lifecycleRole` | — | Not a file field: `INSTALL` \| `SETTINGS` \| `UNINSTALL` \| `SYNC`, derived by the platform from the reserved slugs `install`, `settings`, `uninstall`, `sync`; reported by the CLI and API, never written to `metadata.json` (see `fcode-factorial-actions`) |

## Examples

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
    "requiredPolicies": [["company.manage_timeoff"], ["company.manage_admins"]],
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

## Notes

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
- **`webhook.allowedOrigins` restricts browsers, it doesn't authenticate.** List up to
  50 origins as scheme and host (`https://portal.example.com`), plus the port if it
  isn't the default, with no path or wildcard. A page on any other site gets a `403`,
  and so does a link, an `<img>` or any other plain `GET` from another site, even a
  listed one: browsers send no `Origin` with it, so call the webhook with `fetch`. A
  call from outside a browser (a server, `curl`) is still accepted. Set `authMode` too
  when the caller is a server; never put its token in a page, where every visitor can
  read it.
- **`webhook.rateLimit` caps the calls to that one webhook**, all callers together but
  counted apart in each workspace, so every installation of an App has its own:
  `{ "maxRequests": 30, "periodInSeconds": 60 }`, at most 10,000 requests and 3,600
  seconds. Calls over it get a `429`. It can only tighten the workspace plan's limit: a push
  with a higher one fails. It is approximate, so don't rely on it for exact quotas.
- **Deleting `allowedOrigins` or `rateLimit` from the file removes it** on the next
  push, unlike `authMode`. Both are published with the process's version, so a call
  that names an older version gets that version's limits, or none if it had none.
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
