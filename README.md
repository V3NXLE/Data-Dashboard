# Production Quality Dashboard

Which machines and drill bits cause defects, and what should change?

![Dashboard](charts/dashboard.png)

**All data is simulated.** No company data is used. The project recreates the type of analysis I did in a manufacturing co-op.

## What it found
- **Drill bit wear is the main cause of defects.** The defect rate is 2.0–2.4% for bits under 800 holes and 21.1% past 1,400.
- **Replacing bits at about 900 holes is cheapest:** roughly $91k a year instead of $117k (22% less). Anywhere from 900 to 1,000 is nearly as good.
- **M05 has a real problem.** From September, the odds of a defect are about 2.2 times higher, at the same wear and item type.
- **M03 does not.** Its raw defect rate is the second highest, but 74% of its units are item C, the hardest to make.
- **Rework is behind 62% of late shipments.**

## How it works
| Step | File | Tools |
|---|---|---|
| Simulate a year of messy factory records | `1_generate_data.py` | Python, NumPy |
| Clean them, log every fix, load a database | `2_clean_and_load.py` | pandas, SQLite |
| Logistic regression and Monte Carlo simulation | `3_model_and_simulate.R` | R, dplyr, ggplot2 |
| Query the database and draw the dashboard | `4_dashboard.py`, `sql/queries.sql` | SQL, Matplotlib |

Run it all:

    pip install -r requirements.txt
    Rscript -e 'install.packages(c("dplyr", "ggplot2"))'
    bash run_all.sh

## Limits
- The patterns were built into the simulation (see the top of `1_generate_data.py`), so this shows the method recovers them. It says nothing about a real factory.
- The best replacement point depends on assumed costs: $60 per bit, $30 per changeover, $25 per defective unit. Change them at the top of part 2 in the R script.
- Seven jobs listed more defects than units made. They were left out because the true counts are unknown.
