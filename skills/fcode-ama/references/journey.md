# The Factorial Code journey, stage by stage

Roles: **Internal** (Factorial developer), **Partner** (external company
building with Factorial), **Factorial Customer** (a company that uses
Factorial, building for its own Factorial account), **Individual Contributor
/ IC** (anyone else, e.g. someone doing a security audit). Where a stage has
no role callout, it is the same for everyone; Partner, Factorial Customer and
IC always follow the same flows.

## 1. Landing and access

Entry point: `https://code.factorialhr.com` — the public docs and the
request-access form.

Submitting the form opens an **access request** that an administrator reviews
(`pending_approval → approved | rejected`). The requester is notified of the
outcome and, once approved, can sign in to the platform. Describe only that
outcome — never how sign-in credentials are provisioned or delivered.

Approved users belong to a **development team**. Teams share everything: every
app any member creates is visible to and editable by the whole team. If the
administrator sees the requester's organization already has a team on the
platform, the new user is added to that team instead of getting a new one.

## 2. Create an App

From the **Apps** page — creating an app is the first thing to do after
signing in. The creation flow asks for:

1. **Basics** — name and purpose, and the programming language:
   **JavaScript** or **Python** (this selects the language-matched base
   workspaces the app inherits).
2. **OAuth scopes** — the scopes the app will request on the Factorial API.
   They bound the app's permissions, so request only what the app's code
   calls. Exposing a process as a Factorial One tool needs no scope: One
   invokes it from the `factorial` block in the process's metadata
   (`fcode-factorial-actions`). Request `one:read` / `one:write` only when
   the app's own code calls Factorial One resources through the API.
   Scopes can be extended later from the app settings' OAuth tab, which
   re-opens the corresponding setup step.
