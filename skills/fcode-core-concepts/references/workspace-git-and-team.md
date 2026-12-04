# Team checkouts, git and `metadata.json` at a glance

Reference for `fcode-core-concepts`: the development-team layout (`fcode team:clone`, one folder per App), what to commit in git (`app/.fcode/workspace.json` and `remote.<hash>.json`, resolving conflicts in them), checking `activeTeam` before committing, and an overview of what `metadata.json` configures. The workspace folder layout itself is in `SKILL.md`.

A whole development team checks out one level up, one folder per App, with the
workspace laid out in `SKILL.md` "Workspace structure (CLI)" nested inside it — `fcode team:clone` in `fcode-cli`. The
repository is the team root: commit `.fcode/team.json` and every App folder.

```
acme-payroll/               # the development team
┣ 📂 .fcode/team.json       # the team and the Apps cloned into it
┣ 📂 .claude/skills/        # installed once, symlinked into every App
┗ 📂 payroll-sync/          # one folder per App — commit it, `app/.fcode/` included
  ┣ 📜 settings.json        #   the App — name, description (mirror, read-only)
  ┣ 📜 README.md            #   the App's README (editable, `fcode app:push`)
  ┣ 📜 MARKETPLACE.md       #   the marketplace listing (editable, `fcode app:push`)
  ┣ 📜 CHANGELOG.md         #   generated from the App's releases (read-only)
  ┣ 📂 marketplace/logo.*   #   the App logo (read-only)
  ┗ 📂 app/                 #   the workspace layout in SKILL.md
```

**In git, commit `app/.fcode/`, both `workspace.json` and
`remote.<hash>.json`.** The remote file is the sync baseline: each resource's
id and content hash as of the last pull or push. Without it `fcode` doesn't
recognise the folder, so a fresh clone that lacks it fails every
`fcode status`/`pull` with "not a Factorial Code workspace". It changes whenever
a resource changes, and can conflict when two people push around the same time.
Don't hand-merge it, because the ids decide whether a variable is new or removed
on the next push. Take either side, then run `fcode pull` in `app/`, which
rewrites it from the cloud. (`fcode team:pull` does the same for every App, but
only from the development-team root.) The CLI gitignores what must stay out
(`variables.local.env`, `datastore.json`, `.env`, inherited files,
`storage/`). Full workflow: `/docs/building-apps/github/`.

**Check `activeTeam` in `workspace.json` before committing it.** It decides
where every teammate's `fcode push` goes, and `fcode remote:add` makes the
remote it adds the active one. Never `fcode remote:add prod-…` in a checkout
teammates pull: releases are requested, never pushed to prod
(`fcode-release`). If a checkout was re-pointed anyway, switch back with `fcode remote:set dev-…` (`fcode-cli`)
before committing, or every teammate who pulls the repository pushes to
production.

`metadata.json` is where a process's webhook trigger and its **Factorial
Action** are configured — edit it and `fcode push`. A webhook is public
(`authMode: NONE`), inherits the workspace `webhookAuth` from `settings.json`
(`TEAM`), or carries its own header and team variable (`CUSTOM`). The
`factorial` block says how Factorial reaches the process: a master switch,
whether Factorial waits for the result, the policies a user needs, and one
sub-block per entry point — a button in the Factorial UI (`fcode-ui-triggers`),
a form (`fcode-forms`), a Factorial One tool with its contract, a backend job
(`fcode-factorial-actions`). The older `form` and `uiTrigger` keys are legacy
and kept mirrored with it. Four process slugs are reserved for the app
lifecycle — `install`, `settings`, `uninstall`, `sync`. Full field reference in
`fcode-cli`.
