"""Illustrative rolling operating scenarios from one historical review capture."""

from itertools import pairwise
from statistics import median

from pydantic import Field

from .contracts import Strict
from .financial import iso
from .performance import performance

VERSION = "operating-1"
YEARS = 3
FLOWS = ("sales", "op", "ocf", "capex", "fcf")


class Stress(Strict):
    """Symmetric illustrative shocks. All inputs are fractions, not percentages."""

    growth: float = Field(default=0.03, ge=0, le=1)
    operating_margin: float = Field(default=0.02, ge=0, le=1)
    cash_margin: float = Field(default=0.02, ge=0, le=1)
    capital_intensity_relative: float = Field(default=0.10, ge=0, le=1)


def _window(quarters, basis):
    """Four complete, comparable consecutive quarters, with closing balances only."""
    ends = [iso(q["end"]) for q in quarters]
    if any(q["blocked"] for q in quarters):
        return None, "held quarter"
    for a,b in pairwise(quarters):
        if int(b["label"][1]) != int(a["label"][1]) % 4 + 1 or not 80 <= (iso(b["end"])-iso(a["end"])).days <= 119:
            return None, "quarter sequence"
    ids=[q["accessions"][0] for q in quarters]
    if len(set(ids))!=4:
        return None, "duplicate accession"
    if len({basis[k] for k in ids})!=1:
        return None, "mixed revenue concepts"
    totals={}
    for key in FLOWS:
        parts=[r["usd"][key] for r in quarters]
        totals[key]=sum(parts) if None not in parts else None
    if not totals["sales"] or totals["sales"]<0:
        return None,"missing or nonpositive revenue"
    balance=quarters[-1]["usd"]
    assets,liabilities=balance["currentAssets"],balance["currentDebt"]
    totals["working_capital"]=assets-liabilities if assets is not None and liabilities is not None else None
    return {"end":str(ends[-1]),"accessions":ids,"sales_alt":basis[ids[-1]],"usd":totals},None


def _history(company):
    """Stop at the first break. Never bridge a gap or substitute a prior year."""
    basis={f["id"]:f["salesAlt"] for f in company["filings"] if f["label"]!="FY"}
    rows=company["quarterly"]
    history=[]
    for end in range(len(rows),3,-4):
        period,why=_window(rows[end-4:end],basis)
        if why:
            return history,why
        if history:
            newer=history[0]
            first=rows[end]
            last=rows[end-1]
            if (not 350 <= (iso(newer["end"])-iso(period["end"])).days <= 380
                or not 80 <= (iso(first["end"])-iso(last["end"])).days <= 119
                or int(first["label"][1]) != int(last["label"][1])%4+1):
                return history,"incompatible fiscal periods"
            if newer["sales_alt"]!=period["sales_alt"]:
                return history,"revenue concept changed"
        history.insert(0,period)
    return history,None


def _drivers(history):
    sample=history[-4:]
    changes=[b["usd"]["sales"]/a["usd"]["sales"]-1 for a,b in pairwise(sample)]
    last=sample[-1]["usd"]
    sales=last["sales"]
    def intensity(key):
        return last[key]/sales if last[key] is not None else None
    return {"growth":median(changes),"operating_margin":intensity("op"),
        "cash_margin":intensity("ocf"),"capital_intensity":intensity("capex"),
        "working_capital_ratio":intensity("working_capital")}


def _scenario(base,stress,direction):
    out=base.copy()
    for field in ("growth","operating_margin","cash_margin"):
        if base[field] is not None:
            out[field] += direction * getattr(stress,field)
    if out["capital_intensity"] is not None:
        out["capital_intensity"] *= 1-direction*stress.capital_intensity_relative
    return out


def _project(start,drivers,years):
    sales=start["sales"]
    previous_wc=start["working_capital"]
    results=[]
    for year in range(1,years+1):
        sales *= 1+drivers["growth"]
        def amount(key, sales=sales):
            return None if drivers[key] is None else sales*drivers[key]
        ocf,capex=amount("cash_margin"),amount("capital_intensity")
        wc=amount("working_capital_ratio")
        results.append({
            "year":year,"sales":sales,"op":amount("operating_margin"),
            "ocf":ocf,"capex":capex,
            "fcf":ocf-capex if ocf is not None and capex is not None and start["fcf"] is not None else None,
            "working_capital":wc,
            "working_capital_change":wc-previous_wc if wc is not None and previous_wc is not None else None,
        })
        previous_wc=wc
    return results


