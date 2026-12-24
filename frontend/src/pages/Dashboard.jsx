import { useEffect, useState } from "react";

import { API, authFetch } from "../api";

export default function Dashboard({ institutionId }) {
  const [stats, setStats] = useState({
    courses: 0,
    lecturers: 0,
    venues: 0,
    timetables: 0,
  });

  const [apiStatus, setApiStatus] = useState("Checking...");
  const [analytics, setAnalytics] = useState(null);

  useEffect(() => {
    let ignore = false;

    async function fetchDashboard() {
      if (!institutionId) {
        setApiStatus("Select an institution first");
        setStats({
          courses: 0,
          lecturers: 0,
          venues: 0,
          timetables: 0,
        });
        return;
      }

      try {
        const response = await authFetch(
          `${API}/dashboard/analytics?institution_id=${institutionId}`,
        );

        if (!response.ok) {
          if (response.status === 403) {
            setApiStatus("Institution access required");
            return;
          }

          throw new Error("Unable to load statistics");
        }

        const data = await response.json();

        if (!ignore) {
          setStats(data.summary);
          setAnalytics(data);
          setApiStatus("Connected");
        }
      } catch {
        if (!ignore) {
          setApiStatus("Backend offline");
        }
      }
    }

    fetchDashboard();

    return () => {
      ignore = true;
    };
  }, [institutionId]);

  const cards = [
    ["Courses", stats.courses, "Registered courses"],
    ["Lecturers", stats.lecturers, "Registered lecturers"],
    ["Venues", stats.venues, "Available venues"],
    ["Timetables", stats.timetables, "Generated schedules"],
  ];

  return (
    <>
      <section className="welcome">
        <p className="eyebrow">SMART SCHEDULING SYSTEM</p>

        <h2>Plan smarter. Schedule better.</h2>

        <p>
          Manage academic resources and generate timetables with fewer
          scheduling conflicts.
        </p>
      </section>

      <section className="stats">
        {cards.map(([label, value, description]) => (
          <article className="stat-card" key={label}>
            <span>{label}</span>
            <strong>{value ?? 0}</strong>
            <small>{description}</small>
          </article>
        ))}
      </section>

      <section className="panel">
        <h3>System status</h3>

        <p>
          Backend: <strong>{apiStatus}</strong>
        </p>

        <p className="muted">
          Dashboard statistics are retrieved from the backend.
        </p>
      </section>

      {analytics && (
        <section className="analytics-grid">
          <article className="panel completion-card">
            <div className="section-heading">
              <div>
                <h3>Scheduling completion</h3>
                <p>
                  {analytics.summary.scheduled_assignments} of{" "}
                  {analytics.summary.required_assignments} assignments placed
                </p>
              </div>
              <strong>{analytics.summary.completion_percent}%</strong>
            </div>
            <div className="progress-track">
              <span
                style={{
                  width: `${analytics.summary.completion_percent}%`,
                }}
              />
            </div>
          </article>

          <article className="panel">
            <h3>Weekly load</h3>
            <div className="analytics-bars">
              {Object.entries(analytics.day_load).map(([day, value]) => (
                <div key={day}>
                  <span>{day.slice(0, 3)}</span>
                  <div>
                    <i style={{ height: `${Math.max(value * 18, 5)}px` }} />
                  </div>
                  <strong>{value}</strong>
                </div>
              ))}
            </div>
          </article>

          <article className="panel">
            <h3>Venue utilization</h3>
            <div className="analytics-list">
              {Object.entries(analytics.venue_load).map(([name, value]) => (
                <div key={name}>
                  <span>{name}</span>
                  <strong>{value} lectures</strong>
                </div>
              ))}
              {Object.keys(analytics.venue_load).length === 0 && (
                <p className="muted">No venues registered.</p>
              )}
            </div>
          </article>

          <article className="panel">
            <h3>Lecturer workload</h3>
            <div className="analytics-list">
              {Object.entries(analytics.lecturer_load).map(([name, value]) => (
                <div key={name}>
                  <span>{name}</span>
                  <strong>{value} lectures</strong>
                </div>
              ))}
              {Object.keys(analytics.lecturer_load).length === 0 && (
                <p className="muted">No lecturers registered.</p>
              )}
            </div>
          </article>

          <article className="panel recent-versions">
            <h3>Recent timetable versions</h3>
            {analytics.recent_versions.map((version) => (
              <div key={version.id}>
                <span>{version.name}</span>
                <strong>
                  {version.status} · {version.entry_count} entries
                </strong>
              </div>
            ))}
            {analytics.recent_versions.length === 0 && (
              <p className="muted">No timetable versions saved yet.</p>
            )}
          </article>
        </section>
      )}
    </>
  );
}
