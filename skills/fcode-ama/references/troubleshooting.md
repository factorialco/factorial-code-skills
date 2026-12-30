# Troubleshooting the platform journey

Common questions and pitfalls, by journey stage. For code-level problems
(process errors, CLI usage, forms), route to the owning skill
instead — see the routing table in `SKILL.md`.

## Access & team

- **"I requested access and heard nothing."** Requests are reviewed by an
  administrator; the outcome arrives as a notification. If it's been
  unreasonably long, escalate (internal: `#factorial-code-users`).
- **"My colleague can see apps I can't."** Apps belong to the development
  team, not the individual. If you're not seeing the team's apps, you may
  have been placed in a different team — escalate to have it corrected.

## App creation & setup

- **"Should I enable the integrations framework?"** When the app syncs a
  supported capability between Factorial and an external system, in either
  direction (such as compensation, expenses or employee updates out of
  Factorial, or payroll results, expenses or vendors into it),
  whether that system is a vendor's or the customer's own; not otherwise. The
  decision rule is stage 2 in `journey.md`. Work it out
  from the use case rather than asking the user, who rarely knows, then
  recommend it with its benefits over their own design and let them choose.
- **"How do I change what my integration App syncs?"** In the development
  workspace's **Settings › Integrations framework** tab, or in
  `factorial.integration` of its `settings.json` (`fcode-cli`
  `references/settings-json.md`). The tab only shows for an App built on a base
  integration App. Changing between API and file needs the App's code changed
  too, and a new data type may need another OAuth scope. Customers get the
  change with the next `stable` release.
- **"There are no OAuth steps in my checklist."** An app that requests no
  OAuth scopes never runs the OAuth flow, so the steps are hidden. Request
  scopes from the App settings' OAuth tab and the setup steps reappear.
- **"I have no OAuth application / my OAuth credentials are missing."**
  They're created automatically, for every role: development when the App is
  created, production with its first release, on the App settings' OAuth
  tab. If one hasn't appeared by then, escalate.