def _holdouts(history):
    """Refit on preceding annual windows only. This is a single-vintage diagnostic."""
    rows=[]
    for i in range(3,len(history)):
        start=history[i-1]["usd"]
        drivers=_drivers(history[:i])
        estimate=_project(start,drivers,1)[0]
        actual=history[i]["usd"]
        comparisons={}
        for key in FLOWS:
            if None in (start[key],estimate[key],actual[key]):
                continue
            comparisons[key]={"estimate":estimate[key],"observed":actual[key],"unchanged":start[key],
                "absolute_error":abs(estimate[key]-actual[key]),
                "unchanged_error":abs(start[key]-actual[key])}
        rows.append({"training_end":history[i-1]["end"],"target_end":history[i]["end"],
            "drivers":drivers,"usd":comparisons})
    return rows


def _company(company,stress):
    result={"company":company["company"],"sources":company["sources"],"review":company["review"],
            "withheld":company["withheld"] or company["ttm"]["blocked"]}
    if result["withheld"]:
        return result
    history,stop=_history(company)
    result["history"]=history
    result["history_stop"]=stop
    if len(history)<3:
        return result|{"withheld":["fewer than three consecutive comparable annual windows"]}
    last=history[-1]["usd"]
    if any(last[k]!=company["ttm"]["usd"][k] for k in FLOWS):
        raise ValueError("latest trailing inputs disagree")
    missing={}
    for key in ("op","ocf","capex","working_capital"):
        if last[key] is None:
            missing[key]="missing latest " + ("current assets or current liabilities" if key=="working_capital" else key)
    if any(last[k] is None for k in ("fcf","ocf","capex")):
        missing["fcf"]="incomplete cash-flow evidence"
    base=_drivers(history)
    cases={}
    for name,sign in (("bear",-1),("base",0),("bull",1)):
        drivers=_scenario(base,stress,sign)
        if drivers["growth"]<=-1:
            return result|{"withheld":["stress implies nonpositive revenue"]}
        cases[name]={"drivers":drivers,"usd":_project(last,drivers,YEARS)}
    # One driver at a time, keeping all other base inputs fixed.
    sensitivity={}
    for field in ("growth","operating_margin","cash_margin","capital_intensity"):
        if base[field] is None:
            continue
        changed=base | {field:base[field]+0.01}
        scenario=_project(last,changed,YEARS)
        key="op" if field=="operating_margin" else "fcf"
        if cases["base"]["usd"][0][key] is not None:
            sensitivity[field]={"metric":key,"delta_usd":[round(a[key]-b[key],2)
                for a,b in zip(scenario,cases["base"]["usd"],strict=True)]}
    return result|{"partial":bool(missing),"unavailable":missing,"cases":cases,
        "plus_one_pp":sensitivity,"holdouts":_holdouts(history)}


_DEFAULT_STRESS = Stress()


def operating_forecast(report,symbol=None,*,stress=_DEFAULT_STRESS):
    """Project flows independently of discount rates, tax, prices and recommendations."""
    if not isinstance(stress,Stress):
        raise TypeError("use a validated Stress")
    reviewed=performance(report,symbol)
    return {k:reviewed[k] for k in ("vintage","captured","cutoff","capture","transform")}|{
        "historical_model":reviewed["model"],"model":VERSION,
        "basis":"Illustrative estimates for successive 12-month periods after the last quarter. Single-vintage holdouts only.",
        "assumptions":{"years":YEARS,"stress_fractions":stress.model_dump(),
          "growth":"Median of up to three latest comparable annual revenue growth rates",
          "ratios":"Latest TTM operating margin, OCF/sales, capex/sales and closing net working capital/sales",
          "cash_flow":"OCF less capex. Working capital is a separate balance proxy, never deducted again."},
        "companies":{k:_company(c,stress) for k,c in reviewed["companies"].items()}}
