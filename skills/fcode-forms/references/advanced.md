# Factorial Code Forms — advanced

Read this for what you control of a form's look, variables, the server-side
pre-render, reacting to user input, and code blocks in messages. Enabling,
where forms appear, results, and file uploads are in `SKILL.md`; multi-step
forms in `multi-step.md`; translating form text is in `fcode-i18n`.

## How forms look inside Factorial

Factorial draws every form with its own design system (f0), so a form matches
the product around it with no styling of yours — there is no stylesheet,
theme or script to bring. What you control lives in the schema:

- **Fields and widgets** — each property's `ui` object, with the
  [react-jsonschema-form](https://rjsf-team.github.io/react-jsonschema-form/docs/)
  (rjsf **6**) `uiSchema` keys and Factorial Code's own widgets
  (`fcode-json-schema`; tables, pairing tables, OAuth, action buttons in
  `SKILL.md`).
- **Text** — titles, descriptions and `markdown` blocks in markdown (raw HTML
  is dropped), translated with `fcode.i18n` tokens.
- **The form's heading** — its root `title` / `description` (or `ui:title` /
  `ui:description` in the root `ui`); `"ui:label": false` there hides it.
- **Buttons** — `"ui": { "ui:submitButtonOptions": { "submitText": "Save", "variant": "outline" } }`
  and action buttons (`buttons.md`).
- **Layout** — steps, as a wizard or tabs, in a strip or a sidebar
  (`SKILL.md` "Multi-step forms").
- **The submit overlay message** — `embedFormOptions.loadingOverlayContent` at
  the schema root, shown under the spinner while a submission runs.
