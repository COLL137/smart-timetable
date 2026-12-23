import { useEffect, useState } from "react";

import { API, authFetch } from "../api";

const emptyForm = {
  code: "",
  title: "",
  department: "",
  level: "200",
  duration: 1,
  lecturer_id: "",
};

function Courses({ institutionId }) {
  const [courses, setCourses] = useState([]);
  const [lecturers, setLecturers] = useState([]);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState({ ...emptyForm });

  useEffect(() => {
    if (!message) return;

    const timeoutId = window.setTimeout(() => setMessage(""), 3000);
    return () => window.clearTimeout(timeoutId);
  }, [message]);

  useEffect(() => {
    let ignore = false;

    async function fetchInstitutionData() {
      if (!institutionId) {
        setCourses([]);
        setLecturers([]);
        setLoading(false);
        setEditingId(null);
        setForm({ ...emptyForm });
        return;
      }

      setLoading(true);

      try {
        const [coursesResponse, lecturersResponse] = await Promise.all([
          authFetch(
            `${API}/courses?institution_id=${encodeURIComponent(institutionId)}`,
          ),
          authFetch(
            `${API}/lecturers?institution_id=${encodeURIComponent(institutionId)}`,
          ),
        ]);

        if (!coursesResponse.ok || !lecturersResponse.ok) {
          throw new Error("Failed to load institution data.");
        }

        const [coursesData, lecturersData] = await Promise.all([
          coursesResponse.json(),
          lecturersResponse.json(),
        ]);

        if (!ignore) {
          setCourses(coursesData);
          setLecturers(lecturersData);
          setMessage("");
        }
      } catch {
        if (!ignore) {
          setMessage(
            "Could not load courses or lecturers. Check your backend.",
          );
        }
      } finally {
        if (!ignore) setLoading(false);
      }
    }

    fetchInstitutionData();

    return () => {
      ignore = true;
    };
  }, [institutionId]);

  function handleChange(event) {
    const { name, value } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: name === "duration" ? Number(value) : value,
    }));
  }

  function startEditing(course) {
    setEditingId(course.id);
    setForm({
      code: course.code || "",
      title: course.title || "",
      department: course.department || "",
      level: String(course.level || "200"),
      duration: Number(course.duration || 1),
      lecturer_id: course.lecturer_id ? String(course.lecturer_id) : "",
    });
    setMessage("");
  }

  function cancelEditing() {
    setEditingId(null);
    setForm({ ...emptyForm });
    setMessage("");
  }

  async function refreshCourses() {
    const response = await authFetch(
      `${API}/courses?institution_id=${encodeURIComponent(institutionId)}`,
    );

    if (!response.ok) {
      throw new Error("Could not refresh courses.");
    }

    const data = await response.json();
    setCourses(data);
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setMessage("");

    if (!institutionId) {
      setMessage("Please select an institution first.");
      return;
    }

    setSaving(true);

    try {
      const payload = {
        ...form,
        code: form.code.trim(),
        title: form.title.trim(),
        department: form.department.trim(),
        institution_id: Number(institutionId),
        duration: Number(form.duration),
        lecturer_id: form.lecturer_id ? Number(form.lecturer_id) : null,
      };

      const isEditing = editingId !== null;

      const response = await authFetch(
        isEditing ? `${API}/courses/${editingId}` : `${API}/courses`,
        {
          method: isEditing ? "PUT" : "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(payload),
        },
      );

      const data = await response.json();

      if (!response.ok) {
        setMessage(data.error || "Could not save the course.");
        return;
      }

      setForm({ ...emptyForm });
      setEditingId(null);

      try {
        await refreshCourses();
        setMessage(
          isEditing
            ? "Course updated successfully!"
            : "Course added successfully!",
        );
      } catch {
        setMessage(
          isEditing
            ? "Course updated, but the list could not refresh."
            : "Course added, but the list could not refresh.",
        );
      }
    } catch {
      setMessage("Could not connect to the backend.");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(course) {
    const confirmed = window.confirm(`Delete course ${course.code}?`);

    if (!confirmed) return;

    setMessage("");

    try {
      const response = await authFetch(
        `${API}/courses/${course.id}?institution_id=${encodeURIComponent(institutionId)}`,
        {
          method: "DELETE",
        },
      );

      const data = await response.json();

      if (!response.ok) {
        setMessage(data.error || "Could not delete course.");
        return;
      }

      setCourses((previous) =>
        previous.filter((item) => item.id !== course.id),
      );

      if (editingId === course.id) {
        cancelEditing();
      }

      setMessage("Course deleted successfully.");
    } catch {
      setMessage("Could not connect to the backend.");
    }
  }

  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <h2>Course Management</h2>
          <p>Add, edit and manage courses for the selected institution.</p>
        </div>
      </div>

      {!institutionId ? (
        <section className="panel">
          <p>Please select an institution before managing courses.</p>
        </section>
      ) : (
        <>
          <section className="panel">
            <h3>{editingId !== null ? "Edit course" : "Add a course"}</h3>

            <form className="course-form" onSubmit={handleSubmit}>
              <label>
                Course code
                <input
                  name="code"
                  value={form.code}
                  onChange={handleChange}
                  placeholder="e.g. CSC205"
                  required
                />
              </label>

              <label>
                Course title
                <input
                  name="title"
                  value={form.title}
                  onChange={handleChange}
                  placeholder="e.g. Data Structures"
                  required
                />
              </label>

              <label>
                Department
                <input
                  name="department"
                  value={form.department}
                  onChange={handleChange}
                  placeholder="e.g. Computer Science"
                  required
                />
              </label>

              <label>
                Level
                <select name="level" value={form.level} onChange={handleChange}>
                  <option value="100">100 Level</option>
                  <option value="200">200 Level</option>
                  <option value="300">300 Level</option>
                  <option value="400">400 Level</option>
                </select>
              </label>

              <label>
                Duration (hours)
                <select
                  name="duration"
                  value={form.duration}
                  onChange={handleChange}
                >
                  <option value={1}>1 hour</option>
                  <option value={2}>2 hours</option>
                  <option value={3}>3 hours</option>
                  <option value={4}>4 hours</option>
                </select>
              </label>

              <label>
                Assigned lecturer
                <select
                  name="lecturer_id"
                  value={form.lecturer_id}
                  onChange={handleChange}
                >
                  <option value="">Unassigned</option>

                  {lecturers.map((lecturer) => (
                    <option key={lecturer.id} value={lecturer.id}>
                      {lecturer.name} â€” {lecturer.department}
                    </option>
                  ))}
                </select>
              </label>

              <button type="submit" disabled={saving}>
                {saving
                  ? "Saving..."
                  : editingId !== null
                    ? "Save Changes"
                    : "Add Course"}
              </button>

              {editingId !== null && (
                <button type="button" onClick={cancelEditing} disabled={saving}>
                  Cancel Edit
                </button>
              )}
            </form>

            {message && (
              <p className="form-message" role="status">
                {message}
              </p>
            )}
          </section>

          <section className="panel">
            <h3>Registered courses ({courses.length})</h3>

            {loading ? (
              <p className="muted">Loading courses...</p>
            ) : courses.length === 0 ? (
              <p className="muted">
                No courses added for this institution yet.
              </p>
            ) : (
              <div className="table-wrapper">
                <table>
                  <thead>
                    <tr>
                      <th>Code</th>
                      <th>Course title</th>
                      <th>Department</th>
                      <th>Level</th>
                      <th>Duration</th>
                      <th>Lecturer</th>
                      <th>Actions</th>
                    </tr>
                  </thead>

                  <tbody>
                    {courses.map((course) => (
                      <tr key={course.id}>
                        <td>{course.code}</td>
                        <td>{course.title}</td>
                        <td>{course.department}</td>
                        <td>{course.level}</td>
                        <td>{course.duration} hour(s)</td>
                        <td>{course.lecturer_name || "Unassigned"}</td>
                        <td>
                          <button
                            type="button"
                            onClick={() => startEditing(course)}
                            disabled={saving}
                          >
                            Edit
                          </button>{" "}
                          <button
                            type="button"
                            onClick={() => handleDelete(course)}
                            disabled={saving}
                          >
                            Delete
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}

export default Courses;