3. **Integrations framework** — whether the app uses it. **Decide it from
   what the app syncs, not from whether the user knows the framework**:
   plenty of apps exchange data with external systems without it, and opting
   in changes what they build. It applies when the app syncs one of the
   supported capabilities between Factorial and an external system, **in
   either direction** and **whoever owns that system** (a vendor's product or
   the customer's own internal API alike):
   - **Outbound** (Factorial → external system): **employee compensation,
     expenses, financial documents, worked time, and employee updates** (new
     hires, terminations, contract and personal data changes, leaves).
     Factorial starts worked time only as a file for now, and exports
     financial documents only through an API. An App can also be built to
     export vendors, tax codes, journal entries and purchase orders, but
     Factorial can't start those yet, and neither can the App: tell the user
     before they build on it. The App inherits the sync process and the
     `record-sync` core, and ships only the mapping and delivery of its
     records (`fcode-examples`); webhook delivery, retries and per-customer
     isolation come with it, so it never polls for changes or keeps its own
     cursor and idempotency keys.
   - **Inbound** (external system → Factorial, an import): records Factorial
     tracks as inbound sync rows, today compensations (payroll results),
     expenses, finance vendors, financial documents and tax codes, leaves, and
     employees and teams.
     The App reads the external system and extends `InboundRecordSync`
     (`fcode-examples` `references/integration-inbound.md`; docs:
     `/docs/building-apps/inbound-sync/`).

   When the user creates the App, they also pick how it delivers its export
   syncs, through the other system's **API** or as a **file**, and its export
   and import syncs. That preselects the OAuth scopes and starts the App's
   catalogue, which can be changed later (`fcode-cli`
   `references/settings-json.md`). Recommend the mode from what the external
   system takes in; the App's code has to match it.

   In either direction a sync run starts on a schedule or when a user starts
   it from Factorial's UI (a sync or an import button). The App's own code can
   also start an **import** through the API (`syncRuns.create`), so the user's
   own trigger (a process polling the external system, say) can start one. It
   can't start an export: Factorial does. The framework does not apply to
   notifications or messages (Slack, email), reports or read-only
   automations. When the user describes a design of their own (polling
   payroll runs, their own trigger, a hand-built import, say), there is a
   better way to build it, and the point is to show them why: compare the
   two side by side as the customer's payroll or finance admin lives them.
   With the framework, a sync runs on a schedule or from a sync or import
   button in Factorial (for an import, their own trigger still works, since
   the App can start it), and the admin sees there that everything
   synced or imported, or which items failed and why, or a missing
   configuration that needs attention. With their design, a failure stays in
   the App's logs and the admin finds out late. Recommend the framework,
   never as required, and leave the choice to them.
   Framework apps inherit the `base-integration-app` templates, so the
   developer implements only the mapping. Platform docs:
   `/docs/building-apps/integrations-framework/`; full specification:
   `https://apidoc.factorialhr.com/docs/integrations-framework`. A standard
   app is free-form: forms, scheduled jobs, webhooks, reports, syncs of any
   other shape.

   **A syncing App also has to be registered with Factorial.** The data types
   picked at App creation don't do that: they preselect the OAuth scopes and
   start the App's catalogue. Factorial starts or
   accepts sync runs only for an integration it has registered, inbound or
   outbound, and developers can't do that themselves. Before the first sync
   run, ask for it: internal Factorial developers in Slack
   `#factorial-code-users`, everyone else through their Factorial contact. This
   step is temporary and will be removed in a future release, so mention it
   in the App's setup notes but don't automate around it.

App lifecycle: `active → published → suspended → archived` (`published` is a
side effect of the first deployed release, never set by hand; suspended and
archived apps are managed from the app's Settings page).

## 3. The Getting started checklist

The App detail page shows a **Getting started** checklist while the app is
live — the ordered setup steps before customers can install it:

| Step | Shown when | What it is |
|---|---|---|
| **Build the App locally** | always (guidance) | Install the CLI and clone the dev workspace — see stage 5 |
| **Link the Factorial integration** | integrations-framework apps only | The Factorial integration this app maps to; installations and the marketplace resolve the app by it. Done from the app's Settings page |
| **Configure development OAuth** / **Configure production OAuth** | only when the app requests scopes | Client credentials per environment — see stage 4 |
| **Publish a release** | always | See stage 8 |
| **Add marketplace metadata** | always | See stage 9; complete once the listing has a fallback description or a linked DatoCMS record |

An app that requests no scopes never runs the OAuth flow, so the OAuth steps
don't appear; requesting scopes later brings them back.

## 4. OAuth applications

Each environment (development / production) has its own OAuth application —
the client credentials for the OAuth flow against the Factorial API. The
token obtained in the development flow lands in the dev workspace; the
production one is what customers use to authorize their Factorial account.
Docs: `/docs/building-apps/oauth/`.

OAuth lives on the **App settings → OAuth tab**: the requested scopes,
followed by the development and production credentials. The Getting started
checklist and the Test marketplace's "Configure dev OAuth" both link there.

The OAuth applications are created automatically, the same for every role:
the **development** credentials when the App is created, the **production**
ones with its first release. Each appears in its environment's section of the
OAuth tab, and later changes to the App's name or scopes reach it on their
own. An automatically created credential can't be edited by hand. If one
hasn't appeared by then, escalate.

Credentials can still be entered by hand in an environment's dialog — for
example to use an OAuth application created on the Factorial side. There are
**two kinds of OAuth application** there, and the difference matters when
authorization fails:

- **Global OAuth apps** — usable by several companies; created from the
  Factorial **Backoffice** (`/backoffice` on the Factorial API host, e.g.
  `https://api.eu2.demo.factorial.dev/backoffice`).
- **Company-scoped OAuth apps** — tied to a single company; created from
  `/oauth/applications` on the Factorial API host (e.g.
  `https://api.eu2.demo.factorial.dev/oauth/applications`).

An app meant to be installed by many companies needs a **global** OAuth app —
a company-scoped one will only ever authorize its own company. When creating
one by hand, register the redirect URIs the credential dialog shows.

Once running, tokens are handled by the platform — installed apps get their
OAuth tokens automatically; there is no credential handling in app code.

## 5. Build locally

The recommended loop is local-first, with your own AI agent and the
`fcode-*` skills:

```
pnpm install -g @factorialco/fcode-cli
fcode clone <dev-workspace-slug>
```

Copy both commands from the **"How to build locally"** guide on the app's
Development tab — it fills in the real workspace slug, whose `dev-…` token is
an encoded value, not the app's UUID (see `fcode-cli`).

Working on several of the team's apps? `fcode team:clone` brings all of them
down at once, one folder per app, each holding that app's dev workspace — and
gives the team a common layout to create per-app git repos from (`fcode-cli`).

The clone brings the whole skeleton: the workspace layout, and the shared
base code every app inherits — Factorial API clients, helpers for webhooks,
schedules, email, and forms. Implement and test locally (`fcode run
<process-slug>`), then `fcode push` to upload to the cloud **dev workspace**
and continue integration testing there. CLI reference: `fcode-cli` skill and
`/docs/cli/`.

## 6. Demo companies

Demo companies simulate Factorial customers for the testing phase. They
belong to the development team and are listed on the **Demo companies** page.

**Every App gets its own demo company, for every role.** Creating the App
starts generating it in the background, and the team is emailed when it's
ready. It runs only that App, and it is the default place to test: the App's
**Development** tab shows it, with **Open in demo** (the App's Marketplace
page in that company, signed in) and its login. Nobody needs a demo company
before building, so a user who asks how to test in a demo and has no App
yet should create one (stage 2) — the Demo companies page itself, while the
team has none, only offers **Create an App and its demo**.

**An extra demo company is for exceptional cases only**, when the App's own
demo company can't be used for a reason the App itself doesn't solve. Most
teams never need one: don't suggest it unprompted, and when someone asks for
one, first ask why the App's own demo company can't serve. When that reason
holds, how to get one depends on the team's role:

- **Internal**: create it directly with the **Demo generator**, and save it
  in Factorial Code.
- **Partner, Factorial Customer, Individual Contributor**: use **Request a
  demo company**; an administrator provisions it and you are notified by
  email when it's ready.

Both appear on the Demo companies page once the team has a demo company,
and on the Development tab under **Use another demo company**.

## 7. Test marketplace — test the install

The **Test marketplace** is a simulation of the production Factorial
marketplace that runs against demo companies. It lists the apps in the
team's development environment. From there you:

1. Pick the app and the demo company — by default the App's own.
2. Go through the real **OAuth flow** with that demo company's access
   credentials.
3. Perform the **install**.

Installing creates a new **installation workspace** (`deploy-{installationId}`)
that inherits from the app's dev workspace. It holds only that company's
variables and executions, fully isolated from other companies — and because
it inherits, any change pushed to the dev workspace is automatically
available in every installation.

Installation lifecycle: `connection_pending → configuration_pending →
active → suspended → deprovisioned`. `connection_pending` waits for the
OAuth connection, and an `active` installation whose connection Factorial
refuses drops back to it; `active` comes once the customer completes setup.

For each company that has an installation, the Test marketplace app page
links to its `deploy-` workspace — the **"Open on platform"** button beside
the company selector, landing on the workspace's executions page. That
workspace is where the installation's execution logs, variables, schedules,
and webhooks live; the Installations page's row action ("Open on platform")
opens the same page, and each row also links to the installation's App
("View App"). The app's Development and Production tabs show an
installations count linking to the Installations page filtered for that app
and environment.

The Test marketplace app page's "…" menu offers **Copy FACTORIAL_TOKEN** —
that `deploy-` workspace's Factorial API token, for running processes
locally in that company's context (goes in `variables.local.env`; handle as
a secret — see `fcode-cli`) — alongside Re-install / Uninstall.

### The app's forms

The marketplace views render each of the app's forms according to the role the
platform resolves for it (field reference in `fcode-cli`; forms in
`fcode-forms`; the `factorial` block in `fcode-factorial-actions`):

| Form | How it is declared | Shown |
|---|---|---|
| Install | process slug `install` | At install time — the installation form |
| Settings | process slug `settings` | From the installed app — settings, mappings, configuration |
| Uninstall | process slug `uninstall` | When uninstalling — e.g. to remove webhook subscriptions the app created |
| App tool | `factorial.form.appTool: true` | On the app's own page, for the installing company's users to run — file uploads, one-off automations |

The rules for the first three, the reserved slugs, are in
`fcode-factorial-actions`.

Everything exercised here behaves identically in the production marketplace,
where installations get the forms (and every other entry point) as the App's
stable release publishes them, not as `dev-…` has them now.

## 8. Release and promotion to production

A release works like a pull request. The release under review is the pull
request, and each **candidate** is a push to it: a tag of the dev workspace
in the cloud. A second person promotes one candidate into production.

When development is done, request a **release**: a semver version plus
release notes, from the app's Production tab (**Request release**) or with
`fcode releases:request` from the App folder (`fcode-release`). Any
member of the app's team can request one, and an App has one release in
progress at a time. The platform enforces that the app is live and that the
version is strictly greater than the latest deployed one and not deployed
already (a `failed` or `discarded` version can be requested again).

Requesting a release does not touch production. It records the release
`requested` (under review) and a candidate, and tags the dev workspace as
that candidate, `X.Y.Z-rc.N.<id>` (a **workspace version** of every
process, module, and i18n file, as written). The tag job retries on its
own; when it gives up, the candidate stays untagged and can never be
promoted. Try a candidate on dev with `fcode run <process> --version <tag>`
before promotion.

While the release is under review, a new request of the same version adds
the next candidate to it: push the fixes to dev, then request again.
Another version is refused until the release is promoted or discarded. The
commands, their flags and messages: `fcode-release`.

The release is reviewed on its review page in the dashboard — best
practices, correct use of the Factorial Code templates (not reinventing
what the base workspaces provide), and correct handling of secrets and
credentials. The reviewer either asks for changes, which arrive as a new
candidate, or promotes a tagged candidate.

The review page's diff, against the stable release installations run, also
lists what changes in each process's **exposure to Factorial** (its
`factorial` block and its webhook) and in the four **versioned workspace settings** (primary
locale, error handler, agent description, Available in Factorial One), and
warns when the release clears a setting prod sets. A change that widens what
installations expose — an entry point turned on, a form made public or
offered on the App's page, a required policy removed or loosened, a Factorial
One tool asking for less approval, a webhook turned on or made public, the
App made available in One — is tagged
**Widens exposure** at the top. A change in how a webhook's callers
authenticate (`TEAM` ↔ `CUSTOM`, another header or secret variable) is tagged
**Breaks callers**: the callers must be updated when the release becomes
stable. Neither tag blocks the release: the reviewer checks it is meant.

