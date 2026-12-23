# Smart Timetable

Smart Timetable is a Flask and React application for managing institutions,
courses, lecturers, venues, student groups, and generated timetable entries.

## Local development

Backend:

```powershell
cd backend
..\.venv\Scripts\python.exe -m pip install -r requirements.txt
..\.venv\Scripts\python.exe app.py
```

Frontend:

```powershell
cd frontend
npm ci
npm run dev
```

The frontend uses `http://127.0.0.1:5000/api` by default. Set `VITE_API_URL`
to a deployed API URL when building for another environment.

## Render deployment

1. Create a free Supabase project and copy its PostgreSQL connection string.
2. Push this project to GitHub.
3. In Render, create a new Blueprint and select the repository.
4. When prompted, set `DATABASE_URL` to the Supabase connection string.
5. Apply the `render.yaml` blueprint.
6. Wait for the API and static frontend to finish deploying.
7. Open `https://smart-timetable-kyd4.onrender.com`.

The blueprint uses Supabase PostgreSQL for persistent data. Use the Supabase
pooler connection string when available. The API allows requests from the
configured frontend origin. If you rename either Render service, update
`CORS_ORIGINS` and `VITE_API_URL` in `render.yaml` before deploying.
