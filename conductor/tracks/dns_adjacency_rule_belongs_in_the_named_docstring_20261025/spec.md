# Feature Specification: State the DNS adjacency rule in the docstring the spec names

## Overview

`dfs/modules/network/_pcap_dns.py:165` opens `extract_dns_records` with `"""Return the mined DNS records, dropping the cap information."""`. The archived criterion for the text-mined network track requires that an answer is attributed only within its query's own unit "and that rule is stated in the `extract_dns_records` docstring". The rule is documented in the module docstring and in `extract_dns_records_with_status` (line 125), not in the function the criterion names, so a caller opens the named function, reads one line, and edits the miner without seeing the rule that prevents answering one query with another line's answer.

## Goals

- The adjacency rule is stated where the criterion requires it, together with the reason cap information is dropped there.

## Scope

**In:** the docstring of `extract_dns_records` in `dfs/modules/network/_pcap_dns.py`.
**Out:** the extraction behaviour and its tests; this is a documentation change only.

## Acceptance criteria

- [ ] `./.venv/Scripts/python.exe -c "from dfs.modules.network._pcap_dns import extract_dns_records; print(extract_dns_records.__doc__)" | grep -i 'same line'` returns a line.
- [ ] `tests/unit/test_dns_text_mining.py` still passes unchanged.
