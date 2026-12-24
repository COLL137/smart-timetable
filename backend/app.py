from flask import Flask, jsonify, request, g, send_file
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from sqlalchemy import event
from pathlib import Path
from datetime import date
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from werkzeug.security import check_password_hash, generate_password_hash
from openpyxl import Workbook, load_workbook
from io import BytesIO, StringIO
import csv
import re
import os

app = Flask(__name__)

cors_origins = [
    origin.strip()
    for origin in os.environ.get("CORS_ORIGINS", "*").split(",")
    if origin.strip()
]
CORS(
    app,
    resources={r"/api/*": {"origins": cors_origins}},
    allow_headers=["Authorization", "Content-Type"],
)

BASE_DIR = Path(__file__).resolve().parent
database_uri = (
    os.environ.get("SMARTTIME_DATABASE_URI")
    or os.environ.get("DATABASE_URL")
    or f"sqlite:///{BASE_DIR / 'smart_timetable.db'}"
)
if database_uri.startswith("postgres://"):
    database_uri = database_uri.replace("postgres://", "postgresql://", 1)
if database_uri.startswith("postgresql://"):
    database_uri = database_uri.replace(
        "postgresql://", "postgresql+psycopg2://", 1
    )

app.config["SQLALCHEMY_DATABASE_URI"] = database_uri
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
migrate = Migrate(app, db)

auth_serializer = URLSafeTimedSerializer(
    os.environ.get("SMARTTIME_AUTH_SECRET")
    or os.environ.get("SECRET_KEY")
    or "smart-timetable-development-secret"
)
AUTH_TOKEN_MAX_AGE = 60 * 60 * 24 * 7

# Enable SQLite foreign-key enforcement only for SQLite connections.
if database_uri.startswith("sqlite"):
    with app.app_context():

        @event.listens_for(db.engine, "connect")
        def enable_sqlite_foreign_keys(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()


# =========================
# DATABASE MODELS
# =========================


class Institution(db.Model):
    __tablename__ = "institution"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("app_user.id"), nullable=True)
    name = db.Column(db.String(150), nullable=False)
    institution_type = db.Column(db.String(20), nullable=False)
    location = db.Column(db.String(150))
    email = db.Column(db.String(120), unique=True)
    created_at = db.Column(
        db.DateTime,
        server_default=db.func.current_timestamp(),
        nullable=False,
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True)


class InstitutionSetting(db.Model):
    __tablename__ = "institution_setting"

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(
        db.Integer,
        db.ForeignKey("institution.id"),
        nullable=False,
        unique=True,
    )
    timezone = db.Column(db.String(60), nullable=False, default="Africa/Lagos")
    school_days = db.Column(db.JSON, nullable=False, default=list)
    day_start = db.Column(db.String(5), nullable=False, default="08:00")
    day_end = db.Column(db.String(5), nullable=False, default="18:00")
    period_minutes = db.Column(db.Integer, nullable=False, default=60)
    break_rules = db.Column(db.JSON, nullable=False, default=list)
    scheduling_rules = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(
        db.DateTime,
        server_default=db.func.current_timestamp(),
        nullable=False,
    )
    updated_at = db.Column(
        db.DateTime,
        server_default=db.func.current_timestamp(),
        onupdate=db.func.current_timestamp(),
        nullable=False,
    )


class AcademicCalendar(db.Model):
    __tablename__ = "academic_calendar"

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(
        db.Integer,
        db.ForeignKey("institution.id"),
        nullable=False,
        unique=True,
    )
    semester_name = db.Column(db.String(120), nullable=False, default="Semester")
    semester_start = db.Column(db.Date, nullable=True)
    semester_end = db.Column(db.Date, nullable=True)
    working_days = db.Column(db.JSON, nullable=False, default=list)
    holidays = db.Column(db.JSON, nullable=False, default=list)
    exam_periods = db.Column(db.JSON, nullable=False, default=list)
    restrictions = db.Column(db.JSON, nullable=False, default=dict)
    updated_at = db.Column(
        db.DateTime,
        server_default=db.func.current_timestamp(),
        onupdate=db.func.current_timestamp(),
        nullable=False,
    )


class User(db.Model):
    __tablename__ = "app_user"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(
        db.DateTime,
        server_default=db.func.current_timestamp(),
        nullable=False,
    )


class InstitutionMember(db.Model):
    __tablename__ = "institution_member"

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(
        db.Integer, db.ForeignKey("institution.id"), nullable=False
    )
    user_id = db.Column(db.Integer, db.ForeignKey("app_user.id"), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="viewer")
    created_at = db.Column(
        db.DateTime,
        server_default=db.func.current_timestamp(),
        nullable=False,
    )

    __table_args__ = (
        db.UniqueConstraint(
            "institution_id",
            "user_id",
            name="uq_institution_member",
        ),
    )


class Course(db.Model):
    __table_args__ = (
        db.UniqueConstraint(
            "institution_id", "code", name="uq_course_institution_code"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(db.Integer, db.ForeignKey("institution.id"))
    code = db.Column(db.String(20), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    department = db.Column(db.String(100), nullable=False)
    level = db.Column(db.String(20), nullable=False)
    duration = db.Column(db.Integer, nullable=False, default=1)
    lecturer_id = db.Column(db.Integer, db.ForeignKey("lecturer.id"))
    lecturer = db.relationship("Lecturer", backref="courses")


class Lecturer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(db.Integer, db.ForeignKey("institution.id"))
    name = db.Column(db.String(120), nullable=False)
    department = db.Column(db.String(100), nullable=False)


class Venue(db.Model):
    __tablename__ = "classroom"

    __table_args__ = (
        db.UniqueConstraint("institution_id", "name", name="uq_venue_institution_name"),
    )

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(db.Integer, db.ForeignKey("institution.id"))
    name = db.Column(db.String(60), nullable=False)
    capacity = db.Column(db.Integer, nullable=False, default=50)


class StudentGroup(db.Model):
    __tablename__ = "student_group"

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(db.Integer, db.ForeignKey("institution.id"))
    institution_type = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    department = db.Column(db.String(100))
    level = db.Column(db.String(30), nullable=False)
    student_count = db.Column(db.Integer, nullable=False, default=0)


class TimetableEntry(db.Model):
    __tablename__ = "timetable_entry"

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(
        db.Integer, db.ForeignKey("institution.id"), nullable=False
    )
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey("student_group.id"), nullable=False)
    lecturer_id = db.Column(db.Integer, db.ForeignKey("lecturer.id"))
    venue_id = db.Column(db.Integer, db.ForeignKey("classroom.id"), nullable=False)
    day = db.Column(db.String(15), nullable=False)
    start_time = db.Column(db.String(5), nullable=False)
    end_time = db.Column(db.String(5), nullable=False)


class TimetableVersion(db.Model):
    __tablename__ = "timetable_version"

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(
        db.Integer,
        db.ForeignKey("institution.id"),
        nullable=False,
    )
    name = db.Column(db.String(120), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="draft")
    source = db.Column(db.String(20), nullable=False, default="manual")
    created_by = db.Column(db.Integer, db.ForeignKey("app_user.id"), nullable=True)
    created_at = db.Column(
        db.DateTime,
        server_default=db.func.current_timestamp(),
        nullable=False,
    )
    published_at = db.Column(db.DateTime, nullable=True)
    notes = db.Column(db.String(500), nullable=True)


class TimetableVersionEntry(db.Model):
    __tablename__ = "timetable_version_entry"

    id = db.Column(db.Integer, primary_key=True)
    version_id = db.Column(
        db.Integer,
        db.ForeignKey("timetable_version.id"),
        nullable=False,
    )
    institution_id = db.Column(
        db.Integer,
        db.ForeignKey("institution.id"),
        nullable=False,
    )
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    group_id = db.Column(
        db.Integer,
        db.ForeignKey("student_group.id"),
        nullable=False,
    )
    lecturer_id = db.Column(db.Integer, db.ForeignKey("lecturer.id"), nullable=True)
    venue_id = db.Column(db.Integer, db.ForeignKey("classroom.id"), nullable=True)
    day = db.Column(db.String(15), nullable=False)
    start_time = db.Column(db.String(5), nullable=False)
    end_time = db.Column(db.String(5), nullable=False)


# =========================
# HELPER FUNCTIONS
# =========================


def normalize_text(value):
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def normalize_level(value):
    text = normalize_text(value)
    return re.sub(r"\s*level$", "", text)


def valid_time(value):
    return (
        isinstance(value, str)
        and len(value) == 5
        and value[2] == ":"
        and value[:2].isdigit()
        and value[3:].isdigit()
        and 0 <= int(value[:2]) <= 23
        and 0 <= int(value[3:]) <= 59
    )


def time_to_minutes(value):
    return int(value[:2]) * 60 + int(value[3:])


def format_minutes(value):
    return f"{value // 60:02d}:{value % 60:02d}"


def times_overlap(start_a, end_a, start_b, end_b):
    return start_a < end_b and start_b < end_a


def get_institution_id():
    raw_id = request.args.get("institution_id")

    if not raw_id:
        return None

    try:
        return int(raw_id)
    except (ValueError, TypeError):
        return -1


def create_auth_token(user):
    return auth_serializer.dumps({"user_id": user.id})


def get_bearer_token():
    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")

    if scheme.lower() != "bearer" or not token:
        return None

    return token


def get_request_institution_id():
    raw_id = request.args.get("institution_id")

    if raw_id is None:
        data = request.get_json(silent=True) or {}
        raw_id = data.get("institution_id")

    if raw_id is None:
        raw_id = request.form.get("institution_id")

    if raw_id in ("", None):
        return None

    try:
        return int(raw_id)
    except (ValueError, TypeError):
        return -1


def get_institution_role(institution_id, user=None):
    user = user or g.current_user
    institution = db.session.get(Institution, institution_id)

    if institution is None:
        return None

    if institution.owner_id == user.id:
        return "owner"

    member = InstitutionMember.query.filter_by(
        institution_id=institution_id,
        user_id=user.id,
    ).first()

    return member.role if member else None


def require_institution_access(institution_id, write=False):
    role = get_institution_role(institution_id)

    if role is None:
        return (
            jsonify({"error": "You do not have access to this institution."}),
            403,
        )

    if write and role == "viewer":
        return (
            jsonify({"error": "Your role does not allow changes to this institution."}),
            403,
        )

    g.institution_role = role
    return None


def require_admin_role(institution_id):
    role = get_institution_role(institution_id)

    if role not in ("owner", "admin"):
        return (
            jsonify({"error": "Only institution owners and admins can manage members."}),
            403,
        )

    g.institution_role = role
    return None


@app.before_request
def authenticate_api_request():
    public_paths = {
        "/api/health",
        "/api/auth/register",
        "/api/auth/login",
    }

    if request.method == "OPTIONS" or request.path not in public_paths and (
        not request.path.startswith("/api/")
    ):
        return None

    if request.path in public_paths:
        return None

    token = get_bearer_token()

    if token is None:
        return jsonify({"error": "Authentication is required."}), 401

    try:
        payload = auth_serializer.loads(token, max_age=AUTH_TOKEN_MAX_AGE)
        user = db.session.get(User, payload.get("user_id"))
    except (BadSignature, SignatureExpired, TypeError, ValueError):
        return jsonify({"error": "Your session is invalid or has expired."}), 401

    if user is None:
        return jsonify({"error": "Your account could not be found."}), 401

    g.current_user = user

    if request.path == "/api/auth/me":
        return None

    if request.path in (
        "/api/institutions",
        "/api/institutions/",
    ) and request.method in ("GET", "POST"):
        return None

    institution_id = get_request_institution_id()

    if institution_id is not None:
        if institution_id < 1:
            return jsonify({"error": "A valid institution_id is required."}), 400

        access_error = require_institution_access(
            institution_id,
            write=request.method in ("POST", "PUT", "PATCH", "DELETE"),
        )

        if access_error:
            return access_error

    return None


def serialize_user(user):
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
    }


@app.post("/api/auth/register")
def register_user():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name") or "").strip()
    email = normalize_text(data.get("email"))
    password = data.get("password")

    if len(name) < 2:
        return jsonify({"error": "A name with at least 2 characters is required."}), 400

    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        return jsonify({"error": "Enter a valid email address."}), 400

    if not isinstance(password, str) or len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters."}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists."}), 409

    user = User(
        name=name,
        email=email,
        password_hash=generate_password_hash(password),
    )

    try:
        db.session.add(user)
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("User registration failed")
        return jsonify({"error": "Could not create your account."}), 500

    return (
        jsonify(
            {
                "message": "Account created successfully.",
                "token": create_auth_token(user),
                "user": serialize_user(user),
            }
        ),
        201,
    )


