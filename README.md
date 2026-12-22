# How much stock should each store order?

A supply chain forecasting and inventory optimization project using Walmart sales from the M5 competition. The goal is to keep products available without tying up too much money in stock.

**[Open the exact data used here](data/weekly_sales.csv)** · [Download the CSV](https://raw.githubusercontent.com/arnavjena/supply-chain-inventory-optimization/main/data/weekly_sales.csv) · [Original M5 files, 50 MB](https://raw.githubusercontent.com/Nixtla/m5-forecasts/main/datasets/m5.zip) · [Kaggle source](https://www.kaggle.com/competitions/m5-forecasting-accuracy/data)

**[Download the interactive planner](https://github.com/arnavjena/supply-chain-inventory-optimization/raw/refs/heads/main/docs/index.html)** · [See the purchase order](reports/purchase_plan.csv) · [Power BI](powerbi/) · [Technical notes](METHOD.md)

Open the downloaded HTML file in a browser. Try changing **Base** to **Supply squeeze** to see how the recommendation changes when the supplier can deliver fewer cases.

![Stock planner comparing demand filled and the next order for three stores](reports/preview.webp)

## The decision

Imagine you buy eight household products for three stores. Every Saturday, you decide how many cases to order and which store should get them. Deliveries can take one or two weeks. Space is limited and unsold products cost money to store.

I replayed 26 weeks of real sales with 100 possible delivery schedules. **Sales are historical. Stock levels, supplier delays, costs and profit are simulated.** The comparison uses a four-week ordering rule as a benchmark. Walmart's internal ordering policy is unknown.

| Weekly ordering approach | Demand filled | Stockout rate | Storage + delivery | Profit contribution |
|---|---:|---:|---:|---:|
| Four-week average | 84.7% | 29.1% | $663 | $8,082 |
| LightGBM forecast alone | 85.4% | 26.2% | $685 | $8,129 |
| Four-week average + one extra week of stock | 96.4% | 8.5% | $1,063 | **$8,896** |
| Four-week average + optimizer | 97.0% | 5.6% | $1,147 | $8,872 |
| LightGBM + optimizer | **98.2%** | **3.5%** | $1,257 | $8,880 |

**What I would order.** If the business wants to fill at least 98% of requested units in the base scenario, I would pilot LightGBM with the optimizer. It met that target on average and added about $798 in simulated contribution against the four-week rule.

If the main goal is profit, I would start with one extra week of stock. It earned $16 more than the complex system across the period, while leaving about 650 additional units unfilled. That small dollar difference could easily change with the cost assumptions. When supplier capacity fell, the optimizer led on both measures.

A stockout means a product ran short at one store in one week. Demand filled measures how many units customers could actually buy. Profit contribution is sales margin after storage and inbound delivery costs. It excludes rent, payroll and other fixed expenses.

## An example purchase order

For the simulated Saturday review on **21 May 2016**, the LightGBM + optimizer policy would buy 207 cases of six units each. The next review is 28 May. Orders are expected on 28 May or 4 June.

| Store | Cases | Units | Estimated purchase cost |
|---|---:|---:|---:|
| CA_1 | 48 | 288 | $202.57 |
| CA_2 | 50 | 300 | $211.12 |
| CA_3 | 109 | 654 | $459.38 |
| **Total** | **207** | **1,242** | **$873.07** |

The 340-case limit is a ceiling. The system leaves capacity unused when more stock would have little value. This example uses one simulated inventory history. [See each item's stock, pending deliveries and order quantity](reports/purchase_plan.csv).

## Did machine learning predict sales better?

The four-week average was closer on the final 26 weeks. Its one-week error was **22.25%** versus **24.49%** for LightGBM. Here error means total absolute mistakes divided by total units sold, often called WAPE.

The biggest improvement came from deciding how much protection to buy against late shipments and uncertain sales. Changing only the forecast added about $46 to the benchmark. Combining the simple average with the optimizer added about $789.

[Forecast comparison](reports/forecast_errors.csv) · [All store results](reports/policy_results.csv) · [Profit sensitivity](reports/paired_results.csv) · [One complete replay](reports/example_path.csv)

## Where the data came from

The [M5 Forecasting – Accuracy competition](https://www.kaggle.com/competitions/m5-forecasting-accuracy) provides daily sales, calendar dates and prices. The [competition organizers](https://github.com/Mcompetitions/M5-methods) document the study. The downloadable archive above is hosted by [Nixtla](https://github.com/Nixtla/m5-forecasts).

The included [weekly data](data/weekly_sales.csv) contains 4,992 rows covering 208 weeks, eight products and three stores. It is enough to reproduce the analysis without signing in or downloading the full archive. [See the column guide and selection rules](data/README.md).

## Run it locally

Use Python 3.12 from the repository root. The first two commands below are for Windows PowerShell. On macOS or Linux, create and activate a virtual environment using your usual Python commands.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
python -m app.run
python -m app.dashboard
python -m app.powerbi
```

Open `docs/index.html` in your browser. To start from the original daily files, run `python -m app.prepare` before `python -m app.run`. The preparation step downloads the archive and checks it against the expected file fingerprint.

The model uses Python, DuckDB SQL, LightGBM, Monte Carlo simulation and Google OR-Tools. [How the calculations work and where they can fail](METHOD.md).
