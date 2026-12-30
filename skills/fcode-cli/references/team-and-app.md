# Remotes, team clones and App commands

Reference for `fcode-cli`: pointing a cloned folder at another workspace (`remote:add`, `remote:set`), cloning every App of a development team (`team:clone`, `team:pull`, `team:status`) and the App folder layout, pushing the App README and marketplace listing (`app:push`), the App's visibility, shared data and required apps (`app:settings:*`), the `releases:*` commands, and the `app:i18n:*` commands.

## `fcode remote:add <workspace-slug>`

Points an already-cloned workspace folder at a different cloud workspace, so
subsequent `fcode pull` / `push` sync with that one instead. Releases don't
use it: `fcode releases:request` tags a candidate on dev, and a second
person promotes it into prod from the dashboard (`fcode-release`).

**`remote:add` makes the added workspace the active one** (`activeTeam` in
`app/.fcode/workspace.json`), and every later `pull` / `push` goes there.

**The first `fcode pull` from a newly added remote rewrites your files.** The
folder has no sync record for that workspace yet, so every process, module, own
locale and dependency manifest the remote has is saved over the local one
(logged `[✨ new]`), and it then reads as up to date. `settings.json` is
replaced too, and `variables.env` takes the remote's value for every key the
remote owns. A key the remote inherits goes to `variables.inherited.env`, and
the local line left in `variables.env` then counts as an override: `status`
shows it `🔥 (conflict)` and `push` creates it in the remote. What the remote
lacks stays on disk and shows as only existing in local; a sensitive one holds
the `********` placeholder, and a push would create it with that literal value.
Re-adding a remote the folder already had keeps its old record.

## `fcode remote:set [workspace-slug]`

Switches the active remote among the ones already added; with no argument it
lists them. Check which one is active before committing `workspace.json`: if a
folder that teammates pull from is left pointing at prod, every teammate who
pulls the repository pushes to production (`fcode-core-concepts` §Workspace
structure (CLI)). Releases never re-point a folder at prod (`fcode-release`).

## `fcode team:clone` / `team:pull` / `team:status`

Work on every App a **development team** owns at once — the team of humans in the
dashboard, not the workspace sense of the word (see `fcode-ama`). `team:clone`
with no argument lists the development teams you belong to so you can copy an id;
with exactly one, it goes ahead:

```sh
fcode team:clone                 # lists your teams, or clones the only one
fcode team:clone <teamId>
```

It creates one folder per App, holding the App's metadata files and a checkout of
that App's workspace:

```
acme-payroll/
┣ 📂 .fcode/team.json      # the team and the Apps cloned into it
┣ 📂 .claude/skills/       # installed once, symlinked into every App below
┗ 📂 payroll-sync/
  ┣ 📜 settings.json       # the App — name, description, id (mirror)
  ┣ 📜 README.md           # the App's README — yours, pushed with `fcode app:push`
  ┣ 📜 MARKETPLACE.md      # the marketplace listing — yours, pushed with `fcode app:push`
  ┣ 📜 CHANGELOG.md        # generated from the App's releases (mirror)
  ┣ 📂 marketplace/logo.*  # the App logo set in the dashboard (mirror)
  ┗ 📂 app/                # a normal workspace — settings.json, processes/, …
```

The checkout is called `app`, never the `dev-<token>` slug it came from: the slug
is in the metadata, and the directory is only a checkout. Releases never
re-point it at prod: they are requested with `fcode releases:request`
and promoted from the dashboard (`fcode-release`). Each level's
`settings.json` describes the thing that level holds, and they never
collide, being one directory apart.

Inside an App's workspace every ordinary command works as usual; the team
commands only add the ones that span Apps:

- **`team:pull`** re-reads the team: it clones Apps added since the last run,
  pulls every workspace, and refreshes each App's metadata files. An App that
  left the team is **reported, never deleted** — remove the folder yourself if
  you want it gone.
- **`team:status`** reports the state of each App's `README.md` and
  `MARKETPLACE.md` (up to date, modified locally, out of date, conflict), then
  runs `fcode status` in the App workspace under its own header.
- **There is no `team:push`.** Code is pushed from inside a workspace, one App at
  a time; the App's README and listing go up with `fcode app:push` (below).
- The App folder's files come in two kinds. **Mirrors** — `settings.json`,
  `CHANGELOG.md`, `marketplace/logo.*` — are rewritten
  on every pull; editing them changes nothing upstream (rename an App in the dashboard, release notes
  are the comments given when a release is requested). **Yours** — `README.md` and
  `MARKETPLACE.md` — are kept when edited: a pull only overwrites one you have not changed since the
  last sync, and reports the ones it kept.
- A failing App doesn't abort the run: it is listed in the summary, and rerunning
  `team:pull` retries only what is still missing. A metadata file the dashboard
  could not serve is left as it was and reported as a warning — it never fails
  the App's clone.

## `fcode app:push`

Uploads the App folder's `README.md` and `MARKETPLACE.md` to the dashboard. Run
it from the App folder or anywhere inside its `app/` checkout — it recognises the
folder by the `settings.json` + `app/` pair. It moves documentation only, never
code.

```sh
cd payroll-sync
fcode app:push            # uploads the files that changed since the last sync
fcode app:push --force    # local wins over a cloud edit
```

