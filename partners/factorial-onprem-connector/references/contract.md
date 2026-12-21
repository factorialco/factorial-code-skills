# Folder contract reference

The shapes a connector reads and writes, contract version `1`. The agent validates
everything it writes against these; extra keys may be added in later versions, so
ignore keys you don't know.

## manifest.json (push batches; agent-written)

| Key | Type | Meaning |
|---|---|---|
| `contract_version` | `"1"` | Version of this contract |
| `batch_id` | string (ULID) | The batch, also the folder's name |
| `direction` | `"push"` | Always `push` in `to-connector\` |
| `created_at` | RFC 3339 UTC | When the App created the batch |
| `instance_id` | string (ULID) | The agent instance the batch is for |
| `sync_run_id` | integer or null | The App's sync run, when it tracks one: useful in logs |
| `files` | array | One `{ name, size, sha256 }` per file: size in bytes, SHA-256 in lowercase hex |

Pull batches get a manifest too (`direction: "pull"`), written by the agent into
`archive\from-connector\<batch_id>\` once uploaded. Never write one yourself.

## Reply and ack

Single files with any content, possibly empty, in the format agreed with the App.

| File | Written by | Read by |
|---|---|---|
| `from-connector\<batch_id>.reply` | connector, once per push batch | the App, through the agent |
| `to-connector\<batch_id>.ack` | agent, for the App | connector |

After upload the agent keeps a copy named `reply` (or `ack`) inside the archived batch.

## error.json (in `failed\<entry>\`; agent-written)

| Key | Meaning |
|---|---|
| `batch_id` | The batch |
| `direction` | `push` or `pull` |
| `code` | `invalid_batch`, `checksum_mismatch`, `size_mismatch`, `disk_full` or `io_error` |
| `message` | What went wrong, in English, for logs |
| `failed_at` | RFC 3339 UTC |

Entries are `failed\<batch_id>\` for batches and `failed\<batch_id>.reply-<time>\` for
refused replies.

## connector.json (connector-written, optional)

```json
{ "name": "Acme payroll connector", "version": "2.3.0" }
```

`name`: 1–200 characters. `version`: 1–100 characters. Other keys are ignored.

## Names and limits

- Batch id: ULID, 26 characters of Crockford base32 (`0-9`, `A-Z` without `I L O U`),
  the first 10 encoding the creation time in milliseconds. Use a ULID library, or the
  short `new_ulid` function in the sample connector.
- File name: `^[A-Za-z0-9][A-Za-z0-9._-]{0,199}$`. Reserved in any case:
  `manifest.json`, `meta.json`, `error.json`, `reply`, `ack`. No two names in a batch
  equal ignoring case. Not ending in `.`, and not a Windows device name: the part before
  the first `.` may not be `CON`, `PRN`, `AUX`, `NUL`, `COM0`–`COM9` or `LPT0`–`LPT9`, in
  any case.
- 1 to 1000 files per batch. Empty files are allowed. Sizes by direction:
  - a push batch's file (Factorial to you): at most 2 GiB (2,147,483,648 bytes);
  - a pull batch's file and a reply (you to Factorial): at most 90 MiB (94,371,840
    bytes). The agent moves a bigger one to `failed\`.
- Anything whose name starts with `.tmp-` is in progress and ignored by every reader.

## Retention

| What | Kept |
|---|---|
| Files of closed batches in `archive\` and `failed\` | 7 days by default (0–30, the customer's setting) |
| Manifests, replies, acks, `error.json` | 90 days |
| `.ack` files in `to-connector\` | 90 days |
