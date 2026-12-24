# Contributing

## Content ownership

Every concept has exactly **one owning skill** that holds its full explanation.
Any other skill that needs the concept gets at most a one-line gotcha plus a
pointer to the owner (`see fcode-<owner>`). When documenting a new platform
feature, write it up once in the owner and add pointers elsewhere — do not
repeat the explanation across skills.

| Concept | Owner |
|---|---|
| Platform model: processes, modules, execution context, variables, the inheritance model (processes, modules, variables, locales, dependencies), datastore vs storage, company scopes and common apps, versioning & alias model, plans & limits | `fcode-core-concepts` |
| Platform journey & support: access requests, development teams, app creation, OAuth app setup, demo companies, Dev/production marketplace experience, installations, the workspace-kinds map (`dev-` / `prod-` / `deploy-` / `base-app`), release & promotion flow, publication (DatoCMS, private apps), escalation channels, support-agent behavior | `fcode-ama` |
| CLI commands and flow, `metadata.json` / `settings.json` field reference, webhook auth mechanics, the three variables files, `variables.meta.json`, inherited resources on disk, the `FACTORIAL_TOKEN` OAuth procedure, `version_tag` on URLs | `fcode-cli` |
| Language usage: runtime helpers, code snippets, logging, dependencies, return values | `fcode-javascript` / `fcode-python` |
| `parametersSchema.json` field types, widgets, validation | `fcode-json-schema` |
| Forms inside Factorial, public-form consequences, pre-render / pre-fill contract, multi-step, the install and shared settings of an app that requires another | `fcode-forms` |
| Factorial Actions: the `factorial` block field by field (master switch, `awaitResult`, `requiredPolicies`, entry-point sub-blocks), the Factorial One `agentTool` contract and how to write it, reserved lifecycle slugs and `lifecycleRole`, the legacy `form` / `uiTrigger` mirror rules, what is live per phase | `fcode-factorial-actions` |
| UI trigger buttons inside Factorial: location contract, what the process receives, the `{ data }` / `{ errors }` envelope, form-backed triggers, icon allowlist | `fcode-ui-triggers` |
| Locales & translations: locale files and inheritance, the `fcode.i18n` helper, form-schema i18n tokens, execution-locale selection, locale versioning, translating the copy a release changes, `i18n:*` and `app:i18n:*` commands | `fcode-i18n` |
| Agent working method, MCP tools | `fcode-agent` |
| Pre-production app validation: the check catalog and its severities (Blocker/Warning/Suggestion), the `APP_VALIDATION_REPORT.md` and `.json` formats, the read-only review procedure (live or at a candidate tag) and verdict rules — each checked *rule* stays with its owning skill | `fcode-code-validation` |
| Releasing an app to production, or a global workspace (a shared base): `fcode releases:request` / `view` / `discard` / `list`, candidates and promotion, the validation gate and the confirmation rules; required apps and the `unlisted` state | `fcode-release` |
| The on-premise agent: what the App, the agent and the connector each own, the SDK's `onPremAgent` / `onprem_agent` calls, the `onprem-agent-events` process and its event contract, scopes, the agent install steps of `base-onprem-agent-js` and `base-onprem-agent-py` | `fcode-onprem-agent` |
| The connector side of the on-premise agent: the folder contract as a partner connector sees it (atomic writes, push batches and replies, pull batches and acks, `failed\`), running it on the customer's machine, the sample connector | `factorial-onprem-connector` (in `partners/`) |
| Worked, adaptable examples (code, not rules — rules live with their owner) | `fcode-examples` |
| Using the Factorial API SDKs: endpoints and their scopes, list calls and pagination, typed webhook payloads | `factorial-api-sdks`, a skill in [factorialco/factorial-api-sdks](https://github.com/factorialco/factorial-api-sdks) that the CLI installs with these — here, a short gotcha plus a pointer to it |
| Analysing a third-party specification against the integrations framework: domain classification, per-capability endpoint matching by direction, field and value mapping, the fully / partially / not-supported rubric, the integration mapping document format | `integration-capability-analysis` |

`integration-capability-analysis` covers Factorial's integrations framework — the
payroll and finance connectors — rather than the Factorial Code platform, which
is why it carries no `fcode-` prefix. The framework's capabilities, their
directions and their Factorial endpoints are defined in the API reference
([payroll](https://apidoc.factorialhr.com/v2026-10-01/docs/payroll-integrations), [finance](https://apidoc.factorialhr.com/v2026-10-01/docs/finance-integrations)); the skill reads those pages at run
time and must not keep its own copy of the capability list.

One home per rule applies **within** a file too:

- **No "Edge cases" section that restates a Gotcha or a Procedure step.** If a
  case is worth an edge-case entry, it either belongs in the Gotchas or is
  already covered — don't say it twice in the same file.
- **No "Where did X go?" migration notes.** When the product moves or renames
  something, edit the prose to describe the current state; the move itself
  belongs in the commit message, not the skill.

## Partner skills

`partners/` holds skills for partners who build software around Factorial rather than
Apps on Factorial Code, such as `factorial-onprem-connector`. The `fcode` CLI installs
only `skills/`, so keep anything an App builder needs there, and anything only a partner
needs here. Partner skills don't assume the reader knows Factorial Code: no `fcode-`
prefix, and no pointers into `skills/`. Their bundled code keeps its own tests, which CI
runs.

## The JavaScript / Python twins

`fcode-javascript` and `fcode-python` are deliberate mirrors: the same
sections, the same semantics, language-specific idiom. **Every semantic change
must land in both files.** CI fails when their section headings diverge.

## Validation

CI validates every skill with
[`skills-ref`](https://github.com/agentskills/agentskills/tree/main/skills-ref)
on each pull request. Run it locally with:

```bash
for dir in skills/*/ partners/*/; do npx skills-ref validate "$dir"; done
```

## Frontmatter descriptions

The `description` field is the routing surface agents use to pick a skill.
Keep it to what the skill covers plus when to use it — a couple of sentences
with the trigger words that matter, not an exhaustive feature list. Don't
append keywords to it with every feature PR.
