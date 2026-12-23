# Multi-step forms — `ui:steps`, multi-process flows, `nextProcessId`

Reference for `fcode-forms`. Which of the three mechanisms to pick is in `SKILL.md` "Multi-step forms"; this file has the detail of each: steps within one form (`ui:steps`, wizard or `"navigation": "free"` tabs, a step's `enabledWhen`), multi-process flows (`process` steps, the worked install example, `steps` + `variables` state, re-running on back), and chaining with `nextProcessId`.

## Steps within a single form (`ui:steps`)

Declare steps in the schema's root `ui` node, assigning each property to a step.
The SDK shows one step at a time with a "Next" button; only the **last** step's
button submits and starts the (single) execution, which receives every collected
parameter exactly as a one-page form would — process code needs no changes.

```json
"ui": {
  "ui:steps": {
    "config": { "layout": "tabs" },
    "steps": [
      { "title": "About you", "description": "Optional text", "fields": ["name"] },
      { "title": "Details", "fields": ["age", "subscribe"] }
    ]
  }
}
```

- `config` (optional): `layout` — `"tabs"` (default) or `"sidebar"`;
  `navigation` — `"linear"` (default, the wizard described here) or `"free"`
  (tabs of a settings screen, below); `nextLabel` / `backLabel` — button
  labels, default `"Next"` / `"Back"`. An unknown `layout` or `navigation`
  falls back to its default with a console warning. `ui:submitButtonOptions`
  (its `variant` and `enabledWhen` included) applies to the **last** step's
  button; the "Next" buttons keep the primary look and are never held by the
  submit's `enabledWhen`.
- **A step can hold its "Next" until it is answered** with its own
  `enabledWhen` and `disabledReason`, the keys of §Submit and action buttons:
  `{ "title": "What to do", "fields": ["capabilities"], "enabledWhen":
  "capabilities", "disabledReason": "Tick at least one" }`. "Next" stays
  disabled, with the reason as its tooltip, until that root property is `true`
  or a list with at least one item, and the step navigation doesn't go past
  the step either. On the last step it holds the submit too, together with the
  submit's own `enabledWhen`. Use it for a step that needs an answer ("tick at
  least one" under a checkboxes or cards list, an authorisation box) instead of
  `required`, which draws a "*" and lets the user press "Next" into an error.
  Only a `fields` step takes it: a `process` step ignores it with a console
  warning (its form's own submit `enabledWhen` holds it, §Multi-process
  flows), and with `navigation: "free"` there is no "Next" to hold. The
  process still checks the answer: a submission can reach it without the form.
- A step can set its own `nextLabel` / `backLabel`, which win over `config`
  for that step (`{ "title": "Credentials", "fields": ["apiKey"], "nextLabel":
  "Verify key" }`). On the last step, `nextLabel` replaces the submit text.
- **A step can hold its "Next" until it is answered** with `enabledWhen` and
  `disabledReason`, the same keys as the submit's: `{ "title": "What to do",
  "fields": ["capabilities"], "enabledWhen": "capabilities", "disabledReason":
  "Tick at least one" }`. "Next" stays disabled — and the step navigation
  doesn't go past it — until that **root** property is `true` or a non-empty
  list (a checkbox list with something ticked). On the last step it holds the
  submit too, together with the submit's own `enabledWhen`. It doesn't apply
  with `"navigation": "free"` (there is no "Next"), and only a step listing
  `fields` takes it: a `process` step ignores it with a console warning, since
  its process's form holds its "Next" with that form's submit `enabledWhen`.
- **Write the button labels in the form's language.** The defaults ("Next",
  "Back", the submit's "Submit") are English whatever the `locale`: set
  `nextLabel`, `backLabel` and `ui:submitButtonOptions.submitText` with
  `fcode.i18n` tokens (`fcode-i18n`) in any form that isn't English-only.
- "Next" validates only the fields on screen (including that step's share of
  `required`), and the view moves to the first error; a Back button and the
  step navigation revisit completed steps without losing input, and unreached
  steps stay disabled.
- **The form's own heading shows once**, above the step navigation: its root
  `title` and `description` (or `ui:title` / `ui:description`), with each
  step's own title and description under it. Don't repeat the form's title in
  every step. `"ui:label": false` in the root `ui` (or in its `ui:options` or
  `ui:globalOptions`) hides it, as on a single-page form.
- Properties not listed in any step are appended to the last one; an unusable
  `ui:steps` falls back to the ordinary one-page form with a console warning.
- Supports root-level `properties` + `required` + `dependencies`; root-level
  `oneOf`/`allOf` compositions are not split into steps.

**Tabs for a settings form (`"navigation": "free"`).** A wizard suits an
install flow; a `settings` form split into sections should not make the admin
press "Next" through every section to change something in the last one. Set
`"config": { "layout": "tabs", "navigation": "free" }` and the steps become
tabs of one form:

- Every step is reachable from the start, in any order. Moving between steps
  validates nothing and keeps what was typed; no step shows as completed.
- The submit button is on every step, with its `ui:submitButtonOptions`
  (`submitText`, `variant`, `enabledWhen`, `disabledReason`). There are no
  "Next" or "Back" buttons, so `nextLabel` / `backLabel` and a step's own
  `enabledWhen` don't apply.
- Submitting validates the whole form, steps never opened included, and sends
  every step's values (the defaults of unopened steps too), as a one-page form
  would. If anything fails nothing is submitted: every step with an error is
    marked in the navigation, the first one opens with its field focused. An
  error that depends on another field (a condition, a check across steps)
  clears as soon as that field is fixed. Field errors the process returns are
  marked and opened the same way.
- The submit's `enabledWhen` may name a property on any step.
- It applies to a form's own steps only: a form that declares `process` steps,
  and a process step's form, ignore it with a console warning (a flow stays
  linear).

## Multi-process flows (`process` steps)

The entry form's `ui:steps` declares every step of the wizard, including the
forms other processes serve: a step with `process: "<slug>"` instead of
`fields` renders that process's whole form. The user sees one navigation for
the whole flow, and the SDK moves from one process to the next on its own.

Worked example — an install form that takes a third-party API key, then maps
teams in a second form whose dropdowns are fetched with that key. The entry
process `vendor-setup` owns the flow:

```json
{
  "title": "Connect Vendor",
  "type": "object",
  "properties": {
    "vendor_api_key": { "title": "Vendor API key", "type": "string", "isSensitive": true }
  },
  "required": ["vendor_api_key"],
  "ui": {
    "ui:steps": {
      "steps": [
        { "title": "Connect", "description": "Enter your API key", "fields": ["vendor_api_key"] },
        { "title": "Map teams", "description": "Map each Vendor team", "process": "vendor-setup-mapping" }
      ]
    }
  }
}
```

```js
// processes/vendor-setup/index.js — runs when "Connect" is submitted
async function main() {
  const { vendor_api_key } = fcode.context.parameters;
  const { VendorClient } = fcode.import("vendor-client");
  await new VendorClient(vendor_api_key).getTeams(); // throws on a bad key
  await fcode.variables.set("VENDOR_API_KEY", vendor_api_key); // overwrite: safe to re-run
  return {}; // no nextProcessId: the flow moves on to "Map teams"
}
```

`vendor-setup-mapping`'s schema sets `preRenderProcess`, and that pre-render
reads `VENDOR_API_KEY` to load the vendor's teams into `#/variables` — it runs
when the "Map teams" form is served, after the key is stored, which a
pre-render on the entry form never could. The full app (Linear, mapping
pre-render, activation, settings, uninstall) is `fcode-examples`
(`references/custom-app-linear.md`).

