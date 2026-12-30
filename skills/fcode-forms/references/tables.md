# Tables

Reference for `fcode-forms`: grids of values with `"ui:field": "table"` — fixed rows from an `object`, an editable list from an `array` of objects, columns, cell widgets, select all, adding/removing/reordering rows.

When a section is a grid of values (one line per expense category, a list of
invoice lines), mark it `"ui:field": "table"` and Factorial draws it as one
table instead of a stack of fields. The schema decides the columns, the rows
and what each cell holds; the table adds only cell editing, a **select all**
checkbox over a yes/no column and, on a list, adding, removing and reordering
rows. For mapping records to another system, with suggestions and statuses,
use a pairing table instead.

**Fixed rows — an `object` with one `object` property per row.** The row
property's `title` labels the row, its properties are the row's cells. Use it
when the app knows the rows (build them in a `preRenderProcess`).

```json
"categories": {
  "type": "object",
  "title": "Expense categories",
  "ui": {
    "ui:field": "table",
    "ui:options": {
      "rowHeader": "Category",
      "selectAll": "billable",
      "columns": [
        { "key": "account", "title": "Account" },
        { "key": "tax", "title": "Tax", "width": 180 },
        { "key": "billable", "title": "Billable" },
        { "key": "state", "title": "State", "width": 140 }
      ]
    }
  },
  "x-fcode-choices": {
    "tax": [ { "const": "vat21", "title": "VAT 21%" }, { "const": "vat10", "title": "VAT 10%" } ]
  },
  "properties": {
    "cat_12": {
      "type": "object",
      "title": "Travel",
      "required": ["account"],
      "properties": {
        "account": { "type": "string", "default": "6100" },
        "tax": { "type": "string" },
        "billable": { "type": "boolean" },
        "state": { "type": "string", "default": "Synced", "ui": { "ui:widget": "badge", "ui:options": { "variant": "positive" } } }
      }
    }
  }
}
```

Once filled in, that submits `{ "categories": { "cat_12": { "account": "6100",
"tax": "vat21", "billable": true, "state": "Synced" } } }`, one entry per row.

**A list — an `array` of objects.** Every row shares the `items` schema and the
user adds and removes rows (`minItems` / `maxItems` respected); a new row starts
with each cell's `default`. It submits an array of row objects.

```json
"lines": {
  "type": "array",
  "title": "Invoice lines",
  "minItems": 1,
  "ui": { "ui:field": "table", "ui:options": { "orderable": true, "labels": { "addRow": "Add line" } } },
  "items": {
    "type": "object",
    "required": ["concept"],
    "properties": {
      "concept": { "type": "string", "title": "Concept" },
      "amount": { "type": "number", "title": "Amount", "minimum": 0, "ui": { "ui:options": { "units": "€", "maxDecimals": 2 } } }
    }
  }
}
```

**A cell is whatever the row's property is**, so with fixed rows two rows can
hold different things in one column, and a row without the property leaves the
cell empty:

| The property is… | The cell is… |
|---|---|
| `string` | Text input; `format` `email` / `uri`, or `ui:options.inputType` (`text`, `email`, `url`, `tel`), sets the input type |
| `string` with `"format": "date"` | Date picker; the value is a day (`2026-11-20`) |
| `number` / `integer` | Number input; `minimum` / `maximum`, and `ui:options` `units`, `unitsPosition` (`"before"` / `"after"`, default after), `maxDecimals` (an `integer` takes none) |
| `boolean` | A Yes / No choice (`display: "switch"` doesn't apply in a table) |
| `string` with `oneOf` of `{ const, title }` or `enum` | Searchable select; nothing chosen until the user picks, unless there is a `default` |
| `array` whose `items` are such a string | Multiselect; the value is the list of chosen values |
| any of these with `"readOnly": true` | The value as plain text (a choice's title for a select), or greyed out with `ui:options.display: "disabled"` |
| any of these with `"ui:widget": "badge"` | A coloured, non-editable badge: `ui:options.variant` `neutral` (default), `info`, `positive`, `warning` or `critical`; on a list, where rows share a schema, colour by value with `"variants": { "draft": "warning", "sent": "positive" }` |

The contract:

- **Read-only and badge cells show a value the app set** (a `default`, usually
  from the pre-render), and it is submitted back as it came.
- **A fixed value beside editable ones** in the same column (a direction the
  admin picks on some rows and the App sets on others) reads better greyed out
  than as plain text: `"readOnly": true` with `"ui": { "ui:options":
  { "display": "disabled" } }` on that cell. It only changes the look. An
  editable cell ignores it; any other value logs a console warning and stays
  plain text, and so does a Forms SDK without the option or a form outside
  Factorial.
- **A property's `description` becomes a hint** on its cell (an info icon).
- **One list of choices per column.** `x-fcode-choices` on the section is keyed
  by **column** (unlike a pairing table's single list): every cell of that
  column with no `oneOf` / `enum` of its own uses it, as a select (a string) or
  a multiselect (an array). A cell can still carry its own list.
- **Select all.** `ui:options.selectAll` names a yes/no column; its header gets
  a checkbox that sets every row's cell to `true` or `false`. The submission is
  still each row's own value. A column the table doesn't have, or one with no
  yes/no cell, is not offered and logs a console warning.
- **Validation and clearing.** A property in the row's `required` must be
  filled, and errors show on the cell. Clearing a cell leaves its key out of
  the submission.
- **On fixed rows, keep a column to one kind of input.** A text cell's input
  type and a number cell's decimals, `minimum` and `maximum` are set per column
  from the first row that has such a cell; `units` can differ per row.
- **`ui:options`** (all optional): `columns` (property names or
  `{ key, title, width }`, `width` in pixels; default every property the rows
  have, titled by the property's `title`), `rowHeader` (fixed rows: header of a
  first column with each row's `title`), `addable` / `removable` (lists,
  default `true`), `orderable` (lists, default `false`), `selectAll`, and
  `labels` overriding the table's own text — `addRow`, `removeRow`,
  `selectAll`, `yes`, `no`, `placeholder`, `empty`. Those texts already follow
  the form's `locale` (Spanish for `es`, English otherwise, `fcode-i18n`), so
  set a label only for other wording, with `fcode.i18n` tokens; a label set
  there stays as written. A bad option falls back to its default with a console
  warning; a fixed row that is not an object is left out, and a cell that is an
  object or an array shows empty.
- **Size.** Each edit re-renders every row: tens of rows, not thousands.
