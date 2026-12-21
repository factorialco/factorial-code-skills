# Sample connector (Python)

A complete connector for one Factorial on-premise agent folder, with no business logic:
start from it and put your software's import where `SampleImporter` is. Standard library
only, Python 3.9 or later. The rules it follows are in [`../../SKILL.md`](../../SKILL.md).

| It | Where |
|---|---|
| Writes `connector.json` with its name and version | `Connector.start` |
| Reads each push batch, oldest first, and closes it with exactly one reply | `Connector.handle_push` |
| Retries a batch later when the software is busy (`RetryLater`), holding back the batches after it, and replies with the error when the import fails | `Connector.handle_push`, `Connector.scan` |
| Tells your importer when an import was interrupted by a crash (`resumed`) | `Journal`, `handle_push` |
| Sends files to Factorial as a pull batch, refusing what the agent would refuse | `Connector.send` |
| Hands each ack to your importer once | `Connector.handle_ack` |
| Logs what the agent moved to `failed\` | `Connector.handle_failed` |
| Writes everything as `.tmp-<name>` and renames it with `os.replace` (`os.rename` can't replace a file on Windows), retrying while Windows holds a file | `write_atomic`, `rename` |
| Removes the `.tmp-` entries a crash left in `from-connector\` when it starts | `Connector.remove_stale_tmp` |

`SampleImporter` imports nothing: it checks each file against the manifest and replies
with one CSV line per file (`file;size;sha256;status`). Your reply's format is the one you
agree with the App.

## Run it

```powershell
# Watch the folder, scanning every 5 seconds
python connector.py --folder "C:\ProgramData\Factorial\Agent\folders\default" --state C:\AcmeConnector\state run

# Send two files to Factorial as one pull batch (prints its batch id)
python connector.py --folder "C:\ProgramData\Factorial\Agent\folders\default" --state C:\AcmeConnector\state send results.csv payslips.zip
```

`--state` (required, an absolute path) is where the connector records what it handled.
Keep it outside the agent folder, on a disk that survives restarts, and use one per agent
folder. A Windows service starts in `C:\Windows\System32`, so a relative path would land
there.

A batch whose import raises `RetryLater`, or whose manifest can't be read or reply can't be
written yet (an antivirus holding the file), holds back the batches after it, so a later batch
is never applied before an earlier one. Only a manifest that doesn't parse is skipped. If the software stays unavailable, reply with
`failure_reply` to close the batch and let the others through.

Paths are long on Windows: the default folder, `to-connector\<batch id>\` and a 200-character
file name go past the classic 260-character limit. Enable long paths on the machine
(`LongPathsEnabled`, which Python 3.6+ honours), or agree shorter file names with the App.

On the customer's machine, run it as the **connector account** the agent was installed
with (`CONNECTOR_ACCOUNT`): only that account, the agent and administrators can open the
folder. A Windows service wrapper or a scheduled task that starts "at startup" both work.

## Test it

```bash
python -m unittest -v
```

They also run on Windows and with Python 3.9 in CI, and a few simulate Windows'
`os.rename` (which refuses to replace a file) on any OS.

The tests play the agent's part in a temporary folder (`FakeAgent`): they create push
batches, acks and `failed\` entries the way the agent does, so no agent is needed. Add
tests for your importer the same way, including the crash cases: an import interrupted
before its reply, and the same batch seen twice.
