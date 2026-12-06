"""Automated tests for the Student Attendance Management System."""

import os
import sqlite3

import sys
sys.path.insert(0, 'workspace/Student_Attendance_System/generated')
from student_attendance import get_db, hash_password, verify_password


def setup_module(module):
    """Set up a fresh database for each test module."""
    db_path = 'workspace/Student_Attendance_System/attendance.db'
    if os.path.exists(db_path):
        os.remove(db_path)


def teardown_module(module):
    """Clean up after all tests in the module."""
    db_path = 'workspace/Student_Attendance_System/attendance.db'
    if os.path.exists(db_path):
        try:
            os.remove(db_path)
        except PermissionError:
            pass


def test_database_initialization():
    """Test that database tables are created correctly."""
    from student_attendance import get_db
    conn = get_db()
    cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cursor.fetchall()]
    # sqlite_sequence is normal for AUTOINCREMENT tables
    actual_tables = {t for t in tables if t != 'sqlite_sequence'}
    expected = {'teachers', 'students', 'attendance'}
    assert actual_tables == expected, f"Expected tables {expected}, got {actual_tables}"
    conn.close()


def test_teacher_creation_and_verification():
    """Test teacher creation with password hashing and verification."""
    conn = get_db()
    conn.execute('INSERT INTO teachers (username, password_hash) VALUES (?, ?)',
                 ('teacher', hash_password('teacher123')))
    conn.commit()
    
    cursor = conn.execute('SELECT password_hash FROM teachers WHERE username = ?', ('teacher',))
    row = cursor.fetchone()
    
    assert row is not None, "Teacher should exist in database"
    assert verify_password(row[0], 'teacher123'), "Password should verify for 'teacher123'"
    assert not verify_password(row[0], 'wrongpassword'), "Password should not verify for wrongpassword"
    conn.close()


def test_student_registration():
    """Test student registration with unique student IDs."""
    conn = get_db()
    # Ensure clean state
    conn.execute('DELETE FROM students WHERE student_id = ?', ('S001',))
    conn.commit()
    conn.execute('INSERT INTO students (student_id, name) VALUES (?, ?)',
                 ('S001', 'Alice'))
    conn.commit()
    
    cursor = conn.execute('SELECT student_id, name FROM students WHERE student_id = ?',
                          ('S001',))
    row = cursor.fetchone()
    assert row is not None, "Student should exist"
    assert row[0] == 'S001', f"Student ID should be S001, got {row[0]}"
    assert row[1] == 'Alice', f"Student name should be Alice, got {row[1]}"
    conn.close()


def test_duplicate_student_id():
    """Test that duplicate student IDs are rejected."""
    conn = get_db()
    # Ensure clean state
    conn.execute('DELETE FROM students WHERE student_id IN (?, ?)', ('S001', 'S002'))
    conn.commit()
    
    conn.execute('INSERT INTO students (student_id, name) VALUES (?, ?)',
                 ('S001', 'Alice'))
    conn.commit()
    
    try:
        conn.execute('INSERT INTO students (student_id, name) VALUES (?, ?)',
                     ('S001', 'Duplicate'))
        assert False, "Should have raised IntegrityError for duplicate student ID"
    except sqlite3.IntegrityError:
        pass  # Expected
    conn.close()


def test_attendance_marking():
    """Test attendance marking with present status."""
    conn = get_db()
    # Ensure clean state
    conn.execute('DELETE FROM attendance WHERE student_text_id = ?', ('S001',))
    conn.execute('DELETE FROM students WHERE student_id = ?', ('S001',))
    conn.commit()
    
    conn.execute('INSERT INTO students (student_id, name) VALUES (?, ?)',
                 ('S001', 'Alice'))
    conn.commit()
    
    conn.execute(
        'INSERT INTO attendance (student_text_id, teacher_username, attendance_date, status) '
        'VALUES (?, ?, ?, ?)',
        ('S001', 'teacher', '2026-01-15', 'present')
    )
    conn.commit()
    
    cursor = conn.execute('''
        SELECT a.attendance_date, a.status, s.name
        FROM attendance a
        JOIN students s ON a.student_text_id = s.student_id
        WHERE a.student_text_id = ?
    ''', ('S001',))
    row = cursor.fetchone()
    assert row is not None, "Attendance record should exist"
    assert row[0] == '2026-01-15', f"Date should be 2026-01-15, got {row[0]}"
    assert row[1] == 'present', f"Status should be present, got {row[1]}"
    assert row[2] == 'Alice', f"Student name should be Alice, got {row[2]}"
    conn.close()


