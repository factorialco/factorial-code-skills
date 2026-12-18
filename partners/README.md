# Partner skills

Skills for partners who build software **around** Factorial, rather than Apps on the
Factorial Code platform. The `fcode` CLI never installs them (it installs only `skills/`);
install the one you need directly.

| Skill | What it covers |
|-------|----------------|
| [`factorial-onprem-connector`](factorial-onprem-connector) | Writing the connector next to an on-premise payroll or accounting package that exchanges files with a Factorial App through the Factorial on-premise agent's folder: reading push batches, writing replies, sending pull batches, reading acks. Includes a sample connector in Python with tests. |

## Install

Using [`skills`](https://github.com/vercel-labs/skills):

```bash
npx skills add https://github.com/factorialco/factorial-code-skills/tree/main/partners/factorial-onprem-connector
```

Or copy the skill's folder into your agent's skills directory (for Claude Code,
`.claude/skills/`).