Release lifecycle: `requested → deploying → deployed | failed`. A `failed`
release can go back to `deploying` (promoted again) or to `requested` (its
version requested again, which adds a candidate). A `requested` or `failed`
release can be `discarded`. Only a `requested` or `deploying` release is in
progress: a `failed` one does not block a request for another version. **Promoting** a candidate turns the
release `deploying` and starts a background copy: it copies the candidate's
tag into the **prod workspace** (`prod-{appId}`, created on the first
release), deleting what the candidate lacks, and tags prod with `X.Y.Z`.
The version is re-checked against the latest deployed one at promotion, not
only at request: a `failed` or reopened release that sits below a version
promoted after it is refused, so an older version never reaches production.
The request dialog and the CLI list those deletions, and the variables prod
lacks, before you confirm.

What the copy brings besides code:

- **Each process with the `factorial` block the candidate published**, so a
  change made in dev after the candidate was tagged waits for the next
  release.
- **The four versioned workspace settings** of the candidate (primary locale,
  agent description, Available in Factorial One, error handler;
  `fcode-core-concepts`). Each one the candidate sets becomes prod's own; one
  it leaves unset makes prod inherit it again. So set them in dev, like the
  code: a value edited in prod is overwritten by the next release.
- **Settings that exist only in prod are lost.** Releases used to leave these
  four alone, so an older App may have set them only in prod. Before its first
  release with this behaviour, compare prod's own values with dev's and copy
  into dev the ones dev lacks. Otherwise the release clears them: an App with
  `availableInOne: false` only in prod can become available in One.
