"""Bounded demo store: SQLite transactions with atomic Firestore checkpoints.

A local cache is usable only after checking the authoritative manifest. The
manifest and changed chunks are committed together before acknowledging writes.
"""

import hashlib
import sqlite3
import threading
import zlib
from contextlib import contextmanager

CHUNK = 128 * 1024
MAX_CHUNKS = 256


class Conflict(RuntimeError):
    """Another instance won the conditional commit."""


class SnapshotStore:
    def __init__(self, backend):
        self.backend = backend
        self.lock = threading.Lock()
        self.version = self.image = None

    @contextmanager
    def connection(self, write):
        # Local requests queue here. The cloud precondition covers overlapping
        # revisions, restarts and responses lost after a successful commit.
        with self.lock:
            version, original = self.backend.read(self.version, self.image)
            self.version, self.image = version, original
            con = sqlite3.connect(":memory:", check_same_thread=False)
            try:
                if original:
                    con.deserialize(original)
                con.row_factory = sqlite3.Row
                con.execute("PRAGMA foreign_keys=ON")
                if not write:
                    con.execute("PRAGMA query_only=ON")
                with con:
                    con.execute("BEGIN")
                    yield con
                if write:
                    updated = con.serialize()
                    if updated != original:
                        self.version = self.backend.commit(version, original, updated)
                        self.image = updated
            finally:
                con.close()


class FirestoreBackend:
    def __init__(self, project, database):
        from google.cloud.firestore import Client

        self.client = Client(project=project, database=database)
        self.head = self.client.document("twiggy/state")

    def part(self, i):
        return self.head.collection("chunks").document(str(i))

    def read(self, version, cached):
        head = self.head.get(timeout=10)
        if not head.exists:
            if version is not None:
                raise RuntimeError("Cloud manifest missing")
            return None, None
        if version == head.update_time:
            return version, cached
        count = head.get("chunks")
        if head.get("format") != 1 or not 1 <= count <= MAX_CHUNKS:
            raise RuntimeError("Invalid cloud manifest")
        refs = [self.part(i) for i in range(count)]
        # Read all parts at the same instant even during a rolling revision.
        docs = self.client.get_all(refs, read_time=head.read_time, timeout=15)
        parts = {int(doc.id): zlib.decompress(doc.get("payload")) for doc in docs}
        image = b"".join(parts[i] for i in range(count))
        if hashlib.sha256(image).hexdigest() != head.get("checksum"):
            raise RuntimeError("Invalid checkpoint; refusing to overwrite it")
        return head.update_time, image

    def commit(self, version, before, image):
        from google.api_core.exceptions import AlreadyExists, FailedPrecondition

        before = before or b""
        count = (len(image) + CHUNK - 1) // CHUNK
        if not 1 <= count <= MAX_CHUNKS:
            raise RuntimeError("Demo storage limit reached")
        batch = self.client.batch()
        manifest = {
            "format": 1,
            "chunks": count,
            "checksum": hashlib.sha256(image).hexdigest(),
        }
        if version is None:
            batch.create(self.head, manifest)
        else:
            batch.update(
                self.head, manifest, self.client.write_option(last_update_time=version)
            )
        size = 0
        for offset in range(0, max(len(before), len(image)), CHUNK):
            data = image[offset : offset + CHUNK]
            if data == before[offset : offset + CHUNK]:
                continue
            ref = self.part(offset // CHUNK)
            if data:
                payload = zlib.compress(data, level=1)
                size += len(payload)
                batch.set(ref, {"payload": payload})
            else:
                batch.delete(ref)
        if size > 8 * 1024 * 1024:
            raise RuntimeError("Checkpoint exceeds atomic write limit")
        try:
            return batch.commit(retry=None, timeout=15)[0].update_time
        except (AlreadyExists, FailedPrecondition) as error:
            raise Conflict("State changed; refresh and try again.") from error
