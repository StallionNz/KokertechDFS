"""Text-mined DNS must not claim more than the text says.

``extract_dns_records`` paired the first ``answer=`` found anywhere in a text with
every ``qname=`` in it, read file names as hostnames, and stopped at 150 records
without telling anyone (scan F-4, F-6). In a report whose product is a defensible
claim about bytes, each of those is fabricated or withheld evidence.
"""

from __future__ import annotations

import pathlib

from dfs.modules.network._pcap_dns import (
    extract_dns_records,
    extract_dns_records_with_status,
    summarize_dns_records,
)


def test_an_answer_is_not_shared_with_a_query_it_was_not_next_to() -> None:
    texts = ["qname=a.example\nqname=b.example\nanswer=10.0.0.1"]

    records = extract_dns_records(texts)

    assert [record["query"] for record in records] == ["a.example", "b.example"]
    assert all(record["answer"] is None for record in records)


def test_an_answer_on_the_same_line_is_attributed() -> None:
    records = extract_dns_records(["dns query auth.example.com answer 192.0.2.4"])

    assert records == [{"query": "auth.example.com", "answer": "192.0.2.4", "source": "text"}]


def test_a_file_name_is_not_a_hostname() -> None:
    records = extract_dns_records(["config.json main.py libfoo.so AndroidManifest.xml"])

    assert records == []


def test_a_hostname_survives_the_sweep() -> None:
    records = extract_dns_records(["contact example.test or www.example.com today"])

    assert {record["query"] for record in records} == {"example.test", "www.example.com"}


def test_a_host_found_by_a_hint_is_not_emitted_again_unanswered() -> None:
    records = extract_dns_records(["query a.example\nvisited a.example later"])

    assert records == [{"query": "a.example", "answer": None, "source": "text"}]


def test_the_cap_is_reported_with_the_count_it_dropped() -> None:
    text = "\n".join(f"qname=host{index}.example" for index in range(200))

    extraction = extract_dns_records_with_status([text])

    assert len(extraction.records) == 150
    assert extraction.truncated is True
    assert extraction.dropped_count == 50
    # The lossy helper keeps its signature; the count is what reports read.
    assert len(extract_dns_records([text])) == 150


def test_the_summary_reports_the_total_not_the_cap() -> None:
    text = "\n".join(f"qname=host{index}.example" for index in range(200))
    extraction = extract_dns_records_with_status([text])

    summary = summarize_dns_records(
        extraction.records,
        truncated=extraction.truncated,
        dropped_count=extraction.dropped_count,
    )

    assert summary["truncated"] is True
    assert summary["dropped_count"] == 50
    assert summary["returned_count"] == 150
    assert summary["query_count"] == 200


def test_an_uncapped_result_says_so() -> None:
    summary = summarize_dns_records([{"query": "a.example", "answer": None}])

    assert summary["truncated"] is False
    assert summary["dropped_count"] == 0
    assert summary["query_count"] == 1
    assert summary["returned_count"] == 1


def test_the_parser_carries_the_cap_into_its_dns_summary(tmp_path: pathlib.Path) -> None:
    from dfs.modules.network.parser import analyze_pcap

    capture = tmp_path / "busy.pcap"
    capture.write_text(
        "\n".join(f"qname=host{index}.example" for index in range(200)), encoding="utf-8"
    )

    out = analyze_pcap(capture)

    assert out["dns"]["truncated"] is True
    assert out["dns"]["dropped_count"] == 50