@app.post("/api/auth/login")
def login_user():
    data = request.get_json(silent=True) or {}
    email = normalize_text(data.get("email"))
    password = data.get("password")

    if not isinstance(password, str):
        return jsonify({"error": "Email and password are required."}), 400

    user = User.query.filter_by(email=email).first()

    if user is None or not check_password_hash(user.password_hash, password):
        return jsonify({"error": "Invalid email or password."}), 401

    return jsonify(
        {
            "message": "Login successful.",
            "token": create_auth_token(user),
            "user": serialize_user(user),
        }
    )


@app.get("/api/auth/me")
def get_authenticated_user():
    return jsonify({"user": serialize_user(g.current_user)})


# =========================
# HEALTH AND DASHBOARD
# =========================


@app.get("/api/health")
def health_check():
    return jsonify(
        {
            "status": "success",
            "message": "Smart Timetable API is running",
        }
    )


@app.get("/api/stats")
def get_stats():
    institution_id = get_institution_id()

    if institution_id is None or institution_id < 1:
        return jsonify({"error": "A valid institution_id is required."}), 400

    courses = Course.query.filter_by(institution_id=institution_id).count()

    lecturers = Lecturer.query.filter_by(institution_id=institution_id).count()

    venues = Venue.query.filter_by(institution_id=institution_id).count()

    timetables = TimetableEntry.query.filter_by(institution_id=institution_id).count()

    return jsonify(
        {
            "courses": courses,
            "lecturers": lecturers,
            "venues": venues,
            "timetables": timetables,
        }
    )


@app.get("/api/dashboard/analytics")
def get_dashboard_analytics():
    institution_id = get_institution_id()

    if institution_id is None or institution_id < 1:
        return jsonify({"error": "A valid institution_id is required."}), 400

    institution = db.session.get(Institution, institution_id)

    if institution is None:
        return jsonify({"error": "Institution not found."}), 404

    courses = Course.query.filter_by(institution_id=institution_id).all()
    groups = StudentGroup.query.filter_by(institution_id=institution_id).all()
    venues = Venue.query.filter_by(institution_id=institution_id).all()
    lecturers = Lecturer.query.filter_by(institution_id=institution_id).all()
    entries = TimetableEntry.query.filter_by(
        institution_id=institution_id
    ).all()
    versions = (
        TimetableVersion.query.filter_by(institution_id=institution_id)
        .order_by(TimetableVersion.created_at.desc())
        .limit(5)
        .all()
    )

    required_assignments = 0

    for group in groups:
        if group.institution_type != institution.institution_type:
            continue

        for course in courses:
            if normalize_level(course.level) != normalize_level(group.level):
                continue

            if (
                institution.institution_type == "university"
                and normalize_text(course.department)
                != normalize_text(group.department)
            ):
                continue

            required_assignments += 1

    scheduled_assignments = {
        (entry.course_id, entry.group_id) for entry in entries
    }
    completion_percent = (
        round(len(scheduled_assignments) / required_assignments * 100, 1)
        if required_assignments
        else 0
    )

    day_load = {
        day: sum(1 for entry in entries if entry.day == day)
        for day in (
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
        )
    }
    venue_load = {
        venue.name: sum(1 for entry in entries if entry.venue_id == venue.id)
        for venue in venues
    }
    lecturer_load = {
        lecturer.name: sum(
            1 for entry in entries if entry.lecturer_id == lecturer.id
        )
        for lecturer in lecturers
    }

    day_values = list(day_load.values())
    balanced = (
        max(day_values, default=0) - min(day_values, default=0) <= 1
    )

    return jsonify(
        {
            "summary": {
                "courses": len(courses),
                "groups": len(groups),
                "venues": len(venues),
                "lecturers": len(lecturers),
                "entries": len(entries),
                "required_assignments": required_assignments,
                "scheduled_assignments": len(scheduled_assignments),
                "completion_percent": completion_percent,
            },
            "day_load": day_load,
            "venue_load": venue_load,
            "lecturer_load": lecturer_load,
            "balanced": balanced,
            "recent_versions": [
                serialize_timetable_version(version) for version in versions
            ],
        }
    )


# =========================
# COURSES
# =========================


@app.get("/api/courses")
def get_courses():
    institution_id = get_institution_id()

    if institution_id is None or institution_id < 1:
        return jsonify({"error": "A valid institution_id is required."}), 400

    query = Course.query.filter_by(institution_id=institution_id)

    return jsonify(
        [
            {
                "id": c.id,
                "institution_id": c.institution_id,
                "code": c.code,
                "title": c.title,
                "department": c.department,
                "level": c.level,
                "duration": c.duration,
                "lecturer_id": c.lecturer_id,
                "lecturer_name": c.lecturer.name if c.lecturer else None,
            }
            for c in query.order_by(Course.code).all()
        ]
    )


@app.post("/api/courses")
def add_course():
    data = request.get_json(silent=True) or {}

    for field in ("code", "title", "department", "level"):
        if not str(data.get(field, "")).strip():
            return jsonify({"error": f"{field.capitalize()} is required."}), 400

    duration = data.get("duration", 1)

    if (
        isinstance(duration, bool)
        or not isinstance(duration, int)
        or not 1 <= duration <= 4
    ):
        return jsonify({"error": "Duration must be an integer from 1 to 4."}), 400

    code = data["code"].strip().upper()
    institution_id = data.get("institution_id")

    if institution_id in ("", None):
        return jsonify({"error": "Institution ID is required."}), 400

    try:
        institution_id = int(institution_id)
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid institution ID."}), 400

    institution = db.session.get(Institution, institution_id)

    if institution is None or not institution.is_active:
        return jsonify({"error": "Institution not found or inactive."}), 400

    if Course.query.filter_by(code=code, institution_id=institution_id).first():
        return (
            jsonify({"error": "That course code already exists in this institution."}),
            409,
        )

    lecturer_id = data.get("lecturer_id")

    if lecturer_id in ("", None):
        lecturer_id = None
    else:
        try:
            lecturer_id = int(lecturer_id)
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid lecturer ID."}), 400

        lecturer = db.session.get(Lecturer, lecturer_id)

        if lecturer is None or lecturer.institution_id != institution_id:
            return (
                jsonify({"error": "Lecturer must belong to the same institution."}),
                400,
            )

    course = Course(
        institution_id=institution_id,
        code=code,
        title=data["title"].strip(),
        department=data["department"].strip(),
        level=data["level"].strip(),
        duration=duration,
        lecturer_id=lecturer_id,
    )

    try:
        db.session.add(course)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not save course."}), 500

    return jsonify({"message": "Course added successfully.", "id": course.id}), 201


@app.put("/api/courses/<int:course_id>")
def update_course(course_id):
    data = request.get_json(silent=True) or {}

    try:
        institution_id = int(data.get("institution_id"))
    except (ValueError, TypeError):
        return jsonify({"error": "A valid institution_id is required."}), 400

    if institution_id < 1:
        return jsonify({"error": "A valid institution_id is required."}), 400

    course = Course.query.filter_by(id=course_id, institution_id=institution_id).first()

    if course is None:
        return jsonify({"error": "Course not found in this institution."}), 404

    for field in ("code", "title", "department", "level"):
        if not str(data.get(field, "")).strip():
            return jsonify({"error": f"{field.capitalize()} is required."}), 400

    duration = data.get("duration", course.duration)

    if (
        isinstance(duration, bool)
        or not isinstance(duration, int)
        or not 1 <= duration <= 4
    ):
        return jsonify({"error": "Duration must be an integer from 1 to 4."}), 400

    supplied_id = data.get("institution_id")

    if supplied_id not in ("", None):
        try:
            if int(supplied_id) != course.institution_id:
                return (
                    jsonify({"error": "Cannot move course to another institution."}),
                    403,
                )
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid institution ID."}), 400

    code = data["code"].strip().upper()

    existing = Course.query.filter(
        Course.code == code,
        Course.institution_id == institution_id,
        Course.id != course.id,
    ).first()

    if existing:
        return jsonify({"error": "That course code already exists."}), 409

    lecturer_id = data.get("lecturer_id")

    if lecturer_id in ("", None):
        lecturer_id = None
    else:
        try:
            lecturer_id = int(lecturer_id)
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid lecturer ID."}), 400

        lecturer = db.session.get(Lecturer, lecturer_id)

        if lecturer is None or lecturer.institution_id != course.institution_id:
            return (
                jsonify({"error": "Lecturer must belong to the same institution."}),
                400,
            )

    # Prevent changes that could invalidate existing timetable entries.
    existing_timetable_entry = TimetableEntry.query.filter_by(
        course_id=course.id,
        institution_id=course.institution_id,
    ).first()

    if existing_timetable_entry and (
        duration != course.duration
        or normalize_text(data["department"]) != normalize_text(course.department)
        or normalize_level(data["level"]) != normalize_level(course.level)
        or lecturer_id != course.lecturer_id
    ):
        return (
            jsonify(
                {
                    "error": "This course already has timetable entries. Update or remove its timetable entries before changing its duration, level, department, or lecturer."
                }
            ),
            409,
        )

    course.code = code
    course.title = data["title"].strip()
    course.department = data["department"].strip()
    course.level = data["level"].strip()
    course.duration = duration
    course.lecturer_id = lecturer_id

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not update course."}), 500

    return jsonify({"message": "Course updated successfully.", "id": course.id})


@app.delete("/api/courses/<int:course_id>")
def delete_course(course_id):
    institution_id = get_institution_id()

    if institution_id in (None, -1):
        return jsonify({"error": "A valid institution_id is required."}), 400

    course = Course.query.filter_by(id=course_id, institution_id=institution_id).first()

    if course is None:
        return jsonify({"error": "Course not found."}), 404

    if TimetableEntry.query.filter_by(course_id=course_id).first():
        return (
            jsonify(
                {
                    "error": "Remove or regenerate the timetable before deleting this course."
                }
            ),
            409,
        )

    db.session.delete(course)
    db.session.commit()

    return jsonify({"message": "Course deleted successfully."})


# =========================
# LECTURERS
# =========================


@app.get("/api/lecturers")
def get_lecturers():
    institution_id = get_institution_id()

    if institution_id is None or institution_id < 1:
        return jsonify({"error": "A valid institution_id is required."}), 400

    query = Lecturer.query.filter_by(institution_id=institution_id)

    return jsonify(
        [
            {
                "id": l.id,
                "institution_id": l.institution_id,
                "name": l.name,
                "department": l.department,
            }
            for l in query.order_by(Lecturer.name).all()
        ]
    )


@app.post("/api/lecturers")
def add_lecturer():
    data = request.get_json(silent=True) or {}

    name = str(data.get("name", "")).strip()
    department = str(data.get("department", "")).strip()
    institution_id = data.get("institution_id")

    if not name or not department:
        return jsonify({"error": "Name and department are required."}), 400

    if institution_id in ("", None):
        return jsonify({"error": "Institution ID is required."}), 400

    try:
        institution_id = int(institution_id)
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid institution ID."}), 400

    institution = db.session.get(Institution, institution_id)

    if institution is None or not institution.is_active:
        return jsonify({"error": "Institution not found or inactive."}), 400

    lecturer = Lecturer(
        institution_id=institution_id,
        name=name,
        department=department,
    )

    db.session.add(lecturer)
    db.session.commit()

    return jsonify({"message": "Lecturer added successfully.", "id": lecturer.id}), 201


