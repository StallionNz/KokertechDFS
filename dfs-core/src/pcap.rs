use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use serde::Serialize;
use serde_json::json;
use std::collections::HashMap;
use std::fs::File;
use std::io::Read;

const MAX_PCAP_BYTES: u64 = 256 * 1024 * 1024;
const MAX_NATIVE_PACKETS: usize = 250_000;
const MAX_PACKET_BYTES: usize = 16 * 1024 * 1024;

#[derive(Serialize)]
struct ConnectionEdge {
    src: String,
    dst: String,
    protocol: String,
    source_port: Option<u16>,
    dest_port: Option<u16>,
    packet_count: u64,
    byte_count: u64,
}

#[derive(Debug)]
#[allow(dead_code)]
struct ParsedPacket {
    src_ip: String,
    dst_ip: String,
    protocol: String,
    sport: Option<u16>,
    dport: Option<u16>,
    payload_len: usize,
    raw_payload: Vec<u8>,
    dns_query: Option<String>,
    dns_answer: Option<String>,
}

fn parse_dns_qname_local(buf: &[u8], mut off: usize) -> Option<(String, usize)> {
    let mut labels = Vec::new();
    for _ in 0..50 {
        let len = *buf.get(off)? as usize;
        off += 1;
        if len == 0 {
            return Some((labels.join("."), off));
        }
        if len & 0xC0 != 0 {
            return Some((labels.join("."), off + 1));
        }
        let part = buf.get(off..off + len)?;
        off += len;
        labels.push(String::from_utf8_lossy(part).to_string());
    }
    None
}

fn parse_dns(dns_payload: &[u8]) -> Option<(Option<String>, Option<String>)> {
    if dns_payload.len() < 12 {
        return None;
    }
    let qdcount = u16::from_be_bytes([dns_payload[4], dns_payload[5]]) as usize;
    let ancount = u16::from_be_bytes([dns_payload[6], dns_payload[7]]) as usize;
    let mut off = 12;
    let mut qname = None;
    let mut answer = None;

    if qdcount > 0 {
        if let Some((name, next_off)) = parse_dns_qname_local(dns_payload, off) {
            qname = Some(name);
            off = next_off + 4;
        }
    }

    if ancount > 0 && off < dns_payload.len() {
        if let Some(first_byte) = dns_payload.get(off) {
            if first_byte & 0xC0 == 0xC0 {
                off += 2;
            } else if let Some((_, next_off)) = parse_dns_qname_local(dns_payload, off) {
                off = next_off;
            }
        }
        if off + 10 <= dns_payload.len() {
            let atype = u16::from_be_bytes([dns_payload[off], dns_payload[off + 1]]);
            let rdlength =
                u16::from_be_bytes([dns_payload[off + 8], dns_payload[off + 9]]) as usize;
            off += 10;
            if atype == 1 && rdlength == 4 && off + 4 <= dns_payload.len() {
                answer = Some(format!(
                    "{}.{}.{}.{}",
                    dns_payload[off],
                    dns_payload[off + 1],
                    dns_payload[off + 2],
                    dns_payload[off + 3]
                ));
            } else if atype == 5 && off + rdlength <= dns_payload.len() {
                if let Some((cname, _)) = parse_dns_qname_local(dns_payload, off) {
                    answer = Some(cname);
                }
            }
        }
    }

    Some((qname, answer))
}

fn parse_ipv4(ip_data: &[u8]) -> Option<ParsedPacket> {
    if ip_data.len() < 20 {
        return None;
    }
    if ip_data[0] >> 4 != 4 {
        return None;
    }
    let ihl = (ip_data[0] & 0x0f) as usize * 4;
    if ihl < 20 {
        return None;
    }
    let proto = ip_data[9];
    let src = format!(
        "{}.{}.{}.{}",
        ip_data[12], ip_data[13], ip_data[14], ip_data[15]
    );
    let dst = format!(
        "{}.{}.{}.{}",
        ip_data[16], ip_data[17], ip_data[18], ip_data[19]
    );
    if ip_data.len() < ihl {
        return None;
    }

    let payload = &ip_data[ihl..];
    let mut sport = None;
    let mut dport = None;
    let mut protocol = "ip".to_string();
    let mut dns_query = None;
    let mut dns_answer = None;

    if proto == 6 && payload.len() >= 20 {
        protocol = "tcp".to_string();
        sport = Some(u16::from_be_bytes([payload[0], payload[1]]));
        dport = Some(u16::from_be_bytes([payload[2], payload[3]]));
        let data_off = ((payload[12] >> 4) as usize) * 4;
        if data_off < 20 {
            return None;
        }
        if payload.len() >= data_off {
            let tcp_payload = &payload[data_off..];
            return Some(ParsedPacket {
                src_ip: src,
                dst_ip: dst,
                protocol,
                sport,
                dport,
                payload_len: tcp_payload.len(),
                raw_payload: tcp_payload.to_vec(),
                dns_query,
                dns_answer,
            });
        }
    } else if proto == 17 && payload.len() >= 8 {
        protocol = "udp".to_string();
        sport = Some(u16::from_be_bytes([payload[0], payload[1]]));
        dport = Some(u16::from_be_bytes([payload[2], payload[3]]));
        let udp_len = u16::from_be_bytes([payload[4], payload[5]]) as usize;
        let udp_payload = if payload.len() >= 8 {
            let end = std::cmp::min(
                payload.len(),
                if udp_len >= 8 { udp_len } else { payload.len() },
            );
            &payload[8..end]
        } else {
            &[]
        };

        if sport == Some(53) || dport == Some(53) {
            if let Some((q, a)) = parse_dns(udp_payload) {
                dns_query = q;
                dns_answer = a;
            }
        }

        return Some(ParsedPacket {
            src_ip: src,
            dst_ip: dst,
            protocol,
            sport,
            dport,
            payload_len: udp_payload.len(),
            raw_payload: udp_payload.to_vec(),
            dns_query,
            dns_answer,
        });
    }

    Some(ParsedPacket {
        src_ip: src,
        dst_ip: dst,
        protocol,
        sport,
        dport,
        payload_len: payload.len(),
        raw_payload: payload.to_vec(),
        dns_query,
        dns_answer,
    })
}

