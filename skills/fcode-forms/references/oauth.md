# Connect an external account (OAuth)

Reference for `fcode-forms`: the `"ui:widget": "oauth"` field that makes the user authorize a third-party provider (Slack, GitHub, …) before submitting, its `ui:options`, and the `fcode.oauth` flow whose completion redirects to the SDK callback page.

A form can make the user authorize a third-party provider before it is
submitted. Declare a `string` or `boolean` property with `"ui:widget": "oauth"`
(an `object` property takes `"ui:field": "oauth"` instead — rjsf never reads
`ui:widget` on objects):

```json
"github_account": {
  "title": "GitHub account",
  "description": "You will be asked to authorize in a new window.",
  "type": "string",
  "ui": {
    "ui:widget": "oauth",
    "ui:options": {
      "authorizationUrl": { "$ref": "#/variables/authorizeUrl" },
      "connectLabel": "Connect GitHub",
      "connectedLabel": { "$ref": "#/variables/connectedLabel" },
      "onComplete": "reload"
    }
  }
}
```

The SDK renders a **Connect** button that opens `authorizationUrl` in a small
popup, waits for the flow to end, closes the popup and fills the field. The
property's `title` / `description` are the message around the button (markdown,
as everywhere; `markdown.before/after` for longer copy).

| `ui:options` | Default | Purpose |
|---|---|---|
| `authorizationUrl` | — | The platform authorization URL returned by `fcode.oauth.start()`. Required; an invalid URL disables the button with a console warning |
| `connectLabel` / `connectedLabel` / `pendingLabel` | `Connect` / `Connected` / `Waiting for authorization…` | Button text before, after and during the flow |
| `onComplete` | `none` | What the form does once connected (below) |
| `popup` | `{ "width": 600, "height": 700 }` | Popup size, centred on the page |
| `closeDelay` | `3000` | Milliseconds the popup stays open after finishing, so the user sees the confirmation |
| `errorDisplay` | `inline` | How a provider error is shown: `inline` (a line under the button), `callout` (a critical callout) or `none` (the app shows it; only the pop-up-blocked message still renders, as a callout). Invalid value: console warning, falls back to `inline` |
| `errorTitle` | — | Bold first line of the callout (non-empty string). Alone it implies `callout`; with `inline` or `none` it is ignored with a console warning |

**The three rules that make it work:**

1. **`authorizationUrl` comes from `fcode.oauth.start()`**, called in a
   `preRenderProcess`, and is injected with `{"$ref": "#/variables/…"}` — a
   plain `{{mustache}}` token is HTML-escaped (`/` → `&#x2F;`, `&` → `&amp;`)
   and the SDK refuses the URL. Pre-render contract in `references/advanced.md`.

   ```js
   const flow = await fcode.oauth.start({
     authorizeUrl: "https://github.com/login/oauth/authorize",
     clientId: fcode.env.GITHUB_CLIENT_ID,
     scope: ["public_repo"],
     onComplete: "github-oauth-callback",
     data: { companyId },
   });
   return { variables: { authorizeUrl: flow.authorizationUrl } };
   ```

   Never build the authorization URL, the `state` or a PKCE pair by hand. The
   platform holds all three, plus the one `redirect_uri` registered with the
   provider — which is the only way this can work at all, since providers
   require a pre-registered URI and every install is its own `deploy-`
   workspace.
