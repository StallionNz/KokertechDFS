from __future__ import annotations

import base64
import dataclasses
import ipaddress
import json
import re
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode, urljoin

from dfs.core.http import http_get, http_get_json


@dataclasses.dataclass(frozen=True)
class IocMatch:
    ioc: str
    kind: str
    location: str
    confidence: float = 0.0
    evidence: tuple[str, ...] = ()
    #: When the payload said this indicator was created, in epoch seconds, or
    #: ``None`` when it said nothing. A STIX or TAXII object carries
    #: ``created``/``modified``; the import time is a fact about the run, not
    #: about the indicator, so the two are kept apart here rather than merged
    #: into one timestamp a report cannot take apart again.
    feed_timestamp: float | None = None


_RE_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_RE_DOMAIN = re.compile(r"\b[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b")
_RE_SHA256 = re.compile(r"\b[a-fA-F0-9]{64}\b")
_RE_URL = re.compile(r"\bhttps?://[a-zA-Z0-9._~:/?#\[\]@!$&'()*+,;=%-]+")


def detect_iocs(
    data: Any, *, location: str = "text", composite_rules: list[dict[str, Any]] | None = None
) -> list[IocMatch]:
    out: list[IocMatch] = []
    seen: set[tuple[str, str, str]] = set()

    try:
        from dfs import dfs_core
    except ImportError:
        dfs_core = None

    for frag_location, text in _iter_text_fragments(data, location=location):
        matched_items = None
        if dfs_core is not None and hasattr(dfs_core, "detect_iocs_native"):
            try:
                res_json = dfs_core.detect_iocs_native(text.encode("utf-8", errors="ignore"))
                matched_items = json.loads(res_json)
            except Exception:
                matched_items = None

        if matched_items is not None:
            for item in matched_items:
                kind = item["kind"]
                ioc = item["ioc"]
                _append_match(
                    out,
                    seen,
                    IocMatch(
                        ioc=ioc,
                        kind=kind,
                        location=frag_location,
                        confidence=_confidence_for_match(kind, frag_location),
                    ),
                )
        else:
            # Fall back to pure Python matching
            url_spans: list[tuple[int, int]] = []
            for match in _RE_SHA256.finditer(text):
                _append_match(
                    out,
                    seen,
                    IocMatch(
                        ioc=match.group(0).lower(),
                        kind="sha256",
                        location=frag_location,
                        confidence=_confidence_for_match("sha256", frag_location),
                    ),
                )
            for match in _RE_URL.finditer(text):
                ioc = match.group(0).rstrip(".,;:!?)]}'\"")
                if not ioc:
                    continue
                url_spans.append((match.start(), match.start() + len(ioc)))
                _append_match(
                    out,
                    seen,
                    IocMatch(
                        ioc=ioc,
                        kind="url",
                        location=frag_location,
                        confidence=_confidence_for_match("url", frag_location),
                    ),
                )
            for match in _RE_IPV4.finditer(text):
                candidate = match.group(0)
                if _is_valid_ipv4(candidate):
                    _append_match(
                        out,
                        seen,
                        IocMatch(
                            ioc=candidate,
                            kind="ipv4",
                            location=frag_location,
                            confidence=_confidence_for_match("ipv4", frag_location),
                        ),
                    )
            for match in _RE_DOMAIN.finditer(text):
                if any(match.start() >= start and match.end() <= end for start, end in url_spans):
                    continue
                candidate = match.group(0).lower().strip(".")
                if candidate.startswith("http"):
                    continue
                _append_match(
                    out,
                    seen,
                    IocMatch(
                        ioc=candidate,
                        kind="domain",
                        location=frag_location,
                        confidence=_confidence_for_match("domain", frag_location),
                    ),
                )

    if composite_rules:
        for composite in evaluate_composite_iocs(out, composite_rules):
            _append_match(out, seen, composite)
    return out


def load_stix_indicators_from_url(
    url: str, *, errors: list[str] | None = None, deadline_s: float | None = None
) -> list[IocMatch]:
    """Load STIX indicators from ``url``.

    A response that is not a STIX bundle is a failed read, not a text document:
    this used to fall back to ``detect_iocs`` over the raw body, so an HTML login
    page became threat intelligence. On failure it returns no indicators and
    records why, both in ``errors`` (when the caller passes a list) and in the
    process log.

    ``deadline_s`` is the ceiling for the whole exchange; ``None`` keeps the HTTP
    layer's own limit, and a feed on a slow link raises it.
    """
    raw = http_get(
        url, timeout_s=20.0, max_attempts=4, cache_ttl_s=6 * 3600, deadline_s=deadline_s
    ).decode("utf-8", errors="ignore")
    try:
        parsed = json.loads(raw)
    except ValueError as exc:
        _record_parse_failure(errors, location=url, error=f"response is not JSON: {exc}")
        return []
    if not isinstance(parsed, dict) or not isinstance(parsed.get("objects"), list):
        _record_parse_failure(
            errors,
            location=url,
            error="response is not a STIX bundle with an objects array",
        )
        return []
    return parse_stix_bundle_for_iocs(parsed, location=url)


