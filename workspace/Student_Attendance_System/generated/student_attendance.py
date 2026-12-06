"""
Premium Student Attendance Management System.
A professional Streamlit-based application for student registration,
teacher login, attendance marking, and attendance reports with
persistent SQLite storage.
"""

import hashlib
import os
import sqlite3
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import plotly.express as pdx

# 🎨 Premium Design Constants
COLOR_PALETTE = {
    "navy": "#1e2a47",
    "indigo": "#2c3e6b",
    "light_indigo": "#3a4b7e",
    "white": "#ffffff",
    "gray_light": "#f0f2f5",
    "gray_medium": "#8d92ac",
    "gray_dark": "#2d3344",
    "green_success": "#27ae60",
    "orange_warning": "#e67e22",
    "red_error": "#c0392b",
    "border": "#d5d8dc",
}

# 📁 Database path (persistent inside project workspace)
DB_PATH = Path("workspace/Student_Attendance_System/attendance.db")


# 🔐 Authentication Functions
def hash_password(password: str) -> str:
    """Hash a password using SHA-256 with a random salt."""
    salt = os.urandom(16).hex()
    return hashlib.sha256((password + salt).encode()).hexdigest() + "|" + salt


def verify_password(stored_password: str, provided_password: str) -> bool:
    """Verify a password against its stored hash."""
    try:
        stored_hash, salt = stored_password.split("|")
        return stored_hash == hashlib.sha256((provided_password + salt).encode()).hexdigest()
    except ValueError:
        return False


# 🗄️ Database Functions
def get_db() -> sqlite3.Connection:
    """Get a database connection, creating tables if needed."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS teachers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_text_id TEXT NOT NULL,
            teacher_username TEXT NOT NULL,
            attendance_date DATE NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('present', 'absent', 'late')),
            marked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(student_text_id, attendance_date),
            FOREIGN KEY (student_text_id) REFERENCES students(student_id)
        );
    """)
    conn.commit()
    return conn


# ✅ CLI Helper Functions
def cli_menu() -> None:
    """Display the CLI menu."""
    print("\n" + "=" * 50)
    print("Student Attendance Management System")
    print("=" * 50)
    print("1. Teacher Login")
    print("2. Register Student")
    print("3. Mark Attendance")
    print("4. View Attendance Reports")
    print("5. Exit")
    print("=" * 50)


def cli_teacher_login(conn: sqlite3.Connection) -> str | None:
    """Teacher login flow."""
    username = input("Teacher username: ").strip()
    password = input("Password: ").strip()

    cursor = conn.execute("SELECT password_hash FROM teachers WHERE username = ?", (username,))
    row = cursor.fetchone()

    if row and verify_password(stored_password=row[0], provided_password=password):
        print(f"\u2705 Welcome, Teacher {username}!")
        return username
    else:
        print("\u2749 Invalid credentials")
        return None


def cli_register_student(conn: sqlite3.Connection) -> None:
    """Register a new student."""
    student_id = input("Enter student ID: ").strip()
    name = input("Enter student name: ").strip()

    if not student_id or not name:
        print("\u2749 Student ID and name are required")
        return

    try:
        conn.execute("INSERT INTO students (student_id, name) VALUES (?, ?)", (student_id, name))
        conn.commit()
        print(f"\u2705 Student registered: {name} (ID: {student_id})")
    except sqlite3.IntegrityError:
        print(f"\u2749 Student ID '{student_id}' already exists")


def cli_mark_attendance(conn: sqlite3.Connection, teacher_username: str) -> None:
    """Mark attendance for a student."""
    student_id = input("Enter student ID: ").strip()
    date_str = input("Enter date (YYYY-MM-DD) or press Enter for today: ").strip()
    if not date_str:
        date_str = date.today().isoformat()

    try:
        datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        print("\u2749 Invalid date format. Use YYYY-MM-DD")
        return

    print("Status options: present, absent, late")
    status = input("Enter status: ").strip().lower()
    if status not in ("present", "absent", "late"):
        print("\u2749 Invalid status. Choose from: present, absent, late")
        return

    try:
        conn.execute(
            "INSERT INTO attendance (student_text_id, teacher_username, attendance_date, status) "
            "VALUES (?, ?, ?, ?)",
            (student_id, teacher_username, date_str, status),
        )
        conn.commit()
        print(f"\u2705 Attendance marked: Student {student_id}, {date_str}, {status}")
    except sqlite3.IntegrityError as e:
        print(f"\u2749 {e}")


