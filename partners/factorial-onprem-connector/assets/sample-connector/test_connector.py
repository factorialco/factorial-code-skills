"""Tests for the sample connector. They play the agent's part in a temporary folder, so they
need no agent: ``python -m unittest`` in this directory."""

from __future__ import annotations

import contextlib
import hashlib
import json
import logging
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import connector
from connector import (
    ULID,
    Connector,
    Importer,
    PushBatch,
    RetryLater,
    SampleImporter,
    main,
    new_ulid,
)


@contextlib.contextmanager
def windows_rename():
    """``os.rename`` as on Windows, where it refuses to replace an existing target, so tests on
    any OS catch code that relies on rename overwriting."""
    real_rename = os.rename

    def rename(src, dst):
        if os.path.exists(dst):
            raise FileExistsError(
                f"[WinError 183] Cannot create a file when that file already exists: {dst!r}"
            )
        real_rename(src, dst)

    with mock.patch.object(connector.os, "rename", rename):
        yield


class FakeAgent:
    """Writes the agent's side of the folder: push batches, acks and failed entries."""

    def __init__(self, folder: Path):
        self.folder = folder
        for sub in (
            "to-connector",
            "from-connector",
            "failed",
            "archive/to-connector",
            "archive/from-connector",
        ):
            (folder / sub).mkdir(parents=True)

    def push(self, files: dict[str, bytes], batch_id: str | None = None) -> str:
        batch_id = batch_id or new_ulid()
        tmp = self.folder / "to-connector" / f".tmp-{batch_id}"
        tmp.mkdir()
        entries = []
        for name, data in files.items():
            (tmp / name).write_bytes(data)
            entries.append(
                {"name": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            )
        manifest = {
            "contract_version": "1",
            "batch_id": batch_id,
            "direction": "push",
            "created_at": "2026-12-01T09:00:00Z",
            "files": entries,
        }
        (tmp / "manifest.json").write_text(json.dumps(manifest))
        tmp.rename(self.folder / "to-connector" / batch_id)
        return batch_id

    def upload_reply(self, batch_id: str) -> bytes:
        """What the agent does with a reply: uploads it and removes it from from-connector."""
        reply = self.folder / "from-connector" / f"{batch_id}.reply"
        content = reply.read_bytes()
        reply.unlink()
        return content

    def ack(self, batch_id: str, content: bytes) -> None:
        (self.folder / "to-connector" / f"{batch_id}.ack").write_bytes(content)

    def fail(self, name: str, code: str) -> None:
        (self.folder / "failed" / name).mkdir()
        error = {
            "batch_id": name[:26],
            "direction": "pull",
            "code": code,
            "message": "bad",
            "failed_at": "2026-12-01T09:05:00Z",
        }
        (self.folder / "failed" / name / "error.json").write_text(json.dumps(error))


class RecordingImporter(SampleImporter):
    def __init__(self):
        self.imported: list[tuple[str, bool]] = []
        self.acks: list[tuple[str, bytes]] = []
        self.fail_with: Exception | None = None
        self.fail_for: dict[str, Exception] = {}

    def import_batch(self, batch: PushBatch, resumed: bool) -> bytes:
        self.imported.append((batch.batch_id, resumed))
        error = self.fail_for.get(batch.batch_id, self.fail_with)
        if error is not None:
            raise error
        return super().import_batch(batch, resumed)

    def on_ack(self, batch_id: str, content: bytes) -> None:
        self.acks.append((batch_id, content))


class ConnectorTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.agent = FakeAgent(root / "folder")
        self.importer = RecordingImporter()
        self.connector = Connector(root / "folder", root / "state", self.importer)
        self.logs: list[str] = []
        handler = logging.Handler()
        handler.emit = lambda record: self.logs.append(record.getMessage())
        logger = logging.getLogger("connector")
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
        self.addCleanup(logger.removeHandler, handler)

    def from_connector(self) -> list[str]:
        return sorted(p.name for p in (self.agent.folder / "from-connector").iterdir())

    def test_start_names_the_connector(self):
        self.connector.start()
        info = json.loads((self.agent.folder / "connector.json").read_text())
        self.assertEqual(info, {"name": "Sample connector", "version": "1.0.0"})
        self.assertFalse(list(self.agent.folder.glob(".tmp-*")))

    def test_restarts_on_windows_rewriting_connector_json(self):
        with windows_rename():
            self.connector.start()
            self.connector.start()
        info = json.loads((self.agent.folder / "connector.json").read_text())
        self.assertEqual(info, {"name": "Sample connector", "version": "1.0.0"})
        self.assertFalse(list(self.agent.folder.glob(".tmp-*")))

    def test_a_crashed_import_is_resumed_on_windows(self):
        batch_id = self.agent.push({"a.csv": b"1"})
        self.connector.journal.mark("started", batch_id)
        with windows_rename():
            self.connector.scan()
        self.assertEqual(self.importer.imported, [(batch_id, True)])
        self.assertEqual(self.from_connector(), [f"{batch_id}.reply"])
        self.assertNotIn(f"could not handle push batch {batch_id}", self.logs)

    def test_a_batch_retried_later_is_imported_on_windows(self):
        batch_id = self.agent.push({"a.csv": b"1"})
        self.importer.fail_with = RetryLater("the payroll database is locked")
        with windows_rename():
            self.connector.scan()
            self.importer.fail_with = None
            self.connector.scan()
        self.assertEqual(self.from_connector(), [f"{batch_id}.reply"])
        self.assertEqual(self.importer.imported, [(batch_id, False), (batch_id, False)])

    def test_a_reply_waiting_for_upload_is_seen_again_without_errors_on_windows(self):
        batch_id = self.agent.push({"a.csv": b"1"})
        with windows_rename():
            self.connector.scan()
            self.connector.scan()
        self.assertEqual(self.importer.imported, [(batch_id, False)])
        self.assertFalse([r for r in self.logs if r.startswith("could not handle")])

    def test_a_failed_import_is_replied_once_on_windows(self):
        batch_id = self.agent.push({"a.csv": b"1"})
        self.importer.fail_with = ValueError("employee 7 unknown")
        with windows_rename():
            self.connector.scan()
            self.connector.scan()
        self.assertEqual(self.importer.imported, [(batch_id, False)])
        self.assertEqual(self.from_connector(), [f"{batch_id}.reply"])

    def test_replies_to_a_push_batch(self):
        batch_id = self.agent.push({"payroll.csv": b"a;b\r\n", "payslips.zip": b"\x00\x01"})
        self.connector.scan()
        self.assertEqual(self.from_connector(), [f"{batch_id}.reply"])
        reply = self.agent.upload_reply(batch_id).decode()
        self.assertIn("payroll.csv;5;", reply)
        self.assertIn("payslips.zip;2;", reply)
        self.assertNotIn("differs", reply)

    def test_reply_says_when_a_file_differs_from_the_manifest(self):
        batch_id = self.agent.push({"a.csv": b"right"})
        (self.agent.folder / "to-connector" / batch_id / "a.csv").write_bytes(b"wrong")
        self.connector.scan()
        reply = self.agent.upload_reply(batch_id).decode()
        self.assertIn("a.csv;5;", reply)
        self.assertTrue(reply.rstrip().endswith(";differs"))

    def test_the_reply_appears_only_once_complete(self):
        batch_id = self.agent.push({"a.csv": b"1"})
        reply = self.agent.folder / "from-connector" / f"{batch_id}.reply"
        renames = []
        real_rename = connector.rename

        def rename(src, dst, attempts=10):
            if dst == reply:
                renames.append((src.name, reply.exists(), src.read_bytes()))
            real_rename(src, dst, attempts)

        with mock.patch.object(connector, "rename", rename):
            self.connector.scan()
        self.assertEqual(len(renames), 1)
        tmp_name, existed, content = renames[0]
        self.assertEqual(tmp_name, f".tmp-{batch_id}.reply")
        self.assertFalse(existed)
        self.assertEqual(content, reply.read_bytes())

    def test_ignores_batches_still_being_written(self):
        (self.agent.folder / "to-connector" / f".tmp-{new_ulid()}").mkdir()
        (self.agent.folder / "to-connector" / "not-a-batch").mkdir()
        self.connector.scan()
        self.assertEqual(self.importer.imported, [])

    def test_imports_oldest_batch_first(self):
        ids = [f"01KA000000000000000000000{n}" for n in (2, 3, 1)]
        for batch_id in ids:
            self.agent.push({"a.csv": b"1"}, batch_id=batch_id)
        self.connector.scan()
        self.assertEqual([b for b, _ in self.importer.imported], sorted(ids))

    def test_replies_once_while_the_batch_waits_to_be_archived(self):
        batch_id = self.agent.push({"a.csv": b"1"})
        self.connector.scan()
        self.agent.upload_reply(batch_id)
        self.connector.scan()
        self.assertEqual(self.from_connector(), [])
        self.assertEqual(len(self.importer.imported), 1)

    def test_an_existing_reply_is_not_imported_again(self):
        batch_id = self.agent.push({"a.csv": b"1"})
        (self.agent.folder / "from-connector" / f"{batch_id}.reply").write_bytes(b"done")
        self.connector.scan()
        self.assertEqual(self.importer.imported, [])

    def test_a_crashed_import_is_resumed(self):
        batch_id = self.agent.push({"a.csv": b"1"})
        self.connector.journal.mark("started", batch_id)
        self.connector.scan()
        self.assertEqual(self.importer.imported, [(batch_id, True)])

    def test_a_batch_retried_later_holds_back_the_later_ones(self):
        first, second = "01KA0000000000000000000001", "01KA0000000000000000000002"
        for batch_id in (first, second):
            self.agent.push({"a.csv": b"1"}, batch_id=batch_id)
        self.importer.fail_for[first] = RetryLater("the payroll database is locked")
        self.connector.scan()
        self.assertEqual(self.importer.imported, [(first, False)])
        self.assertEqual(self.from_connector(), [])
        del self.importer.fail_for[first]
        self.connector.scan()
        self.assertEqual([b for b, _ in self.importer.imported], [first, first, second])
        self.assertEqual(self.from_connector(), [f"{first}.reply", f"{second}.reply"])

    def test_scans_before_the_agent_created_its_folders(self):
        for sub in ("to-connector", "failed", "from-connector"):
            (self.agent.folder / sub).rmdir()
        self.connector.scan()
        self.connector.start()
        self.assertEqual(self.importer.imported, [])

    def test_a_manifest_naming_a_path_gets_a_failure_reply(self):
        batch_id = self.agent.push({"a.csv": b"1"})
        manifest_path = self.agent.folder / "to-connector" / batch_id / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["files"][0]["name"] = "../../connector.json"
        manifest_path.write_text(json.dumps(manifest))
        self.connector.scan()
        reply = self.agent.upload_reply(batch_id).decode()
        self.assertTrue(reply.startswith("error;ValueError:"), reply)
        self.assertIn("not a plain file name", reply)

    def test_start_removes_what_a_crash_left_half_written(self):
        from_connector = self.agent.folder / "from-connector"
        old_batch, old_reply = (
            from_connector / f".tmp-{new_ulid()}",
            from_connector / ".tmp-x.reply",
        )
        old_batch.mkdir()
        (old_batch / "a.csv").write_bytes(b"1")
        old_reply.write_bytes(b"half")
        fresh = from_connector / f".tmp-{new_ulid()}"
        fresh.mkdir()
        hours_ago = time.time() - 2 * connector.STALE_TMP_SECONDS
        for path in (old_batch, old_reply):
            os.utime(path, (hours_ago, hours_ago))
        self.connector.start()
        self.assertEqual(self.from_connector(), [fresh.name])

    def test_retry_later_writes_no_reply_and_retries(self):
        batch_id = self.agent.push({"a.csv": b"1"})
        self.importer.fail_with = RetryLater("the payroll database is locked")
        self.connector.scan()
        self.assertEqual(self.from_connector(), [])
        self.importer.fail_with = None
        self.connector.scan()
        self.assertEqual(self.from_connector(), [f"{batch_id}.reply"])

    def test_a_failed_import_is_reported_in_the_reply(self):
        batch_id = self.agent.push({"a.csv": b"1"})
        self.importer.fail_with = ValueError("employee 7 unknown")
        self.connector.scan()
        self.assertEqual(
            self.agent.upload_reply(batch_id), b"error;ValueError: employee 7 unknown\n"
        )

    def test_a_reply_over_the_upload_limit_is_replaced_with_a_failure_reply(self):
        batch_id = self.agent.push({"a.csv": b"1"})
        with mock.patch.object(connector, "MAX_UPLOAD_SIZE", 10):
            self.connector.scan()
        self.assertRegex(
            self.agent.upload_reply(batch_id).decode(),
            r"^error;ValueError: the reply was \d+ bytes, over the 90 MiB limit\n$",
        )

    def test_a_reply_that_cannot_be_written_holds_back_the_later_ones(self):
        first, second = "01KA0000000000000000000001", "01KA0000000000000000000002"
        for batch_id in (first, second):
            self.agent.push({"a.csv": b"1"}, batch_id=batch_id)
        real_write = connector.write_atomic

        def locked(directory, name, data):
            if name == first + connector.REPLY_SUFFIX:
                raise PermissionError("[WinError 32] the file is used by another process")
            return real_write(directory, name, data)

        with mock.patch.object(connector, "write_atomic", locked):
            self.connector.scan()
        self.assertEqual(self.importer.imported, [(first, False)])
        self.assertEqual(self.from_connector(), [])
        self.connector.scan()
        self.assertEqual(self.importer.imported, [(first, False), (first, True), (second, False)])

    def test_a_manifest_that_cannot_be_read_holds_back_the_later_ones(self):
        first, second = "01KA0000000000000000000001", "01KA0000000000000000000002"
        for batch_id in (first, second):
            self.agent.push({"a.csv": b"1"}, batch_id=batch_id)
        real_read = Path.read_text

        def locked(path, *args, **kwargs):
            if path.name == "manifest.json" and path.parent.name == first:
                raise PermissionError("[WinError 32] the file is used by another process")
            return real_read(path, *args, **kwargs)

        with mock.patch.object(Path, "read_text", locked):
            self.connector.scan()
        self.assertEqual(self.importer.imported, [])
        self.connector.scan()
        self.assertEqual([b for b, _ in self.importer.imported], [first, second])

    def test_one_bad_batch_does_not_stop_the_others(self):
        broken = self.agent.push({"a.csv": b"1"})
        (self.agent.folder / "to-connector" / broken / "manifest.json").write_text("{")
        good = self.agent.push({"b.csv": b"2"})
        self.connector.scan()
        self.assertEqual(self.from_connector(), [f"{good}.reply"])

    def test_hands_each_ack_over_once(self):
        batch_id = new_ulid()
        self.agent.ack(batch_id, b'{"received":1}')
        self.connector.scan()
        self.agent.ack(batch_id, b'{"received":1}')
        self.connector.scan()
        self.assertEqual(self.importer.acks, [(batch_id, b'{"received":1}')])

    def test_logs_each_failed_entry_once(self):
        self.agent.fail(new_ulid(), "invalid_batch")
        self.connector.scan()
        self.connector.scan()
        failed = [r for r in self.logs if "moved" in r]
        self.assertEqual(len(failed), 1)
        self.assertIn("invalid_batch", failed[0])

    def test_sends_a_pull_batch(self):
        sources = self.write_sources({"results.csv": b"x" * 3_000_000, "empty.txt": b""})
        batch_id = self.connector.send(sources)
        self.assertRegex(batch_id, ULID)
        self.assertEqual(self.from_connector(), [batch_id])
        batch = self.agent.folder / "from-connector" / batch_id
        self.assertEqual(sorted(p.name for p in batch.iterdir()), ["empty.txt", "results.csv"])
        self.assertEqual((batch / "results.csv").stat().st_size, 3_000_000)

    def test_refuses_what_the_agent_would_fail_and_writes_nothing(self):
        cases = {
            "reserved": {"manifest.json": b"{}"},
            "unsafe": {"-a.csv": b"1"},
            "spaces": {"my file.csv": b"1"},
        }
        for case, files in cases.items():
            with self.subTest(case), self.assertRaises(ValueError):
                self.connector.send(self.write_sources(files, case))
        with self.assertRaises(ValueError):
            self.connector.send([])
        one = self.write_sources({"A.csv": b"1"}, "upper")
        other = self.write_sources({"a.csv": b"2"}, "lower")
        with self.assertRaisesRegex(ValueError, "ignoring case"):
            self.connector.send(one + other)
        self.assertEqual(self.from_connector(), [])

    def test_refuses_a_file_over_90_mib(self):
        # Sparse files: only their size is checked, so nothing is written or read.
        limit, over = self.write_sources({"limit.csv": b"", "over.csv": b""})
        os.truncate(limit, connector.MAX_UPLOAD_SIZE)
        os.truncate(over, connector.MAX_UPLOAD_SIZE + 1)
        self.assertEqual(connector.check_pull_files([limit]), [limit])
        with self.assertRaisesRegex(ValueError, "at most 90 MiB"):
            self.connector.send([over])
        self.assertEqual(self.from_connector(), [])

    def test_refuses_windows_device_names_and_a_trailing_dot(self):
        # Checked by name before the file is opened, so these never need to exist (on Windows
        # they can't: "nul" is the null device and "a.csv." loses its dot).
        for name in ["nul", "CON", "COM1.txt", "lpt9.tar.gz", "Aux.log", "a.csv."]:
            with self.subTest(name), self.assertRaisesRegex(ValueError, "not an allowed"):
                connector.check_pull_files([self.agent.folder.parent / name])
        for name in ["CONSOLE.txt", "COM10", "nulls.csv", "a.csv"]:
            self.assertTrue(connector.allowed_name(name), name)

    def write_sources(self, files: dict[str, bytes], sub: str = "src") -> list[Path]:
        directory = self.agent.folder.parent / sub
        directory.mkdir(exist_ok=True)
        paths = []
        for name, data in files.items():
            (directory / name).write_bytes(data)
            paths.append(directory / name)
        return paths


class RenameTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src, self.dst = self.root / ".tmp-a", self.root / "a"
        self.src.write_bytes(b"new")
        self.dst.write_bytes(b"old")
        sleep = mock.patch.object(connector.time, "sleep")
        self.sleeps = sleep.start()
        self.addCleanup(sleep.stop)

    def test_replaces_an_existing_file(self):
        with windows_rename():
            connector.rename(self.src, self.dst)
        self.assertEqual(self.dst.read_bytes(), b"new")
        self.assertFalse(self.src.exists())

    def test_retries_while_another_process_holds_the_file(self):
        real_replace, calls = os.replace, []

        def replace(src, dst):
            calls.append(src)
            if len(calls) < 3:
                raise PermissionError("[WinError 32] The process cannot access the file")
            real_replace(src, dst)

        with mock.patch.object(connector.os, "replace", replace):
            connector.rename(self.src, self.dst)
        self.assertEqual(len(calls), 3)
        self.assertEqual(self.dst.read_bytes(), b"new")

    def test_gives_up_after_the_last_attempt(self):
        refuse = mock.Mock(side_effect=PermissionError("[WinError 32] in use"))
        with mock.patch.object(connector.os, "replace", refuse), self.assertRaises(PermissionError):
            connector.rename(self.src, self.dst, attempts=3)
        self.assertEqual(refuse.call_count, 3)
        self.assertEqual(self.dst.read_bytes(), b"old")


class MainTest(unittest.TestCase):
    def test_the_state_folder_is_required_and_absolute(self):
        with mock.patch("sys.stderr"):
            for argv in (["--folder", "f", "run"], ["--folder", "f", "--state", "rel", "run"]):
                with self.subTest(argv=argv), self.assertRaises(SystemExit):
                    main(argv)

    def test_a_scan_that_cannot_read_the_folder_is_logged_not_fatal(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = str(Path(tmp, "state").resolve())
            failing = mock.patch.object(Connector, "scan", side_effect=PermissionError("denied"))
            with failing, self.assertLogs("connector", logging.ERROR) as logs:
                code = main(["--folder", tmp, "--state", state, "run", "--once"])
        self.assertEqual(code, 1)
        self.assertIn("scan failed", logs.output[0])


class UlidTest(unittest.TestCase):
    def test_format_and_order(self):
        earlier = new_ulid(lambda: 1_700_000_000.000)
        later = new_ulid(lambda: 1_700_000_000.001)
        self.assertRegex(earlier, ULID)
        self.assertLess(earlier, later)
        self.assertNotEqual(new_ulid(), new_ulid())

    def test_encodes_the_time(self):
        self.assertTrue(new_ulid(lambda: 0).startswith("0000000000"))
        self.assertTrue(new_ulid(time.time).startswith("01"))


class ImporterTest(unittest.TestCase):
    def test_the_base_importer_must_be_implemented(self):
        batch = PushBatch("01KA0000000000000000000001", Path("."), {"files": []})
        with self.assertRaises(NotImplementedError):
            Importer().import_batch(batch, resumed=False)


if __name__ == "__main__":
    unittest.main()
