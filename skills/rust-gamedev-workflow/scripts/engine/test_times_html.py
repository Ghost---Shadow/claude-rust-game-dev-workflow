#!/usr/bin/env python3
"""
How long each test takes, as one HTML page.

Needs: Python 3.8+. Result files from tools/engine/tests.py.

    python test_times_html.py [--out docs/generated/test-times.html] [--results <dir>]

Reads every result file in KIT_TEST_OUT (default <OS temp dir>/kit-tests, written by tests.py) and keeps each test's
latest run: its time, its result and when. Writes one self-contained page (no scripts or fonts from the web): totals,
the packages by total time, and every test, sortable by clicking a column, filterable by name, with a bar for its time.
Re-run it after test runs for fresh times.
"""
import argparse
import datetime
import glob
import html
import json
import os
import re
import xml.etree.ElementTree as ET
import sys
import tempfile

_d = os.path.dirname(os.path.abspath(__file__))
while _d and not os.path.isfile(os.path.join(_d, "kitconfig.py")) and _d != os.path.dirname(_d):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)
import kitconfig  # noqa: E402

REPO = kitconfig.repo_root()


def latest(results_dir):
    """(package, target, test) -> (seconds, status, when), from the newest file that ran it."""
    tests = {}
    for path in sorted(glob.glob(os.path.join(results_dir, "*.json")), key=os.path.getmtime):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            for r in data["results"]:
                if r["status"] != "NOT CHECKED":
                    tests[(r["package"], r["target"], r["test"])] = (float(r["seconds"]), r["status"], data["when"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return tests


def fmt(secs):
    if secs >= 60:
        return f"{secs / 60:.1f} min"
    return f"{secs:.1f} s" if secs >= 1 else f"{secs * 1000:.0f} ms"


def page(tests):
    rows = []
    groups = {}
    for (package, target, test), (secs, status, when) in tests.items():
        rows.append({"cls": package, "mode": target, "test": test, "secs": round(secs, 3), "result": status, "when": when[:16]})
        g = groups.setdefault((package, target), [0.0, 0, 0])
        g[0] += secs
        g[1] += 1
        g[2] += status != "ok"
    total = sum(r["secs"] for r in rows)
    top = sorted(groups.items(), key=lambda kv: -kv[1][0])
    longest = max((r["secs"] for r in rows), default=1.0) or 1.0
    made = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    class_rows = "\n".join(
        f"<tr><td>{html.escape(c)}</td><td>{html.escape(m)}</td><td class=n>{n}</td><td class=n>{f}</td>"
        f"<td class=n data-v='{t:.3f}'>{fmt(t)}</td><td><div class=bar style='width:{100 * t / max(top[0][1][0], 1e-6):.1f}%'></div></td></tr>"
        for (c, m), (t, n, f) in top)
    data = json.dumps(sorted(rows, key=lambda r: -r["secs"])).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1">
<title>Test times</title>
<style>
:root {{ --bg:#fbfaf7; --fg:#1d1d1b; --muted:#6b6a65; --line:#e3e0d8; --bar:#5b8c6a; --fail:#b5452f; --head:#f1eee6; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#1b1b19; --fg:#ecebe6; --muted:#a3a29b; --line:#34332f; --bar:#7fb08c; --fail:#e0735d; --head:#25241f; }} }}
body {{ background:var(--bg); color:var(--fg); font:14px/1.45 system-ui, sans-serif; margin:0 auto; max-width:1200px; padding:16px; }}
h1 {{ font-size:22px; margin:8px 0 4px; }} h2 {{ font-size:17px; margin:28px 0 8px; }}
.muted {{ color:var(--muted); }}
.cards {{ display:flex; gap:12px; flex-wrap:wrap; margin:14px 0; }}
.card {{ border:1px solid var(--line); border-radius:8px; padding:10px 14px; min-width:170px; }}
.card b {{ display:block; font-size:20px; }}
table {{ border-collapse:collapse; width:100%; }}
th, td {{ border-bottom:1px solid var(--line); padding:4px 8px; text-align:left; vertical-align:middle; }}
th {{ background:var(--head); cursor:pointer; position:sticky; top:0; user-select:none; white-space:nowrap; }}
td.n, th.n {{ text-align:right; white-space:nowrap; }}
.bar {{ background:var(--bar); height:9px; border-radius:2px; min-width:1px; }}
.fail {{ color:var(--fail); font-weight:600; }}
input {{ font:inherit; padding:6px 8px; width:min(420px, 100%); border:1px solid var(--line); border-radius:6px; background:var(--bg); color:var(--fg); }}
.wrap {{ overflow-x:auto; }}
</style></head><body>
<h1>Test times</h1>
<p class=muted>Each test's latest run by <code>tests.py</code>, made {made} by <code>test_times_html.py</code>.</p>
<div class=cards>
<div class=card>All tests<b>{fmt(total)}</b><span class=muted>{len(rows)} tests</span></div>
<div class=card>Test binaries<b>{len(groups)}</b><span class=muted>with a recorded run</span></div>
</div>
<h2>Packages by total time</h2>
<div class=wrap><table id=classes><thead><tr><th>Package</th><th>Target</th><th class=n>Tests</th><th class=n>Not passed</th><th class=n>Total</th><th style="width:30%"></th></tr></thead>
<tbody>{class_rows}</tbody></table></div>
<h2>Every test</h2>
<p><input id=q placeholder="Filter by package or test name"></p>
<div class=wrap><table id=tests><thead><tr><th data-k=cls>Package</th><th data-k=test>Test</th><th data-k=mode>Target</th><th data-k=result>Result</th>
<th data-k=secs class=n>Time</th><th style="width:18%"></th><th data-k=when>Run</th></tr></thead><tbody></tbody></table></div>
<script>
const rows = {data};
const longest = {longest};
let key = "secs", desc = true;
const fmt = s => s >= 60 ? (s/60).toFixed(1)+" min" : s >= 1 ? s.toFixed(1)+" s" : Math.round(s*1000)+" ms";
const esc = s => String(s).replace(/[&<>"]/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}})[c]);
function draw() {{
  const q = document.getElementById("q").value.toLowerCase();
  const shown = rows.filter(r => !q || (r.cls + "." + r.test).toLowerCase().includes(q))
    .sort((a, b) => (a[key] < b[key] ? -1 : a[key] > b[key] ? 1 : 0) * (desc ? -1 : 1));
  document.querySelector("#tests tbody").innerHTML = shown.map(r =>
    `<tr><td>${{esc(r.cls)}}</td><td>${{esc(r.test)}}</td><td>${{esc(r.mode)}}</td><td class="${{r.result === "ok" ? "" : "fail"}}">${{r.result}}</td>` +
    `<td class=n>${{fmt(r.secs)}}</td><td><div class=bar style="width:${{(100*r.secs/longest).toFixed(1)}}%"></div></td><td>${{r.when}}</td></tr>`).join("");
}}
document.querySelectorAll("#tests th[data-k]").forEach(th => th.onclick = () => {{
  const k = th.dataset.k; desc = key === k ? !desc : k === "secs"; key = k; draw();
}});
document.getElementById("q").oninput = draw;
draw();
</script></body></html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(REPO, kitconfig.get("KIT_GENERATED_DIR", "docs/generated"), "test-times.html"))
    ap.add_argument("--results", default=kitconfig.get("KIT_TEST_OUT", os.path.join(tempfile.gettempdir(), "kit-tests")))
    a = ap.parse_args()
    tests = latest(a.results)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(page(tests))
    print(f"{len(tests)} tests -> {a.out}")


if __name__ == "__main__":
    main()
