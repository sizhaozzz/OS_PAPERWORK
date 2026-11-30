#!/usr/bin/env python3
"""Generate SVG bar chart for the PERIOD-only overhead measurement."""
import csv, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "rq3_period_overhead_summary.csv")
OUT = os.path.join(HERE, "..", "figures", "fig9_rq3_period_overhead.svg")

rows = []
with open(CSV, newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        rows.append((r["program"].replace("CVE-", "CVE "), float(r["slowdown"])))

rows.sort(key=lambda x: x[1])
n = len(rows)
W, H = 920, 560
left, right, top, bottom = 215, 860, 92, 500
plot_w = right - left
row_h = (bottom - top) / n

# log10 axis from 4 to 6
LO, HI = 4.0, 6.0
def xpos(v):
    l = math.log10(v)
    return left + (max(LO, min(HI, l)) - LO) / (HI - LO) * plot_w

parts = []
parts.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 {W} {H}" role="img">')
parts.append('<title>PERIOD-only slowdown vs native (10 CVEs)</title>')
parts.append('<desc>Log-scale slowdown of PERIOD controlled execution over native execution for 10 CVE benchmarks, measured on WSL2 kernel 6.18.</desc>')
parts.append('<rect x="0" y="0" width="%d" height="%d" fill="#ffffff"/>' % (W, H))
parts.append('<text x="32" y="40" font-family="Arial,Helvetica,sans-serif" font-size="20" font-weight="bold" fill="#1a1a1a">PERIOD overhead vs native execution</text>')
parts.append('<text x="32" y="64" font-family="Arial,Helvetica,sans-serif" font-size="13" fill="#555">10 CVE benchmarks, WSL2 kernel 6.18, log10 scale. Higher = slower.</text>')

# gridlines
for exp in (4, 5, 6):
    x = left + (exp - LO) / (HI - LO) * plot_w
    parts.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#e0e0e0" stroke-width="1"/>' % (x, top, x, bottom))
    parts.append('<text x="%.1f" y="%d" font-family="Arial,Helvetica,sans-serif" font-size="12" fill="#777" text-anchor="middle">10^%d</text>' % (x, bottom + 20, exp))

# paper reference band (2-30x) shown as a marker at far left with note
parts.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#2e7d32" stroke-width="2" stroke-dasharray="5 3"/>' % (left, top, left, bottom))
parts.append('<text x="%d" y="%d" font-family="Arial,Helvetica,sans-serif" font-size="11" fill="#2e7d32">paper Fig.7: 2-30x (off scale)</text>' % (left + 6, top - 8))

for i, (name, val) in enumerate(rows):
    y = top + i * row_h + row_h * 0.18
    bh = row_h * 0.64
    x = xpos(val)
    parts.append('<text x="%d" y="%.1f" font-family="Arial,Helvetica,sans-serif" font-size="13" fill="#333" text-anchor="end">%s</text>' % (left - 10, y + bh * 0.72, name))
    parts.append('<rect x="%d" y="%.1f" width="%.1f" height="%.1f" fill="#c0392b" rx="2"/>' % (left, y, x - left, bh))
    parts.append('<text x="%.1f" y="%.1f" font-family="Arial,Helvetica,sans-serif" font-size="12" fill="#1a1a1a">%.0fx</text>' % (x + 6, y + bh * 0.72, val))

parts.append('<text x="32" y="%d" font-family="Arial,Helvetica,sans-serif" font-size="11" fill="#666">native = Dry_Run=1 DBDS_Run=0 (median of 10); PERIOD = run_PDS.py -o (3 reps). slowdown = (total/schedule)/native.</text>' % (H - 22))
parts.append('<text x="32" y="%d" font-family="Arial,Helvetica,sans-serif" font-size="11" fill="#666">WSL2-specific: SCHED_DEADLINE sched_yield() costs ~20 ms per call here (see RQ3a), dominating each schedule.</text>' % (H - 8))
parts.append('</svg>')

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(parts))
print("wrote", OUT)