@app.put("/api/lecturers/<int:lecturer_id>")
def update_lecturer(lecturer_id):
    data = request.get_json(silent=True) or {}

    try:
        institution_id = int(data.get("institution_id"))
    except (ValueError, TypeError):
        return jsonify({"error": "A valid institution_id is required."}), 400

    if institution_id < 1:
        return jsonify({"error": "A valid institution_id is required."}), 400

    lecturer = Lecturer.query.filter_by(
        id=lecturer_id, institution_id=institution_id
    ).first()

    if lecturer is None:
        return jsonify({"error": "Lecturer not found in this institution."}), 404

    name = str(data.get("name", "")).strip()
    department = str(data.get("department", "")).strip()

    if not name or not department:
        return jsonify({"error": "Name and department are required."}), 400

    supplied_id = data.get("institution_id")

    if supplied_id not in ("", None):
        try:
            if int(supplied_id) != lecturer.institution_id:
                return (
                    jsonify({"error": "Cannot move lecturer to another institution."}),
                    403,
                )
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid institution ID."}), 400

    lecturer.name = name
    lecturer.department = department
    db.session.commit()

    return jsonify({"message": "Lecturer updated successfully.", "id": lecturer.id})


@app.delete("/api/lecturers/<int:lecturer_id>")
def delete_lecturer(lecturer_id):
    institution_id = get_institution_id()

    if institution_id in (None, -1):
        return jsonify({"error": "A valid institution_id is required."}), 400

    lecturer = Lecturer.query.filter_by(
        id=lecturer_id, institution_id=institution_id
    ).first()

    if lecturer is None:
        return jsonify({"error": "Lecturer not found."}), 404

    if Course.query.filter_by(lecturer_id=lecturer_id).first():
        return (
            jsonify(
                {"error": "Reassign this lecturer's courses before deleting them."}
            ),
            409,
        )

    db.session.delete(lecturer)
    db.session.commit()

    return jsonify({"message": "Lecturer deleted successfully."})


# =========================
# VENUES
# =========================


@app.get("/api/venues")
def get_venues():
    institution_id = get_institution_id()

    if institution_id is None or institution_id < 1:
        return jsonify({"error": "A valid institution_id is required."}), 400

    query = Venue.query.filter_by(institution_id=institution_id)

    return jsonify(
        [
            {
                "id": v.id,
                "institution_id": v.institution_id,
                "name": v.name,
                "capacity": v.capacity,
            }
            for v in query.order_by(Venue.name).all()
        ]
    )


@app.post("/api/venues")
def add_venue():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    capacity = data.get("capacity", 50)
    institution_id = data.get("institution_id")

    if not name:
        return jsonify({"error": "Venue name is required."}), 400

    if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity < 1:
        return jsonify({"error": "Capacity must be a positive whole number."}), 400

    if institution_id in ("", None):
        institution_id = None
    else:
        try:
            institution_id = int(institution_id)
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid institution ID."}), 400

        institution = db.session.get(Institution, institution_id)

        if institution is None or not institution.is_active:
            return jsonify({"error": "Institution not found or inactive."}), 400

    if Venue.query.filter_by(name=name, institution_id=institution_id).first():
        return jsonify({"error": "That venue already exists in this institution."}), 409

    venue = Venue(
        institution_id=institution_id,
        name=name,
        capacity=capacity,
    )

    db.session.add(venue)
    db.session.commit()

    return jsonify({"message": "Venue added successfully.", "id": venue.id}), 201


@app.put("/api/venues/<int:venue_id>")
def update_venue(venue_id):
    data = request.get_json(silent=True) or {}

    try:
        institution_id = int(data.get("institution_id"))
    except (ValueError, TypeError):
        return jsonify({"error": "A valid institution_id is required."}), 400

    if institution_id < 1:
        return jsonify({"error": "A valid institution_id is required."}), 400

    venue = Venue.query.filter_by(id=venue_id, institution_id=institution_id).first()

    if venue is None:
        return jsonify({"error": "Venue not found in this institution."}), 404

    name = str(data.get("name", "")).strip()
    capacity = data.get("capacity", venue.capacity)

    if not name:
        return jsonify({"error": "Venue name is required."}), 400

    if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity < 1:
        return jsonify({"error": "Capacity must be a positive whole number."}), 400

    supplied_id = data.get("institution_id")

    if supplied_id not in ("", None):
        try:
            if int(supplied_id) != venue.institution_id:
                return (
                    jsonify({"error": "Cannot move venue to another institution."}),
                    403,
                )
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid institution ID."}), 400

    existing = Venue.query.filter(
        Venue.name == name,
        Venue.institution_id == institution_id,
        Venue.id != venue.id,
    ).first()

    if existing:
        return (
            jsonify({"error": "That venue name already exists in this institution."}),
            409,
        )

    # Prevent reducing venue capacity below existing timetable group sizes.
    existing_entries = TimetableEntry.query.filter_by(
        venue_id=venue.id,
        institution_id=venue.institution_id,
    ).all()

    for entry in existing_entries:
        group = db.session.get(StudentGroup, entry.group_id)

        if group is None:
            return (
                jsonify(
                    {
                        "error": f"Timetable entry {entry.id} references an invalid student group."
                    }
                ),
                409,
            )

        if capacity < group.student_count:
            return (
                jsonify(
                    {
                        "error": (
                            f"New capacity is too small for student group "
                            f"{group.name}, which has {group.student_count} students."
                        )
                    }
                ),
                409,
            )

    venue.name = name
    venue.capacity = capacity
    db.session.commit()

    return jsonify({"message": "Venue updated successfully.", "id": venue.id})


@app.delete("/api/venues/<int:venue_id>")
def delete_venue(venue_id):
    institution_id = get_institution_id()

    if institution_id in (None, -1):
        return jsonify({"error": "A valid institution_id is required."}), 400

    venue = Venue.query.filter_by(id=venue_id, institution_id=institution_id).first()

    if venue is None:
        return jsonify({"error": "Venue not found."}), 404

    if TimetableEntry.query.filter_by(venue_id=venue_id).first():
        return (
            jsonify({"error": "Regenerate the timetable before deleting this venue."}),
            409,
        )

    db.session.delete(venue)
    db.session.commit()

    return jsonify({"message": "Venue deleted successfully."})


# =========================
# STUDENT GROUPS
# =========================


@app.get("/api/student-groups")
def get_student_groups():
    institution_id = get_institution_id()

    if institution_id is None or institution_id < 1:
        return jsonify({"error": "A valid institution_id is required."}), 400

    query = StudentGroup.query.filter_by(institution_id=institution_id)

    return jsonify(
        [
            {
                "id": g.id,
                "institution_id": g.institution_id,
                "institution_type": g.institution_type,
                "name": g.name,
                "department": g.department,
                "level": g.level,
                "student_count": g.student_count,
            }
            for g in query.order_by(StudentGroup.name).all()
        ]
    )


@app.post("/api/student-groups")
def add_student_group():
    data = request.get_json(silent=True) or {}

    institution_type = str(data.get("institution_type", "")).strip().lower()
    name = str(data.get("name", "")).strip()
    department = str(data.get("department", "")).strip()
    level = str(data.get("level", "")).strip()
    student_count = data.get("student_count", 0)
    institution_id = data.get("institution_id")

    if institution_type not in ("university", "school"):
        return jsonify({"error": "Type must be university or school."}), 400

    if not name or not level:
        return jsonify({"error": "Group name and level are required."}), 400

    if institution_type == "university" and not department:
        return jsonify({"error": "Department is required for university groups."}), 400

    if institution_type == "school":
        department = ""

    if (
        isinstance(student_count, bool)
        or not isinstance(student_count, int)
        or student_count < 0
    ):
        return (
            jsonify({"error": "Student count must be a non-negative whole number."}),
            400,
        )

    if institution_id in ("", None):
        return jsonify({"error": "Institution ID is required."}), 400

    try:
        institution_id = int(institution_id)
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid institution ID."}), 400

    institution = db.session.get(Institution, institution_id)

    if institution is None or not institution.is_active:
        return jsonify({"error": "Institution not found or inactive."}), 400

    if institution.institution_type != institution_type:
        return (
            jsonify({"error": "Group type does not match institution type."}),
            400,
        )

    group = StudentGroup(
        institution_id=institution_id,
        institution_type=institution_type,
        name=name,
        department=department or None,
        level=level,
        student_count=student_count,
    )

    db.session.add(group)
    db.session.commit()

    return (
        jsonify({"message": "Student group added successfully.", "id": group.id}),
        201,
    )


@app.put("/api/student-groups/<int:group_id>")
def update_student_group(group_id):
    data = request.get_json(silent=True) or {}

    try:
        institution_id = int(data.get("institution_id"))
    except (ValueError, TypeError):
        return jsonify({"error": "A valid institution_id is required."}), 400

    if institution_id < 1:
        return jsonify({"error": "A valid institution_id is required."}), 400

    group = StudentGroup.query.filter_by(
        id=group_id, institution_id=institution_id
    ).first()

    if group is None:
        return jsonify({"error": "Student group not found in this institution."}), 404

    name = str(data.get("name", "")).strip()
    department = str(data.get("department", "")).strip()
    level = str(data.get("level", "")).strip()
    institution_type = (
        str(data.get("institution_type", group.institution_type)).strip().lower()
    )
    student_count = data.get("student_count", group.student_count)

    if not name or not level:
        return jsonify({"error": "Group name and level are required."}), 400

    if institution_type not in ("university", "school"):
        return jsonify({"error": "Group type must be university or school."}), 400

    if institution_type == "university" and not department:
        return jsonify({"error": "Department is required for university groups."}), 400

    if institution_type == "school":
        department = ""

    if (
        isinstance(student_count, bool)
        or not isinstance(student_count, int)
        or student_count < 0
    ):
        return jsonify({"error": "Student count must be non-negative."}), 400

    supplied_id = data.get("institution_id", group.institution_id)

    if supplied_id in ("", None):
        supplied_id = None
    else:
        try:
            supplied_id = int(supplied_id)
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid institution ID."}), 400

    if supplied_id != group.institution_id:
        return jsonify({"error": "Cannot move group to another institution."}), 403

    institution = (
        db.session.get(Institution, group.institution_id)
        if group.institution_id
        else None
    )

    if institution is None:
        return (
            jsonify({"error": "Institution associated with this group was not found."}),
            409,
        )

    if institution.institution_type != institution_type:
        return jsonify({"error": "Group type does not match institution type."}), 400

    # Prevent changes that could invalidate existing timetable entries.
    existing_entries = TimetableEntry.query.filter_by(
        group_id=group.id,
        institution_id=group.institution_id,
    ).all()

    for entry in existing_entries:
        course = db.session.get(Course, entry.course_id)
        venue = db.session.get(Venue, entry.venue_id)

        if course is None or venue is None:
            return (
                jsonify(
                    {
                        "error": f"Timetable entry {entry.id} references invalid course or venue records."
                    }
                ),
                409,
            )

        if normalize_level(course.level) != normalize_level(level):
            return (
                jsonify(
                    {
                        "error": "Cannot change this group's level because it would invalidate an existing timetable entry."
                    }
                ),
                409,
            )

        if institution.institution_type == "university" and normalize_text(
            course.department
        ) != normalize_text(department):
            return (
                jsonify(
                    {
                        "error": "Cannot change this group's department because it would invalidate an existing timetable entry."
                    }
                ),
                409,
            )

        if venue.capacity < student_count:
            return (
                jsonify(
                    {
                        "error": f"Cannot increase this group's size beyond the capacity of venue {venue.name}."
                    }
                ),
                409,
            )

    group.name = name
    group.department = department or None
    group.level = level
    group.institution_type = institution_type
    group.student_count = student_count

    db.session.commit()

    return jsonify({"message": "Student group updated successfully.", "id": group.id})


