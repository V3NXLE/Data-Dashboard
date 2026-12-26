"""Clean the raw exports, record every fix, and load the result into SQLite."""
from pathlib import Path
import sqlite3
import pandas as pd

HERE = Path(__file__).parent
RAW, CLEAN = HERE / "data" / "raw", HERE / "data" / "clean"
CLEAN.mkdir(parents=True, exist_ok=True)
fixes = []


def note(problem, rows, action):
    fixes.append({"problem": problem, "rows": int(rows), "action": action})


machines = pd.read_csv(RAW / "machines.csv")
tools = pd.read_csv(RAW / "tools.csv")
shipments = pd.read_csv(RAW / "shipments.csv")
log = pd.read_csv(RAW / "machine_log.csv")
jobs = pd.read_csv(RAW / "jobs.csv")

n = jobs.duplicated().sum()
jobs = jobs.drop_duplicates()
note("Duplicate job rows", n, "Removed")
assert jobs.job_id.is_unique

iso = jobs.date_made.str.match(r"^\d{4}-\d{2}-\d{2}$")
dates = pd.to_datetime(jobs.date_made.where(iso), format="%Y-%m-%d")
jobs["date_made"] = dates.fillna(pd.to_datetime(jobs.date_made.where(~iso), format="%d-%b-%Y"))
note("Dates in a second format", (~iso).sum(), "Converted to YYYY-MM-DD")

tidy = jobs.machine_id.str.strip().str.upper()
note("Machine IDs with wrong case or spaces", (tidy.notna() & (tidy != jobs.machine_id)).sum(), "Standardised")
missing = tidy.isna()
jobs["machine_id"] = tidy.fillna(jobs.tool_id.map(tools.set_index("tool_id").machine_id))
note("Missing machine IDs", missing.sum(), "Filled in from the tool record")

neg = jobs.quantity < 0
jobs.loc[neg, "quantity"] = jobs.loc[neg, "quantity"].abs()
note("Negative quantities", neg.sum(), "Sign corrected")

bad = jobs.defects > jobs.quantity
jobs = jobs[~bad]
note("More defects than units made", bad.sum(), "Excluded: the true count is unknown")

assert jobs.machine_id.isin(machines.machine_id).all()
assert jobs.defects.between(0, jobs.quantity).all()
jobs["defect_type"] = jobs.defect_type.fillna("")
jobs["date_made"] = jobs.date_made.dt.strftime("%Y-%m-%d")
jobs = jobs.sort_values("job_id")

with sqlite3.connect(HERE / "data" / "production.db") as db:
    for name, table in dict(machines=machines, jobs=jobs, tools=tools,
                            shipments=shipments, machine_log=log).items():
        table.to_csv(CLEAN / f"{name}.csv", index=False)
        table.to_sql(name, db, if_exists="replace", index=False)
pd.DataFrame(fixes).to_csv(HERE / "data" / "cleaning_log.csv", index=False)
print(pd.DataFrame(fixes).to_string(index=False), f"\nClean jobs: {len(jobs)}")
