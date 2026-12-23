from flask import Flask, jsonify, request, g
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from pathlib import Path
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from werkzeug.security import check_password_hash, generate_password_hash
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


# =========================
# HELPER FUNCTIONS
# =========================


def normalize_text(value):
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def normalize_level(value):
    text = normalize_text(value)
    return re.sub(r"\s*level$", "", text)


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

    return jsonify(
        [
            {
                "id": i.id,
                "name": i.name,
                "institution_type": i.institution_type,
                "location": i.location,
                "email": i.email,
                "created_at": i.created_at.isoformat() if i.created_at else None,
                "is_active": i.is_active,
            }
            for i in institutions
        ]
    )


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
        name=name,
        institution_type=institution_type,
        location=location or None,
        email=email or None,
    )

    db.session.add(institution)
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


# =========================
# TIMETABLE GENERATOR
# =========================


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

        valid_days = {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday"}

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
        if entry.start_time < "08:00" or entry.end_time > "18:00":
            return (
                jsonify(
                    {
                        "error": f"Existing timetable entry {entry.id} is outside the permitted scheduling hours (08:00–18:00)."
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

    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    start_hours = range(8, 18)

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
    target_day_load = (
        required_schedule_count + len(days) - 1
    ) // len(days)

    def place(index):
        if index == len(assignments):
            return True

        group, course = assignments[index]
        duration = course.duration

        ordered_days = sorted(days, key=lambda d: (day_load[d], d))

        for day in ordered_days:
            if day_load[day] >= target_day_load:
                continue

            for start in start_hours:

                end = start + duration

                if end > 18:
                    continue

                start_time = f"{start:02d}:00"
                end_time = f"{end:02d}:00"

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
                    continue

                g_key = (group.id, day)
                l_key = (course.lecturer_id, day)

                if not free(group_busy, g_key, start_time, end_time):
                    continue

                if not free(lecturer_busy, l_key, start_time, end_time):
                    continue

                suitable = sorted(
                    [v for v in venues if v.capacity >= group.student_count],
                    key=lambda v: v.capacity,
                )

                for venue in suitable:

                    v_key = (venue.id, day)

                    if not free(venue_busy, v_key, start_time, end_time):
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
        return jsonify({"error": "No conflict-free timetable could be generated."}), 409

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


# =========================
# INITIALIZE DATABASE
# =========================

with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=True, port=5000)