- **"My integrations-framework app doesn't show up / installs oddly."**
  Framework apps must be linked to their Factorial integration (checklist
  step "Link the Factorial integration", on the app's Settings page) —
  installations and the marketplace resolve the app by it.
- **The Getting started checklist disappeared.** It only shows for live
  (`active` / `published`) apps; suspended or archived apps are managed from
  the Settings page.

## Local development

- **"Where do I start coding?"** The Development tab's **"How to build
  locally"** guide gives the two commands (install the CLI, `fcode clone
  <dev-workspace-slug>`); the clone includes the base app code (API clients,
  webhook/schedule/email/form helpers). Everything CLI: `fcode-cli` skill,
  `/docs/cli/`.
- **"`fcode clone dev-<id>` can't find the workspace."** The slug is an
  encoded token, not the app's UUID — copy the exact command from the
  Development tab's "How to build locally" guide (`fcode-cli`).
- **"`fcode clone team-…` says I don't have access to the team."** A `team-…`
  name is the development team's roster group, not a workspace: use
  `fcode team:clone` instead (`fcode-cli`).
- **"How do I get all my team's apps at once?"** `fcode team:clone` — it lists
  your development teams when run without an id, then creates one folder per
  app with that app's dev workspace inside. `fcode team:pull` afterwards picks
  up apps added since, and `fcode team:status` reports them all (`fcode-cli`).
- **"`fcode team:pull` says this isn't a development team folder."** Run it at
  the root created by `fcode team:clone` — the one holding `.fcode/team.json` —
  not inside an app or its workspace.
- **"I pushed but the released form/webhook didn't change."** Expected:
  consumers pin to the `stable` alias, and `fcode push` only updates the
  working copy. The released version changes when a new release moves the
  alias. See `fcode-core-concepts`.

## Demo companies & Test marketplace

- **"How do I get a demo company to test in?"** Create an App: it comes
  with its own demo company, generated in the background, and the team is
  emailed when it's ready. Open it from the App's Development tab (**Open in
  demo**). With no demo company yet, the Demo companies page only offers
  **Create an App and its demo**.
- **"The App's demo company isn't there yet."** It is generated after the App
  is created and can take a while; the team is emailed when it's ready. If
  it never arrives, escalate (SKILL.md › Escalation).
- **"I can't create a demo company, only request one."** That is only for an
  *extra* demo company, for exceptional cases when the App's own can't serve
  — first ask why it can't.
  Direct creation (and the Demo generator) is for Factorial internal users;
  everyone else requests one and gets an email when it's provisioned.
- **"My app isn't listed in the Test marketplace."** It lists the apps in
  *your team's* development environment — check you're in the right team and
  the app is live.
- **"The install asks for credentials."** That's the point: the Test
  marketplace runs the real OAuth flow against the demo company, using that
  demo company's access credentials.
- **"My development OAuth doesn't work."** A development OAuth application
  linked to a demo environment authorizes against **that demo environment's
  API host** — check the OAuth app is linked to the demo company you're
  actually testing with.
- **"OAuth works for one company but fails for others."** Check how the
  Factorial OAuth application was created: a **company-scoped** app (created
  from `/oauth/applications` on the Factorial API host) only ever authorizes
  its own company, while a **global** app (created from the Factorial
  Backoffice) works across companies. An app installed by many companies
  needs a global OAuth app — see stage 4 in `journey.md`.
- **Two `INSTALL`/`SETTINGS`/`UNINSTALL` forms fight each other.** A legacy
  role stored in the cloud can claim the same slot as a reserved slug; the
  first process slug (alphabetically) wins and a duplicate-role warning is
  reported. See the legacy note in `fcode-factorial-actions`.
- **"My installation is stuck in `configuration_pending`."** The install
  isn't finished until setup completes (the `install` form).
  Re-open the app from the marketplace and finish configuration. If the setup
  can't be finished (the `install` form is broken, or you no longer need that
  installation), remove it instead. An installation whose setup never finished
  can't be suspended or uninstalled, but it can be removed: open it in the
  dashboard (the App's Development tab for a dev installation) and choose
  **Remove installation**. This deletes the installation and its `deploy-`
  workspace, and revokes the company's stored Factorial token for it unless
  another installation of that company still uses it, so a `FACTORIAL_TOKEN`
  copied into `variables.local.env` stops working. Installing again from the
  marketplace starts over. Anyone on the App can remove a dev
  installation; a demo or production one needs a Factorial admin of the App's
  team, or an operator. This does not apply to an installation that was set up
  and then lost its connection: reconnect that one (next entry).
- **"The installation lost its connection."** When Factorial refuses its
  refresh token, an `active` installation moves to `connection_pending`.
  Reconnect it from the marketplace: one already configured goes straight
  back to `active` without the install form — its configuration is still in
  the App's datastore. An unlisted app has no page there: reconnect it from
  the **Settings** page of an app that requires it. Reinstalling after an uninstall, or reviving a
  `suspended` installation, asks for the install form again.
- **"Variables differ between companies."** By design: each installation
  workspace holds only that company's variables and executions. Shared
  values belong in the parent (dev/prod) workspace; per-company overrides in
  the installation. See `fcode-core-concepts` for inheritance rules.
- **"Where do I see an installation's logs / variables / schedules?"** In its
  `deploy-` workspace — the "Open on platform" action lands on its executions
  page, from the Installations page rows or (beside the company selector) the
  Test marketplace app page.
- **"How do I get a `FACTORIAL_TOKEN` for an installed company?"** Use
  **Copy FACTORIAL_TOKEN** in the "…" menu on the Test marketplace app page.
  It's a live API credential for that company: put it in
  `variables.local.env`, never commit or log it (procedure in `fcode-cli`).
## Releases

Release rules (lifecycle, who promotes or discards, four eyes) are in
`journey.md` §8; the commands are in `fcode-release`.

- **"Version must be greater than the latest deployed release."** Releases
  are strict semver, always increasing; only a deployed version is taken.
- **"Another release is in progress."** One release per App is under review
  or being promoted. Add a candidate to it with `fcode releases:request`,
  or discard it first to request another version.
- **"I can't request a release."** The app must be `active` or `published`;
  suspended/archived apps can't release.
- **"I requested a release but production did not change."** A request only
  tags a candidate on dev; a second person promotes it from the review page.
- **"The reviewer asked for changes."** Push the fixes to dev and run
  `fcode releases:request` again: it adds the next candidate.
- **"Tagging the candidate failed."** Fix the cause and run
  `fcode releases:request` again to add a new candidate.
- **"My release failed."** The copy of the promoted candidate into prod gave
  up; the error is on the review page and in `error` from
  `fcode releases:list --json`. Fix the cause, then promote it again. A
  failed release below a version deployed after it can no longer be promoted
  (promotion re-checks the version): request the fix as a higher version.
- **"Customers still see the old button / label / form / agent description
  after I edited prod."** Expected: installations pinned to the `stable`
  version of prod read each process's `factorial` block and the four
  versioned settings from it, so they do not see an edit in prod — and the
  next release overwrites it. Make the change in dev and release it; it reaches
  customers when that release is the stable one (`journey.md` §8). Only
  variables and the non-versioned settings act at once.
- **"An edit in prod did reach customers."** First check whether the
  installation is unpinned: `prod-{appId}` among the parents of its
  `deploy-…` workspace has no version (*Live*). It then runs prod's working
  copy, and no release changes that: pin that parent to `stable`, unless it
  is kept Live on purpose (`journey.md` §10). If it is pinned and the edit was
  to a process's `factorial` block or webhook, its version was published
  before the platform versioned them and keeps none: releasing a new version
  and making it stable fixes that.
- **"The release failed on the error handler."** The candidate's handler
  names a process the candidate lacks, pins one of dev's own processes to a
  version, or names a parent prod does not inherit. Fix it in dev and request
  a new candidate (`journey.md` §8).
- **"We need to switch this off right now."** There is no live switch, and
  editing prod changes nothing for installations on a version that pins it.
  The lasting fix is a release that turns it off, made stable (`journey.md`
  §8). In an emergency, such as a public webhook or form leaking data, do not
  wait for it. Tell the user the fastest option that applies:
  - **A webhook with `CUSTOM` or `TEAM` auth:** rotate or delete the variable
    that holds its token, in every workspace that sets it. Variables are live,
    so this closes it at every version, and stops legitimate callers too.
  - **An earlier release did not expose it:** make that release stable again.
    This rolls back everything else in the newer one, and does not move
    installations that are Live or pinned to a tag.
  - **Neither applies, or data is already leaking:** escalate to the Factorial
    Code platform team at once.

  Then close the old versions. A webhook or public form called at an explicit
  tag answers as that version published it, so delete every version that has
  it open; one that a workspace pins by tag cannot be deleted until that pin
  moves.
- **"I can't promote or discard the release."** Check who may in
  `journey.md` §8; the requester of a candidate never promotes it.
- **"I edited the base app but the workspace inheriting it still runs the old
  code."** / **"A process I just added to the base app isn't visible in the
  child."** The parent link is pinned to one of the base app's versions, so the
  child gets that release and nothing published after it. Check `parentTeams` in
  the child workspace's `settings.json` (or team settings → parent teams): an
  entry like `{ "slug": "base-app", "version": "stable" }` is pinned, a plain
  slug is live.
  Ship the change by releasing the base app and setting the release as stable:
  that re-points every child pinned to `stable` at once (`fcode-release`
  `references/global-workspace.md`). Model in `fcode-core-concepts`.
- **"I can't delete this version/alias — it says workspaces are pinned to
  it."** Exactly that: other workspaces inherit through it. Unpin them (or
  re-point the alias, which is allowed) before deleting.

## Publication & marketplace

- **"My app isn't in the production marketplace."** Checklist: (1) it needs a
  deployed release (`published` status); (2) if it's **private**, it's only
  visible to its allowed companies — for anyone else it doesn't exist; (3)
  the listing needs metadata (fallback description or linked DatoCMS record);
  (4) an **unlisted** app never appears: companies get it with an app that
  requires it (`fcode-release`).
- **"I edited the Publication tab but the listing shows something else."**
  A linked DatoCMS record overrides fallback metadata **field by field** —
  edit the DatoCMS record (or unlink it) for those fields.
- **"`fcode team:pull` didn't refresh my App's `README.md` / `MARKETPLACE.md`."**
  It keeps a file you edited locally and have not pushed — `fcode app:push`
  uploads it, or delete the file and pull again to take the dashboard's copy
  (`fcode-cli`).
- **"How do I install a private app for one customer?"** Create a production
  installation from the App detail page, providing the Factorial company ID —
  developers can do this themselves (an administrator can too).
- **"Customers can't connect / authorize."** The customer connect flow (the
  "Connect your Factorial account" page linked from App detail) needs a
  **production OAuth application** and at least one deployed release; until
  both exist it isn't available.
- **"Invalid or expired OAuth state" / "OAuth state missing required
  claims"** on the connect flow: the authorization attempt went stale or was
  tampered with — restart from the connect link.
- **"We unpublished / made the app private — did existing customers lose
  it?"** No: companies with an existing installation keep access.
