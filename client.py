# client.py
# ──────────────────────────────────────────────
# DNS Client — sends queries to our custom
# DNS server and displays results
# ──────────────────────────────────────────────

import socket
import struct
import time
import random
from records import DNS_PORT, BUFFER_SIZE


def build_query(domain: str, qtype: int = 1) -> bytes:
    """Build a raw DNS query packet for a domain."""
    tid     = random.randint(0, 65535)
    flags   = 0x0100   # Standard query, recursion desired
    qdcount = 1

    header = struct.pack("!HHHHHH", tid, flags, qdcount, 0, 0, 0)

    # Encode domain name
    question = b""
    for label in domain.split("."):
        question += bytes([len(label)]) + label.encode()
    question += b"\x00"
    question += struct.pack("!HH", qtype, 1)  # Type A, Class IN

    return header + question, tid


def parse_response(data: bytes) -> dict:
    """Parse a DNS response and extract the answer IP."""
    if len(data) < 12:
        return {"error": "Response too short"}

    tid, flags, qdcount, ancount, _, _ = struct.unpack("!HHHHHH", data[:12])
    rcode = flags & 0xF

    rcodes = {0: "NOERROR", 1: "FORMERR", 2: "SERVFAIL",
              3: "NXDOMAIN", 4: "NOTIMP", 5: "REFUSED"}
    rcode_str = rcodes.get(rcode, f"UNKNOWN({rcode})")

    if rcode != 0:
        return {"id": tid, "rcode": rcode_str, "answers": []}

    # Skip header + question section
    offset = 12
    for _ in range(qdcount):
        while offset < len(data):
            length = data[offset]
            if length == 0:
                offset += 1
                break
            if (length & 0xC0) == 0xC0:
                offset += 2
                break
            offset += 1 + length
        offset += 4  # qtype + qclass

    # Parse answers
    answers = []
    for _ in range(ancount):
        if offset >= len(data):
            break

        # Skip name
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
            answers.append({"type": "A", "ip": ip, "ttl": ttl})

        offset += rdlen

    return {"id": tid, "rcode": rcode_str, "answers": answers}


def query(domain: str, server: str = "127.0.0.1", port: int = DNS_PORT) -> dict:
    """Send a DNS query and return parsed result."""
    packet, tid = build_query(domain)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(5.0)

    start = time.time()
    try:
        sock.sendto(packet, (server, port))
        response_data, _ = sock.recvfrom(BUFFER_SIZE * 4)
        elapsed = round((time.time() - start) * 1000, 2)
        result = parse_response(response_data)
        result["latency_ms"] = elapsed
        return result
    except socket.timeout:
        return {"error": "Timeout — server did not respond", "latency_ms": None}
    except Exception as e:
        return {"error": str(e), "latency_ms": None}
    finally:
        sock.close()


def main():
    print(f"\n{'='*55}")
    print(f"  Custom DNS Client")
    print(f"{'='*55}")
    print(f"  Server: 127.0.0.1:{DNS_PORT}")
    print(f"{'='*55}\n")

    print("Commands:")
    print("  Type a domain name to query  (e.g. google.com)")
    print("  Type 'demo' to run demo queries")
    print("  Type 'exit' to quit\n")

    while True:
        try:
            user_input = input("Query> ").strip().lower()

            if not user_input:
                continue

            if user_input == "exit":
                print("Bye!")
                break

            if user_input == "demo":
                # Run demo queries
                demo_domains = [
                    "college.local",
                    "myserver.test",
                    "google.com",
                    "github.com",
                    "notexist.invalid",
                    "api.example",
                ]
                print("\n--- Running Demo Queries ---")
                for d in demo_domains:
                    result = query(d)
                    _print_result(d, result)
                print("--- Demo Complete ---\n")

            else:
                result = query(user_input)
                _print_result(user_input, result)

        except KeyboardInterrupt:
            print("\nBye!")
            break


def _print_result(domain: str, result: dict):
    latency = result.get("latency_ms", "N/A")

    if "error" in result:
        print(f"  ✗ {domain:<30} ERROR: {result['error']}")
        return

    rcode   = result.get("rcode", "?")
    answers = result.get("answers", [])

    if answers:
        for ans in answers:
            print(f"  ✓ {domain:<30} → {ans['ip']:<16} TTL={ans['ttl']}s  ({latency}ms)")
    else:
        print(f"  ✗ {domain:<30} {rcode}  ({latency}ms)")


if __name__ == "__main__":
    main()
