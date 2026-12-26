"""Run the SQL queries and draw the dashboard plus the machine comparison chart."""
from pathlib import Path
import re, sqlite3
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).parent
BLUE, ORANGE, GREY, INK, MUTED, GRID = "#257de0", "#f47230", "#c4c4c4", "#191919", "#666666", "#ebebeb"
plt.rcParams.update({"font.family": ["Inter", "DejaVu Sans"], "font.size": 11, "axes.edgecolor": GRID,
                     "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK,
                     "axes.labelcolor": MUTED, "xtick.major.size": 0, "ytick.major.size": 0})
db = sqlite3.connect(HERE / "data" / "production.db")
sql = dict(re.findall(r"-- name: (\w+)\n(.*?;)", (HERE / "sql" / "queries.sql").read_text(), re.S))
q = {name: pd.read_sql(text, db) for name, text in sql.items()}


def style(ax, title, sub, grid="y"):
    ax.spines[["top", "right", "left"]].set_visible(False)
    if grid:
        ax.grid(axis=grid, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.annotate(title, (0, 1), xycoords="axes fraction", xytext=(0, 32), textcoords="offset points",
                fontsize=13.5, fontweight="bold")
    ax.annotate(sub, (0, 1), xycoords="axes fraction", xytext=(0, 14), textcoords="offset points",
                fontsize=10.5, color=MUTED)


pct = lambda v, _: f"{v:.0f}%"
fig = plt.figure(figsize=(14, 11.4), facecolor="white")
gs = fig.add_gridspec(2, 2, left=.075, right=.965, top=.735, bottom=.075, hspace=.55, wspace=.2)
fig.text(.075, .957, "Production Quality Dashboard", fontsize=23, fontweight="bold")
fig.text(.075, .931, "8 machines, full year 2025 · simulated data", fontsize=12, color=MUTED)

k, life = q["kpis"].iloc[0], q["tool_life"].iloc[0]
down = q["machine_usage"]
tiles = [(f"{k.units:,.0f}", "units made"), (f"{k.defect_pct:.1f}%", "defect rate"),
         (f"{k.late_pct:.1f}%", "shipped late"), (f"{k.pending:.0f}", "jobs still to ship"),
         (f"{life.avg_holes:,.0f}", "holes per drill bit")]
for i, (big, small) in enumerate(tiles):
    fig.text(.075 + i * .186, .866, big, fontsize=26, fontweight="bold")
    fig.text(.075 + i * .186, .842, small, fontsize=11.5, color=MUTED)

ax = fig.add_subplot(gs[0, 0]); d = q["defects_by_wear"]
names = [f"{a}–\n{a+199}" for a in d.wear_from[:-1]] + [f"{d.wear_from.iloc[-1]}+"]
bars = ax.bar(names, d.defect_pct, width=.7, color=[ORANGE if a >= 1000 else BLUE for a in d.wear_from])
for b, v in zip(bars, d.defect_pct):
    ax.text(b.get_x() + b.get_width() / 2, v + .4, f"{v:.1f}%", ha="center", fontsize=10.5)
style(ax, "Defects climb once a bit passes 1,000 holes", "Defect rate by holes drilled before the job", None)
ax.set_yticks([]); ax.tick_params(axis="x", labelsize=10)

ax = fig.add_subplot(gs[0, 1]); d = q["defects_by_month"].pivot(index="month", columns="grp", values="defect_pct")
for col, c, lw in [("Other machines", GREY, 2), ("M05", ORANGE, 2.4)]:
    ax.plot(d.index, d[col], color=c, lw=lw, marker="o", ms=5, mec="white", mew=1)
    ax.text(12.25, d[col].iloc[-1], col.replace(" ", "\n"), va="center", fontsize=10.5)
ax.axvline(9, color=MUTED, lw=1, ls=":"); ax.text(8.9, 9.9, "September", ha="right", fontsize=10, color=MUTED)
ax.set_ylim(0, 10.6); ax.set_xlim(.7, 13.7); ax.yaxis.set_major_formatter(pct)
ax.set_xticks(range(1, 13), "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())
style(ax, "Machine M05 got worse from September", "Defect rate by month")

ax = fig.add_subplot(gs[1, 0]); d = q["late_reasons"].iloc[::-1]
bars = ax.barh(d.delay_reason, d.late_jobs, height=.5, color=[ORANGE if r == "Rework" else BLUE for r in d.delay_reason])
for b, n in zip(bars, d.late_jobs):
    ax.text(n + 3, b.get_y() + b.get_height() / 2, f"{n} jobs ({100*n/d.late_jobs.sum():.0f}%)", va="center", fontsize=11)
ax.set_xlim(0, d.late_jobs.max() * 1.28); ax.set_xticks([]); ax.tick_params(axis="y", labelsize=11.5, labelcolor=INK)
style(ax, "Most late shipments trace back to rework", "Late jobs by reason", None)

ax = fig.add_subplot(gs[1, 1]); d = down.iloc[::-1]; left = 0
for col, c in [("running", BLUE), ("idle", "#dedede"), ("down", ORANGE)]:
    ax.barh(d.machine_id, d[col], left=left, height=.62, color=c, edgecolor="white", lw=1.5, label=col.capitalize())
    for y, (v, l) in enumerate(zip(d[col], left if hasattr(left, "__len__") else [0] * len(d))):
        ax.text(l + v / 2, y, f"{v:.0f}%", ha="center", va="center", fontsize=9.5,
                color="white" if c == BLUE else INK)
    left = left + d[col]
ax.set_xlim(0, 100); ax.set_xticks([]); ax.tick_params(axis="y", labelsize=11, labelcolor=INK)
ax.legend(ncol=3, frameon=False, loc="upper center", bbox_to_anchor=(.5, -.01), fontsize=10.5, handlelength=1, handleheight=1)
style(ax, f"M07 is down {down.set_index('machine_id').down['M07']:.0f}% of the time", "Share of available hours by machine", None)
ax.spines["bottom"].set_visible(False)
fig.savefig(HERE / "charts" / "dashboard.png", dpi=170)

# --- raw rate vs. what is left after accounting for wear and item type ------
raw = q["defects_by_machine"].set_index("machine_id")
odds = pd.read_csv(HERE / "data" / "odds_ratios.csv").set_index("term")
fig, (a, b) = plt.subplots(1, 2, figsize=(11, 5.6), facecolor="white")
fig.subplots_adjust(left=.06, right=.97, top=.72, bottom=.13, wspace=.22)
fig.text(.06, .93, "M03 looked like a problem machine, but it just gets the hardest item", fontsize=15.5, fontweight="bold")
order = sorted(raw.index, reverse=True)
color = lambda m: ORANGE if m in ("M03", "M05") else GREY
a.barh(order, raw.defect_pct[order], height=.6, color=[color(m) for m in order])
for y, m in enumerate(order):
    a.text(raw.defect_pct[m] + .07, y, f"{raw.defect_pct[m]:.1f}%", va="center", fontsize=10.5)
a.set_xticks([]); a.set_xlim(0, 6); style(a, "Before", "Raw defect rate", None)
rows = [(m, "machine_id" + m) for m in order if m != "M01"]
rows = [r for r in rows if r[0] != "M05"]
pts = [("M05 from Sep*", "m05_late"), ("M05", "machine_idM05")]
labels = []
for m, t in sorted(rows + pts, key=lambda r: r[0], reverse=True):
    y = len(labels); labels.append(m); r = odds.loc[t]
    c = ORANGE if m[:3] in ("M03", "M05") else "#9a9a9a"
    b.plot([r.low, r.high], [y, y], color=c, lw=2.2); b.plot(r.odds_ratio, y, "o", color=c, ms=8, mec="white")
b.axvline(1, color=MUTED, lw=1, ls=":"); b.set_yticks(range(len(labels)), labels)
b.set_xticks([1, 1.5, 2, 2.5], ["Same as M01", "1.5×", "2×", "2.5×"]); b.set_xlim(.6, 2.75)
style(b, "After", "Odds of a defect vs M01, same wear and item type", None)
for x in (a, b): x.tick_params(axis="y", labelsize=11, labelcolor=INK)
fig.text(.06, .03, "Simulated data. Bars show 95% confidence intervals.  *Compared with M05 before September.", fontsize=9.5, color=MUTED)
fig.savefig(HERE / "charts" / "machine_comparison.png", dpi=180)
