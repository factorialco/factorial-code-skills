# Reference: two apps sharing company data ("Social Security Spain" + "Payroll reports")

Several apps need the same company data: here, the contribution account code
(CCC), the registered company name and the certificate password for Spanish
Social Security. The company enters it once, in a **common app**, and every
**related app** reads it. The rules (one writer, who can read, limits) are in
`fcode-core-concepts` §Shared data and common apps; this file is the code.

## Architecture

```
COMMON APP  Social Security Spain        (unlisted, shares social-security-es)
  install    form → writes the shared entries
  settings   form → shows and changes them; the "Shared settings" tab of related apps
                 │
                 ▼
DATA        social-security-es: ccc · company_name · certificate_password (encrypted)
                 │
                 ▼
RELATED APP Payroll reports              (requires the common app, so it can read)
  install    form → asks only for this app's own settings
  monthly-report   reads the shared data on each run
```

Each app is its own workspace. They share data, not code:

```
# common app
processes/install/               # the only place that asks for the data
processes/settings/              # changes it later
processes/settings-prerender/    # current values for the settings form
README.md                        # documents the entries (the contract)

# related app
modules/shared-data/             # the only code that opens the shared data
processes/install/               # only this app's own settings
processes/monthly-report/
```

## Before the code runs

These are settings of the Apps, not files in the workspace. A Factorial operator
or a Factorial admin of the team, which both apps must belong to, sets them from
each App folder (`fcode-cli` › `references/team-and-app.md`):

```sh
# common app
fcode app:settings:set --shared-data social-security-es --visibility unlisted

# related app: requiring the common one is what lets it read
fcode app:settings:set --requires "Social Security Spain"
```

## The contract — the common app's `README.md`

```markdown
Shared data `social-security-es`. Written only by this app.

| Key | Format | Encrypted |
|---|---|---|
| `ccc` | Contribution account code, digits only | no |
| `company_name` | Registered company name | no |
| `certificate_password` | Text | yes |
```

Related apps depend on these keys: add new ones, don't change what one means.

## Common app — `processes/install`

One process stores everything, so the app is never active with half of the data.
`ui:steps` only splits the form on screen:

```json
{
  "title": "Social Security data",
  "type": "object",
  "properties": {
    "ccc": { "type": "string", "title": "Contribution account code (CCC)", "pattern": "^[0-9]{11}$" },
    "companyName": { "type": "string", "title": "Registered company name" },
    "certificatePassword": { "type": "string", "title": "Certificate password", "isSensitive": true }
  },
  "required": ["ccc", "companyName", "certificatePassword"],
  "ui": {
    "ui:steps": {
      "steps": [
        { "title": "Company", "fields": ["ccc", "companyName"] },
        { "title": "Certificate", "fields": ["certificatePassword"] }
      ]
    }
  }
}
```

```javascript
// processes/install/index.js
async function main() {
  const { ccc, companyName, certificatePassword } = fcode.context.parameters;
  const shared = fcode.datastore.shared("social-security-es");

  await shared.set("ccc", ccc);
  await shared.set("company_name", companyName);
  await shared.set("certificate_password", certificatePassword, true); // encrypted

  return { message: "Social Security data saved." };
}

module.exports = { main };
```

Plain `set` calls overwrite, so the form can be submitted again safely.

## Common app — `processes/settings`

Customers reach this form from any related app's settings page, as **Shared
settings**. The schema has the same three fields without `ui:steps`. The first
two take their current value from the pre-render, and the password is optional:

```json
{
  "title": "Social Security data",
  "type": "object",
  "preRenderProcess": "settings-prerender",
  "embedFormOptions": {
    "variables": { "ccc": "", "companyName": "", "passwordTitle": "Certificate password" }
  },
  "properties": {
    "ccc": {
      "type": "string",
      "title": "Contribution account code (CCC)",
      "pattern": "^[0-9]{11}$",
      "default": { "$ref": "#/variables/ccc" }
    },
    "companyName": {
      "type": "string",
      "title": "Registered company name",
      "default": { "$ref": "#/variables/companyName" }
    },
    "certificatePassword": {
      "type": "string",
      "title": { "$ref": "#/variables/passwordTitle" },
      "isSensitive": true
    }
  },
  "required": ["ccc", "companyName"]
}
```

