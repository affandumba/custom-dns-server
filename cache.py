# cache.py
# ──────────────────────────────────────────────
# TTL-based DNS cache
# Stores resolved domains so we don't hit
# upstream DNS every single time
# ──────────────────────────────────────────────

import time
import threading


class DNSCache:
    def __init__(self):
        self._cache = {}           # domain -> {ip, ttl, expires_at}
        self._lock  = threading.Lock()
        self._hits  = 0
        self._misses = 0

    def get(self, domain: str):
        """
        Return cached IP for domain, or None if not cached / expired.
        """
        domain = domain.lower().rstrip(".")
        with self._lock:
            entry = self._cache.get(domain)
            if entry is None:
                self._misses += 1
                return None

            if time.time() > entry["expires_at"]:
                # Expired — remove it
                del self._cache[domain]
                self._misses += 1
                return None

            self._hits += 1
            remaining_ttl = int(entry["expires_at"] - time.time())
            return {"ip": entry["ip"], "ttl": remaining_ttl}

    def set(self, domain: str, ip: str, ttl: int):
        """
        Store a domain → IP mapping with TTL.
        """
        domain = domain.lower().rstrip(".")
        with self._lock:
            self._cache[domain] = {
                "ip":         ip,
                "ttl":        ttl,
                "expires_at": time.time() + ttl,
            }

    def invalidate(self, domain: str):
        """Remove a specific domain from cache."""
        domain = domain.lower().rstrip(".")
        with self._lock:
            self._cache.pop(domain, None)

    def flush(self):
        """Clear the entire cache."""
        with self._lock:
            self._cache.clear()
            self._hits   = 0
            self._misses = 0

    def cleanup_expired(self):
        """Remove all expired entries."""
        now = time.time()
        with self._lock:
            expired = [d for d, e in self._cache.items() if now > e["expires_at"]]
            for d in expired:
                del self._cache[d]
        return len(expired)

    def stats(self) -> dict:
        """Return cache statistics."""
        with self._lock:
            total    = self._hits + self._misses
            hit_rate = round((self._hits / total * 100), 2) if total > 0 else 0
            return {
                "entries":   len(self._cache),
                "hits":      self._hits,
                "misses":    self._misses,
                "hit_rate":  f"{hit_rate}%",
            }

    def all_entries(self) -> list:
        """Return all non-expired cache entries for display."""
        now = time.time()
        with self._lock:
            return [
                {
                    "domain":      d,
                    "ip":          e["ip"],
                    "ttl":         e["ttl"],
                    "expires_in":  max(0, int(e["expires_at"] - now)),
                }
                for d, e in self._cache.items()
                if now <= e["expires_at"]
            ]


# Global cache instance shared across all threads
dns_cache = DNSCache()
