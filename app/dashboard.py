"""Build one standalone browser demo with no network calls."""

from pathlib import Path
import json
import pandas as pd


def build():
    template = Path("app/dashboard.html").read_text(encoding="utf8")
    data = {}
    for key, file in [
        ("policies", "policy_results"),
        ("plans", "all_plans"),
        ("forecasts", "forecast_errors"),
    ]:
        df = pd.read_csv("reports/" + file + ".csv")
        if key == "forecasts":
            df = df[df.period == "test"]
        data[key] = dict(fields=df.columns.tolist(), rows=df.values.tolist())
    html = template.replace("__TABLES__", json.dumps(data, separators=(",", ":")))
    Path("docs/index.html").write_text(html, encoding="utf8")


if __name__ == "__main__":
    build()
