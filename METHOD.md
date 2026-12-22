# From recorded sales to a purchase decision

## Experimental design

The data contains observed unit sales. It does not identify unfulfilled requests. If an item was already out of stock, sales may understate true demand. The replay treats recorded sales as demand. All policies observe this same history at the next review, even if one simulated policy lost a sale. This isolates ordering differences and assumes a demand signal that a real retailer might need to estimate.

| Period | Weeks | Purpose |
|---|---:|---|
| 26 May 2012 – 22 May 2015 | 156 | Choose items, set price references and train forecasts |
| 23 May – 20 November 2015 | 26 | Compare forecasts and collect errors for planning |
| 21 November 2015 – 20 May 2016 | 26 | Replay ordering against later sales |
| 21 May 2016 | One review | Make a sample order without scoring it against future sales |

## Forecasting

[Three pooled LightGBM regressors](app/forecast.py) predict one, two and three weeks ahead. Each has a Poisson objective for nonnegative sales counts. They use store and product categories, recent sales, rolling means, variability, changes in recent sales, the corresponding week a year earlier and annual sine and cosine terms. The first 52 weeks provide history. No training target crosses the training boundary. Parameters remain fixed during the replay. The weekly inputs update only as sales become available.

| Forecast | One week WAPE | Two weeks | Three weeks |
|---|---:|---:|---:|
| Four-week average | 22.25% | 24.58% | 25.98% |
| LightGBM | 24.49% | 26.93% | 28.36% |
| Same week last year | 50.17% | 50.62% | 50.87% |

Two- and three-week scores cover 600 and 576 predictions because the final weeks have incomplete follow-up. LightGBM narrowly led the four-week average in calibration, then lost on the test set. The [error file](reports/forecast_errors.csv) includes mean absolute error in units, WAPE and signed bias. Positive bias indicates overprediction.

## Operating assumptions

These are illustrative choices. The M5 files contain no purchase costs, storage contracts, opening stock, supplier delays or warehouse capacity.

| Input | Base case |
|---|---|
| Order cycle | Every Saturday before sales |
| Lead time | One week with 75% probability, two weeks otherwise |
| Case size | Six units of a single product |
| Initial stock | 1.5 times mean weekly sales in the final eight calibration weeks, rounded up |
| Store capacity | 3.5 times store sales per week in the final 13 calibration weeks, rounded down to cases |
| Shared warehouse dispatch | 112% of mean network sales across the same 13 weeks, rounded down to 340 cases |
| Gross margin | 28% of the fixed price reference |
| Storage | 1.2% of price per unit left at the end of the week |
| Inbound delivery | 1.5% of price per unit ordered |
| Shortfall | Lost sale, no backorder or additional penalty |

The central warehouse is represented by a shared weekly dispatch limit. Store space is reserved for all stock on hand and in transit. There is no model of upstream warehouse inventory, shelf dimensions or transfers between stores.

## Weekly decision

1. Receive deliveries due today. Add any shipments still in transit when calculating inventory position.
2. Compute the order using only earlier sales. Dispatch now. A delivery can arrive one or two Saturdays later.
3. Fill this week's demand from current stock. Record lost sales, charge storage on leftover units and carry the remainder forward.
4. Repeat for 26 weeks. Use the same delay draws across policies, one per store and week. Seed 21 creates 100 paired delivery histories. These do not represent 100 different sales histories.

**Benchmark.** Target 2.25 weeks of average sales from the last four weeks. This covers the weekly review interval plus expected lead time. The buffer variant adds one week. The forecast-only variant uses the first two LightGBM forecasts plus 25% of the third. All three buy whole cases and prioritize the largest proportional gaps under the same constraints.

**Risk-aware policies.** [The planner](app/inventory.py) draws 500 scenarios per review with seed 709. Each uses one of 24 complete three-week calibration error blocks for all 24 series together. The model adds those errors to the current forecast, clips negatives and sums two weeks plus a third if the delivery is late. This preserves shared variation within a block. Both LightGBM and the moving average have their own error samples.

For coverage demand D and committed stock s, the planner values expected units covered at gross margin, subtracts a holding charge on expected excess units and subtracts delivery cost. Each six-unit increment receives its marginal value. The benefit falls as inventory grows. Google OR-Tools solves a minimum-cost flow problem with one arc per profitable case, store space limits and a shared source. Unused capacity flows through a zero-cost bypass. This maximizes the one-review approximation. It cannot guarantee the best outcome across all 26 weeks. In particular, it approximates coverage before late deliveries and does not predict the exact timing of lost sales.

## Reading the financial results

- Contribution = units sold × price × 28% − storage − inbound delivery. Product cost is already included in the margin. The separate purchase order reports upfront cash at 72% of price.
- Stockout rate = product-store-weeks with any shortage divided by all product-store-weeks. Fill rate = units supplied divided by demand. Neither measures customer satisfaction directly.
- [Paired results](reports/paired_results.csv) show the difference from the four-week rule on each matched delivery schedule. The 5th–95th percentile range for LightGBM + optimizer was about $518–$1,122 in the base case. This is delivery uncertainty only. It is not a confidence interval for a new retailer.
- Unsold stock remains an asset at cost. A separate sensitivity subtracts 10% of the value of on-hand and in-transit stock at the end. This reduces the optimized advantage over the four-week rule to about $673.
- Alternative scenarios change one parameter at a time. Late deliveries rise to 50%, storage capacity falls to 2.8 weeks, carrying cost rises to 4%, or dispatch falls to 80%. Each policy is evaluated on the same draw within a scenario.

## What to test next

The sample favors fast-selling household products. Test slow movers before applying this to an entire catalogue. Measure actual shelf space, case sizes, landed costs and lost demand. Pilot the extra-buffer and optimized rules in matched stores, track tied-up cash and spoilage, and compare service levels before making permanent purchases.

The [example path](reports/example_path.csv) shows decisions from the first base-case delivery history. Forecast columns always show the LightGBM reference, even when another rule selects the order. The [full order export](reports/all_plans.csv) has 600 rows for 25 combinations of policy and conditions. Each order uses its own simulated inventory position.
