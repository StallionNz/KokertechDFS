from __future__ import annotations

import json
import pathlib
import sys
from collections import Counter
from importlib import import_module
from typing import Any, cast

from dfs.core.exceptions import DfsError
from dfs.core.logging import get_logger
from dfs.modules.network._pcap_dns import (
    extract_dns_records_with_status,
    summarize_dns_records,
)
from dfs.modules.network._pcap_http import (
    extract_http_requests,
    extract_http_responses,
    summarize_http_requests,
)
from dfs.modules.network._pcap_tls import extract_tls_metadata


class NetworkParseError(DfsError):
    pass


log = get_logger()


def parse_ipv4_header(packet_bytes: bytes) -> dict[str, Any]:
    try:
        import dfs.dfs_core as dfs_core
    except ImportError as e:
        raise NetworkParseError("dfs_core extension is not available") from e
    out = dfs_core.parse_ipv4_header_json(packet_bytes)
    return cast(dict[str, Any], json.loads(out))


#: Captures above this size are not read into memory whole. A 30-minute Wi-Fi
#: capture is routinely several GB, and reading it as one ``bytes`` plus one
#: decoded ``str`` was enough to exhaust a laptop before any packet was parsed.
_RAW_TEXT_SCAN_LIMIT_BYTES = 64 * 1024 * 1024


def _raw_file_texts(path: pathlib.Path) -> list[str]:
    """Return the capture's raw bytes decoded as text, when that is affordable.

    shortcut: files larger than :data:`_RAW_TEXT_SCAN_LIMIT_BYTES` skip this
    scan. Packet text still comes from the native reader and the scapy fallback;
    only the "the file happens to contain HTTP strings" shortcut is dropped, and
    a bounded read is what keeps a multi-GB capture from exhausting memory.
    """
    try:
        size = path.stat().st_size
    except OSError:
        return []
    if size > _RAW_TEXT_SCAN_LIMIT_BYTES:
        log.info(
            "pcap_raw_text_scan_skipped",
            pcap=str(path),
            size_bytes=size,
            limit_bytes=_RAW_TEXT_SCAN_LIMIT_BYTES,
        )
        return []
    return [path.read_bytes().decode("utf-8", errors="ignore")]


def _raw_text_scan_skipped(path: pathlib.Path) -> bool:
    """Return True when :func:`_raw_file_texts` will skip *path* on size."""
    try:
        return path.stat().st_size > _RAW_TEXT_SCAN_LIMIT_BYTES
    except OSError:
        return False