- **The error handler is pointed at prod's copy of the same process**; a
  handler on a parent workspace's process is kept as it is. The release
  fails before copying anything when the handler names a process the
  candidate does not hold, pins one of dev's own processes to a version
  (`tag`), or names a process of a parent prod does not inherit: fix the
  handler in dev and request a new candidate.
- **Never variables or the settings that are not versioned** (timezone,
  required locales, parameters validation, `webhookAuth`, parent teams):
  those are prod's own and set there by hand.

Prod's `X.Y.Z` version publishes all of it with the code, and that version is
what installations read once it is stable. The copy retries on its own (an
error-handler failure fails at once); when it gives up, the release turns
`failed` with the error. A failed release can be promoted again or
discarded, and its version can be requested again. A snapshot containing
failed entities never becomes a candidate.

**Discarding** closes a release without promoting it
(`fcode releases:discard`, or the review page). Operators and the
Factorial admins of the team can discard a release under review or a failed
one. The person who **opened** the release — who requested its first
candidate — can discard it while it is under review; adding a later candidate
does not grant discard, so a member cannot close someone else's release by
pushing a candidate onto it. The candidate tags stay on dev, and the version
can be requested again.

Treat prod's code as read-only: changes belong in dev and reach production
through a release (shared variables, credentials and the non-versioned
settings are still managed there). Editing a process's code or `factorial`
block, or a versioned setting, in prod does not reach the installations pinned
to `stable`, but reaches the unpinned (Live) ones at once (§10), and the next
release overwrites it; the console warns with a notice on prod. A deployed
release:

- is the one the **`stable` alias** can point at, so external consumers roll
  out (or back) by alias moves (mechanics in `fcode-core-concepts`); the
  first deployed release becomes stable on its own;
- on the first success, flips the app to **published**.

### Who promotes a release

Nobody pushes code to the prod workspace: promoting a candidate copies it.
Promoting takes a second person, one of:

- **A Factorial team admin**: a member with a Factorial address holding the
  admin role on the app's owning development team, from the release's
  review page.
- **An operator** (the Factorial Code platform team) — the route for
  Partner, Factorial Customer and IC teams and for members holding the
  developer role.