@app.delete("/api/student-groups/<int:group_id>")
def delete_student_group(group_id):
    institution_id = get_institution_id()

    if institution_id in (None, -1):
        return jsonify({"error": "A valid institution_id is required."}), 400

    group = StudentGroup.query.filter_by(
        id=group_id, institution_id=institution_id
    ).first()

    if group is None:
        return jsonify({"error": "Student group not found."}), 404

    if TimetableEntry.query.filter_by(group_id=group_id).first():
        return (
            jsonify({"error": "Regenerate the timetable before deleting this group."}),
            409,
        )

    db.session.delete(group)
    db.session.commit()

    return jsonify({"message": "Student group deleted successfully."})


# =========================
# INSTITUTIONS
# =========================


@app.get("/api/institutions")
def get_institutions():
    institutions = Institution.query.order_by(Institution.name).all()
    visible = []

    for institution in institutions:
        role = get_institution_role(institution.id)

        if role:
            visible.append(
                {
                    "id": institution.id,
                    "name": institution.name,
                    "institution_type": institution.institution_type,
                    "location": institution.location,
                    "email": institution.email,
                    "created_at": (
                        institution.created_at.isoformat()
                        if institution.created_at
                        else None
                    ),
                    "is_active": institution.is_active,
                    "role": role,
                    "claimable": False,
                }
            )
        elif institution.owner_id is None:
            visible.append(
                {
                    "id": institution.id,
                    "name": institution.name,
                    "institution_type": institution.institution_type,
                    "location": institution.location,
                    "email": institution.email,
                    "created_at": (
                        institution.created_at.isoformat()
                        if institution.created_at
                        else None
                    ),
                    "is_active": institution.is_active,
                    "role": None,
                    "claimable": True,
                }
            )

    return jsonify(visible)


@app.post("/api/institutions")
def add_institution():
    data = request.get_json(silent=True) or {}

    name = str(data.get("name", "")).strip()
    institution_type = str(data.get("institution_type", "")).strip().lower()
    location = str(data.get("location", "")).strip()
    email = str(data.get("email", "")).strip().lower()

    if not name:
        return jsonify({"error": "Institution name is required."}), 400

    if institution_type not in ("university", "school"):
        return jsonify({"error": "Type must be university or school."}), 400

    if email and Institution.query.filter_by(email=email).first():
        return jsonify({"error": "That email is already registered."}), 409

    institution = Institution(
        owner_id=g.current_user.id,
        name=name,
        institution_type=institution_type,
        location=location or None,
        email=email or None,
    )

    db.session.add(institution)
    db.session.flush()
    db.session.add(
        InstitutionMember(
            institution_id=institution.id,
            user_id=g.current_user.id,
            role="owner",
        )
    )
    db.session.commit()

    return (
        jsonify(
            {
                "message": "Institution registered successfully.",
                "id": institution.id,
            }
        ),
        201,
    )


@app.post("/api/institutions/<int:institution_id>/claim")
def claim_institution(institution_id):
    institution = db.session.get(Institution, institution_id)

    if institution is None:
        return jsonify({"error": "Institution not found."}), 404

    if institution.owner_id is not None:
        return jsonify({"error": "This institution already has an owner."}), 409

    institution.owner_id = g.current_user.id
    db.session.add(
        InstitutionMember(
            institution_id=institution.id,
            user_id=g.current_user.id,
            role="owner",
        )
    )
    db.session.commit()

    return jsonify({"message": "Institution claimed successfully."})


DEFAULT_SCHEDULING_RULES = {
    "max_lectures_per_day": 4,
    "avoid_consecutive": False,
    "prefer_even_distribution": True,
    "lecturer_unavailable": {},
    "venue_unavailable": {},
}


def default_institution_settings():
    return {
        "timezone": "Africa/Lagos",
        "school_days": [
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
        ],
        "day_start": "08:00",
        "day_end": "18:00",
        "period_minutes": 60,
        "break_rules": [],
        "scheduling_rules": DEFAULT_SCHEDULING_RULES.copy(),
    }


def serialize_institution_settings(setting):
    defaults = default_institution_settings()

    if setting is None:
        return defaults

    return {
        "timezone": setting.timezone,
        "school_days": setting.school_days or defaults["school_days"],
        "day_start": setting.day_start,
        "day_end": setting.day_end,
        "period_minutes": setting.period_minutes,
        "break_rules": setting.break_rules or [],
        "scheduling_rules": {
            **defaults["scheduling_rules"],
            **(setting.scheduling_rules or {}),
        },
    }


def serialize_academic_calendar(calendar):
    if calendar is None:
        return {
            "semester_name": "Semester",
            "semester_start": None,
            "semester_end": None,
            "working_days": [],
            "holidays": [],
            "exam_periods": [],
            "restrictions": {},
        }

    return {
        "semester_name": calendar.semester_name,
        "semester_start": (
            calendar.semester_start.isoformat()
            if calendar.semester_start
            else None
        ),
        "semester_end": (
            calendar.semester_end.isoformat()
            if calendar.semester_end
            else None
        ),
        "working_days": calendar.working_days or [],
        "holidays": calendar.holidays or [],
        "exam_periods": calendar.exam_periods or [],
        "restrictions": calendar.restrictions or {},
    }


@app.get("/api/institutions/<int:institution_id>/settings")
def get_institution_settings(institution_id):
    access_error = require_institution_access(institution_id)

    if access_error:
        return access_error

    setting = InstitutionSetting.query.filter_by(
        institution_id=institution_id
    ).first()

    return jsonify(serialize_institution_settings(setting))


@app.put("/api/institutions/<int:institution_id>/settings")
def update_institution_settings(institution_id):
    access_error = require_institution_access(institution_id, write=True)

    if access_error:
        return access_error

    data = request.get_json(silent=True) or {}
    defaults = default_institution_settings()
    timezone = str(data.get("timezone") or defaults["timezone"]).strip()
    school_days = data.get("school_days", defaults["school_days"])
    day_start = str(data.get("day_start") or defaults["day_start"]).strip()
    day_end = str(data.get("day_end") or defaults["day_end"]).strip()
    period_minutes = data.get("period_minutes", defaults["period_minutes"])
    break_rules = data.get("break_rules", defaults["break_rules"])
    scheduling_rules = data.get(
        "scheduling_rules",
        defaults["scheduling_rules"],
    )

    valid_days = {
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    }

    if (
        not isinstance(school_days, list)
        or not school_days
        or any(day not in valid_days for day in school_days)
        or len(school_days) != len(set(school_days))
    ):
        return jsonify({"error": "School days must be a valid unique list."}), 400

    if not valid_time(day_start) or not valid_time(day_end):
        return jsonify({"error": "Day start and end must use HH:MM."}), 400

    if time_to_minutes(day_start) >= time_to_minutes(day_end):
        return jsonify({"error": "Day end must be later than day start."}), 400

    if (
        isinstance(period_minutes, bool)
        or not isinstance(period_minutes, int)
        or not 15 <= period_minutes <= 240
    ):
        return jsonify({"error": "Period minutes must be between 15 and 240."}), 400

    if not isinstance(break_rules, list):
        return jsonify({"error": "Break rules must be a list."}), 400

    for break_rule in break_rules:
        if (
            not isinstance(break_rule, dict)
            or not valid_time(break_rule.get("start"))
            or not valid_time(break_rule.get("end"))
            or time_to_minutes(break_rule["start"])
            >= time_to_minutes(break_rule["end"])
        ):
            return jsonify({"error": "Each break must have valid start and end times."}), 400

    if not isinstance(scheduling_rules, dict):
        return jsonify({"error": "Scheduling rules must be an object."}), 400

    max_lectures = scheduling_rules.get("max_lectures_per_day")

    if max_lectures is not None and (
        isinstance(max_lectures, bool)
        or not isinstance(max_lectures, int)
        or not 1 <= max_lectures <= 10
    ):
        return jsonify({"error": "Maximum lectures per day must be 1–10."}), 400

    for boolean_key in ("avoid_consecutive", "prefer_even_distribution"):
        if boolean_key in scheduling_rules and not isinstance(
            scheduling_rules[boolean_key],
            bool,
        ):
            return jsonify({"error": f"{boolean_key} must be true or false."}), 400

    for unavailable_key in ("lecturer_unavailable", "venue_unavailable"):
        unavailable = scheduling_rules.get(unavailable_key, {})

        if not isinstance(unavailable, dict):
            return jsonify({"error": f"{unavailable_key} must be an object."}), 400

    setting = InstitutionSetting.query.filter_by(
        institution_id=institution_id
    ).first()

    if setting is None:
        setting = InstitutionSetting(institution_id=institution_id)
        db.session.add(setting)

    setting.timezone = timezone
    setting.school_days = school_days
    setting.day_start = day_start
    setting.day_end = day_end
    setting.period_minutes = period_minutes
    setting.break_rules = break_rules
    setting.scheduling_rules = {
        **defaults["scheduling_rules"],
        **scheduling_rules,
    }

    db.session.commit()

    return jsonify(
        {
            "message": "Scheduling settings saved successfully.",
            "settings": serialize_institution_settings(setting),
        }
    )


@app.get("/api/institutions/<int:institution_id>/calendar")
def get_academic_calendar(institution_id):
    access_error = require_institution_access(institution_id)

    if access_error:
        return access_error

    calendar = AcademicCalendar.query.filter_by(
        institution_id=institution_id
    ).first()

    return jsonify(serialize_academic_calendar(calendar))


@app.put("/api/institutions/<int:institution_id>/calendar")
def update_academic_calendar(institution_id):
    access_error = require_institution_access(institution_id, write=True)

    if access_error:
        return access_error

    data = request.get_json(silent=True) or {}
    semester_name = str(data.get("semester_name") or "Semester").strip()
    working_days = data.get("working_days", [])
    holidays = data.get("holidays", [])
    exam_periods = data.get("exam_periods", [])
    restrictions = data.get("restrictions", {})

    if not semester_name:
        return jsonify({"error": "Semester name is required."}), 400

    valid_days = {
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    }

    if (
        not isinstance(working_days, list)
        or any(day not in valid_days for day in working_days)
    ):
        return jsonify({"error": "Working days must be valid day names."}), 400

    if not isinstance(holidays, list):
        return jsonify({"error": "Holidays must be a list."}), 400

    if not isinstance(exam_periods, list):
        return jsonify({"error": "Exam periods must be a list."}), 400

    for period in exam_periods:
        if (
            not isinstance(period, dict)
            or period.get("day") not in valid_days
            or not valid_time(period.get("start"))
            or not valid_time(period.get("end"))
            or time_to_minutes(period["start"]) >= time_to_minutes(period["end"])
        ):
            return jsonify({"error": "Each exam period must have valid details."}), 400

    if not isinstance(restrictions, dict):
        return jsonify({"error": "Restrictions must be an object."}), 400

    try:
        semester_start = (
            date.fromisoformat(data["semester_start"])
            if data.get("semester_start")
            else None
        )
        semester_end = (
            date.fromisoformat(data["semester_end"])
            if data.get("semester_end")
            else None
        )
    except ValueError:
        return jsonify({"error": "Semester dates must use YYYY-MM-DD."}), 400

    if (
        semester_start
        and semester_end
        and semester_start > semester_end
    ):
        return jsonify({"error": "Semester end must be after semester start."}), 400

    calendar = AcademicCalendar.query.filter_by(
        institution_id=institution_id
    ).first()

    if calendar is None:
        calendar = AcademicCalendar(institution_id=institution_id)
        db.session.add(calendar)

    calendar.semester_name = semester_name
    calendar.semester_start = semester_start
    calendar.semester_end = semester_end
    calendar.working_days = working_days
    calendar.holidays = holidays
    calendar.exam_periods = exam_periods
    calendar.restrictions = restrictions

    db.session.commit()

    return jsonify(
        {
            "message": "Academic calendar saved successfully.",
            "calendar": serialize_academic_calendar(calendar),
        }
    )


@app.get("/api/institutions/<int:institution_id>/members")
def get_institution_members(institution_id):
    access_error = require_admin_role(institution_id)

    if access_error:
        return access_error

    institution = db.session.get(Institution, institution_id)
    members = InstitutionMember.query.filter_by(
        institution_id=institution_id
    ).all()
    member_ids = {member.user_id for member in members}

    users = User.query.filter(User.id.in_(member_ids)).all()
    users_by_id = {user.id: user for user in users}

    return jsonify(
        [
            {
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "role": member.role,
            }
            for member in members
            for user in [users_by_id.get(member.user_id)]
            if user is not None
        ]
    )