def cli_view_reports(conn: sqlite3.Connection) -> None:
    """View attendance reports."""
    print("\nAttendance Reports")
    print("1. By student")
    print("2. By date")
    print("3. By student and date")

    choice = input("Choose option: ").strip()

    if choice == "1":
        student_id = input("Enter student ID: ").strip()
        cursor = conn.execute(
            "SELECT a.attendance_date, a.status, s.name "
            "FROM attendance a "
            "JOIN students s ON a.student_text_id = s.student_id "
            "WHERE a.student_text_id = ? "
            "ORDER BY a.attendance_date DESC",
            (student_id,),
        )
        rows = cursor.fetchall()
        if rows:
            for row in rows:
                print(f"  Date: {row[0]}, Student: {row[2]}, Status: {row[1]}")
        else:
            print(f"\u2749 No attendance records for student ID: {student_id}")

    elif choice == "2":
        date_str = input("Enter date (YYYY-MM-DD): ").strip()
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            print("\u2749 Invalid date format")
            return
        cursor = conn.execute(
            "SELECT a.student_text_id, s.name, a.status "
            "FROM attendance a "
            "JOIN students s ON a.student_text_id = s.student_id "
            "WHERE a.attendance_date = ?",
            (date_str,),
        )
        rows = cursor.fetchall()
        if rows:
            print(f"\nAttendance for {date_str}:")
            for row in rows:
                print(f"  Student ID: {row[0]} ({row[1]}): {row[2]}")
        else:
            print(f"\u2749 No attendance records for date: {date_str}")

    elif choice == "3":
        student_id = input("Enter student ID: ").strip()
        date_str = input("Enter date (YYYY-MM-DD): ").strip()
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            print("\u2749 Invalid date format")
            return
        cursor = conn.execute(
            "SELECT a.status, a.marked_at "
            "FROM attendance a "
            "WHERE a.student_text_id = ? AND a.attendance_date = ?",
            (student_id, date_str),
        )
        rows = cursor.fetchall()
        if rows:
            for row in rows:
                print(f"  Status: {row[0]}, Marked at: {row[1]}")
        else:
            print(f"\u2749 No attendance record for student {student_id} on {date_str}")


# 🎨 Premium CSS Styling
def apply_premium_css() -> None:
    """Apply premium CSS styling for the dashboard."""
    st.markdown(
        f"""
        <style>
            :root {{
                --navy: {COLOR_PALETTE["navy"]};
                --indigo: {COLOR_PALETTE["indigo"]};
                --light-indigo: {COLOR_PALETTE["light_indigo"]};
                --white: {COLOR_PALETTE["white"]};
                --gray-light: {COLOR_PALETTE["gray_light"]};
                --gray-medium: {COLOR_PALETTE["gray_medium"]};
                --gray-dark: {COLOR_PALETTE["gray_dark"]};
                --green-success: {COLOR_PALETTE["green_success"]};
                --orange-warning: {COLOR_PALETTE["orange_warning"]};
                --red-error: {COLOR_PALETTE["red_error"]};
                --border: {COLOR_PALETTE["border"]};
            }}

            .main .block-container {{
                padding-top: 2rem;
                padding-bottom: 2rem;
                max-width: 1200px;
            }}

            /* Sidebar styling */
            [data-testid="stSidebar"] {{
                background: var(--navy);
                color: var(--white);
            }}

            [data-testid="stSidebar"] .css-1d3-mls {{
                color: var(--white);
            }}

            [data-testid="stSidebar"] label {{
                color: var(--white) !important;
            }}

            [data-testid="stSidebar"] .css-1cqr52j {{
                background: var(--indigo);
            }}

            /* Main content area */
            .main {{
                background: var(--gray-light);
            }}

            .card {{
                background: var(--white);
                border-radius: 10px;
                padding: 1.5rem;
                box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
                margin-bottom: 1rem;
            }}

            .metric-card {{
                background: var(--white);
                border-radius: 10px;
                padding: 1rem;
                text-align: center;
                border: 1px solid var(--border);
                transition: transform 0.2s;
            }}

            .metric-card:hover {{
                transform: translateY(-2px);
            }}

            .metric-value {{
                font-size: 2.2rem;
                font-weight: 600;
                color: var(--navy);
            }}

            .metric-label {{
                font-size: 0.875rem;
                color: var(--gray-dark);
                margin-top: 0.25rem;
            }}

            /* Navigation buttons */
            .nav-button > button {{
                background: var(--indigo);
                color: var(--white);
                border: none;
                border-radius: 6px;
                padding: 0.5rem 1rem;
                margin: 0.25rem 0;
                width: 100%;
                font-size: 0.9rem;
                transition: background 0.2s;
            }}

            .nav-button > button:hover {{
                background: var(--navy);
            }}

            .stButton > button {{
                border-radius: 6px;
                height: 38px;
                transition: all 0.2s;
            }}

            .stSelectbox > div > div {{
                border-radius: 6px;
                border: 1px solid var(--border);
            }}

            .stTextInput > div > div > input {{
                border-radius: 6px;
                border: 1px solid var(--border);
            }}

            .stAlert > div {{
                border-radius: 6px;
            }}

            .stDataFrame {{
                border: 1px solid var(--border);
                border-radius: 6px;
            }}

            h1, h2, h3 {{
                color: var(--navy);
            }}
        </style>""",
        unsafe_allow_html=True,
    )


