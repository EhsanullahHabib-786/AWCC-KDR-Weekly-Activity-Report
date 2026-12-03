# AWCC KDR Power Department App

Offline Windows desktop app (Python + PySide6 + SQLite) for daily activity records and the weekly
Word / Excel report. Built into a single `AWCC_Power_App.exe` by GitHub Actions.

## Get the .exe through GitHub
1. Create a **private** repository on GitHub (site IDs and the logo are company data).
2. Upload everything in this folder (keep the folder structure, including `.github/`).
3. Open the repository's **Actions** tab -> **Build Windows app** -> wait for the green tick
   (it runs the tests, then builds). Open the run -> **Artifacts** -> download `AWCC_Power_App_Windows`.
4. Optional: for a permanent download link, create a tag such as `v1.0.0`; the workflow then
   publishes the .exe under **Releases**.
5. Copy the .exe to any Windows PC. No Python needed. Data is stored in `%APPDATA%\AWCC_Power_App\awcc_power.db`.

## First run
1. **File -> Import sites from Word...** (your "AWCC-Detailed file for Report App.docx"). Read the review log.
2. **Staff** tab -> add your people (name + role).
3. **File -> Settings...** -> preparer name, Ramadan dates, official holidays.
4. Use the top bar (date, shift, team, staff), then **Daily Activity**, or the province tabs for one-click Checked / A Service.
5. **Report Notes** -> Top Issues, Completed CRQs, Key Targets, Ongoing projects.
6. **Weekly Report** -> Start / End date -> Preview -> Export Word / Excel.

Replace `assets/awcc_logo.png` with the official logo (same file name). It is loaded at run time and
bundled into the .exe by the .spec file. The file in this ZIP is only a placeholder.

## Report rules (Word and Excel share `app/reports/data.py`)
1. Start / End date pickers; every entry inside the range is exported.
2. Oldest date first.
3. Only headings/labels and verbatim database text.
4. A Service rows are counted, never listed; alerts are screen-only; a chart shows sites per province.
5. Sections: header with logo, Top Accomplishments, Top Issues, Key Accomplishments (Mechanical by region,
   Electrical, Air-conditions), Completed CRQs, Summary Table, Province Chart, Key Target, Ongoing power projects.
6. Assets are bundled by `AWCC_Power_App.spec`; `.gitignore` excludes `data/*.db`, `__pycache__`, exports.

## Counting definitions (change in `reports/data.py` if you count differently)
* Province counts and the chart = distinct sites with any entry in the range (Boldak counted under KDR in the summary).
* Refueling entries are listed; "Sites refueled" = distinct sites with a Refueling entry.
* Consumed Parts counts only items marked "Installed" (dismantled-to-store is not consumption).

## Development
`pip install -r requirements.txt pytest` -> `python -m pytest -q` -> `python main.py`
