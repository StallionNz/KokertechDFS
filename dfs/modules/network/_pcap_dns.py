"""Text-mined DNS records from capture payloads and plain-text logs.

Three rules keep the mined records honest, because a report built on them claims
they were observed on the wire:

* an answer is attributed only to a query on the **same line** — the miner used to
  apply the first answer found anywhere in the text to every query in it (F-4);
* the domain sweep only accepts a hostname whose last label is a plausible
  top-level domain, so ``config.json`` and ``libfoo.so`` are not hosts (F-4);
* a query found by an explicit hint is not emitted a second time unanswered by the
  sweep.

The record cap is reported rather than silent: :func:`extract_dns_records_with_status`
carries ``truncated`` and ``dropped_count`` for callers that store a summary
(F-6). :func:`extract_dns_records` stays the lossy form for callers that only want
the findings.
"""

from __future__ import annotations

import dataclasses
import re
from collections import Counter
from typing import Any

_DNS_HINT = re.compile(r"(?i)(?:qname|query|question|dns)[:=\s]+([a-zA-Z0-9._-]+\.[a-zA-Z]{2,})")
_DOMAIN = re.compile(r"\b[a-zA-Z0-9._-]+\.[a-zA-Z]{2,}\b")
_DNS_ANSWER = re.compile(r"(?i)(?:answer|resolved|address)[:=\s]+([a-zA-Z0-9._:-]+)")

#: Top-level labels a swept (unanchored) match may carry. The sweep sees every
#: dotted token in a payload, so without this list ``main.py`` and ``Web Data.bak``
#: became "hostnames an app contacted". Explicit ``qname=``/``query=`` hits are not
#: filtered: there the text itself says the token is a hostname.
_PUBLIC_SUFFIXES = frozenset(
    {
        "com",
        "net",
        "org",
        "edu",
        "gov",
        "mil",
        "int",
        "io",
        "dev",
        "app",
        "ai",
        "co",
        "me",
        "tv",
        "cloud",
        "info",
        "biz",
        "xyz",
        "online",
        "site",
        "tech",
        "store",
        "blog",
        "shop",
        "pro",
        "plus",
        "live",
        "news",
        "media",
        "email",
        "design",
        "studio",
        "digital",
        "agency",
        "solutions",
        "services",
        "systems",
        "network",
        "software",
        "tools",
        "world",
        "today",
        "space",
        "fun",
        "icu",
        "top",
        "vip",
        "win",
        "link",
        "kim",
        "men",
        "click",
        "work",
        "asia",
        "mobi",
        "name",
        "travel",
        "jobs",
        "cat",
        "tel",
        "museum",
        "aero",
        "coop",
        "arpa",
        "test",
        "local",
        "lan",
        "internal",
        "corp",
        "home",
        "lab",
        "box",
    }
)

#: Records one text-mining pass may return. The count that was dropped is reported
#: beside it, so a busy capture cannot read as a quiet one.
_DNS_RECORD_CAP = 150


@dataclasses.dataclass(frozen=True)
class DnsExtraction:
    """The records mined from text, and whether the cap withheld any."""

    records: list[dict[str, Any]]
    truncated: bool = False
    dropped_count: int = 0


def extract_dns_records_with_status(texts: list[str]) -> DnsExtraction:
    """Return the mined DNS records plus whether the cap withheld any.

    Answers are attributed per line, an unanchored domain sweep only accepts a
    plausible hostname, and every query is emitted once.
    """
    records: list[dict[str, Any]] = []
    seen: set[tuple[str, str | None]] = set()
    recorded: set[str] = set()

    for text in texts:
        for line in text.splitlines() or [text]:
            answers = [match.group(1).strip() for match in _DNS_ANSWER.finditer(line)]
            answer = answers[0] if answers else None
            for match in _DNS_HINT.finditer(line):
                query = _normalize(match.group(1))
                if not query:
                    continue
                key = (query, answer)
                if key in seen:
                    continue
                seen.add(key)
                recorded.add(query)
                records.append({"query": query, "answer": answer, "source": "text"})
        for match in _DOMAIN.finditer(text):
            query = _normalize(match.group(0))
            if not query or query.startswith("http") or query in recorded:
                continue
            if not _is_public_hostname(query):
                continue
            seen.add((query, None))
            recorded.add(query)
            records.append({"query": query, "answer": None, "source": "text"})

    dropped = max(len(records) - _DNS_RECORD_CAP, 0)
    return DnsExtraction(
        records=records[:_DNS_RECORD_CAP], truncated=bool(dropped), dropped_count=dropped
    )


def extract_dns_records(texts: list[str]) -> list[dict[str, Any]]:
    """Return the mined DNS records, dropping the cap information."""
    return extract_dns_records_with_status(texts).records


def extract_dns_queries(texts: list[str]) -> list[str]:
    return [
        str(item.get("query") or "")
        for item in extract_dns_records(texts)
        if str(item.get("query") or "")
    ]


def summarize_dns_records(
    records: list[dict[str, Any]],
    *,
    truncated: bool = False,
    dropped_count: int = 0,
) -> dict[str, Any]:
    """Summarize the records, keeping the cap visible beside the counts.

    ``query_count`` is the number observed, including records the cap withheld;
    ``returned_count`` is what the ``records`` list actually holds. ``truncated``
    and ``dropped_count`` describe the text-mining pass.
    """
    domains = [str(item.get("query") or "") for item in records if str(item.get("query") or "")]
    answers = [str(item.get("answer") or "") for item in records if str(item.get("answer") or "")]
    counts = Counter(domains)
    answer_counts = Counter(answers)
    dropped = int(dropped_count) if truncated else 0
    return {
        "query_count": len(domains) + dropped,
        "returned_count": len(domains),
        "truncated": bool(truncated),
        "dropped_count": dropped,
        "unique_domain_count": len(set(domains)),
        "answer_count": len(answers),
        "top_domains": [{"name": name, "count": count} for name, count in counts.most_common(8)],
        "top_answers": [
            {"name": name, "count": count} for name, count in answer_counts.most_common(8)
        ],
        "domains": sorted(set(domains))[:25],
        "records": records[:25],
    }


def summarize_dns_queries(domains: list[str]) -> dict[str, Any]:
    return summarize_dns_records(
        [{"query": domain, "answer": None, "source": "summary"} for domain in domains]
    )


def _is_public_hostname(value: str) -> bool:
    """Return True when *value* ends in a plausible top-level label.

    The sweep sees every dotted token, so the last label is the only cheap signal
    that separates ``api.example.com`` from ``build.gradle``.
    """
    host = value.strip(".")
    if "." not in host:
        return False
    label = host.rsplit(".", 1)[-1].lower()
    return label in _PUBLIC_SUFFIXES


def _normalize(value: str) -> str:
    return value.strip().strip(".").lower()
