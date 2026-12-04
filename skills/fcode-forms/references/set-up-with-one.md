# Set up with One

Reference for `fcode-forms`: the "Set up with One" button — a `"type": "object"` property with `"ui:field": "launch-one"` that hands the form to One (Factorial's AI assistant) to fill in, its `label` / `prompt` / `context` options, and how One fills the form.

A long setup, or a pairing table with hundreds of rows, can be handed to One
(Factorial's AI assistant) from the form itself. Add a `"type": "object"`
property drawn by `"ui:field": "launch-one"`: it shows only the button, submits
nothing, and inside Factorial opens a new conversation with One about this form.

```json
"setupWithOne": {
  "type": "object",
  "ui": {
    "ui:field": "launch-one",
    "ui:options": {
      "label": "Set up with One",
      "prompt": "Set up the NetSuite integration",
      "context": "The subsidiary chosen so far: \"{{subsidiary}}\". Use the subsidiary of the company's main legal entity. Match accounts by number first, then by meaning; never pick a parent account."
    }
  }
}
```

- **Add it only where One can work the values out**: records to match by
  meaning (a mapping, a pairing table), values in the company's own data or
  documents (a policy, the handbook), or a setup the `context` can describe in
  words. Leave it off a form only the admin can answer (credentials, choices
  that are theirs to make) and off a short form that is quicker to fill in by
  hand: a button that leaves most fields empty costs the admin more than it
  saves.
- **When the values live in another system, have One ask for them.** A form may
  need identifiers or codes that only another tool holds, so One cannot find
  them in Factorial. If that tool can export them (a CSV) or show them on one
  screen (a screenshot), the `context` tells One to ask the admin for exactly
  that export, then fill the form in from it: name the export or screen as the
  other tool calls it, and say which column or label goes to which field. One
  asks in the conversation, reads the file the admin attaches and proposes the
  values. What it read reaches the form as part of a short note (about 8,000
  characters), so this suits dozens of rows, not thousands: for those, have the
  app read the other system itself and fill a pairing table.

  ```json
  "context": "The NetSuite internal ids of the subsidiaries are not in Factorial. Ask the admin for the CSV export of Setup > Company > Subsidiaries in NetSuite (or a screenshot of that list), then fill in each subsidiary's internal id from its Internal ID column, matching rows by name."
  ```
- **`label`** (required) is the button text and **`prompt`** (required) the
  short message shown in the conversation as the user's. **`context`** is
  longer instructions sent along unseen: how this app is set up, what to match
  by, what to leave alone. **`section`** names the field or pairing section One
  works on; without it, the whole form. A form may have several buttons, for
  example one per pairing table with its own `section`, placed where it should
  appear.
- **`collapse: true`** (off by default, and only with `section`) moves the
  button into that section, right after its title and description, and starts
  the section's content collapsed under a "Show the full form" toggle beside it.
  Collapsed fields stay in the form: they keep their values, validate and are
  saved, and one with an error opens. Secret, file and hidden fields never
  collapse, nor do action buttons and the confirmation an `enabledWhen` names:
  they stay in sight. Change the toggle's text with `labels.showForm` and
  `labels.hideForm`. Without a `section`, `collapse` is ignored with a console
  warning; where the button isn't shown, nothing collapses.
- **`{{field}}` and `{{variable}}`** in `prompt` and `context` are filled in
  from the form's current values when the user clicks. Only plain names, no
  Mustache sections. Secret, file and hidden fields (and anything holding one),
  and variables that only feed secret fields, are filled in as empty.
- **What One does.** It reads the form as it stands, with the user's edits,
  and proposes: values for the fields the user has not changed, and a
  suggestion with a reason for each open pairing row, marked **Suggested by
  One**. On a confirmed row it disagrees with, the pair stays and the row offers
  **One suggests X** with **Use**. It never fills a secret, file or hidden
  field, never proposes a value for an action button or for the property an
  `enabledWhen` names (only the admin confirms), never touches a field the
  user changed or a row they dismissed, and
  **never saves the form or runs the process**: the user reviews and saves. After
  the save, One reports the result in the same conversation.
- **What One knows of your app** is the button's texts and the form's titles,
  descriptions and choices. Write `context` for a person setting the app up for
  the first time. The user's company data One looks up itself.
- **Never put secrets in `prompt` or `context`**: they go to One. Do not ask One
  to choose notification recipients or to tick confirmations for the user; it
  won't.
- **Where the button shows** is the host's decision: on forms opened from
  Factorial (Integrations, the App's page, trigger forms) for users and
  companies with One. It renders nothing in the form card One itself shows in
  a conversation, on a public form, or for a company without One, so the
  schema stays valid everywhere.

A complete sample, with a button for a pairing table, is in `fcode-examples` (`references/pairing-table.md`).
