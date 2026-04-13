# performance_eval.py
# ──────────────────────────────────────────────
# DNS Server Performance Evaluation
# Tests: latency, throughput, cache efficiency,
# concurrent query handling
# ──────────────────────────────────────────────

import socket
import struct
import time
import random
import threading
import json
from datetime import datetime
from client import build_query, parse_response
from records import DNS_PORT

SERVER = "127.0.0.1"
PORT   = DNS_PORT

# Test domains — mix of local, cached, recursive
LOCAL_DOMAINS     = ["college.local", "myserver.test", "api.example", "web.example"]
RECURSIVE_DOMAINS = ["google.com", "github.com", "cloudflare.com", "python.org"]
INVALID_DOMAINS   = ["notexist.xyz123", "fake.invalid", "noserver.test999"]


def send_query(domain: str) -> dict:
    """Send a single DNS query, return latency and result."""
    packet, _ = build_query(domain)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(3.0)
    start = time.time()
    try:
        sock.sendto(packet, (SERVER, PORT))
        data, _ = sock.recvfrom(2048)
        elapsed = (time.time() - start) * 1000
        result  = parse_response(data)
        return {
            "domain":     domain,
            "latency_ms": round(elapsed, 2),
            "success":    len(result.get("answers", [])) > 0 or result.get("rcode") == "NOERROR",
            "rcode":      result.get("rcode", "?"),
        }
    except socket.timeout:
        return {"domain": domain, "latency_ms": None, "success": False, "rcode": "TIMEOUT"}
    except Exception as e:
        return {"domain": domain, "latency_ms": None, "success": False, "rcode": str(e)}
    finally:
        sock.close()


# ── Test 1: Latency comparison ─────────────────
def test_latency():
    print("\n[TEST 1] Latency: Local vs Cache vs Recursive")
    print("-" * 50)

    results = {"local": [], "recursive_first": [], "recursive_cached": []}

    # Local domains
    for d in LOCAL_DOMAINS:
        r = send_query(d)
        if r["latency_ms"]:
            results["local"].append(r["latency_ms"])
            print(f"  LOCAL     {d:<25} {r['latency_ms']}ms")

    # Recursive (first hit — no cache)
    for d in RECURSIVE_DOMAINS:
        r = send_query(d)
        if r["latency_ms"]:
            results["recursive_first"].append(r["latency_ms"])
            print(f"  RECURSIVE {d:<25} {r['latency_ms']}ms")

    # Recursive (second hit — should be cached)
    time.sleep(0.5)
    for d in RECURSIVE_DOMAINS:
        r = send_query(d)
        if r["latency_ms"]:
            results["recursive_cached"].append(r["latency_ms"])
            print(f"  CACHED    {d:<25} {r['latency_ms']}ms")

    avg = lambda lst: round(sum(lst) / len(lst), 2) if lst else 0
    summary = {
        "avg_local_ms":            avg(results["local"]),
        "avg_recursive_first_ms":  avg(results["recursive_first"]),
        "avg_recursive_cached_ms": avg(results["recursive_cached"]),
    }
    print(f"\n  Avg Local     : {summary['avg_local_ms']}ms")
    print(f"  Avg Recursive : {summary['avg_recursive_first_ms']}ms")
    print(f"  Avg Cached    : {summary['avg_recursive_cached_ms']}ms")
    speedup = round(summary["avg_recursive_first_ms"] / summary["avg_recursive_cached_ms"], 2) if summary["avg_recursive_cached_ms"] > 0 else 0
    print(f"  Cache Speedup : {speedup}x faster")
    summary["cache_speedup"] = speedup
    return summary


