# records.py
# ──────────────────────────────────────────────
# Predefined DNS records (your local "database")
# Add your own domains here!
# ──────────────────────────────────────────────

# Format: "domain" -> {"type": "A", "ip": "x.x.x.x", "ttl": seconds}
LOCAL_RECORDS = {
    # Custom local domains
    "college.local":        {"type": "A", "ip": "192.168.1.10", "ttl": 300},
    "library.local":        {"type": "A", "ip": "192.168.1.11", "ttl": 300},
    "portal.local":         {"type": "A", "ip": "192.168.1.12", "ttl": 300},
    "canteen.local":        {"type": "A", "ip": "192.168.1.13", "ttl": 300},
    "admin.local":          {"type": "A", "ip": "192.168.1.14", "ttl": 300},

    # Loopback / test domains
    "myserver.test":        {"type": "A", "ip": "127.0.0.1",    "ttl": 60},
    "devbox.test":          {"type": "A", "ip": "127.0.0.2",    "ttl": 60},
    "scanner.test":         {"type": "A", "ip": "127.0.0.3",    "ttl": 60},

    # Demo domains
    "demo.example":         {"type": "A", "ip": "10.0.0.1",     "ttl": 120},
    "api.example":          {"type": "A", "ip": "10.0.0.2",     "ttl": 120},
    "web.example":          {"type": "A", "ip": "10.0.0.3",     "ttl": 120},
}

# Upstream DNS servers for recursive forwarding
UPSTREAM_DNS = [
    "8.8.8.8",    # Google DNS (primary)
    "8.8.4.4",    # Google DNS (secondary)
    "1.1.1.1",    # Cloudflare DNS
]

# Server config
DNS_PORT     = 9953       # Our DNS server port (53 needs admin rights)
DNS_HOST     = "0.0.0.0"
BUFFER_SIZE  = 512        # Standard DNS UDP packet size
TIMEOUT      = 3.0        # Seconds to wait for upstream response
MAX_WORKERS  = 50         # Max concurrent query threads
