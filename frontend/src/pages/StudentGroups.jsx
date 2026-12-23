import { useEffect, useState } from "react";

import { API, authFetch } from "../api";

function StudentGroups({ institutionId, selectedInstitutionType }) {
  const [groups, setGroups] = useState([]);
  const [groupTypeOverride, setGroupTypeOverride] = useState(null);

  const institutionType =
    groupTypeOverride || selectedInstitutionType || "university";

  const [name, setName] = useState("");
  const [department, setDepartment] = useState("");
  const [level, setLevel] = useState("");
  const [studentCount, setStudentCount] = useState("0");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!message) return;
    const timeoutId = window.setTimeout(() => setMessage(""), 3000);
    return () => window.clearTimeout(timeoutId);
  }, [message]);

  async function loadGroups() {
    const response = await authFetch(
      `${API}/student-groups?institution_id=${encodeURIComponent(institutionId)}`,
    );

    if (!response.ok) {
      throw new Error("Could not load student groups.");
    }

    setGroups(await response.json());
  }

  useEffect(() => {
    let ignore = false;

    async function fetchGroups() {
      if (!institutionId) {
        setGroups([]);
        setLoading(false);
        return;
      }

      setLoading(true);

      try {
        const response = await authFetch(
          `${API}/student-groups?institution_id=${encodeURIComponent(institutionId)}`,
        );

        if (!response.ok) throw new Error();

        const data = await response.json();

        if (!ignore) {
          setGroups(data);
          setMessage("");
        }
      } catch {
        if (!ignore) {
          setMessage("Could not load student groups. Check your backend.");
        }
      } finally {
        if (!ignore) setLoading(false);
      }
    }

    fetchGroups();

    return () => {
      ignore = true;
    };
  }, [institutionId]);

  function resetForm() {
    setEditingId(null);
    setName("");
    setDepartment("");
    setLevel("");
    setStudentCount("0");
    setGroupTypeOverride(null);
  }

  function startEditing(group) {
    setEditingId(group.id);
    setName(group.name);
    setDepartment(group.department || "");
    setLevel(group.level);
    setStudentCount(String(group.student_count));
    setGroupTypeOverride(group.institution_type);
    setMessage("");
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setMessage("");

    if (!institutionId) {
      setMessage("Please select an institution first.");
      return;
    }

    const count = Number(studentCount);

    if (!Number.isSafeInteger(count) || count < 0) {
      setMessage("Enter a valid non-negative student count.");
      return;
    }

    const payload = {
      institution_id: Number(institutionId),
      institution_type: institutionType,
      name: name.trim(),
      department: institutionType === "university" ? department.trim() : "",
      level: level.trim(),
      student_count: count,
    };

    setSaving(true);

    try {
      const response = await authFetch(
        editingId
          ? `${API}/student-groups/${editingId}`
          : `${API}/student-groups`,
        {
          method: editingId ? "PUT" : "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        },
      );

      const data = await response.json();

      if (!response.ok) {
        setMessage(data.error || "Could not save student group.");
        return;
      }

      const wasEditing = editingId !== null;
      resetForm();

      try {
        await loadGroups();
        setMessage(
          wasEditing
            ? "Student group updated successfully."
            : "Student group added successfully.",
        );
      } catch {
        setMessage("Saved successfully, but the list could not refresh.");
      }
    } catch {
      setMessage("Could not connect to the backend.");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(group) {
    if (!window.confirm(`Delete ${group.name}?`)) return;

    try {
      const response = await authFetch(
        `${API}/student-groups/${group.id}?institution_id=${encodeURIComponent(institutionId)}`,
        {
          method: "DELETE",
        },
      );

      const data = await response.json();

      if (!response.ok) {
        setMessage(data.error || "Could not delete student group.");
        return;
      }

      if (editingId === group.id) resetForm();

      await loadGroups();
      setMessage("Student group deleted successfully.");
    } catch {
      setMessage("Could not delete student group. Check your backend.");
    }
  }

  return (
    <div className="page-content">
      <section className="panel">
        <h2>Student Groups</h2>
        <p className="muted">
          Manage university departments and levels, or secondary-school classes.
        </p>

        {!institutionId ? (
          <p>Please select an institution before managing groups.</p>
        ) : (
          <form className="course-form" onSubmit={handleSubmit}>
            <label>
              Group Type
              <select
                value={institutionType}
                disabled={editingId !== null}
                onChange={(event) => setGroupTypeOverride(event.target.value)}
              >
                <option value="university">University</option>
                <option value="school">School</option>
              </select>
            </label>

            <label>
              Group Name
              <input
                value={name}
                onChange={(event) => setName(event.target.value)}
                placeholder="e.g. Computer Science 200 Level"
                required
              />
            </label>

            {institutionType === "university" && (
              <label>
                Department
                <input
                  value={department}
                  onChange={(event) => setDepartment(event.target.value)}
                  placeholder="e.g. Computer Science"
                  required
                />
              </label>
            )}

            <label>
              Level / Class
              <input
                value={level}
                onChange={(event) => setLevel(event.target.value)}
                placeholder="e.g. 200 Level or SS1"
                required
              />
            </label>

            <label>
              Number of Students
              <input
                type="number"
                min="0"
                step="1"
                value={studentCount}
                onChange={(event) => setStudentCount(event.target.value)}
                required
              />
            </label>

            <button type="submit" disabled={saving}>
              {saving
                ? "Saving..."
                : editingId
                  ? "Save Changes"
                  : "Add Student Group"}
            </button>

            {editingId !== null && (
              <button type="button" onClick={resetForm} disabled={saving}>
                Cancel
              </button>
            )}
          </form>
        )}

        {message && (
          <p className="form-message" role="status">
            {message}
          </p>
        )}
      </section>

      {institutionId && (
        <section className="panel">
          <h3>Registered Student Groups ({groups.length})</h3>

          {loading ? (
            <p className="muted">Loading student groups...</p>
          ) : groups.length === 0 ? (
            <p className="muted">
              No student groups registered for this institution yet.
            </p>
          ) : (
            <div className="table-wrapper">
              <table>
                <thead>
                  <tr>
                    <th>Group</th>
                    <th>Type</th>
                    <th>Department</th>
                    <th>Level / Class</th>
                    <th>Students</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {groups.map((group) => (
                    <tr key={group.id}>
                      <td>{group.name}</td>
                      <td>{group.institution_type}</td>
                      <td>{group.department || "—"}</td>
                      <td>{group.level}</td>
                      <td>{group.student_count}</td>
                      <td>
                        <button
                          type="button"
                          onClick={() => startEditing(group)}
                          disabled={saving}
                        >
                          Edit
                        </button>{" "}
                        <button
                          type="button"
                          onClick={() => handleDelete(group)}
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
      )}
    </div>
  );
}

export default StudentGroups;