def analyze_pcap(path: pathlib.Path) -> dict[str, Any]:
    texts = _raw_file_texts(path)
    # Whether the file-wide text shortcut ran. Normally it is redundant: the
    # packet readers hand over the payload texts anyway. It is the only source
    # for a link type neither reader decodes (the native reader reports the
    # packets, extracts no text, and the scapy fallback is skipped because
    # packets were counted), so a skipped scan there is the difference between
    # "no endpoints in this capture" and "endpoints never looked for".
    text_scan = "skipped" if _raw_text_scan_skipped(path) else "scanned"
    protocols: Counter[str] = Counter()
    ports: Counter[str] = Counter()
    connection_edges: dict[tuple[str, str, str, int | None, int | None], dict[str, Any]] = {}
    total_packets: int | None = None
    dns_records: list[dict[str, Any]] = []
    native_success = False
    # Both parse routes used to fail into the log only, so a file that is not a
    # capture produced a payload indistinguishable from an empty one (scan F-6).
    parse_errors: list[str] = []
    try:
        import dfs.dfs_core as dfs_core

        native_res = dfs_core.analyze_pcap_native(str(path))
        data = json.loads(native_res)
        total_packets = int(data["total_packets"])
        for p, count in data["protocols"].items():
            protocols[p] = int(count)
        for port_str, count in data["ports"].items():
            ports[port_str] = int(count)
        for record in data["dns_records"]:
            dns_records.append(record)
        for text in data["texts"]:
            if text.strip() and text not in texts:
                texts.append(text)
        for edge in data["connection_edges"]:
            src = edge["src"]
            dst = edge["dst"]
            proto = edge["protocol"]
            sport = edge["source_port"]
            dport = edge["dest_port"]
            key = (src or "unknown", dst or "unknown", proto, sport, dport)
            bucket = connection_edges.setdefault(
                key,
                {
                    "src": src,
                    "dst": dst,
                    "protocol": proto,
                    "source_port": sport,
                    "dest_port": dport,
                    "packet_count": 0,
                    "byte_count": 0,
                },
            )
            bucket["packet_count"] += int(edge["packet_count"])
            bucket["byte_count"] += int(edge["byte_count"])
        # A native parse that reports zero packets means the Rust reader could
        # not decode this capture flavor (e.g. some pcapng variants): treat it
        # as a failure so the scapy fallback still runs.
        native_success = (total_packets or 0) > 0
        if not native_success:
            log.warning("pcap_native_parse_empty_falling_back", pcap=str(path))
    except Exception as e:
        log.warning("pcap_native_parse_failed_falling_back", exc_info=True, pcap=str(path))
        parse_errors.append(f"native parser: {type(e).__name__}: {e}")

    if not native_success:
        try:
            scapy = sys.modules.get("scapy.all") or import_module("scapy.all")

            DNS = getattr(scapy, "DNS", None)
            IP = getattr(scapy, "IP", None)
            IPv6 = getattr(scapy, "IPv6", None)
            Raw = getattr(scapy, "Raw", None)
            TCP = getattr(scapy, "TCP", None)
            UDP = getattr(scapy, "UDP", None)
            rdpcap = getattr(scapy, "rdpcap", None)
            pcap_reader = getattr(scapy, "PcapReader", None)

            def _record_packet(pkt: Any) -> None:
                nonlocal total_packets
                total_packets = (total_packets or 0) + 1
                payload_length = _packet_size(pkt, Raw=Raw)
                src, dst = _packet_hosts(pkt, IP=IP, IPv6=IPv6)
                if _has_layer(pkt, TCP):
                    protocols["tcp"] += 1
                    sport = int(getattr(pkt[TCP], "sport", 0) or 0)
                    dport = int(getattr(pkt[TCP], "dport", 0) or 0)
                    ports[str(dport)] += 1
                    _accumulate_edge(
                        connection_edges, src, dst, "tcp", sport, dport, payload_length
                    )
                elif _has_layer(pkt, UDP):
                    protocols["udp"] += 1
                    sport = int(getattr(pkt[UDP], "sport", 0) or 0)
                    dport = int(getattr(pkt[UDP], "dport", 0) or 0)
                    ports[str(dport)] += 1
                    _accumulate_edge(
                        connection_edges, src, dst, "udp", sport, dport, payload_length
                    )
                elif src or dst:
                    protocols["ip"] += 1
                    _accumulate_edge(connection_edges, src, dst, "ip", None, None, payload_length)
                if _has_layer(pkt, DNS):
                    dns_records.extend(_dns_records_from_packet(pkt[DNS]))
                if _has_layer(pkt, Raw):
                    try:
                        text = bytes(pkt[Raw].load).decode("utf-8", errors="ignore")
                    except (AttributeError, TypeError, ValueError):
                        text = ""
                    if text.strip():
                        texts.append(text)

            total_packets = 0
            if pcap_reader is not None:
                # Streamed: ``rdpcap`` returns every packet as an object at once,
                # which a multi-GB capture cannot afford.
                with pcap_reader(str(path)) as stream:
                    for pkt in stream:
                        _record_packet(pkt)
            elif rdpcap is not None:
                for pkt in rdpcap(str(path)):
                    _record_packet(pkt)
            else:
                raise AttributeError("scapy provides neither PcapReader nor rdpcap")
        except ModuleNotFoundError as exc:
            # Reached whenever the native reader did not corroborate any packets,
            # including the flavors it reports as zero packets rather than
            # raising. Without a fallback an empty capture and an undecodable one
            # look the same, so the outcome is "failed", not "empty".
            parse_errors.append(f"no fallback parser is installed to read this capture: {exc}")
        except Exception as exc:
            log.warning("pcap_deep_parse_failed", exc_info=True, pcap=str(path))
            parse_errors.append(f"scapy fallback: {type(exc).__name__}: {exc}")

    text_dns = extract_dns_records_with_status(texts)
    seen_dns = {
        (str(item.get("query") or ""), str(item.get("answer") or "")) for item in dns_records
    }
    for record in text_dns.records:
        key = (str(record.get("query") or ""), str(record.get("answer") or ""))
        if key in seen_dns:
            continue
        seen_dns.add(key)
        dns_records.append(record)
    http_requests = extract_http_requests(texts)
    http_responses = extract_http_responses(texts)
    tls = extract_tls_metadata(texts)
    hosts = sorted(
        {edge["src"] for edge in connection_edges.values() if edge.get("src")}
        | {edge["dst"] for edge in connection_edges.values() if edge.get("dst")}
        | {str(item.get("host") or "") for item in http_requests if str(item.get("host") or "")}
        | set(str(item) for item in (tls.get("server_names") or []) if str(item))
    )
    # The outcome is a statement about the capture, not about the text mining
    # that runs on every input: packets read means it parsed, no packets and no
    # error means a genuinely empty capture, and no packets plus an error means
    # the file could not be read as a capture at all.
    packet_count = total_packets or 0
    if packet_count > 0:
        status = "ok"
    elif parse_errors:
        status = "failed"
    else:
        status = "empty"
    return {
        "pcap": str(path),
        "status": status,
        "error": "; ".join(parse_errors) if parse_errors else None,
        "text_scan": text_scan,
        "texts": texts[:50],
        "total_packets": total_packets,
        "protocols": dict(sorted(protocols.items())),
        "top_ports": [{"name": name, "count": count} for name, count in ports.most_common(8)],
        "dns": summarize_dns_records(
            dns_records, truncated=text_dns.truncated, dropped_count=text_dns.dropped_count
        ),
        "http": summarize_http_requests(http_requests, http_responses),
        "tls": tls,
        "hosts": hosts[:50],
        "connections": _summarize_connections(list(connection_edges.values())),
    }


