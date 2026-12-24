import { useEffect, useState } from "react";

import Courses from "./pages/Courses";
import Lecturers from "./pages/Lecturers";
import Venues from "./pages/Venues";
import StudentGroups from "./pages/StudentGroups";
import Institutions from "./pages/Institutions";
import Timetable from "./pages/Timetable";
import Dashboard from "./pages/Dashboard";
import Auth from "./pages/Auth";
import SetupWizard from "./pages/SetupWizard";
import ImportExport from "./pages/ImportExport";
import AcademicCalendar from "./pages/AcademicCalendar";
import { API, authFetch } from "./api";

import "./App.css";

function App() {
  const [institutions, setInstitutions] = useState([]);
  const [menuOpen, setMenuOpen] = useState(false);
  const [authToken, setAuthToken] = useState(() =>
    localStorage.getItem("smart-timetable-auth-token"),
  );
  const [currentUser, setCurrentUser] = useState(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [institutionRefreshKey, setInstitutionRefreshKey] = useState(0);

  const [institutionId, setInstitutionId] = useState(() => {
    return localStorage.getItem("smart-timetable-institution") || "";
  });

  const [institutionStatus, setInstitutionStatus] = useState(
    "Loading institutions...",
  );

  const [page, setPage] = useState(() => {
    return localStorage.getItem("smart-timetable-page") || "dashboard";
  });

  useEffect(() => {
    localStorage.setItem("smart-timetable-page", page);
  }, [page]);

  useEffect(() => {
    let ignore = false;

    async function verifySession() {
      if (!authToken) {
        setAuthChecked(true);
        return;
      }

      try {
        const response = await authFetch(`${API}/auth/me`);
        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.error || "Session expired.");
        }

        if (!ignore) {
          setCurrentUser(data.user);
        }
      } catch {
        localStorage.removeItem("smart-timetable-auth-token");
        if (!ignore) {
          setAuthToken(null);
          setCurrentUser(null);
        }
      } finally {
        if (!ignore) {
          setAuthChecked(true);
        }
      }
    }

    verifySession();

    return () => {
      ignore = true;
    };
  }, [authToken, institutionRefreshKey]);

  useEffect(() => {
    let ignore = false;

    async function fetchInstitutions() {
      if (!authToken) return;

      try {
        const response = await authFetch(`${API}/institutions`);

        if (!response.ok) {
          throw new Error("Could not load institutions.");
        }

        const data = await response.json();

        if (ignore) return;

        setInstitutions(data);

        const savedId = localStorage.getItem("smart-timetable-institution");

        const accessibleInstitutions = data.filter(
          (institution) => institution.role && !institution.claimable,
        );
        const savedInstitutionExists = accessibleInstitutions.some(
          (institution) => String(institution.id) === savedId,
        );

        if (savedInstitutionExists) {
          setInstitutionId(savedId);
        } else if (accessibleInstitutions.length > 0) {
          setInstitutionId(String(accessibleInstitutions[0].id));
        } else {
          setInstitutionId("");
        }

        setInstitutionStatus(
          accessibleInstitutions.length > 0
            ? "Institutions loaded"
            : "No accessible institutions. Claim one in Institutions.",
        );
      } catch {
        if (!ignore) {
          setInstitutionStatus("Could not load institutions");
        }
      }
    }

    fetchInstitutions();

    return () => {
      ignore = true;
    };
  }, [authToken, institutionRefreshKey]);

  useEffect(() => {
    if (institutionId) {
      localStorage.setItem("smart-timetable-institution", institutionId);
    } else {
      localStorage.removeItem("smart-timetable-institution");
    }
  }, [institutionId]);

  const accessibleInstitutions = institutions.filter(
    (institution) => institution.role && !institution.claimable,
  );

  const selectedInstitution = accessibleInstitutions.find(
    (institution) => String(institution.id) === institutionId,
  );

  function selectPage(nextPage) {
    setPage(nextPage);
    setMenuOpen(false);
  }

  function handleAuthenticated(token, user) {
    localStorage.setItem("smart-timetable-auth-token", token);
    setAuthToken(token);
    setCurrentUser(user);
    setAuthChecked(true);
  }

  function handleLogout() {
    localStorage.removeItem("smart-timetable-auth-token");
    setAuthToken(null);
    setCurrentUser(null);
    setInstitutions([]);
    setInstitutionId("");
  }

  function handleWizardComplete(newInstitutionId) {
    setInstitutionId(String(newInstitutionId));
    setInstitutionRefreshKey((key) => key + 1);
    setPage("timetable");
  }

  if (!authChecked) {
    return (
      <main className="auth-loading">
        <div className="auth-loader" />
        <p>Loading your workspace...</p>
      </main>
    );
  }

  if (!currentUser) {
    return <Auth onAuthenticated={handleAuthenticated} />;
  }

  return (
    <div className="app">
      <aside className={`sidebar ${menuOpen ? "sidebar-open" : ""}`}>
        <h2>
          Smart<span>Time</span>
        </h2>

        <p className="menu-label">MAIN MENU</p>

        <nav>
          <a
            href="#calendar"
            className={page === "calendar" ? "active" : ""}
            onClick={(event) => {
              event.preventDefault();
              selectPage("calendar");
            }}
          >
            Academic Calendar
          </a>

          <a
            href="#import-export"
            className={page === "import-export" ? "active" : ""}
            onClick={(event) => {
              event.preventDefault();
              selectPage("import-export");
            }}
          >
            Import / Export
          </a>

          <a
            href="#setup"
            className={page === "setup" ? "active" : ""}
            onClick={(event) => {
              event.preventDefault();
              selectPage("setup");
            }}
          >
            Setup Wizard
          </a>

          <a
            href="#dashboard"
            className={page === "dashboard" ? "active" : ""}
            onClick={(event) => {
              event.preventDefault();
              selectPage("dashboard");
            }}
          >
            Dashboard
          </a>

          <a
            href="#institutions"
            className={page === "institutions" ? "active" : ""}
            onClick={(event) => {
              event.preventDefault();
              selectPage("institutions");
            }}
          >
            Institutions
          </a>

          <a
            href="#courses"
            className={page === "courses" ? "active" : ""}
            onClick={(event) => {
              event.preventDefault();
              selectPage("courses");
            }}
          >
            Courses
          </a>

          <a
            href="#lecturers"
            className={page === "lecturers" ? "active" : ""}
            onClick={(event) => {
              event.preventDefault();
              selectPage("lecturers");
            }}
          >
            Lecturers
          </a>

          <a
            href="#venues"
            className={page === "venues" ? "active" : ""}
            onClick={(event) => {
              event.preventDefault();
              selectPage("venues");
            }}
          >
            Venues
          </a>

          <a
            href="#student-groups"
            className={page === "student-groups" ? "active" : ""}
            onClick={(event) => {
              event.preventDefault();
              selectPage("student-groups");
            }}
          >
            Student Groups
          </a>

          <a
            href="#timetable"
            className={page === "timetable" ? "active" : ""}
            onClick={(event) => {
              event.preventDefault();
              selectPage("timetable");
            }}
          >
            Timetables
          </a>
        </nav>
      </aside>

      {menuOpen && (
        <button
          type="button"
          className="sidebar-backdrop"
          aria-label="Close navigation"
          onClick={() => setMenuOpen(false)}
        />
      )}

      <main className="main" id={page}>
        <header className="topbar">
          <button
            type="button"
            className="menu-toggle"
            aria-label="Open navigation"
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((open) => !open)}
          >
            <span />
            <span />
            <span />
          </button>

          <div>
            <p className="eyebrow">SMARTTIME MANAGEMENT</p>

            <h1>
              {page === "calendar"
                ? "Academic Calendar"
                : page === "import-export"
                  ? "Import / Export"
                  : page === "setup"
                    ? "Setup Wizard"
                    : page === "dashboard"
                      ? "Dashboard"
                      : page === "institutions"
                        ? "Institutions"
                        : page === "courses"
                          ? "Courses"
                          : page === "lecturers"
                            ? "Lecturers"
                            : page === "venues"
                              ? "Venues"
                              : page === "student-groups"
                                ? "Student Groups"
                                : "Timetables"}
            </h1>

            <p>
              {selectedInstitution
                ? selectedInstitution.name
                : "Select an institution to continue."}
            </p>
          </div>

          <div className="auth-user-actions">
            <div className="avatar">
              {currentUser.name?.charAt(0)?.toUpperCase() || "A"}
            </div>
            <button type="button" onClick={handleLogout}>
              Sign out
            </button>
          </div>
        </header>

        <section className="panel institution-selector no-print">
          <label htmlFor="institution-select">
            <strong>Current Institution</strong>
          </label>

          <select
            id="institution-select"
            value={institutionId}
            onChange={(event) => setInstitutionId(event.target.value)}
            disabled={accessibleInstitutions.length === 0}
          >
            {accessibleInstitutions.length === 0 && (
              <option value="">No accessible institutions</option>
            )}

            {accessibleInstitutions.map((institution) => (
              <option key={institution.id} value={String(institution.id)}>
                {institution.name} (
                {institution.institution_type === "school"
                  ? "Secondary School"
                  : "University"}
                )
              </option>
            ))}
          </select>

          <p className="muted">{institutionStatus}</p>
        </section>

        {page === "calendar" ? (
          <AcademicCalendar institutionId={institutionId} />
        ) : page === "import-export" ? (
          <ImportExport institutionId={institutionId} />
        ) : page === "setup" ? (
          <SetupWizard onComplete={handleWizardComplete} />
        ) : page === "institutions" ? (
          <Institutions
            onInstitutionsChanged={() =>
              setInstitutionRefreshKey((key) => key + 1)
            }
          />
        ) : page === "courses" ? (
          <Courses key={institutionId} institutionId={institutionId} />
        ) : page === "lecturers" ? (
          <Lecturers key={institutionId} institutionId={institutionId} />
        ) : page === "venues" ? (
          <Venues key={institutionId} institutionId={institutionId} />
        ) : page === "student-groups" ? (
          <StudentGroups
            key={institutionId}
            institutionId={institutionId}
            selectedInstitutionType={
              institutions.find(
                (institution) =>
                  String(institution.id) === String(institutionId),
              )?.institution_type
            }
          />
        ) : page === "timetable" ? (
          <Timetable
            key={institutionId}
            institutionId={institutionId}
            institutionName={
              institutions.find(
                (institution) =>
                  String(institution.id) === String(institutionId),
              )?.name || "Institution"
            }
          />
        ) : (
          <Dashboard key={institutionId} institutionId={institutionId} />
        )}
      </main>
    </div>
  );
}

export default App;
