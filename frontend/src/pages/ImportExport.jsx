import { useState } from "react";

import { API, authFetch } from "../api";

export default function ImportExport({ institutionId }) {
  const [resourceType, setResourceType] = useState("courses");
  const [format, setFormat] = useState("csv");
  const [file, setFile] = useState(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [importing, setImporting] = useState(false);

  async function importFile(event) {
    event.preventDefault();

    if (!institutionId || !file) {
      setError("Select an institution and a file.");
      return;
    }

    setImporting(true);
    setError("");
    setMessage("");

    try {
      const formData = new FormData();
      formData.append("institution_id", institutionId);
      formData.append("resource_type", resourceType);
      formData.append("file", file);

      const response = await authFetch(`${API}/import-export/import`, {
        method: "POST",
        body: formData,
      });
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Could not import the file.");
      }

      setMessage(
        `${data.message}${data.errors?.length ? ` ${data.errors.length} row(s) had errors.` : ""}`,
      );
    } catch (err) {
      setError(err.message || "Could not import the file.");
    } finally {
      setImporting(false);
    }
  }

  async function exportFile() {
    if (!institutionId) {
      setError("Select an institution before exporting.");
      return;
    }

    setError("");
    setMessage("");

    try {
      const response = await authFetch(
        `${API}/import-export/export?institution_id=${institutionId}&resource_type=${resourceType}&format=${format}`,
      );

      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.error || "Could not export the file.");
      }

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `${resourceType}.${format}`;
      link.click();
      URL.revokeObjectURL(url);
      setMessage("Export downloaded successfully.");
    } catch (err) {
      setError(err.message || "Could not export the file.");
    }
  }

  return (
    <section className="panel import-export-page">
      <div className="section-heading">
        <div>
          <h2>Import / Export</h2>
          <p>Move academic resources between SmartTime and CSV/XLSX files.</p>
        </div>
      </div>

      <div className="import-export-grid">
        <form onSubmit={importFile}>
          <h3>Import data</h3>
          <label>
            Resource type
            <select
              value={resourceType}
              onChange={(event) => setResourceType(event.target.value)}
            >
              <option value="courses">Courses</option>
              <option value="lecturers">Lecturers</option>
              <option value="venues">Venues</option>
              <option value="student_groups">Student groups</option>
            </select>
          </label>
          <label>
            CSV or XLSX file
            <input
              type="file"
              accept=".csv,.xlsx"
              onChange={(event) => setFile(event.target.files?.[0] || null)}
              required
            />
          </label>
          <button type="submit" disabled={importing}>
            {importing ? "Importing..." : "Import file"}
          </button>
        </form>

        <div className="export-card">
          <h3>Export data</h3>
          <label>
            Resource type
            <select
              value={resourceType}
              onChange={(event) => setResourceType(event.target.value)}
            >
              <option value="courses">Courses</option>
              <option value="lecturers">Lecturers</option>
              <option value="venues">Venues</option>
              <option value="student_groups">Student groups</option>
              <option value="timetable">Timetable</option>
            </select>
          </label>
          <label>
            File format
            <select
              value={format}
              onChange={(event) => setFormat(event.target.value)}
            >
              <option value="csv">CSV</option>
              <option value="xlsx">Excel (.xlsx)</option>
            </select>
          </label>
          <button type="button" onClick={exportFile}>
            Download export
          </button>
        </div>
      </div>

      {message && <p role="status">{message}</p>}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
