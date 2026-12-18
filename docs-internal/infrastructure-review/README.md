# Aegis Capital • private review

Assessment dated December 17, 2026. Start with [the executive summary](EXECUTIVE_SUMMARY.md) or open the [PDF](AEGIS_INFRASTRUCTURE_REPORT.pdf). Chapter 7 covers agents, Chapter 8 covers financial methods, Chapter 18 traces Pfizer and Chapter 21 is the Windows operator guide. Appendix A answers the 35 owner questions. The printed indexes refer to this 68-page rendering. Different Word printer or font settings may reflow the [editable version](AEGIS_INFRASTRUCTURE_REPORT.docx).

The [Markdown report](AEGIS_INFRASTRUCTURE_REPORT.md) is the primary reference. Keep diagrams/ beside it. The [offline explorer](AEGIS_ARCHITECTURE_EXPLORER.html) can travel alone. Choose an inventory, select a status, click a record to inspect its fields and click any diagram to enlarge it. Escape closes the dialog. Search filters the selected register and report sections. Clear search before printing the entire report.

From PowerShell at the repository root run

~~~powershell
Set-Location .\docs-internal\infrastructure-review
Invoke-Item .\AEGIS_INFRASTRUCTURE_REPORT.pdf
Invoke-Item .\AEGIS_ARCHITECTURE_EXPLORER.html
~~~

## Evidence

- [System inventory](SYSTEM_INVENTORY.csv) includes definition names and lines. [File census](FILES.csv) contains all 243 tracked paths. The packaging category includes the second tree, which is excluded from unique source totals.
- [Data sources](DATA_SOURCE_INVENTORY.csv) includes the repository policy rows plus local inputs. [Agents](AGENT_INVENTORY.csv) distinguishes scripted roles and model assignments. [Technical debt](TECHNICAL_DEBT_REGISTER.csv) contains estimated effort in developer days.
- [Documentation discrepancies](DOCUMENTATION_DISCREPANCIES.md), [test log](TEST_COMMANDS.md) and [review progress](REVIEW_PROGRESS.md) record qualifications.
- R is docs/Aegis-1.0-source/Aegis-1.0/. A adds Aegis-GitHub/aegis-capital/. S adds src/aegis/ to A. The Linux copy has identical tracked files. A usable offline installation was unavailable.

Keep this directory out of publication, including any repository-wide archives. The folder is untracked and resides in a OneDrive workspace. Local generation does not establish cloud sync settings. Never stage it as part of a broad Git add.

## Reproduce this edition

Run in this review directory at the assessed revision. Use the existing Windows installation with Arial and Arial Bold. The commands assume this machine's Codex Python bundle with Pillow, python-docx and ReportLab. The separate system Python has PyMuPDF and Pillow for checks. No application installation or provider call is necessary.

~~~powershell
$py = (Get-ChildItem "$HOME/.cache/codex-runtimes/*/dependencies/python/python.exe" | Select-Object -First 1).FullName
& $py -X utf8 review.py
& $py -X utf8 publish.py
python -X utf8 qa.py
python -X utf8 browser_check.py
~~~

Stop on any error. review.py verifies the cached census, snapshot sums and function references. Optionally rerun audit.py with the same bundled interpreter before review.py to replace audit.json and FILES.csv from Git. It checks all tracked paths and compares the two trees. It is a measurement tool, not a way to update editorial conclusions automatically. An empty differences list and unchanged revision are expected.

content.json stores ordered page blocks, figure specifications and table index entries shared across the four editions. Edit it to preserve revisions through republication. The CSV registers are curated source inputs to the explorer. Update them with the text. Direct Word or Markdown edits will be replaced by publish.py. The discrepancy log and test record are standalone notes. questions.json preserves the requested question order.

Editable diagram specifications are exported as diagrams/figure-NN.json beside SVG and PNG renderings. To change a diagram persistently edit its flow in content.json. For a local preview copy the JSON to figure-NN.override.json beside it, edit flow, then rerun publish.py. Each pipe separates rows. Each row alternates three labels with two arrow captions separated by greater-than signs. Charts use name and value pairs. Keep chart descriptions and titles consistent in the main source. Regeneration replaces the editions, summary and rendered figures.

qa.py checks assets, scans selected credential patterns and produces page thumbnails and a temporary instrumented explorer under checks/. browser_check.py uses a temporary Edge profile and the local check page. The Word comparison PDF in checks/ was exported separately via Microsoft Word's fixed-format export. Refresh that file manually after Word edits before relying on those thumbnails. The Word rendering is a proof copy. Use the main PDF for distribution within your private environment.