# ── Test 2: Concurrent query throughput ────────
def test_concurrent(num_queries: int = 50):
    print(f"\n[TEST 2] Concurrent Throughput ({num_queries} queries)")
    print("-" * 50)

    all_domains = (LOCAL_DOMAINS + RECURSIVE_DOMAINS) * 10
    domains     = random.choices(all_domains, k=num_queries)

    results  = []
    lock     = threading.Lock()

    def worker(domain):
        r = send_query(domain)
        with lock:
            results.append(r)

    start = time.time()
    threads = [threading.Thread(target=worker, args=(d,)) for d in domains]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    elapsed = time.time() - start

    successful  = [r for r in results if r["success"]]
    latencies   = [r["latency_ms"] for r in successful if r["latency_ms"]]
    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else 0
    throughput  = round(num_queries / elapsed, 2)

    print(f"  Total Queries : {num_queries}")
    print(f"  Successful    : {len(successful)}")
    print(f"  Total Time    : {round(elapsed, 2)}s")
    print(f"  Throughput    : {throughput} queries/sec")
    print(f"  Avg Latency   : {avg_latency}ms")

    return {
        "total":        num_queries,
        "successful":   len(successful),
        "elapsed_sec":  round(elapsed, 2),
        "throughput":   throughput,
        "avg_latency":  avg_latency,
    }


# ── Test 3: Query load scaling ─────────────────
def test_load_scaling():
    print(f"\n[TEST 3] Load Scaling (increasing query count)")
    print("-" * 50)

    counts  = [10, 20, 50, 100]
    results = []

    for n in counts:
        domains    = random.choices(LOCAL_DOMAINS + RECURSIVE_DOMAINS, k=n)
        times      = []
        lock       = threading.Lock()

        def worker(d):
            r = send_query(d)
            if r["latency_ms"]:
                with lock:
                    times.append(r["latency_ms"])

        start   = time.time()
        threads = [threading.Thread(target=worker, args=(d,)) for d in domains]
        for t in threads: t.start()
        for t in threads: t.join()
        elapsed = round(time.time() - start, 2)
        avg_lat = round(sum(times) / len(times), 2) if times else 0
        tput    = round(n / elapsed, 2) if elapsed > 0 else 0

        print(f"  {n:<5} queries → {elapsed}s  |  {tput} q/s  |  avg {avg_lat}ms")
        results.append({"queries": n, "elapsed": elapsed, "throughput": tput, "avg_latency": avg_lat})

    return results


