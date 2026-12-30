# Factorial Code skills

Official [Agent Skills](https://agentskills.io/) for building on the
[Factorial Code](https://code.factorialhr.com) platform. These skills are the
canonical home of the Factorial Code AI rules — install them into any
skills-compatible coding agent (Claude Code, Codex, Cursor, …) so it knows how
to write processes and modules, use the CLI, author input-parameter schemas,
and build forms.

## Install

Using [`skills`](https://github.com/vercel-labs/skills):

```bash
# Install all skills
npx skills add factorialco/factorial-code-skills

# Install a specific skill
npx skills add factorialco/factorial-code-skills --skill fcode-javascript
```

## Skills

| Skill | What it covers |
|-------|----------------|
| [`fcode-ama`](skills/fcode-ama) | The platform user journey and support: access requests, teams, app creation, OAuth setup, demo companies, the Test marketplace, releases, publication, escalation paths. |
| [`fcode-core-concepts`](skills/fcode-core-concepts) | Platform architecture: processes, modules, execution context, variables, datastore, shared company data, storage, plans & limits, workspace layout. Start here. |
| [`fcode-javascript`](skills/fcode-javascript) | Writing JavaScript (Node.js v22) processes and modules. |
| [`fcode-python`](skills/fcode-python) | Writing Python 3.13 processes and modules. |
| [`fcode-json-schema`](skills/fcode-json-schema) | Authoring `parametersSchema.json` input-parameter schemas. |
| [`fcode-agent`](skills/fcode-agent) | The iterative, confirmation-driven workflow for building on Factorial Code end to end. |
| [`fcode-cli`](skills/fcode-cli) | Using the `fcode` CLI for local development and cloud sync. |
| [`fcode-forms`](skills/fcode-forms) | A process's input-parameter form, shown inside Factorial. |
| [`fcode-factorial-actions`](skills/fcode-factorial-actions) | Exposing a process to Factorial as a Factorial Action: the `factorial` metadata block, the Factorial One tool contract, reserved lifecycle slugs, the legacy `form` / `uiTrigger` mirror. |
| [`fcode-ui-triggers`](skills/fcode-ui-triggers) | Surfacing an app process as a button inside the Factorial UI: `factorial.uiTrigger` settings, the result envelope, form-backed triggers. |
| [`fcode-i18n`](skills/fcode-i18n) | Workspace locales and translations: locale files, the `fcode.i18n` helper, translated form schemas, and the `i18n:*` CLI commands. |
| [`fcode-code-validation`](skills/fcode-code-validation) | Pre-production review of an app: clone the workspace read-only, run the static check catalog, and write `APP_VALIDATION_REPORT.md` with a ✅/❌ release verdict. |
| [`fcode-release`](skills/fcode-release) | Release an app to production with `fcode releases:request`, which tags a candidate of its `dev-` workspace for review; a second person promotes a candidate into `prod-`. Gated by validation and explicit confirmation. Also covers releasing a global workspace such as `base-app-js`. |
| [`fcode-onprem-agent`](skills/fcode-onprem-agent) | Exchanging files with software on the customer's own machines through the on-premise agent: pushing files, handling replies and incoming files in `onprem-agent-events`, scopes, and the agent install step. |
| [`fcode-examples`](skills/fcode-examples) | Reference implementations: a marketplace payroll integration, an inbound import tracked as a sync run, a custom app with install/uninstall lifecycle, two apps sharing company data, and utility processes. |

### Integrations framework

Skills for Factorial's integrations framework — the payroll and finance
connectors — rather than the Factorial Code platform. The framework itself is
documented in the API reference: [payroll integrations](https://apidoc.factorialhr.com/v2026-10-01/docs/payroll-integrations) and
[finance integrations](https://apidoc.factorialhr.com/v2026-10-01/docs/finance-integrations).

| Skill | What it covers |
|-------|----------------|
| [`integration-capability-analysis`](skills/integration-capability-analysis) | Analysing a third-party API or file specification against the framework's capabilities, producing an integration mapping document: per capability, the verdict, the vendor endpoints to use, and the field-by-field mapping between the two APIs. |

### Partner skills

Skills for partners building software around Factorial, not Apps on Factorial Code. They
live in [`partners/`](partners), and the `fcode` CLI doesn't install them.

| Skill | What it covers |
|-------|----------------|
| [`factorial-onprem-connector`](partners/factorial-onprem-connector) | Writing the connector next to an on-premise package that exchanges files with a Factorial App through the on-premise agent's folder, with a sample connector in Python. |

```bash
npx skills add https://github.com/factorialco/factorial-code-skills/tree/main/partners/factorial-onprem-connector
```

## Format

Each skill is a directory under `skills/` containing a `SKILL.md`
([Agent Skills spec](https://agentskills.io/specification)) plus any bundled
`references/` and `assets/`. Validate with
[`skills-ref`](https://github.com/agentskills/agentskills/tree/main/skills-ref):

```bash
npx skills-ref validate skills/fcode-javascript
```

CI validates every skill on each pull request. Content-ownership rules for
contributors are in [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
