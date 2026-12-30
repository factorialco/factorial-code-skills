# Pairing tables

Reference for `fcode-forms`: mapping many Factorial records to another system's records with `"ui:field": "pairing"` — row statuses, `x-fcode-suggestion` proposals (never `default`), typed rows, your own status labels (`x-fcode-status`), "Not mapped", and building the table in a `preRenderProcess`.

Integrations map Factorial records to their counterparts elsewhere: expense
accounts to a NetSuite chart of accounts, payroll concepts to DATEV wage types,
absence types to an official code list. One dropdown per record turns hundreds
of records into a form nobody can review. Mark the section
`"ui:field": "pairing"` and Factorial draws it as one table: per row the
Factorial record, a searchable picker of the other system's records (a text
input where they can't be listed, see "Typed rows" below), and a
status — **Confirmed** (has a value, including an explicit "Not mapped"),
**Suggested** (the picker shows the proposal, marked as not chosen yet; the
app's reason on hover), **No longer available** (the stored pair is no longer a
choice) or **Needs a choice**. Above the table, counts in the same words
(**Confirmed: 3 · Suggested: 2 · Needs a choice: 1**, statuses no row has left
out, a no-longer-available row counted as needing a choice) cover every row the
table lists, and **Accept N suggestions** accepts every pending proposal it
lists; each suggested row has its own **Accept**. From 10 listed rows, with
some confirmed and some not, **Hide confirmed** leaves the rows still to do on
view and then reads **Show confirmed (N)**. A row confirmed while it is on
stays in place until it is turned on again; suggested rows are never hidden
(so Accept N suggestions only accepts rows on view), and the filter turns
itself off once it hides nothing.

```json
"accounts": {
  "type": "object",
  "title": "Expense accounts",
  "ui": {
    "ui:field": "pairing",
    "ui:options": {
      "columns": ["Factorial", "NetSuite"],
      "inUseNote": "Only the accounts your expense categories use are listed.",
      "labels": { "addRow": "Add account" }
    }
  },
  "x-fcode-choices": [
    { "const": "", "title": "Not mapped" },
    { "const": "6100", "title": "6100 · Travel" },
    { "const": "6200", "title": "6200 · Meals" }
  ],
  "properties": {
    "acc_12": { "type": "string", "title": "Travel", "default": "6100" },
    "acc_13": {
      "type": "string",
      "title": "Meals",
      "x-fcode-suggestion": { "value": "6200", "reason": "Same name" },
      "x-fcode-in-use": true
    }
  }
}
```

The contract:

- **One property per row.** The property name is the key the submission
  carries (use the Factorial record's id, prefixed so it is a valid key:
  `acc_12`), `title` is the Factorial side. A property that is not a `string`
  is left out of the table with a console warning. The section may be
  marked on its own `ui` or from the root `ui` / `uiSchema` map by name.
- **Choices once per section.** `x-fcode-choices` (a list of
  `{ const, title }`) on the section is used by every row without its own
  `oneOf` / `enum`. Repeating a long list on every row makes the schema grow
  with rows × records; a row that needs a different list keeps its own.
- **Extra search words (`x-fcode-search`).** A row's dropdown finds a choice by
  its `title`. For names the title doesn't show (synonyms, the many job names
  of one occupation code), list them on the **section**, by the choice's
  `const`:

  ```json
  "x-fcode-choices": [
    { "const": "6100", "title": "6100 · Travel" },
    { "const": "6200", "title": "6200 · Meals" }
  ],
  "x-fcode-search": { "6100": ["Journey", "Trips"] }
  ```

  Typing "journey" lists "6100 · Travel" with the matching word under it; the
  words are never submitted. They work for any row that offers the value, its
  own `oneOf` / `enum` included. **Never put the words on each choice**: there
  they can stop a long list from opening or the form from submitting. They
  travel with every load of the form, so list only what users search for. A
  Forms SDK without the option, or a form outside Factorial, searches by title
  only; a `"ui:field": "table"` section doesn't read them.
- **`default` is the stored pair** and shows as Confirmed. A stored pair that
  is no longer among the choices (deleted or deactivated on the other side) is
  set aside: the row reads **No longer available: <value>**, needs a new
  choice, and the old value is not submitted.
- **`x-fcode-suggestion: { value, reason }` is a proposal**, never submitted
  until the user accepts it or picks another record: saving without accepting
  leaves the row unpaired. Clearing a row dismisses its suggestion. A `value`
  that is not one of the row's choices is ignored (on a typed row any text
  goes). Leave its `source` out: your
  app's suggestions are `"app"`, and `"one"` marks One's (see `set-up-with-one.md`).
- **Typed rows, when the other system can't be listed.** A section that
  sets `"ui:options": { "freeText": true }` types its rows: there, a string row
  with no `oneOf`, no `enum` and no section `x-fcode-choices` is a text input, the admin types
  the other system's value into a text input, and the submission carries what
  was typed. Without `freeText`, a row with no choices is left out of the table
  (with a console warning), so a pre-render that fails to fetch the vendor's list
  gives an empty table, not silent free text. Opt in only when the vendor has no
  API to list the records or the app has no access to it — don't invent a fake
  choice list. It reads Needs a
  value (not Needs a choice) until something is typed, then Confirmed; blanking
  it clears the row. The counts above the table list them as Needs a value.
  Suggestions and `default` work as on any row. Typed rows have no "Not
  mapped" and never read No longer available. Since anything can be typed,
  constrain the row (`pattern`, `maxLength`: the error shows on that row) and
  check the values again in the process. In an opted-in section, rows with
  choices stay selects, so typed rows and rows with choices mix. `freeText`
  must be a boolean; anything else warns and counts as off.

  ```json
  "codes": {
    "type": "object",
    "title": "Wage type codes",
    "ui": { "ui:field": "pairing", "ui:options": { "freeText": true, "columns": ["Factorial", "Payroll code"] } },
    "properties": {
      "concept_4": { "type": "string", "title": "Base salary", "pattern": "^[0-9]{4}$", "default": "1000" },
      "concept_7": { "type": "string", "title": "Overtime", "pattern": "^[0-9]{4}$" }
    }
  }
  ```
