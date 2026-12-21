"""Sample connector for the Factorial on-premise agent.

It watches one agent folder and does everything a connector must do, with no business logic:

- names itself in ``connector.json``;
- reads every push batch in ``to-connector\\`` (oldest first) and closes it with a reply;
- sends files to Factorial as a pull batch (``send``);
- reads the App's acks and logs what the agent moved to ``failed\\``.

Put your software's import in an ``Importer`` (see ``SampleImporter``). Standard library only,
Python 3.9 or later.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import secrets
import shutil
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

CONNECTOR_NAME = "Sample connector"
CONNECTOR_VERSION = "1.0.0"

TMP_PREFIX = ".tmp-"
REPLY_SUFFIX = ".reply"
ACK_SUFFIX = ".ack"
RESERVED_NAMES = {"manifest.json", "meta.json", "error.json", "reply", "ack"}
FILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,199}$")
#: Windows device names: a file named after one, with any extension, opens the device.
DEVICE_NAME = re.compile(r"^(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])$", re.IGNORECASE)
ULID = re.compile(r"^[0-9A-HJKMNP-TV-Z]{26}$")
MAX_FILES = 1000
#: The most the agent accepts from the connector: a pull batch's file, or a reply. A bigger
#: one is moved to failed\ and never reaches the App.
MAX_UPLOAD_SIZE = 90 * 1024**2
CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
CHUNK = 1024 * 1024
#: A ``.tmp-`` entry of the connector older than this is left over from a crash.
STALE_TMP_SECONDS = 3600

log = logging.getLogger("connector")


def allowed_name(name: str) -> bool:
    """True for a file name the agent accepts in a batch (the rules in SKILL.md)."""
    return (
        bool(FILE_NAME.match(name))
        and name.lower() not in RESERVED_NAMES
        and not name.endswith(".")
        and not DEVICE_NAME.match(name.split(".")[0])
    )


class RetryLater(Exception):
    """Raised by an importer when the software is temporarily unavailable: no reply is
    written, and the batch is tried again at the next scan. Later batches wait for it, so
    they are never applied before it; to unblock them, reply with ``failure_reply``."""


@dataclass(frozen=True)
class PushBatch:
    """A push batch as the agent delivered it."""

    batch_id: str
    path: Path
    manifest: dict

    @property
    def files(self) -> list[dict]:
        return self.manifest["files"]


class Importer:
    """Your software's side. Override the methods; each must be safe to run twice."""

    def import_batch(self, batch: PushBatch, resumed: bool) -> bytes:
        """Imports a push batch and returns the reply's content, at most 90 MiB (a bigger one is
        replaced with ``failure_reply``). ``resumed`` is True when an earlier attempt started and
        never replied (a crash): check what is already applied."""
        raise NotImplementedError

    def failure_reply(self, batch: PushBatch, error: Exception) -> bytes:
        """The reply for a batch whose import raised: the App must hear about failures too."""
        return f"error;{type(error).__name__}: {error}\n".encode()

    def on_ack(self, batch_id: str, content: bytes) -> None:
        """Called once per acknowledged pull batch."""


class SampleImporter(Importer):
    """Imports nothing: checks every file against the manifest and replies with one CSV line
    per file. Replace it with your software's import, in the format agreed with the App."""

    def import_batch(self, batch: PushBatch, resumed: bool) -> bytes:
        lines = ["file;size;sha256;status"]
        for entry in batch.files:
            name = entry["name"]
            if not allowed_name(name):
                raise ValueError(f"the manifest lists {name!r}, which is not a plain file name")
            size, digest = sha256_file(batch.path / name)
            ok = size == entry["size"] and digest == entry["sha256"]
            lines.append(f"{entry['name']};{size};{digest};{'ok' if ok else 'differs'}")
        return ("\r\n".join(lines) + "\r\n").encode()

    def on_ack(self, batch_id: str, content: bytes) -> None:
        log.info("ack for pull batch %s: %d bytes", batch_id, len(content))


def new_ulid(now: Callable[[], float] = time.time) -> str:
    """A new ULID: 48 bits of milliseconds then 80 random bits, in Crockford base32."""
    value = (int(now() * 1000) << 80) | secrets.randbits(80)
    return "".join(CROCKFORD[(value >> shift) & 31] for shift in range(125, -1, -5))


def sha256_file(path: Path) -> tuple[int, str]:
    """Streams a file and returns its size and SHA-256 (never whole in memory)."""
    digest, size = hashlib.sha256(), 0
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(CHUNK), b""):
            digest.update(chunk)
            size += len(chunk)
    return size, digest.hexdigest()


def rename(src: Path, dst: Path, attempts: int = 10) -> None:
    """Renames ``src`` to ``dst`` atomically, replacing a file ``dst`` that exists (``os.rename``
    refuses that on Windows). Retries briefly while another process (an antivirus, the agent)
    holds the file open, which makes Windows refuse. A directory is only ever renamed to a new
    name: Windows refuses to replace one."""
    for attempt in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.2 * (attempt + 1))


