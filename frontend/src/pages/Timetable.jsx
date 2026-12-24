import { useCallback, useEffect, useState } from "react";

import { API, authFetch } from "../api";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"];

export default function Timetable({ institutionId, institutionName }) {
  const [entries, setEntries] = useState([]);
  const [courses, setCourses] = useState([]);
  const [groups, setGroups] = useState([]);
  const [venues, setVenues] = useState([]);
  const [lecturers, setLecturers] = useState([]);
  const [versions, setVersions] = useState([]);
  const [versionName, setVersionName] = useState("");
  const [comparison, setComparison] = useState(null);
  const [savingVersion, setSavingVersion] = useState(false);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [validation, setValidation] = useState(null);
  const [failure, setFailure] = useState(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [savingSettings, setSavingSettings] = useState(false);
  const [settings, setSettings] = useState({
    timezone: "Africa/Lagos",
    school_days: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
    day_start: "08:00",
    day_end: "18:00",
    period_minutes: 60,
    break_rules: [],
    scheduling_rules: {
      max_lectures_per_day: 4,
      avoid_consecutive: false,
      prefer_even_distribution: true,
      lecturer_unavailable: {},
      venue_unavailable: {},
    },
  });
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
        `${API}/institutions/${institutionId}/settings`,
        `${API}/timetables/versions?institution_id=${institutionId}`,
      ];

      const responses = await Promise.all(urls.map((url) => authFetch(url)));

      if (responses.some((response) => !response.ok)) {
        throw new Error("Could not load timetable information.");
      }

      const [
        timetableData,
        courseData,
        groupData,
        venueData,
        lecturerData,
        settingsData,
        versionData,
      ] = await Promise.all(responses.map((response) => response.json()));

      setEntries(timetableData);
      setCourses(courseData);
      setGroups(groupData);
      setVenues(venueData);
      setLecturers(lecturerData);
      setSettings(settingsData);
      setVersions(versionData);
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
    setValidation(null);
    setFailure(null);

    try {
      const validationResponse = await authFetch(
        `${API}/timetables/validate`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            institution_id: Number(institutionId),
          }),
        },
      );
      const validationData = await validationResponse.json();

      if (!validationResponse.ok) {
        throw new Error(
          validationData.error || "Could not validate timetable setup.",
        );
      }

      setValidation(validationData);

      if (!validationData.ready) {
        throw new Error(
          "Resolve the validation issues before generating a timetable.",
        );
      }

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
        setFailure(data.failure || null);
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

  async function saveSchedulingSettings(event) {
    event.preventDefault();
    setSavingSettings(true);
    setError("");
    setMessage("");

    try {
      const response = await authFetch(
        `${API}/institutions/${institutionId}/settings`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(settings),
        },
      );
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Could not save scheduling settings.");
      }

      setSettings(data.settings);
      setMessage(data.message || "Scheduling settings saved.");
      setSettingsOpen(false);
    } catch (err) {
      setError(err.message || "Could not save scheduling settings.");
    } finally {
      setSavingSettings(false);
    }
  }

  async function loadVersions() {
    const response = await authFetch(
      `${API}/timetables/versions?institution_id=${institutionId}`,
    );
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.error || "Could not load timetable versions.");
    }

    setVersions(data);
  }

  async function createVersion() {
    if (!versionName.trim()) {
      setError("Enter a name for this timetable version.");
      return;
    }

    setSavingVersion(true);
    setError("");
    setMessage("");

    try {
      const response = await authFetch(`${API}/timetables/versions`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          institution_id: Number(institutionId),
          name: versionName.trim(),
          source: "manual",
        }),
      });
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Could not create timetable version.");
      }

      setVersionName("");
      setMessage(data.message);
      await loadVersions();
    } catch (err) {
      setError(err.message || "Could not create timetable version.");
    } finally {
      setSavingVersion(false);
    }
  }

  async function publishVersion(versionId) {
    try {
      const response = await authFetch(
        `${API}/timetables/versions/${versionId}/publish`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ institution_id: Number(institutionId) }),
        },
      );
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Could not publish timetable version.");
      }

      setMessage(data.message);
      await loadVersions();
    } catch (err) {
      setError(err.message || "Could not publish timetable version.");
    }
  }

  async function restoreVersion(versionId) {
    if (!window.confirm("Restore this timetable version?")) return;

    try {
      const response = await authFetch(
        `${API}/timetables/versions/${versionId}/restore`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ institution_id: Number(institutionId) }),
        },
      );
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Could not restore timetable version.");
      }

      setMessage(data.message);
      await loadTimetable();
    } catch (err) {
      setError(err.message || "Could not restore timetable version.");
    }
  }

  async function compareVersion(versionId) {
    try {
      const response = await authFetch(
        `${API}/timetables/versions/${versionId}/compare?institution_id=${institutionId}`,
      );
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Could not compare timetable version.");
      }

      setComparison(data);
    } catch (err) {
      setError(err.message || "Could not compare timetable version.");
    }
  }

  async function deleteVersion(versionId) {
    if (!window.confirm("Delete this timetable version?")) return;

    try {
      const response = await authFetch(
        `${API}/timetables/versions/${versionId}?institution_id=${institutionId}`,
        { method: "DELETE" },
      );
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Could not delete timetable version.");
      }

      setMessage(data.message);
      await loadVersions();
    } catch (err) {
      setError(err.message || "Could not delete timetable version.");
    }
  }

  function toggleSchoolDay(day) {
    setSettings((current) => ({
      ...current,
      school_days: current.school_days.includes(day)
        ? current.school_days.filter((item) => item !== day)
        : [...current.school_days, day],
    }));
  }

  function updateSchedulingRule(key, value) {
    setSettings((current) => ({
      ...current,
      scheduling_rules: {
        ...current.scheduling_rules,
        [key]: value,
      },
    }));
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
            className="secondary-button"
            onClick={() => setSettingsOpen((open) => !open)}
          >
            Scheduling settings
          </button>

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

        {settingsOpen && (
          <form
            className="scheduling-settings no-print"
            onSubmit={saveSchedulingSettings}
          >
            <div className="section-heading">
              <div>
                <h3>Scheduling settings</h3>
                <p>Control working hours, days, breaks, and generation preferences.</p>
              </div>
            </div>

            <div className="settings-grid">
              <label>
                Day starts
                <input
                  type="time"
                  value={settings.day_start}
                  onChange={(event) =>
                    setSettings({
                      ...settings,
                      day_start: event.target.value,
                    })
                  }
                />
              </label>

              <label>
                Day ends
                <input
                  type="time"
                  value={settings.day_end}
                  onChange={(event) =>
                    setSettings({
                      ...settings,
                      day_end: event.target.value,
                    })
                  }
                />
              </label>

              <label>
                Period length (minutes)
                <input
                  type="number"
                  min="15"
                  max="240"
                  step="15"
                  value={settings.period_minutes}
                  onChange={(event) =>
                    setSettings({
                      ...settings,
                      period_minutes: Number(event.target.value),
                    })
                  }
                />
              </label>

              <label>
                Maximum lectures per day
                <input
                  type="number"
                  min="1"
                  max="10"
                  value={settings.scheduling_rules.max_lectures_per_day}
                  onChange={(event) =>
                    updateSchedulingRule(
                      "max_lectures_per_day",
                      Number(event.target.value),
                    )
                  }
                />
              </label>
            </div>

            <fieldset>
              <legend>Working days</legend>
              <div className="day-options">
                {DAYS.map((day) => (
                  <label key={day}>
                    <input
                      type="checkbox"
                      checked={settings.school_days.includes(day)}
                      onChange={() => toggleSchoolDay(day)}
                    />
                    {day}
                  </label>
                ))}
              </div>
            </fieldset>

            <div className="settings-toggle-grid">
              <label>
                <input
                  type="checkbox"
                  checked={settings.scheduling_rules.avoid_consecutive}
                  onChange={(event) =>
                    updateSchedulingRule(
                      "avoid_consecutive",
                      event.target.checked,
                    )
                  }
                />
                Avoid consecutive lectures
              </label>

              <label>
                <input
                  type="checkbox"
                  checked={settings.scheduling_rules.prefer_even_distribution}
                  onChange={(event) =>
                    updateSchedulingRule(
                      "prefer_even_distribution",
                      event.target.checked,
                    )
                  }
                />
                Prefer even weekday distribution
              </label>
            </div>

            <div className="settings-actions">
              <button type="submit" disabled={savingSettings}>
                {savingSettings ? "Saving..." : "Save scheduling settings"}
              </button>
              <button
                type="button"
                className="secondary-button"
                onClick={() => setSettingsOpen(false)}
              >
                Cancel
              </button>
            </div>
          </form>
        )}

        <section className="version-panel no-print">
          <div className="section-heading">
            <div>
              <h3>Timetable versions</h3>
              <p>Save snapshots, publish a version, or restore a previous schedule.</p>
            </div>
          </div>

          <div className="version-create">
            <input
              value={versionName}
              onChange={(event) => setVersionName(event.target.value)}
              placeholder="Version name"
            />
            <button
              type="button"
              onClick={createVersion}
              disabled={savingVersion}
            >
              {savingVersion ? "Saving..." : "Save current timetable"}
            </button>
          </div>

          {comparison && (
            <div className="comparison-summary">
              <strong>Comparison</strong>
              <span>{comparison.unchanged_count} unchanged</span>
              <span>{comparison.added_count} added</span>
              <span>{comparison.removed_count} removed</span>
            </div>
          )}

          <div className="version-list">
            {versions.map((version) => (
              <article key={version.id}>
                <div>
                  <strong>{version.name}</strong>
                  <span>
                    {version.status} · {version.entry_count} entries
                  </span>
                </div>
                <div className="version-actions">
                  <button
                    type="button"
                    onClick={() => compareVersion(version.id)}
                  >
                    Compare
                  </button>
                  <button
                    type="button"
                    onClick={() => publishVersion(version.id)}
                    disabled={version.status === "published"}
                  >
                    Publish
                  </button>
                  <button
                    type="button"
                    onClick={() => restoreVersion(version.id)}
                  >
                    Restore
                  </button>
                  <button
                    type="button"
                    onClick={() => deleteVersion(version.id)}
                  >
                    Delete
                  </button>
                </div>
              </article>
            ))}

            {versions.length === 0 && (
              <p className="muted">No saved timetable versions yet.</p>
            )}
          </div>
        </section>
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

      {validation && (
        <section className="validation-report no-print">
          <div className="validation-heading">
            <div>
              <h3>Pre-generation report</h3>
              <p>
                {validation.ready
                  ? "Your setup is ready for timetable generation."
                  : "Resolve the issues below before generating."}
              </p>
            </div>
            <span
              className={`status-pill ${validation.ready ? "ready" : "blocked"}`}
            >
              {validation.ready ? "Ready" : "Needs attention"}
            </span>
          </div>

          <div className="validation-summary">
            {Object.entries(validation.summary).map(([label, value]) => (
              <article key={label}>
                <span>{label.replaceAll("_", " ")}</span>
                <strong>{value}</strong>
              </article>
            ))}
          </div>

          {validation.errors.length > 0 && (
            <div className="validation-list validation-errors">
              <h4>Blocking issues</h4>
              <ul>
                {validation.errors.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          )}

          {failure && (
            <section className="generation-failure no-print">
              <h3>Why generation stopped</h3>
              {failure.assignment && (
                <p>
                  The final blocked assignment was{" "}
                  <strong>{failure.assignment.course}</strong> for{" "}
                  <strong>{failure.assignment.group}</strong>.
                </p>
              )}

              <div className="failure-metrics">
                {Object.entries(failure.metrics || {}).map(([label, value]) => (
                  <article key={label}>
                    <span>{label.replaceAll("_", " ")}</span>
                    <strong>{value}</strong>
                  </article>
                ))}
              </div>

              <h4>Suggested fixes</h4>
              <ul>
                {(failure.suggestions || []).map((suggestion) => (
                  <li key={suggestion}>{suggestion}</li>
                ))}
              </ul>
            </section>
          )}

          {validation.warnings.length > 0 && (
            <div className="validation-list validation-warnings">
              <h4>Warnings</h4>
              <ul>
                {validation.warnings.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="validation-checks">
            {validation.checks.map((check) => (
              <article key={check.label}>
                <span>{check.ok ? "✓" : "!"}</span>
                <div>
                  <strong>{check.label}</strong>
                  <p>{check.detail}</p>
                </div>
              </article>
            ))}
          </div>
        </section>
      )}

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
