# Reference: an App's settings with the `fcode-settings` module

`fcode-settings` is a base-app module (`base-app-js` and `base-app-py`, same
manifest JSON in both) that keeps an App's configuration in the datastore. The
App declares once, as plain data, what it can be configured with; the module
validates every write against that declaration, stores it, and builds the
settings form's code list sections. Use it instead of hand-rolled datastore keys
for settings, for vendor codes per Factorial record and for OAuth connections.

The full API is in the module's header (`modules/fcode-settings/`, inherited
read-only). This file is the pattern.

## The manifest

```js
// modules/payroll-settings/payroll-settings.js
const { defineSettings } = fcode.import("fcode-settings");

const MANIFEST = {
  settings: {
    companyCode: { type: "string", title: "Payroll company", maxLength: 10 },
    syncEveryHours: { type: "integer", default: 6, minimum: 1, maximum: 24 },
  },
  codes: {
    legal_entity: {
      title: "Legal entity codes",
      target: "legal_entity",
      fields: { code: { type: "string", required: true, maxLength: 10 } },
    },
    // A vendor code per payroll concept and legal entity: legalEntityId is part of the entry's identity.
    payroll_concept: {
      title: "Payroll concept codes",
      target: "payroll_concept",
      keyFields: ["legalEntityId"],
      fields: {
        legalEntityId: { type: "id", title: "Legal entity", required: true },
        code: { type: "string", required: true, maxLength: 20 },
      },
    },
  },
};

const settings = () => defineSettings(MANIFEST);
module.exports = { MANIFEST, settings };
```

- **`settings`** are scalar values, one per name. **`codes`** are lists of
  entries that map a Factorial record (the `target`, a snake_case name the App
  chooses) to the vendor's values; an entry is `{ targetId, ...fields }`.
  **`connections`** are OAuth connections to the vendor, run on the platform
  (`fcode.oauth`), the token kept encrypted and refreshed.
- **`keyFields`** make fields part of an entry's identity, so one target holds
  one entry per key value (a concept per legal entity). A key field is an `id`,
  an `integer`, a `boolean` or an `enum`.
- An invalid manifest throws `SettingsValidationError` with every error, the
  first time `defineSettings` runs.

## Field types

| Type | Value | Attributes |
|---|---|---|
| `string` | text | `minLength`, `maxLength`, `pattern`, `sensitive` (settings only: encrypted at rest) |
| `id` | a Factorial id, as its decimal digits: `"55340232221128651"` | — |
| `integer` / `number` | a quantity | `minimum`, `maximum` |
| `boolean` | `true` / `false` | — |
| `enum` | one of `options` (values, or `{ value, title }`) | `options` |

Every type takes `title`, `description`, `required` and `default`.

## Ids are strings

A field that holds a Factorial id is an `id`, never an `integer`. Ids of some
cells exceed 2^53, which a JavaScript number cannot hold: an `integer` field
would round them, and the entry would point at another record without any
error. The rule behind it is `fcode-javascript` / `fcode-python` §Gotchas.

- An `id` takes a string of digits without a leading zero, and refuses any
  number, even a small one. It is stored and read back as that string, and the
  form shows it as `{ "type": "string", "pattern": "^[1-9][0-9]*$" }`.
- A `targetId`, a target's `value`, a suggestion's `targetId` and an `inUse`
  item are strings too (any non-empty string: a target need not be a database
  record). A number fails validation.
- Pass ids as the API answers them. Never `Number(id)` or `String(Number(id))`
  on the way in: the second rounds before it converts.
- Switching a field from `integer` to `id` needs no migration: the storage key
  is the same, and an entry the `integer` field stored as a number reads back as
  its digits. An id above 2^53 that was stored as a number was already rounded.

## Reading and writing

```js
const { settings } = fcode.import("payroll-settings");
const handle = settings();

await handle.set({ companyCode: "ACME" });           // validates first; null clears one
const hours = await handle.get("syncEveryHours");    // stored, else the default, else null
const missing = await handle.missingRequired();      // required settings and connections not set

const concepts = handle.codes("payroll_concept");
await concepts.put({ targetId: "51", legalEntityId: "55340232221128651", code: "PC1" });
const entry = await concepts.get("51", { legalEntityId: "55340232221128651" });
const all = await concepts.list();                   // every entry
await concepts.replace(entries);                     // validates all, writes them, deletes the rest
```

Every write validates against the manifest and throws `SettingsValidationError`
(`errors: [{ path, code, message }]`) before writing anything. `validate(...)`
returns the same errors without writing.