```javascript
// processes/settings-prerender/index.js
async function main() {
  const shared = fcode.datastore.shared("social-security-es");
  const hasPassword = Boolean(await shared.get("certificate_password"));

  return {
    variables: {
      ccc: await shared.get("ccc"),
      companyName: await shared.get("company_name"),
      // Only whether it is set: the value never goes back to a form.
      passwordTitle: hasPassword
        ? "Certificate password (saved — leave blank to keep it)"
        : "Certificate password",
    },
  };
}

module.exports = { main };
```

```javascript
// processes/settings/index.js
async function main() {
  const { ccc, companyName, certificatePassword } = fcode.context.parameters;
  const shared = fcode.datastore.shared("social-security-es");

  await shared.set("ccc", ccc);
  await shared.set("company_name", companyName);
  if (certificatePassword) await shared.set("certificate_password", certificatePassword, true);

  return { message: "Saved. Every app that uses this data gets it on its next run." };
}

module.exports = { main };
```

## Related app — `modules/shared-data`

One module opens the shared data and turns empty entries into a clear answer. An
entry nobody wrote reads as `""`; a missing requirement throws, and that error is
left to surface instead of being reported as missing data:

```javascript
// modules/shared-data/shared-data.js
const REQUIRED_KEYS = ["ccc", "company_name", "certificate_password"];

async function readSharedData() {
  const shared = fcode.datastore.shared("social-security-es");
  const values = {};
  for (const key of REQUIRED_KEYS) values[key] = await shared.get(key);
  const missing = REQUIRED_KEYS.filter((key) => !values[key]);
  return { values, missing };
}

module.exports = { readSharedData };
```

## Related app — `processes/install`

The form asks only for what is this app's own, here who receives the report. It
does not repeat the shared data, not even read-only: the customer already has it
in the "Shared settings" tab. An app with nothing of its own to ask has no
`install` process at all.

```json
{
  "title": "Payroll reports",
  "type": "object",
  "properties": {
    "recipient": {
      "type": "string",
      "format": "email",
      "title": "Email that receives the monthly report"
    }
  },
  "required": ["recipient"]
}
```

The process keeps its own setting in the app's own datastore, and checks the
shared data. It does not fail when something is missing: "Shared settings" can be
opened only once this app is installed.

```javascript
// processes/install/index.js
async function main() {
  const { readSharedData } = fcode.import("shared-data");
  await fcode.datastore.set("recipient", fcode.context.parameters.recipient);

  const { missing } = await readSharedData();
  if (missing.length > 0) {
    return {
      message:
        "Payroll reports is installed, but the Social Security data is not complete. " +
        "Open this app's settings, then **Shared settings**, to finish it.",
    };
  }
  return { message: "Payroll reports is ready." };
}

module.exports = { main };
```

## Related app — a process that uses the data

Read it on each run instead of copying it to the app's own datastore: a
change in the shared settings then applies to the next run.

```javascript
// processes/monthly-report/index.js
async function main() {
  const { readSharedData } = fcode.import("shared-data");
  const { values, missing } = await readSharedData();
  if (missing.length > 0) {
    throw new Error(`Shared Social Security data is incomplete: ${missing.join(", ")}`);
  }

  const recipient = await fcode.datastore.get("recipient");
  // … build the report for values.ccc and send it to recipient
  return { ccc: values.ccc };
}

module.exports = { main };
```

Never log `values`: it holds the decrypted password.

## Trying it

Locally, `fcode run` uses `datastore.shared.social-security-es.json` in each
workspace, so the related app needs a copy of the file the common app wrote.
That tests the code, not the access: neither app can use the shared data from its
`dev-` workspace. Push both, install the common app for a test company from the dashboard, then the
related one, and run the processes in the installations.

Check these cases:

- the related app's install asks for the recipient and for nothing the common app
  already has;
- `monthly-report` returns the `ccc` the common app stored;
- a change in **Shared settings** reaches the next run of the related app;
- with an entry missing, the install ends with the message above and
  `monthly-report` fails naming the entry;
- a `set` from the related app fails with `Datastore: this App can only read
  'social-security-es'; only the App that shares it can write`;
- without the requirement, `monthly-report` fails saying that the app does not
  require one that shares that data.

## Adapting

1. Look for a common app of your team that already shares the data before making
   one. A new one takes a name for the data, unique in the team.
2. Share only what more than one app needs. What one app needs stays in its own
   datastore.
3. A third-party connection the apps share belongs in the common app: it runs
   the OAuth flow (`references/oauth-connect.md`), stores the token encrypted
   in the shared data and refreshes it, because related apps cannot write.
4. Don't rely on the common app's `uninstall` process: it does not run when the
   app is removed with the last app that requires it.
