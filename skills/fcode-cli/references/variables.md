# Variables — blank values, overrides, sensitivity and secrets

Reference for `fcode-cli`: what a blank value in a variables file means and how it can delete a variable on push, overriding an inherited variable, `variables.meta.json` and sensitive variables, and getting secret values and `FACTORIAL_TOKEN` for local runs. The three files and their resolution order are in `SKILL.md`.

## Blank values

**A blank value is unset, not empty.** The platform treats an empty value as no
value, so a key left blank (`KEY=`) in any of the three files falls through to
the layer below it, and with nothing below it the key is missing from the run
(`process.env.KEY` / `os.environ` absent, `fcode.variables.get` returns
`undefined` / `None`). A blank key can't override an inherited value with an
empty string, in `variables.env` or in `variables.local.env`; to switch a
setting off, give it an explicit value your code checks for (`false`, `none`).
For local runs only, put that value in `variables.local.env`.

**Blanking a key the workspace owns can delete it on the next push.** A blank
value on a variable the cloud already has (your own, or an override you pushed)
is `LOCAL_REMOVED`. `fcode push` offers to delete it, and with `--force` deletes
it without asking. For an override, the parent's value comes back. For an own
variable, it's gone. The cloud rejects updating a variable to a blank value,
but not creating one, so give a new key its value before `fcode variables:add`.

## Overriding an inherited variable

**Adding the key to `variables.env` *is* the override.** From that point the CLI
treats it as this workspace's own variable: `fcode status` shows it as new,
`fcode push` creates it here, and `fcode variables:add` offers it.

- **Don't copy a parent's variables into a child workspace** to "make them
  available" — they already resolve. Only add a key when this workspace genuinely
  needs a different value. (Workspaces provisioned before inheritance existed may
  still hold such copies, which now shadow the parent — including untouched
  `********` placeholders shadowing a secret that would otherwise resolve. Flag
  those to the user rather than deleting them.)
- Deleting your override (removing the key from `variables.env` and pushing)
  brings the parent's value back.

Model and web-UI behaviour in `fcode-core-concepts`; the runtime
`fcode.variables` behaviour in `fcode-javascript` / `fcode-python`.

The file names are settings (`variablesFileName`,
`inheritedVariablesFileName`, `localVariablesFileName`) — assume the defaults
in `SKILL.md` unless the workspace says otherwise.

## Variable sensitivity — `variables.meta.json`

A workspace-root file mapping each variable to its sensitivity flag:

```json
{
  "ACME_API_KEY": { "isSensitive": true },
  "ACME_BASE_URL": { "isSensitive": false }
}
```

- Create a sensitive variable with `fcode variables:add --sensitive` (then set
  its value and push); the flag lands here.
- Variables created at runtime with `fcode.variables.set` are **sensitive by
  default** — pass `sensitive: false` (JS) / `sensitive=False` (Python) for
  plain config. See `fcode-javascript` / `fcode-python`.
- **Sensitive values never leave the cloud**: `pull` writes the placeholder
  `********` into `variables.env` — and into `variables.inherited.env` for an
  inherited secret. Don't replace the placeholder in either file — put the real
  value in `variables.local.env` for local runs. Remotely, an inherited secret's
  real value *is* available to executions (see `fcode-core-concepts`); only the
  local copy is masked.
- **`isSensitive` is immutable** once pushed. Editing it in
  `variables.meta.json` is rejected on push (🚫 in `fcode status`) — revert to
  match remote.

## Getting secret values for local runs

When a local run (`fcode run`, a discovery script) needs a real secret value
that isn't in `variables.local.env` yet, ask the user to provide it. If they
prefer not to share the value with the agent, ask them to add the
`KEY=value` line to `variables.local.env` themselves — local runs pick it up
without the value ever appearing in the conversation.

- **`variables.local.env` values are never pushed.** Remind the user to also
  create those secret variables manually in the remote demo environment —
  `fcode push` won't carry the values.
- **`FACTORIAL_TOKEN`**: needed **locally only** — the remote environment
  populates it automatically, so don't create it there. To obtain it, the user
  completes the OAuth flow in the Factorial Code app details page, then copies
  the generated token with the copy dropdown option in the OAuth Dev app, and
  puts it in `variables.local.env` (or shares it, per their preference). To run
  in a specific installed company's context instead, copy that `deploy-`
  workspace's token with **Copy FACTORIAL_TOKEN** in the "…"
  menu on the Test marketplace app page — same file, same
  handling.
- **An installation's `FACTORIAL_TOKEN` is a company token, not a person's.**
  Installing the App mints a token owned by the company, so no employee or
  access stands behind it. `GET /api_public/credentials` answers with the
  company's details and never an `employee_id`, and nothing in the API names
  "the person who installed the App". Code that needs a person (a document's
  `author_id`, an "on behalf of" field) takes one from the data — the employee
  the record is about — or from an admin's choice in the `SETTINGS` form;
  with a company token the API accepts any access in the company there. A
  token you authorized yourself for local runs can carry your own person, so
  such code can pass locally and fail on every installation: test it with a
  `deploy-` workspace's token.
- Once obtained, never echo secret values back in output or logs.