The rules:

- **The entry form owns the flow.** Only the first form declares the flow's
  steps and its `config` (`layout`, `nextLabel`, `backLabel`), which applies
  throughout. A later form's own `process` steps and `config` are ignored.
  A flow is always linear (`navigation: "free"` is ignored), and each page
  keeps its own form's heading.
- **A `process` step can have sub-steps.** When that process's own form
  declares `ui:steps` with two or more `fields` steps, they show one level
  below the process step in the navigation (`2.1`, `2.2`, …) once the form
  loads. Until then the process step is a single item. They behave like
  in-form steps: only the last one submits, running the process once. Without
  its own `ui:steps`, the process step renders as one page. Use this for a
  long form served by a later process: the flow keeps one navigation, and the
  form keeps its steps when it is opened on its own.
- **`fields` steps first, at least one of them.** They split the entry form
  and are submitted together to the entry process. A `fields` step after a
  `process` step is dropped with a console warning; with no `fields` step at
  all, the whole `ui:steps` is ignored and the form renders as a single page.
- **`process` takes a slug**, like `nextProcessId`. On the marketplace path
  the platform rewrites the slugs into its own action ids — never write ids.
- **Every process in the flow has its form enabled with the same access as
  the entry.** Each step loads and submits its own form through the `form`
  entry point, wherever the flow started. A step that isn't a form, or a
  private step after a public entry, answers not found in the middle of the
  flow, and the user is left on an error with no way back. A flow started from
  a UI trigger needs nothing more: only the entry runs at the trigger's
  location, and every later step runs as a plain form. Don't give a later step
  its own `uiTrigger`: it adds a second button at that location, and that
  location's guard then applies to the step wherever it opens, One's chat
  included. Without it, nothing of the entry protects a later step: Factorial
  checks only the step's own `factorial.requiredPolicies`, and anyone with its
  form access can open it directly. Give each step the policies the data it
  reaches needs (`fcode-factorial-actions`).
