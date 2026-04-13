# dns_parser.py
# ──────────────────────────────────────────────
# Raw DNS packet parsing and building
# DNS packet format (RFC 1035)
# ──────────────────────────────────────────────

import struct


# ── DNS Header flags ───────────────────────────
QR_QUERY    = 0      # Query
QR_RESPONSE = 1      # Response
OPCODE_STD  = 0      # Standard query
RCODE_OK    = 0      # No error
RCODE_NXDOM = 3      # Non-existent domain
RCODE_REFUSED = 5    # Refused (security)

# ── DNS Record types ───────────────────────────
TYPE_A      = 1      # IPv4 address
TYPE_NS     = 2      # Name server
TYPE_CNAME  = 5      # Canonical name
TYPE_AAAA   = 28     # IPv6 address
CLASS_IN    = 1      # Internet class


def parse_header(data: bytes) -> dict:
    """
    Parse the 12-byte DNS header.
    Returns a dict with all header fields.
    """
    if len(data) < 12:
        raise ValueError("DNS packet too short to parse header")

    tid, flags, qdcount, ancount, nscount, arcount = struct.unpack("!HHHHHH", data[:12])

    qr     = (flags >> 15) & 0x1
    opcode = (flags >> 11) & 0xF
    aa     = (flags >> 10) & 0x1
    tc     = (flags >> 9)  & 0x1
    rd     = (flags >> 8)  & 0x1
    ra     = (flags >> 7)  & 0x1
    rcode  = flags & 0xF

    return {
        "id":      tid,
        "flags":   flags,
        "qr":      qr,
        "opcode":  opcode,
        "aa":      aa,
        "tc":      tc,
        "rd":      rd,
        "ra":      ra,
        "rcode":   rcode,
        "qdcount": qdcount,
        "ancount": ancount,
        "nscount": nscount,
        "arcount": arcount,
    }


def parse_question(data: bytes, offset: int) -> tuple:
    """
    Parse DNS question section starting at offset.
    Returns (domain_name, qtype, qclass, new_offset).
    """
    labels = []
    visited = set()

    while offset < len(data):
        if offset in visited:
            raise ValueError("DNS label compression loop detected")
        visited.add(offset)

        length = data[offset]

        # Pointer compression (top 2 bits = 11)
        if (length & 0xC0) == 0xC0:
            if offset + 1 >= len(data):
                raise ValueError("Invalid DNS compression pointer")
            pointer = ((length & 0x3F) << 8) | data[offset + 1]
            label, _, _ = parse_question(data, pointer)
            labels.append(label)
            offset += 2
            break

        offset += 1
        if length == 0:
            break

        if offset + length > len(data):
            raise ValueError("DNS label length exceeds packet size")

        labels.append(data[offset:offset + length].decode(errors="replace"))
        offset += length

    domain = ".".join(labels)

    if offset + 4 > len(data):
        raise ValueError("DNS question section too short")

    qtype, qclass = struct.unpack("!HH", data[offset:offset + 4])
    offset += 4

    return domain, qtype, qclass, offset


def build_response_header(tid: int, rcode: int, ancount: int, rd: int = 1) -> bytes:
    """
    Build a 12-byte DNS response header.
    """
    flags = (
        (QR_RESPONSE << 15) |   # QR = response
        (OPCODE_STD  << 11) |   # Standard query
        (1           << 10) |   # AA = authoritative
        (rd          << 8)  |   # RD = recursion desired (mirror client)
        (1           << 7)  |   # RA = recursion available
        rcode                   # Response code
    )
    # id, flags, qdcount=1, ancount, nscount=0, arcount=0
    return struct.pack("!HHHHHH", tid, flags, 1, ancount, 0, 0)


def build_question_section(domain: str, qtype: int) -> bytes:
    """
    Re-encode the question section from a domain name.
    """
    encoded = b""
    for label in domain.split("."):
        encoded += bytes([len(label)]) + label.encode()
    encoded += b"\x00"
    encoded += struct.pack("!HH", qtype, CLASS_IN)
    return encoded


def build_a_record(domain: str, ip: str, ttl: int) -> bytes:
    """
    Build a DNS A record answer (IPv4).
    """
    # Encode domain name
    name = b""
    for label in domain.split("."):
        name += bytes([len(label)]) + label.encode()
    name += b"\x00"

    # type A, class IN, TTL, rdlength=4
    rdata = bytes(map(int, ip.split(".")))
    answer = name
    answer += struct.pack("!HHIH", TYPE_A, CLASS_IN, ttl, 4)
    answer += rdata
    return answer


def build_error_response(data: bytes, rcode: int) -> bytes:
    """
    Build a DNS error response (NXDOMAIN, REFUSED, etc.)
    """
    try:
        header = parse_header(data)
        tid = header["id"]
        rd  = header["rd"]
    except Exception:
        tid = 0
        rd  = 0

    response_header = build_response_header(tid, rcode, ancount=0, rd=rd)

    # Copy the question section from original query
    question = data[12:] if len(data) > 12 else b""
    return response_header + question


def build_full_response(data: bytes, domain: str, ip: str, ttl: int) -> bytes:
    """
    Build a full DNS response for an A record query.
    """
    header     = parse_header(data)
    tid        = header["id"]
    rd         = header["rd"]

    resp_header  = build_response_header(tid, RCODE_OK, ancount=1, rd=rd)
    question_sec = build_question_section(domain, TYPE_A)
    answer_sec   = build_a_record(domain, ip, ttl)

    return resp_header + question_sec + answer_sec


def validate_domain(domain: str) -> bool:
    """
    Basic input validation for domain names.
    Rejects obviously malformed or dangerous input.
    """
    if not domain or len(domain) > 253:
        return False

    allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-_")
    if not all(c in allowed for c in domain):
        return False

    labels = domain.split(".")
    for label in labels:
        if len(label) > 63 or len(label) == 0:
            return False

    return True
