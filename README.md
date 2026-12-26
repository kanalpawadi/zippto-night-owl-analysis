# Zippto Night Owl: are late-night orders making or losing money?

India AI Open, Round 2, Data Analyst (Gen AI) build.

- **Dashboard:** https://zippto-night-owl-kp.streamlit.app/
- **Report with CFO memo:** https://kanalpawadi.github.io/zippto-night-owl-analysis/report.pdf
- **React version with a what-if planner:** https://kanalpawadi.github.io/zippto-night-owl-analysis/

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
| `streamlit_app.py`, `streamlit_dashboard/` | M5 dashboard on Streamlit (submission link): same data and numbers, click-to-drill charts, custom styling in `streamlit_dashboard/ui.py` |
| `run_all.ps1` | Runs the whole pipeline; `-Dashboard` also starts the React app |
| `src/build_report.py`, `sql/04_scenarios.sql` | Report with the CFO memo (M6) and AI judgment (M7) -> `outputs/report.pdf`; scenario query behind the memo |
| `src/nemotron_review.py` | Optional second-opinion review by an NVIDIA Nemotron model |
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
Streamlit dashboard (local):
```powershell
.venv\Scripts\streamlit run streamlit_app.py
```
Or run everything in one go: `.\run_all.ps1` (add `-Dashboard` to start the React app too).

Deployment:
- Streamlit: Streamlit Community Cloud, repo `kanalpawadi/zippto-night-owl-analysis`, branch `main`, main file `streamlit_app.py`. It reads `dashboard/public/data/` from the repo, so no pipeline run is needed there.
- React: `.github/workflows/deploy-dashboard.yml` publishes `dashboard/` to GitHub Pages on each push to `main` (https://kanalpawadi.github.io/zippto-night-owl-analysis/).

Report (rebuild after the pipeline): `.venv\Scripts\python src\build_report.py`. Published at https://kanalpawadi.github.io/zippto-night-owl-analysis/report.pdf