**Four eyes**: the person who requested a candidate cannot promote that
candidate, operators included. A team whose only Factorial admin requested
every candidate needs an operator, or another admin, to promote.

Marking a release **stable** — re-pointing what every customer installation
follows, i.e. rollout or rollback — takes an operator or **any team admin**,
no Factorial address required: an external team governs its own app's stable
pointer.

The full role-by-workspace matrix is in the public docs:
`/docs/building-apps/permissions`.

The release flow wraps workspace version publishing — don't publish versions
or move `stable` by hand.

## 9. Publication — the marketplace listing

The App detail page's **Publication** tab manages what the listing shows:

- **DatoCMS record** — Factorial Code integrates with DatoCMS, where the
  public meta-information for integrations is managed (descriptions in
  multiple languages, screenshots, tutorials). If the app has a DatoCMS page,
  link it here and the Factorial marketplace consumes it. When both exist,
  DatoCMS content wins over the fallback **field by field**.
- **Fallback metadata** — tagline, markdown description, categories, and a
  screenshot gallery, kept in Factorial Code itself. Enough for apps without
  a public DatoCMS page (e.g. one built for a single customer), where a
  single language suffices. The same fields (minus the screenshots) live in
  the App folder as `MARKETPLACE.md` and can be edited from Git — see
  `fcode app:push` in `fcode-cli`.

**Agent description** — a short description written for Factorial's AI agent
(One), which reads it to decide whether the App fits what a user asked for.
It is not the tagline: the tagline sells the App to a person, the agent
description tells a model exactly which requests it serves. One falls back to
the tagline when it is missing. English only, at most 300 characters, plain
text. Write three things:

- **What it does** — the concrete job, naming the external system.
- **Use it when** — the situation or request it answers.
- **Not for** — the nearby requests it does not handle.

> Sends approved payroll to Acme Payroll every night. Use it when a company
> runs payroll in Acme and wants Factorial as the source. Not for expenses or
> invoices.

It lives in this stage but is a workspace setting, not part of the
Publication tab: `factorial.agentDescription` in the App workspace's
`settings.json`, uploaded by `fcode push`, or the workspace's **Settings ›
Factorial** tab in the platform web client (field reference: Workspace
settings in `fcode-cli`). Set it on `dev-…`: a release copies it into
`prod-…`, and installations and the marketplace catalogue read it from the
stable release's version, so a new description reaches customers with the
next stable release.

It is not a process's `agentTool.description` (`fcode-factorial-actions`):
the agent description tells One whether to pick the App; a process's
`agentTool` texts tell it when to call that process, or how to fill in a
lifecycle form.

The **README** tab holds the App's internal README — documentation for the
team that owns and operates the App, not shown to end users. It is the same
`README.md` the CLI writes into the App folder (`fcode-cli`).

**Private apps**: a private app is discoverable and installable only by an
allow-list of Factorial companies (it must still be published). The
visibility settings live in **App settings → Marketplace visibility**. To make a
private app available to a company, a **production installation** is created
from the App detail page — by an administrator or by a developer who provides
the Factorial company ID (Factorial's Forward Deployed Engineers do this for
customer-specific apps).

**Unlisted apps**: a common app, which only collects data for other apps, is set
to `unlisted` in the same place. It never appears in the marketplace; companies
get it with an app that requires it (`fcode-release` §Required apps and unlisted
apps).

## 10. Production

Published apps appear in the production **Marketplace** with the same views
tested in the Test marketplace: install (OAuth flow + `INSTALL` form),
settings, user-facing utilities, uninstall. Each installing company gets its
own isolated installation workspace, exactly as in stage 7. The customer
connect flow (production OAuth) is available once the app has a production
OAuth application and a deployed release.

### Changing what installations get

New installations are pinned to the `stable` version of `prod-{appId}`, so a
change reaches them only when a release carrying it becomes stable, and that
includes switching something off: there is no live switch (in an emergency,
see "We need to switch this off right now" in `troubleshooting.md`). What
reaches installations at once:

- **Variables and the non-versioned settings** set in prod.
- **Everything, for an unpinned (Live) installation.** It inherits
  `prod-{appId}` with no version, so it runs prod's working copy: every push
  or edit in prod, and every promotion's copy even before the release is
  stable. It was created before installations were pinned, or while prod had
  no `stable` version, or is kept Live on purpose (beta testers, testing in
  production). Making a release stable never pins it: someone has to pin its
  parent to `stable`.
- **Process exposure and webhooks, for an installation pinned to an old
  version that keeps none** (`fcode-core-concepts`, `references/versioning.md`).