_RE_STIX_VALUE = re.compile(
    r"(?P<type>domain-name|ipv4-addr|url|file:hashes\.\'SHA-256\'|file:hashes\.\"SHA-256\"):[^=]+=\s*'(?P<val>[^']+)'"
)


def parse_stix_pattern(pattern: str, *, location: str) -> list[IocMatch]:
    out: list[IocMatch] = []
    for m in _RE_STIX_VALUE.finditer(pattern or ""):
        typ = m.group("type")
        val = m.group("val")
        if typ == "domain-name":
            out.append(IocMatch(ioc=val.lower(), kind="domain", location=location, confidence=0.9))
        elif typ == "ipv4-addr":
            out.append(IocMatch(ioc=val, kind="ipv4", location=location, confidence=0.92))
        elif typ == "url":
            out.append(IocMatch(ioc=val, kind="url", location=location, confidence=0.94))
        else:
            out.append(IocMatch(ioc=val.lower(), kind="sha256", location=location, confidence=0.98))
    operator = _stix_boolean_operator(pattern)
    if len(out) >= 2 and operator:
        out.append(
            IocMatch(
                ioc=f"{operator}:{' '.join(sorted(match.ioc for match in out))}",
                kind=f"composite_{operator.lower()}",
                location=location,
                confidence=min(
                    0.99, round(sum(match.confidence for match in out) / len(out) + 0.05, 3)
                ),
                evidence=tuple(match.ioc for match in out),
            )
        )
    return out


def parse_feed_timestamp(value: Any) -> float | None:
    """Return a feed's ISO-8601 timestamp as epoch seconds, or ``None``.

    ``None`` rather than ``0.0`` for anything unreadable: a zero date sorts
    before every real sighting, so an unparseable field would take the first
    place in a list ordered by when an indicator appeared.
    """
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.timestamp()


def parse_stix_bundle_for_iocs(bundle: dict[str, Any], *, location: str = "stix") -> list[IocMatch]:
    objs = bundle.get("objects") if isinstance(bundle, dict) else None
    if not isinstance(objs, list):
        return []
    out: list[IocMatch] = []
    for o in objs:
        if not isinstance(o, dict):
            continue
        if o.get("type") != "indicator":
            continue
        # The object's own clock: ``created`` is when the indicator appeared and
        # ``modified`` the best remaining answer when it is absent.
        observed_at = parse_feed_timestamp(o.get("created")) or parse_feed_timestamp(
            o.get("modified")
        )
        found: list[IocMatch] = []
        pattern = o.get("pattern")
        if isinstance(pattern, str) and pattern:
            found.extend(parse_stix_pattern(pattern, location=location))
        name = o.get("name")
        if name:
            found.extend(detect_iocs(name, location=f"{location}.name"))
        desc = o.get("description")
        if desc:
            found.extend(detect_iocs(desc, location=f"{location}.description"))
        if observed_at is not None:
            found = [dataclasses.replace(match, feed_timestamp=observed_at) for match in found]
        out.extend(found)
    return out


