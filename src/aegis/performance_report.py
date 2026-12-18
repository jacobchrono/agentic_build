"""Presentation only. Monetary amounts in the model remain in absolute USD."""

from jinja2 import Environment, PackageLoader, StrictUndefined

SECTIONS = {
    "Earnings and cash flow · USD millions": {
        "sales": "Revenue",
        "gross": "Gross profit",
        "op": "Operating income",
        "profit": "Profit",
        "ocf": "Operating cash flow",
        "capex": "Capital spending",
        "fcf": "Free cash flow",
    },
    "Closing balances · USD millions": {
        "cash": "Cash and equivalents",
        "currentAssets": "Current assets",
        "currentDebt": "Current liabilities",
        "assets": "Assets",
        "liabilities": "Liabilities",
        "debt": "Noncurrent long-term debt",
        "equity": "Parent equity",
    },
    "Performance": {
        "sales_growth_pct": "Revenue growth",
        "fcf_growth_pct": "Free cash flow growth",
        "gross_margin_pct": "Gross margin",
        "operating_margin_pct": "Operating margin",
        "net_margin_pct": "Net margin",
        "net_margin_change_pp": "Net margin change",
        "ocf_margin_pct": "Operating cash margin",
        "fcf_margin_pct": "Free cash margin",
        "capex_to_sales_pct": "Capital spending / sales",
    },
    "Liquidity, leverage and efficiency": {
        "cash_conversion_x": "Operating cash / profit",
        "current_ratio_x": "Current ratio",
        "liabilities_to_assets_pct": "Liabilities / assets",
        "roa_pct": "Return on assets",
        "asset_turnover_x": "Asset turnover",
    },
}


def display(key, value):
    if value is None:
        return "—"
    for suffix, unit in (("_pct", "%"), ("_pp", " pp"), ("_x", "×")):
        if key.endswith(suffix):
            return f"{value:,.2f}{unit}"
    return f"{value / 1e6:,.1f}"


def render(data, *, forecast=False):
    env = Environment(
        loader=PackageLoader("aegis", "."), autoescape=True, undefined=StrictUndefined
    )
    if forecast:
        return env.get_template("operating_forecast.html").render(data=data)
    return env.get_template("performance.html").render(
        data=data, sections=SECTIONS, display=display
    )
