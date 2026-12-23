import { useEffect, useState } from "react";

import { API, authFetch } from "../api";

const emptyForm = {
  name: "",
  capacity: 50,
};

function Venues({ institutionId }) {
  const [venues, setVenues] = useState([]);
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

    async function loadVenues() {
      if (!institutionId) {
        setVenues([]);
        setLoading(false);
        setEditingId(null);
        setForm({ ...emptyForm });
        return;
      }

      setLoading(true);

      try {
        const response = await authFetch(
          `${API}/venues?institution_id=${encodeURIComponent(institutionId)}`,
        );

        if (!response.ok) {
          throw new Error("Could not load venues.");
        }

        const data = await response.json();

        if (!ignore) {
          setVenues(data);
          setMessage("");
        }
      } catch {
        if (!ignore) {
          setMessage("Could not load venues. Check your backend.");
        }
      } finally {
        if (!ignore) setLoading(false);
      }
    }

    loadVenues();

    return () => {
      ignore = true;
    };
  }, [institutionId]);

  function handleChange(event) {
    const { name, value } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: name === "capacity" ? Number(value) : value,
    }));
  }

  function startEditing(venue) {
    setEditingId(venue.id);
    setForm({
      name: venue.name || "",
      capacity: Number(venue.capacity || 50),
    });
    setMessage("");
  }

  function cancelEditing() {
    setEditingId(null);
    setForm({ ...emptyForm });
    setMessage("");
  }

  async function refreshVenues() {
    const response = await authFetch(
      `${API}/venues?institution_id=${encodeURIComponent(institutionId)}`,
    );

    if (!response.ok) {
      throw new Error("Could not refresh venues.");
    }

    setVenues(await response.json());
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
        isEditing ? `${API}/venues/${editingId}` : `${API}/venues`,
        {
          method: isEditing ? "PUT" : "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            ...form,
            name: form.name.trim(),
            capacity: Number(form.capacity),
            institution_id: Number(institutionId),
          }),
        },
      );

      const data = await response.json();

      if (!response.ok) {
        setMessage(data.error || "Could not save venue.");
        return;
      }

      setForm({ ...emptyForm });
      setEditingId(null);

      try {
        await refreshVenues();
        setMessage(
          isEditing
            ? "Venue updated successfully!"
            : "Venue added successfully!",
        );
      } catch {
        setMessage("Venue saved, but the list could not refresh.");
      }
    } catch {
      setMessage("Could not connect to the backend.");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(venue) {
    const confirmed = window.confirm(`Delete venue ${venue.name}?`);

    if (!confirmed) return;

    setMessage("");

    try {
      const response = await authFetch(
        `${API}/venues/${venue.id}?institution_id=${encodeURIComponent(institutionId)}`,
        {
          method: "DELETE",
        },
      );

      const data = await response.json();

      if (!response.ok) {
        setMessage(data.error || "Could not delete venue.");
        return;
      }

      setVenues((previous) => previous.filter((item) => item.id !== venue.id));

      if (editingId === venue.id) {
        cancelEditing();
      }

      setMessage("Venue deleted successfully.");
    } catch {
      setMessage("Could not connect to the backend.");
    }
  }

  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <h2>Venue Management</h2>
          <p>Add, edit and manage venues for the selected institution.</p>
        </div>
      </div>

      {!institutionId ? (
        <section className="panel">
          <p>Please select an institution before managing venues.</p>
        </section>
      ) : (
        <>
          <section className="panel">
            <h3>{editingId !== null ? "Edit venue" : "Add a venue"}</h3>

            <form className="course-form" onSubmit={handleSubmit}>
              <label>
                Venue name
                <input
                  name="name"
                  value={form.name}
                  onChange={handleChange}
                  placeholder="e.g. Main Auditorium"
                  required
                />
              </label>

              <label>
                Capacity
                <input
                  name="capacity"
                  type="number"
                  min="1"
                  step="1"
                  value={form.capacity}
                  onChange={handleChange}
                  required
                />
              </label>

              <button type="submit" disabled={saving}>
                {saving
                  ? "Saving..."
                  : editingId !== null
                    ? "Save Changes"
                    : "Add Venue"}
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
            <h3>Registered venues ({venues.length})</h3>

            {loading ? (
              <p className="muted">Loading venues...</p>
            ) : venues.length === 0 ? (
              <p className="muted">No venues registered yet.</p>
            ) : (
              <div className="table-wrapper">
                <table>
                  <thead>
                    <tr>
                      <th>Venue name</th>
                      <th>Capacity</th>
                      <th>Actions</th>
                    </tr>
                  </thead>

                  <tbody>
                    {venues.map((venue) => (
                      <tr key={venue.id}>
                        <td>{venue.name}</td>
                        <td>{venue.capacity}</td>
                        <td>
                          <button
                            type="button"
                            onClick={() => startEditing(venue)}
                            disabled={saving}
                          >
                            Edit
                          </button>{" "}
                          <button
                            type="button"
                            onClick={() => handleDelete(venue)}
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

export default Venues;

