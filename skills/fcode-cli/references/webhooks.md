# Webhooks — local server, URL, signed requests, workspace auth

Reference for `fcode-cli`. How a process webhook is tested locally with `fcode http`, how callers address it (the `version_tag=stable` URL), how a process reads the raw request to verify an HMAC signature, and how the workspace-wide `webhookAuth` resolves. The per-process `webhook` fields are in `metadata-json.md`.

## `fcode http`

Starts a local HTTP server (`--port`, default `3000`) that replicates the cloud
webhook environment and also serves the workspace's form schemas, so
webhook-triggered processes and forms can be exercised without deploying.

`--auth-user` / `--auth-password` protect the **whole** local server with basic
auth. Per-process webhook auth is separate, and enforced exactly as the cloud
does it: the server reads `webhook.authMode` from the process's `metadata.json`,
resolves `TEAM` against the workspace's `webhookAuth` — its own in `settings.json`,
else the inherited one in `settings.inherited.json` — and requires the named
variable's value in the configured header — `Bearer <token>` in `Authorization`,
the raw value in any other header. Values come from the workspace variables in
the precedence every local run uses — `variables.inherited.env`, overridden by
`variables.env`, overridden by `variables.local.env` (the three variables files in `SKILL.md`). Header lookup is
case-insensitive, but a repeated header is rejected rather than joined. A missing
header, a malformed bearer value, an undefined variable, a mismatch, or a
`TEAM` webhook whose workspace configuration is absent all get a `403`, with the
reason printed to the console.

The server also enforces the process's `webhook.allowedOrigins` (a `403` for a page on
another site), but not its `webhook.rateLimit`, which only applies in the cloud.

Two things to watch locally:

- A **secret** variable pulls down as the `********` placeholder, so local auth
  only accepts `********` until the real value is in `variables.local.env`.
- `--auth-user` / `--auth-password` consume the `Authorization` header, so they
  can't be combined with a webhook expecting its credential there. The server
  warns about this at startup.

## Calling a webhook — pin the version in the URL

The webhook endpoint is
`https://code.factorialhr.com/platform/api/<team-slug>/webhooks/<process-slug>`.
Always pin the version with the `version_tag` query parameter, pointing at the
`stable` alias — subscription systems rarely let you set request headers:

```sh
curl -X POST "https://code.factorialhr.com/platform/api/<team-slug>/webhooks/<process-slug>?version_tag=stable"
```

- `version_tag` takes a version tag (`v1.0.0`) or an alias. Use `stable`: it
  always exists, and releases/rollbacks then happen by moving the alias — the
  external system is never touched. It is equivalent to the `Fcode-Version-Tag`
  header and takes precedence over it. `version_tag`, `async`, `async_response` and
  `locale` are reserved names, stripped before the parameters reach the process (`locale`
  selects the execution's language — see `fcode-i18n`).
- **An unknown or malformed version does not fail the call.** The process runs
  its current version and the platform only logs a server-side warning — a typo
  runs the current version silently. When a run behaves unexpectedly, check the
  execution's version.

## Reading the request — signed webhooks

A webhook run also receives the HTTP request that started it in
`fcode.context.request`. A form submission only gets `request.headers`, without the
credential ones; for any other trigger it is an empty object:

| JavaScript | Python | Content |
|---|---|---|
| `request.headers` | `request["headers"]` | The request headers, with lower-case names and without `Cookie` |
| `request.rawBody` | `request["raw_body"]` | The body exactly as received, as a UTF-8 string, before it is parsed into `fcode.context.parameters` |
| `request.method` | `request["method"]` | `POST`, `PUT`, … |
| `request.query` | `request["query"]` | The raw query string, still encoded, `version_tag` and the other reserved names included. Always a string, never an object, and absent when the URL has none: use `request.get("query")` in Python |

The decoded query values are also in `fcode.context.parameters`, but a JSON body
field with the same name replaces them there (with a form-encoded body the query
value wins). Parse `query` for a value the body must not override, for a parameter
that repeats (`parameters` keeps its first value) or for one with a reserved name.

`rawBody` is what a signature check needs. Some senders can't send a fixed
header or token, so `authMode: CUSTOM` and `TEAM` don't fit them, but they
sign every request with an HMAC instead (HTTP Message Signatures,
`X-Hub-Signature-256` and the like). Such a webhook keeps `authMode: NONE` and
verifies the signature in code:

- Compute the HMAC over `rawBody`, never over re-serialized parameters: a
  `JSON.stringify` of the parsed body does not reproduce the sender's bytes.
- Compare with `crypto.timingSafeEqual` / `hmac.compare_digest`, never `===`.
- Verify first, before reading or writing anything else, and answer
  `{ status: 401 }` when the check fails.
- Keep the signing secret in a sensitive team variable, or encrypted in the
  datastore when each sender has its own (SEC-11 in `fcode-code-validation`).
- Don't fall back to a `?token=` query parameter: URLs end up in access logs.

The body reaches the process as UTF-8 text, so a binary (non-UTF-8) body is not
byte-exact and can't be verified this way.

## Answering — what reaches the caller

A process sets the answer with `{ status, headers, body }`. The platform serves it
from a factorialhr.com subdomain, so it controls some headers:

| Response header | What the caller gets |
|---|---|
| `Content-Security-Policy` | The platform's, with `sandbox`: HTML renders, but runs no script and submits no form. The process's own value is dropped |
| `Referrer-Policy` | Always `strict-origin-when-cross-origin` |
| `X-Content-Type-Options` | Always `nosniff` |
| `X-Frame-Options` | Always `SAMEORIGIN` |
| `Cache-Control` | The process's value; `no-store` when it sends none |
| `Set-Cookie`, `Clear-Site-Data`, `Set-Login`, `WWW-Authenticate`, `NEL`, `Report-To`, `Reporting-Endpoints` | Removed |
| Any other, `Location` included | As the process sent it |

- **To redirect a browser**, return `{ status: 302, headers: { Location: url } }`;
  a `#fragment` in the URL is kept. `{ redirect }` is a form result
  (`fcode-forms`): a webhook answers it as plain JSON.
- A page that needs scripts can't be a webhook's answer: upload it to storage and
  redirect to its signed URL. In JavaScript upload a `Blob` with its type
  (`new Blob([html], { type: "text/html" })`): a stream loses the type, and the
  browser downloads the file. Python takes the type from the file name.

An older `fcode http` differs from this: `request.query` is an object, Python gets
no request, and the response rules are not applied.

## Webhook auth (`webhookAuth`)

`webhookAuth` is one shared configuration for the whole workspace, so a token used
by several webhooks is named — and rotated — in one place. Two things about it:

- **Auth is resolved against the workspace addressed in the webhook URL**, not
  the one that owns the code, using that workspace's effective `webhookAuth`: its
  own, else the inherited one. So an installation inheriting a `TEAM` webhook
  from its App is protected by the App's configuration unless it sets its own.
- **`"webhookAuth": null` and pushing leaves the workspace with none**, which
  makes every `TEAM` webhook there reject all calls; it never falls back to
  public. Removing the key only goes back to inheriting.
