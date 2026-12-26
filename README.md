# Zippto NightShift Intelligence

[Read the CFO memo and analysis](Zippto_Night_Owl_Report.pdf) · [12 answers and queries](outputs/answer_table.csv) · [SQL](sql/answers.sql)

**Decision:** Do not scale a blanket fee waiver. Near-break-even store pilots (Bengaluru and Mumbai); redesign or test consolidation in Gurugram/Hyderabad. Night demand has a high repeat rate, but does not establish a durable causal day habit.

## Submission contents

- `Zippto_Night_Owl_Report.pdf` — full report, page 1 is the single-page CFO memo; 12 answers with exact SQL; methods, results and AI judgment.
- `sql/answers.sql` — 12 numbered SQL queries (SQLite).
- `pipeline.py` — source ingestion, normalized timestamps and IDs, refunds, quality assertions and cost allocation.
- `analysis.py` — SQL outputs, randomized-cohort analysis incl. zero-order users, 95% CIs/p-values, balance/novelty, forecast and store break-even.
- `app.py` — interactive Streamlit dashboard with city, IST hour band, study weeks and treatment group filters; drill-down, experiment, store decision, forecast and deterministic Q&A tabs.
- `outputs/answer_table.csv` and all analysis CSVs/JSONs — exact results.
- `tests.py` — reconciles filtered dashboard KPIs against direct SQL.
- `data/dashboard_*.csv.gz` — small derived dashboard inputs; no raw order, customer or rider IDs, timestamp or registration dates. Customer keys are pseudonymous, **not anonymous**; used solely to compute exact repeat within filters.

## Run the dashboard

Python 3.11+ recommended.

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Packaged derived data means no data download is needed for the dashboard. Select "Since launch" (default) or "All 16 weeks" and use filters. The Experiment and Forecast tabs are deliberately full-cohort/network and labelled. Store decision uses full launch window and selected cities. Store drill-down omits store-level repeat because privacy-minimized activity does not retain store ID.

## Reproduce from official raw dataset

Download [official competition dataset v1.1](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip), extract CSV/JSON files directly into `data/raw/` (do not commit raw data).
```bash
python pipeline.py --raw data/raw
python analysis.py
python export_dashboard.py
python tests.py
python make_report.py
```

The pipeline builds `outputs/zippto.sqlite` locally (not tracked). SQL can run in DB Browser for SQLite or Python sqlite3. Each query is standalone; raw_order_keys is a minimal raw auditing table retaining all raw rows. All financial values INR. Primary CM follows the supplied cost sheet formula exactly; refund-adjusted goods revenue is a sensitivity. The full 896-store-night calendar is charged, not just nights with deliveries.

## Explore the decision
Open **Profit simulator**. Compare the randomized arms at network scale, then model a separate pilot. Set the extra average fee to ₹10 and avoidable fixed costs to 20%. Lower demand from 0% to −5% to see the sign change. All demand inputs are hypothetical. The store view uses 56 nights for each enabled location. Volume thresholds are proposed management rules.

Run `python smoke_test.py` from the repository root to test the packaged data, dashboard filters, scenarios and arm projections without raw files. The chat uses predefined metric rules. The simulator uses the observed order mix, with optional refund sensitivity.

## Interpretation guardrails
- Night = local hour 0–3 only; post-launch = 28 Sep–22 Nov inclusive (study weeks 9–16).
- Refunds attributed to parent order, including refunds posted 23 Nov. Not counted as separate delivery events.
- Night repeat is descriptive, not customer lifetime value or causal habit; experiment fee waiver, not night-service availability, randomized.
- AOV/CM ratios use group totals, CIs based on customer-level influence values. Primary Q12 frequency comparison uses all assigned users. CM/order is a ratio; the variable CM per assigned user is the key causal margin outcome. Shared capacity costs introduce interference.
- No order is "converted" without a delivered order; no browsing sessions supplied. Some baseline differences exist, and regression sensitivity includes city, tenure and baseline activity.
- Forecast is a simple 8-week demand extrapolation with scenario band, not a calibrated probabilistic interval.
- AI-assisted code, human verification still required by submitter; see report and test output.

## Walkthrough
1. Why dedup by order ID after normalization? Exactly matching rows undercount duplicate exports; all attributes reconcile after city/time corrections.
2. Why cost-store calendar? Paying ₹2,300 for a store-night is independent of order count. Allocating only observed nights would overstate profit if there were zero deliveries.
3. What can go wrong with the experiment? Imbalance, shared store capacity, dependent orders, multiple testing, and post-treatment conditioning; measured effect is fee waiver, not effect of launch.