fn parse_ipv6(ip_data: &[u8]) -> Option<ParsedPacket> {
    if ip_data.len() < 40 {
        return None;
    }
    if ip_data[0] >> 4 != 6 {
        return None;
    }
    let next_header = ip_data[6];
    let mut src = String::new();
    for i in 0..8 {
        src.push_str(&format!(
            "{:x}",
            u16::from_be_bytes([ip_data[8 + i * 2], ip_data[9 + i * 2]])
        ));
        if i < 7 {
            src.push(':');
        }
    }
    let mut dst = String::new();
    for i in 0..8 {
        dst.push_str(&format!(
            "{:x}",
            u16::from_be_bytes([ip_data[24 + i * 2], ip_data[25 + i * 2]])
        ));
        if i < 7 {
            dst.push(':');
        }
    }

    let payload = &ip_data[40..];
    let mut sport = None;
    let mut dport = None;
    let mut protocol = "ipv6".to_string();
    let mut dns_query = None;
    let mut dns_answer = None;

    if next_header == 6 && payload.len() >= 20 {
        protocol = "tcp".to_string();
        sport = Some(u16::from_be_bytes([payload[0], payload[1]]));
        dport = Some(u16::from_be_bytes([payload[2], payload[3]]));
        let data_off = ((payload[12] >> 4) as usize) * 4;
        if data_off < 20 {
            return None;
        }
        if payload.len() >= data_off {
            let tcp_payload = &payload[data_off..];
            return Some(ParsedPacket {
                src_ip: src,
                dst_ip: dst,
                protocol,
                sport,
                dport,
                payload_len: tcp_payload.len(),
                raw_payload: tcp_payload.to_vec(),
                dns_query,
                dns_answer,
            });
        }
    } else if next_header == 17 && payload.len() >= 8 {
        protocol = "udp".to_string();
        sport = Some(u16::from_be_bytes([payload[0], payload[1]]));
        dport = Some(u16::from_be_bytes([payload[2], payload[3]]));
        let udp_len = u16::from_be_bytes([payload[4], payload[5]]) as usize;
        let udp_payload = if payload.len() >= 8 {
            let end = std::cmp::min(
                payload.len(),
                if udp_len >= 8 { udp_len } else { payload.len() },
            );
            &payload[8..end]
        } else {
            &[]
        };

        if sport == Some(53) || dport == Some(53) {
            if let Some((q, a)) = parse_dns(udp_payload) {
                dns_query = q;
                dns_answer = a;
            }
        }

        return Some(ParsedPacket {
            src_ip: src,
            dst_ip: dst,
            protocol,
            sport,
            dport,
            payload_len: udp_payload.len(),
            raw_payload: udp_payload.to_vec(),
            dns_query,
            dns_answer,
        });
    }

    Some(ParsedPacket {
        src_ip: src,
        dst_ip: dst,
        protocol,
        sport,
        dport,
        payload_len: payload.len(),
        raw_payload: payload.to_vec(),
        dns_query,
        dns_answer,
    })
}

fn parse_packet_data(packet: &[u8], link_type: u32) -> Option<ParsedPacket> {
    let ip_offset;
    if link_type == 1 {
        if packet.len() < 14 {
            return None;
        }
        let mut ethertype = u16::from_be_bytes([packet[12], packet[13]]);
        if ethertype == 0x8100 {
            if packet.len() < 18 {
                return None;
            }
            ethertype = u16::from_be_bytes([packet[16], packet[17]]);
            ip_offset = 18;
        } else {
            ip_offset = 14;
        }
        if ethertype == 0x0800 {
            parse_ipv4(&packet[ip_offset..])
        } else if ethertype == 0x86dd {
            parse_ipv6(&packet[ip_offset..])
        } else {
            None
        }
    } else if link_type == 12 || link_type == 14 || link_type == 101 {
        if packet.is_empty() {
            return None;
        }
        let ver = packet[0] >> 4;
        if ver == 4 {
            parse_ipv4(packet)
        } else if ver == 6 {
            parse_ipv6(packet)
        } else {
            None
        }
    } else if link_type == 0 {
        if packet.len() < 4 {
            return None;
        }
        let family = u32::from_ne_bytes([packet[0], packet[1], packet[2], packet[3]]);
        let ver = packet.get(4).map(|&b| b >> 4).unwrap_or(0);
        if family == 2 || ver == 4 {
            parse_ipv4(&packet[4..])
        } else if family == 24 || family == 28 || family == 30 || ver == 6 {
            parse_ipv6(&packet[4..])
        } else {
            None
        }
    } else {
        None
    }
}

