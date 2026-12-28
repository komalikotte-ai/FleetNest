# FleetNest

**Fleet Operations & Management Platform**

FleetNest is a locally runnable fleet management application designed to help operations teams manage vehicles, drivers, trips, maintenance activities, fuel expenses, and operational records from one centralized dashboard.

It combines a React frontend with a FastAPI backend and SQLite database to provide an integrated workspace for day-to-day fleet operations.

## Overview

FleetNest provides a centralized operational workspace with:

- Fleet and vehicle management
- Driver registration and availability tracking
- Trip planning and dispatch workflows
- Vehicle and driver assignment
- Preventive maintenance management
- Fuel and operating-cost tracking
- Operational reporting and utilization insights
- Searchable records and saved filters
- Audit history and record timelines
- CSV data import and export
- Bulk workflow updates
- Comments and notification inbox API

## Application Dashboard

The dashboard provides an overview of fleet operations, including:

- Total operational records
- Vehicles, drivers, trips, work orders, and fuel logs
- Items requiring operational attention
- Recent activity and record updates
- Quick access to common management workflows

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, Vite, JavaScript, CSS |
| Backend | Python, FastAPI |
| Database | SQLite |
| ORM | SQLAlchemy |
| API Documentation | OpenAPI, Swagger UI |
| Testing | Pytest, HTTPX |
| CI | GitHub Actions |

## Project Structure

```text
FleetNest/
├── .github/
│   └── workflows/
│       └── ci.yml
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── database.py
│   │   └── ...
│   ├── tests/
│   │   ├── test_api.py
│   │   └── test_extended_api.py
│   ├── requirements.txt
│   └── data/
├── frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   └── ...
├── start.bat
└── README.md
```

## Getting Started

### Prerequisites

Install the following before running the application:

- Python 3.10 or later
- Node.js 18 or later
- npm
- Git (optional, for cloning the repository)

### 1. Clone the repository

```bash
git clone https://github.com/komalikotte-ai/FleetNest.git
cd FleetNest
```

### 2. Start the application

**Option A — Windows quick start**

Double-click:

```text
start.bat
```

**Option B — Manual setup**

Open two separate terminals from the project root.

**Terminal 1: Start the backend**

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

If PowerShell blocks virtual environment activation, run the Python executable directly instead:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2: Start the frontend**

```powershell
cd frontend
npm install
npm run dev
```

### 3. Open FleetNest

| Service | URL |
|---|---|
| FleetNest Dashboard | http://localhost:5173 |
| Backend API | http://localhost:8000 |
| Swagger API Documentation | http://localhost:8000/docs |
| OpenAPI Schema | http://localhost:8000/openapi.json |

Keep both terminal processes running while using the application.

## Operational Workflows

### 1. Vehicle Management

Maintain a centralized vehicle register.

- Add vehicle records.
- View registered vehicles.
- Track vehicle information and availability.
- Monitor vehicles associated with operational activities.

### 2. Driver Management

Manage driver records and availability.

- Register drivers.
- View driver information.
- Track driver availability.
- Support driver assignment during trip planning.

### 3. Trip Planning and Dispatch

Manage fleet trips through an operational workflow.

- Create trip records.
- Associate vehicles and drivers.
- Track trip information and workflow status.
- Monitor dispatch-related activities.

### 4. Maintenance Management

Track vehicle maintenance and service requirements.

- Create maintenance work orders.
- Record maintenance activities.
- Monitor work-order status.
- Identify overdue maintenance requiring attention.

### 5. Fuel and Operating Costs

Maintain fuel and expense records.

- Record fuel transactions.
- Associate fuel records with fleet operations.
- Review operating-cost information.
- Support cost tracking and reporting.

### 6. Search and Record Management

Work with operational data efficiently.

- Search operational records.
- Apply saved filters.
- Review record timelines.
- Add comments to records.
- Review audit history and recent activity.

### 7. Reporting and Data Management

Support operational reporting and data exchange.

- Export operational data to CSV.
- Import CSV records.
- Review reporting information.
- Apply bulk workflow updates.

### 8. Notifications

The backend provides a notification inbox API for retrieving operational notifications.

## Backend API

FleetNest exposes REST API endpoints through FastAPI.

The API documentation is available at:

http://localhost:8000/docs

Use Swagger UI to inspect available endpoints, review request and response schemas, and interact with the backend.

## Database

FleetNest uses SQLite for local persistence.

The default database location is:

```text
backend/data/fleetnest.db
```

The database stores application records locally, avoiding the need for an external database server during development.

**Important:** Keep a backup of the database if you need to preserve your local operational data.

## Testing and Verification

### Backend Tests

Open a terminal:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m pytest -q
```

To run tests without activating the environment:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

### Frontend Production Build

Open another terminal from the project root:

```powershell
cd frontend
npm install
npm run build
```

A successful build verifies that the frontend can be compiled for production.

### Continuous Integration

GitHub Actions runs automated checks for:

- Backend test execution
- Frontend dependency installation
- Frontend production build

Workflow configuration:

```text
.github/workflows/ci.yml
```

## Troubleshooting

| Problem | Suggested solution |
|---|---|
| Backend dependencies missing | Run `python -m pip install -r requirements.txt` inside `backend`. |
| Port 8000 already in use | Stop the existing backend process or select another port. |
| Port 5173 already in use | Stop the existing frontend process or use the alternative port suggested by Vite. |
| API connection unavailable | Confirm the backend is running and check the frontend API configuration. |
| Backend tests cannot import `app` | Run tests from the `backend` directory. |
| CSV import reports a multipart dependency error | Install dependencies again using `python -m pip install -r requirements.txt`. |
| Frontend build fails | Run `npm install` and then `npm run build` inside `frontend`. |

## Future Enhancements

Potential areas for further development include:

- Role-based access control and authentication
- Advanced fleet analytics and dashboards
- Automated maintenance reminders
- Real-time vehicle tracking integrations
- Enhanced dispatch optimization
- Expanded reporting and cost analysis
- Production database deployment

## Project Information

**Project:** FleetNest  
**Category:** Fleet Operations Management  
**Architecture:** React frontend + FastAPI backend  
**Database:** SQLite  
**Repository:** https://github.com/komalikotte-ai/FleetNest

FleetNest is developed as a portfolio project demonstrating full-stack application development, REST API design, database integration, operational workflow management, automated testing, and continuous integration.