- **Your own status labels, for rows that deserve their own text.** A row the
  app filled in from another system can say so ("Set in LAUDS") instead of
  plain Confirmed. Define the labels once in the section's
  `ui:options.statuses` (`{ key: { as, label } }`) and mark rows with
  `x-fcode-status`. `as` is the built-in status the label stands for
  (`confirmed`, `suggested`, `open` or `unavailable`) and `label` is the text
  shown in its place; `{value}` in it is the option's display label, or the raw
  value when it has none. The marker is the key alone (`"x-fcode-status":
  "lauds"`) or `{ "key", "value" }`; when present, `value` must be a string
  (leave it out rather than send `null`). The label shows only while the row is
  in the `as` state and, when the marker has a `value`, while the row shows
  that value (on an unavailable row, the pair that is no longer available);
  otherwise the built-in label shows. A suggestion made by One always keeps
  "Suggested by One". Only the text changes: the colour, the counts above the
  table, Hide confirmed, Accept / Accept all and the submitted data stay as they
  are. Give a label about where a value came from its `value`: without it, the
  label stays after the admin picks another record. Bad input (an unknown
  `as`, no `label`, a marker naming no status of the section) warns and is
  ignored, and the row stays with its usual label.

  ```json
  "accounts": {
    "type": "object",
    "title": "Expense accounts",
    "ui": {
      "ui:field": "pairing",
      "ui:options": { "statuses": { "lauds": { "as": "confirmed", "label": "Set in LAUDS" } } }
    },
    "x-fcode-choices": [{ "const": "c_42", "title": "6100 · Travel" }],
    "properties": {
      "acc_42": {
        "type": "string",
        "title": "Travel",
        "default": "c_42",
        "x-fcode-status": { "key": "lauds", "value": "c_42" }
      }
    }
  }
  ```

  Give the marked row a `default` equal to the marker's `value`: without one
  the row is open, and a `confirmed` label never shows.
- **`x-fcode-in-use: true`** marks Factorial records in use. While any row is
  marked, the table lists only those plus rows paired or suggested, and
  **Add row** brings in any other row. Mark them on long lists: each edit
  re-renders every listed row, and a few hundred listed rows make every change
  lag noticeably.
- **"Not mapped" is an explicit choice.** A `""` choice is offered in the
  picker under its own title; picking it submits `""`. A stored `""` is
  Confirmed and a suggestion never replaces it, so only send `"default": ""`
  when the admin chose "not mapped" (not as a blank for every row). This holds
  only when the row's choices include a `""` option: without one, a stored `""`
  is dropped, the row reads Needs a choice, and the next save leaves the key out. Clearing a
  row (✕) leaves its key out of the submission.
- **Submission** is the same flat `{ "acc_12": "6100", … }` object a section of
  ordinary dropdowns submits, so the handler reads it as it always did; the
  process must still check every value against the other system's records
  (parameters are untrusted, §What a form may trust).
- **`ui:options`** (all optional): `columns` (two headers), `inUseNote`,
  `freeText` (typed rows), `statuses` (your own status labels, above), and
  `labels` overriding the table text — `status`, `confirmed`, `suggested`,
  `suggestedByOne`, `oneSuggests` (`{value}`), `use`, `needsChoice`,
  `needsValue`, `unavailable` (`{value}`), `accept`, `acceptAll` (`{count}`),
  `acceptOne` (one pending suggestion; without it, your own `acceptAll` is
  used), `confirmedCount`, `suggestedCount`, `needsChoiceCount`,
  `needsValueCount` (the counts above the table, `{count}`), `placeholder`,
  `addRow`, `hideConfirmed`, `showConfirmed` (`{count}`, the rows hidden),
  `empty`. Translate them with `fcode.i18n` tokens (`fcode-i18n`). Don't use
  `summary` (deprecated: when set, it replaces the counts) or
  `needsChoiceFilter` / `needsValueFilter` (no longer shown; set without
  `hideConfirmed` or `showConfirmed`, they turn Hide confirmed off). A bad
  option falls back to its default with a console warning.
- **Validation** works per row: a row listed in the section's `required` must be
  paired, and the error shows on that row, which is always listed, even when
  the in-use list or Hide confirmed would leave it out.

Build the section in a `preRenderProcess` (`references/advanced.md`): rows from
the Factorial records, `x-fcode-choices` from the other system, `default` from
what the app stored, `x-fcode-suggestion` from the app's own matching (same
number, same name…), `x-fcode-in-use` from what Factorial actually uses. Inject
the whole section as one variable
(`"accounts": { "$ref": "#/variables/accountsField" }`).

A complete app — pre-render building the section, settings process
storing the pairs — is in `fcode-examples` (`references/pairing-table.md`).
