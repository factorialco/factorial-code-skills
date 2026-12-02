---
name: fcode-onprem-agent
description: Build a Factorial Code App that exchanges files with software installed on the customer's own machines (an on-premise payroll or accounting package) through the on-premise agent — pushing files, handling replies, pull batches and status in the `onprem-agent-events` process, acking, legal-entity scopes, and putting the agent install step in the App's own flow, with the SDK's `onPremAgent` (JavaScript) / `onprem_agent` (Python). Use when an App must reach a system with no API that reads and writes files on a customer machine.
license: MIT
metadata:
  category: factorial-code
---

# Factorial Code — On-premise agent

The **on-premise agent** connects an App to software that runs on the customer's
own machine and only reads and writes files in a folder: a payroll or
accounting package on an office server, usually with a small **connector**
next to it, written by the software's partner, that turns its files into the
software's imports and exports.

The customer installs the agent (a signed Windows service with a tray icon) on
that machine. It connects **out** to Factorial over HTTPS 443 (through the
customer's proxy), and moves files between the App and its folder. Three
parties, three responsibilities:

| Who | Owns |
|---|---|
| **The App** (your processes) | What to send and when, the file formats, what to do with replies and incoming files |
| **The agent** | Moving bytes to and from the folder, safely: atomic writes, retention, retries, updates. It never reads file contents |
| **The connector** (partner, on the machine) | Reading what the App sent into the software, writing replies and files back |

File formats belong to the App and the connector. The agent and the gateway
check only names, sizes, counts and SHA-256: never add format logic expecting
them to validate content.

## Prerequisites

- The App must use the on-premise agent. Pick "Uses the on-premise agent" in
  the App type step when creating the App in the dashboard; it is independent
  of the integrations framework. To move an existing App onto it, ask your
  Factorial contact (dashboard App settings). It cannot be enabled from the
  workspace, and it cannot be turned off.
- Once on, the App's workspaces inherit the base of its language,
  **`base-onprem-agent-js`** or **`base-onprem-agent-py`**. It provides the
  **On-premise agent** App tool (install / revoke agents) and the install-flow
  steps below.
- The SDK finds the gateway by itself: in a process of an installation, it asks
  Factorial Code for the gateway's address and a short-lived token
  (`fcode.onPremAgentAccess()`, renewed as needed). There is nothing to
  configure and no variable to read. A `dev-` workspace has no installation, so
  it has no gateway: code calling the SDK there gets a config error
  (`FcodeOnPremAgentConfigError`) — handle it where a page should still render
  (see the base's `agentStepsToSkip`).

## The SDK

```js
const { onPremAgent } = require("@factorialco/fcode-sdk"); // ready-made; gets gateway access by itself
// or: const { FcodeOnPremAgent } = require("@factorialco/fcode-sdk"); new FcodeOnPremAgent({ ... })
```

```python
from fcode_sdk.onprem_agent import onprem_agent  # or FcodeOnPremAgent
```

| Call (JS / Python) | What it does |
|---|---|
| `push({ files, scope?, instanceId?, syncRunId?, idempotencyKey? })` / `push(...)` | Creates a push batch, streams each file (string, bytes, Blob, stream), commits. Returns `{ batchId, files }` once the gateway stored it — **not** once delivered; delivery continues while the agent is offline. |
| `readReply(batchId)` / `openReply(batchId)` | The connector's reply to a push batch (whole / stream). |
| `openFile(batchId, name)` / `readFile(...)` | A pull batch's file. Prefer the stream: files go up to 2 GiB. |
| `ack(batchId, content?)` | Acks a pull batch once (any content, possibly empty). Same content again is fine; different content is a conflict. |
| `status()` | `{ instances: [...] }`: status, scope, version, last heartbeat and sync, pending batches, connector. |
| `createEnrolmentToken({ createdByEmail, scope? })` | Single-use token (24 h) plus `installerUrl` and `itChecklistUrl`. The email becomes the install owner who gets alert emails. |
| `revokeInstance(instanceId)` | Stops an agent for good; it needs a new token to come back. |
| `onReply` / `onBatch` / `onStatus`, `handleEvent(parameters)` | Event handling, below. |

Python mirrors every call in snake_case (`read_reply`, `open_file`,
`create_enrolment_token`, `handle_event`, `on_batch`, …).

Compression is the SDK's business: uploads go gzipped, downloads come back as
the original bytes. Sizes and SHA-256 are always of the original bytes.

Limits per batch: 1 to 1000 files, 2 GiB each. Names are plain file names;
`manifest.json`, `meta.json`, `error.json`, `reply` and `ack` are reserved, and
two names differing only in case are refused (Windows folders).

## Receiving events: `onprem-agent-events`

Every installation workspace needs a process with the reserved slug
**`onprem-agent-events`**. Factorial runs it once per event, with the event as
its parameters. The gateway never calls the App directly: it posts the event to
Factorial, which invokes the process as a **backend** Factorial Action, as a
system actor. So the process is exposed to backend calls, waits for the result,
and has **no webhook**:

```json
// processes/onprem-agent-events/metadata.json (only the relevant keys)
{
  "webhook": { "enabled": false },
  "factorial": { "enabled": true, "awaitResult": true, "backend": { "enabled": true } }
}
```

(The `factorial` block itself is owned by `fcode-factorial-actions`.)

```js
// processes/onprem-agent-events/index.js
const { onPremAgent } = require("@factorialco/fcode-sdk");

onPremAgent.onReply(async ({ batchId, reply, scope }) => {
  const text = (await onPremAgent.readReply(batchId)).toString("utf8");
  // record the outcome of what you pushed
});

onPremAgent.onBatch(async ({ batchId, files, scope, instanceId }) => {
  for (const file of files) {
    const stream = await onPremAgent.openFile(batchId, file.name); // never whole in memory
    // import it
  }
  return "ok"; // returned content (or "") is sent as the batch's ack
});

onPremAgent.onStatus(async ({ instanceId, status }) => {
  // online / offline / paused / revoked transitions
});

async function main() {
  return onPremAgent.handleEvent(fcode.context.parameters);
}
module.exports = { main };
```

| Event | `data` (camelCase in the SDK) |
|---|---|
| `agent.reply` | `{ batchId, instanceId, scope, reply: { size, sha256 } }` — the connector replied to a push batch, now closed |
| `agent.batch` | `{ batchId, instanceId, scope, files: [{ name, size, sha256 }] }` — a pull batch from the machine |
| `agent.status` | `{ instanceId, status }` |

Rules:

- **At least once.** An event can arrive again (after a timeout, a restart).
  Make handlers idempotent: key what you record by `event.id` (second handler
  argument) or `batchId`.
- **A thrown error is retried** (10 s doubling to 1 h, for 48 h), and so is a
  run that exceeds the synchronous budget (about 50 s). Keep handlers short:
  import what fits, and hand long work to another process or a scheduled run.
  A pull batch counts as delivered only when its event succeeded.
- Events carry only metadata. Read contents through the SDK, as streams.
- Unknown event types return `{ handled: false }`: don't throw on them.

## Scopes: one agent per legal entity

When each legal entity keeps its own on-premise dataset (one Sage company per
Société, say), give each agent a **scope**: create its token with
`createEnrolmentToken({ createdByEmail, scope: { id, label } })` and push with
`push({ scope: id, files })`, so a folder only ever receives one entity's files.
Replies and pull batches carry the scope, so the App knows the entity without a
lookup. Without scopes, an installation has one agent (or several identical
ones) serving the whole company.

## Installing the agent from the App

The inherited **On-premise agent** App tool always lets an admin install
another agent or revoke one. To make it part of installing the App, put the
base's two pages in the App's `install` flow, after a first `fields` step and
before the App's own settings, and skip them once an agent exists:

```json
"ui:steps": { "steps": [
  { "title": "Welcome", "fields": ["intro"] },
  { "title": "On-premise agent", "process": "onprem-agent-setup" },
  { "title": "Install the agent", "process": "onprem-agent-instructions" },
  { "title": "Settings", "process": "settings" }
] }
```

```js
// processes/install/index.js
async function main() {
  const { agentStepsToSkip } = fcode.import("onprem-agent-setup");
  return { skipSteps: await agentStepsToSkip() };
}
```

The base module also exports `agentConnectionMessage()` (markdown saying
whether the agent is connected, for the message that ends the flow). An App
with scopes creates its scoped tokens in its own setup step instead.

## Gotchas

- `push` returning is not delivery: track the reply (`onReply`), and show the
  customer `status()` (pending batches, last sync) rather than assuming.
- Don't poll `status()` in a loop to wait for a reply: `onReply` is the signal.
- Never put file contents in logs, variables or the datastore just to pass
  them between processes: keep the `batchId` and read again (files are kept 7
  days after the batch ends; then they answer 410).
- The agent's own settings (folder, proxy, connector account) are the
  customer's IT business, set on the machine. The App never configures them.
