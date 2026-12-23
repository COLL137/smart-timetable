import { useCallback, useEffect, useState } from "react";

import { API, authFetch } from "../api";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"];

export default function Timetable({ institutionId, institutionName }) {
  const [entries, setEntries] = useState([]);
  const [courses, setCourses] = useState([]);
  const [groups, setGroups] = useState([]);
  const [venues, setVenues] = useState([]);
  const [lecturers, setLecturers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [editingEntry, setEditingEntry] = useState(null);
  const [saving, setSaving] = useState(false);

  const loadTimetable = useCallback(async () => {
    if (!institutionId) {
      setEntries([]);
      setCourses([]);
      setGroups([]);
      setVenues([]);
      setLecturers([]);
      setLoading(false);
      return;
    }

    try {
      setLoading(true);

      const urls = [
        `${API}/timetables?institution_id=${institutionId}`,
        `${API}/courses?institution_id=${institutionId}`,
        `${API}/student-groups?institution_id=${institutionId}`,
        `${API}/venues?institution_id=${institutionId}`,
        `${API}/lecturers?institution_id=${institutionId}`,
      ];

      const responses = await Promise.all(urls.map((url) => authFetch(url)));

      if (responses.some((response) => !response.ok)) {
        throw new Error("Could not load timetable information.");
      }

      const [timetableData, courseData, groupData, venueData, lecturerData] =
        await Promise.all(responses.map((response) => response.json()));

      setEntries(timetableData);
      setCourses(courseData);
      setGroups(groupData);
      setVenues(venueData);
      setLecturers(lecturerData);
      setError("");
    } catch (err) {
      setError(err.message || "Could not connect to the backend.");
    } finally {
      setLoading(false);
    }
  }, [institutionId]);

  useEffect(() => {
    let ignore = false;

    async function fetchTimetable() {
      if (!ignore) {
        await loadTimetable();
      }
    }

    fetchTimetable();

    return () => {
      ignore = true;
    };
  }, [loadTimetable]);

  async function generateTimetable() {
    if (!institutionId || generating) return;

    setGenerating(true);
    setError("");
    setMessage("");

    try {
      const response = await authFetch(`${API}/timetables/generate`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          institution_id: Number(institutionId),
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Timetable generation failed.");
      }

      const qualityMessage = data.quality?.balanced
        ? "The timetable is evenly distributed across the week."
        : "The timetable was scheduled with the available resources.";

      setMessage(
        `Timetable generated successfully. Newly scheduled: ${data.scheduled_count ?? 0}; existing entries preserved: ${data.preserved_count ?? 0}; total entries: ${data.total_count ?? 0}. ${qualityMessage}`,
      );
      await loadTimetable();
    } catch (err) {
      setError(err.message || "Could not generate timetable.");
    } finally {
      setGenerating(false);
    }
  }

  async function saveTimetableEdit(event) {
    event.preventDefault();

    if (!editingEntry || saving) return;

    setSaving(true);
    setError("");
    setMessage("");

    try {
      const response = await authFetch(`${API}/timetables/${editingEntry.id}`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          institution_id: Number(institutionId),
          day: editingEntry.day,
          start_time: editingEntry.start_time,
          end_time: editingEntry.end_time,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Could not update timetable entry.");
      }

      setMessage(data.message || "Timetable entry updated successfully.");
      setEditingEntry(null);
      await loadTimetable();
    } catch (err) {
      setError(err.message || "Could not update timetable entry.");
    } finally {
      setSaving(false);
    }
  }

  async function deleteTimetableEntry(entry) {
    const confirmed = window.confirm(
      "Are you sure you want to delete this timetable entry?",
    );

    if (!confirmed) return;

    setError("");
    setMessage("");

    try {
      const response = await authFetch(
        `${API}/timetables/${entry.id}?institution_id=${institutionId}`,
        { method: "DELETE" },
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Could not delete timetable entry.");
      }

      setMessage(data.message || "Timetable entry deleted successfully.");
      setEditingEntry(null);
      await loadTimetable();
    } catch (err) {
      setError(err.message || "Could not delete timetable entry.");
    }
  }

  function findName(items, id) {
    if (id == null) return "Not assigned";

    const item = items.find((item) => String(item.id) === String(id));

    return item ? item.name : `ID ${id}`;
  }

  function getCourse(entry) {
    return courses.find((item) => String(item.id) === String(entry.course_id));
  }

  function getLecturerId(entry) {
    return entry.lecturer_id ?? getCourse(entry)?.lecturer_id;
  }

  function getEntriesForDay(day) {
    return entries
      .filter((entry) => entry.day === day)
      .sort((a, b) => a.start_time.localeCompare(b.start_time));
  }

  function getCourseDuration(entry) {
    const start = String(entry.start_time).slice(0, 5);
    const end = String(entry.end_time).slice(0, 5);
    const [startHour, startMinute] = start.split(":").map(Number);
    const [endHour, endMinute] = end.split(":").map(Number);

    return (endHour * 60 + endMinute - startHour * 60 - startMinute) / 60;
  }

  const scheduledCourses = new Set(entries.map((entry) => entry.course_id)).size;
  const scheduledGroups = new Set(entries.map((entry) => entry.group_id)).size;
  const busiestDay = DAYS.map((day) => ({
    day,
    count: getEntriesForDay(day).length,
  })).sort((a, b) => b.count - a.count)[0];

  if (loading) {
    return (
      <section className="panel timetable-page">
        <p>Loading timetable...</p>
      </section>
    );
  }

  return (
    <section className="panel">
      <div className="timetable-heading no-print">
        <div>
          <h2>Generated Timetable</h2>
          <p className="muted">
            View courses, lecturers, student groups, times and venues.
          </p>
        </div>

        <div className="timetable-actions">
          <button
            type="button"
            className="primary-button"
            onClick={generateTimetable}
            disabled={generating || !institutionId}
          >
            {generating ? "Generating..." : "Generate Smart Timetable"}
          </button>

          <button
            type="button"
            className="secondary-button"
            onClick={() => window.print()}
          >
            Print / Export
          </button>
        </div>
      </div>

      <div className="print-heading">
        <h1>SMART TIMETABLE</h1>
        <h2>{institutionName || "Institution"}</h2>
        <p>Generated Academic Timetable</p>
        <p>
          Date generated:{" "}
          {new Date().toLocaleDateString("en-GB", {
            day: "2-digit",
            month: "long",
            year: "numeric",
          })}
        </p>
      </div>

      {message && <p role="status">{message}</p>}
      {error && <p role="alert">{error}</p>}

      {entries.length > 0 && (
        <div className="timetable-summary no-print">
          <article>
            <span>Scheduled lectures</span>
            <strong>{entries.length}</strong>
          </article>
          <article>
            <span>Courses placed</span>
            <strong>{scheduledCourses}</strong>
          </article>
          <article>
            <span>Student groups</span>
            <strong>{scheduledGroups}</strong>
          </article>
          <article>
            <span>Busiest day</span>
            <strong>{busiestDay?.count ? busiestDay.day : "—"}</strong>
          </article>
        </div>
      )}

      {editingEntry && (
        <form
          onSubmit={saveTimetableEdit}
          className="no-print"
          style={{ margin: "16px 0" }}
        >
          <h3>Edit Timetable Entry</h3>

          <label>
            Day
            <select
              value={editingEntry.day}
              onChange={(event) =>
                setEditingEntry({
                  ...editingEntry,
                  day: event.target.value,
                })
              }
            >
              {DAYS.map((day) => (
                <option key={day} value={day}>
                  {day}
                </option>
              ))}
            </select>
          </label>

          <label style={{ marginLeft: "12px" }}>
            Start time
            <input
              type="time"
              required
              value={String(editingEntry.start_time).slice(0, 5)}
              onChange={(event) =>
                setEditingEntry({
                  ...editingEntry,
                  start_time: event.target.value,
                })
              }
            />
          </label>

          <label style={{ marginLeft: "12px" }}>
            End time
            <input
              type="time"
              required
              value={String(editingEntry.end_time).slice(0, 5)}
              onChange={(event) =>
                setEditingEntry({
                  ...editingEntry,
                  end_time: event.target.value,
                })
              }
            />
          </label>

          <button type="submit" disabled={saving}>
            {saving ? "Saving..." : "Save Changes"}
          </button>

          <button
            type="button"
            onClick={() => setEditingEntry(null)}
            disabled={saving}
            style={{ marginLeft: "8px" }}
          >
            Cancel
          </button>
        </form>
      )}

      {entries.length === 0 ? (
        <p>No timetable entries yet. Click Generate Timetable to create one.</p>
      ) : (
        <>
          <div className="weekly-timetable">
            <div className="section-heading">
              <div>
                <h3>Weekly timetable</h3>
                <p>Balanced across the week with no resource conflicts.</p>
              </div>
              <span className="status-pill">{entries.length} lectures</span>
            </div>

            <div className="weekly-grid calendar-blocks">
              <div className="weekly-cell weekly-header">Period</div>

              {DAYS.map((day) => (
                <div className="weekly-cell weekly-header" key={day}>
                  {day}
                </div>
              ))}

              <div className="weekly-cell weekly-time">
                08:00–18:00
              </div>

              {DAYS.map((day) => {
                const dayEntries = getEntriesForDay(day);

                return (
                  <div
                    className="weekly-cell calendar-day"
                    key={day}
                  >
                    <h4 className="calendar-day-title">{day}</h4>
                    {dayEntries.length === 0 ? (
                      <p className="empty-day">No lectures scheduled</p>
                    ) : (
                      dayEntries.map((entry) => {
                        const course = getCourse(entry);

                        return (
                          <article className="weekly-lesson" key={entry.id}>
                            <div className="lesson-topline">
                              <strong>{course?.code || "Course"}</strong>
                              <span>{getCourseDuration(entry)}h</span>
                            </div>
                            <span className="lesson-title">
                              {course?.title || "Course"}
                            </span>
                            <span>
                              {entry.start_time}–{entry.end_time}
                            </span>
                            <span>{findName(groups, entry.group_id)}</span>
                            <span>{findName(venues, entry.venue_id)}</span>
                          </article>
                        );
                      })
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Detailed timetable table: visible on website */}
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>Course</th>
                  <th>Lecturer</th>
                  <th>Student Group</th>
                  <th>Day</th>
                  <th>Start Time</th>
                  <th>End Time</th>
                  <th>Venue</th>
                  <th className="no-print">Actions</th>
                </tr>
              </thead>

              <tbody>
                {entries.map((entry) => {
                  const course = getCourse(entry);
                  const lecturerId = getLecturerId(entry);

                  return (
                    <tr key={entry.id}>
                      <td>
                        {course
                          ? `${course.code} - ${course.title}`
                          : `Course ID ${entry.course_id}`}
                      </td>

                      <td>{findName(lecturers, lecturerId)}</td>
                      <td>{findName(groups, entry.group_id)}</td>
                      <td>{entry.day}</td>
                      <td>{entry.start_time}</td>
                      <td>{entry.end_time}</td>
                      <td>{findName(venues, entry.venue_id)}</td>

                      <td className="no-print">
                        <button
                          type="button"
                          onClick={() =>
                            setEditingEntry({
                              id: entry.id,
                              day: entry.day,
                              start_time: String(entry.start_time).slice(0, 5),
                              end_time: String(entry.end_time).slice(0, 5),
                            })
                          }
                        >
                          Edit
                        </button>

                        <button
                          type="button"
                          onClick={() => deleteTimetableEntry(entry)}
                          style={{ marginLeft: "8px" }}
                        >
                          Delete
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}

      <p className="muted">Total scheduled entries: {entries.length}</p>
    </section>
  );
}
