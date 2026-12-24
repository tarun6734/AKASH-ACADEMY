import os
import sqlite3
try:
    import psycopg
except ImportError:
    psycopg = None
try:
    import psycopg
except ImportError:
    psycopg = None
from functools import wraps
from datetime import date
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database" / "akash_academy.db"
UPLOAD_DIR = BASE_DIR / "uploads"
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "mp4", "txt", "doc", "docx", "ppt", "pptx"}


class NeonConnection:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, query, params=()):
        query = query.replace("?", "%s")
        return self.connection.execute(query, params)

    def commit(self):
        self.connection.commit()

    def rollback(self):
        self.connection.rollback()

    def close(self):
        self.connection.close()

class HybridRow(dict):
    def __getitem__(self, key):
        if isinstance(key, int):
            return tuple(self.values())[key]
        return super().__getitem__(key)


def hybrid_row(cursor, row):
    return HybridRow({
        column.name: value
        for column, value in zip(cursor.description, row)
    })

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-development-key-before-deployment")
app.config["MAX_CONTENT_LENGTH"] = 30 * 1024 * 1024
app.config["UPLOAD_FOLDER"] = str(UPLOAD_DIR)

DB_PATH.parent.mkdir(exist_ok=True)
UPLOAD_DIR.mkdir(exist_ok=True)

def get_db():
    if "db" not in g:
        database_url = os.environ.get("DATABASE_URL")

        print("DATABASE MODE: NEON")
        if database_url and psycopg is not None:
            connection = psycopg.connect(
                database_url,
                row_factory=hybrid_row
            )
            g.db = NeonConnection(connection)

        else:
            print("DATABASE MODE: SQLITE")
            g.db = sqlite3.connect(DB_PATH)
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")

    return g.db