2. **The completion process needs no webhook.** The platform invokes
   `onComplete` itself once it has verified and spent the state, so there is no
   endpoint to expose and nothing to authenticate. It arrives with `code`,
   `codeVerifier`, `redirectUri` (replay it in the token exchange — providers
   compare it byte for byte), `data` and `state`, or with `error` /
   `errorDescription` when the provider refused. It exchanges the code, stores
   the tokens server-side (a sensitive variable, or the datastore with the
   encrypted flag — see `fcode-javascript` / `fcode-python`) and ends by
   redirecting the popup to the SDK's callback page:

   ```js
   const { state } = fcode.context.parameters;
   return {
     status: 302,
     headers: {
       Location: "https://code.factorialhr.com/sdk/oauth-callback.html"
         + "?status=success&value=" + encodeURIComponent(login)
         + "&state=" + encodeURIComponent(state)
         + (fcode.i18n.locale ? "&locale=" + encodeURIComponent(fcode.i18n.locale) : ""),
     },
   };
   ```

   That page tells the form how it went — the form only trusts a message from
   the very window it opened — then closes itself. Query parameters: `status`
   (`success`; anything else counts as an error), `value` (becomes the field
   value), `state` (**required**, echoed from the callback parameters), `message`
   (the text shown under the button, or in the callout, on error), `locale`
   (optional: the language of the page's own headings and hint), plus any extra
   parameter an `object` field should receive.

   Pass `fcode.i18n.locale` as `locale`, so the page's headings and your
   `message` come out in one language. A regional variant reads its language
   (`de-AT` reads `de`) and a bare language a regional locale of it (`pt` reads
   `pt-BR`); a locale the page has no text for reads English. Without `locale`,
   the page follows the browser's languages, then English.

   Echo `state` on **every** exit, the error ones included. It is what binds the
   outcome to the popup the form opened, and a completion that omits it is
   discarded when it arrives over the fallback channel — the COOP-severed case
   `onComplete: "reload"` exists to recover. The flow then ends as cancelled even
   though the token exchange succeeded and the token was stored.
3. **`value` is an opaque handle** (an account login, a connection id) — never
   a token: it reaches the browser and travels in the submission. The connected
   state is a signal for the user, not a proof: the process receiving the
   submission must verify the connection on its side.

**Field value.** `boolean` → `true`; `string` → the `value` parameter;
`object` → every parameter except `status`, `message`, `state` and `locale`.
These four names are reserved for the page: don't use them as an extra parameter
an `object` field should receive. Leaving `locale` out needs
`@factorialco/fcode-react-forms` 3.30.0; older renderers pass it through into
the submitted value. Empty until connected, so marking the field `required`
keeps the form from being submitted before the account is connected. Closing the popup early counts as cancelled and re-enables
the button. An error shows its `message` (where: **Showing the error** below)
**and reloads the form definition, whatever `onComplete` says**: the callback
has run and may have consumed the one-time `state` in the authorization URL, so
only a fresh `preRenderProcess` run can put a working URL behind the button.
Typed values and the message survive the reload, nothing is submitted, and the
user simply retries. A reload that fails leaves the form as it was.

**Showing the error.** By default the error `message` is one line under the
button. Set `errorDisplay: "callout"` to render it as a critical callout
(`role="alert"`), with `errorTitle` as its bold first line; `errorTitle` alone
implies `callout`. Title and message are plain text — markdown and HTML stay
literal. `errorTitle` translates with `fcode.i18n` tokens like any schema text;
`message` comes from the callback URL, so the completion process translates it
with `fcode.i18n()` before redirecting. It runs in the locale of the execution
that started the flow (the form's pre-render), so `fcode.i18n()` there answers
in the viewer's language with nothing to pass (`fcode-i18n`). If that execution
named no locale, the process translates in the workspace's primary locale.
`fcode.i18n.locale` is then that primary when the process or one of its modules
contains an `fcode.i18n(` call, and empty otherwise. The platform checks the
source before the run, so the order of the calls doesn't matter. The pop-up-blocked
message is always shown and never titled: the inline line under `inline`, a
title-less callout under `callout` and `none`. With
`errorDisplay: "none"` the form still reloads on error but the SDK renders and
announces nothing, so the app must show and announce the error itself. Needs
`@factorialco/fcode-react-forms` 3.25.0 / `@factorialco/rjsf-f0` 3.11.0; older
renderers ignore both options and keep the inline line.

**A `default` renders the button connected.** The button is in its connected
state whenever the field has a value, so a `preRenderProcess` that finds an
existing connection returns the property with a `default` set to the connection
handle — the button renders as connected (disabled) and the handle travels with
the submission like any other default. This is how a returning user, a
connection finished after the popup was closed, or an `onComplete: "reload"`
lands on the connected view; a value arriving this way also clears an earlier
error message.

**`onComplete`** — what happens once connected:

- `none` — the button shows its connected state; the user submits as usual and
  the process receives the value with the other parameters.
- `submit` — the form is submitted immediately, so the return value's
  `message` / `redirect` / `nextProcessId` apply right away. In a `ui:steps`
  form this advances to the next step.
- `reload` — the form fetches its definition again, re-running the
  `preRenderProcess`, so the server can check the connection and render the
  connected state (different copy, more fields, a `default` that turns the
  button into "Connected as …"). Values typed into other fields are kept.
  Because the server is the source of truth here, the form also reloads when
  the popup is closed without reaching the callback page — the only mode that
  reloads on cancel, since the callback never ran and the URL is still good.

Limits worth knowing: the popup is opened from the click itself, so default
popup blockers let it through — a browser set to block *all* pop-ups gets a
message under the button instead. A provider served with a
`Cross-Origin-Opener-Policy` header can sever the link with the popup; inside
Factorial the completion still arrives, and `onComplete: "reload"` is the
safest choice for such providers.

A complete sample — pre-render starting the flow, the completion process, the form
process verifying the connection — is in `fcode-examples`
(`references/oauth-connect.md`).
