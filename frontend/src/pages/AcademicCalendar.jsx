import { useEffect, useState } from "react";

import { API, authFetch } from "../api";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"];

export default function AcademicCalendar({ institutionId }) {
  const [calendar, setCalendar] = useState({
    semester_name: "Semester",
    semester_start: "",
    semester_end: "",
    working_days: DAYS,
    holidays: [],
    exam_periods: [],
    restrictions: {},
  });
  const [holidaysText, setHolidaysText] = useState("");
  const [examPeriodsText, setExamPeriodsText] = useState("[]");
  const [restrictionsText, setRestrictionsText] = useState("{}");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let ignore = false;

    async function loadCalendar() {
      if (!institutionId) return;

      try {
        const response = await authFetch(
          `${API}/institutions/${institutionId}/calendar`,
        );
        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.error || "Could not load academic calendar.");
        }

        if (!ignore) {
          setCalendar({
            ...data,
            semester_start: data.semester_start || "",
            semester_end: data.semester_end || "",
          });
          setHolidaysText((data.holidays || []).join(", "));
          setExamPeriodsText(JSON.stringify(data.exam_periods || [], null, 2));
          setRestrictionsText(JSON.stringify(data.restrictions || {}, null, 2));
        }
      } catch (err) {
        if (!ignore) {
          setError(err.message || "Could not load academic calendar.");
        }
      }
    }

    loadCalendar();

    return () => {
      ignore = true;
    };
  }, [institutionId]);

  function toggleWorkingDay(day) {
    setCalendar((current) => ({
      ...current,
      working_days: current.working_days.includes(day)
        ? current.working_days.filter((item) => item !== day)
        : [...current.working_days, day],
    }));
  }

  async function saveCalendar(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setMessage("");

    try {
      let examPeriods;
      let restrictions;

      try {
        examPeriods = JSON.parse(examPeriodsText || "[]");
        restrictions = JSON.parse(restrictionsText || "{}");
      } catch {
        throw new Error("Exam periods and restrictions must be valid JSON.");
      }

      const response = await authFetch(
        `${API}/institutions/${institutionId}/calendar`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            ...calendar,
            holidays: holidaysText
              .split(",")
              .map((value) => value.trim())
              .filter(Boolean),
            exam_periods: examPeriods,
            restrictions,
          }),
        },
      );
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Could not save academic calendar.");
      }

      setCalendar(data.calendar);
      setMessage(data.message);
    } catch (err) {
      setError(err.message || "Could not save academic calendar.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="panel academic-calendar-page">
      <div className="section-heading">
        <div>
          <h2>Academic calendar</h2>
          <p>Configure semester dates, working days, holidays, and exam blocks.</p>
        </div>
      </div>

      <form onSubmit={saveCalendar} className="calendar-form">
        <label>
          Semester name
          <input
            value={calendar.semester_name}
            onChange={(event) =>
              setCalendar({ ...calendar, semester_name: event.target.value })
            }
            required
          />
        </label>

        <label>
          Semester start
          <input
            type="date"
            value={calendar.semester_start}
            onChange={(event) =>
              setCalendar({ ...calendar, semester_start: event.target.value })
            }
          />
        </label>

        <label>
          Semester end
          <input
            type="date"
            value={calendar.semester_end}
            onChange={(event) =>
              setCalendar({ ...calendar, semester_end: event.target.value })
            }
          />
        </label>

        <fieldset>
          <legend>Working days</legend>
          <div className="day-options">
            {DAYS.map((day) => (
              <label key={day}>
                <input
                  type="checkbox"
                  checked={calendar.working_days.includes(day)}
                  onChange={() => toggleWorkingDay(day)}
                />
                {day}
              </label>
            ))}
          </div>
        </fieldset>

        <label>
          Holidays (comma-separated YYYY-MM-DD)
          <input
            value={holidaysText}
            onChange={(event) => setHolidaysText(event.target.value)}
            placeholder="2026-12-25, 2027-01-01"
          />
        </label>

        <label>
          Exam periods (JSON)
          <textarea
            rows="6"
            value={examPeriodsText}
            onChange={(event) => setExamPeriodsText(event.target.value)}
          />
        </label>

        <label>
          Restrictions (JSON)
          <textarea
            rows="5"
            value={restrictionsText}
            onChange={(event) => setRestrictionsText(event.target.value)}
          />
        </label>

        {message && <p role="status">{message}</p>}
        {error && <p role="alert">{error}</p>}

        <button type="submit" disabled={saving}>
          {saving ? "Saving..." : "Save academic calendar"}
        </button>
      </form>
    </section>
  );
}