@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db():
    database_url = os.environ.get("DATABASE_URL")

    if database_url and psycopg is not None:
        db = psycopg.connect(database_url)
        try:
            db.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('admin','teacher','student')),
                    full_name TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS students (
                    id SERIAL PRIMARY KEY,
                    name TEXT NOT NULL,
                    class_name TEXT NOT NULL,
                    phone TEXT,
                    guardian TEXT,
                    joined_on DATE DEFAULT CURRENT_DATE,
                    user_id INTEGER UNIQUE REFERENCES users(id) ON DELETE SET NULL
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS attendance (
                    id SERIAL PRIMARY KEY,
                    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
                    attendance_date DATE NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('Present','Absent')),
                    UNIQUE(student_id, attendance_date)
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS fees (
                    id SERIAL PRIMARY KEY,
                    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
                    amount DOUBLE PRECISION NOT NULL,
                    paid_on DATE DEFAULT CURRENT_DATE,
                    note TEXT
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS resources (
                    id SERIAL PRIMARY KEY,
                    title TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    uploaded_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS announcements (
                    id SERIAL PRIMARY KEY,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            db.commit()
        finally:
            db.close()

    else:
        db = sqlite3.connect(DB_PATH)
        try:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('admin','teacher','student')),
                    full_name TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    class_name TEXT NOT NULL,
                    phone TEXT,
                    guardian TEXT,
                    joined_on TEXT DEFAULT CURRENT_DATE,
                    user_id INTEGER UNIQUE,
                    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE SET NULL
                );
                CREATE TABLE IF NOT EXISTS attendance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    attendance_date TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('Present','Absent')),
                    UNIQUE(student_id, attendance_date),
                    FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS fees (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    amount REAL NOT NULL,
                    paid_on TEXT DEFAULT CURRENT_DATE,
                    note TEXT,
                    FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS resources (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    uploaded_by INTEGER,
                    uploaded_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(uploaded_by) REFERENCES users(id) ON DELETE SET NULL
                );
                CREATE TABLE IF NOT EXISTS announcements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
            """)
            db.commit()
        finally:
            db.close()

init_db()

def login_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            if roles and session.get("role") not in roles:
                flash("You do not have permission to view that page.", "error")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)
        return wrapped
    return decorator

@app.context_processor
def inject_globals():
    return {"academy_name": "AKASH ACADEMY", "current_year": date.today().year}

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    db = get_db()
    has_admin = db.execute("SELECT 1 FROM users WHERE role='admin' LIMIT 1").fetchone()
    return redirect(url_for("login" if has_admin else "setup"))

@app.route("/setup", methods=["GET", "POST"])
def setup():
    db = get_db()
    exists = db.execute("SELECT 1 FROM users WHERE role='admin' LIMIT 1").fetchone()
    if exists:
        flash("Initial setup is already complete. Please sign in.", "info")
        return redirect(url_for("login"))
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not name or not username or len(password) < 8:
            flash("Enter your name and username. Password must be at least 8 characters.", "error")
        else:
            try:
                db.execute("INSERT INTO users (username,password_hash,role,full_name) VALUES (?,?,?,?)",
                           (username, generate_password_hash(password), "admin", name))
                db.commit()
                flash("Admin account created. Please sign in.", "success")
                return redirect(url_for("login"))
            except (sqlite3.IntegrityError, psycopg.IntegrityError):
                flash("That username is already in use.", "error")
    return render_template("setup.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session.update(user_id=user["id"], username=user["username"],
                           full_name=user["full_name"], role=user["role"])
            return redirect(url_for("dashboard"))
        flash("Incorrect username or password.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have signed out.", "info")
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required()
def dashboard():
    db = get_db()
    stats = {
        "students": db.execute("SELECT COUNT(*) FROM students").fetchone()[0],
        "teachers": db.execute("SELECT COUNT(*) FROM users WHERE role='teacher'").fetchone()[0],
        "today_present": db.execute("SELECT COUNT(*) FROM attendance WHERE attendance_date=? AND status='Present'", (date.today().isoformat(),)).fetchone()[0],
        "fees": db.execute("SELECT COALESCE(SUM(amount),0) FROM fees").fetchone()[0],
        "resources": db.execute("SELECT COUNT(*) FROM resources").fetchone()[0],
        "announcements": db.execute("SELECT COUNT(*) FROM announcements").fetchone()[0],
    }
    announcements = db.execute("SELECT * FROM announcements ORDER BY id DESC LIMIT 5").fetchall()
    return render_template("dashboard.html", stats=stats, announcements=announcements)

@app.route("/students", methods=["GET", "POST"])
@login_required("admin", "teacher")
def students():
    db = get_db()

    if request.method == "POST":
        if session["role"] != "admin":
            flash("Only an admin can add students.", "error")
            return redirect(url_for("students"))

        name = request.form.get("name", "").strip()
        class_name = request.form.get("class_name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        phone = request.form.get("phone", "").strip()
        guardian = request.form.get("guardian", "").strip()

        if not name or not class_name or not username or len(password) < 8:
            flash("Fill all required fields. Student password must be at least 8 characters.", "error")
        else:
            try:
                cur = db.execute(
                    "INSERT INTO users(username,password_hash,role,full_name) VALUES(?,?,?,?) RETURNING id",
                    (username, generate_password_hash(password), "student", name)
                )
                new_user_id = cur.fetchone()["id"]

                db.execute(
                    "INSERT INTO students(name,class_name,phone,guardian,user_id) VALUES(?,?,?,?,?)",
                    (name, class_name, phone, guardian, new_user_id)
                )

                db.commit()
                flash("Student account created successfully.", "success")
                return redirect(url_for("students"))

            except (sqlite3.IntegrityError, psycopg.IntegrityError):
                db.rollback()
                flash("That login username is already in use.", "error")

    rows = db.execute("SELECT * FROM students ORDER BY name").fetchall()
    return render_template("students.html", students=rows)

@app.route("/attendance", methods=["GET", "POST"])
@login_required("admin", "teacher")
def attendance():
    db = get_db()
    selected_date = request.values.get("attendance_date", date.today().isoformat())
    if request.method == "POST":
        for student in db.execute("SELECT id FROM students").fetchall():
            status = request.form.get(f"student_{student['id']}", "Absent")
            db.execute("""INSERT INTO attendance(student_id,attendance_date,status) VALUES(?,?,?)
                          ON CONFLICT(student_id,attendance_date) DO UPDATE SET status=excluded.status""",
                       (student["id"], selected_date, status))
        db.commit()
        flash("Attendance saved.", "success")
    rows = db.execute("""SELECT s.*, a.status FROM students s
                         LEFT JOIN attendance a ON a.student_id=s.id AND a.attendance_date=?
                         ORDER BY s.name""", (selected_date,)).fetchall()
    return render_template("attendance.html", students=rows, selected_date=selected_date)

@app.route("/fees", methods=["GET", "POST"])
@login_required("admin", "teacher")
def fees():
    db = get_db()
    if request.method == "POST":
        try:
            student_id = int(request.form["student_id"])
            amount = float(request.form["amount"])
            if amount <= 0:
                raise ValueError()
            db.execute("INSERT INTO fees(student_id,amount,paid_on,note) VALUES(?,?,?,?)",
                       (student_id, amount, request.form.get("paid_on") or date.today().isoformat(),
                        request.form.get("note", "").strip()))
            db.commit()
            flash("Fee payment recorded.", "success")
            return redirect(url_for("fees"))
        except (ValueError, KeyError):
            flash("Enter a valid student and positive amount.", "error")
    students_list = db.execute("SELECT id,name,class_name FROM students ORDER BY name").fetchall()
    rows = db.execute("""SELECT f.*,s.name,s.class_name FROM fees f
                         JOIN students s ON s.id=f.student_id ORDER BY f.paid_on DESC,f.id DESC""").fetchall()
    total = db.execute("SELECT COALESCE(SUM(amount),0) FROM fees").fetchone()[0]
    return render_template("fees.html", students=students_list, fees=rows, total=total)

@app.route("/learning", methods=["GET", "POST"])
@login_required()
def learning():
    db = get_db()
    if request.method == "POST":
        if session["role"] not in ("admin", "teacher"):
            flash("Only teachers and admins can upload materials.", "error")
            return redirect(url_for("learning"))
        file = request.files.get("file")
        title = request.form.get("title", "").strip()
        if not file or not file.filename or not title:
            flash("Enter a title and choose a file.", "error")
        elif "." not in file.filename or file.filename.rsplit(".", 1)[1].lower() not in ALLOWED_EXTENSIONS:
            flash("That file type is not allowed.", "error")
        else:
            safe_name = secure_filename(file.filename)
            stored_name = f"{date.today().strftime('%Y%m%d')}_{os.urandom(4).hex()}_{safe_name}"
            file.save(UPLOAD_DIR / stored_name)
            db.execute("INSERT INTO resources(title,filename,uploaded_by) VALUES(?,?,?)",
                       (title, stored_name, session["user_id"]))
            db.commit()
            flash("Learning material uploaded.", "success")
            return redirect(url_for("learning"))
    if session["role"] == "student":
        rows = db.execute("SELECT * FROM resources ORDER BY id DESC").fetchall()
    else:
        rows = db.execute("SELECT * FROM resources ORDER BY id DESC").fetchall()
    return render_template("learning.html", resources=rows)

@app.route("/uploads/<path:filename>")
@login_required()
def download_upload(filename):
    from flask import send_from_directory
    return send_from_directory(UPLOAD_DIR, filename, as_attachment=True)

@app.route("/announcements", methods=["GET", "POST"])
@login_required()
def announcements():
    db = get_db()
    if request.method == "POST":
        if session["role"] not in ("admin", "teacher"):
            flash("Only teachers and admins can post announcements.", "error")
        else:
            title = request.form.get("title", "").strip()
            message = request.form.get("message", "").strip()
            if title and message:
                db.execute("INSERT INTO announcements(title,message) VALUES(?,?)", (title, message))
                db.commit()
                flash("Announcement published.", "success")
                return redirect(url_for("announcements"))
            flash("Enter both a title and message.", "error")
    rows = db.execute("SELECT * FROM announcements ORDER BY id DESC").fetchall()
    return render_template("announcements.html", announcements=rows)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