# 👤 Authentication State Management
def init_auth_state() -> None:
    """Initialize authentication state in session."""
    if "teacher_logged_in" not in st.session_state:
        st.session_state.teacher_logged_in = False
        st.session_state.teacher_username = None


# 📊 Database Functions
def get_db() -> sqlite3.Connection:
    """Get a database connection, creating tables if needed."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS teachers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_text_id TEXT NOT NULL,
            teacher_username TEXT NOT NULL,
            attendance_date DATE NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('present', 'absent', 'late')),
            marked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(student_text_id, attendance_date),
            FOREIGN KEY (student_text_id) REFERENCES students(student_id)
        );
    """)
    conn.commit()
    return conn


def fetch_all_students(conn: sqlite3.Connection) -> list[dict]:
    """Fetch all students from the database."""
    cursor = conn.execute("SELECT student_id, name FROM students ORDER BY name")
    return [{"student_id": row[0], "name": row[1]} for row in cursor.fetchall()]


def fetch_all_teachers(conn: sqlite3.Connection) -> list[dict]:
    """Fetch all teachers from the database."""
    cursor = conn.execute("SELECT username, created_at FROM teachers")
    return [{"username": row[0], "created_at": str(row[1])} for row in cursor.fetchall()]


def fetch_attendance_by_date(conn: sqlite3.Connection, date_str: str) -> list[dict]:
    """Fetch attendance records for a specific date."""
    cursor = conn.execute(
        """
        SELECT a.student_text_id, s.name, a.status, a.marked_at
        FROM attendance a
        JOIN students s ON a.student_text_id = s.student_id
        WHERE a.attendance_date = ?
        ORDER BY s.name
    """,
        (date_str,),
    )
    return [
        {"student_id": row[0], "name": row[1], "status": row[2], "marked_at": str(row[3])}
        for row in cursor.fetchall()
    ]


def fetch_daily_attendance_stats(conn: sqlite3.Connection, date_str: str) -> dict:
    """Fetch attendance statistics for a specific date."""
    cursor = conn.execute(
        """
        SELECT status, COUNT(*) as count
        FROM attendance
        WHERE attendance_date = ?
        GROUP BY status
    """,
        (date_str,),
    )
    rows = cursor.fetchall()
    stats = {"present": 0, "absent": 0, "late": 0}
    for row in rows:
        stats[row[0]] = row[1]
    return stats


def fetch_attendance_by_student(conn: sqlite3.Connection, student_id: str) -> list[dict]:
    """Fetch attendance history for a specific student."""
    cursor = conn.execute(
        """
        SELECT a.attendance_date, a.status
        FROM attendance a
        WHERE a.student_text_id = ?
        ORDER BY a.attendance_date DESC
    """,
        (student_id,),
    )
    return [
        {"date": str(row[0]), "status": row[1]} for row in cursor.fetchall()
    ]


def fetch_recent_attendance(conn: sqlite3.Connection, limit: int = 10) -> list[dict]:
    """Fetch recent attendance records."""
    cursor = conn.execute(
        """
        SELECT a.attendance_date, s.name, a.status
        FROM attendance a
        JOIN students s ON a.student_text_id = s.student_id
        ORDER BY a.marked_at DESC
        LIMIT ?
    """,
        (limit,),
    )
    return [
        {"date": str(row[0]), "student_name": row[1], "status": row[2]} for row in cursor.fetchall()
    ]


