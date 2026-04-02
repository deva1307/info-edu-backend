from typing import Any

import pymysql

from .config import DB_CONFIG


def get_conn(include_db: bool = True):
    config = {
        "host": DB_CONFIG["host"],
        "port": DB_CONFIG["port"],
        "user": DB_CONFIG["user"],
        "password": DB_CONFIG["password"],
        "charset": "utf8mb4",
        "cursorclass": pymysql.cursors.DictCursor,
        "autocommit": True,
    }
    if include_db:
        config["database"] = DB_CONFIG["database"]
    return pymysql.connect(**config)


def execute(sql: str, params: tuple[Any, ...] = ()) -> int:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.rowcount


def execute_insert(sql: str, params: tuple[Any, ...] = ()) -> int:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return int(cur.lastrowid)


def query_all(sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return list(cur.fetchall())


def query_one(sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    rows = query_all(sql, params)
    return rows[0] if rows else None


def add_column_if_missing(table_name: str, column_name: str, definition: str) -> None:
    row = query_one(
        """
        SELECT COUNT(*) AS count
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = %s
          AND TABLE_NAME = %s
          AND COLUMN_NAME = %s
        """,
        (DB_CONFIG["database"], table_name, column_name),
    )
    if not row or row["count"] == 0:
        execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")


def create_dashboard_seed_for_user(user_id: int) -> None:
    stats = query_one("SELECT COUNT(*) AS count FROM user_dashboard_stats WHERE user_id = %s", (user_id,))
    if not stats or stats["count"] == 0:
        execute(
            """
            INSERT INTO user_dashboard_stats (user_id, study_hours_today, day_streak, weekly_topics_gain, today_topics_target)
            VALUES (%s, 4.2, 18, 8, 5)
            """,
            (user_id,),
        )

    plans = query_one("SELECT COUNT(*) AS count FROM study_plans WHERE user_id = %s", (user_id,))
    if not plans or plans["count"] == 0:
        execute(
            """
            INSERT INTO study_plans
              (user_id, subject_id, chapter_id, title, subtitle, scheduled_time, status, display_order)
            VALUES
              (%s, 1, 1, 'Indian Polity - Fundamental Rights', 'UPSC CSE - Chapter 4', 'Done', 'done', 1),
              (%s, 2, 5, 'Modern History - Non-Cooperation Movement', 'UPSC CSE - Chapter 12', 'Done', 'done', 2),
              (%s, 4, NULL, 'Quantitative Aptitude - Time and Work', 'SSC CGL - Chapter 7 - In Progress', 'Now ->', 'in_progress', 3),
              (%s, 4, 8, 'Indian Economy - GDP Concepts', 'UPSC CSE - Chapter 2', '3:00 PM', 'upcoming', 4),
              (%s, NULL, NULL, 'Current Affairs - Daily Digest', 'All Exams - Today''s edition', '6:00 PM', 'upcoming', 5)
            """,
            (user_id, user_id, user_id, user_id, user_id),
        )

    tests = query_one("SELECT COUNT(*) AS count FROM test_results WHERE user_id = %s", (user_id,))
    if not tests or tests["count"] == 0:
        execute(
            """
            INSERT INTO test_results (user_id, subject_id, title, score_percent, completion_percent, exam_name)
            VALUES
              (%s, 1, 'Polity Mini-Test', 82, 42, 'UPSC CSE'),
              (%s, 2, 'Modern History Practice Test', 74, 42, 'UPSC CSE')
            """,
            (user_id, user_id),
        )

    exams = query_one("SELECT COUNT(*) AS count FROM user_exam_stats WHERE user_id = %s", (user_id,))
    if not exams or exams["count"] == 0:
        execute(
            """
            INSERT INTO user_exam_stats (user_id, exam_name, progress_percent, color_hex, display_order)
            VALUES
              (%s, 'UPSC CSE', 42, '#5B4CF0', 1),
              (%s, 'SSC CGL', 68, '#0EA5E9', 2),
              (%s, 'TNPSC Group 2', 25, '#F59E0B', 3)
            """,
            (user_id, user_id, user_id),
        )

    notifications = query_one("SELECT COUNT(*) AS count FROM notifications WHERE user_id = %s", (user_id,))
    if not notifications or notifications["count"] == 0:
        execute("INSERT INTO notifications (user_id, unread_count) VALUES (%s, 0)", (user_id,))


def seed_subjects() -> None:
    row = query_one("SELECT COUNT(*) AS count FROM subjects")
    c_row = query_one("SELECT COUNT(*) AS count FROM chapters")
    if not row or row["count"] == 0 or not c_row or c_row["count"] == 0:
        execute("DELETE FROM subjects") # This will cascade delete chapters/topics if any
        subjects = [
            ("Indian Polity", "UPSC", "⚖️", 12, "High Priority", '["UPSC", "SSC", "TNPSC"]', '["Fundamental Rights", "Parliament", "Judiciary"]', "#4F46E5"),
            ("Modern History", "UPSC", "🏛️", 10, "High Priority", '["UPSC", "SSC"]', '["1857 Revolt", "Gandhian Era", "Freedom Struggle"]', "#0EA5E9"),
            ("Geography", "UPSC", "🌍", 8, "Medium Priority", '["UPSC", "TNPSC"]', '["Indian Geography", "Physical Geography", "Climate"]', "#10B981"),
            ("Economics", "UPSC", "📈", 6, "Medium Priority", '["UPSC", "Banking"]', '["GDP", "Inflation", "Banking System"]', "#F59E0B"),
        ]
        for name, exam_id, icon, chapters_count, priority_level, supported_exams, preview_points, accent_color in subjects:
            sid = execute_insert(
                """
                INSERT INTO subjects (name, exam_id, icon, total_chapters, priority_level, supported_exams, preview_points, accent_color)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (name, exam_id, icon, chapters_count, priority_level, supported_exams, preview_points, accent_color),
            )
            
            # Seed some chapters for EACH subject
            if name == "Indian Polity":
                chapters = [
                    ("Historical Background", "12 topics", 12),
                    ("Making of the Constitution", "8 topics", 8),
                    ("Salient Features", "15 topics", 15),
                    ("Preamble", "5 topics", 5)
                ]
            else:
                chapters = [
                    ("Foundation Concepts", "10 topics", 10),
                    ("Core Principles", "12 topics", 12),
                    ("Advanced Study", "8 topics", 8)
                ]
                
            for c_title, c_summary, t_count in chapters:
                cid = execute_insert(
                    "INSERT INTO chapters (subject_id, title, resource_summary, total_topics) VALUES (%s, %s, %s, %s)",
                    (sid, c_title, c_summary, t_count)
                )
                # Seed a few topics for each chapter
                for i in range(1, 4):
                    execute(
                        "INSERT INTO topics (chapter_id, title, difficulty, is_important) VALUES (%s, %s, %s, %s)",
                        (cid, f"{c_title} - Section {i}", "Medium", 1 if i==1 else 0)
                    )


def initialize_database() -> None:
    with get_conn(include_db=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{DB_CONFIG['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )

    execute(
        """
        CREATE TABLE IF NOT EXISTS users (
          id INT AUTO_INCREMENT PRIMARY KEY,
          name VARCHAR(100) NOT NULL,
          email VARCHAR(120) NOT NULL UNIQUE,
          password VARCHAR(255) NOT NULL,
          exam_selected VARCHAR(100) NOT NULL,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    execute(
        """
        CREATE TABLE IF NOT EXISTS subjects (
          id INT AUTO_INCREMENT PRIMARY KEY,
          name VARCHAR(120) NOT NULL,
          exam_id VARCHAR(100) NOT NULL,
          icon VARCHAR(20) DEFAULT NULL,
          total_chapters INT DEFAULT 0,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    execute(
        """
        CREATE TABLE IF NOT EXISTS chapters (
          id INT AUTO_INCREMENT PRIMARY KEY,
          subject_id INT NOT NULL,
          title VARCHAR(160) NOT NULL,
          total_topics INT DEFAULT 0,
          resource_summary VARCHAR(255) DEFAULT NULL,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
          CONSTRAINT fk_chapters_subject FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
        )
        """
    )
    execute(
        """
        CREATE TABLE IF NOT EXISTS topics (
          id INT AUTO_INCREMENT PRIMARY KEY,
          chapter_id INT NOT NULL,
          title VARCHAR(180) NOT NULL,
          difficulty ENUM('Easy', 'Medium', 'Hard') DEFAULT 'Medium',
          is_important BOOLEAN DEFAULT FALSE,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
          CONSTRAINT fk_topics_chapter FOREIGN KEY (chapter_id) REFERENCES chapters(id) ON DELETE CASCADE
        )
        """
    )
    execute(
        """
        CREATE TABLE IF NOT EXISTS questions (
          id INT AUTO_INCREMENT PRIMARY KEY,
          topic_id INT NOT NULL,
          question TEXT NOT NULL,
          options JSON NOT NULL,
          answer VARCHAR(255) NOT NULL,
          year INT DEFAULT NULL,
          exam VARCHAR(100) DEFAULT NULL,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
          CONSTRAINT fk_questions_topic FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
        )
        """
    )
    execute(
        """
        CREATE TABLE IF NOT EXISTS user_progress (
          user_id INT NOT NULL,
          topic_id INT NOT NULL,
          is_completed BOOLEAN DEFAULT FALSE,
          updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
          PRIMARY KEY (user_id, topic_id),
          CONSTRAINT fk_progress_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
          CONSTRAINT fk_progress_topic FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
        )
        """
    )
    execute(
        """
        CREATE TABLE IF NOT EXISTS user_dashboard_stats (
          user_id INT PRIMARY KEY,
          study_hours_today DECIMAL(4,1) DEFAULT 0.0,
          day_streak INT DEFAULT 0,
          weekly_topics_gain INT DEFAULT 0,
          today_topics_target INT DEFAULT 0,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
          updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        )
        """
    )
    execute(
        """
        CREATE TABLE IF NOT EXISTS study_plans (
          id INT AUTO_INCREMENT PRIMARY KEY,
          user_id INT NOT NULL,
          subject_id INT DEFAULT NULL,
          chapter_id INT DEFAULT NULL,
          title VARCHAR(180) NOT NULL,
          subtitle VARCHAR(180) DEFAULT NULL,
          scheduled_time VARCHAR(30) DEFAULT NULL,
          status ENUM('done', 'in_progress', 'upcoming') DEFAULT 'upcoming',
          display_order INT DEFAULT 1,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    execute(
        """
        CREATE TABLE IF NOT EXISTS test_results (
          id INT AUTO_INCREMENT PRIMARY KEY,
          user_id INT NOT NULL,
          subject_id INT DEFAULT NULL,
          title VARCHAR(180) NOT NULL,
          score_percent INT DEFAULT 0,
          completion_percent INT DEFAULT 0,
          exam_name VARCHAR(100) DEFAULT NULL,
          taken_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    execute(
        """
        CREATE TABLE IF NOT EXISTS activity_logs (
          id INT AUTO_INCREMENT PRIMARY KEY,
          user_id INT NOT NULL,
          icon VARCHAR(20) DEFAULT 'ok',
          title VARCHAR(180) NOT NULL,
          description VARCHAR(255) DEFAULT NULL,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    execute(
        """
        CREATE TABLE IF NOT EXISTS user_exam_stats (
          id INT AUTO_INCREMENT PRIMARY KEY,
          user_id INT NOT NULL,
          exam_name VARCHAR(100) NOT NULL,
          progress_percent INT DEFAULT 0,
          color_hex VARCHAR(20) DEFAULT '#4F46E5',
          display_order INT DEFAULT 1
        )
        """
    )
    execute("CREATE TABLE IF NOT EXISTS notifications (user_id INT PRIMARY KEY, unread_count INT DEFAULT 0)")
    execute(
        """
        CREATE TABLE IF NOT EXISTS bookmarked_subjects (
          user_id INT NOT NULL,
          subject_id INT NOT NULL,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
          PRIMARY KEY (user_id, subject_id)
        )
        """
    )
    execute(
        """
        CREATE TABLE IF NOT EXISTS chapter_entries (
          id INT AUTO_INCREMENT PRIMARY KEY,
          chapter_id INT NOT NULL,
          title VARCHAR(255) NOT NULL,
          entry_type VARCHAR(50) DEFAULT 'subtopic',
          meta_text VARCHAR(255) DEFAULT NULL,
          image_url VARCHAR(500) DEFAULT NULL,
          display_order INT DEFAULT 1
        )
        """
    )
    execute(
        """
        CREATE TABLE IF NOT EXISTS entry_resources (
          id INT AUTO_INCREMENT PRIMARY KEY,
          chapter_entry_id INT NOT NULL,
          title VARCHAR(255) NOT NULL,
          resource_type VARCHAR(50) DEFAULT 'document',
          summary VARCHAR(255) DEFAULT NULL,
          meta_text VARCHAR(255) DEFAULT NULL,
          thumbnail_url VARCHAR(500) DEFAULT NULL,
          content_text TEXT DEFAULT NULL,
          display_order INT DEFAULT 1
        )
        """
    )
    execute(
        """
        CREATE TABLE IF NOT EXISTS resource_quick_checks (
          id INT AUTO_INCREMENT PRIMARY KEY,
          resource_id INT NOT NULL,
          question_text TEXT NOT NULL,
          options JSON NOT NULL,
          display_order INT DEFAULT 1
        )
        """
    )

    add_column_if_missing("subjects", "priority_level", "VARCHAR(40) DEFAULT 'Medium Priority'")
    add_column_if_missing("subjects", "supported_exams", "JSON NULL")
    add_column_if_missing("subjects", "preview_points", "JSON NULL")
    add_column_if_missing("subjects", "accent_color", "VARCHAR(20) DEFAULT '#5B4CF0'")
    
    seed_subjects()