def _packet_hosts(pkt: Any, *, IP: Any, IPv6: Any) -> tuple[str | None, str | None]:
    if _has_layer(pkt, IP):
        return str(getattr(pkt[IP], "src", None) or "") or None, str(
            getattr(pkt[IP], "dst", None) or ""
        ) or None
    if _has_layer(pkt, IPv6):
        return str(getattr(pkt[IPv6], "src", None) or "") or None, str(
            getattr(pkt[IPv6], "dst", None) or ""
        ) or None
    return None, None


def _has_layer(pkt: Any, layer: Any) -> bool:
    if layer is None:
        return False
    try:
        return bool(pkt.haslayer(layer))
    except (AttributeError, TypeError, ValueError):
        return False


def _packet_size(pkt: Any, *, Raw: Any) -> int:
    try:
        return len(bytes(pkt))
    except (TypeError, ValueError):
        if _has_layer(pkt, Raw):
            payload = getattr(pkt[Raw], "load", b"")
            if isinstance(payload, str):
                return len(payload.encode("utf-8", errors="ignore"))
            if isinstance(payload, (bytes, bytearray)):
                return len(payload)
        return 0


def _accumulate_edge(
    edges: dict[tuple[str, str, str, int | None, int | None], dict[str, Any]],
    src: str | None,
    dst: str | None,
    protocol: str,
    sport: int | None,
    dport: int | None,
    size_bytes: int,
) -> None:
    key = (src or "unknown", dst or "unknown", protocol, sport, dport)
    bucket = edges.setdefault(
        key,
        {
            "src": src,
            "dst": dst,
            "protocol": protocol,
            "source_port": sport,
            "dest_port": dport,
            "packet_count": 0,
            "byte_count": 0,
        },
    )
    bucket["packet_count"] += 1
    bucket["byte_count"] += int(size_bytes)


def _dns_field_packets(value: Any) -> list[Any]:
    """Normalize a scapy DNS qd/an/ns/ar field to a list of packets.

    scapy < 2.7 exposed ``qd``/``an`` as single packets; scapy >= 2.7 wraps
    them in PacketListField(s), so attribute access must handle both shapes.
    """
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    try:
        return list(value)
    except TypeError:
        return [value]


def _dns_records_from_packet(layer: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for question in _dns_field_packets(getattr(layer, "qd", None)):
        qname = getattr(question, "qname", b"")
        query = (
            qname.decode("utf-8", errors="ignore").strip(".")
            if isinstance(qname, (bytes, bytearray))
            else str(qname).strip(".")
        )
        if query:
            out.append({"query": query.lower(), "answer": None, "source": "scapy"})
    for answer in _dns_field_packets(getattr(layer, "an", None)):
        rrname = getattr(answer, "rrname", b"")
        rdata = getattr(answer, "rdata", None)
        query = (
            rrname.decode("utf-8", errors="ignore").strip(".")
            if isinstance(rrname, (bytes, bytearray))
            else str(rrname).strip(".")
        )
        resolved = str(rdata).strip() if rdata is not None else None
        if query:
            out.append({"query": query.lower(), "answer": resolved or None, "source": "scapy"})
    return out


def _summarize_connections(edges: list[dict[str, Any]]) -> dict[str, Any]:
    destination_counts = Counter(
        str(item.get("dst") or "") for item in edges if str(item.get("dst") or "")
    )
    nodes = sorted(
        {str(item.get("src") or "") for item in edges if str(item.get("src") or "")}
        | {str(item.get("dst") or "") for item in edges if str(item.get("dst") or "")}
    )
    ranked = sorted(
        edges,
        key=lambda item: (
            -int(item.get("packet_count") or 0),
            -int(item.get("byte_count") or 0),
            str(item.get("dst") or ""),
        ),
    )
    return {
        "node_count": len(nodes),
        "edge_count": len(edges),
        "nodes": nodes[:25],
        "top_destinations": [
            {"name": name, "count": count} for name, count in destination_counts.most_common(8)
        ],
        "edges": ranked[:25],
    }
