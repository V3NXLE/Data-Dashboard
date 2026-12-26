"""Simulate one year of factory records (2025) and save them as messy CSV exports.

Everything here is invented. No company data is used.
Built-in behaviour the analysis should be able to recover:
  - defects rise once a drill bit passes about 800 holes
  - machine M05 drifts out of calibration from 1 September
  - item C is harder to make, and most of it runs on M03
  - jobs with many defects need rework, which delays shipping
"""
from pathlib import Path
import numpy as np
import pandas as pd

rng = np.random.default_rng(2025)
RAW = Path(__file__).parent / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)
AS_OF = pd.Timestamp("2025-12-31")

machines = pd.DataFrame({
    "machine_id": [f"M{i:02d}" for i in range(1, 9)],
    "machine_type": ["Drill", "Drill", "Mill", "Drill", "Drill", "Mill", "Drill", "Mill"],
    "install_year": [2016, 2018, 2012, 2020, 2015, 2019, 2021, 2017],
})
HOLES_PER_UNIT = {"A": 3, "B": 4, "C": 5}
ITEM_EFFECT = {"A": 0.0, "B": 0.1, "C": 0.6}


def defect_probability(wear, item, machine, date):
    logit = -4.0 + ITEM_EFFECT[item] + 0.35 * max(0, wear - 800) / 100
    if machine == "M05" and date >= pd.Timestamp("2025-09-01"):
        logit += 0.9
    return 1 / (1 + np.exp(-logit))


jobs, tools, shipments, log = [], [], [], []
tool_no = job_no = 0
for m in machines.machine_id:
    def new_tool(day):
        global tool_no
        tool_no += 1
        return {"tool_id": f"T{tool_no:04d}", "machine_id": m, "date_fitted": day,
                "holes_drilled": 0, "date_replaced": pd.NaT}, rng.integers(700, 1700)

    days = pd.bdate_range("2025-01-02", "2025-12-23")
    tool, limit = new_tool(days[0])
    for day in days:
        down = float(np.clip(rng.gamma(0.6, 1.0), 0, 5))
        if m == "M07":
            down = min(down + rng.gamma(1.2, 0.9), 6)
        running = 0.0
        for _ in range(rng.choice([1, 2, 3], p=[0.35, 0.45, 0.20])):
            mix = [0.15, 0.15, 0.70] if m == "M03" else [0.50, 0.42, 0.08]
            item = rng.choice(["A", "B", "C"], p=mix)
            qty = int(rng.integers(15, 41))
            hours = qty * HOLES_PER_UNIT[item] * 0.022
            if running + hours > 10 - down:
                break
            if tool["holes_drilled"] >= limit:
                tool["date_replaced"] = day
                tools.append(tool)
                tool, limit = new_tool(day)
            running += hours
            job_no += 1
            jid = f"J{job_no:05d}"
            wear = tool["holes_drilled"]
            p = defect_probability(wear, item, m, day)
            defects = int(rng.binomial(qty, p))
            if defects == 0:
                kind = ""
            elif m == "M05" and day >= pd.Timestamp("2025-09-01"):
                kind = rng.choice(["Out of position", "Oversize hole", "Burr"], p=[.6, .25, .15])
            elif wear > 800:
                kind = rng.choice(["Oversize hole", "Burr", "Surface mark"], p=[.5, .4, .1])
            else:
                kind = rng.choice(["Surface mark", "Burr", "Oversize hole"], p=[.5, .3, .2])
            jobs.append([jid, day, m, tool["tool_id"], item, qty, defects, kind, wear])
            tool["holes_drilled"] += qty * HOLES_PER_UNIT[item]

            due = day + pd.Timedelta(days=10)
            wait, reason = 4 + rng.poisson(2.0), "None"
            if defects / qty >= 0.10:
                wait, reason = wait + 2 + rng.poisson(3.0), "Rework"
            elif rng.random() < 0.06:
                wait, reason = wait + rng.integers(3, 8), "Carrier"
            shipped = day + pd.Timedelta(days=int(wait))
            if shipped > AS_OF:
                shipments.append([jid, due, pd.NaT, "Pending", ""])
            else:
                late = shipped > due
                shipments.append([jid, due, shipped, "Shipped",
                                  (reason if reason != "None" else "Scheduling") if late else ""])
        log.append([day, m, round(running, 2), round(down, 2), round(10 - running - down, 2)])
    tools.append(tool)

jobs = pd.DataFrame(jobs, columns=["job_id", "date_made", "machine_id", "tool_id", "item_type",
                                   "quantity", "defects", "defect_type", "holes_before_job"])
tools = pd.DataFrame(tools)
shipments = pd.DataFrame(shipments, columns=["job_id", "due_date", "shipped_date", "status", "delay_reason"])
log = pd.DataFrame(log, columns=["date", "machine_id", "hours_running", "hours_down", "hours_idle"])

# --- make the exports messy, the way real ones are -------------------------
raw = jobs.copy()
raw["date_made"] = raw.date_made.dt.strftime("%Y-%m-%d")
i = rng.choice(raw.index, 220, replace=False)
raw.loc[i[:120], "date_made"] = pd.to_datetime(raw.loc[i[:120], "date_made"]).dt.strftime("%d-%b-%Y")
raw.loc[i[120:180], "machine_id"] = raw.loc[i[120:180], "machine_id"].str.lower() + " "
raw.loc[i[180:205], "machine_id"] = None                       # recoverable from the tool
raw["defects"] = raw.defects.astype(object)
raw.loc[i[205:212], "defects"] = raw.loc[i[205:212], "quantity"] * 10   # typing errors
raw["quantity"] = raw.quantity.astype(object)
raw.loc[i[212:], "quantity"] = -raw.loc[i[212:], "quantity"]   # sign errors
raw = pd.concat([raw, raw.sample(35, random_state=1)]).sample(frac=1, random_state=2)

machines.to_csv(RAW / "machines.csv", index=False)
raw.to_csv(RAW / "jobs.csv", index=False)
tools.to_csv(RAW / "tools.csv", index=False)
shipments.to_csv(RAW / "shipments.csv", index=False)
log.to_csv(RAW / "machine_log.csv", index=False)
print({n: len(d) for n, d in dict(machines=machines, jobs=raw, tools=tools,
                                  shipments=shipments, machine_log=log).items()})