@app.post("/api/institutions/<int:institution_id>/members")
def add_institution_member(institution_id):
    access_error = require_admin_role(institution_id)

    if access_error:
        return access_error

    data = request.get_json(silent=True) or {}
    email = normalize_text(data.get("email"))
    role = str(data.get("role") or "").strip().lower()

    if role not in ("admin", "scheduler", "viewer"):
        return jsonify({"error": "Role must be admin, scheduler, or viewer."}), 400

    user = User.query.filter_by(email=email).first()

    if user is None:
        return jsonify({"error": "No account exists with that email."}), 404

    existing = InstitutionMember.query.filter_by(
        institution_id=institution_id,
        user_id=user.id,
    ).first()

    if existing:
        return jsonify({"error": "This account is already a member."}), 409

    db.session.add(
        InstitutionMember(
            institution_id=institution_id,
            user_id=user.id,
            role=role,
        )
    )
    db.session.commit()

    return (
        jsonify(
            {
                "message": "Member added successfully.",
                "member": {
                    "id": user.id,
                    "name": user.name,
                    "email": user.email,
                    "role": role,
                },
            }
        ),
        201,
    )


@app.put("/api/institutions/<int:institution_id>/members/<int:user_id>")
def update_institution_member(institution_id, user_id):
    access_error = require_admin_role(institution_id)

    if access_error:
        return access_error

    data = request.get_json(silent=True) or {}
    role = str(data.get("role") or "").strip().lower()

    if role not in ("admin", "scheduler", "viewer"):
        return jsonify({"error": "Role must be admin, scheduler, or viewer."}), 400

    member = InstitutionMember.query.filter_by(
        institution_id=institution_id,
        user_id=user_id,
    ).first()

    if member is None:
        return jsonify({"error": "Member not found."}), 404

    if member.role == "owner":
        return jsonify({"error": "The institution owner cannot be changed."}), 403

    member.role = role
    db.session.commit()

    return jsonify({"message": "Member role updated successfully."})


@app.delete("/api/institutions/<int:institution_id>/members/<int:user_id>")
def remove_institution_member(institution_id, user_id):
    access_error = require_admin_role(institution_id)

    if access_error:
        return access_error

    member = InstitutionMember.query.filter_by(
        institution_id=institution_id,
        user_id=user_id,
    ).first()

    if member is None:
        return jsonify({"error": "Member not found."}), 404

    if member.role == "owner":
        return jsonify({"error": "The institution owner cannot be removed."}), 403

    db.session.delete(member)
    db.session.commit()

    return jsonify({"message": "Member removed successfully."})


# =========================
# IMPORT AND EXPORT
# =========================


IMPORT_FIELDS = {
    "lecturers": ["name", "department"],
    "venues": ["name", "capacity"],
    "student_groups": [
        "name",
        "institution_type",
        "department",
        "level",
        "student_count",
    ],
    "courses": [
        "code",
        "title",
        "department",
        "level",
        "duration",
        "lecturer_name",
    ],
}


def read_import_rows(upload):
    filename = (upload.filename or "").lower()

    if filename.endswith(".xlsx"):
        workbook = load_workbook(BytesIO(upload.read()), data_only=True)
        worksheet = workbook.active
        values = list(worksheet.iter_rows(values_only=True))

        if not values:
            return []

        headers = [
            str(value or "").strip().lower().replace(" ", "_")
            for value in values[0]
        ]

        return [
            {
                header: row[index]
                for index, header in enumerate(headers)
                if header
            }
            for row in values[1:]
            if any(value not in (None, "") for value in row)
        ]

    text = upload.read().decode("utf-8-sig")
    reader = csv.DictReader(StringIO(text))

    return [
        {
            str(key or "").strip().lower().replace(" ", "_"): value
            for key, value in row.items()
        }
        for row in reader
    ]


def parse_int(value, field_name):
    try:
        parsed = int(value)
    except (ValueError, TypeError):
        raise ValueError(f"{field_name} must be a whole number.")

    if parsed < 0:
        raise ValueError(f"{field_name} cannot be negative.")

    return parsed


@app.post("/api/import-export/import")
def import_resource():
    institution_id = request.form.get("institution_id", type=int)
    resource_type = str(request.form.get("resource_type") or "").strip().lower()
    upload = request.files.get("file")

    if institution_id is None:
        return jsonify({"error": "institution_id is required."}), 400

    if resource_type not in IMPORT_FIELDS:
        return jsonify({"error": "Unsupported resource type."}), 400

    if upload is None:
        return jsonify({"error": "Upload a CSV or XLSX file."}), 400

    try:
        rows = read_import_rows(upload)
    except Exception as exc:
        return jsonify({"error": f"Could not read the file: {exc}"}), 400

    if not rows:
        return jsonify({"error": "The file has no data rows."}), 400

    institution = db.session.get(Institution, institution_id)

    if institution is None:
        return jsonify({"error": "Institution not found."}), 404

    imported = []
    errors = []

    for row_number, row in enumerate(rows, start=2):
        try:
            if resource_type == "lecturers":
                name = str(row.get("name") or "").strip()
                department = str(row.get("department") or "").strip()

                if not name or not department:
                    raise ValueError("name and department are required.")

                record = Lecturer(
                    institution_id=institution_id,
                    name=name,
                    department=department,
                )
            elif resource_type == "venues":
                name = str(row.get("name") or "").strip()
                capacity = parse_int(row.get("capacity"), "capacity")

                if not name or capacity < 1:
                    raise ValueError("name is required and capacity must be at least 1.")

                record = Venue(
                    institution_id=institution_id,
                    name=name,
                    capacity=capacity,
                )
            elif resource_type == "student_groups":
                name = str(row.get("name") or "").strip()
                institution_type = str(
                    row.get("institution_type") or institution.institution_type
                ).strip().lower()
                department = str(row.get("department") or "").strip()
                level = str(row.get("level") or "").strip()
                student_count = parse_int(
                    row.get("student_count"),
                    "student_count",
                )

                if not name or not level:
                    raise ValueError("name and level are required.")

                if institution_type != institution.institution_type:
                    raise ValueError(
                        "institution_type must match the institution."
                    )

                if institution_type == "university" and not department:
                    raise ValueError("department is required for university groups.")

                record = StudentGroup(
                    institution_id=institution_id,
                    institution_type=institution_type,
                    name=name,
                    department=department or None,
                    level=level,
                    student_count=student_count,
                )
            else:
                code = str(row.get("code") or "").strip()
                title = str(row.get("title") or "").strip()
                department = str(row.get("department") or "").strip()
                level = str(row.get("level") or "").strip()
                duration = parse_int(row.get("duration"), "duration")
                lecturer_name = str(row.get("lecturer_name") or "").strip()

                if not code or not title or not department or not level:
                    raise ValueError(
                        "code, title, department, and level are required."
                    )

                if not 1 <= duration <= 4:
                    raise ValueError("duration must be between 1 and 4.")

                lecturer = (
                    Lecturer.query.filter_by(
                        institution_id=institution_id,
                        name=lecturer_name,
                    ).first()
                    if lecturer_name
                    else None
                )

                if lecturer is None:
                    raise ValueError(
                        "lecturer_name must match an existing lecturer."
                    )

                record = Course(
                    institution_id=institution_id,
                    code=code,
                    title=title,
                    department=department,
                    level=level,
                    duration=duration,
                    lecturer_id=lecturer.id,
                )

            with db.session.begin_nested():
                db.session.add(record)
                db.session.flush()
            imported.append(record)
        except Exception as exc:
            errors.append({"row": row_number, "error": str(exc)})

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Resource import failed")
        return jsonify({"error": "Could not import the file."}), 500

    return jsonify(
        {
            "message": f"Imported {len(imported)} {resource_type}.",
            "imported_count": len(imported),
            "errors": errors,
        }
    )


def build_export_rows(resource_type, institution_id):
    if resource_type == "lecturers":
        records = Lecturer.query.filter_by(institution_id=institution_id).all()
        return (
            ["name", "department"],
            [[record.name, record.department] for record in records],
        )

    if resource_type == "venues":
        records = Venue.query.filter_by(institution_id=institution_id).all()
        return (
            ["name", "capacity"],
            [[record.name, record.capacity] for record in records],
        )

    if resource_type == "student_groups":
        records = StudentGroup.query.filter_by(
            institution_id=institution_id
        ).all()
        return (
            [
                "name",
                "institution_type",
                "department",
                "level",
                "student_count",
            ],
            [
                [
                    record.name,
                    record.institution_type,
                    record.department,
                    record.level,
                    record.student_count,
                ]
                for record in records
            ],
        )

    if resource_type == "courses":
        records = Course.query.filter_by(institution_id=institution_id).all()
        return (
            [
                "code",
                "title",
                "department",
                "level",
                "duration",
                "lecturer_name",
            ],
            [
                [
                    record.code,
                    record.title,
                    record.department,
                    record.level,
                    record.duration,
                    record.lecturer.name if record.lecturer else "",
                ]
                for record in records
            ],
        )

    entries = TimetableEntry.query.filter_by(
        institution_id=institution_id
    ).all()
    rows = []

    for entry in entries:
        course = db.session.get(Course, entry.course_id)
        group = db.session.get(StudentGroup, entry.group_id)
        venue = db.session.get(Venue, entry.venue_id)
        lecturer = db.session.get(Lecturer, entry.lecturer_id)
        rows.append(
            [
                course.code if course else "",
                course.title if course else "",
                lecturer.name if lecturer else "",
                group.name if group else "",
                entry.day,
                entry.start_time,
                entry.end_time,
                venue.name if venue else "",
            ]
        )

    return (
        [
            "course_code",
            "course_title",
            "lecturer",
            "student_group",
            "day",
            "start_time",
            "end_time",
            "venue",
        ],
        rows,
    )


@app.get("/api/import-export/export")
def export_resource():
    institution_id = request.args.get("institution_id", type=int)
    resource_type = request.args.get("resource_type", "timetable").lower()
    output_format = request.args.get("format", "csv").lower()

    if not institution_id:
        return jsonify({"error": "institution_id is required."}), 400

    if resource_type not in (
        "lecturers",
        "venues",
        "student_groups",
        "courses",
        "timetable",
    ):
        return jsonify({"error": "Unsupported resource type."}), 400

    if output_format not in ("csv", "xlsx"):
        return jsonify({"error": "Format must be csv or xlsx."}), 400

    headers, rows = build_export_rows(resource_type, institution_id)

    if output_format == "csv":
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(headers)
        writer.writerows(rows)
        stream = BytesIO(output.getvalue().encode("utf-8-sig"))
        mimetype = "text/csv"
    else:
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = resource_type.replace("_", " ").title()
        worksheet.append(headers)

        for row in rows:
            worksheet.append(row)

        stream = BytesIO()
        workbook.save(stream)
        stream.seek(0)
        mimetype = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    stream.seek(0)

    return send_file(
        stream,
        mimetype=mimetype,
        as_attachment=True,
        download_name=f"{resource_type}.{output_format}",
    )


# =========================
# TIMETABLE RETRIEVAL
# =========================


@app.get("/api/timetables")
def get_timetables():
    institution_id = request.args.get("institution_id", type=int)

    if not institution_id:
        return jsonify({"error": "institution_id is required"}), 400

    entries = TimetableEntry.query.filter_by(institution_id=institution_id).all()

    return jsonify(
        [
            {
                "id": e.id,
                "course_id": e.course_id,
                "group_id": e.group_id,
                "lecturer_id": e.lecturer_id,
                "venue_id": e.venue_id,
                "day": e.day,
                "start_time": e.start_time,
                "end_time": e.end_time,
            }
            for e in entries
        ]
    )


def timetable_entry_signature(entry):
    return (
        entry.course_id,
        entry.group_id,
        entry.lecturer_id,
        entry.venue_id,
        entry.day,
        entry.start_time,
        entry.end_time,
    )