struct PcapReader<'a> {
    data: &'a [u8],
    offset: usize,
    link_type: u32,
    is_swapped: bool,
}

impl<'a> PcapReader<'a> {
    pub fn new(data: &'a [u8]) -> Option<Self> {
        if data.len() < 24 {
            return None;
        }
        let magic = u32::from_be_bytes([data[0], data[1], data[2], data[3]]);
        let mut is_swapped = false;
        let link_type;

        if magic == 0xa1b2c3d4 || magic == 0xa1b23c4d {
            link_type = u32::from_be_bytes([data[20], data[21], data[22], data[23]]);
        } else if magic == 0xd4c3b2a1 || magic == 0x4d3cb2a1 {
            is_swapped = true;
            link_type = u32::from_le_bytes([data[20], data[21], data[22], data[23]]);
        } else {
            return None;
        }

        Some(Self {
            data,
            offset: 24,
            link_type,
            is_swapped,
        })
    }

    pub fn next_packet(&mut self) -> Option<&'a [u8]> {
        if self.offset + 16 > self.data.len() {
            return None;
        }

        let incl_len_bytes = &self.data[self.offset + 8..self.offset + 12];
        let incl_len = if self.is_swapped {
            u32::from_le_bytes([
                incl_len_bytes[0],
                incl_len_bytes[1],
                incl_len_bytes[2],
                incl_len_bytes[3],
            ]) as usize
        } else {
            u32::from_be_bytes([
                incl_len_bytes[0],
                incl_len_bytes[1],
                incl_len_bytes[2],
                incl_len_bytes[3],
            ]) as usize
        };
        if incl_len > MAX_PACKET_BYTES {
            return None;
        }

        self.offset += 16;
        if self.offset + incl_len > self.data.len() {
            return None;
        }

        let pkt = &self.data[self.offset..self.offset + incl_len];
        self.offset += incl_len;
        Some(pkt)
    }
}

struct PcapngReader<'a> {
    data: &'a [u8],
    offset: usize,
    link_type: u32,
    is_swapped: bool,
}

impl<'a> PcapngReader<'a> {
    pub fn new(data: &'a [u8]) -> Option<Self> {
        if data.len() < 12 {
            return None;
        }
        let block_type = u32::from_be_bytes([data[0], data[1], data[2], data[3]]);
        if block_type != 0x0A0D0D0A {
            return None;
        }

        let bom = u32::from_be_bytes([data[8], data[9], data[10], data[11]]);
        let mut is_swapped = false;
        if bom == 0x1A2B3C4D {
            // correct order
        } else if bom == 0x4D3C2B1A {
            is_swapped = true;
        } else {
            return None;
        }

        let mut offset = 0;
        let mut link_type = 1;

        while offset + 12 <= data.len() {
            let btype = u32::from_be_bytes([
                data[offset],
                data[offset + 1],
                data[offset + 2],
                data[offset + 3],
            ]);
            let blen_bytes = &data[offset + 4..offset + 8];
            let blen = if is_swapped {
                u32::from_le_bytes([blen_bytes[0], blen_bytes[1], blen_bytes[2], blen_bytes[3]])
                    as usize
            } else {
                u32::from_be_bytes([blen_bytes[0], blen_bytes[1], blen_bytes[2], blen_bytes[3]])
                    as usize
            };
            if blen < 12 || offset + blen > data.len() {
                break;
            }

            if btype == 0x00000001 {
                let lt_bytes = &data[offset + 8..offset + 10];
                link_type = if is_swapped {
                    u16::from_le_bytes([lt_bytes[0], lt_bytes[1]]) as u32
                } else {
                    u16::from_be_bytes([lt_bytes[0], lt_bytes[1]]) as u32
                };
                break;
            }
            offset += blen;
        }

        let shb_len_bytes = &data[4..8];
        let shb_len = if is_swapped {
            u32::from_le_bytes([
                shb_len_bytes[0],
                shb_len_bytes[1],
                shb_len_bytes[2],
                shb_len_bytes[3],
            ]) as usize
        } else {
            u32::from_be_bytes([
                shb_len_bytes[0],
                shb_len_bytes[1],
                shb_len_bytes[2],
                shb_len_bytes[3],
            ]) as usize
        };

        Some(Self {
            data,
            offset: shb_len,
            link_type,
            is_swapped,
        })
    }

