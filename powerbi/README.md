# Power BI Desktop

Download the repository as a ZIP and extract it. Keep Stock.pbip, Stock.Report and Stock.SemanticModel together. Open Stock.pbip in a recent version of Power BI Desktop with project support enabled. Select **Refresh** on first open to load the two embedded Power Query tables.

- **Restocking comparison** shows the five policies under base conditions. Select a policy to inspect service, contribution and costs.
- **Order for 21 May 2016** shows the illustrative LightGBM + optimizer purchase plan. Select a store to inspect product quantities.

The two pages use independent tables because the order is one simulated snapshot and the policy comparison is an average over 100 paths. The project embeds only these summary rows. After changing the source reports, regenerate with `python -m app.powerbi`. This replaces the generated report files.

The project and report JSON files were checked against Microsoft schemas. Desktop rendering and refresh need verification on Windows. The [browser dashboard](../docs/index.html) works separately and also covers the four stress scenarios. For manual Power BI import, the matching CSV files are [policy results](../reports/policy_results.csv) filtered to Base and All, and the [order](../reports/purchase_plan.csv).