def export_attendance_to_csv(conn: sqlite3.Connection, date_str: str | None = None) -> str:
    """Export attendance data to CSV format."""
    if date_str:
        cursor = conn.execute(
            """
            SELECT a.student_text_id, s.name, a.status, a.attendance_date
            FROM attendance a
            JOIN students s ON a.student_text_id = s.student_id
            WHERE a.attendance_date = ?
            ORDER BY s.name
        """,
            (date_str,),
        )
    else:
        cursor = conn.execute(
            """
            SELECT a.student_text_id, s.name, a.status, a.attendance_date
            FROM attendance a
            JOIN students s ON a.student_text_id = s.student_id
            ORDER BY s.name
        """
        )
    rows = cursor.fetchall()
    lines = ["student_id,name,status,date"]
    for row in rows:
        lines.append(f'{row[0]},{row[1]},{row[2]},{row[3]}')
    return "\n".join(lines)


# 📊 Dashboard Helper Functions
def compute_attendance_percentages(conn: sqlite3.Connection, date_str: str | None = None) -> dict:
    """Compute attendance percentages."""
    if date_str:
        cursor = conn.execute(
            """
            SELECT status, COUNT(*) as count
            FROM attendance
            WHERE attendance_date = ?
            GROUP BY status
        """,
            (date_str,),
        )
    else:
        cursor = conn.execute(
            """
            SELECT status, COUNT(*) as count
            FROM attendance
        """
        )
    total = sum(row[1] for row in cursor.fetchall())
    if total == 0:
        return {"present": 0, "absent": 0, "late": 0, "overall": 0}
    present = cursor.fetchone()[1] if date_str else 0
    # Re-fetch for accuracy
    if date_str:
        cursor = conn.execute(
            "SELECT status, COUNT(*) FROM attendance WHERE attendance_date = ? GROUP BY status",
            (date_str,),
        )
        present = sum(row[1] for row in cursor.fetchall() if row[0] == "present")
        absent = sum(row[1] for row in cursor.fetchall() if row[0] == "absent")
        late = sum(row[1] for row in cursor.fetchall() if row[0] == "late")
    else:
        # Get all data
        cursor = conn.execute("SELECT status, COUNT(*) FROM attendance GROUP BY status")
        rows = cursor.fetchall()
        present = sum(row[1] for row in rows if row[0] == "present")
        absent = sum(row[1] for row in rows if row[0] == "absent")
        late = sum(row[1] for row in rows if row[0] == "late")

    return {
        "present": present,
        "absent": absent,
        "late": late,
        "overall": total,
        "percentage_present": round(present / total * 100, 1) if total > 0 else 0,
    }


# 📅 Date Helpers
def get_today_str() -> str:
    """Get today's date as string."""
    return date.today().isoformat()


# ---------------------- PAGE FUNCTIONS ----------------------


