# Aegis synthetic modeling lab

The lab uses a separate loopback server and the existing Aegis warehouse, point-in-time marts, finance screen and valuation sensitivity calculation. It leaves the original workbook demo unchanged. All companies, sessions, instruments and events are fictional. No provider credentials, live inference, publication or trading are used.

## Start and stop

At the root of the [authoritative checkout](development/DEVELOPMENT_ENVIRONMENT.md), complete [Windows setup](getting-started/INSTALLATION.md). For a disconnected install use a [new kit](getting-started/OFFLINE_SETUP.md) that includes the lab. Run these commands one at a time in PowerShell.

```powershell
.\aegis.ps1 lab --validate
.\aegis.ps1 lab
```

The first command builds a synthetic snapshot, prints its path and identifier, then exits. The second starts [the lab](http://127.0.0.1:8765/). Keep the terminal open. Stop with Ctrl+C. The equivalent Windows command is `.\Aegis.cmd lab`. Both use the offline bootstrap. In the locked Python checkout, `python -m aegis.lab` and `aegis lab` also work with the environment activated and AEGIS_NETWORK set to offline.

One writer can hold the lab lock. Stop it before validating or changing the seed. If the port is occupied, leave the other process alone. Use `.\aegis.ps1 lab --seed 42 --asof 2025-03-31 --port 8766` and visit [port 8766](http://127.0.0.1:8766/). Choose a cutoff from February 14 through May 14 so the latest published period is calendar Q4. Use a private user temporary directory separate from application storage.

## Five-minute tour

1. Select Meridian Cloud Systems and **Start demo**. Run the pipeline. Check real stage timings and the snapshot ID. Counts change units where indicated. A warning on the trailing FCF screen is expected for loss-making or capital-intensive issuers.
2. In **Explorer**, compare raw and normalized quarters, then annual statements. Use the dataset selector for prices and macro events. Search dates, sort columns, inspect JSON or export filtered rows. Overview traces selected metrics to the latest four filings.
3. In **Model**, compare Bear, Base and Bull. Change growth to 19%, recalculate, save locally and inspect the sensitivity grid. Compare valuation multiples in **Peers**. Apply a 100 bp rate increase in **Bonds**.
4. In **Quality**, inject a balance mismatch. Check that the affected issuer loses downstream coverage and the other 29 retain it. Inspect raw statements and restore clean inputs. The default run should recover the same snapshot.
5. Reopen **Model**, load saved inputs and export the **Research** brief with its supporting assumptions. The brief uses deterministic templates. It has no analyst approval.

## Data, storage and reset

Seed 42 produces 30 issuers, 20 quarters per issuer, five annual periods, simulated weekday prices and two newly issued senior bonds per company. Dates are UTC. Financial statements and shares are in millions. Bond prices are USD per 1,000 face. Historical ratios and rates are fractions. Editable model rates are percentages. Bond shocks are basis points.

The provider generates revenue from sector growth, seasonality and correlated market events. Debt, retained earnings, cash and fixed assets roll forward. Annual flows sum quarters and stocks use closing balances. Each filing becomes available after 45 days. Market sessions include weekday holidays. Returns use adjusted prices. Macro observations are simulated daily without publication lags.

Validation excludes entire affected issuer histories before the warehouse load. The raw view shows the provider payload before this filter. Aegis writes accepted snapshots under the system temporary directory in `aegis-synthetic-lab-v1` using DuckDB, compressed JSON and Parquet. The as-of marts supply normalized statements and prices. Additional operating fields join by issuer and period. Repeated snapshots reuse the warehouse batch. Faults are single-run simulations. A provider timeout is represented by absent filings.

**Reset demo** regenerates clean inputs and removes saved lab assumptions for the active seed and cutoff from this browser origin. It preserves warehouse history. No database deletion occurs. A restart regenerates the selected seed. In-memory execution logs reset on restart. Saved inputs persist in browser local storage, one custom set per company, seed and cutoff.

## Model notes

- The Aegis screen uses trailing operating cash flow less capex and excludes nonpositive starting cash flow. The operating model separately projects five explicit years. Recovery assumptions can produce positive future margins even for historically distressed businesses.
- Base growth uses a bounded four-year CAGR. The initial EBITDA margin has a 9% floor. Default equity cost uses the long rate plus beta floored at 0.5 times a 5.5% premium. Default debt cost adds 240 bp to the long rate. Debt and market equity weights determine initial WACC with a 24% tax shield and a 6% floor. WACC is an independent override thereafter.
- FCFF equals EBIT less taxes on positive EBIT plus depreciation less capital spending and incremental working capital. Debt service affects cash and EPS. Negative projected cash indicates funding needs. No automatic refinancing is assumed. Terminal value uses the Gordon formula. The bridge subtracts opening net debt and divides by modeled shares. Missing values flag invalid denominators, nonpositive terminal cash flow or nonpositive residual equity.
- Bonds are bullet issues priced at issuance with zero accrued interest. The annual yield is the long rate plus a synthetic credit and tenor premium plus any parallel shock. Discount semiannual payments at half that yield. Ratings are illustrative rules, not agency opinions.
- Issuers are operating companies. Financial software is modeled as software. There are no bank-specific statements, separate private-asset models, callable structures, live agents, Monte Carlo paths or portfolio execution. Pipeline retry rebuilds all dependent data. Individual scenario recalculation runs only for the selected issuer.

## Verification

Follow [testing](development/TESTING.md) with `tests/test_lab.py tests/test_demo.py`. The browser downloads a synthetic JSON report from Research. Keep exports outside the source tree and real investment records.