def write_atomic(directory: Path, name: str, data: bytes) -> Path:
    """Writes ``directory/.tmp-<name>``, flushes it to disk, then renames it to ``name``."""
    tmp, final = directory / (TMP_PREFIX + name), directory / name
    with tmp.open("wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    rename(tmp, final)
    return final


class Journal:
    """What the connector already handled, one marker file per item, kept outside the agent
    folder. Markers are written atomically, so a crash never leaves a half-written record."""

    def __init__(self, root: Path):
        self.root = root

    def has(self, kind: str, key: str) -> bool:
        return (self.root / kind / key).exists()

    def mark(self, kind: str, key: str) -> None:
        """Records ``key``; recording it again changes nothing."""
        if self.has(kind, key):
            return
        directory = self.root / kind
        directory.mkdir(parents=True, exist_ok=True)
        write_atomic(directory, key, b"")

    def unmark(self, kind: str, key: str) -> None:
        """Forgets ``key``; forgetting it again changes nothing."""
        (self.root / kind / key).unlink(missing_ok=True)


class Connector:
    """Watches one agent instance folder."""

    def __init__(self, folder: Path, state: Path, importer: Importer):
        self.folder = folder
        self.to_connector = folder / "to-connector"
        self.from_connector = folder / "from-connector"
        self.failed = folder / "failed"
        self.journal = Journal(state)
        self.importer = importer

    def start(self) -> None:
        """Names the connector for Factorial support and the App (optional, recommended), and
        removes what a crash left half-written in ``from-connector\\``."""
        info = {"name": CONNECTOR_NAME, "version": CONNECTOR_VERSION}
        write_atomic(self.folder, "connector.json", (json.dumps(info) + "\n").encode())
        self.remove_stale_tmp()

    def remove_stale_tmp(self, now: Callable[[], float] = time.time) -> None:
        """Removes the connector's own ``.tmp-`` entries in ``from-connector\\`` (a reply or a
        pull batch being written) older than ``STALE_TMP_SECONDS``: a crash left them behind.
        Recent ones may belong to a ``send`` still running."""
        for entry in _children(self.from_connector):
            if entry.name.startswith(TMP_PREFIX):
                self._guard(f"stale entry {entry.name}", lambda: _remove_if_stale(entry, now()))

    def scan(self) -> None:
        """Handles everything new: push batches oldest first, then acks, then failures. A
        problem with one entry is logged and doesn't stop the others, except a batch to retry
        later (``RetryLater``, or a file Windows can't read or write yet): the batches after it
        wait, so none is applied before it. Only a manifest that doesn't parse is skipped."""
        for batch_id in self._entries(self.to_connector, directories=True):
            if self._guard(f"push batch {batch_id}", lambda: self.handle_push(batch_id)) is False:
                break
        for name in self._entries(self.to_connector, directories=False, suffix=ACK_SUFFIX):
            self._guard(f"ack {name}", lambda: self.handle_ack(name))
        for name in sorted(p.name for p in _children(self.failed)):
            if not name.startswith(TMP_PREFIX):
                self._guard(f"failed entry {name}", lambda: self.handle_failed(name))

    def handle_push(self, batch_id: str) -> bool:
        """Imports a push batch once and replies to it. Returns False when the batch must be
        retried later: the importer raised ``RetryLater``, or reading the manifest or writing the
        reply failed (an antivirus holding the file, say). Returns True once it has its reply."""
        reply_path = self.from_connector / (batch_id + REPLY_SUFFIX)
        if self.journal.has("replied", batch_id) or reply_path.exists():
            self.journal.mark("replied", batch_id)
            return True
        path = self.to_connector / batch_id
        try:
            text = (path / "manifest.json").read_text(encoding="utf-8")
        except OSError as error:
            log.warning("push batch %s: manifest unreadable, later wait: %s", batch_id, error)
            return False
        batch = PushBatch(batch_id, path, json.loads(text))
        resumed = self.journal.has("started", batch_id)
        self.journal.mark("started", batch_id)
        log.info(
            "push batch %s: %d file(s)%s",
            batch_id,
            len(batch.files),
            " (resumed)" if resumed else "",
        )
        try:
            reply = self.importer.import_batch(batch, resumed)
        except RetryLater as error:
            log.warning("push batch %s: retrying later, later batches wait: %s", batch_id, error)
            self.journal.unmark("started", batch_id)
            return False
        except Exception as error:  # noqa: BLE001 - every failure is reported in the reply.
            log.exception("push batch %s: import failed", batch_id)
            reply = self.importer.failure_reply(batch, error)
        if len(reply) > MAX_UPLOAD_SIZE:
            log.error("push batch %s: reply of %d bytes is over 90 MiB", batch_id, len(reply))
            too_big = ValueError(f"the reply was {len(reply)} bytes, over the 90 MiB limit")
            reply = self.importer.failure_reply(batch, too_big)
        try:
            write_atomic(self.from_connector, batch_id + REPLY_SUFFIX, reply)
        except OSError as error:
            log.warning("push batch %s: reply not written, later batches wait: %s", batch_id, error)
            return False
        self.journal.mark("replied", batch_id)
        log.info("push batch %s: replied", batch_id)
        return True

    def handle_ack(self, name: str) -> None:
        """Passes an ack to the importer once, even if the agent writes it again."""
        batch_id = name[: -len(ACK_SUFFIX)]
        if self.journal.has("acked", batch_id):
            return
        self.importer.on_ack(batch_id, (self.to_connector / name).read_bytes())
        self.journal.mark("acked", batch_id)

    def handle_failed(self, name: str) -> None:
        """Logs an entry the agent moved to failed\\ once, with its error.json."""
        if self.journal.has("failed", name):
            return
        error_file = self.failed / name / "error.json"
        detail = error_file.read_text(encoding="utf-8").strip() if error_file.exists() else "?"
        log.warning("the agent moved %s to failed: %s", name, detail)
        self.journal.mark("failed", name)

    def send(self, paths: Iterable[Path]) -> str:
        """Sends files to Factorial as one pull batch and returns its batch id. The batch is
        built under from-connector\\.tmp-<id>\\ and renamed into place only when complete."""
        files = check_pull_files(list(paths))
        batch_id = new_ulid()
        tmp = self.from_connector / (TMP_PREFIX + batch_id)
        tmp.mkdir()
        try:
            for source in files:
                with source.open("rb") as src, (tmp / source.name).open("xb") as dst:
                    shutil.copyfileobj(src, dst, CHUNK)
                    dst.flush()
                    os.fsync(dst.fileno())
            rename(tmp, self.from_connector / batch_id)
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        log.info("pull batch %s: %d file(s) sent", batch_id, len(files))
        return batch_id

    def _entries(self, directory: Path, directories: bool, suffix: str = "") -> list[str]:
        """Finished entries of a directory, sorted by name (ULIDs sort by time)."""
        names = []
        for entry in _children(directory):
            name = entry.name
            if name.startswith(TMP_PREFIX) or entry.is_dir() != directories:
                continue
            if name.endswith(suffix) and ULID.match(name[: len(name) - len(suffix)]):
                names.append(name)
        return sorted(names)

    @staticmethod
    def _guard(what: str, handle: Callable[[], object]) -> object:
        """Runs ``handle`` and returns what it returned, or None after logging its error."""
        try:
            return handle()
        except Exception:  # noqa: BLE001 - one bad entry must not stop the scan.
            log.exception("could not handle %s", what)
            return None


def _remove_if_stale(entry: Path, now: float) -> None:
    """Removes a file or folder last changed more than ``STALE_TMP_SECONDS`` before ``now``."""
    if now - entry.lstat().st_mtime < STALE_TMP_SECONDS:
        return
    log.warning("removing %s, left over from a crash", entry.name)
    if entry.is_dir() and not entry.is_symlink():
        shutil.rmtree(entry)
    else:
        entry.unlink()


def _children(directory: Path) -> list[Path]:
    """The entries of one of the agent's directories; none while the agent has not created it
    yet (the connector may start first)."""
    try:
        return list(directory.iterdir())
    except FileNotFoundError:
        return []


def check_pull_files(paths: list[Path]) -> list[Path]:
    """Refuses, before anything is written, what the agent would move to failed\\."""
    if not 1 <= len(paths) <= MAX_FILES:
        raise ValueError(f"a batch has 1 to {MAX_FILES} files, not {len(paths)}")
    seen: set[str] = set()
    for path in paths:
        name = path.name
        if not allowed_name(name):
            raise ValueError(f"{name!r} is not an allowed file name")
        if name.lower() in seen:
            raise ValueError(f"two files are named {name!r} (ignoring case)")
        seen.add(name.lower())
        if not path.is_file() or path.stat().st_size > MAX_UPLOAD_SIZE:
            raise ValueError(f"{path} is not a file of at most 90 MiB")
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", type=Path, required=True, help="the agent instance folder")
    parser.add_argument(
        "--state",
        type=Path,
        required=True,
        help="absolute path where the connector records what it handled, outside --folder "
        "(a service starts in C:\\Windows\\System32, so a relative path would land there)",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="watch the folder")
    run.add_argument("--interval", type=float, default=5.0, help="seconds between scans")
    run.add_argument("--once", action="store_true", help="scan once and exit")
    send = commands.add_parser("send", help="send files to Factorial as one pull batch")
    send.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if not args.state.is_absolute():
        parser.error("--state must be an absolute path")
    connector = Connector(args.folder, args.state, SampleImporter())
    if args.command == "send":
        print(connector.send(args.files))
        return 0
    connector.start()
    while True:
        try:
            connector.scan()
        except OSError:
            log.exception("scan failed (is the folder reachable?); retrying at the next scan")
            if args.once:
                return 1
        if args.once:
            return 0
        time.sleep(args.interval)


if __name__ == "__main__":
    sys.exit(main())
