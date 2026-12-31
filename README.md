# StockFlow

A small inventory dashboard for checking which products need restocking. React and TypeScript display six sample products from FastAPI. Search by product name or SKU, or select a stock status to filter the table. Summary counts always reflect the full inventory.

## Run locally

Use Python 3.12 and Node.js 24. Open two terminals in the repository root.

### API

```sh
cd backend
python -m venv .venv
# Windows PowerShell users can run .venv\Scripts\Activate.ps1 instead
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest
python -m uvicorn main:app --reload
```

Open [API docs](http://127.0.0.1:8000/docs) to try GET /api/products.

### Dashboard

```sh
cd frontend
npm ci
npm run dev
```

Open the local URL printed by Vite. The development server forwards /api requests to port 8000. Run `npm run build` to type-check and bundle the frontend.

## Stock rules

Zero units means out of stock. A positive quantity at or below the reorder threshold means low stock. All other products are in stock.

## Project scope

This first version is read-only and runs without credentials. Planned work includes PostgreSQL persistence, stock adjustments and sales history, followed by demand forecasting, anomaly detection and product segmentation.
