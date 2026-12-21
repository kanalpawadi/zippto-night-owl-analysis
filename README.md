# Zippto Night Owl: are late-night orders making or losing money?

India AI Open, Round 2, Data Analyst (Gen AI) build.

## Layout
| Path | What |
|---|---|
| `data/raw/` | Dataset v1.1 as provided (orders, customers, stores, riders, experiment, cost sheet, questions.md) |
| `sql/01_clean.sql` | Cleaning: UTC to IST, city spellings, de-duplication, test orders, refunds, delivered base |
| `sql/02_model.sql` | `store_nights` (calendar of night-store costs) and `f_orders` (order fact with unit economics) |
| `sql/questions/q01..q12.sql` | One query per business question |
| `src/run_pipeline.py` | Runs everything in DuckDB, writes `outputs/` and `data/processed/*.parquet` |
| `sql/03_unit_economics.sql`, `src/unit_economics.py` | M2 margin build-up by hour band, city, week, experiment group; break-even -> `outputs/unit_economics.md` |
| `src/experiment.py` | M4 experiment readout: randomisation, ITT effects with CIs, CUPED, bootstrap, novelty -> `outputs/experiment.md` |
| `src/export_dashboard_data.py` | Exports cleaned orders as a compact binary (`dashboard/public/data/`) for the dashboard |
| `dashboard/` | M5 interactive dashboard (React + Vite + Recharts). Filters run on all 316,981 orders in the browser |
| `src/crosscheck.py` | Independent pandas re-implementation used to verify every answer |
| `outputs/answers.md` | Answer table (M3) with the query behind each answer |
| `outputs/data_quality.md` | Data quality log (M1): issue, rows affected, fix, counts before/after |

## Run
```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python src\run_pipeline.py
.venv\Scripts\python src\crosscheck.py
.venv\Scripts\python src\unit_economics.py
.venv\Scripts\python src\experiment.py
```
Dashboard (local):
```powershell
.venv\Scripts\python src\export_dashboard_data.py
cd dashboard; npm install; npm run dev
```
Deployment: `.github/workflows/deploy-dashboard.yml` publishes `dashboard/` to GitHub Pages on each push to `main`.

Model training / forecasting notebooks are run in Google Colab (see `notebooks/`).