def render_header() -> None:
    """Render the premium header."""
    st.markdown(
        """
        <div style="text-align: center; padding: 1rem 0; margin-bottom: 1rem;">
            <h1 style="color: var(--navy); font-size: 2.2rem; font-weight: 700; margin-bottom: 0.25rem;">
                Student Attendance Management
            </h1>
            <p style="color: var(--gray-medium); font-size: 0.9rem;">
                Professional Education SaaS Platform
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar() -> str | None:
    """Render the sidebar navigation and return the selected page."""
    st.sidebar.markdown(
        """
        <div style="text-align: center; padding: 1rem 0;">
            <h3 style="color: var(--white); margin-bottom: 1.5rem;">Navigation</h3>
        </div>
        """,
        unsafe_allow_html=True,
    )

    pages = {
        "📊 Dashboard": "dashboard",
        "👨‍🎓 Student Management": "students",
        "👩‍🏫 Teacher Login": "teacher",
        "📅 Mark Attendance": "attendance",
        "📊 Attendance Reports": "reports",
        "⚙️ Settings": "settings",
    }

    selected = st.sidebar.radio(
        "Menu",
        options=list(pages.keys()),
        format_func=lambda x: pages[x],
        label_visibility="hidden",
    )
    return pages.get(selected)


def render_dashboard_page(conn: sqlite3.Connection) -> None:
    """Render the Dashboard page."""
    st.markdown("## 📊 Dashboard")

    # Compute statistics
    stats = compute_attendance_percentages(conn)

    # Key metrics row
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.markdown(
            f"""
            <div class="card">
                <div class="metric-value">{st.session_state.get('total_students', 0)}</div>
                <div class="metric-label">Total Students</div>
            </div>""",
            unsafe_allow_html=True,
        )

    with col2:
        st.markdown(
            f"""
            <div class="card">
                <div class="metric-value">{st.session_state.get('total_teachers', 0)}</div>
                <div class="metric-label">Total Teachers</div>
            </div>""",
            unsafe_allow_html=True,
        )

    with col3:
        st.markdown(
            f"""
            <div class="card">
                <div class="metric-value">{stats['overall']}</div>
                <div class="metric-label">Total Attendance Records</div>
            </div>""",
            unsafe_allow_html=True,
        )

    with col4:
        st.markdown(
            f"""
            <div class="card">
                <div class="metric-value">{stats['percentage_present']}%</div>
                <div class="metric-label">Attendance Rate</div>
            </div>""",
            unsafe_allow_html=True,
        )

    st.markdown("---")

    # Recent attendance activity
    st.subheader("Recent Attendance Activity")
    recent = fetch_recent_attendance(conn, limit=5)
    if recent:
        for item in recent:
            status_emoji = {"present": "✅", "absent": "❌", "late": "⏰"}.get(item["status"], "•")
            st.write(f"  {status_emoji} **{item['student_name']}** on {item['date']} - {item['status']}")
    else:
        st.info("No attendance records yet.")

    st.markdown("---")

    # Attendance trend chart
    st.subheader("Attendance Trend")
    today_str = get_today_str()
    stats_today = fetch_daily_attendance_stats(conn, today_str)
    fig = pdx.bar_pie(
        {"Present": stats_today["present"], "Absent": stats_today["absent"], "Late": stats_today["late"]},
        title="Today's Attendance Distribution",
    )
    st.plotly_chart(fig, use_container_width=True)


def render_student_management_page(conn: sqlite3.Connection) -> None:
    """Render the Student Management page."""
    st.markdown("## 👨‍🎓 Student Management")

    # Form for registering a new student
    with st.form("student_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            student_id = st.text_input("Student ID (unique)", placeholder="e.g., S001")
        with col2:
            student_name = st.text_input("Student Name", placeholder="e.g., Alice Johnson")

        submitted = st.form_submit_button("📝 Register Student", use_container_width=True)

        if submitted:
            if not student_id or not student_name:
                st.error("⚠ Student ID and name are required")
            else:
                # Check for duplicate
                existing = [s["student_id"] for s in fetch_all_students(conn)]
                if student_id in existing:
                    st.error(f"⚠ Student ID '{student_id}' already exists. Please use a unique ID.")
                else:
                    conn.execute(
                        "INSERT INTO students (student_id, name) VALUES (?, ?)",
                        (student_id, student_name),
                    )
                    conn.commit()
                    st.success(f"✅ Student registered: {student_name} (ID: {student_id})")
                    st.rerun()

    st.markdown("### 📚 Registered Students")
    students = fetch_all_students(conn)
    if students:
        student_df = pd.DataFrame(students, columns=["Student ID", "Name"])
        st.dataframe(student_df, use_container_width=True, height=300)
    else:
        st.info("No students registered yet.")

    st.markdown("### 🔍 Search Students")
    search_id = st.text_input("Search by Student ID", placeholder="Enter student ID")
    if search_id:
        matching = [s for s in fetch_all_students(conn) if search_id in s["student_id"]]
        if matching:
            st.write(f"Found {len(matching)} matching student(s):")
            for s in matching:
                st.write(f"  • {s['name']} ({s['student_id']})")
        else:
            st.info("No students match your search criteria.")


def render_teacher_login_page(conn: sqlite3.Connection) -> str | None:
    """Render the Teacher Login page. Returns teacher username if login successful."""
    st.markdown("## 👩‍🏫 Teacher Login")

    with st.form("teacher_login_form", clear_on_submit=False):
        st.markdown("### Please sign in to access the application")
        username = st.text_input("Username")
        password = st.password_input("Password")
        login_button = st.form_submit_button("🔑 Sign In", use_container_width=True)

        if login_button:
            # Verify credentials
            cursor = conn.execute("SELECT password_hash FROM teachers WHERE username = ?", (username,))
            row = cursor.fetchone()

            if row and verify_password(stored_password=row[0], provided_password=password):
                st.session_state.teacher_logged_in = True
                st.session_state.teacher_username = username
                st.success(f"✅ Welcome, {username}!")
                st.rerun()
            else:
                st.error("❌ Invalid credentials. Please check your username and password.")

    # Show teacher identity if logged in
    if st.session_state.get("teacher_logged_in"):
        st.info(f"👨‍🏫 Logged in as: **{st.session_state.teacher_username}**")
        if st.button("🚪 Log Out", use_container_width=True):
            st.session_state.teacher_logged_in = False
            st.session_state.teacher_username = None
            st.rerun()


def render_mark_attendance_page(conn: sqlite3.Connection) -> None:
    """Render the Mark Attendance page."""
    st.markdown("## 📅 Mark Attendance")

    # Teacher login check
    if not st.session_state.get("teacher_logged_in"):
        st.warning("⚠ Please log in as a teacher first.")
        if st.button("👨‍🏫 Go to Teacher Login"):
            st.rerun()
        return

    # Date selection
    today_str = get_today_str()
    st.date_input("Select Date", value=date.today())
    date_str = today_str  # Default to today

    # Student selection
    students = fetch_all_students(conn)
    student_options = {s["student_id"]: s["name"] for s in students}

    col1, col2 = st.columns([2, 1])

    with col1:
        st.markdown("### Student Selection")
        selected_student_id = st.selectbox(
            "Select Student",
            options=list(student_options.keys()) if student_options else [],
            format_func=lambda x: student_options.get(x, x) if x else "",
            placeholder="Select a student",
        )

    with col2:
        st.markdown("### Attendance Status")
        status = st.radio(
            "Status",
            options=["present", "absent", "late"],
            format_func=lambda x: {"present": "✅ Present", "absent": "❌ Absent", "late": "⏰ Late"}[x],
        )

    # Mark attendance button
    if st.button("💾 Mark Attendance", use_container_width=True):
        if not selected_student_id:
            st.error("⚠ Please select a student.")
        else:
            # Check for duplicate
            existing = conn.execute(
                "SELECT id FROM attendance WHERE student_text_id = ? AND attendance_date = ?",
                (selected_student_id, date_str),
            ).fetchone()

            if existing:
                st.warning(f"⚠ Attendance already recorded for {selected_student_id} on {date_str}.")
            else:
                conn.execute(
                    "INSERT INTO attendance (student_text_id, teacher_username, attendance_date, status) "
                    "VALUES (?, ?, ?, ?)",
                    (
                        selected_student_id,
                        st.session_state.teacher_username,
                        date_str,
                        status,
                    ),
                )
                conn.commit()
                st.success(
                    f"✅ Attendance marked: {selected_student_id} on {date_str} - {status}"
                )
                st.rerun()

    # Show attendance records for the selected date
    st.markdown("### 📋 Attendance Records for Today")
    records = fetch_attendance_by_date(conn, date_str)
    if records:
        record_df = pd.DataFrame(
            records, columns=["Student ID", "Student Name", "Status", "Marked At"]
        )
        st.dataframe(record_df, use_container_width=True, height=250)
    else:
        st.info("No attendance records for today.")


def render_attendance_reports_page(conn: sqlite3.Connection) -> None:
    """Render the Attendance Reports page."""
    st.markdown("## 📊 Attendance Reports")

    report_type = st.radio(
        "Report Type",
        options=["👨‍🎓 Individual Student", "📅 Daily Report", "📅 Date Range"],
    )

    if report_type == "👨‍🎓 Individual Student":
        student_id = st.text_input("Student ID", placeholder="e.g., S001")
        if st.button("📈 Generate Report", use_container_width=True):
            if not student_id:
                st.error("⚠ Please enter a student ID.")
            else:
                # Check if student exists
                students = fetch_all_students(conn)
                if not any(s["student_id"] == student_id for s in students):
                    st.error(f"⚠ Student ID '{student_id}' not found.")
                else:
                    # Fetch attendance history
                    history = fetch_attendance_by_student(conn, student_id)
                    if history:
                        st.write(f"### Attendance History for {student_id}")
                        df = pd.DataFrame(history, columns=["Date", "Status"])
                        st.dataframe(df, use_container_width=True)

                        # Summary stats
                        status_counts = {"present": 0, "absent": 0, "late": 0}
                        for row in history:
                            status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1
                        col1, col2, col3 = st.columns(3)
                        with col1:
                            st.metric("Present", status_counts["present"])
                        with col2:
                            st.metric("Absent", status_counts["absent"])
                        with col3:
                            st.metric("Late", status_counts["late"])
                        # Percentage
                        total = sum(status_counts.values())
                        if total > 0:
                            st.metric(
                                "Attendance Rate",
                                f"{round(status_counts['present'] / total * 100, 1)}%",
                            )
                    else:
                        st.info("No attendance records found for this student.")

    elif report_type == "📅 Daily Report":
        date_option = st.date_input("Select Date", value=date.today())
        date_str = date_option.isoformat()
        if st.button("📈 Generate Daily Report", use_container_width=True):
            records = fetch_attendance_by_date(conn, date_str)
            if records:
                st.write(f"### Attendance for {date_str}")
                df = pd.DataFrame(records, columns=["Student ID", "Student Name", "Status", "Marked At"])
                st.dataframe(df, use_container_width=True)

                # Breakdown
                status_counts = {"present": 0, "absent": 0, "late": 0}
                for row in records:
                    status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Present", status_counts["present"])
                with col2:
                    st.metric("Absent", status_counts["absent"])
                with col3:
                    st.metric("Late", status_counts["late"])

                # Download CSV button
                csv_data = export_attendance_to_csv(conn, date_str)
                st.download_button(
                    label="📥 Download CSV Report",
                    data=csv_data,
                    file_name=f"attendance_{date_str}.csv",
                    mime="text/csv",
                    use_container_width=True,
                )
            else:
                st.info(f"No attendance records found for {date_str}.")

    elif report_type == "📅 Date Range":
        col1, col2 = st.columns(2)
        with col1:
            start_date = st.date_input("Start Date", value=date.today())
        with col2:
            end_date = st.date_input("End Date", value=date.today())

        if st.button("📈 Generate Range Report", use_container_width=True):
            if start_date > end_date:
                st.error("⚠ Start date must be before end date.")
            else:
                # Fetch attendance in date range
                cursor = conn.execute(
                    """
                    SELECT a.student_text_id, s.name, a.status, a.attendance_date
                    FROM attendance a
                    JOIN students s ON a.student_text_id = s.student_id
                    WHERE a.attendance_date BETWEEN ? AND ?
                    ORDER BY a.attendance_date, s.name
                """,
                (
                    start_date.isoformat(),
                    end_date.isoformat(),
                ),
                )
                rows = cursor.fetchall()
                if rows:
                    df = pd.DataFrame(
                        rows,
                        columns=["Student ID", "Student Name", "Status", "Date"],
                    )
                    st.dataframe(df, use_container_width=True)

                    # Summary
                    status_counts = {"present": 0, "absent": 0, "late": 0}
                    for row in rows:
                        status_counts[row[2]] = status_counts.get(row[2], 0) + 1
                    total = len(rows)
                    st.metric("Total Records", total)
                    st.metric("Present", status_counts["present"])
                    st.metric("Absent", status_counts["absent"])
                    st.metric("Late", status_counts["late"])

                    # Download CSV
                    csv_data = export_attendance_to_csv(conn)
                    st.download_button(
                        label="📥 Download Full CSV Report",
                        data=csv_data,
                        file_name="attendance_full_report.csv",
                        mime="text/csv",
                        use_container_width=True,
                    )
                else:
                    st.info("No attendance records found in the selected date range.")


def render_settings_page(conn: sqlite3.Connection) -> None:
    """Render the Settings page."""
    st.markdown("## ⚙️ Settings")

    st.markdown("### 📋 Application Information")
    st.markdown(
        """
        <div class="card">
            <h4>Student Attendance Management System</h4>
            <p>Version 2.0 | Premium Education SaaS Platform</p>
            <p>Built with Streamlit & SQLite</p>
        </div>""",
        unsafe_allow_html=True,
    )

    st.markdown("### 👨‍🏫 Current Logged-In Teacher")
    if st.session_state.get("teacher_logged_in"):
        st.success(f"👨‍🏫 {st.session_state.teacher_username}")
    else:
        st.info("No teacher currently logged in.")

    st.markdown("### 📊 Database Status")
    # Verify DB integrity
    try:
        cursor = conn.execute("SELECT COUNT(*) FROM teachers")
        teacher_count = cursor.fetchone()[0]
        cursor = conn.execute("SELECT COUNT(*) FROM students")
        student_count = cursor.fetchone()[0]
        cursor = conn.execute("SELECT COUNT(*) FROM attendance")
        attendance_count = cursor.fetchone()[0]
        st.info(f"📊 Teachers: {teacher_count}")
        st.info(f"👨‍🎓 Students: {student_count}")
        st.info(f"📊 Attendance Records: {attendance_count}")
    except Exception as e:
        st.error(f"⚠ Database error: {str(e)[:100]}")

    st.markdown("### 📖 Instructions")
    st.markdown(
        """
        1. **Teacher Login**: Use your credentials to access the application.
        2. **Register Students**: Add students with unique student IDs.
        3. **Mark Attendance**: Select a student and date, choose status (present/absent/late).
        4. **Generate Reports**: View attendance data by student, date, or range.
        5. **Download CSV**: Export attendance data for external use.
        6. **Log Out**: Securely end your session.

        For support or questions, contact the system administrator.
        """
    )

    # Logout button
    if st.session_state.get("teacher_logged_in"):
        if st.button("🚪 Log Out", use_container_width=True):
            st.session_state.teacher_logged_in = False
            st.session_state.teacher_username = None
            st.rerun()


# 🎯 Entry Point
def main() -> None:
    """Main application entry point."""
    # Initialize session state
    init_auth_state()

    # Apply premium CSS
    apply_premium_css()

    # Get database connection
    conn = get_db()

    # Render header
    render_header()

    # Render sidebar and get selected page
    selected_page = render_sidebar()

    # Route to the selected page
    if selected_page == "dashboard":
        render_dashboard_page(conn)
    elif selected_page == "students":
        render_student_management_page(conn)
    elif selected_page == "teacher":
        render_teacher_login_page(conn)
    elif selected_page == "attendance":
        render_mark_attendance_page(conn)
    elif selected_page == "reports":
        render_attendance_reports_page(conn)
    elif selected_page == "settings":
        render_settings_page(conn)

    conn.close()


if __name__ == "__main__":
    import os
    import sys

    db_path = "workspace/Student_Attendance_System/attendance.db"

    # CLI mode: only execute when --cli flag is explicitly provided
    if len(sys.argv) > 1 and sys.argv[1] == "--cli":
        conn = get_db()

        # Create default teacher if none exists
        cursor = conn.execute("SELECT COUNT(*) FROM teachers")
        if cursor.fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO teachers (username, password_hash) VALUES (?, ?)",
                ("teacher", hash_password("teacher123")),
            )
            conn.commit()
            print("Default teacher created: username=teacher, password=teacher123")

        while True:
            cli_menu()
            choice = input("Enter choice (1-5): ").strip()

            if choice == "1":
                teacher_username = cli_teacher_login(conn)
                if teacher_username:
                    while True:
                        print(f"\nTeacher Mode: {teacher_username}")
                        print("1. Register Student")
                        print("2. Mark Attendance")
                        print("3. View Reports")
                        print("4. Logout")
                        sub_choice = input("Enter choice (1-4): ").strip()
                        if sub_choice == "1":
                            cli_register_student(conn)
                        elif sub_choice == "2":
                            cli_mark_attendance(conn, teacher_username)
                        elif sub_choice == "3":
                            cli_view_reports(conn)
                        elif sub_choice == "4":
                            break
                        else:
                            print("Invalid choice. Please enter 1-4.")

                elif choice == "2":
                    cli_register_student(conn)

                elif choice == "3":
                    teacher_username = cli_teacher_login(conn)
                    if teacher_username:
                        cli_mark_attendance(conn, teacher_username)

                elif choice == "4":
                    cli_view_reports(conn)

                elif choice == "5":
                    print("Goodbye!")
                    break

                else:
                    print("Invalid choice. Please enter 1-4.")

        conn.close()

    # Streamlit mode: default when no --cli flag is given
    elif len(sys.argv) > 1 and sys.argv[1] == "--streamlit":
        main()

    # No flags: default to Streamlit mode for convenience
    else:
        main()