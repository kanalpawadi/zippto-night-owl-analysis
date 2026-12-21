# Zippto Night Owl dashboard (M5)

React + Vite + Recharts. The app loads all 316,981 cleaned, delivered orders (`public/data/orders.dat`, gzip,
exported by `src/export_dashboard_data.py`) and computes every tile, chart and table in the browser, so any filter
combination gives exact numbers, including repeat rate.

Filters: week range, city, hour band, experiment group. Drill-down: click a week, hour, city or table row.

```powershell
npm install
npm run dev     # http://localhost:5173
npm run build   # static site in dist/
```
Deployed to GitHub Pages by `.github/workflows/deploy-dashboard.yml`.