- **Room for a wide step** — `"embedFormOptions": { "width": "wide" }` at the
  root of a step's schema. Factorial opens an action form (a UI trigger's) in a
  dialog 640px wide; a step that declares it opens that dialog at 960px while it
  is on screen, so a table or a pairing table fits without scrolling sideways.
  Each step decides for itself: an upload step before a wide preview keeps the
  narrow dialog. Everywhere else the form renders inline (install, settings and
  uninstall pages, App tools, One's chat), so the key changes nothing there.
  Leave it out of a step without a wide table.

How the f0 rendering maps a few fields: a **file** field is a dropzone with
one chip per picked file (name, size, remove), its text overridable with
`ui:options.dropzoneText`; **`range`** renders as a number input rather than a
slider; the `sourceCode` field keeps its (non-f0) Monaco editor; `radio` maps
to f0's card select, because f0 has no radio control. A **select with no
`default` opens empty** (the user must pick); every other `const` opens as its
default.

## Variables

A schema can hold placeholders filled in each time the form is served:

- **Mustache tokens** inside any text, default or list — `{{newPlan}}`, or a
  section such as `{{#benefits}}* {{.}}\n{{/benefits}}`.
- **`$ref` references** that replace a whole node — `{"$ref": "#/variables/name"}`
  in place of a property, an `enum`, a `default`, a title, a `markdown`
  object or the `required` list.

```json
{
  "title": "Upgrade to {{newPlan}}",
  "type": "object",
  "properties": {
    "team": { "title": "Team to upgrade", "type": "string", "enum": { "$ref": "#/variables/teamNames" } }
  },
  "embedFormOptions": {
    "variables": { "newPlan": "Growth", "teamNames": [] }
  }
}
```

Values come from, in increasing order of precedence:

1. **`embedFormOptions.variables`** in the schema itself — fixed values, and
   the fallbacks used when nothing else sets a variable. **Only this key is
   read**: a `variables` key at the schema root is ignored by the form, so its
   values never reach a `$ref` or a token.
2. The `variables` a `preRenderProcess` returns (merged into
   `embedFormOptions.variables` when the schema is served).
3. The `variables` an earlier step returned, in a multi-process flow or a
   `nextProcessId` chain (`SKILL.md` "Multi-step forms"). Only these are
   sent back on submit, in `fcode.context.parameters.metadata.variables`.

Two rules:

- **Use `$ref` for values that must stay intact**, such as URLs. Mustache
  HTML-escapes what it inserts (`/` → `&#x2F;`), so an OAuth `authorizationUrl`
  inserted with `{{…}}` is refused by the connect button.
- **A `$ref` to a missing or empty variable removes the node.** A reference
  whose variable is absent, `null`, `false`, `0` or `""` is dropped from the
  schema, together with any object left empty. Set a variable to `null` to
  remove a property on purpose, and never `$ref` a value that may legitimately
  be `0`, `false` or `""` (a numeric default, a boolean): use a Mustache token
  or a literal, or wrap it in an object (`{ "before": "" }` survives, `""`
  doesn't).

## Server-side pre-render (`preRenderProcess`)

To compute `variables` on the server before the form is shown (a dropdown loaded
from an API, config from team variables), add a `preRenderProcess` at the schema
root set to a process slug/id. When the form is served the API runs that process
**synchronously** and merges the `variables` it returns into the schema, so the
`$ref`s resolve — without a throwaway first step. The process must return
`{ variables: { ... } }`; they land in `embedFormOptions.variables`, on top of
the schema's own fallbacks. The form's context arrives as
`fcode.context.parameters` (never trusted, below). Since it runs before any user input, it can't use
data derived from user-submitted secrets — for that, put the secret in an
earlier step of a multi-process flow and give the pre-render to the next
step's form (`SKILL.md` "Multi-step forms").
It is also where an OAuth connect field's `authorizationUrl` comes from: the
pre-render calls `fcode.oauth.start()` and injects the `authorizationUrl` it
returns. The platform mints the `state` and the PKCE pair, so never build
either by hand (see `oauth.md`).
The form is only served once the pre-render finishes, so keep it fast.

### Who is opening the form (`fcode.context.factorial`)

**`fcode.context.parameters` are never trusted** in a pre-render: on a form
opened from Factorial they are the form's context as the browser chose it, and
on a public form they are whatever the request sent. An `access_id` or
`company_id` there proves nothing.

**When Factorial reads the schema for a person** (an action form, a
form-backed UI trigger, Factorial One), the pre-render also gets
`fcode.context.factorial`, the same trusted object the form's submit process
gets when Factorial invokes it: `{ company_id, access_id, entry_point: { type,
location_id? }, product, actor: { service?, type: "user", access_id } }`. The
platform sets it from Factorial's own authenticated request, never from the
parameters, and the actor is always a person (`type: "user"`). It is **absent**
(`undefined` in JavaScript, `None` in Python) when the form is served from its
public link, and when a service reads the schema without naming a
person's access. Treat absence as "unknown viewer" and render the restrictive
version.

**When it is present, Factorial has already checked the viewer.** It applies
the action's `requiredPolicies`, and on `install`, `settings` and `uninstall`
the permission to install integrations, before it reads the schema; a viewer
who fails gets not found and the pre-render never runs. So the pre-render
needs no check of its own to return what any holder of those policies may see,
and it could not make one: the object carries no policies. Check only what is
narrower than the action's policies.

Use it to adapt the form to the person, e.g. only let the teams picked in the
App's settings see the edit field. **Leave the field out instead of hiding it
with `ui`**: Factorial One (`entry_point.type` `agent_tool`) gets the schema
without `ui`, `ui:*` and `markdown`, so a `ui:widget: hidden` field is still a
plain, fillable field there. A property whose `#/variables` reference resolves
to `null` is dropped on every surface, One included:

```json
{
  "type": "object",
  "preRenderProcess": "menu-edit-prerender",
  "embedFormOptions": { "variables": { "notice": { "before": "" } } },
  "markdown": { "$ref": "#/variables/notice" },
  "properties": {
    "menu": { "$ref": "#/variables/menuField" }
  }
}
```

Keep such a field out of the schema's own `required`, since a field that is
gone can't be required. When it must be required whenever it is there, have
the pre-render return the `required` list as a variable too (§A select of
Factorial records). The notice sits on the root schema, so the form still shows
it when the field is gone (One never shows `markdown`).

```javascript
// processes/menu-edit-prerender/index.js
async function main() {
  const factorial = fcode.context.factorial; // never fcode.context.parameters
  // Access ids of the teams chosen in settings, resolved and stored by the settings process.
  const allowed = JSON.parse((await fcode.datastore.get("menu.editorAccessIds")) || "[]");
  const canEdit = factorial !== undefined && allowed.includes(String(factorial.access_id));

  return {
    variables: {
      menuField: canEdit ? { type: "string", title: "Today's menu" } : null,
      notice: { before: canEdit ? "" : "Only the menu team can update the menu." },
    },
  };
}
```

Two limits to state in the App, not work around:

- **Leaving a field out is UX only.** Anyone can still submit the form with
  any values, so the **submit process re-checks** the same rule against *its own*
  `fcode.context.factorial` and refuses the rest.
- **The form is still listed for everyone** on the App page in Factorial. A
  pre-render can change what the form shows, not who sees it in the list.

### Pre-filling current values (install & settings forms)

An `install` or `settings` form (the reserved lifecycle slugs) re-opened later should **show what is configured
now**, not an empty form. The schema is static, so the pre-render process is
the place: read the current state from team variables and the datastore, and
return it as `#/variables` nodes the schema's `default`s point at. When
`fcode.context.factorial` is present, Factorial opened the form only for a
person who may install integrations in the company, so the pre-render returns
the current values without checking the viewer; secrets still go out only as
set or not set (below). When it is absent (a lifecycle form made public), it
returns no current values. A worked
example is in `fcode-examples` (`references/custom-app-linear.md`).

```json
{
  "type": "object",
  "preRenderProcess": "acme-settings-prerender",
  "embedFormOptions": {
    "variables": {
      "syncIntervalDefault": 60,
      "apiKeyLabel": "Acme API key",
      "statusMarkdown": { "before": "" }
    }
  },
  "properties": {
    "sync_interval_minutes": {
      "type": "integer",
      "title": "Sync interval (minutes)",
      "minimum": 1,
      "default": { "$ref": "#/variables/syncIntervalDefault" }
    },
    "acme_api_key": {
      "type": "string",
      "isSensitive": true,
      "title": { "$ref": "#/variables/apiKeyLabel" },
      "markdown": { "$ref": "#/variables/statusMarkdown" }
    }
  }
}
```

```javascript
// processes/acme-settings-prerender/index.js
async function main() {
  const configured = Boolean(process.env.ACME_API_KEY);
  const stored = JSON.parse((await fcode.datastore.get("acme.settings")) || "{}");

  return {
    variables: {
      // Plain config round-trips as the field's default. A stored 0 would drop the
      // default (a `$ref` to 0 removes the node), so the schema's minimum is 1.
      syncIntervalDefault: stored.syncIntervalMinutes ?? 60,
      // A secret is NEVER echoed — only whether one exists.
      apiKeyLabel: configured
        ? "Acme API key (configured — leave blank to keep the current one)"
        : "Acme API key",
      statusMarkdown: {
        before: configured
          ? "Connected."
          : "**Not connected yet.** Enter an API key to finish setup.",
      },
    },
  };
}
```

**Never send a stored secret back to the form** — the schema response lands in
the browser DOM. Report *whether* a credential is set (label, description, or a
`markdown` status line, as above) and let a blank submit mean "keep the current
value": the submit handler writes the variable only when the field is
non-empty, and the field must **not** be `required`, or a user changing another
setting can't submit. The platform backs this up: when it serves a schema it
removes `default`, `examples` and `const` from every `isSensitive` field (and
from everything below one, plus the `variables` such a value referenced), so a
secret returned as a field default never leaves the server. It cannot see a
secret written into a label, a description, a `markdown` block, a field that
isn't `isSensitive` or a `variables` node used elsewhere — those still reach the
browser, so the rule stands. Two more things:

- **Read variables through `fcode.env` / `process.env`, not by listing them.**
  A pre-render sees inherited variables from parent workspaces too
  (`fcode-core-concepts`), so a value can be configured without this workspace
  owning it — which is exactly what should be shown as "configured".
- **A pre-render failure fails the form load**, so a settings form whose
  pre-render throws becomes unopenable. Default missing state instead of throwing
  (`?? 60`, `|| "{}"`), and reserve throwing for genuinely unusable state.

## A select of Factorial records

Employees, teams, workplaces and legal entities have native pickers
(`fcode-json-schema` §Factorial records). For any other record (a time-off
allowance or leave type, a project, a cost center, a job role), and for part of
a supported kind (only the Portuguese legal entities), load the choices in a
`preRenderProcess` and serve a select. **Never ask for the record's ID as
text.**

The pre-render returns each select as a whole property, a `oneOf` of
`{ const, title }` with the ID as a string, and the form's `required` list with
it. When there is nothing to choose it returns the property as `null` and says
why in a notice: an empty `oneOf` is not a valid select, and a field that is
gone can't stay in `required`. It does the same when nobody is known to be
opening the form (`fcode.context.factorial` absent, as on a public link), so
the company's records never reach an anonymous visitor.

```json
{
  "type": "object",
  "title": "Compensatory rest",
  "preRenderProcess": "compensatory-rest-prerender",
  "embedFormOptions": { "variables": { "notice": { "before": "" } } },
  "markdown": { "$ref": "#/variables/notice" },
  "required": { "$ref": "#/variables/required" },
  "properties": {
    "legalEntityId": { "$ref": "#/variables/legalEntityField" },
    "allowanceId": { "$ref": "#/variables/allowanceField" }
  }
}
```

```javascript
// processes/compensatory-rest-prerender/index.js
const selectField = (title, records, label) =>
  records.length === 0
    ? null
    : {
        type: "string",
        title,
        oneOf: records.map((record) => ({ const: String(record.id), title: label(record) })),
      };

/** The restrictive form: no records, and a notice that says why. */
const withoutChoices = (notice) => ({
  variables: {
    legalEntityField: null,
    allowanceField: null,
    required: [],
    notice: { before: notice },
  },
});

async function main() {
  // A public link or a service read has no trusted viewer: list nothing.
  if (fcode.context.factorial === undefined) {
    return withoutChoices("Open this form from Factorial to fill it in.");
  }

  const { createFactorialClient } = fcode.import("factorial-sdk");
  const factorial = createFactorialClient();

  let legalEntities;
  let allowances;
  try {
    [legalEntities, allowances] = await Promise.all([
      factorial.companies.legalEntities.all(),
      // Compensatory rest is the time off funded by overtime hours.
      factorial.timeoff.allowances.all({ query: { by_overtime: true } }),
    ]);
  } catch (error) {
    // A pre-render that throws leaves the form unopenable: say what failed instead.
    console.error("Could not load legal entities or allowances", error);
    return withoutChoices("Factorial could not be reached. Try again in a few minutes.");
  }

  const legalEntityField = selectField(
    "Portuguese legal entity",
    legalEntities.filter((entity) => entity.country === "pt"),
    (entity) => entity.legal_name
  );
  const allowanceField = selectField(
    "Compensatory rest allowance",
    allowances,
    (allowance) => allowance.name
  );

  const required = [];
  const missing = [];
  if (legalEntityField) required.push("legalEntityId");
  else missing.push("a Portuguese legal entity");
  if (allowanceField) required.push("allowanceId");
  else missing.push("a time-off allowance funded by overtime");

  return {
    variables: {
      legalEntityField,
      allowanceField,
      required,
      notice: {
        before: missing.length ? `Create ${missing.join(" and ")} in Factorial first.` : "",
      },
    },
  };
}

module.exports = { main };
```

- **The list is what the App may see**, not what the person filling in the
  form may see: the pre-render reads the API with the App's installation token.
  Narrow it with the API's filters to the records that make sense for this form.
- **Never on a public form.** With the App's token, a pre-rendered select would
  hand the company's records to anyone with the link. Return the restrictive
  version when `fcode.context.factorial` is absent, as above (§Who is opening
  the form).
- **Size it for the biggest customer.** Every option ships in the schema. Keep
  a list that can grow to thousands (all projects, all cost centers) down to a
  couple of hundred with the API's filters (`fcode-json-schema` §Gotchas).
- **The submit process re-checks every ID.** Parameters are untrusted, so check
  that each ID is one the pre-render would offer, with the same filter (a
  Portuguese legal entity, an allowance funded by overtime), and refuse
  anything else with a clear message.
- **A pre-render failure fails the form load.** Catch an API error, log it, and
  return the fields as `null` with a notice that says what failed, as above, so
  the form still opens.
- **The server does not enforce a `required` that comes from a variable.** It
  validates the schema without the pre-render's values, so the submit process
  checks that each field is there.

## Reacting to user input

A schema cannot run code in the browser, so a form cannot reformat a value or
compute one field from another while the user types, and there is no page of
yours around it to hook into. Use what the schema and the server offer:

- **Show or hide fields** from another field's value with conditional fields
  (top-level `dependencies`, `fcode-json-schema`).
- **Round-trip to the server** with an action button (such as **Check
  connection**) whose process answers with a message or inline errors, or with
  a multi-step form whose next step is built from what the previous one stored
  (`SKILL.md`).
- **Normalise values in the process** that receives the submission, which has
  to check them anyway.

## Code blocks in messages

**Code blocks get a Copy button.** Every fenced code block in those messages
shows a bar with **Copy**, which copies the code as written. For a long command
the admin only needs to paste (an install line, a config file), add `collapsed`
after the language to hide the code behind **Expand/Collapse** (Copy still works),
and `title="…"` to label the bar (without it the bar shows the language). The
language is required: the first word after the fence is always taken as the
language, so ```` ```collapsed ```` is a block in a language called
"collapsed", not a collapsed block.

`collapsed` is not a protection: it only hides the code on screen, and anything
in the block reaches the caller and the page, so keep secrets out of it.

````js
return { message: [
  "Open PowerShell on the server, then copy this command and paste it there:",
  "",
  '```powershell collapsed title="Install command"',
  installCommand.replace(/\r?\n/g, " "),
  "```",
].join("\n") };
````

Keep the command on one line inside the block, and never let a value put a
backtick fence (```` ``` ````) in it: either ends the block early, the rest
renders as markdown, and Copy copies a truncated command. Say in the text around
it what it does: the admin may copy it without reading it. Inline `` `code` ``
gets no bar.