    pub fn next_packet(&mut self) -> Option<&'a [u8]> {
        while self.offset + 12 <= self.data.len() {
            let btype_bytes = &self.data[self.offset..self.offset + 4];
            let btype = u32::from_be_bytes([
                btype_bytes[0],
                btype_bytes[1],
                btype_bytes[2],
                btype_bytes[3],
            ]);

            let blen_bytes = &self.data[self.offset + 4..self.offset + 8];
            let blen = if self.is_swapped {
                u32::from_le_bytes([blen_bytes[0], blen_bytes[1], blen_bytes[2], blen_bytes[3]])
                    as usize
            } else {
                u32::from_be_bytes([blen_bytes[0], blen_bytes[1], blen_bytes[2], blen_bytes[3]])
                    as usize
            };

            if blen < 12 || self.offset + blen > self.data.len() {
                return None;
            }

            let current_block_data = &self.data[self.offset..self.offset + blen];
            self.offset += blen;

            if btype == 0x00000006 {
                if current_block_data.len() < 28 {
                    continue;
                }
                let cap_len_bytes = &current_block_data[20..24];
                let cap_len = if self.is_swapped {
                    u32::from_le_bytes([
                        cap_len_bytes[0],
                        cap_len_bytes[1],
                        cap_len_bytes[2],
                        cap_len_bytes[3],
                    ]) as usize
                } else {
                    u32::from_be_bytes([
                        cap_len_bytes[0],
                        cap_len_bytes[1],
                        cap_len_bytes[2],
                        cap_len_bytes[3],
                    ]) as usize
                };
                if cap_len > MAX_PACKET_BYTES {
                    return None;
                }
                if 28 + cap_len <= current_block_data.len() {
                    return Some(&current_block_data[28..28 + cap_len]);
                }
            } else if btype == 0x00000003 {
                if current_block_data.len() < 12 {
                    continue;
                }
                let cap_len_bytes = &current_block_data[8..12];
                let cap_len = if self.is_swapped {
                    u32::from_le_bytes([
                        cap_len_bytes[0],
                        cap_len_bytes[1],
                        cap_len_bytes[2],
                        cap_len_bytes[3],
                    ]) as usize
                } else {
                    u32::from_be_bytes([
                        cap_len_bytes[0],
                        cap_len_bytes[1],
                        cap_len_bytes[2],
                        cap_len_bytes[3],
                    ]) as usize
                };
                if cap_len > MAX_PACKET_BYTES {
                    return None;
                }
                if 12 + cap_len <= current_block_data.len() {
                    return Some(&current_block_data[12..12 + cap_len]);
                }
            }
        }
        None
    }
}