# ── HTML Report ────────────────────────────────
def generate_report(t1, t2, t3):
    t3_queries    = [d["queries"]    for d in t3]
    t3_throughput = [d["throughput"] for d in t3]
    t3_latency    = [d["avg_latency"] for d in t3]

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<title>DNS Server – Performance Evaluation</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.0/chart.umd.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Syne:wght@400;700;800&family=Share+Tech+Mono&display=swap" rel="stylesheet"/>
<style>
  :root {{ --bg:#0a0d14; --surface:#111622; --border:#1e2a40; --accent:#00d4ff; --accent2:#7b61ff; --green:#00ff9d; --text:#c8d6f0; --muted:#4a5a7a; }}
  *{{ box-sizing:border-box; margin:0; padding:0; }}
  body{{ background:var(--bg); color:var(--text); font-family:'Syne',sans-serif; padding:2rem; }}
  body::before{{ content:''; position:fixed; inset:0; pointer-events:none; z-index:0;
    background-image:linear-gradient(rgba(0,212,255,.03) 1px,transparent 1px),linear-gradient(90deg,rgba(0,212,255,.03) 1px,transparent 1px);
    background-size:40px 40px; }}
  .wrap{{ position:relative; z-index:1; max-width:1000px; margin:0 auto; }}
  h1{{ font-size:2.2rem; font-weight:800; background:linear-gradient(135deg,var(--accent),var(--accent2));
    -webkit-background-clip:text; -webkit-text-fill-color:transparent; background-clip:text; margin-bottom:.3rem; }}
  .subtitle{{ color:var(--muted); font-size:.9rem; margin-bottom:2.5rem; font-family:'Share Tech Mono',monospace; }}
  .cards{{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:1rem; margin-bottom:2.5rem; }}
  .card{{ background:var(--surface); border:1px solid var(--border); border-radius:10px; padding:1.2rem 1.5rem; position:relative; overflow:hidden; }}
  .card::before{{ content:''; position:absolute; top:0; left:0; right:0; height:2px; background:linear-gradient(90deg,var(--accent),var(--accent2)); }}
  .card-label{{ font-size:.7rem; text-transform:uppercase; letter-spacing:.12em; color:var(--muted); margin-bottom:.4rem; }}
  .card-value{{ font-family:'Share Tech Mono',monospace; font-size:1.4rem; color:var(--green); font-weight:700; }}
  .section{{ background:var(--surface); border:1px solid var(--border); border-radius:10px; padding:1.5rem; margin-bottom:2rem; }}
  .section h2{{ font-size:1rem; font-weight:700; margin-bottom:1.2rem; color:var(--accent); text-transform:uppercase; letter-spacing:.1em; }}
  canvas{{ max-height:280px; }}
  .bar-row{{ display:grid; grid-template-columns:1fr 1fr 1fr; gap:1rem; margin-top:.5rem; }}
  .bar{{ background:var(--bg); border-radius:8px; padding:1rem; }}
  .bar-label{{ font-size:.75rem; color:var(--muted); margin-bottom:.5rem; font-family:'Share Tech Mono',monospace; }}
  .bar-fill{{ height:36px; border-radius:6px; display:flex; align-items:center; padding:0 1rem; font-family:'Share Tech Mono',monospace; font-size:.85rem; font-weight:700; }}
  .bl{{ background:linear-gradient(90deg,rgba(0,255,157,.3),rgba(0,255,157,.1)); color:var(--green); }}
  .br{{ background:linear-gradient(90deg,rgba(255,77,109,.3),rgba(255,77,109,.1)); color:#ff4d6d; }}
  .bc{{ background:linear-gradient(90deg,rgba(0,212,255,.3),rgba(0,212,255,.1)); color:var(--accent); }}
  footer{{ text-align:center; color:var(--muted); font-size:.75rem; margin-top:2rem; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>DNS Server Performance Report</h1>
  <div class="subtitle">Custom DNS Server · Target: {SERVER}:{PORT} · {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>

  <div class="cards">
    <div class="card"><div class="card-label">Avg Local Latency</div><div class="card-value">{t1['avg_local_ms']}ms</div></div>
    <div class="card"><div class="card-label">Avg Recursive</div><div class="card-value">{t1['avg_recursive_first_ms']}ms</div></div>
    <div class="card"><div class="card-label">Avg Cached</div><div class="card-value">{t1['avg_recursive_cached_ms']}ms</div></div>
    <div class="card"><div class="card-label">Cache Speedup</div><div class="card-value">{t1['cache_speedup']}x</div></div>
    <div class="card"><div class="card-label">Throughput</div><div class="card-value">{t2['throughput']} q/s</div></div>
    <div class="card"><div class="card-label">Success Rate</div><div class="card-value">{round(t2['successful']/t2['total']*100)}%</div></div>
  </div>

  <div class="section">
    <h2>Test 1 · Latency: Local vs Recursive vs Cached</h2>
    <div class="bar-row">
      <div><div class="bar-label">Local Records</div><div class="bar-fill bl">{t1['avg_local_ms']}ms</div></div>
      <div><div class="bar-label">Recursive (first hit)</div><div class="bar-fill br">{t1['avg_recursive_first_ms']}ms</div></div>
      <div><div class="bar-label">Recursive (cached)</div><div class="bar-fill bc">{t1['avg_recursive_cached_ms']}ms  ({t1['cache_speedup']}x faster)</div></div>
    </div>
  </div>

  <div class="section">
    <h2>Test 3 · Throughput vs Query Load</h2>
    <canvas id="chartThroughput"></canvas>
  </div>

  <div class="section">
    <h2>Test 3 · Average Latency vs Query Load</h2>
    <canvas id="chartLatency"></canvas>
  </div>

  <div class="section">
    <h2>Observations & Analysis</h2>
    <p style="line-height:1.8;color:#a0b4cc;">
      <strong style="color:var(--accent)">Local records</strong> resolve in under {t1['avg_local_ms']}ms on average —
      no network round-trip needed, just a dictionary lookup.<br/><br/>
      <strong style="color:#ff4d6d">Recursive queries</strong> take ~{t1['avg_recursive_first_ms']}ms as they require
      forwarding to upstream DNS (8.8.8.8) and waiting for a response.<br/><br/>
      <strong style="color:var(--green)">Cached responses</strong> drop to ~{t1['avg_recursive_cached_ms']}ms —
      a <strong style="color:var(--green)">{t1['cache_speedup']}x speedup</strong> over recursive queries,
      since the answer is served directly from memory.<br/><br/>
      Under concurrent load, the server handled <strong style="color:var(--accent)">{t2['throughput']} queries/second</strong>
      with a {round(t2['successful']/t2['total']*100)}% success rate, demonstrating stable multi-threaded performance.
    </p>
  </div>
  <footer>Custom DNS Server · Computer Networks Project · B.Tech CSE 2nd Year</footer>
</div>
<script>
new Chart(document.getElementById('chartThroughput'), {{
  type: 'line',
  data: {{
    labels: {json.dumps(t3_queries)},
    datasets: [{{ label: 'Throughput (queries/sec)', data: {json.dumps(t3_throughput)},
      borderColor:'#00d4ff', backgroundColor:'rgba(0,212,255,0.08)',
      pointBackgroundColor:'#00d4ff', tension:0.3, fill:true, borderWidth:2 }}]
  }},
  options: {{ responsive:true,
    plugins:{{ legend:{{ labels:{{ color:'#c8d6f0' }} }} }},
    scales:{{
      x:{{ title:{{ display:true, text:'Number of Queries', color:'#4a5a7a' }}, grid:{{ color:'#1e2a40' }}, ticks:{{ color:'#4a5a7a' }} }},
      y:{{ title:{{ display:true, text:'Queries/sec', color:'#4a5a7a' }}, grid:{{ color:'#1e2a40' }}, ticks:{{ color:'#4a5a7a' }} }}
    }}
  }}
}});
new Chart(document.getElementById('chartLatency'), {{
  type: 'bar',
  data: {{
    labels: {json.dumps(t3_queries)},
    datasets: [{{ label: 'Avg Latency (ms)', data: {json.dumps(t3_latency)},
      backgroundColor:'rgba(123,97,255,0.3)', borderColor:'#7b61ff', borderWidth:2, borderRadius:6 }}]
  }},
  options: {{ responsive:true,
    plugins:{{ legend:{{ labels:{{ color:'#c8d6f0' }} }} }},
    scales:{{
      x:{{ title:{{ display:true, text:'Number of Queries', color:'#4a5a7a' }}, grid:{{ color:'#1e2a40' }}, ticks:{{ color:'#4a5a7a' }} }},
      y:{{ title:{{ display:true, text:'Avg Latency (ms)', color:'#4a5a7a' }}, grid:{{ color:'#1e2a40' }}, ticks:{{ color:'#4a5a7a' }} }}
    }}
  }}
}});
</script>
</body>
</html>"""

    with open("dns_performance_report.html", "w", encoding="utf-8") as f:
        f.write(html)
    print("\n[+] Report saved → dns_performance_report.html")


if __name__ == "__main__":
    print("=" * 55)
    print("  DNS SERVER — PERFORMANCE EVALUATION")
    print("=" * 55)
    print(f"  Server : {SERVER}:{PORT}")
    print("=" * 55)
    print("\n⚠️  Make sure server.py is running before this!\n")

    t1 = test_latency()
    t2 = test_concurrent(50)
    t3 = test_load_scaling()
    generate_report(t1, t2, t3)

    print("\n✅ All tests complete!")