- **`README.md`** is the App's README, also shown and editable on the App page's
  **README** tab in the dashboard. A blank file clears it; a cloud README that
  was never written comes down as a stub (`# <App name>` + description) so the
  file exists to be edited.
- **`MARKETPLACE.md`** is the Publication tab's listing: YAML front matter
  `tagline`, `category_id` (a DatoCMS category id), `support_link`, `help_link`
  (`http(s)://` or `mailto:`), then the full description (markdown, 1–5000 chars)
  as the body. Fields the dashboard owns — `publication_state`, `datocms_id` —
  appear as comments and are never pushed. A linked DatoCMS record still wins
  over these fields in the marketplace (see `fcode-ama`).
- **Conflicts**: a file changed both locally and in the dashboard since the last
  pull is refused. `--force` makes the local file win; deleting the file and
  running `fcode team:pull` makes the dashboard win. A file that is only behind
  the cloud is skipped with a hint to pull.
- A file the dashboard rejects is reported with the field and reason (e.g. a
  tagline over 140 characters); the others are still pushed and the command
  exits non-zero.
- After a push the local file is rewritten in the canonical form a pull would
  produce, so `team:status` reads it as up to date.

## `fcode app:settings:view` / `set`

Read and change the settings of the App that decide how it shares company data
with other apps of its team (`fcode-core-concepts` §Shared data and common apps).
Run them in the App folder, as `app:push`:

```sh
fcode app:settings:view --json
fcode app:settings:set --visibility unlisted
fcode app:settings:set --requires "Social Security Spain" --requires "Payroll base"
fcode app:settings:set --no-requires --dry-run
```

| Flag of `set` | What it does |
|---|---|
| `--requires <App>` / `--no-requires` | The apps it requires, by exact name or id, of the same team. This one can then read and write the data they share (`fcode.datastore.required`). Repeat it in install order: the list **replaces** the current one, so include those to keep |
| `--visibility draft` or `unlisted` | `public` and `private` are set in the dashboard: they decide which customers see the app |
| `--dry-run` | Shows the changes without saving |
| `--yes` | Saves without asking. Needed without a terminal |
| `--json` | Prints the result as JSON. `set` also needs `--yes` or `--dry-run`, and lists in `warnings` what the change means for customers: read it on a `--dry-run` before saving |

- **A change applies at once, with no release**, and reaches the companies that
  already have the app. Run `--dry-run` first and show it to the person before
  saving with `--yes`.
- **It works with the permissions of the person logged in.** Only operators and
  Factorial admins of the App's team can change these settings; `view` says
  whether this person can.
- **It warns, without refusing, when an app leaves the list**: this app loses the
  access to its data at once, in every company. Its processes fail only when no
  required app is left; otherwise they go on with the data of the others, often
  with no error, so check the code first (`fcode-core-concepts` §Shared data and
  common apps).
- **It warns, without refusing, when a required app is one companies can't get
  yet**: not released, left as a draft, or private with no company allowed.
  Until they can, no new company can install this app. `view` marks it too, and
  `--json` gives `available` for each required app. `releases:request` repeats
  the warning (`preflight.unavailableRequiredApps` with `--json`).
- **`--dry-run` does not check everything.** The dashboard still refuses, on
  saving, requirements more than one level deep: requiring an app that has
  requirements itself, or giving some to an app that others require. It also
  refuses an app of a product that another Factorial backend serves: HR,
  Compliance and ATS go together; IT, Sales and Enterprise each stand alone.
- When it fails halfway it says what was saved. Fix the cause and run the same
  command again.

## `fcode releases:request` / `view` / `discard` / `list`

Request, review and discard the App's releases, from the App folder or
anywhere inside its `app/`. A request tags a candidate of dev for review and
never touches production; a second person promotes a candidate from the
dashboard. Flags, outputs, refusals and the procedure, validation gate
included: `fcode-release`.

Outside an App folder, the same commands release the global workspace checked
out there, such as `base-app-js`: `fcode-release`
`references/global-workspace.md`.

```sh
fcode releases:list                        # newest first; --status, --json
fcode releases:view                        # the release in progress; [version], --json
fcode releases:request 1.4.0 --notes "Adds the payroll export" --dry-run
fcode releases:request --notes "Fixes the date format" --yes   # adds a candidate
fcode releases:discard --yes               # [version], --json
```

## `fcode app:i18n:changes` / `apply`

List the copies a release must translate, and write translations into the
App's locale files. They run inside any clone of the App's workspace (a plain
`fcode clone dev-<app>` names the App in its slug, no team folder needed), in
a team App folder, or anywhere inside its `app/`. `changes` sends the
workspace's own `i18n/*.yaml` files and its `primaryLocale` and
`requiredLocales` (`settings.json`, own or inherited) to the dashboard, which
checks them against the release last deployed; nothing is pushed. `apply`
writes a JSON of locales to dotted keys into `i18n/`. What is checked, the
flags and the procedure: `fcode-i18n` §Translating for a release.

```sh
fcode app:i18n:changes                 # --json, --strict (exit 1 when promotion would be blocked)
fcode app:i18n:apply translations.json # or - for stdin
```
