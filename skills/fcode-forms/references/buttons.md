# Submit and action buttons

Reference for `fcode-forms`: the submit button's `ui:submitButtonOptions` (`submitText`, `variant`), and action buttons — a `boolean` with `"ui:field": "button"` for a second way to submit (Check connection, Skip, Disconnect), `enabledWhen`, confirming an irreversible action with a checkbox, and a `confirm` dialog for a button that leaves the form with unsaved changes.

**The submit button** is set in the root `ui` node's `ui:submitButtonOptions`:
`submitText`, and `variant`, its look — `default` (the primary button, used
when absent), `outline`, `neutral`, `critical` (a destructive action, in red)
or `ghost`. An unknown variant logs a warning and keeps `default`.

**Action buttons** give a form more than one way to submit it: **Check
connection** next to **Save**, **Skip for now** next to **Continue**,
**Disconnect** on a settings form. Declare a `boolean` property with
`"ui:field": "button"` for each one. It renders as a button where the property
sits among the fields, and a click sets that property to `true` and submits the
form:

```json
"checkConnection": {
  "title": "Check connection",
  "description": "Tries the credentials without saving them.",
  "type": "boolean",
  "ui": { "ui:field": "button", "ui:options": { "variant": "outline" } }
}
```

Clicking it submits every value plus `"checkConnection": true`; **Save** submits
the same values without the key. The process branches on it (test the
credentials and return a `message`, or store them).

- **Label** — the property's `ui:title`, then `title`, then its name. The
  `description` (markdown) shows under the button.
- **Look** — `ui:options.variant`, the same values as the submit's; `outline`
  when absent (the usual secondary action). An unknown value logs a warning and
  keeps `outline`.
- **Validation runs as for the submit button**: with a required field empty
  nothing is submitted. So an action can't skip validation; a "Back to the
  list" action only works on a form with nothing left `required`.
- **The `true` only travels in the submission the click triggered.** After
  that submit the property goes back to what it held, so a later **Save**
  doesn't carry it.
- **Enter** in a text field always submits through the submit button, never
  an action button.
- **In a `ui:steps` wizard, put action buttons on the last step.** On an
  earlier step a click validates that step and moves on, like "Next", and the
  `true` stays with the values submitted at the end. On `"navigation": "free"`
  tabs they work on any step: a click validates and submits the whole form,
  without the fields of `locked` steps.

**Ask before a button that would lose changes (`confirm`).** An action
button's `ui:options.confirm` opens a dialog on the click, and the form is
submitted only once the user confirms:
`{ "confirm": { "title": "Log out?", "message": "You will have to log in again.",
"confirmLabel": "Log out", "cancelLabel": "Cancel" } }`. Without `title` or
`confirmLabel` the button's own label is used, and **Cancel** without
`cancelLabel`; `"confirm": true` asks with those defaults. Its use is a button
that **leaves the form** ("Look for new accounts", "Back to the list") and would
drop what the user typed, not an irreversible action, which keeps the checkbox
below.

- `"when": "always"` (the default) asks on every click. `"when": "unsaved"`
  asks only while the form holds unsaved changes, on any step: a value the user
  changed, or One filled in, counts; a change undone, or a value the form fills
  in by itself, does not. After a save that keeps the form (`keepForm`,
  `references/multi-step.md`) only later changes count, those made while it was
  running included, and a field of a locked step the save did not send still
  counts as unsaved. Any `keepForm` result is taken as a save, also from an
  action that stores nothing ("Check connection").
- `"except": ["connections"]` lists the properties (dotted paths, or what is
  inside one) this action does not lose, because its process reads them.
- A bad value never drops the question: a text that is not a non-empty
  string falls back to the default, and an unknown `when` always asks, each
  with a console warning.
  Without a draft to read, `"unsaved"` asks as well.

**Enable a button only after confirming.** Install, uninstall and action
forms already open in a dialog inside Factorial, so an irreversible action is
not confirmed with a second dialog on top: ask for a checkbox ("I understand
that disconnecting stops the sync") and keep the button disabled until it is
ticked. Name that root `boolean` property in `enabledWhen`, and say why the
button is disabled in `disabledReason` (its tooltip):

```json
{
  "type": "object",
  "properties": {
    "confirm": { "title": "I understand that disconnecting stops the sync", "type": "boolean" }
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

- The button is enabled only while the property is exactly `true`, or a list
  with at least one item (a `checkboxes` or cards list where something is
  ticked: "pick at least one" without `required`); anything else (empty,
  `false`, a string, an empty list) keeps it disabled. It follows the value
  live (untick and it disables again). While it is disabled, Enter doesn't
  submit either.
- `enabledWhen` names a property at the **root** of the form (no `"a.b"`
  paths). `disabledReason` is optional and shows only while the button is
  disabled (on hover, and to screen readers). **Mistakes fail closed:** a
  non-string `enabledWhen`, or one naming a property the form doesn't have (a
  typo), keeps the button disabled for good and logs a console error — check
  the name when a button never enables.
- An action button takes the same two keys in its `ui:options`
  (`{ "variant": "critical", "enabledWhen": "confirm", "disabledReason": "…" }`);
  each button follows its own rule.
- In a `ui:steps` form the submit's `enabledWhen` reads the whole form, so
  the confirmation may sit on any step (the last one, next to the button,
  reads best); "Next" is never disabled by it, except the one that saves to
  open a locked step (`references/multi-step.md`). A step holds its own "Next"
  with its own `enabledWhen` (§Steps within a single form), and in a
  multi-process flow a later form's submit `enabledWhen` holds the "Next"
  that submits it.
- **It only changes the form on screen.** The process still checks the value
  (`if (confirm !== true) …`) before doing anything irreversible: a submission
  can reach it without going through the form.

With "Set up with One", One never clicks an action button nor ticks the
property an `enabledWhen` names (see `set-up-with-one.md`).