#[pyfunction]
#[allow(clippy::type_complexity)]
pub fn analyze_pcap_native(py: Python<'_>, file_path: &str) -> PyResult<String> {
    let metadata = std::fs::metadata(file_path)
        .map_err(|e| PyValueError::new_err(format!("Failed to stat PCAP file: {}", e)))?;
    if metadata.len() > MAX_PCAP_BYTES {
        return Err(PyValueError::new_err(format!(
            "PCAP file exceeds native parser size limit of {} bytes",
            MAX_PCAP_BYTES
        )));
    }
    let mut file = File::open(file_path)
        .map_err(|e| PyValueError::new_err(format!("Failed to open PCAP file: {}", e)))?;
    let mut bytes = Vec::new();
    file.read_to_end(&mut bytes)
        .map_err(|e| PyValueError::new_err(format!("Failed to read PCAP file: {}", e)))?;

    py.detach(move || {
        let mut protocols = HashMap::new();
        let mut ports = HashMap::new();
        let mut dns_records = Vec::new();
        let mut texts = Vec::new();
        let mut edges: HashMap<(String, String, String, Option<u16>, Option<u16>), ConnectionEdge> =
            HashMap::new();

        let link_type;
        let mut pcap_reader = PcapReader::new(&bytes);
        let mut pcapng_reader = PcapngReader::new(&bytes);

        let mut packets = Vec::new();

        if let Some(ref mut reader) = pcap_reader {
            link_type = reader.link_type;
            while let Some(pkt) = reader.next_packet() {
                if packets.len() >= MAX_NATIVE_PACKETS {
                    return Err(PyValueError::new_err("PCAP native packet limit exceeded"));
                }
                packets.push(pkt);
            }
        } else if let Some(ref mut reader) = pcapng_reader {
            link_type = reader.link_type;
            while let Some(pkt) = reader.next_packet() {
                if packets.len() >= MAX_NATIVE_PACKETS {
                    return Err(PyValueError::new_err("PCAPNG native packet limit exceeded"));
                }
                packets.push(pkt);
            }
        } else {
            return Err(PyValueError::new_err("Invalid PCAP/PCAPNG file format"));
        }

        let total_packets = packets.len() as u64;

        for pkt in packets {
            if let Some(parsed) = parse_packet_data(pkt, link_type) {
                *protocols.entry(parsed.protocol.clone()).or_insert(0u64) += 1;
                if let Some(dp) = parsed.dport {
                    *ports.entry(dp.to_string()).or_insert(0u64) += 1;
                }

                // Connection edges accumulation
                let key = (
                    parsed.src_ip.clone(),
                    parsed.dst_ip.clone(),
                    parsed.protocol.clone(),
                    parsed.sport,
                    parsed.dport,
                );
                let edge = edges.entry(key).or_insert(ConnectionEdge {
                    src: parsed.src_ip.clone(),
                    dst: parsed.dst_ip.clone(),
                    protocol: parsed.protocol.clone(),
                    source_port: parsed.sport,
                    dest_port: parsed.dport,
                    packet_count: 0,
                    byte_count: 0,
                });
                edge.packet_count += 1;
                edge.byte_count += pkt.len() as u64;

                // DNS records accumulation
                if let Some(q) = parsed.dns_query {
                    dns_records.push(json!({
                        "query": q.to_lowercase(),
                        "answer": parsed.dns_answer,
                        "source": "rust"
                    }));
                }

                // Decode payload texts (up to 50)
                if texts.len() < 50 && !parsed.raw_payload.is_empty() {
                    let text = String::from_utf8_lossy(&parsed.raw_payload).to_string();
                    if !text.trim().is_empty() {
                        texts.push(text);
                    }
                }
            }
        }

        let connection_edges: Vec<ConnectionEdge> = edges.into_values().collect();

        let out = json!({
            "total_packets": total_packets,
            "protocols": protocols,
            "ports": ports,
            "dns_records": dns_records,
            "texts": texts,
            "connection_edges": connection_edges
        });

        Ok(out.to_string())
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::PathBuf;
    use std::sync::atomic::{AtomicU64, Ordering};
    use std::sync::Once;

    static INIT: Once = Once::new();
    static TEMP_FILE_COUNTER: AtomicU64 = AtomicU64::new(0);

    fn init_python() {
        INIT.call_once(|| {
            pyo3::Python::initialize();
        });
    }

    // ------------------------------------------------------------------
    // Fixtures
    // ------------------------------------------------------------------

    fn u16_bytes(value: u16, big_endian: bool) -> [u8; 2] {
        if big_endian {
            value.to_be_bytes()
        } else {
            value.to_le_bytes()
        }
    }

    fn u32_bytes(value: u32, big_endian: bool) -> [u8; 4] {
        if big_endian {
            value.to_be_bytes()
        } else {
            value.to_le_bytes()
        }
    }

    /// IPv4 + TCP, 40 bytes, no payload.
    fn ipv4_tcp_packet() -> Vec<u8> {
        let mut packet = vec![0u8; 40];
        packet[0] = 0x45; // version 4, IHL 5
        packet[2..4].copy_from_slice(&40u16.to_be_bytes());
        packet[8] = 64; // TTL
        packet[9] = 6; // TCP
        packet[12..16].copy_from_slice(&[192, 0, 2, 10]);
        packet[16..20].copy_from_slice(&[198, 51, 100, 20]);
        packet[20..22].copy_from_slice(&49412u16.to_be_bytes());
        packet[22..24].copy_from_slice(&443u16.to_be_bytes());
        packet[32] = 0x50; // data offset 5
        packet[33] = 0x02; // SYN
        packet
    }

    /// IPv4 + TCP carrying an HTTP request.
    fn ipv4_http_packet() -> Vec<u8> {
        let body = b"GET / HTTP/1.1\r\nHost: example.com\r\n\r\n";
        let mut packet = ipv4_tcp_packet();
        packet[9] = 6;
        packet[20..22].copy_from_slice(&49413u16.to_be_bytes());
        packet[22..24].copy_from_slice(&80u16.to_be_bytes());
        packet.extend_from_slice(body);
        let total = packet.len() as u16;
        packet[2..4].copy_from_slice(&total.to_be_bytes());
        packet
    }

    /// A DNS response for ads.example.com -> 203.0.113.7, as a bare DNS message.
    fn dns_response_payload() -> Vec<u8> {
        let mut dns = vec![0u8; 12];
        dns[0..2].copy_from_slice(&0x1234u16.to_be_bytes());
        dns[2..4].copy_from_slice(&0x8180u16.to_be_bytes()); // response, recursion available
        dns[4..6].copy_from_slice(&1u16.to_be_bytes()); // one question
        dns[6..8].copy_from_slice(&1u16.to_be_bytes()); // one answer
        for label in ["ads", "example", "com"] {
            dns.push(label.len() as u8);
            dns.extend_from_slice(label.as_bytes());
        }
        dns.push(0);
        dns.extend_from_slice(&1u16.to_be_bytes()); // A
        dns.extend_from_slice(&1u16.to_be_bytes()); // IN
        dns.extend_from_slice(&[0xC0, 0x0C]); // name points at the question
        dns.extend_from_slice(&1u16.to_be_bytes()); // A
        dns.extend_from_slice(&1u16.to_be_bytes()); // IN
        dns.extend_from_slice(&300u32.to_be_bytes()); // TTL
        dns.extend_from_slice(&4u16.to_be_bytes()); // RDLENGTH
        dns.extend_from_slice(&[203, 0, 113, 7]);
        dns
    }

    /// IPv4 + UDP + the DNS response above.
    fn ipv4_dns_response_packet() -> Vec<u8> {
        let dns = dns_response_payload();
        let udp_len = 8 + dns.len();
        let mut packet = vec![0u8; 20 + udp_len];
        packet[0] = 0x45;
        let total = packet.len() as u16;
        packet[2..4].copy_from_slice(&total.to_be_bytes());
        packet[8] = 64;
        packet[9] = 17; // UDP
        packet[12..16].copy_from_slice(&[198, 51, 100, 53]);
        packet[16..20].copy_from_slice(&[192, 0, 2, 10]);
        packet[20..22].copy_from_slice(&53u16.to_be_bytes());
        packet[22..24].copy_from_slice(&53000u16.to_be_bytes());
        packet[24..26].copy_from_slice(&(udp_len as u16).to_be_bytes());
        packet[28..].copy_from_slice(&dns);
        packet
    }

    /// IPv6 + TCP, 60 bytes.
    fn ipv6_tcp_packet() -> Vec<u8> {
        let mut packet = vec![0u8; 60];
        packet[0] = 0x60;
        packet[6] = 6; // TCP
        packet[7] = 64; // hop limit
        packet[8..10].copy_from_slice(&0x2001u16.to_be_bytes());
        packet[10..12].copy_from_slice(&0x0DB8u16.to_be_bytes());
        packet[24..26].copy_from_slice(&0x2001u16.to_be_bytes());
        packet[26..28].copy_from_slice(&0x0DB8u16.to_be_bytes());
        // The 20-byte TCP header starts at 40, so its ports are at 40 and 42 and
        // its data-offset byte at 52 — offset 5, i.e. no TCP options.
        packet[40..42].copy_from_slice(&49414u16.to_be_bytes());
        packet[42..44].copy_from_slice(&443u16.to_be_bytes());
        packet[52] = 0x50;
        packet[53] = 0x02; // SYN
        packet
    }

    /// Wrap an IP packet in Ethernet, optionally behind an 802.1Q tag.
    fn ethernet_frame(ip_packet: &[u8], vlan: bool) -> Vec<u8> {
        let mut frame = vec![0u8; 12];
        frame[0..6].copy_from_slice(&[0x02, 0, 0, 0, 0, 0x01]);
        frame[6..12].copy_from_slice(&[0x02, 0, 0, 0, 0, 0x02]);
        if vlan {
            frame.extend_from_slice(&0x8100u16.to_be_bytes());
            frame.extend_from_slice(&0x000Au16.to_be_bytes());
        }
        let ethertype: u16 = if ip_packet.first().map(|b| b >> 4) == Some(6) {
            0x86DD
        } else {
            0x0800
        };
        frame.extend_from_slice(&ethertype.to_be_bytes());
        frame.extend_from_slice(ip_packet);
        frame
    }

    /// A classic pcap file in the requested byte order.
    fn classic_pcap(frames: &[Vec<u8>], link_type: u32, big_endian: bool) -> Vec<u8> {
        let mut out = Vec::new();
        out.extend_from_slice(&u32_bytes(0xA1B2C3D4, big_endian));
        out.extend_from_slice(&u16_bytes(2, big_endian));
        out.extend_from_slice(&u16_bytes(4, big_endian));
        out.extend_from_slice(&u32_bytes(0, big_endian));
        out.extend_from_slice(&u32_bytes(0, big_endian));
        out.extend_from_slice(&u32_bytes(65535, big_endian));
        out.extend_from_slice(&u32_bytes(link_type, big_endian));
        for (index, frame) in frames.iter().enumerate() {
            out.extend_from_slice(&u32_bytes(index as u32, big_endian));
            out.extend_from_slice(&u32_bytes(0, big_endian));
            out.extend_from_slice(&u32_bytes(frame.len() as u32, big_endian));
            out.extend_from_slice(&u32_bytes(frame.len() as u32, big_endian));
            out.extend_from_slice(frame);
        }
        out
    }

    /// A pcapng file: Section Header Block, Interface Description Block, then one
    /// Enhanced Packet Block per packet.
    fn pcapng_file(link_type: u16, packets: &[Vec<u8>]) -> Vec<u8> {
        let mut out = Vec::new();
        out.extend_from_slice(&0x0A0D0D0Au32.to_be_bytes());
        out.extend_from_slice(&28u32.to_be_bytes());
        out.extend_from_slice(&0x1A2B3C4Du32.to_be_bytes());
        out.extend_from_slice(&1u16.to_be_bytes());
        out.extend_from_slice(&0u16.to_be_bytes());
        out.extend_from_slice(&u64::MAX.to_be_bytes());
        out.extend_from_slice(&28u32.to_be_bytes());

        out.extend_from_slice(&1u32.to_be_bytes());
        out.extend_from_slice(&20u32.to_be_bytes());
        out.extend_from_slice(&link_type.to_be_bytes());
        out.extend_from_slice(&0u16.to_be_bytes());
        out.extend_from_slice(&65535u32.to_be_bytes());
        out.extend_from_slice(&20u32.to_be_bytes());

        for (index, packet) in packets.iter().enumerate() {
            let padding = (4 - packet.len() % 4) % 4;
            let total = (28 + packet.len() + padding + 4) as u32;
            out.extend_from_slice(&6u32.to_be_bytes());
            out.extend_from_slice(&total.to_be_bytes());
            out.extend_from_slice(&0u32.to_be_bytes());
            out.extend_from_slice(&0u32.to_be_bytes());
            out.extend_from_slice(&(index as u32).to_be_bytes());
            out.extend_from_slice(&(packet.len() as u32).to_be_bytes());
            out.extend_from_slice(&(packet.len() as u32).to_be_bytes());
            out.extend_from_slice(packet);
            out.extend(std::iter::repeat_n(0u8, padding));
            out.extend_from_slice(&total.to_be_bytes());
        }
        out
    }

    fn temp_file(bytes: &[u8]) -> PathBuf {
        let counter = TEMP_FILE_COUNTER.fetch_add(1, Ordering::Relaxed);
        let mut path = std::env::temp_dir();
        path.push(format!(
            "dfs_pcap_test_{}_{}_{}.bin",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos(),
            counter
        ));
        std::fs::write(&path, bytes).expect("write temp capture");
        path
    }

    // ------------------------------------------------------------------
    // Container readers
    // ------------------------------------------------------------------

    #[test]
    fn test_pcap_reader_reads_classic_little_endian() {
        let frame = ethernet_frame(&ipv4_tcp_packet(), false);
        let bytes = classic_pcap(std::slice::from_ref(&frame), 1, false);
        let mut reader = PcapReader::new(&bytes).expect("valid classic header");
        assert_eq!(reader.link_type, 1);
        assert_eq!(reader.next_packet(), Some(frame.as_slice()));
        assert_eq!(reader.next_packet(), None);
    }

    #[test]
    fn test_pcap_reader_reads_classic_big_endian() {
        let frames = vec![
            ethernet_frame(&ipv4_tcp_packet(), false),
            ethernet_frame(&ipv4_http_packet(), false),
        ];
        let bytes = classic_pcap(&frames, 1, true);
        let mut reader = PcapReader::new(&bytes).expect("valid big-endian header");
        assert_eq!(reader.next_packet(), Some(frames[0].as_slice()));
        assert_eq!(reader.next_packet(), Some(frames[1].as_slice()));
        assert_eq!(reader.next_packet(), None);
    }

    #[test]
    fn test_pcap_reader_rejects_short_input_and_unknown_magic() {
        assert!(PcapReader::new(&[]).is_none());
        assert!(PcapReader::new(&[0u8; 23]).is_none());
        let mut garbage = vec![0u8; 32];
        garbage[0..4].copy_from_slice(b"nope");
        assert!(PcapReader::new(&garbage).is_none());
    }

    #[test]
    fn test_pcap_reader_stops_at_a_truncated_record() {
        let bytes = classic_pcap(&[vec![0u8; 8]], 1, false);
        // Header (24) + record header (16) + three of the eight packet bytes.
        let mut reader = PcapReader::new(&bytes[..43]).expect("header still intact");
        assert_eq!(reader.next_packet(), None);

        // The record header itself cut short.
        let mut reader = PcapReader::new(&bytes[..30]).expect("header still intact");
        assert_eq!(reader.next_packet(), None);
    }

    #[test]
    fn test_pcap_reader_rejects_an_oversized_captured_length() {
        let mut bytes = classic_pcap(&[], 1, false);
        bytes.extend_from_slice(&0u32.to_le_bytes());
        bytes.extend_from_slice(&0u32.to_le_bytes());
        bytes.extend_from_slice(&(MAX_PACKET_BYTES as u32 + 1).to_le_bytes());
        bytes.extend_from_slice(&0u32.to_le_bytes());
        let mut reader = PcapReader::new(&bytes).expect("valid header");
        assert_eq!(reader.next_packet(), None);
    }

    #[test]
    fn test_pcapng_reader_reads_enhanced_packet_blocks() {
        let frame = ethernet_frame(&ipv4_http_packet(), false);
        let bytes = pcapng_file(1, std::slice::from_ref(&frame));
        let mut reader = PcapngReader::new(&bytes).expect("valid section header");
        assert_eq!(reader.link_type, 1);
        assert_eq!(reader.next_packet(), Some(frame.as_slice()));
        assert_eq!(reader.next_packet(), None);
    }

    #[test]
    fn test_pcapng_reader_takes_the_link_type_from_the_interface_block() {
        let frame = ipv4_tcp_packet();
        let bytes = pcapng_file(101, std::slice::from_ref(&frame));
        let reader = PcapngReader::new(&bytes).expect("valid section header");
        assert_eq!(reader.link_type, 101);
    }

    #[test]
    fn test_pcapng_reader_rejects_other_block_types_and_byte_orders() {
        let bytes = pcapng_file(1, &[]);
        let mut wrong_block = bytes.clone();
        wrong_block[0..4].copy_from_slice(&5u32.to_be_bytes());
        assert!(PcapngReader::new(&wrong_block).is_none());

        let mut wrong_order = bytes.clone();
        wrong_order[8..12].copy_from_slice(&0xDEADBEEFu32.to_be_bytes());
        assert!(PcapngReader::new(&wrong_order).is_none());

        assert!(PcapngReader::new(&[]).is_none());
        assert!(PcapngReader::new(&bytes[..11]).is_none());
    }

    // ------------------------------------------------------------------
    // Link-layer dispatch
    // ------------------------------------------------------------------

    #[test]
    fn test_parse_packet_data_ethernet_ipv4_tcp() {
        let frame = ethernet_frame(&ipv4_tcp_packet(), false);
        let parsed = parse_packet_data(&frame, 1).expect("ethernet + ipv4 + tcp");
        assert_eq!(parsed.protocol, "tcp");
        assert_eq!(parsed.src_ip, "192.0.2.10");
        assert_eq!(parsed.dst_ip, "198.51.100.20");
        assert_eq!(parsed.sport, Some(49412));
        assert_eq!(parsed.dport, Some(443));
        assert!(parsed.raw_payload.is_empty());
    }

    #[test]
    fn test_parse_packet_data_unwraps_a_vlan_tag() {
        let frame = ethernet_frame(&ipv4_tcp_packet(), true);
        let parsed = parse_packet_data(&frame, 1).expect("vlan-tagged ipv4");
        assert_eq!(parsed.protocol, "tcp");
        assert_eq!(parsed.dport, Some(443));
    }

    #[test]
    fn test_parse_packet_data_raw_ipv4_and_null_link_types() {
        let packet = ipv4_http_packet();
        for link_type in [12, 14, 101] {
            let parsed = parse_packet_data(&packet, link_type).expect("raw ipv4");
            assert_eq!(parsed.protocol, "tcp");
            assert_eq!(parsed.dport, Some(80));
            assert!(String::from_utf8_lossy(&parsed.raw_payload).contains("GET / HTTP/1.1"));
        }

        let mut null_header = 2u32.to_ne_bytes().to_vec();
        null_header.extend_from_slice(&packet);
        let parsed = parse_packet_data(&null_header, 0).expect("AF_INET null header");
        assert_eq!(parsed.protocol, "tcp");
    }

    #[test]
    fn test_parse_packet_data_rejects_unknown_link_types_and_ethertypes() {
        let frame = ethernet_frame(&ipv4_tcp_packet(), false);
        assert!(parse_packet_data(&frame, 999).is_none());
        assert!(parse_packet_data(&frame[..10], 1).is_none());

        let mut arp = frame.clone();
        arp[12..14].copy_from_slice(&0x0806u16.to_be_bytes());
        assert!(parse_packet_data(&arp, 1).is_none());

        let mut short_vlan = frame.clone();
        short_vlan.truncate(16);
        assert!(parse_packet_data(&short_vlan, 1).is_none());
    }

    #[test]
    fn test_parse_ipv6_tcp() {
        let parsed = parse_packet_data(&ipv6_tcp_packet(), 101).expect("ipv6 + tcp");
        assert_eq!(parsed.protocol, "tcp");
        assert!(parsed.src_ip.starts_with("2001:db8:"));
        assert_eq!(parsed.dport, Some(443));
    }

    #[test]
    fn test_parse_ipv4_rejects_bad_version_and_short_header_length() {
        assert!(parse_ipv4(&[0u8; 19]).is_none());

        let mut wrong_version = ipv4_tcp_packet();
        wrong_version[0] = 0x55;
        assert!(parse_ipv4(&wrong_version).is_none());

        let mut short_ihl = ipv4_tcp_packet();
        short_ihl[0] = 0x44;
        assert!(parse_ipv4(&short_ihl).is_none());

        // A TCP header whose data offset points past the end of the payload is
        // dropped rather than guessed at.
        let mut bad_offset = ipv4_tcp_packet();
        bad_offset[32] = 0x10; // data offset 1
        assert!(parse_ipv4(&bad_offset).is_none());
    }

    #[test]
    fn test_parse_ipv4_reads_a_dns_answer() {
        let parsed = parse_ipv4(&ipv4_dns_response_packet()).expect("udp dns response");
        assert_eq!(parsed.protocol, "udp");
        assert_eq!(parsed.sport, Some(53));
        assert_eq!(parsed.dns_query.as_deref(), Some("ads.example.com"));
        assert_eq!(parsed.dns_answer.as_deref(), Some("203.0.113.7"));
    }

    #[test]
    fn test_parse_ipv4_reports_a_truncated_tcp_header_as_plain_ip() {
        // Documented behaviour, not an accident: with fewer than 20 bytes of TCP
        // header there are no ports or flags to report, so the packet is counted
        // as a generic IP payload instead of being labelled TCP with made-up
        // fields.
        let mut packet = ipv4_tcp_packet();
        packet.truncate(20 + 8);
        let parsed = parse_ipv4(&packet).expect("ipv4 with an 8-byte tcp fragment");
        assert_eq!(parsed.protocol, "ip");
        assert_eq!(parsed.sport, None);
        assert_eq!(parsed.dport, None);
    }

    #[test]
    fn test_parse_dns_ignores_messages_that_are_too_short() {
        assert!(parse_dns(&[]).is_none());
        assert!(parse_dns(&[0u8; 11]).is_none());
    }

    // ------------------------------------------------------------------
    // End to end
    // ------------------------------------------------------------------

    #[test]
    fn test_analyze_pcap_native_summarizes_protocols_and_dns() {
        init_python();
        let frames = vec![
            ethernet_frame(&ipv4_tcp_packet(), false),
            ethernet_frame(&ipv4_dns_response_packet(), false),
        ];
        let path = temp_file(&classic_pcap(&frames, 1, false));
        let out = pyo3::Python::attach(|py| {
            analyze_pcap_native(py, path.to_str().unwrap()).expect("capture parses")
        });
        std::fs::remove_file(&path).ok();

        assert!(out.contains("\"total_packets\":2"), "{out}");
        assert!(out.contains("\"tcp\""), "{out}");
        assert!(out.contains("\"udp\""), "{out}");
        assert!(out.contains("ads.example.com"), "{out}");
        assert!(out.contains("203.0.113.7"), "{out}");
    }

    #[test]
    fn test_analyze_pcap_native_accepts_pcapng() {
        init_python();
        let frames = vec![ethernet_frame(&ipv4_http_packet(), false)];
        let path = temp_file(&pcapng_file(1, &frames));
        let out = pyo3::Python::attach(|py| {
            analyze_pcap_native(py, path.to_str().unwrap()).expect("pcapng parses")
        });
        std::fs::remove_file(&path).ok();

        assert!(out.contains("\"total_packets\":1"), "{out}");
        assert!(out.contains("\"80\""), "{out}");
    }

    #[test]
    fn test_analyze_pcap_native_rejects_an_invalid_capture() {
        init_python();
        let path = temp_file(b"this is not a capture file");
        let err =
            pyo3::Python::attach(|py| analyze_pcap_native(py, path.to_str().unwrap()).unwrap_err());
        std::fs::remove_file(&path).ok();
        assert!(format!("{err}").contains("Invalid PCAP"));
    }

    #[test]
    fn test_analyze_pcap_native_reports_a_missing_file() {
        init_python();
        let missing = std::env::temp_dir().join("dfs_pcap_test_does_not_exist.bin");
        let err = pyo3::Python::attach(|py| {
            analyze_pcap_native(py, missing.to_str().unwrap()).unwrap_err()
        });
        assert!(format!("{err}").contains("Failed to stat"));
    }
}