def _taxii_headers(
    *,
    token: str | None = None,
    username: str | None = None,
    password: str | None = None,
) -> dict[str, str]:
    headers = {"Accept": "application/taxii+json;version=2.1"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if username and password:
        auth = (f"{username}:{password}").encode()
        headers["Authorization"] = "Basic " + base64.b64encode(auth).decode("ascii")
    return headers


def load_taxii_indicators(
    api_root_url: str,
    *,
    collection_id: str | None = None,
    added_after: str | None = None,
    token: str | None = None,
    username: str | None = None,
    password: str | None = None,
    limit: int = 2000,
    errors: list[str] | None = None,
    deadline_s: float | None = None,
) -> list[IocMatch]:
    api_root = api_root_url.rstrip("/") + "/"
    collections_url = urljoin(api_root, "collections/")
    collections = http_get_json(
        collections_url,
        headers=_taxii_headers(token=token, username=username, password=password),
        timeout_s=20.0,
        max_attempts=4,
        cache_ttl_s=10 * 60,
        rate_limit_per_s=1.0,
        deadline_s=deadline_s,
    )
    cols = collections.get("collections") if isinstance(collections, dict) else None
    if not isinstance(cols, list) or not cols:
        return []
    cid = collection_id
    if cid is None:
        first = cols[0]
        if isinstance(first, dict):
            cid = first.get("id")
    if not cid:
        return []

    params: dict[str, str] = {"match[type]": "indicator", "limit": str(int(limit))}
    if added_after:
        params["added_after"] = added_after
    objects_url = urljoin(api_root, f"collections/{cid}/objects/") + ("?" + urlencode(params))
    raw = http_get(
        objects_url,
        headers=_taxii_headers(token=token, username=username, password=password),
        timeout_s=25.0,
        max_attempts=4,
        cache_ttl_s=10 * 60,
        rate_limit_per_s=1.0,
        deadline_s=deadline_s,
    ).decode("utf-8", errors="ignore")
    try:
        parsed = json.loads(raw)
    except ValueError as exc:
        _record_parse_failure(errors, location=objects_url, error=f"response is not JSON: {exc}")
        return []
    if not isinstance(parsed, dict) or not isinstance(parsed.get("objects"), list):
        _record_parse_failure(
            errors,
            location=objects_url,
            error="response is not a STIX bundle with an objects array",
        )
        return []
    return parse_stix_bundle_for_iocs(parsed, location=objects_url)


def _record_parse_failure(errors: list[str] | None, *, location: str, error: str) -> None:
    """Record a feed body that could not be parsed instead of mining it as text."""
    message = f"{location}: {error}"
    if errors is not None:
        errors.append(message)
    from dfs.core.logging import get_logger

    get_logger().warning("ioc_feed_parse_failed", location=location, error=error)


def evaluate_composite_iocs(matches: list[IocMatch], rules: list[dict[str, Any]]) -> list[IocMatch]:
    out: list[IocMatch] = []
    for rule in rules:
        if not isinstance(rule, dict):
            continue
        conditions = rule.get("conditions")
        if not isinstance(conditions, list) or not conditions:
            continue
        operator = str(rule.get("operator") or "and").strip().lower()
        matched_sets: list[list[IocMatch]] = []
        for condition in conditions:
            if not isinstance(condition, dict):
                matched_sets.append([])
                continue
            matched_sets.append(
                [match for match in matches if _condition_matches(match, condition)]
            )
        success = all(matched_sets) if operator == "and" else any(matched_sets)
        if not success:
            continue
        matched_items = [match for bucket in matched_sets for match in bucket]
        if not matched_items:
            continue
        label = str(rule.get("name") or f"composite_{operator}")
        confidence_boost = float(rule.get("confidence_boost") or 0.0)
        base_confidence = sum(item.confidence for item in matched_items) / len(matched_items)
        out.append(
            IocMatch(
                ioc=label,
                kind=f"composite_{operator}",
                location=str(rule.get("location") or "composite-rule"),
                confidence=min(0.99, round(base_confidence + confidence_boost, 3)),
                evidence=tuple(sorted({item.ioc for item in matched_items})),
            )
        )
    return out


def _iter_text_fragments(data: Any, *, location: str) -> list[tuple[str, str]]:
    if isinstance(data, dict):
        out: list[tuple[str, str]] = []
        for key, value in data.items():
            child = f"{location}.{key}" if location else str(key)
            out.extend(_iter_text_fragments(value, location=child))
        return out
    if isinstance(data, list):
        out = []
        for index, item in enumerate(data):
            out.extend(_iter_text_fragments(item, location=f"{location}[{index}]"))
        return out
    if data is None:
        return []
    return [(location, str(data))]


def _append_match(out: list[IocMatch], seen: set[tuple[str, str, str]], match: IocMatch) -> None:
    key = (match.kind, match.ioc.lower(), match.location)
    if key in seen:
        return
    seen.add(key)
    out.append(match)


def _confidence_for_match(kind: str, location: str) -> float:
    base = {"sha256": 0.95, "url": 0.82, "ipv4": 0.74, "domain": 0.66}.get(kind, 0.5)
    lowered = location.lower()
    if any(token in lowered for token in ("hash", "indicator", "artifact", "ioc", "pattern")):
        base += 0.08
    if kind == "domain" and any(token in lowered for token in ("domain", "host", "fqdn")):
        base += 0.08
    if kind == "url" and "url" in lowered:
        base += 0.08
    if kind == "ipv4" and any(token in lowered for token in ("ip", "address", "remote")):
        base += 0.08
    return min(0.99, round(base, 3))


def _condition_matches(match: IocMatch, condition: dict[str, Any]) -> bool:
    kind = str(condition.get("kind") or "").strip().lower()
    if kind and match.kind != kind:
        return False
    value = str(condition.get("ioc") or condition.get("value") or "").strip()
    if value and match.ioc != value:
        return False
    pattern = str(condition.get("pattern") or "").strip()
    if pattern and not re.search(pattern, match.ioc):
        return False
    min_conf = condition.get("min_confidence")
    if min_conf is not None and match.confidence < float(min_conf):
        return False
    return True


def _is_valid_ipv4(value: str) -> bool:
    try:
        ipaddress.IPv4Address(value)
    except Exception:
        return False
    return True


def _stix_boolean_operator(pattern: str) -> str | None:
    upper = (pattern or "").upper()
    if " AND " in upper:
        return "AND"
    if " OR " in upper:
        return "OR"
    return None
