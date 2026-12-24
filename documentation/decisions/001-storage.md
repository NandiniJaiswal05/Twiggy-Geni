# ADR 001 · Storage boundary for Cloud Run

**Status:** local SQLite accepted 2026-12-24; durable Firestore checkpoints adopted for the public competition demo 2026-12-25 IST.

**Context.** Approval consumption, order creation, cart clearing and the chat replay record share a transaction. SQLite WAL supplies those semantics on a local disk. A Cloud Run instance may disappear between requests. A maximum of one instance does not preserve the filesystem or prevent overlapping revisions.

**Decision.** Keep SQLite WAL on disk for local development. On Cloud Run, `twiggy/persistence.py` runs the same SQL in memory and stores the committed image as compressed chunks in the named `twiggy-genie` Firestore database. Each request transaction checks the authoritative manifest. A new process reloads all parts at the same read time and verifies the checksum. The application publishes changed parts and a manifest in one conditional batch before returning success. A stale writer cannot overwrite a newer checkout. No mounted object store or background WAL copy is involved.

**Limits.** This is a single-writer simulator. One process lock serializes transactions and every commit shares a manifest. The cap is 256 × 128 KiB (32 MiB logical size), with 8 MiB of compressed changes per batch. Writes exceeding these limits fail. Move to a normalized transactional backend before sustained high traffic or reaching the cap. A native document model needs explicit handling of joins and multi-order writes; Cloud SQL would introduce an always-on database cost.

**Evidence.** A session, order and second cart were recovered after a new revision took over. The consumed approval was rejected, and logout revoked the session. `tests/integration/test_persistence.py` simulates stale writers, lost acknowledgements and rollback. Independent backup restore and sustained load testing remain open.
