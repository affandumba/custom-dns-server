# resolver.py
# ──────────────────────────────────────────────
# DNS Resolution Logic
# 1. Check local records first
# 2. Check cache
# 3. Forward to upstream DNS (recursive)
# ──────────────────────────────────────────────

import socket
import time
from records import LOCAL_RECORDS, UPSTREAM_DNS, TIMEOUT, BUFFER_SIZE
from cache import dns_cache


def resolve_local(domain: str) -> dict | None:
    """
    Check predefined local records for domain.
    Returns record dict or None.
    """
    domain_lower = domain.lower().rstrip(".")
    return LOCAL_RECORDS.get(domain_lower)


def resolve_from_cache(domain: str) -> dict | None:
    """
    Check TTL cache for domain.
    Returns {ip, ttl} or None.
    """
    return dns_cache.get(domain)


def resolve_recursive(query_data: bytes, domain: str) -> bytes | None:
    """
    Forward DNS query to upstream DNS servers.
    Tries each upstream server in order.
    Returns raw DNS response bytes or None.
    """
    for upstream in UPSTREAM_DNS:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(TIMEOUT)
            sock.sendto(query_data, (upstream, 53))
            response, _ = sock.recvfrom(BUFFER_SIZE * 4)
            sock.close()

            # Extract IP from response and cache it
            ip = extract_ip_from_response(response)
            if ip:
                dns_cache.set(domain, ip, ttl=300)

            return response

        except socket.timeout:
            continue
        except Exception:
            continue

    return None


def extract_ip_from_response(data: bytes) -> str | None:
    """
    Extract the first A record IP from a DNS response.
    Used to cache upstream responses.
    """
    try:
        import struct
        if len(data) < 12:
            return None

        ancount = struct.unpack("!H", data[6:8])[0]
        if ancount == 0:
            return None

        # Skip header (12 bytes) + question section
        offset = 12
        # Skip question domain name
        while offset < len(data):
            length = data[offset]
            if length == 0:
                offset += 1
                break
            if (length & 0xC0) == 0xC0:
                offset += 2
                break
            offset += 1 + length
        offset += 4  # skip qtype + qclass

        # Parse answer section
        for _ in range(ancount):
            if offset >= len(data):
                break
            # Skip name (may be pointer)
            if (data[offset] & 0xC0) == 0xC0:
                offset += 2
            else:
                while offset < len(data) and data[offset] != 0:
                    offset += data[offset] + 1
                offset += 1

            if offset + 10 > len(data):
                break

            rtype, rclass, ttl, rdlen = struct.unpack("!HHIH", data[offset:offset + 10])
            offset += 10

            if rtype == 1 and rdlen == 4:  # A record
                ip = ".".join(map(str, data[offset:offset + 4]))
                return ip

            offset += rdlen

    except Exception:
        pass
    return None


def resolve(query_data: bytes, domain: str) -> tuple:
    """
    Main resolution function.
    Returns (source, ip_or_none, raw_response_or_none)

    source = "local" | "cache" | "recursive" | "nxdomain"
    """
    domain = domain.lower().rstrip(".")

    # ── Step 1: Local records ─────────────────
    local = resolve_local(domain)
    if local:
        return "local", local["ip"], None

    # ── Step 2: Cache ─────────────────────────
    cached = resolve_from_cache(domain)
    if cached:
        return "cache", cached["ip"], None

    # ── Step 3: Recursive forwarding ──────────
    response = resolve_recursive(query_data, domain)
    if response:
        return "recursive", None, response

    # ── Step 4: NXDOMAIN ─────────────────────
    return "nxdomain", None, None