def serialize_timetable_version(version):
    entry_count = TimetableVersionEntry.query.filter_by(
        version_id=version.id
    ).count()

    return {
        "id": version.id,
        "name": version.name,
        "status": version.status,
        "source": version.source,
        "created_at": version.created_at.isoformat() if version.created_at else None,
        "published_at": (
            version.published_at.isoformat() if version.published_at else None
        ),
        "notes": version.notes,
        "entry_count": entry_count,
    }


@app.get("/api/timetables/versions")
def get_timetable_versions():
    institution_id = request.args.get("institution_id", type=int)

    if not institution_id:
        return jsonify({"error": "institution_id is required"}), 400

    versions = (
        TimetableVersion.query.filter_by(institution_id=institution_id)
        .order_by(TimetableVersion.created_at.desc())
        .all()
    )

    return jsonify([serialize_timetable_version(version) for version in versions])


@app.post("/api/timetables/versions")
def create_timetable_version():
    data = request.get_json(silent=True) or {}

    try:
        institution_id = int(data.get("institution_id"))
    except (ValueError, TypeError):
        return jsonify({"error": "A valid institution_id is required."}), 400

    name = str(data.get("name") or "").strip()
    notes = str(data.get("notes") or "").strip()
    source = str(data.get("source") or "manual").strip().lower()

    if not name:
        return jsonify({"error": "Version name is required."}), 400

    if source not in ("manual", "generated"):
        return jsonify({"error": "Version source must be manual or generated."}), 400

    current_entries = TimetableEntry.query.filter_by(
        institution_id=institution_id
    ).all()

    version = TimetableVersion(
        institution_id=institution_id,
        name=name,
        status="draft",
        source=source,
        created_by=g.current_user.id,
        notes=notes or None,
    )

    db.session.add(version)
    db.session.flush()

    for entry in current_entries:
        db.session.add(
            TimetableVersionEntry(
                version_id=version.id,
                institution_id=institution_id,
                course_id=entry.course_id,
                group_id=entry.group_id,
                lecturer_id=entry.lecturer_id,
                venue_id=entry.venue_id,
                day=entry.day,
                start_time=entry.start_time,
                end_time=entry.end_time,
            )
        )

    db.session.commit()

    return (
        jsonify(
            {
                "message": "Timetable version created successfully.",
                "version": serialize_timetable_version(version),
            }
        ),
        201,
    )


@app.post("/api/timetables/versions/<int:version_id>/publish")
def publish_timetable_version(version_id):
    data = request.get_json(silent=True) or {}

    try:
        institution_id = int(data.get("institution_id"))
    except (ValueError, TypeError):
        return jsonify({"error": "A valid institution_id is required."}), 400

    version = TimetableVersion.query.filter_by(
        id=version_id,
        institution_id=institution_id,
    ).first()

    if version is None:
        return jsonify({"error": "Timetable version not found."}), 404

    TimetableVersion.query.filter_by(
        institution_id=institution_id,
        status="published",
    ).update({"status": "archived"})

    version.status = "published"
    version.published_at = db.func.current_timestamp()
    db.session.commit()

    return jsonify(
        {
            "message": "Timetable version published successfully.",
            "version": serialize_timetable_version(version),
        }
    )


@app.post("/api/timetables/versions/<int:version_id>/restore")
def restore_timetable_version(version_id):
    data = request.get_json(silent=True) or {}

    try:
        institution_id = int(data.get("institution_id"))
    except (ValueError, TypeError):
        return jsonify({"error": "A valid institution_id is required."}), 400

    version = TimetableVersion.query.filter_by(
        id=version_id,
        institution_id=institution_id,
    ).first()

    if version is None:
        return jsonify({"error": "Timetable version not found."}), 404

    version_entries = TimetableVersionEntry.query.filter_by(
        version_id=version.id,
        institution_id=institution_id,
    ).all()

    TimetableEntry.query.filter_by(institution_id=institution_id).delete()

    for entry in version_entries:
        db.session.add(
            TimetableEntry(
                institution_id=institution_id,
                course_id=entry.course_id,
                group_id=entry.group_id,
                lecturer_id=entry.lecturer_id,
                venue_id=entry.venue_id,
                day=entry.day,
                start_time=entry.start_time,
                end_time=entry.end_time,
            )
        )

    db.session.commit()

    return jsonify(
        {
            "message": "Timetable version restored successfully.",
            "restored_count": len(version_entries),
        }
    )


@app.get("/api/timetables/versions/<int:version_id>/compare")
def compare_timetable_version(version_id):
    institution_id = request.args.get("institution_id", type=int)

    if not institution_id:
        return jsonify({"error": "institution_id is required"}), 400

    version = TimetableVersion.query.filter_by(
        id=version_id,
        institution_id=institution_id,
    ).first()

    if version is None:
        return jsonify({"error": "Timetable version not found."}), 404

    current_entries = TimetableEntry.query.filter_by(
        institution_id=institution_id
    ).all()
    version_entries = TimetableVersionEntry.query.filter_by(
        version_id=version.id,
        institution_id=institution_id,
    ).all()

    current_signatures = {
        timetable_entry_signature(entry) for entry in current_entries
    }
    version_signatures = {
        timetable_entry_signature(entry) for entry in version_entries
    }

    return jsonify(
        {
            "current_count": len(current_signatures),
            "version_count": len(version_signatures),
            "unchanged_count": len(current_signatures & version_signatures),
            "added_count": len(current_signatures - version_signatures),
            "removed_count": len(version_signatures - current_signatures),
        }
    )


@app.delete("/api/timetables/versions/<int:version_id>")
def delete_timetable_version(version_id):
    institution_id = request.args.get("institution_id", type=int)

    if not institution_id:
        return jsonify({"error": "institution_id is required"}), 400

    version = TimetableVersion.query.filter_by(
        id=version_id,
        institution_id=institution_id,
    ).first()

    if version is None:
        return jsonify({"error": "Timetable version not found."}), 404

    TimetableVersionEntry.query.filter_by(version_id=version.id).delete()
    db.session.delete(version)
    db.session.commit()

    return jsonify({"message": "Timetable version deleted successfully."})


# =========================
# TIMETABLE GENERATOR
# =========================


@app.post("/api/timetables/validate")
def validate_timetable_requirements():
    data = request.get_json(silent=True) or {}

    try:
        institution_id = int(data.get("institution_id"))
    except (ValueError, TypeError):
        return jsonify({"error": "A valid institution_id is required."}), 400

    institution = db.session.get(Institution, institution_id)

    if institution is None or not institution.is_active:
        return jsonify({"error": "Institution not found or inactive."}), 404

    courses = Course.query.filter_by(institution_id=institution_id).all()
    groups = StudentGroup.query.filter_by(institution_id=institution_id).all()
    venues = Venue.query.filter_by(institution_id=institution_id).all()
    lecturers = Lecturer.query.filter_by(institution_id=institution_id).all()
    existing_entries = TimetableEntry.query.filter_by(
        institution_id=institution_id
    ).all()

    errors = []
    warnings = []
    checks = []

    def add_check(label, ok, detail):
        checks.append({"label": label, "ok": ok, "detail": detail})

    if not courses:
        errors.append("Add at least one course.")
    add_check(
        "Courses",
        bool(courses),
        f"{len(courses)} course(s) registered.",
    )

    if not groups:
        errors.append("Add at least one student group.")
    add_check(
        "Student groups",
        bool(groups),
        f"{len(groups)} student group(s) registered.",
    )

    if not venues:
        errors.append("Add at least one venue.")
    add_check(
        "Venues",
        bool(venues),
        f"{len(venues)} venue(s) registered.",
    )

    if not lecturers:
        errors.append("Add at least one lecturer.")
    add_check(
        "Lecturers",
        bool(lecturers),
        f"{len(lecturers)} lecturer(s) registered.",
    )

    lecturer_ids = {lecturer.id for lecturer in lecturers}
    invalid_duration_courses = []
    unassigned_courses = []
    invalid_lecturer_courses = []

    for course in courses:
        if (
            isinstance(course.duration, bool)
            or not isinstance(course.duration, int)
            or not 1 <= course.duration <= 4
        ):
            invalid_duration_courses.append(course.code)

        if course.lecturer_id is None:
            unassigned_courses.append(course.code)
        elif course.lecturer_id not in lecturer_ids:
            invalid_lecturer_courses.append(course.code)

    if invalid_duration_courses:
        errors.append(
            "Invalid course duration: "
            + ", ".join(invalid_duration_courses)
            + ". Durations must be 1–4 hours."
        )

    if unassigned_courses:
        errors.append(
            "Assign lecturers to: " + ", ".join(unassigned_courses) + "."
        )

    if invalid_lecturer_courses:
        errors.append(
            "Invalid lecturer assignments: "
            + ", ".join(invalid_lecturer_courses)
            + "."
        )

    add_check(
        "Course setup",
        not (
            invalid_duration_courses
            or unassigned_courses
            or invalid_lecturer_courses
        ),
        (
            "Course durations and lecturer assignments are valid."
            if not (
                invalid_duration_courses
                or unassigned_courses
                or invalid_lecturer_courses
            )
            else "One or more courses need attention."
        ),
    )

    compatible_assignments = []
    incompatible_courses = set()
    incompatible_groups = set()

    for group in groups:
        if group.institution_type != institution.institution_type:
            incompatible_groups.add(group.name)
            continue

        for course in courses:
            if normalize_level(course.level) != normalize_level(group.level):
                incompatible_courses.add(course.code)
                continue

            if (
                institution.institution_type == "university"
                and normalize_text(course.department)
                != normalize_text(group.department)
            ):
                incompatible_courses.add(course.code)
                continue

            compatible_assignments.append((group, course))

    if incompatible_groups:
        warnings.append(
            "Institution type mismatch: " + ", ".join(sorted(incompatible_groups)) + "."
        )

    if not compatible_assignments:
        errors.append(
            "No course/student-group combinations match by type, level, and department."
        )

    add_check(
        "Course compatibility",
        bool(compatible_assignments),
        f"{len(compatible_assignments)} compatible assignment(s) found.",
    )

    capacity_failures = []
    venue_compatible_assignments = []

    for group, course in compatible_assignments:
        suitable_venues = [
            venue for venue in venues if venue.capacity >= group.student_count
        ]

        if not suitable_venues:
            capacity_failures.append(
                f"{group.name} ({group.student_count} students)"
            )
        else:
            venue_compatible_assignments.append((group, course))

    if capacity_failures:
        errors.append(
            "No venue has enough capacity for: "
            + ", ".join(capacity_failures)
            + "."
        )

    add_check(
        "Venue capacity",
        not capacity_failures,
        (
            "Every compatible group has a suitable venue."
            if not capacity_failures
            else "One or more groups need a larger venue."
        ),
    )

    existing_assignment_keys = {
        (entry.group_id, entry.course_id) for entry in existing_entries
    }
    unscheduled_assignments = [
        (group, course)
        for group, course in venue_compatible_assignments
        if (group.id, course.id) not in existing_assignment_keys
    ]

    if existing_entries:
        warnings.append(
            f"{len(existing_entries)} existing entry/entries will be preserved."
        )

    if not unscheduled_assignments:
        warnings.append(
            "Every compatible assignment is already scheduled."
        )

    total_capacity = len(venues) * 5 * 10
    if len(unscheduled_assignments) > total_capacity:
        errors.append(
            "The requested assignments exceed the rough weekly capacity."
        )

    add_check(
        "Scheduling capacity",
        len(unscheduled_assignments) <= total_capacity,
        (
            f"{len(unscheduled_assignments)} new assignment(s) to place "
            f"against a rough capacity of {total_capacity} slots."
        ),
    )

    return jsonify(
        {
            "ready": not errors,
            "errors": errors,
            "warnings": warnings,
            "checks": checks,
            "summary": {
                "courses": len(courses),
                "groups": len(groups),
                "venues": len(venues),
                "lecturers": len(lecturers),
                "compatible_assignments": len(compatible_assignments),
                "venue_compatible_assignments": len(venue_compatible_assignments),
                "unscheduled_assignments": len(unscheduled_assignments),
                "existing_entries": len(existing_entries),
            },
        }
    )


