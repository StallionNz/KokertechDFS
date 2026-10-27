# Feature Specification: Stream the unencrypted snapshot instead of reading it whole

## Overview

`dfs/modules/forensics/snapshot.py:111` writes `output_path.write_bytes(local_tar.read_bytes())`, which materialises the entire device tar in memory before writing it. A full `/data/data` snapshot is routinely gigabytes, so the default `encrypt=False` path peaks at roughly the tar's size; `MemoryError` kills the run after the device-side archive was built and pulled, and the partial file may remain as a snapshot the case never records as failed. The encrypted branch already passes paths to the encryptor, and `dfs/modules/credentials/fido2.py:167` records the same defect fixed by streaming.

## Goals

- Copy the tar to its destination in bounded chunks with flat memory use.
- Remove a partial output on failure so it cannot read as a complete snapshot.

## Scope

**In:** the unencrypted branch of `dfs/modules/forensics/snapshot.py`.
**Out:** the encryption path, which already streams, and the device-side archiving.

## Acceptance criteria

- [ ] `pytest tests/unit/test_forensics_snapshot.py -k streams` — copy a large sparse temp tar with `tracemalloc` peak below a small multiple of the chunk size.
- [ ] A simulated copy failure leaves no `output_path` behind.