## The settings form

A code list's form section is a pairing table when the list has a single string
or enum field (besides its key fields), and a table otherwise — both drawn by
Factorial (`fcode-forms` §Pairing tables, §Tables). The module builds the
section; the App supplies the Factorial records and the vendor's values.

Pre-render (`processes/settings-prerender/index.js`):

```js
const { createFactorialClient } = fcode.import("factorial-sdk");
const { toOptions } = fcode.import("fcode-forms");
const { settings } = fcode.import("payroll-settings");

async function main() {
  const client = createFactorialClient();
  const handle = settings();
  const legalEntities = toOptions(await client.companies.legalEntities.all(), { labelKey: "legal_name" });
  const concepts = toOptions(await client.compensations.concepts.all());

  const legalEntityCodes = handle.codesFormSchema("legal_entity", legalEntities, {
    values: await handle.codes("legal_entity").list(),
    uiOptions: { columns: ["Legal entity", "Payroll company"] },
  });

  // One section per legal entity, each offering what the vendor lists for it.
  const stored = await handle.codes("payroll_concept").list();
  const properties = {};
  for (const entity of legalEntities) {
    const vendorConcepts = await readVendorConcepts(entity.value); // [{ value, label }]
    const section = handle.codesFormSchema("payroll_concept", concepts, {
      values: stored,
      keyOptions: { legalEntityId: [entity] },
      choices: { code: vendorConcepts },
      uiOptions: { columns: ["Factorial concept", "Payroll concept"] },
    });
    Object.assign(properties, section.properties);
  }

  return {
    variables: {
      legalEntityCodes,
      payrollConceptCodes: { type: "object", title: "Payroll concept codes", properties },
    },
  };
}

module.exports = { main };
```

- **`targets`** are `[{ value, label }]`, the shape `toOptions` builds; one row
  per target, opened on its stored entry (`values`, as `codes(list).list()`
  returns them), never on a field default.
- **`choices`** (`{ field: [{ value, label }] }`) are the vendor's values for a
  string field; an `enum` offers its options. Without choices, a pairing table
  takes typed codes (`freeText`).
- **`suggestions`** (`[{ targetId, ...keyFields, value, reason }]`) propose a
  value for a target with nothing stored; **`inUse`** (targetIds) lists the
  targets worth reviewing first.
- **`keyOptions`** (`{ keyField: [{ value, label }] }`) give one section per
  option. `choices` apply to every section of one call, so when each key option
  has its own vendor values, call once per option, as above.
- **`uiOptions`** go to each section's `ui:options` (`columns`, `labels`, …).
- Keep the targets to a few hundred (teams, legal entities, concepts, leave
  types): a table re-renders every listed row on each edit. A directory that
  grows with the company does not belong in a code list's form (`fcode-json-schema`
  §Gotchas).

Save (`processes/settings/index.js`) — validate every list, then write:

```js
const { settings } = fcode.import("payroll-settings");

async function main() {
  const parameters = fcode.context.parameters || {};
  const handle = settings();
  const lists = [
    ["legal_entity", parameters.legalEntityCodes],
    ["payroll_concept", parameters.payrollConceptCodes],
  ].map(([list, submitted]) => ({ list, entries: handle.codesFromForm(list, submitted || {}) }));

  const errors = lists.flatMap(({ list, entries }) => entries.flatMap((entry) => handle.codes(list).validate(entry)));
  if (errors.length) return { success: false, message: errors.map((e) => e.message).join("; ") };

  for (const { list, entries } of lists) await handle.codes(list).replace(entries);
  return { success: true, message: "Settings saved" };
}

module.exports = { main };
```

`codesFromForm` turns the submitted section back into entries: a row left blank
is no entry, so `replace` drops what the admin cleared. Submitted values are
untrusted: check the targetIds and the values against what the form offered
before replacing (`fcode-forms` §What a form may trust).

## Moving an App's own keys into the module

`handle.migrate(readLegacy)` runs once: `readLegacy` returns
`{ settings: { name: value }, codes: { list: [entry] } }` from the App's own
keys, the module validates and writes it and records the run; later calls never
call `readLegacy`. The legacy keys are left untouched, so the App's previous
version keeps working and a release can be rolled back.

## Python

The same manifest, with snake_case calls: `define_settings`, `get_all`,
`missing_required`, `codes_form_schema(list_name, targets, values=…,
choices=…, suggestions=…, in_use=…, key_options=…, ui_options=…)`,
`codes_from_form`, `fcode.import_module("fcode-settings")`.
