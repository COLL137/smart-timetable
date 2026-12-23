import { useEffect, useState } from "react";

import { API, authFetch } from "../api";

const emptyForm = {
  name: "",
  department: "",
};

function Lecturers({ institutionId }) {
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

    async function loadLecturers() {
      if (!institutionId) {
        setLecturers([]);
        setLoading(false);
        setEditingId(null);
        setForm({ ...emptyForm });
        return;
      }

      setLoading(true);

      try {
        const response = await authFetch(
          `${API}/lecturers?institution_id=${encodeURIComponent(institutionId)}`,
        );

        if (!response.ok) {
          throw new Error("Could not load lecturers.");
        }

        const data = await response.json();

        if (!ignore) {
          setLecturers(data);
          setMessage("");
        }
      } catch {
        if (!ignore) {
          setMessage("Could not load lecturers. Check your backend.");
        }
      } finally {
        if (!ignore) setLoading(false);
      }
    }

    loadLecturers();

    return () => {
      ignore = true;
    };
  }, [institutionId]);

  function handleChange(event) {
    const { name, value } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  }

  function startEditing(lecturer) {
    setEditingId(lecturer.id);
    setForm({
      name: lecturer.name || "",
      department: lecturer.department || "",
    });
    setMessage("");
  }

  function cancelEditing() {
    setEditingId(null);
    setForm({ ...emptyForm });
    setMessage("");
  }

  async function refreshLecturers() {
    const response = await authFetch(
      `${API}/lecturers?institution_id=${encodeURIComponent(institutionId)}`,
    );

    if (!response.ok) {
      throw new Error("Could not refresh lecturers.");
    }

    setLecturers(await response.json());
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
      const isEditing = editingId !== null;

      const response = await authFetch(
        isEditing ? `${API}/lecturers/${editingId}` : `${API}/lecturers`,
        {
          method: isEditing ? "PUT" : "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            ...form,
            institution_id: Number(institutionId),
          }),
        },
      );

      const data = await response.json();

      if (!response.ok) {
        setMessage(data.error || "Could not save lecturer.");
        return;
      }

      setForm({ ...emptyForm });
      setEditingId(null);

      try {
        await refreshLecturers();
        setMessage(
          isEditing
            ? "Lecturer updated successfully!"
            : "Lecturer added successfully!",
        );
      } catch {
        setMessage("Lecturer saved, but the list could not refresh.");
      }
    } catch {
      setMessage("Could not connect to the backend.");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(lecturer) {
    const confirmed = window.confirm(`Delete lecturer ${lecturer.name}?`);

    if (!confirmed) return;

    setMessage("");

    try {
      const response = await authFetch(
        `${API}/lecturers/${lecturer.id}?institution_id=${encodeURIComponent(institutionId)}`,
        {
          method: "DELETE",
        },
      );

      const data = await response.json();

      if (!response.ok) {
        setMessage(data.error || "Could not delete lecturer.");
        return;
      }

      setLecturers((previous) =>
        previous.filter((item) => item.id !== lecturer.id),
      );

      if (editingId === lecturer.id) {
        cancelEditing();
      }

      setMessage("Lecturer deleted successfully.");
    } catch {
      setMessage("Could not connect to the backend.");
    }
  }

  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <h2>Lecturer Management</h2>
          <p>Add, edit and manage lecturers for the selected institution.</p>
        </div>
      </div>

      {!institutionId ? (
        <section className="panel">
          <p>Please select an institution before managing lecturers.</p>
        </section>
      ) : (
        <>
          <section className="panel">
            <h3>{editingId !== null ? "Edit lecturer" : "Add a lecturer"}</h3>

            <form className="course-form" onSubmit={handleSubmit}>
              <label>
                Lecturer name
                <input
                  name="name"
                  value={form.name}
                  onChange={handleChange}
                  placeholder="e.g. John Okafor"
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

              <button type="submit" disabled={saving}>
                {saving
                  ? "Saving..."
                  : editingId !== null
                    ? "Save Changes"
                    : "Add Lecturer"}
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
            <h3>Registered lecturers ({lecturers.length})</h3>

            {loading ? (
              <p className="muted">Loading lecturers...</p>
            ) : lecturers.length === 0 ? (
              <p className="muted">No lecturers registered yet.</p>
            ) : (
              <div className="table-wrapper">
                <table>
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>Department</th>
                      <th>Actions</th>
                    </tr>
                  </thead>

                  <tbody>
                    {lecturers.map((lecturer) => (
                      <tr key={lecturer.id}>
                        <td>{lecturer.name}</td>
                        <td>{lecturer.department}</td>
                        <td>
                          <button
                            type="button"
                            onClick={() => startEditing(lecturer)}
                            disabled={saving}
                          >
                            Edit
                          </button>{" "}
                          <button
                            type="button"
                            onClick={() => handleDelete(lecturer)}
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

export default Lecturers;
