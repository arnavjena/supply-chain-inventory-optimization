"""Create a portable Power BI project with embedded Power Query tables."""

from pathlib import Path
import json
import pandas as pd

ROOT = Path("powerbi")
REPORT = ROOT / "Stock.Report"
DEF = REPORT / "definition"
MODEL = ROOT / "Stock.SemanticModel"
BASE = "https://developer.microsoft.com/json-schemas/fabric/"
SCHEMA = BASE + "item/report/definition/"


def write(path, body):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf8")


def schema(kind, version="1.0.0"):
    return SCHEMA + kind + "/" + version + "/schema.json"


def table(name, df, measures):
    cols = []
    mtypes = []
    for k, d in df.dtypes.items():
        kind = "int64" if d.kind == "i" else "double" if d.kind == "f" else "string"
        cols.append(dict(name=k, dataType=kind, sourceColumn=k, summarizeBy="none"))
        mtypes.append('#"' + k + '" = ' + ("text" if kind == "string" else "number"))
    rows = [
        json.dumps(list(row)).replace("[", "{").replace("]", "}")
        for row in df.itertuples(index=False, name=None)
    ]
    query = "#table(type table [" + ", ".join(mtypes) + "],{" + ", ".join(rows) + "})"
    return dict(
        name=name,
        columns=cols,
        partitions=[
            dict(name=name, mode="import", source=dict(type="m", expression=query))
        ],
        measures=[
            dict(name=k, expression=v[0], formatString=v[1])
            for k, v in measures.items()
        ],
    )


def visual(page, i, kind, roles, pos, title):
    name = f"{page:010x}{i:010x}"
    state = {}
    for role, fields in roles.items():
        series = []
        for tab, field, is_measure in fields:
            item = {"Expression": {"SourceRef": {"Entity": tab}}, "Property": field}
            series.append(
                dict(
                    field={"Measure" if is_measure else "Column": item},
                    queryRef=tab + "." + field,
                    nativeQueryRef=field,
                )
            )
        state[role] = dict(projections=series)

    def literal(s):
        return dict(expr={"Literal": {"Value": s}})

    props = dict(show=literal("true"), text=literal("'" + title + "'"))
    v = dict(
        visualType=kind,
        query=dict(queryState=state),
        visualContainerObjects=dict(title=[dict(properties=props)]),
    )
    x, y, w, h = pos
    write(
        DEF / "pages" / f"{page:020x}" / "visuals" / name / "visual.json",
        {
            "$schema": schema("visualContainer", "2.1.0"),
            "name": name,
            "position": dict(x=x, y=y, width=w, height=h, z=i, tabOrder=i),
            "visual": v,
        },
    )


def build():
    write(
        ROOT / "Stock.pbip",
        {
            "$schema": BASE + "pbip/pbipProperties/1.0.0/schema.json",
            "version": "1.0",
            "artifacts": [{"report": {"path": "Stock.Report"}}],
            "settings": {"enableAutoRecovery": True},
        },
    )
    write(
        REPORT / "definition.pbir",
        {
            "$schema": BASE + "item/report/definitionProperties/2.0.0/schema.json",
            "version": "4.0",
            "datasetReference": {"byPath": {"path": "../Stock.SemanticModel"}},
        },
    )
    write(
        MODEL / "definition.pbism",
        {
            "$schema": BASE
            + "item/semanticModel/definitionProperties/1.0.0/schema.json",
            "version": "1.0",
            "settings": {},
        },
    )
    a = pd.read_csv("reports/policy_results.csv").query(
        "scenario=='Base' and store=='All'"
    )[
        [
            "policy",
            "stockout_pct",
            "fill_pct",
            "storage_usd",
            "delivery_usd",
            "net_usd",
            "units_short",
        ]
    ]
    a.columns = [
        "Policy",
        "ShortageRate",
        "Fill",
        "Storage",
        "Delivery",
        "Contribution",
        "ShortUnits",
    ]
    b = pd.read_csv("reports/purchase_plan.csv")[
        [
            "store_id",
            "item_id",
            "on_hand",
            "already_ordered",
            "buy_cases",
            "buy_units",
            "purchase_usd",
        ]
    ]
    b.columns = ["Store", "Item", "Opening", "Transit", "Packs", "Units", "Spend"]
    num = "#,0"
    cash = "$#,0.00"
    m = {
        "Profit contribution": ("AVERAGE(Policies[Contribution])", cash),
        "Demand filled": ("AVERAGE(Policies[Fill])/100", "0.0%"),
        "Stockout rate": ("AVERAGE(Policies[ShortageRate])/100", "0.0%"),
        "Storage cost": ("AVERAGE(Policies[Storage])", cash),
        "Inbound cost": ("AVERAGE(Policies[Delivery])", cash),
        "Units short": ("AVERAGE(Policies[ShortUnits])", num),
    }
    n = {
        title: (f"SUM(Orders[{field}])", fmt)
        for title, field, fmt in [
            ("Cases to buy", "Packs", num),
            ("Units to buy", "Units", num),
            ("Purchase cost", "Spend", cash),
            ("In transit", "Transit", num),
            ("In stock", "Opening", num),
        ]
    }
    write(
        MODEL / "model.bim",
        dict(
            name="Stock",
            compatibilityLevel=1600,
            model=dict(
                culture="en-US",
                defaultPowerBIDataSourceVersion="powerBI_V3",
                sourceQueryCulture="en-US",
                tables=[table("Policies", a, m), table("Orders", b, n)],
            ),
        ),
    )
    write(
        DEF / "version.json", {"$schema": schema("versionMetadata"), "version": "2.0.0"}
    )
    write(
        DEF / "report.json",
        {
            "$schema": schema("report"),
            "layoutOptimization": "None",
            "themeCollection": {
                "baseTheme": dict(
                    name="CY24SU10",
                    type="SharedResources",
                    reportVersionAtImport="5.59",
                )
            },
        },
    )
    pages = [f"{i:020x}" for i in (1, 2)]
    write(
        DEF / "pages" / "pages.json",
        {
            "$schema": schema("pagesMetadata"),
            "pageOrder": pages,
            "activePageName": pages[0],
        },
    )
    for page, (tab, title, keys, measures, metrics) in enumerate(
        [
            (
                "Policies",
                "Restocking comparison",
                ["Policy"],
                m,
                ["Demand filled", "Profit contribution"],
            ),
            (
                "Orders",
                "Order for 21 May 2016",
                ["Store", "Item"],
                n,
                ["Cases to buy", "Purchase cost"],
            ),
        ],
        1,
    ):
        write(
            DEF / "pages" / pages[page - 1] / "page.json",
            {
                "$schema": schema("page"),
                "name": pages[page - 1],
                "displayName": title,
                "displayOption": "FitToPage",
                "width": 1280,
                "height": 800,
            },
        )
        for j, metric in enumerate(metrics):
            visual(
                page,
                j + 1,
                "clusteredBarChart",
                {"Category": [(tab, keys[0], False)], "Y": [(tab, metric, True)]},
                [20 + j * 630, 20, 610, 325],
                metric + " by " + keys[0].lower(),
            )
        visual(
            page,
            3,
            "tableEx",
            {
                "Values": [(tab, k, False) for k in keys]
                + [(tab, k, True) for k in measures]
            },
            [20, 365, 1240, 415],
            "Base case | 100 simulations per policy"
            if page == 1
            else "LightGBM + optimizer | One illustrative order",
        )


if __name__ == "__main__":
    build()