- **No `nextProcessId` on the default path.** After each successful submit the
  SDK moves to the next declared step. Every submit button but the last is
  labelled `config.nextLabel`; the last honours `ui:submitButtonOptions`.
  A page that moves the flow on still submits its form to its process, so its
  "Next" waits for that form's own `ui:submitButtonOptions.enabledWhen` (on
  its last sub-step when it has sub-steps): put a confirmation needed before
  moving on (an authorisation box) in the later form's submit options, not on
  the entry form's `process` step. Per-step `nextLabel` / `backLabel` work on
  `process` steps too; when that form has sub-steps, `nextLabel` goes on the
  sub-step that submits it and `backLabel` on the first one, whose Back
  leaves it.
- **State carries forward as in a chain**: each process receives the earlier
  forms' data and results in `fcode.context.parameters.steps`, and a returned
  `variables` node reaches the following forms.
- **Every process in a flow must be safe to re-run.** The user can go back to
  any step already reached; it reopens filled with what was submitted (a
  process step with sub-steps reopens on its last sub-step), and
  submitting it again re-runs its process and discards every later step's
  `steps` entries, data and variables. Overwrite variables and datastore keys
  rather than appending, and look up webhooks or schedules (or the ids you
  recorded for them) before creating them.
- **Going back drops unsubmitted input, after a confirmation.** Leaving a
  process step for an earlier one, when the user changed a value there
  (sub-steps included), asks first. Moving between a step's own sub-steps never
  asks, and values from schema defaults or a pre-render don't count as
  changes. The wording comes from the entry form's `config`: `leaveTitle`,
  `leaveMessage`, `leaveConfirmLabel`, `leaveCancelLabel` (English defaults).
- **An install flow activates the installation at step 1.** When its entry
  process, `install` (`fcode-factorial-actions`), succeeds, the installation
  becomes `active`, so the later process steps run on an active installation,
  and a user who abandons the flow there leaves it active. Do the setup the App
  can't run without in the entry step.

- **Factorial One fills in each step of a lifecycle flow as it opens.** When
  One opens an `install` or `settings` form in the web chat, each `process`
  step is read only once the user has sent the steps before it, so its
  pre-render sees what they saved (an API key from step 1 that step 2's
  pre-render uses to list options, say). The card hands One the step as it
  read it, so One adds no read of its own; going back to a step reads it
  again, as for any user, and One reuses its proposal if the step did not
  change. One reads the conversation, looks up the Factorial data the step
  needs, and the step opens with its values over the pre-render's; the user
  reviews and sends it. If One cannot propose values, the step opens as the
  pre-render built it. Keep `uninstall` single-process: the App is
  deprovisioned once its uninstall action succeeds, so a flow can't run past
  its entry step. To make a flow fillable:
  - Have each step's process store what the next step needs (a team variable
    or the datastore) and read it back in the next step's pre-render, as the
    Linear setup does with its API key: a pre-render only receives the form's
    context parameters (`fcode.context.parameters`), and the `variables`
    a step returns resolve the next step's `$ref`s without reaching its
    pre-render.
  - Hidden fields are never proposed: they keep their default or the
    pre-render's value.
  - Give options human titles: One picks an option by its meaning and
    proposes its value.
  - Name in a field's title or description the Factorial record it takes
    ("the Factorial legal entity", "the responsible employee"): One looks it
    up by that name when the step opens.
  - Say in the entry process's `agentTool.description` what each step holds
    and what to keep — for example that rows are matched by position, or that
    a proposed list replaces the step's whole list. One reads only the entry
    process's contract, and only with `agentTool.enabled` on; a `process`
    step's own contract is not read. Enabling it also makes `install` or
    `settings` a One tool: the web chat still opens the card, but on clients
    without it (mobile, external assistants) One may run the process from the
    chat once the user approves.

**Skipping later steps.** A step's process may return `skipSteps`, a list of
the slugs of later `process` steps that don't apply (an install flow that skips
a setup step already done). The flow passes over them, shows them as skipped,
and the last step that still applies submits the flow. Only steps after the
current one can be named: any other name is ignored with a console warning, as
is a value that is not a list.

**Overriding the next step.** A process may still return `nextProcessId`:

- naming a **later declared step**, the flow jumps there and the steps in
  between show as skipped;
- naming a process the flow **doesn't declare**, the flow resets: its
  navigation and history go away, and that process's form renders on its own,
  honouring its own `ui:steps`. `steps` and `variables` still carry forward,
  and the console warns. Treat this as an exit from the wizard, not a branch
  inside it.

## Chaining processes (`nextProcessId`)

Each form is its own process, and each process names the next form to show by
returning its **slug** — use this when the route is decided at run time, not
for a fixed sequence (declare a flow for that):

```js
return { nextProcessId: "collect-shipping-address" };
```

The field name is still `nextProcessId` and it accepts a slug or an id — use the
slug, so the same chain works in every workspace.

The SDK then renders the form for `nextProcessId`. Each later step receives all
previous steps' data and results in `fcode.context.parameters` under a `steps`
array. Return a `variables` node alongside `nextProcessId` to pass state forward.
A chain has no shared navigation and no way back: each form replaces the last.
