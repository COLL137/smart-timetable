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
          `${API}/stats?institution_id=${institutionId}`,
        );

        if (!response.ok) {
          throw new Error("Unable to load statistics");
        }

        const data = await response.json();

        if (!ignore) {
          setStats(data);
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

      <footer>SmartTime · DCOT 205 Academic Project</footer>
    </>
  );
}
