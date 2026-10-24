# Implementation Plan: State the DNS adjacency rule in the docstring the spec names

**Track:** dns_adjacency_rule_belongs_in_the_named_docstring_20261025
**Source finding:** SPEC-7 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Axis:** spec

## Phase 1: Confirm

- [ ] Read the `extract_dns_records` docstring, the module docstring and `extract_dns_records_with_status`; confirm where the rule is stated today.

## Phase 2: Change

- [ ] Repeat the adjacency rule in the `extract_dns_records` docstring and note that cap information is dropped there by design.

## Phase 3: Verify

- [ ] `./.venv/Scripts/python.exe -c "from dfs.modules.network._pcap_dns import extract_dns_records; print(extract_dns_records.__doc__)" | grep -i 'same line'` returns a line.
- [ ] Run `./.venv/Scripts/python.exe -m pytest tests/unit/test_dns_text_mining.py`.

## Risks

- A docstring that describes the rule differently from the code is worse than none; copy the wording from the module docstring rather than paraphrasing it.
