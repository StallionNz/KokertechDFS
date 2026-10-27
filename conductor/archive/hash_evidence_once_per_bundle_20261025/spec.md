# Feature Specification: Hash each artifact once per bundle export

## Overview

`export_case_bundle` builds the integrity report at `dfs/core/_case_reporting.py:666`, hashing every registered artifact through `sha256_file` at line 187, and then calls `generate_case_chain_of_custody` at line 673, which reaches `case_chain_of_custody_items(case_dir, artifacts=artifacts)` at line 517 with no inventory and hashes every artifact again. `case_integrity_report` already passes `_inventory` to the same helper internally; the export path does not. For 100 GB of registered evidence the export reads all of it twice before writing the zip, and the second read also widens the window in which bytes can change between the verdict and the custody text. The cost is unmeasured — this audit took no timings.

## Goals

- Each artifact is hashed once per export; the chain text uses the digest the verdict already computed.
- The exported bundle's custody and integrity content is unchanged.

## Scope

**In:** `generate_case_chain_of_custody` and its call in `export_case_bundle` (`dfs/core/_case_reporting.py`).
**Out:** the chain-of-custody document format and the zip layout.

## Acceptance criteria

- [ ] The measurement named in the finding's `Verify` line is taken before and after, with both numbers recorded: three `sha256_file` calls for a three-artifact case after the change, six today.
- [ ] The same test fixtures produce the same custody document and the same bundle contents.
