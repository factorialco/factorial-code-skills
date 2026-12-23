# Submit and action buttons

Reference for `fcode-forms`: the submit button's `ui:submitButtonOptions` (`submitText`, `variant`), and action buttons — a `boolean` with `"ui:field": "button"` for a second way to submit (Check connection, Skip, Disconnect), `enabledWhen`, and confirming an irreversible action with a checkbox.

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
credentials and return a `message`, or store them). For a button on each
record of a table, use the table's `rowActions` (`tables.md` "Buttons on each
row").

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
- **In a `ui:steps` form, put action buttons on the last step.** On an earlier
  step a click validates that step and moves on, like "Next", and the `true`
  stays with the values submitted at the end.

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
  reads best); "Next" is never disabled by it. A step holds its own "Next"
  with its own `enabledWhen` (§Steps within a single form), and in a
  multi-process flow a later form's submit `enabledWhen` holds the "Next"
  that submits it.
- **It only changes the form on screen.** The process still checks the value
  (`if (confirm !== true) …`) before doing anything irreversible: a submission
  can reach it without going through the form.

With "Set up with One", One never clicks an action button nor ticks the
property an `enabledWhen` names (see `set-up-with-one.md`).
