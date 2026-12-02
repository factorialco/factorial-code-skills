# Sample connector (Python)

A complete connector for one Factorial on-premise agent folder, with no business logic:
start from it and put your software's import where `SampleImporter` is. Standard library
only, Python 3.9 or later. The rules it follows are in [`../../SKILL.md`](../../SKILL.md).

| It | Where |
|---|---|
| Writes `connector.json` with its name and version | `Connector.start` |
| Reads each push batch, oldest first, and closes it with exactly one reply | `Connector.handle_push` |
| Retries a batch later when the software is busy (`RetryLater`), and replies with the error when the import fails | `Connector.handle_push` |
| Tells your importer when an import was interrupted by a crash (`resumed`) | `Journal`, `handle_push` |
| Sends files to Factorial as a pull batch, refusing what the agent would refuse | `Connector.send` |
| Hands each ack to your importer once | `Connector.handle_ack` |
| Logs what the agent moved to `failed\` | `Connector.handle_failed` |
| Writes everything as `.tmp-<name>` and renames it, retrying while Windows holds a file | `write_atomic`, `rename` |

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

`--state` is where the connector records what it handled. Keep it outside the agent
folder, on a disk that survives restarts, and use one per agent folder.

On the customer's machine, run it as the **connector account** the agent was installed
with (`CONNECTOR_ACCOUNT`): only that account, the agent and administrators can open the
folder. A Windows service wrapper or a scheduled task that starts "at startup" both work.

## Test it

```bash
python -m unittest -v
```

The tests play the agent's part in a temporary folder (`FakeAgent`): they create push
batches, acks and `failed\` entries the way the agent does, so no agent is needed. Add
tests for your importer the same way, including the crash cases: an import interrupted
before its reply, and the same batch seen twice.
