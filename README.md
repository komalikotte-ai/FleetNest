# FleetNest

Fleet, dispatch, driver, maintenance and operating-cost management.

A locally runnable portfolio application with a React dashboard, FastAPI REST backend, SQLite persistence, searchable operational records, workflow transitions, audit history, CSV export/import, saved filters, comments, record timelines, bulk workflow updates, notification inbox API, demo data and automated tests.

## Run on Windows
1. Install Python 3.10+ and Node.js 18+.
2. Double-click `start.bat`, or follow the manual steps below.
3. Open http://localhost:5173. API docs: http://localhost:8000/docs.

### Manual start
Backend terminal:
```cmd
cd backend
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
Frontend terminal:
```cmd
cd frontend
npm install
npm run dev
```

No API keys or cloud services are required. Data is stored in `backend/data/fleetnest.db`.

## Included workflows

- Vehicle and driver registers
- Trip planning and dispatch workflow
- Driver and vehicle availability tracking
- Preventive maintenance work orders
- Fuel and operating-cost logs
- Vehicle utilization and service history
- Overdue maintenance attention queue
- CSV export and import
- Saved filters and operational reporting

## Verification
```cmd
cd backend
.venv\Scripts\activate
pytest -q
```
In a second terminal, run `cd frontend && npm run build`.