def test_all_statuses():
    """Test all three attendance statuses: present, absent, late."""
    conn = get_db()
    # Ensure clean state
    conn.execute('DELETE FROM attendance WHERE student_text_id = ?', ('S001',))
    conn.execute('DELETE FROM students WHERE student_id = ?', ('S001',))
    conn.commit()
    
    conn.execute('INSERT INTO students (student_id, name) VALUES (?, ?)',
                 ('S001', 'Alice'))
    conn.commit()
    
    # Use different dates for each status to avoid unique constraint
    status_dates = {
        'present': '2026-02-01',
        'absent': '2026-02-02',
        'late': '2026-02-03'
    }
    
    for status_val, date_val in status_dates.items():
        conn.execute(
            'INSERT INTO attendance (student_text_id, teacher_username, attendance_date, status) '
            'VALUES (?, ?, ?, ?)',
            ('S001', 'teacher', date_val, status_val)
        )
        conn.commit()
    
    # Check each status was recorded
    for status_val, date_val in status_dates.items():
        cursor = conn.execute('''
            SELECT a.status FROM attendance a
            JOIN students s ON a.student_text_id = s.student_id
            WHERE a.student_text_id = ? AND a.attendance_date = ?
        ''', ('S001', date_val))
        rows = cursor.fetchall()
        found = any(r[0] == status_val for r in rows)
        assert found, f"Status '{status_val}' should be among the recorded statuses"
    
    # Cleanup leftover data
    conn.execute('DELETE FROM attendance WHERE student_text_id = ?', ('S001',))
    conn.execute('DELETE FROM students WHERE student_id = ?', ('S001',))
    conn.commit()
    conn.close()


def test_attendance_by_student():
    """Test attendance report by student."""
    conn = get_db()
    # Ensure clean state
    conn.execute('DELETE FROM attendance WHERE student_text_id = ?', ('S001',))
    conn.execute('DELETE FROM students WHERE student_id = ?', ('S001',))
    conn.commit()
    
    conn.execute('INSERT INTO students (student_id, name) VALUES (?, ?)',
                 ('S001', 'Alice'))
    conn.commit()
    
    conn.execute(
        'INSERT INTO attendance (student_text_id, teacher_username, attendance_date, status) '
        'VALUES (?, ?, ?, ?)',
        ('S001', 'teacher', '2026-01-15', 'present')
    )
    conn.commit()
    
    cursor = conn.execute('''
        SELECT a.attendance_date, a.status, s.name
        FROM attendance a
        JOIN students s ON a.student_text_id = s.student_id
        WHERE a.student_text_id = ?
        ORDER BY a.attendance_date DESC
    ''', ('S001',))
    rows = cursor.fetchall()
    assert len(rows) >= 1, f"Should have at least 1 record, got {len(rows)}"
    assert rows[0][1] == 'present', f"First record should be present, got {rows[0][1]}"
    conn.close()


def test_attendance_by_date():
    """Test attendance report by date."""
    conn = get_db()
    # Ensure clean state
    conn.execute('DELETE FROM attendance WHERE student_text_id = ?', ('S001',))
    conn.execute('DELETE FROM students WHERE student_id = ?', ('S001',))
    conn.commit()
    
    conn.execute('INSERT INTO students (student_id, name) VALUES (?, ?)',
                 ('S001', 'Alice'))
    conn.commit()
    
    conn.execute(
        'INSERT INTO attendance (student_text_id, teacher_username, attendance_date, status) '
        'VALUES (?, ?, ?, ?)',
        ('S001', 'teacher', '2026-01-15', 'present')
    )
    conn.commit()
    
    cursor = conn.execute('''
        SELECT a.student_text_id, s.name, a.status
        FROM attendance a
        JOIN students s ON a.student_text_id = s.student_id
        WHERE a.attendance_date = ?
    ''', ('2026-01-15',))
    rows = cursor.fetchall()
    assert len(rows) == 1, f"Should have 1 record for the date, got {len(rows)}"
    conn.close()


def test_unique_student_date_constraint():
    """Test that unique constraint on (student_text_id, attendance_date) works."""
    conn = get_db()
    # Ensure clean state
    conn.execute('DELETE FROM attendance WHERE student_text_id = ?', ('S001',))
    conn.execute('DELETE FROM students WHERE student_id = ?', ('S001',))
    conn.commit()
    
    conn.execute('INSERT INTO students (student_id, name) VALUES (?, ?)',
                 ('S001', 'Alice'))
    conn.commit()
    
    # First attendance record should succeed
    conn.execute(
        'INSERT INTO attendance (student_text_id, teacher_username, attendance_date, status) '
        'VALUES (?, ?, ?, ?)',
        ('S001', 'teacher', '2026-01-15', 'present')
    )
    conn.commit()
    
    # Second record for same student and date should fail
    try:
        conn.execute(
            'INSERT INTO attendance (student_text_id, teacher_username, attendance_date, status) '
            'VALUES (?, ?, ?, ?)',
            ('S001', 'teacher', '2026-01-15', 'absent')
        )
        conn.commit()
        assert False, "Should have raised IntegrityError for duplicate student/date"
    except sqlite3.IntegrityError:
        pass  # Expected
    conn.close()


if __name__ == '__main__':
    import os
    
    print("Running Student Attendance Management System Tests")
    print("=" * 50)
    
    try:
        test_database_initialization()
        test_teacher_creation_and_verification()
        test_student_registration()
        test_duplicate_student_id()
        test_attendance_marking()
        test_all_statuses()
        test_attendance_by_student()
        test_attendance_by_date()
        test_unique_student_date_constraint()
        
        print("\n" + "=" * 50)
        print("ALL 9 TESTS PASSED")
    except Exception as e:
        print(f"\nTEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        # Cleanup
        db_path = 'workspace/Student_Attendance_System/attendance.db'
        if os.path.exists(db_path):
            try:
                os.remove(db_path)
            except PermissionError:
                pass