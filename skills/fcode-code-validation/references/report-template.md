# App validation — report template

Write the report to `APP_VALIDATION_REPORT.md` at the root of the cloned
workspace, overwriting any previous run. When reviewing a candidate tag,
also write `APP_VALIDATION_REPORT.json` next to it (see *Candidate tag: the
JSON report*).

## Authoring rules

- **Fixes are instructions for an agent.** Each fix is an imperative,
  file-scoped, self-contained instruction the developer's coding agent can
  execute without reading this skill or the catalog: name the file, the
  change, and the commands involved. Don't say "see FORM-05" — say what to
  do.
- **Cite the rule's owner** so a human reviewer can verify the rationale:
  one sentence of rule plus the owning skill (and reference file when the
  rule lives there).
- N/A categories appear in the summary with the reason — never silently
  omitted.

## Template

```markdown
# App Validation Report

| | |
|---|---|
| App | <app name from metadata or the user> |
| Workspace | `<workspace-slug>` (<dev/deploy/prod>; <fresh clone / pre-existing, in sync / diverged — reviewed local state>) |
| Candidate | `<tag>` — code, pinned process exposure and pinned workspace settings read at the tag; the rest of metadata and settings, variables and i18n read from live *(only with a candidate tag; say which pinned files were missing and read from live instead)* |
| Language | <JavaScript (Node.js v22) / Python 3.13 / mixed: …> |
| Reviewed | <YYYY-MM-DD> |
| Verdict | ❌ **Not ready for promotion** — <N> Blocker(s) *or* ✅ **Ready for promotion** |

## Summary

| Category | Blockers | Warnings | Suggestions |
|---|---|---|---|
| STRUCT — structure & platform rules | 0 | 1 | 0 |
| LANG — language rules | 0 | 0 | 0 |
| FORM — forms & lifecycle | 1 | 0 | 0 |
| I18N — internationalization | 0 | 1 | 0 |
| SEC — security & secrets | 1 | 0 | 0 |
| MAIL — email delivery | 0 | 0 | 0 |
| REUSE — base-app reuse | 0 | 0 | 1 |
| LOG — logging | 0 | 1 | 0 |
| LIFE — install/uninstall hygiene | N/A — no lifecycle | | |
| REL — release readiness | 0 | 0 | 0 |
| **Total** | **2** | **3** | **1** |

## Blockers

### [SEC-01] Hardcoded Acme API key
- **Where:** `processes/order-sync/index.js:12`,
  `modules/acme-client/acme-client.js:3`
- **Rule:** Never hardcode secrets — use team variables
  (`fcode-core-concepts` §Gotchas).
- **Fix:** Create a sensitive team variable `ACME_API_KEY`
  (`fcode variables:add --sensitive`, then set its value in the cloud), read
  it via `process.env.ACME_API_KEY` at both locations, and delete the
  literal. For local runs put the real value in `variables.local.env`, never
  in `variables.env`.

## Warnings

<same shape as Blockers>

## Suggestions

<same shape as Blockers>

## Checks passed

- STRUCT: 03, 05, 06, 07, 08 (01, 02 N/A — fresh clone)
- LANG: 01–06
- FORM: 01, 03, 04, 06–11
- I18N: 01, 03–06
- SEC: 02–09
- MAIL: 01–04
- REUSE: 01–05
- LOG: 01, 03
- LIFE: N/A — no lifecycle
- REL: 01–06

## Re-running validation

After applying fixes, run the `fcode-code-validation` skill again with
workspace `<workspace-slug>`; the verdict flips to ✅ only when zero Blockers
remain.
```

## Candidate tag: the JSON report

The platform reads this file, not the Markdown one, so it must parse as
JSON and follow this shape exactly. Write it on every candidate-tag run,
including one that fails part-way.

```json
{
  "schema_version": 1,
  "workspace": "dev-…",
  "tag": "1.2.0-rc.2.ab12cd",
  "reviewed_at": "2026-12-03T10:15:00Z",
  "status": "blocked",
  "error": null,
  "counts": { "blocker": 1, "warning": 2, "suggestion": 0 },
  "not_applicable": [
    { "category": "LIFE", "reason": "no lifecycle" },
    { "category": "STRUCT", "checks": ["STRUCT-01", "STRUCT-02"], "reason": "candidate tag" },
    { "category": "REL", "checks": ["REL-02"], "reason": "candidate tag" }
  ],
  "findings": [
    {
      "source": "validation-skill",
      "severity": "Blocker",
      "code": "SEC-01",
      "title": "Hardcoded Acme API key",
      "message": "Never hardcode secrets — use team variables (fcode-core-concepts §Gotchas).",
      "fix": "Create a sensitive team variable ACME_API_KEY and read it via process.env.ACME_API_KEY at both locations; delete the literal.",
      "location": ["processes/order-sync/index.js:12", "modules/acme-client/acme-client.js:3"],
      "read_from": "tag"
    }
  ]
}
```

- `schema_version` is `1`. It changes only when the shape changes.
- `workspace` is the `dev-` slug reviewed and `tag` the candidate's tag.
- `reviewed_at` is the UTC time the review finished, in ISO 8601.
- `status` is `blocked` when `counts.blocker` is above zero, even when the
  review then failed; otherwise `failed` when the review could not finish;
  otherwise `passed`. When the review could not finish, `error` says why in
  one sentence, and `counts` and `findings` hold what was found before the
  failure; otherwise `error` is `null`. A non-null `error` always means the
  review is incomplete, whatever the `status`.
- `counts` holds the number of findings per severity: `blocker`,
  `warning` and `suggestion`.
- `not_applicable` lists the categories, or single checks, that did not
  apply: `category` is the catalog prefix, `checks` (optional) names the
  checks when not the whole category, and `reason` says why in a few words.
- `severity` is the catalog's: `Blocker`, `Warning` or `Suggestion`.
- `source` is always `validation-skill`. `code` is the catalog id.
- `location` lists the logical paths, as in the Markdown report. Each line
  number comes from the side its file is read from: the tag's for a
  process's source, `README.md` and `parametersSchema.json`, a module's
  source and the dependency manifests; live for every other file. It may be
  empty for a workspace-wide finding.
- `read_from` is `tag`, `live`, or `mixed` when the evidence spans both
  (`checks.md` lists the checks that read live).
- `title`, `message` and `fix` are plain text: the same title, rule and fix
  as the Markdown report.
