# Walkthrough (practice explaining, not memorizing)

**Data cleaning.** Start with 340,249 raw rows. Convert timestamp-stamped UTC rows (+5:30) before launch/hour grouping; 17,710 raw rows switch day/night. Normalize city spelling. Validate all duplicates match after normalization; remove 3,702, including 2,569 non-exact copies. Remove 900 unique test rows, exclude 8,661 cancels and attach 10,005 separate negative refund events to delivered parents. End with 316,981 delivered orders.

**Margin.** The supplied cost sheet: 22% of (GMV minus discount) plus delivery fee; subtract rider rate by local hour, ₹7 packaging and ₹2,300 per night-enabled store per night. 16 × 56 × ₹2,300 = ₹20,60,800. Divide city totals by city orders, not unweighted mean of stores. A separate sensitivity deducts refund-adjusted goods contribution. Night CM is -₹21.52/order (-₹24.36 refund-adjusted); day ₹97.17/order (₹94.88 refund-adjusted). Night variable CM is +₹48.71, so fixed operations are decisive.

**Experiment.** 21,098 free / 20,902 control users. Denominator includes every assigned user, including zero delivered orders. Night orders/user .746706 vs .650129. Difference .096577; 95% CI [.066960,.126193], p = 1.66e-10; lift 14.85%. Randomization sample-ratio p=.341. Pre-active share and tenure differ slightly; adjusted effects agree. Week 9 +36.57%, W16 -0.03%. Conversion not significant; night variable profit/user is ₹12.48 lower, and evidence of day spillover is weak.

**Decision.** End universal fee waivers through a controlled test. Preserve strongest coverage and experimentally try cost/labor changes at near-break-even Bengaluru/Mumbai stores. Reconfigure loss-making stores subject to delivery coverage, rider capacity, SLA and consumer welfare. Use holdout stores / users to measure incremental contribution and longer-term retention rather than shutdown based on correlations.

**AI oversight.** In exploratory analysis the AI initially used exact row duplicates (1,133), which left 2,569 logically duplicated rows; checked IDs and canonical equality to correct. AI also helped generate SQL and app code. Review every result, run `python tests.py`, and be honest that you used AI. No claims about direct human review until you personally complete it.

## One-minute live demonstration

Open Profit simulator with all cities. Paid delivery for everyone still projects a loss of ₹3.68 lakh. The model multiplies the control arm's variable contribution by 42,000 assigned users and charges all 896 store-nights once. It assumes rollout does not change congestion or behaviour.

In the separate pilot using the observed mix, add ₹10 per order and save 20% of store costs. At unchanged volume the network earns ₹74,077. At −5% demand it loses ₹12,059. These are sensitivity tests. We need a randomized pilot to measure price response and verify which costs are avoidable. Even at unchanged volume only eight stores cover costs under this scenario.