@app.post("/api/timetables/generate")
def generate_timetable():
    data = request.get_json(silent=True) or {}

    try:
        institution_id = int(data.get("institution_id"))
    except (ValueError, TypeError):
        return jsonify({"error": "A valid institution_id is required."}), 400

    institution = db.session.get(Institution, institution_id)

    if institution is None or not institution.is_active:
        return jsonify({"error": "Institution not found or inactive."}), 404

    setting = InstitutionSetting.query.filter_by(
        institution_id=institution_id
    ).first()
    calendar = AcademicCalendar.query.filter_by(
        institution_id=institution_id
    ).first()
    settings = serialize_institution_settings(setting)
    calendar_data = serialize_academic_calendar(calendar)
    days = (
        calendar_data["working_days"]
        if calendar_data["working_days"]
        else settings["school_days"]
    )
    day_start_minutes = time_to_minutes(settings["day_start"])
    day_end_minutes = time_to_minutes(settings["day_end"])
    period_minutes = settings["period_minutes"]
    break_rules = settings["break_rules"]
    scheduling_rules = settings["scheduling_rules"]
    exam_periods = calendar_data["exam_periods"]
    max_lectures_per_day = scheduling_rules["max_lectures_per_day"]
    avoid_consecutive = scheduling_rules["avoid_consecutive"]
    prefer_even_distribution = scheduling_rules["prefer_even_distribution"]

    courses = Course.query.filter_by(institution_id=institution_id).all()
    groups = StudentGroup.query.filter_by(institution_id=institution_id).all()
    venues = Venue.query.filter_by(institution_id=institution_id).all()
    lecturers = Lecturer.query.filter_by(institution_id=institution_id).all()

    if not courses:
        return jsonify({"error": "Add courses before generating a timetable."}), 400

    if not groups:
        return (
            jsonify({"error": "Add student groups before generating a timetable."}),
            400,
        )

    if not venues:
        return jsonify({"error": "Add venues before generating a timetable."}), 400

    if not lecturers:
        return jsonify({"error": "Add lecturers before generating a timetable."}), 400

    # Validate course durations before timetable generation.
    for course in courses:
        if (
            isinstance(course.duration, bool)
            or not isinstance(course.duration, int)
            or not 1 <= course.duration <= 4
        ):
            return (
                jsonify(
                    {
                        "error": f"Course {course.code} has an invalid duration. Course duration must be between 1 and 4 hours."
                    }
                ),
                400,
            )

    lecturer_ids = {l.id for l in lecturers}
    # Load and preserve all existing timetable entries for this institution.
    existing_entries = TimetableEntry.query.filter_by(
        institution_id=institution_id
    ).all()

    # Validate all existing entries before using them for generation.
    seen_existing_assignments = set()

    for entry in existing_entries:
        course = db.session.get(Course, entry.course_id)
        group = db.session.get(StudentGroup, entry.group_id)
        venue = db.session.get(Venue, entry.venue_id)
        lecturer = (
            db.session.get(Lecturer, entry.lecturer_id)
            if entry.lecturer_id is not None
            else None
        )

        if (
            course is None
            or group is None
            or venue is None
            or course.institution_id != institution_id
            or group.institution_id != institution_id
            or venue.institution_id != institution_id
        ):
            return (
                jsonify(
                    {
                        "error": f"Existing timetable entry {entry.id} references invalid institution records."
                    }
                ),
                409,
            )

        if (
            lecturer is None
            or lecturer.institution_id != institution_id
            or course.lecturer_id != lecturer.id
        ):
            return (
                jsonify(
                    {
                        "error": f"Existing timetable entry {entry.id} has an invalid course lecturer assignment."
                    }
                ),
                409,
            )

        if group.institution_type != institution.institution_type:
            return (
                jsonify(
                    {
                        "error": f"Existing timetable entry {entry.id} has an incompatible student group."
                    }
                ),
                409,
            )

        # Ensure the existing course matches the student group's level.
        if normalize_level(course.level) != normalize_level(group.level):
            return (
                jsonify(
                    {
                        "error": f"Existing timetable entry {entry.id} has a course that does not match the student group's level."
                    }
                ),
                409,
            )

        # Ensure university courses match the student group's department.
        if institution.institution_type == "university" and normalize_text(
            course.department
        ) != normalize_text(group.department):
            return (
                jsonify(
                    {
                        "error": f"Existing timetable entry {entry.id} has a course that does not match the student group's department."
                    }
                ),
                409,
            )

        if venue.capacity < group.student_count:
            return (
                jsonify(
                    {
                        "error": f"Venue capacity is insufficient for existing timetable entry {entry.id}."
                    }
                ),
                409,
            )

        valid_days = set(days)

        if (
            entry.day not in valid_days
            or not valid_time(entry.start_time)
            or not valid_time(entry.end_time)
            or entry.start_time >= entry.end_time
        ):
            return (
                jsonify(
                    {
                        "error": f"Existing timetable entry {entry.id} has invalid scheduling information."
                    }
                ),
                409,
            )

        # Ensure existing timetable entry duration matches its course duration.
        start_minutes = int(entry.start_time[:2]) * 60 + int(entry.start_time[3:])
        end_minutes = int(entry.end_time[:2]) * 60 + int(entry.end_time[3:])
        actual_duration = (end_minutes - start_minutes) / 60

        if actual_duration != course.duration:
            return (
                jsonify(
                    {
                        "error": f"Existing timetable entry {entry.id} does not match its course duration."
                    }
                ),
                409,
            )

        # Ensure existing entries fall within the permitted scheduling hours.
        if (
            time_to_minutes(entry.start_time) < day_start_minutes
            or time_to_minutes(entry.end_time) > day_end_minutes
        ):
            return (
                jsonify(
                    {
                        "error": f"Existing timetable entry {entry.id} is outside the configured scheduling hours."
                    }
                ),
                409,
            )

        # University lectures are not permitted on Wednesday from 12:00 to 18:00.
        if (
            institution.institution_type == "university"
            and entry.day == "Wednesday"
            and entry.end_time > "12:00"
            and entry.start_time < "18:00"
        ):
            return (
                jsonify(
                    {
                        "error": f"Existing timetable entry {entry.id} overlaps the Wednesday university restriction (12:00–18:00)."
                    }
                ),
                409,
            )

        assignment_key = (entry.group_id, entry.course_id)

        if assignment_key in seen_existing_assignments:
            return (
                jsonify(
                    {
                        "error": f"Duplicate existing course assignment found in entry {entry.id}."
                    }
                ),
                409,
            )

        seen_existing_assignments.add(assignment_key)

    # Identify courses already scheduled for each student group.
    existing_assignment_keys = {
        (entry.group_id, entry.course_id) for entry in existing_entries
    }
    assignments = []

    for group in groups:
        if group.institution_type != institution.institution_type:
            continue

        for course in courses:
            if normalize_level(course.level) != normalize_level(group.level):
                continue

            if institution.institution_type == "university" and normalize_text(
                course.department
            ) != normalize_text(group.department):
                continue
            # Do not schedule a course/group combination that already exists.
            if (group.id, course.id) in existing_assignment_keys:
                continue

            if course.lecturer_id is None:
                return (
                    jsonify(
                        {
                            "error": f"Assign a lecturer to {course.code} before scheduling."
                        }
                    ),
                    400,
                )

            if course.lecturer_id not in lecturer_ids:
                return (
                    jsonify(
                        {"error": f"The lecturer assigned to {course.code} is invalid."}
                    ),
                    400,
                )

            assignments.append((group, course))

    assignments.sort(key=lambda item: (-item[1].duration, -item[0].student_count))

    start_minutes = range(
        day_start_minutes,
        day_end_minutes,
        period_minutes,
    )

    scheduled = []

    group_busy = {}
    lecturer_busy = {}
    venue_busy = {}
    day_load = {day: 0 for day in days}

    def free(busy, key, start, end):
        return not any(times_overlap(start, end, s, e) for s, e in busy.get(key, []))

    # Reserve the time slots already occupied by existing entries.
    for entry in existing_entries:

        if entry.day not in days:
            return (
                jsonify(
                    {
                        "error": f"Existing timetable entry {entry.id} has an invalid day."
                    }
                ),
                409,
            )

        g_key = (entry.group_id, entry.day)
        l_key = (entry.lecturer_id, entry.day)
        v_key = (entry.venue_id, entry.day)

        if not free(group_busy, g_key, entry.start_time, entry.end_time):
            return (
                jsonify(
                    {"error": f"Existing entries have a group conflict on {entry.day}."}
                ),
                409,
            )

        if entry.lecturer_id is not None and not free(
            lecturer_busy, l_key, entry.start_time, entry.end_time
        ):
            return (
                jsonify(
                    {
                        "error": f"Existing entries have a lecturer conflict on {entry.day}."
                    }
                ),
                409,
            )

        if entry.venue_id is not None and not free(
            venue_busy, v_key, entry.start_time, entry.end_time
        ):
            return (
                jsonify(
                    {"error": f"Existing entries have a venue conflict on {entry.day}."}
                ),
                409,
            )

        group_busy.setdefault(g_key, []).append((entry.start_time, entry.end_time))

        if entry.lecturer_id is not None:
            lecturer_busy.setdefault(l_key, []).append(
                (entry.start_time, entry.end_time)
            )

        if entry.venue_id is not None:
            venue_busy.setdefault(v_key, []).append((entry.start_time, entry.end_time))

        day_load[entry.day] += 1

    required_schedule_count = len(assignments) + sum(day_load.values())
    target_day_load = min(
        max_lectures_per_day,
        (
            required_schedule_count + len(days) - 1
        ) // len(days),
    )

    if not prefer_even_distribution:
        target_day_load = max_lectures_per_day

    def unavailable_periods(resource_type, resource_id, day, start, end):
        unavailable = scheduling_rules.get(resource_type, {})
        periods = unavailable.get(str(resource_id), [])

        return any(
            period.get("day") == day
            and times_overlap(
                start,
                end,
                period.get("start", ""),
                period.get("end", ""),
            )
            for period in periods
            if isinstance(period, dict)
        )

    def is_consecutive(busy, key, start, end):
        return any(
            existing_end == start or existing_start == end
            for existing_start, existing_end in busy.get(key, [])
        )

    failure_metrics = {
        "blocked_by_day_limit": 0,
        "blocked_by_break": 0,
        "blocked_by_wednesday_restriction": 0,
        "blocked_by_group": 0,
        "blocked_by_lecturer": 0,
        "blocked_by_venue": 0,
        "blocked_by_unavailable_period": 0,
        "blocked_by_consecutive_rule": 0,
    }
    failure_context = None

    def generation_failure_response():
        suggestions = []

        if failure_metrics["blocked_by_venue"] > 0:
            suggestions.append("Add more venues or increase venue capacity.")

        if failure_metrics["blocked_by_lecturer"] > 0:
            suggestions.append(
                "Assign more lecturers or reduce lecturer availability conflicts."
            )

        if failure_metrics["blocked_by_group"] > 0:
            suggestions.append(
                "Reduce the number of overlapping lectures for the same student group."
            )

        if failure_metrics["blocked_by_day_limit"] > 0:
            suggestions.append(
                "Increase the maximum lectures per day or add more working days."
            )

        if failure_metrics["blocked_by_unavailable_period"] > 0:
            suggestions.append(
                "Review lecturer and venue unavailable periods."
            )

        if not suggestions:
            suggestions.append(
                "Add more compatible resources or widen the configured working hours."
            )

        return (
            jsonify(
                {
                    "error": "No conflict-free timetable could be generated.",
                    "failure": {
                        "assignment": failure_context,
                        "metrics": failure_metrics,
                        "suggestions": suggestions,
                    },
                }
            ),
            409,
        )

    if required_schedule_count > len(days) * max_lectures_per_day:
        failed_group, failed_course = assignments[-1]
        failure_context = {
            "group": failed_group.name,
            "course": failed_course.code,
            "duration": failed_course.duration,
        }
        failure_metrics["blocked_by_day_limit"] = (
            required_schedule_count - len(days) * max_lectures_per_day
        )
        return generation_failure_response()

    def place(index):
        nonlocal failure_context

        if index == len(assignments):
            return True

        group, course = assignments[index]
        duration = course.duration
        failure_context = {
            "group": group.name,
            "course": course.code,
            "duration": duration,
        }

        ordered_days = (
            sorted(days, key=lambda d: (day_load[d], d))
            if prefer_even_distribution
            else days
        )

        for day in ordered_days:
            if day_load[day] >= target_day_load:
                failure_metrics["blocked_by_day_limit"] += 1
                continue

            for start in start_minutes:

                duration_minutes = duration * 60
                end = start + duration_minutes

                if end > day_end_minutes:
                    continue

                start_time = format_minutes(start)
                end_time = format_minutes(end)

                if any(
                    times_overlap(
                        start_time,
                        end_time,
                        break_rule["start"],
                        break_rule["end"],
                    )
                    for break_rule in break_rules
                ):
                    failure_metrics["blocked_by_break"] += 1
                    continue

                if any(
                    period.get("day") == day
                    and times_overlap(
                        start_time,
                        end_time,
                        period.get("start", ""),
                        period.get("end", ""),
                    )
                    for period in exam_periods
                ):
                    failure_metrics["blocked_by_break"] += 1
                    continue

                if (
                    institution.institution_type == "university"
                    and day == "Wednesday"
                    and times_overlap(
                        start_time,
                        end_time,
                        "12:00",
                        "18:00",
                    )
                ):
                    failure_metrics["blocked_by_wednesday_restriction"] += 1
                    continue

                g_key = (group.id, day)
                l_key = (course.lecturer_id, day)

                if not free(group_busy, g_key, start_time, end_time):
                    failure_metrics["blocked_by_group"] += 1
                    continue

                if not free(lecturer_busy, l_key, start_time, end_time):
                    failure_metrics["blocked_by_lecturer"] += 1
                    continue

                if avoid_consecutive and (
                    is_consecutive(group_busy, g_key, start_time, end_time)
                    or is_consecutive(
                        lecturer_busy,
                        l_key,
                        start_time,
                        end_time,
                    )
                ):
                    failure_metrics["blocked_by_consecutive_rule"] += 1
                    continue

                if unavailable_periods(
                    "lecturer_unavailable",
                    course.lecturer_id,
                    day,
                    start_time,
                    end_time,
                ):
                    failure_metrics["blocked_by_unavailable_period"] += 1
                    continue

                suitable = sorted(
                    [v for v in venues if v.capacity >= group.student_count],
                    key=lambda v: v.capacity,
                )

                for venue in suitable:

                    v_key = (venue.id, day)

                    if not free(venue_busy, v_key, start_time, end_time):
                        failure_metrics["blocked_by_venue"] += 1
                        continue

                    if avoid_consecutive and is_consecutive(
                        venue_busy,
                        v_key,
                        start_time,
                        end_time,
                    ):
                        failure_metrics["blocked_by_consecutive_rule"] += 1
                        continue

                    if unavailable_periods(
                        "venue_unavailable",
                        venue.id,
                        day,
                        start_time,
                        end_time,
                    ):
                        failure_metrics["blocked_by_unavailable_period"] += 1
                        continue

                    scheduled.append(
                        {
                            "institution_id": institution_id,
                            "course_id": course.id,
                            "group_id": group.id,
                            "lecturer_id": course.lecturer_id,
                            "venue_id": venue.id,
                            "day": day,
                            "start_time": start_time,
                            "end_time": end_time,
                        }
                    )

                    group_busy.setdefault(g_key, []).append((start_time, end_time))
                    lecturer_busy.setdefault(l_key, []).append((start_time, end_time))
                    venue_busy.setdefault(v_key, []).append((start_time, end_time))
                    day_load[day] += 1

                    if place(index + 1):
                        return True

                    scheduled.pop()
                    group_busy[g_key].pop()
                    lecturer_busy[l_key].pop()
                    venue_busy[v_key].pop()
                    day_load[day] -= 1

        return False

    if not place(0):
        return generation_failure_response()

    try:
        # Save only newly generated entries.
        # Existing timetable entries are preserved.
        for item in scheduled:
            db.session.add(TimetableEntry(**item))

        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Timetable generation failed")
        return jsonify({"error": "Could not save timetable."}), 500

    day_counts = {day: day_load[day] for day in days}
    average_day_load = round(sum(day_counts.values()) / len(days), 2)
    largest_day_load = max(day_counts.values(), default=0)

    return (
        jsonify(
            {
                "message": "Timetable generated successfully. Lectures have been distributed across the week with no detected conflicts.",
                "scheduled_count": len(scheduled),
                "preserved_count": len(existing_entries),
                "total_count": len(existing_entries) + len(scheduled),
                "required_count": len(assignments) + len(existing_assignment_keys),
                "quality": {
                    "day_counts": day_counts,
                    "average_day_load": average_day_load,
                    "largest_day_load": largest_day_load,
                    "balanced": largest_day_load - min(day_counts.values(), default=0)
                    <= 1,
                },
            }
        ),
        201,
    )


