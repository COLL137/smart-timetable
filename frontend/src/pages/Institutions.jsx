import { useEffect, useState } from "react";

import { API, authFetch } from "../api";

function Institutions() {
  const [institutions, setInstitutions] = useState([]);
  const [name, setName] = useState("");
  const [institutionType, setInstitutionType] = useState("university");
  const [location, setLocation] = useState("");
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let ignore = false;

    async function fetchInstitutions() {
      try {
        const response = await authFetch(`${API}/institutions`);

        if (!response.ok) {
          throw new Error("Unable to load institutions.");
        }

        const data = await response.json();

        if (!ignore) {
          setInstitutions(data);
        }
      } catch {
        if (!ignore) {
          setMessage("Could not load institutions. Check your backend.");
        }
      } finally {
        if (!ignore) {
          setLoading(false);
        }
      }
    }

    fetchInstitutions();

    return () => {
      ignore = true;
    };
  }, []);

  async function loadInstitutions() {
    const response = await authFetch(`${API}/institutions`);

    if (!response.ok) {
      throw new Error("Unable to refresh institutions.");
    }

    const data = await response.json();
    setInstitutions(data);
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setMessage("");

    try {
      const response = await authFetch(`${API}/institutions`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: name.trim(),
          institution_type: institutionType,
          location: location.trim(),
          email: email.trim() || null,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        setMessage(data.error || "Could not add institution.");
        return;
      }

      setName("");
      setLocation("");
      setEmail("");

      try {
        await loadInstitutions();
        setMessage("Institution added successfully.");
      } catch {
        setMessage(
          "Institution may have been saved, but the list could not refresh.",
        );
      }
    } catch {
      setMessage("Could not connect to the backend.");
    }
  }

  return (
    <section className="panel">
      <h2>Institutions</h2>
      <p className="muted">
        Manage universities and secondary schools registered on SmartTime.
      </p>

      <form className="course-form" onSubmit={handleSubmit}>
        <label>
          Institution Name
          <input
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="e.g. University of Delta Agbor"
            required
          />
        </label>

        <label>
          Institution Type
          <select
            value={institutionType}
            onChange={(event) => setInstitutionType(event.target.value)}
          >
            <option value="university">University</option>
            <option value="school">Secondary School</option>
          </select>
        </label>

        <label>
          Location
          <input
            value={location}
            onChange={(event) => setLocation(event.target.value)}
            placeholder="e.g. Agbor, Delta State"
          />
        </label>

        <label>
          Contact Email
          <input
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="Institution email (optional)"
          />
        </label>

        <button type="submit">Add Institution</button>
      </form>

      {message && (
        <p className="form-message" role="status">
          {message}
        </p>
      )}

      <div className="table-wrapper">
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Type</th>
              <th>Location</th>
              <th>Email</th>
            </tr>
          </thead>

          <tbody>
            {institutions.map((institution) => (
              <tr key={institution.id}>
                <td>{institution.name}</td>
                <td>{institution.institution_type}</td>
                <td>{institution.location || "—"}</td>
                <td>{institution.email || "—"}</td>
              </tr>
            ))}

            {!loading && institutions.length === 0 && (
              <tr>
                <td colSpan="4">No institutions found.</td>
              </tr>
            )}

            {loading && (
              <tr>
                <td colSpan="4">Loading institutions...</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default Institutions;
