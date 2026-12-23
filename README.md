# SmartTime

SmartTime is a responsive academic timetable management application built with
React, Flask, SQLAlchemy, and PostgreSQL/Supabase.

## Live application

- Frontend: https://smart-timetable-kyd4.onrender.com
- API: https://smart-timetable-api-bllt.onrender.com
- Source: https://github.com/COLL137/smart-timetable

## Features

- Account registration, login, session verification, and sign-out
- Institution, course, lecturer, venue, and student-group management
- Conflict-free timetable generation
- Balanced weekday distribution
- Existing timetable preservation when generating more entries
- Responsive desktop/mobile navigation
- Weekly timetable board and detailed schedule table
- Print/PDF-friendly timetable export
- PostgreSQL/Supabase persistence

## Authentication

The backend stores password hashes using Werkzeug security helpers and issues
signed, seven-day bearer tokens with `itsdangerous`. The frontend stores the
token in local storage and sends it with protected API requests.

Protected endpoints require:

```text
Authorization: Bearer <token>
```

Public endpoints are `/api/health`, `/api/auth/register`, and
`/api/auth/login`.

## Timetable algorithm

The generator uses balanced backtracking:

1. It validates every course duration and existing timetable entry.
2. It preserves existing entries and reserves their group, lecturer, and venue
   time slots.
3. It creates only compatible course/student-group assignments.
4. It searches weekdays and start hours while enforcing:
   - group availability
   - lecturer availability
   - venue capacity and availability
   - permitted working hours
   - university Wednesday sports restrictions
5. It caps each weekday at a balanced target load, then backtracks when a
   conflict prevents a complete schedule.
6. It returns schedule quality counts and a balanced status.

## Project structure

```text
backend/
  app.py                 Flask API, models, authentication, generator
  requirements.txt       Python runtime dependencies
frontend/
  src/App.jsx            Auth gate, navigation, institution selection
  src/pages/Auth.jsx     Login and account creation
  src/pages/Timetable.jsx Weekly timetable and schedule controls
  src/App.css            Responsive application and authentication styles
  src/api.js             API URL and authenticated request helper
render.yaml              Render Blueprint for frontend/API
README.md                Project documentation
```

## Local development

Backend:

```powershell
cd backend
..\.venv\Scripts\python.exe -m pip install -r requirements.txt
..\.venv\Scripts\python.exe app.py
```

The backend runs at `http://127.0.0.1:5000`.

Frontend:

```powershell
cd frontend
npm ci
npm run dev
```

The frontend uses `http://127.0.0.1:5000/api` by default. Set
`VITE_API_URL` to another API URL for a deployment build.

## Environment variables

Backend:

- `DATABASE_URL` or `SMARTTIME_DATABASE_URI`: PostgreSQL or SQLite database URL
- `SECRET_KEY` or `SMARTTIME_AUTH_SECRET`: stable secret for signed auth tokens
- `CORS_ORIGINS`: comma-separated frontend origins

Frontend:

- `VITE_API_URL`: full API URL, including `/api`

## Render deployment

1. Create a free Supabase project and copy its PostgreSQL pooler connection
   string.
2. Push the repository to GitHub.
3. In Render, create a Blueprint from the repository.
4. Enter the Supabase connection string as `DATABASE_URL`.
5. Deploy the Blueprint.
6. Render will build the Flask API and React static site.

The Blueprint generates a stable `SECRET_KEY`, uses the Supabase database URL,
and configures the frontend/backend host URLs.

## Validation

Run frontend checks:

```powershell
cd frontend
npm run lint
npm run build
```

Run backend syntax validation:

```powershell
cd backend
..\.venv\Scripts\python.exe -m py_compile app.py
```