# =========================
# EDIT AND DELETE TIMETABLE ENTRIES
# =========================


@app.put("/api/timetables/<int:entry_id>")
def update_timetable_entry(entry_id):
    data = request.get_json(silent=True) or {}

    entry = db.session.get(TimetableEntry, entry_id)

    if entry is None:
        return jsonify({"error": "Timetable entry not found."}), 404

    # Validate the institution so entries cannot be moved across institutions.
    try:
        institution_id = int(data.get("institution_id"))
    except (ValueError, TypeError):
        return jsonify({"error": "A valid institution_id is required."}), 400

    if institution_id != entry.institution_id:
        return jsonify({"error": "Cannot move an entry to another institution."}), 403

    day = str(data.get("day", entry.day)).strip().title()
    start_time = str(data.get("start_time", entry.start_time)).strip()
    end_time = str(data.get("end_time", entry.end_time)).strip()

    valid_days = {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday"}

    if day not in valid_days:
        return jsonify({"error": "Choose a weekday from Monday to Friday."}), 400

    def valid_time(value):
        return (
            isinstance(value, str)
            and len(value) == 5
            and value[2] == ":"
            and value[:2].isdigit()
            and value[3:].isdigit()
            and 0 <= int(value[:2]) <= 23
            and 0 <= int(value[3:]) <= 59
        )

    if not valid_time(start_time) or not valid_time(end_time):
        return jsonify({"error": "Times must use HH:MM format."}), 400

    if start_time >= end_time:
        return jsonify({"error": "End time must be after start time."}), 400

    # Ensure timetable entries remain within permitted scheduling hours.
    if start_time < "08:00" or end_time > "18:00":
        return (
            jsonify({"error": "Timetable entries must fall within 08:00–18:00."}),
            400,
        )

    # Validate the course and institution.
    course = db.session.get(Course, entry.course_id)
    institution = db.session.get(Institution, institution_id)

    if (
        course is None
        or course.institution_id != entry.institution_id
        or institution is None
    ):
        return (
            jsonify(
                {
                    "error": "Course or institution associated with this entry is invalid."
                }
            ),
            409,
        )

    # Validate the course duration.
    if (
        isinstance(course.duration, bool)
        or not isinstance(course.duration, int)
        or not 1 <= course.duration <= 4
    ):
        return (
            jsonify({"error": "Course has an invalid duration."}),
            409,
        )

    # Ensure the edited timetable duration matches the course duration.
    start_minutes = int(start_time[:2]) * 60 + int(start_time[3:])
    end_minutes = int(end_time[:2]) * 60 + int(end_time[3:])
    actual_duration = (end_minutes - start_minutes) / 60

    if actual_duration != course.duration:
        return (
            jsonify(
                {"error": "Timetable entry duration must match the course duration."}
            ),
            400,
        )

    # Validate the student group and venue.
    group = db.session.get(StudentGroup, entry.group_id)
    venue = db.session.get(Venue, entry.venue_id)

    if (
        group is None
        or venue is None
        or group.institution_id != entry.institution_id
        or venue.institution_id != entry.institution_id
    ):
        return (
            jsonify(
                {
                    "error": "Student group or venue associated with this entry is invalid."
                }
            ),
            409,
        )

    # Validate student group compatibility.
    if group.institution_type != institution.institution_type:
        return (
            jsonify({"error": "Student group type does not match institution type."}),
            409,
        )

    if normalize_level(course.level) != normalize_level(group.level):
        return (
            jsonify({"error": "Course level does not match student group level."}),
            409,
        )

    if institution.institution_type == "university" and normalize_text(
        course.department
    ) != normalize_text(group.department):
        return (
            jsonify(
                {"error": "Course department does not match student group department."}
            ),
            409,
        )

    # Validate the lecturer assignment.
    lecturer = (
        db.session.get(Lecturer, entry.lecturer_id)
        if entry.lecturer_id is not None
        else None
    )

    if (
        lecturer is None
        or lecturer.institution_id != entry.institution_id
        or course.lecturer_id != lecturer.id
    ):
        return (
            jsonify({"error": "Lecturer associated with this entry is invalid."}),
            409,
        )

    # Ensure the venue can accommodate the student group.
    if venue.capacity < group.student_count:
        return (
            jsonify(
                {"error": "Venue capacity is insufficient for this student group."}
            ),
            409,
        )

    # Enforce the Wednesday university sports restriction.
    if (
        institution.institution_type == "university"
        and day == "Wednesday"
        and times_overlap(start_time, end_time, "12:00", "18:00")
    ):
        return (
            jsonify(
                {
                    "error": "University lectures cannot overlap Wednesday's sports period."
                }
            ),
            400,
        )

    # Prevent group, lecturer, and venue conflicts.
    others = TimetableEntry.query.filter(
        TimetableEntry.institution_id == institution_id,
        TimetableEntry.id != entry.id,
        TimetableEntry.day == day,
    ).all()

    for other in others:
        # Ensure other timetable entries have valid time values.
        if (
            not valid_time(other.start_time)
            or not valid_time(other.end_time)
            or other.start_time >= other.end_time
        ):
            return (
                jsonify(
                    {
                        "error": (
                            f"Existing timetable entry {other.id} has invalid "
                            "time values. Correct it before updating this entry."
                        )
                    }
                ),
                409,
            )

        overlaps = times_overlap(
            start_time,
            end_time,
            other.start_time,
            other.end_time,
        )

        if not overlaps:
            continue

        if other.group_id == entry.group_id:
            return (
                jsonify(
                    {"error": "This student group already has a lecture at that time."}
                ),
                409,
            )

        if entry.lecturer_id is not None and other.lecturer_id == entry.lecturer_id:
            return (
                jsonify({"error": "This lecturer already has a lecture at that time."}),
                409,
            )

        if other.venue_id == entry.venue_id:
            return (
                jsonify({"error": "This venue is already occupied at that time."}),
                409,
            )

    entry.day = day
    entry.start_time = start_time
    entry.end_time = end_time

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not update timetable entry."}), 500

    return jsonify({"message": "Timetable entry updated successfully."})


@app.delete("/api/timetables/<int:entry_id>")
def delete_timetable_entry(entry_id):
    entry = db.session.get(TimetableEntry, entry_id)

    if entry is None:
        return jsonify({"error": "Timetable entry not found."}), 404

    # Require the selected institution ID.
    raw_institution_id = request.args.get("institution_id")

    try:
        institution_id = int(raw_institution_id)
    except (ValueError, TypeError):
        return jsonify({"error": "A valid institution_id is required."}), 400

    # Prevent deleting entries belonging to another institution.
    if entry.institution_id != institution_id:
        return (
            jsonify(
                {
                    "error": "You cannot delete an entry belonging to another institution."
                }
            ),
            403,
        )

    try:
        db.session.delete(entry)
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Timetable entry deletion failed")
        return jsonify({"error": "Could not delete timetable entry."}), 500

    return jsonify({"message": "Timetable entry deleted successfully."})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
