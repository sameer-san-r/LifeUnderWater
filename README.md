# LifeUnderWater

LifeUnderWater combines a browser dashboard, a FastAPI backend, PostgreSQL access, serial sensor input, forecasting and machine learning modules, and Arduino firmware. The repository includes a frontend, backend, schema and migrations, tests, and firmware.

## Requirements

Install Python, PostgreSQL, and the packages in `backend/requirements.txt`. Configure `backend/.env` from `backend/.env.example`; set a real PostgreSQL `DATABASE_URL` and the appropriate serial port for your device. Keep `.env` private.

## Run locally

From the project root, serve the frontend:

```powershell
python -m http.server 5500 --directory frontend
```

In a second terminal, install and start the backend:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Set up PostgreSQL using `database/schema.sql` and applicable migrations. Adjust backend CORS settings when serving the frontend from a different origin. The Arduino firmware is in `arduino/Arduino_Code.ino`.
