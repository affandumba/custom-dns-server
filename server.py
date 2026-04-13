# server.py
# ──────────────────────────────────────────────
# Custom DNS Server
# UDP-based, multithreaded
# Handles multiple concurrent queries
# ──────────────────────────────────────────────

import socket
import threading
import time
from datetime import datetime
from records import DNS_HOST, DNS_PORT, BUFFER_SIZE, MAX_WORKERS
from dns_parser import (
    parse_header, parse_question,
    build_full_response, build_error_response,
    validate_domain, RCODE_NXDOM, RCODE_REFUSED, TYPE_A
)
from resolver import resolve
from cache import dns_cache

# ── Stats tracking ────────────────────────────
stats = {
    "total":     0,
    "local":     0,
    "cache":     0,
    "recursive": 0,
    "nxdomain":  0,
    "errors":    0,
    "refused":   0,
}
stats_lock = threading.Lock()


def update_stats(key: str):
    with stats_lock:
        stats["total"] += 1
        stats[key]     += 1


def handle_query(data: bytes, addr: tuple, server_socket: socket.socket):
    """Handle a single DNS query in its own thread."""
    client_ip, client_port = addr
    start_time = time.time()

    try:
        # ── Parse header ──────────────────────
        header = parse_header(data)

        # Only handle standard queries
        if header["qr"] != 0 or header["opcode"] != 0:
            return

        if header["qdcount"] == 0:
            return

        # ── Parse question ────────────────────
        domain, qtype, qclass, _ = parse_question(data, 12)

        print(f"[DNS] [{datetime.now().strftime('%H:%M:%S')}] "
              f"Query from {client_ip}:{client_port} → {domain} (type={qtype})")

        # ── Security: input validation ────────
        if not validate_domain(domain):
            print(f"[DNS] REFUSED invalid domain: {domain!r}")
            response = build_error_response(data, RCODE_REFUSED)
            server_socket.sendto(response, addr)
            update_stats("refused")
            return

        # ── Only handle A record queries ──────
        # For other types, forward directly to upstream
        if qtype != TYPE_A:
            from resolver import resolve_recursive
            raw = resolve_recursive(data, domain)
            if raw:
                server_socket.sendto(raw, addr)
            else:
                server_socket.sendto(build_error_response(data, RCODE_NXDOM), addr)
            update_stats("recursive")
            return

        # ── Resolve ───────────────────────────
        source, ip, raw_response = resolve(data, domain)

        elapsed = round((time.time() - start_time) * 1000, 2)

        if source == "local":
            from records import LOCAL_RECORDS
            ttl = LOCAL_RECORDS[domain]["ttl"]
            response = build_full_response(data, domain, ip, ttl)
            server_socket.sendto(response, addr)
            update_stats("local")
            print(f"[DNS] ✓ LOCAL     {domain} → {ip}  ({elapsed}ms)")

        elif source == "cache":
            response = build_full_response(data, domain, ip, ttl=60)
            server_socket.sendto(response, addr)
            update_stats("cache")
            print(f"[DNS] ✓ CACHE     {domain} → {ip}  ({elapsed}ms)")

        elif source == "recursive":
            server_socket.sendto(raw_response, addr)
            update_stats("recursive")
            print(f"[DNS] ✓ RECURSIVE {domain}  ({elapsed}ms)")

        else:
            response = build_error_response(data, RCODE_NXDOM)
            server_socket.sendto(response, addr)
            update_stats("nxdomain")
            print(f"[DNS] ✗ NXDOMAIN  {domain}  ({elapsed}ms)")

    except Exception as e:
        print(f"[DNS] ERROR handling query from {addr}: {e}")
        try:
            server_socket.sendto(build_error_response(data, RCODE_NXDOM), addr)
        except Exception:
            pass
        update_stats("errors")


def print_stats():
    """Print server stats every 30 seconds."""
    while True:
        time.sleep(30)
        with stats_lock:
            s = stats.copy()
        cache_s = dns_cache.stats()
        print(f"\n{'='*55}")
        print(f"  SERVER STATS")
        print(f"{'='*55}")
        print(f"  Total Queries  : {s['total']}")
        print(f"  Local Hits     : {s['local']}")
        print(f"  Cache Hits     : {s['cache']}")
        print(f"  Recursive      : {s['recursive']}")
        print(f"  NXDOMAIN       : {s['nxdomain']}")
        print(f"  Refused        : {s['refused']}")
        print(f"  Errors         : {s['errors']}")
        print(f"  Cache Entries  : {cache_s['entries']}")
        print(f"  Cache Hit Rate : {cache_s['hit_rate']}")
        print(f"{'='*55}\n")


def cleanup_cache():
    """Periodically remove expired cache entries."""
    while True:
        time.sleep(60)
        removed = dns_cache.cleanup_expired()
        if removed > 0:
            print(f"[DNS] Cache cleanup: removed {removed} expired entries")


def main():
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((DNS_HOST, DNS_PORT))

    print(f"\n{'='*55}")
    print(f"  Custom DNS Server")
    print(f"{'='*55}")
    print(f"  Listening on {DNS_HOST}:{DNS_PORT} (UDP)")
    print(f"  Max Workers  : {MAX_WORKERS} threads")
    print(f"  Upstream DNS : 8.8.8.8, 8.8.4.4, 1.1.1.1")
    print(f"  Local Records: 10 predefined domains")
    print(f"  Started      : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*55}\n")

    # Background threads
    threading.Thread(target=print_stats,   daemon=True).start()
    threading.Thread(target=cleanup_cache, daemon=True).start()

    # Thread pool using semaphore
    semaphore = threading.Semaphore(MAX_WORKERS)

    print("[DNS] Waiting for queries...\n")

    while True:
        try:
            data, addr = server_socket.recvfrom(BUFFER_SIZE)

            def handle(d=data, a=addr):
                with semaphore:
                    handle_query(d, a, server_socket)

            t = threading.Thread(target=handle, daemon=True)
            t.start()

        except KeyboardInterrupt:
            print("\n[DNS] Server shutting down.")
            break
        except Exception as e:
            print(f"[DNS] Receive error: {e}")

    server_socket.close()


if __name__ == "__main__":
    main()
