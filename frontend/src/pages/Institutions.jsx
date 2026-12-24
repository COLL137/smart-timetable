import { useEffect, useState } from "react";

import { API, authFetch } from "../api";

function Institutions({ onInstitutionsChanged }) {
  const [institutions, setInstitutions] = useState([]);
  const [name, setName] = useState("");
  const [institutionType, setInstitutionType] = useState("university");
  const [location, setLocation] = useState("");
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [managedInstitutionId, setManagedInstitutionId] = useState(null);
  const [members, setMembers] = useState([]);
  const [memberEmail, setMemberEmail] = useState("");
  const [memberRole, setMemberRole] = useState("scheduler");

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
        onInstitutionsChanged?.();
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

  async function claimInstitution(institutionId) {
    setMessage("");

    try {
      const response = await authFetch(
        `${API}/institutions/${institutionId}/claim`,
        { method: "POST" },
      );
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Could not claim institution.");
      }

      await loadInstitutions();
      onInstitutionsChanged?.();
      setMessage(data.message || "Institution claimed successfully.");
    } catch (err) {
      setMessage(err.message || "Could not claim institution.");
    }
  }

  async function loadMembers(institutionId) {
    const response = await authFetch(
      `${API}/institutions/${institutionId}/members`,
    );
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.error || "Could not load members.");
    }

    setMembers(data);
  }

  async function manageMembers(institutionId) {
    setManagedInstitutionId(institutionId);
    setMessage("");

    try {
      await loadMembers(institutionId);
    } catch (err) {
      setMessage(err.message || "Could not load members.");
    }
  }

  async function addMember(event) {
    event.preventDefault();

    if (!managedInstitutionId) return;

    try {
      const response = await authFetch(
        `${API}/institutions/${managedInstitutionId}/members`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: memberEmail.trim(),
            role: memberRole,
          }),
        },
      );
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Could not add member.");
      }

      setMemberEmail("");
      setMessage(data.message);
      await loadMembers(managedInstitutionId);
    } catch (err) {
      setMessage(err.message || "Could not add member.");
    }
  }

  async function updateMemberRole(userId, role) {
    try {
      const response = await authFetch(
        `${API}/institutions/${managedInstitutionId}/members/${userId}`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ role }),
        },
      );
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Could not update role.");
      }

      setMessage(data.message);
      await loadMembers(managedInstitutionId);
    } catch (err) {
      setMessage(err.message || "Could not update role.");
    }
  }

  async function removeMember(userId) {
    if (!window.confirm("Remove this member from the institution?")) return;

    try {
      const response = await authFetch(
        `${API}/institutions/${managedInstitutionId}/members/${userId}`,
        { method: "DELETE" },
      );
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Could not remove member.");
      }

      setMessage(data.message);
      await loadMembers(managedInstitutionId);
    } catch (err) {
      setMessage(err.message || "Could not remove member.");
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
              <th>Access</th>
            </tr>
          </thead>

          <tbody>
            {institutions.map((institution) => (
              <tr key={institution.id}>
                <td>{institution.name}</td>
                <td>{institution.institution_type}</td>
                <td>{institution.location || "—"}</td>
                <td>{institution.email || "—"}</td>
                <td>
                  {institution.claimable ? (
                    <button
                      type="button"
                      onClick={() => claimInstitution(institution.id)}
                    >
                      Claim
                    </button>
                  ) : institution.role === "owner" ||
                    institution.role === "admin" ? (
                    <button
                      type="button"
                      onClick={() => manageMembers(institution.id)}
                    >
                      Manage members
                    </button>
                  ) : (
                    institution.role
                  )}
                </td>
              </tr>
            ))}

            {!loading && institutions.length === 0 && (
              <tr>
                <td colSpan="5">No institutions found.</td>
              </tr>
            )}

            {loading && (
              <tr>
                <td colSpan="5">Loading institutions...</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {managedInstitutionId && (
        <div className="member-management">
          <h3>Institution members</h3>

          <form className="course-form" onSubmit={addMember}>
            <label>
              Account email
              <input
                type="email"
                value={memberEmail}
                onChange={(event) => setMemberEmail(event.target.value)}
                required
              />
            </label>

            <label>
              Role
              <select
                value={memberRole}
                onChange={(event) => setMemberRole(event.target.value)}
              >
                <option value="scheduler">Scheduler</option>
                <option value="admin">Admin</option>
                <option value="viewer">Viewer</option>
              </select>
            </label>

            <button type="submit">Add member</button>
          </form>

          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Email</th>
                  <th>Role</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {members.map((member) => (
                  <tr key={member.id}>
                    <td>{member.name}</td>
                    <td>{member.email}</td>
                    <td>
                      {member.role === "owner" ? (
                        "Owner"
                      ) : (
                        <select
                          value={member.role}
                          onChange={(event) =>
                            updateMemberRole(member.id, event.target.value)
                          }
                        >
                          <option value="admin">Admin</option>
                          <option value="scheduler">Scheduler</option>
                          <option value="viewer">Viewer</option>
                        </select>
                      )}
                    </td>
                    <td>
                      {member.role !== "owner" && (
                        <button
                          type="button"
                          onClick={() => removeMember(member.id)}
                        >
                          Remove
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
}

export default Institutions;
