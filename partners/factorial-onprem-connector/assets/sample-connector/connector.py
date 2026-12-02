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
ULID = re.compile(r"^[0-9A-HJKMNP-TV-Z]{26}$")
MAX_FILES = 1000
MAX_FILE_SIZE = 2 * 1024**3
CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
CHUNK = 1024 * 1024

log = logging.getLogger("connector")


class RetryLater(Exception):
    """Raised by an importer when the software is temporarily unavailable: no reply is
    written, and the batch is tried again at the next scan."""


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
        """Imports a push batch and returns the reply's content. ``resumed`` is True when an
        earlier attempt started and never replied (a crash): check what is already applied."""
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
            size, digest = sha256_file(batch.path / entry["name"])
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
    """Renames, retrying briefly while another process (an antivirus, the agent) holds the
    file open, which makes Windows refuse."""
    for attempt in range(attempts):
        try:
            os.rename(src, dst)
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
        directory = self.root / kind
        directory.mkdir(parents=True, exist_ok=True)
        write_atomic(directory, key, b"")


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
        """Names the connector for Factorial support and the App (optional, recommended)."""
        info = {"name": CONNECTOR_NAME, "version": CONNECTOR_VERSION}
        write_atomic(self.folder, "connector.json", (json.dumps(info) + "\n").encode())

    def scan(self) -> None:
        """Handles everything new: push batches oldest first, then acks, then failures. A
        problem with one entry is logged and doesn't stop the others."""
        for batch_id in self._entries(self.to_connector, directories=True):
            self._guard(f"push batch {batch_id}", lambda: self.handle_push(batch_id))
        for name in self._entries(self.to_connector, directories=False, suffix=ACK_SUFFIX):
            self._guard(f"ack {name}", lambda: self.handle_ack(name))
        for name in sorted(p.name for p in self.failed.iterdir()):
            if not name.startswith(TMP_PREFIX):
                self._guard(f"failed entry {name}", lambda: self.handle_failed(name))

    def handle_push(self, batch_id: str) -> None:
        """Imports a push batch once and replies to it."""
        reply_path = self.from_connector / (batch_id + REPLY_SUFFIX)
        if self.journal.has("replied", batch_id) or reply_path.exists():
            self.journal.mark("replied", batch_id)
            return
        path = self.to_connector / batch_id
        manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
        batch = PushBatch(batch_id, path, manifest)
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
            log.warning("push batch %s: retrying later: %s", batch_id, error)
            return
        except Exception as error:  # noqa: BLE001 - every failure is reported in the reply.
            log.exception("push batch %s: import failed", batch_id)
            reply = self.importer.failure_reply(batch, error)
        write_atomic(self.from_connector, batch_id + REPLY_SUFFIX, reply)
        self.journal.mark("replied", batch_id)
        log.info("push batch %s: replied", batch_id)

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
        for entry in directory.iterdir():
            name = entry.name
            if name.startswith(TMP_PREFIX) or entry.is_dir() != directories:
                continue
            if name.endswith(suffix) and ULID.match(name[: len(name) - len(suffix)]):
                names.append(name)
        return sorted(names)

    @staticmethod
    def _guard(what: str, handle: Callable[[], None]) -> None:
        try:
            handle()
        except Exception:  # noqa: BLE001 - one bad entry must not stop the scan.
            log.exception("could not handle %s", what)


def check_pull_files(paths: list[Path]) -> list[Path]:
    """Refuses, before anything is written, what the agent would move to failed\\."""
    if not 1 <= len(paths) <= MAX_FILES:
        raise ValueError(f"a batch has 1 to {MAX_FILES} files, not {len(paths)}")
    seen: set[str] = set()
    for path in paths:
        name = path.name
        if not FILE_NAME.match(name) or name.lower() in RESERVED_NAMES:
            raise ValueError(f"{name!r} is not an allowed file name")
        if name.lower() in seen:
            raise ValueError(f"two files are named {name!r} (ignoring case)")
        seen.add(name.lower())
        if not path.is_file() or path.stat().st_size > MAX_FILE_SIZE:
            raise ValueError(f"{path} is not a file of at most 2 GiB")
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", type=Path, required=True, help="the agent instance folder")
    parser.add_argument(
        "--state",
        type=Path,
        default=Path("connector-state"),
        help="where the connector records what it handled (not in --folder)",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="watch the folder")
    run.add_argument("--interval", type=float, default=5.0, help="seconds between scans")
    run.add_argument("--once", action="store_true", help="scan once and exit")
    send = commands.add_parser("send", help="send files to Factorial as one pull batch")
    send.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    connector = Connector(args.folder, args.state, SampleImporter())
    if args.command == "send":
        print(connector.send(args.files))
        return 0
    connector.start()
    while True:
        connector.scan()
        if args.once:
            return 0
        time.sleep(args.interval)


if __name__ == "__main__":
    sys.exit(main())
