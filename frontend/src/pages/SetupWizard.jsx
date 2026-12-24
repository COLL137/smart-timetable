import { useState } from "react";

import { API, authFetch } from "../api";

const STEPS = [
  "Institution",
  "Lecturer",
  "Venue",
  "Student group",
  "Course",
  "Generate",
];

export default function SetupWizard({ onComplete }) {
  const [step, setStep] = useState(0);
  const [institutionId, setInstitutionId] = useState(null);
  const [institution, setInstitution] = useState({
    name: "",
    institution_type: "university",
    location: "",
  });
  const [lecturer, setLecturer] = useState({
    name: "",
    department: "",
  });
  const [venue, setVenue] = useState({
    name: "",
    capacity: 50,
  });
  const [group, setGroup] = useState({
    name: "",
    department: "",
    level: "100",
    student_count: 40,
  });
  const [course, setCourse] = useState({
    code: "",
    title: "",
    department: "",
    level: "100",
    duration: 1,
  });
  const [lecturerId, setLecturerId] = useState(null);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submitStep(event) {
    event.preventDefault();
    setSubmitting(true);
    setError("");

    try {
      let response;
      let data;

      if (step === 0) {
        response = await authFetch(`${API}/institutions`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(institution),
        });
        data = await response.json();

        if (!response.ok) {
          throw new Error(data.error || "Could not create institution.");
        }

        setInstitutionId(data.id);
      } else if (step === 1) {
        response = await authFetch(`${API}/lecturers`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            institution_id: institutionId,
            ...lecturer,
          }),
        });
        data = await response.json();

        if (!response.ok) {
          throw new Error(data.error || "Could not add lecturer.");
        }

        setLecturerId(data.id);
      } else if (step === 2) {
        response = await authFetch(`${API}/venues`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            institution_id: institutionId,
            ...venue,
          }),
        });
        data = await response.json();

        if (!response.ok) {
          throw new Error(data.error || "Could not add venue.");
        }
      } else if (step === 3) {
        response = await authFetch(`${API}/student-groups`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            institution_id: institutionId,
            institution_type: institution.institution_type,
            ...group,
          }),
        });
        data = await response.json();

        if (!response.ok) {
          throw new Error(data.error || "Could not add student group.");
        }
      } else if (step === 4) {
        response = await authFetch(`${API}/courses`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            institution_id: institutionId,
            lecturer_id: lecturerId,
            ...course,
          }),
        });
        data = await response.json();

        if (!response.ok) {
          throw new Error(data.error || "Could not add course.");
        }
      } else {
        response = await authFetch(`${API}/timetables/generate`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ institution_id: institutionId }),
        });
        data = await response.json();

        if (!response.ok) {
          throw new Error(data.error || "Could not generate timetable.");
        }

        onComplete(institutionId);
        return;
      }

      setStep((current) => current + 1);
    } catch (err) {
      setError(err.message || "Could not save setup information.");
    } finally {
      setSubmitting(false);
    }
  }

  function updateState(setter, key, value) {
    setter((current) => ({ ...current, [key]: value }));
  }

  return (
    <section className="panel setup-wizard">
      <div className="setup-header">
        <div>
          <p className="eyebrow">FIRST-TIME SETUP</p>
          <h2>Build your first timetable</h2>
          <p>
            Add the minimum academic resources, then let SmartTime generate a
            conflict-free schedule.
          </p>
        </div>
        <span>{step + 1} / {STEPS.length}</span>
      </div>

      <div className="setup-progress">
        {STEPS.map((label, index) => (
          <span
            key={label}
            className={index <= step ? "active" : ""}
          >
            {index + 1}. {label}
          </span>
        ))}
      </div>

      <form onSubmit={submitStep} className="setup-form">
        {step === 0 && (
          <>
            <h3>Institution details</h3>
            <label>
              Institution name
              <input
                value={institution.name}
                onChange={(event) =>
                  updateState(setInstitution, "name", event.target.value)
                }
                required
              />
            </label>
            <label>
              Institution type
              <select
                value={institution.institution_type}
                onChange={(event) =>
                  updateState(
                    setInstitution,
                    "institution_type",
                    event.target.value,
                  )
                }
              >
                <option value="university">University</option>
                <option value="school">Secondary school</option>
              </select>
            </label>
            <label>
              Location
              <input
                value={institution.location}
                onChange={(event) =>
                  updateState(setInstitution, "location", event.target.value)
                }
              />
            </label>
          </>
        )}

        {step === 1 && (
          <>
            <h3>Add a lecturer</h3>
            <label>
              Lecturer name
              <input
                value={lecturer.name}
                onChange={(event) =>
                  updateState(setLecturer, "name", event.target.value)
                }
                required
              />
            </label>
            <label>
              Department
              <input
                value={lecturer.department}
                onChange={(event) =>
                  updateState(setLecturer, "department", event.target.value)
                }
                required
              />
            </label>
          </>
        )}

        {step === 2 && (
          <>
            <h3>Add a venue</h3>
            <label>
              Venue name
              <input
                value={venue.name}
                onChange={(event) =>
                  updateState(setVenue, "name", event.target.value)
                }
                required
              />
            </label>
            <label>
              Capacity
              <input
                type="number"
                min="1"
                value={venue.capacity}
                onChange={(event) =>
                  updateState(setVenue, "capacity", Number(event.target.value))
                }
                required
              />
            </label>
          </>
        )}

        {step === 3 && (
          <>
            <h3>Add a student group</h3>
            <label>
              Group name
              <input
                value={group.name}
                onChange={(event) =>
                  updateState(setGroup, "name", event.target.value)
                }
                required
              />
            </label>
            {institution.institution_type === "university" && (
              <label>
                Department
                <input
                  value={group.department}
                  onChange={(event) =>
                    updateState(setGroup, "department", event.target.value)
                  }
                  required
                />
              </label>
            )}
            <label>
              Level
              <input
                value={group.level}
                onChange={(event) =>
                  updateState(setGroup, "level", event.target.value)
                }
                required
              />
            </label>
            <label>
              Student count
              <input
                type="number"
                min="1"
                value={group.student_count}
                onChange={(event) =>
                  updateState(
                    setGroup,
                    "student_count",
                    Number(event.target.value),
                  )
                }
                required
              />
            </label>
          </>
        )}

        {step === 4 && (
          <>
            <h3>Add a course</h3>
            <label>
              Course code
              <input
                value={course.code}
                onChange={(event) =>
                  updateState(setCourse, "code", event.target.value)
                }
                required
              />
            </label>
            <label>
              Course title
              <input
                value={course.title}
                onChange={(event) =>
                  updateState(setCourse, "title", event.target.value)
                }
                required
              />
            </label>
            <label>
              Department
              <input
                value={course.department}
                onChange={(event) =>
                  updateState(setCourse, "department", event.target.value)
                }
                required
              />
            </label>
            <label>
              Level
              <input
                value={course.level}
                onChange={(event) =>
                  updateState(setCourse, "level", event.target.value)
                }
                required
              />
            </label>
            <label>
              Duration (hours)
              <input
                type="number"
                min="1"
                max="4"
                value={course.duration}
                onChange={(event) =>
                  updateState(setCourse, "duration", Number(event.target.value))
                }
                required
              />
            </label>
          </>
        )}

        {step === 5 && (
          <div className="setup-review">
            <h3>Ready to generate</h3>
            <p>
              SmartTime will validate the setup and generate a conflict-free
              timetable for <strong>{institution.name}</strong>.
            </p>
          </div>
        )}

        {error && <p role="alert">{error}</p>}

        <button type="submit" disabled={submitting}>
          {submitting
            ? "Please wait..."
            : step === 5
              ? "Generate timetable"
              : "Save and continue"}
        </button>
      </form>
    </section>
  );
}
