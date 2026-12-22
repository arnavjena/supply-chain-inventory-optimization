# Start with the data

[Browse the 4,992 rows](weekly_sales.csv) · [Save the CSV](https://raw.githubusercontent.com/arnavjena/supply-chain-inventory-optimization/main/data/weekly_sales.csv) · [Get the original M5 archive](https://raw.githubusercontent.com/Nixtla/m5-forecasts/main/datasets/m5.zip) · [Kaggle competition](https://www.kaggle.com/competitions/m5-forecasting-accuracy/data)

Each row covers **one product at one store during one Saturday–Friday week**. The 208 weeks run from 26 May 2012 to 20 May 2016. Total observed sales were 396,746 units. The source identifies products by code. It does not provide household product names.

| Column | Meaning |
|---|---|
| week | Sequential week in the original series, from 70 through 277 |
| week_start | Saturday when this sales week began |
| store_id | California store code CA_1, CA_2 or CA_3 |
| item_id | Household department product code |
| units | Sum of seven daily unit sales |
| events | Days with a first named calendar event, kept for exploration only |
| price_anchor | Median available selling price for the item and store in weeks 70–225, in US dollars. Used for the simulation, not the actual price in each week. |

## How to trace any value

1. In the [source ZIP hosted by Nixtla](https://github.com/Nixtla/m5-forecasts/tree/main/datasets), open sales_train_evaluation.csv. Match the item and store codes.
2. For week w, sum columns d_(7w−6) through d_(7w). For example, week 70 uses d_484 through d_490. The final two days of the archive's training period are excluded because they form a partial week.
3. Calendar dates and retail week keys come from calendar.csv. The [SQL query](../app/weekly.sql) joins sell_prices.csv by store, item and retail week. The price reference is frozen before the validation and test periods.

To reproduce the selection, [the preparation script](../app/prepare.py) finds HOUSEHOLD_1 products with sales in at least 140 of the 156 training weeks at **each** of the three stores. It keeps the eight with the highest combined training volume. Codes end in 019, 118, 277, 303, 334, 339, 459 and 465.

This is a derived educational sample. The raw competition files are not bundled. Credit goes to Walmart, the M5 competition organizers and the Nixtla archive maintainers. See [the original source and terms](https://www.kaggle.com/competitions/m5-forecasting-accuracy/rules) before reusing the underlying sales data.
