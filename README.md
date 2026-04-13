# 🌐 Custom DNS Server Implementation

A lightweight, multithreaded UDP-based DNS server built from scratch in Python using raw socket programming. Supports local record resolution, TTL-based caching, and recursive query forwarding to upstream DNS servers (Google DNS, Cloudflare).

---

## ✨ Features

| Feature | Description |
|---|---|
| 🔌 Raw UDP Sockets | Built using low-level Python `socket` module |
| 📖 Local Records | Predefined domain → IP mappings (college.local, etc.) |
| ⚡ TTL Cache | In-memory cache with TTL expiry — drastically reduces latency |
| 🔁 Recursive Forwarding | Forwards unknown queries to 8.8.8.8, 8.8.4.4, 1.1.1.1 |
| 🧵 Multi-threaded | Each query handled in its own thread (up to 50 concurrent) |
| 🛡️ Input Validation | Rejects malformed/malicious domain names |
| 📊 Performance Eval | Benchmarks latency, throughput, cache efficiency |
| 📄 HTML Report | Visual performance report with Chart.js graphs |

---

## 🚀 Usage

```bash
# Step 1 — Start the DNS server
python server.py

# Step 2 — Query it using the client (new terminal)
python client.py

# Step 3 — Run performance evaluation
python performance_eval.py
```

### Client commands
```
Query> google.com          # Recursive query
Query> college.local       # Local record
Query> demo                # Run all demo queries
Query> exit                # Quit
```

---

## 🏗️ Architecture

```
Client (client.py)
     │
     │  UDP Query (port 5353)
     ▼
┌─────────────────────────────┐
│       DNS Server            │
│  ┌──────────────────────┐   │
│  │  Query Handler       │   │
│  │  (Thread per query)  │   │
│  └────────┬─────────────┘   │
│           ▼                 │
│  ┌──────────────────────┐   │
│  │     Resolver         │   │
│  │  1. Local Records    │   │
│  │  2. TTL Cache        │   │
│  │  3. Recursive Fwd    │   │
│  └────────┬─────────────┘   │
└───────────┼─────────────────┘
            │ (if not local/cached)
            ▼
    Upstream DNS (8.8.8.8)
```

---

## 📁 Project Structure

```
custom-dns-server/
├── server.py           # Main UDP DNS server
├── resolver.py         # Resolution logic (local → cache → recursive)
├── dns_parser.py       # Raw DNS packet parsing & building (RFC 1035)
├── cache.py            # TTL-based in-memory cache
├── records.py          # Predefined local DNS records + config
├── client.py           # Test client
├── performance_eval.py # Benchmarking + HTML report
└── README.md
```

---

## ⚙️ Requirements

- Python 3.8+
- No external libraries required

---

## 📊 Performance Results

| Query Type | Avg Latency |
|---|---|
| Local Record | < 1ms |
| Cached Response | ~5ms |
| Recursive (first hit) | ~50-150ms |

Cache provides **10-30x speedup** over recursive queries.

---

## 📚 Concepts Demonstrated

- UDP socket programming (`SOCK_DGRAM`)
- DNS packet structure (RFC 1035) — header, question, answer sections
- Binary packet parsing with `struct`
- TTL-based caching with thread safety
- Recursive DNS resolution
- Multi-threaded server with semaphore-based concurrency control
- Input validation and security (REFUSED response)

---

## ⚠️ Note

Server runs on port **5353** (not 53) to avoid requiring administrator privileges.

---

*Computer Networks Project — B.Tech CSE, 2nd Year*
