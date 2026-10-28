# Feature Specification: Report a TAXII parse failure instead of mining the broken body as text

## Overview

`dfs/modules/intelligence/ioc.py:256-257` and `:135-136` turn any exception
from the structured parse into `return detect_iocs(raw, location=objects_url)`,
a text-mining pass over the response body. A server that answers with an HTML
login page, a truncated JSON body, or a STIX bundle the parser rejects therefore
becomes a successful import of whatever IOC-shaped strings happen to appear in
the error page.

## Goals

- A structured feed that cannot be parsed is reported as a failed acquisition of
  that feed.
- The text-mining fallback stays available for sources that are text by nature,
  and is not a silent path out of a parse error.

## Scope

**In:** the TAXII/STIX loaders in `dfs/modules/intelligence/ioc.py` and the
result they return for a parse failure.
**Out:** the text miner itself and the other feed loaders.

## Acceptance criteria

- [ ] `pytest tests/unit/test_ioc.py -k 'taxii_parse_failure'` passes: a
      non-JSON body yields a failed result with no indicators.
- [ ] A genuinely textual source still imports through `detect_iocs` unchanged.
- [ ] The wrong outcome is no longer produced: an error body is never reported
      as imported intelligence.
