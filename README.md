# SmartTime

SmartTime is a responsive academic timetable platform built with React, Flask,
SQLAlchemy, PostgreSQL/Supabase, and Render.

## Live application

- Frontend: https://smart-timetable-kyd4.onrender.com
- API: https://smart-timetable-api-bllt.onrender.com
- Source: https://github.com/COLL137/smart-timetable

## Main features

- Account registration, login, session verification, and sign-out
- Institution ownership, role-based access, and collaborator management
- Institution, course, lecturer, venue, and student-group management
- Guided first-time setup wizard
- Pre-generation readiness report with actionable blockers
- Balanced, conflict-free timetable generation
- Working hours, school days, period length, breaks, and daily limits
- Lecturer/venue unavailable periods and consecutive-lecture controls
- Detailed generation failure explanations and suggested fixes
- Timetable version snapshots, comparison, publishing, restore, and delete
- CSV/XLSX import and export
- Academic calendar with semester dates, holidays, working days, and exam blocks
- Dashboard completion, utilization, workload, and load analytics
- Responsive desktop/mobile navigation
- Weekly timetable board, detailed schedule table, and print/PDF export
- PostgreSQL/Supabase persistence and Alembic/Flask-Migrate migrations

## Authentication and access control

Passwords are hashed with Werkzeug security helpers. Signed seven-day bearer
tokens are created with `itsdangerous`.

Protected endpoints require:

```text
Authorization: Bearer <token>
```

Institution access uses:

- `owner`: full control
- `admin`: manage resources and members
- `scheduler`: create/change scheduling resources
- `viewer`: read-only access

Ownerless legacy institutions can be claimed by an authenticated account.

## Timetable generator

The generator uses balanced backtracking and preserves existing entries:

1. Validate course durations, lecturer assignments, compatible groups, venue
   capacity, working hours, and existing timetable entries.
2. Reserve existing group, lecturer, and venue time slots.
3. Generate compatible course/student-group assignments.
4. Search configured weekdays and time periods.
5. Enforce:
   - group, lecturer, and venue availability
   - maximum lectures per day
   - break periods
   - unavailable lecturer/venue periods
   - optional consecutive-lecture avoidance
   - university Wednesday sports restriction
   - academic-calendar exam blocks
6. Prefer balanced weekday distribution.
7. Backtrack when a placement prevents a complete schedule.
8. Return detailed failure metrics and suggested fixes when generation fails.

## Project structure

```text
backend/
  app.py                         Flask API, models, auth, generator
  requirements.txt               Python dependencies
  migrations/                    Alembic/Flask-Migrate schema history
frontend/
  src/App.jsx                    Auth gate, navigation, institution selection
  src/api.js                     API URL and authenticated request helper
  src/pages/Auth.jsx             Login/account creation
  src/pages/SetupWizard.jsx      Guided first-time setup
  src/pages/Timetable.jsx        Scheduling controls, versions, timetable board
  src/pages/AcademicCalendar.jsx Academic calendar configuration
  src/pages/ImportExport.jsx     CSV/XLSX import and export
  src/pages/Dashboard.jsx        Analytics dashboard
render.yaml                      Render Blueprint
README.md                        Project documentation
```

## Local development

Backend:

```powershell
cd backend
..\.venv\Scripts\python.exe -m pip install -r requirements.txt
..\.venv\Scripts\python.exe -m flask db upgrade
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

- `DATABASE_URL` or `SMARTTIME_DATABASE_URI`: PostgreSQL or SQLite URL
- `SECRET_KEY` or `SMARTTIME_AUTH_SECRET`: stable signed-token secret
- `CORS_ORIGINS`: comma-separated frontend origins

Frontend:

- `VITE_API_URL`: full API URL, including `/api`

## Database migrations

The application uses Flask-Migrate/Alembic. Apply migrations before starting:

```powershell
cd backend
..\.venv\Scripts\python.exe -m flask db upgrade
```

The migration history creates the initial schema and then adds:

- institution ownership and membership
- scheduling settings
- timetable versions
- academic calendar

Existing databases are handled with conditional migrations.

## Render deployment

1. Create a Supabase PostgreSQL project and copy its pooler connection string.
2. Push the repository to GitHub.
3. Create a Render Blueprint from the repository.
4. Enter the Supabase connection string as `DATABASE_URL`.
5. Approve the Blueprint.

Render runs `flask db upgrade` before starting the API and builds the React
static site.

## Validation

Frontend:

```powershell
cd frontend
npm run lint
npm run build
```

Backend:

```powershell
cd backend
..\.venv\Scripts\python.exe -m py_compile app.py
```
