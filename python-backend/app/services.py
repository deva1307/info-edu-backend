import json
from datetime import datetime
from typing import Any

import bcrypt
import jwt

from .config import JWT_SECRET
from .db import create_dashboard_seed_for_user, execute, execute_insert, query_all, query_one
from .xml_content_store import (
    export_all_content_to_xml,
    load_chapters_from_xml,
    load_chapter_entries_from_xml,
    load_chapter_entry_by_id_from_xml,
    load_entry_resources_from_xml,
    load_questions_from_xml,
    load_resource_by_id_from_xml,
    load_resource_quick_checks_from_xml,
    load_subjects_from_xml,
    load_topics_from_xml,
)


def parse_json_array(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if value is None:
        return []
    if isinstance(value, (bytes, bytearray)):
        value = value.decode("utf-8")
    if isinstance(value, str):
        try:
            data = json.loads(value)
            return data if isinstance(data, list) else []
        except Exception:
            return []
    return []


def normalize_options(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value]
    if value is None:
        return []
    if isinstance(value, (bytes, bytearray)):
        value = value.decode("utf-8")
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return [str(item) for item in parsed]
        except Exception:
            cleaned = value.strip().lstrip("[").rstrip("]")
            if not cleaned:
                return []
            return [item.strip().strip('"') for item in cleaned.split(",") if item.strip()]
    return []


def find_user_by_email(email: str) -> dict[str, Any] | None:
    return query_one(
        "SELECT id, name, email, password, exam_selected FROM users WHERE email = %s LIMIT 1",
        (email,),
    )


def find_user_by_id(user_id: int) -> dict[str, Any] | None:
    return query_one(
        "SELECT id, name, email, exam_selected FROM users WHERE id = %s LIMIT 1",
        (user_id,),
    )


def build_token(user: dict[str, Any]) -> str:
    payload = {
        "id": user["id"],
        "email": user["email"],
        "examSelected": user["exam_selected"],
        "exp": int(datetime.utcnow().timestamp()) + (7 * 24 * 60 * 60),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def create_user(name: str, email: str, password: str, exam_selected: str) -> dict[str, Any] | None:
    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    user_id = execute_insert(
        "INSERT INTO users (name, email, password, exam_selected) VALUES (%s, %s, %s, %s)",
        (name, email, password_hash, exam_selected),
    )
    create_dashboard_seed_for_user(user_id)
    return find_user_by_id(user_id)


def verify_password(raw_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(raw_password.encode("utf-8"), hashed_password.encode("utf-8"))


def get_all_subjects(exam_id: str, user_id: int | None, search: str, status: str, bookmarked: bool) -> list[dict[str, Any]]:
    subjects = [dict(item) for item in load_subjects_from_xml(exam_id, search)]
    if bookmarked:
        subjects = [item for item in subjects if bool(item.get("is_bookmarked"))]
    if status:
        subjects = [item for item in subjects if str(item.get("learning_status") or "").lower() == status.lower()]
    return subjects


def get_content_import_flow() -> dict[str, Any]:
    return {
        "title": "Content Import And Folder Build Flow",
        "flow_text": (
            "Google Drive/docx source -> folder_content_builder.py -> content_xml content.xml files "
            "-> xml_content_store.py -> _parse_folder_content_xml(path) "
            "-> _folder_entry_resources(entry_id) / _folder_topics() / _folder_chapters() "
            "-> load_*_from_xml() functions -> services.py get_*() functions "
            "-> main.py API route -> frontend"
        ),
        "steps": [
            "Google Drive/docx source",
            "folder_content_builder.py",
            "content.xml file",
            "xml_content_store.py",
            "_parse_folder_content_xml(path)",
            "_folder_entry_resources(entry_id) / _folder_topics() / _folder_chapters()",
            "load_*_from_xml() functions",
            "services.py get_*() functions",
            "main.py API route",
            "frontend",
        ],
        "main_imports": [
            {
                "file": "app/main.py",
                "code": "from .folder_content_builder import build_folder_content",
            },
            {
                "file": "app/folder_content_builder.py",
                "code": "build_folder_content(target='all')",
            },
            {
                "file": "app/services.py",
                "code": (
                    "from .xml_content_store import load_chapters_from_xml, "
                    "load_entry_resources_from_xml, ..."
                ),
            },
            {
                "file": "app/xml_content_store.py",
                "code": 'XML_CONTENT_DIR = BASE_DIR / "python-backend" / "content_xml"',
            },
        ],
        "meaning": [
            "folder_content_builder.py creates Maths and NDA content_xml folders directly in the app.",
            "content_xml folder is the source.",
            "xml_content_store.py reads and converts the XML content.",
            "services.py uses those loader functions.",
            "main.py exposes the content through API routes.",
        ],
        "one_line": (
            "folder_content_builder -> content_xml -> xml_content_store "
            "-> services -> main.py API"
        ),
    }


def toggle_bookmark(user_id: int, subject_id: int, is_bookmarked: bool) -> dict[str, Any]:
    if is_bookmarked:
        execute(
            """
            INSERT INTO bookmarked_subjects (user_id, subject_id)
            VALUES (%s, %s)
            ON DUPLICATE KEY UPDATE created_at = CURRENT_TIMESTAMP
            """,
            (user_id, subject_id),
        )
    else:
        execute("DELETE FROM bookmarked_subjects WHERE user_id = %s AND subject_id = %s", (user_id, subject_id))
    return {"user_id": user_id, "subject_id": subject_id, "is_bookmarked": is_bookmarked}


def _build_generated_chapters(subject_id: int, subject_name: str) -> list[dict[str, Any]]:
    lower_name = subject_name.lower()
    if "history" in lower_name:
        chapter_titles = [
            "Indian History Overview",
            "Ancient History",
            "Medieval History",
            "Modern History",
            "Freedom Struggle",
            "Constitutional Development",
            "Post Independence Consolidation",
            "Art & Culture Linkages",
            "History PYQ Intensive",
            "History Revision Marathon",
        ]
    else:
        chapter_titles = [
            f"{subject_name} - Foundation",
            f"{subject_name} - Core Concepts",
            f"{subject_name} - Advanced Topics",
            f"{subject_name} - Applied Understanding",
            f"{subject_name} - PYQ Focus",
            f"{subject_name} - Revision Zone",
        ]

    generated: list[dict[str, Any]] = []
    for index, title in enumerate(chapter_titles, start=1):
        generated.append(
            {
                "id": int(subject_id) * 1000 + index,
                "subject_id": int(subject_id),
                "title": title,
                "total_topics": 24 if "history" in lower_name else 16,
                "resource_summary": "Live XML resources available",
                "topic_count": 24 if "history" in lower_name else 16,
                "completed_topics": 0,
                "progress_percent": 0,
            }
        )
    return generated


def get_chapters_by_subject(subject_id: int, user_id: int) -> list[dict[str, Any]]:
    return [dict(item) for item in load_chapters_from_xml(subject_id)]


def get_topics_by_chapter(chapter_id: int, user_id: int) -> list[dict[str, Any]]:
    return [dict(item) for item in load_topics_from_xml(chapter_id)]


def get_questions_by_chapter(chapter_id: int, exam: str | None) -> list[dict[str, Any]]:
    return [dict(item) for item in load_questions_from_xml(chapter_id, exam)]


def get_progress_by_user(user_id: int) -> dict[str, Any]:
    items = query_all(
        """
        SELECT
          up.user_id, up.topic_id, up.is_completed, up.updated_at,
          t.title AS topic_title,
          c.id AS chapter_id, c.title AS chapter_title,
          s.id AS subject_id, s.name AS subject_name
        FROM user_progress up
        INNER JOIN topics t ON t.id = up.topic_id
        INNER JOIN chapters c ON c.id = t.chapter_id
        INNER JOIN subjects s ON s.id = c.subject_id
        WHERE up.user_id = %s
        ORDER BY up.updated_at DESC
        """,
        (user_id,),
    )
    summary = query_one(
        """
        SELECT
          COUNT(DISTINCT t.id) AS total_topics,
          COUNT(DISTINCT CASE WHEN up.is_completed = 1 THEN t.id END) AS completed_topics
        FROM topics t
        LEFT JOIN user_progress up ON up.topic_id = t.id AND up.user_id = %s
        """,
        (user_id,),
    ) or {"total_topics": 0, "completed_topics": 0}

    total_topics = int(summary.get("total_topics") or 0)
    completed_topics = int(summary.get("completed_topics") or 0)
    return {
        "user_id": user_id,
        "total_topics": total_topics,
        "completed_topics": completed_topics,
        "progress_percent": round((completed_topics / total_topics) * 100) if total_topics else 0,
        "items": items,
    }


def update_progress(user_id: int, topic_id: int, is_completed: bool) -> dict[str, Any]:
    execute(
        """
        INSERT INTO user_progress (user_id, topic_id, is_completed)
        VALUES (%s, %s, %s)
        ON DUPLICATE KEY UPDATE is_completed = VALUES(is_completed), updated_at = CURRENT_TIMESTAMP
        """,
        (user_id, topic_id, 1 if is_completed else 0),
    )
    if is_completed:
        topic = query_one(
            """
            SELECT t.title AS topic_title, c.title AS chapter_title
            FROM topics t
            INNER JOIN chapters c ON c.id = t.chapter_id
            WHERE t.id = %s
            LIMIT 1
            """,
            (topic_id,),
        )
        if topic:
            execute(
                "INSERT INTO activity_logs (user_id, icon, title, description) VALUES (%s, 'ok', %s, 'Just now')",
                (user_id, f"Completed {topic['topic_title']} in {topic['chapter_title']}"),
            )
    return get_progress_by_user(user_id)


def get_dashboard(user_id: int) -> dict[str, Any] | None:
    user = find_user_by_id(user_id)
    if not user:
        return None

    stats = query_one(
        "SELECT study_hours_today, day_streak, weekly_topics_gain, today_topics_target FROM user_dashboard_stats WHERE user_id = %s LIMIT 1",
        (user_id,),
    ) or {}
    plans = query_all(
        "SELECT id, title, subtitle, scheduled_time, status, display_order FROM study_plans WHERE user_id = %s ORDER BY display_order ASC, id ASC",
        (user_id,),
    )
    tests = query_all(
        "SELECT title, score_percent, completion_percent, exam_name, taken_at FROM test_results WHERE user_id = %s ORDER BY taken_at DESC",
        (user_id,),
    )
    activities = query_all(
        "SELECT icon, title, description, created_at FROM activity_logs WHERE user_id = %s ORDER BY created_at DESC LIMIT 5",
        (user_id,),
    )
    exams = query_all(
        "SELECT exam_name, progress_percent, color_hex FROM user_exam_stats WHERE user_id = %s ORDER BY display_order ASC, id ASC",
        (user_id,),
    )
    notification = query_one("SELECT unread_count FROM notifications WHERE user_id = %s LIMIT 1", (user_id,)) or {}

    progress = get_progress_by_user(user_id)
    subject_progress = get_all_subjects(str(user["exam_selected"]), user_id, "", "", False)
    latest_test = tests[0] if tests else {"score_percent": 0, "completion_percent": 0}
    done_count = len([item for item in plans if item.get("status") == "done"])

    return {
        "user": user,
        "greeting": {
            "title": f"Good morning, {user['name']}",
            "subtitle": f"You have {int(stats.get('today_topics_target') or len(plans))} topics scheduled today. Keep up the momentum!",
        },
        "stats": {
            "topics_done": progress["completed_topics"],
            "weekly_topics_gain": int(stats.get("weekly_topics_gain") or 0),
            "test_score_percent": int(latest_test.get("score_percent") or 0),
            "test_completion_percent": int(latest_test.get("completion_percent") or 0),
            "study_hours_today": float(stats.get("study_hours_today") or 0),
            "day_streak": int(stats.get("day_streak") or 0),
        },
        "today_plan": {"total": len(plans), "completed": done_count, "items": plans},
        "overall_progress": {
            "progress_percent": progress["progress_percent"],
            "completed_topics": progress["completed_topics"],
            "total_topics": progress["total_topics"],
        },
        "recent_activity": activities,
        "subject_progress": subject_progress,
        "my_exams": exams,
        "notifications": {"unread_count": int(notification.get("unread_count") or 0)},
    }


def get_unread_count(user_id: int) -> int:
    row = query_one("SELECT unread_count FROM notifications WHERE user_id = %s LIMIT 1", (user_id,))
    return int(row["unread_count"]) if row and row.get("unread_count") is not None else 0


def _build_generated_entries(chapter_id: int, chapter_title: str) -> list[dict[str, Any]]:
    def entry_image(title: str, entry_type: str) -> str:
        lower = title.lower()
        if entry_type == "video":
            return "http://localhost:8001/assets/non-constitutional/video-dark.svg"
        if entry_type == "quiz":
            return "http://localhost:8001/assets/local-gov/quiz-card.svg"
        if entry_type == "audio":
            return "http://localhost:8001/assets/constitutional/audio.svg"
        if "mind map" in lower:
            return "http://localhost:8001/assets/non-constitutional/mindmap.svg"
        if "cheat sheet" in lower:
            return "http://localhost:8001/assets/local-gov/cheat-sheet.svg"
        if "ncert" in lower:
            return "http://localhost:8001/assets/constitutional/cooperative.svg"
        if "pyq" in lower:
            return "http://localhost:8001/assets/non-constitutional/mcq.svg"
        if "summary" in lower:
            return "http://localhost:8001/assets/judgements/landmark-2.svg"
        return "http://localhost:8001/assets/local-gov/infographics.svg"

    def guess_entry_type(title: str) -> str:
        lower = title.lower()
        if "video" in lower or "lecture" in lower:
            return "video"
        if "test" in lower or "quiz" in lower:
            return "quiz"
        if "audio" in lower:
            return "audio"
        return "document"

    lower_title = chapter_title.lower()
    if "making of the constitution" in lower_title:
        generated_titles = [
            "Laxmikanth Summary: Making of the Constitution",
            "Constituent Assembly Formation: Making of the Constitution",
            "Committees in Assembly: Making of the Constitution",
            "Working of Constituent Assembly: Making of the Constitution",
            "Mind Map: Making of the Constitution",
            "Cheat Sheet: Making of the Constitution",
            "Laxmikanth Test: Making of the Constitution - 1",
            "Laxmikanth Test: Making of the Constitution - 2",
        ]
    elif "historical development" in lower_title:
        generated_titles = [
            "Laxmikanth Summary: Historical Development of the Constitution of India",
            "Historical Development of the Constitution of India (1773-1858) - 1",
            "Historical Development of the Constitution of India (1858-1909) - 2",
            "Historical Development of the Constitution of India (1909-1935) - 3",
            "Historical Development of the Constitution of India (1935-1947) - 4",
            "Mind Map: Historical Development of the Constitution",
            "Cheat Sheet: Historical Development of the Constitution",
            "Topic Test: Historical Development of the Constitution - 1",
            "Topic Test: Historical Development of the Constitution - 2",
        ]
    elif "federal system" in lower_title:
        generated_titles = [
            "Federal System of the Indian Constitution",
            "Laxmikanth Summary: Federal System",
            "Centre-State Relations",
            "Inter-State Relations",
            "Parliamentary System",
            "Emergency Provisions",
            "Mind Map: Federal System",
            "Cheat Sheet: Federal System",
        ]
    elif "parliamentary system" in lower_title:
        generated_titles = [
            "Parliamentary System",
            "Laxmikanth Summary: Parliamentary System",
            "Features of Parliamentary System",
            "Parliamentary vs Presidential",
            "Mind Map: Parliamentary System",
            "Cheat Sheet: Parliamentary System",
            "Test: Parliamentary System - 1",
            "Test: Parliamentary System - 2",
        ]
    elif "history" in lower_title:
        generated_titles = [
            "Laxmikanth Summary: Indian History",
            "NCERT Summary: Ancient India - 1",
            "NCERT Summary: Ancient India - 2",
            "Indus Valley Civilization",
            "Vedic Age",
            "Mahajanapadas and Rise of Magadha",
            "Buddhism and Jainism",
            "Mauryan Empire",
            "Post-Mauryan Age",
            "Gupta Age",
            "Sangam Age",
            "Early Medieval India",
            "Delhi Sultanate",
            "Mughal Empire",
            "Maratha Power",
            "Advent of Europeans",
            "1857 Revolt",
            "Moderates and Extremists",
            "Gandhian Movements",
            "Constitutional Reforms and Acts",
            "Cheat Sheet: Indian History",
            "Mind Map: Indian History",
            "History PYQ Analysis",
            "Topic Test: Indian History - 1",
            "Topic Test: Indian History - 2",
            "Topic Test: Indian History - 3",
            "Lecture: Modern History Crash Course - 1",
            "Lecture: Modern History Crash Course - 2",
            "Audio Notes: Indian History Quick Revision",
            "Revision Notes: History Timeline in 10 Pages",
        ]
    else:
        generated_titles = [
            f"{chapter_title}: Concept & Overview",
            f"{chapter_title}: Core Features",
            f"{chapter_title}: Historical Context",
            f"{chapter_title}: Constitutional/Legal Basis",
            f"{chapter_title}: Institutional Framework",
            f"{chapter_title}: Important Facts & Tables",
            f"{chapter_title}: PYQ & Exam Focus",
            f"{chapter_title}: Revision Notes",
        ]

    generated: list[dict[str, Any]] = []
    for index, title in enumerate(generated_titles, start=1):
        entry_type = guess_entry_type(title)
        generated.append(
            {
                "id": int(chapter_id) * 100 + index,
                "chapter_id": int(chapter_id),
                "title": title,
                "entry_type": entry_type,
                "meta_text": (
                    "Video | 12:30 min"
                    if entry_type == "video"
                    else "Test | 10 ques | 12 min"
                    if entry_type == "quiz"
                    else "Audio | 08:40 min"
                    if entry_type == "audio"
                    else "Doc | 8 pages"
                ),
                "image_url": entry_image(title, entry_type),
                "display_order": index,
            }
        )
    return generated


def get_chapter_entries(chapter_id: int) -> list[dict[str, Any]]:
    return load_chapter_entries_from_xml(chapter_id)


def get_chapter_entry_by_id(entry_id: int) -> dict[str, Any] | None:
    return load_chapter_entry_by_id_from_xml(entry_id)


def create_chapter_entry(
    chapter_id: int,
    title: str,
    entry_type: str,
    meta_text: str | None,
    image_url: str | None,
    display_order: int,
) -> dict[str, Any] | None:
    entry_id = execute_insert(
        """
        INSERT INTO chapter_entries (chapter_id, title, entry_type, meta_text, image_url, display_order)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (chapter_id, title, entry_type, meta_text, image_url, display_order),
    )
    export_all_content_to_xml()
    return get_chapter_entry_by_id(entry_id)


def update_chapter_entry(
    entry_id: int,
    title: str,
    entry_type: str,
    meta_text: str | None,
    image_url: str | None,
    display_order: int,
) -> dict[str, Any] | None:
    execute(
        """
        UPDATE chapter_entries
        SET title = %s, entry_type = %s, meta_text = %s, image_url = %s, display_order = %s
        WHERE id = %s
        """,
        (title, entry_type, meta_text, image_url, display_order, entry_id),
    )
    export_all_content_to_xml()
    return get_chapter_entry_by_id(entry_id)


def delete_chapter_entry(entry_id: int) -> int:
    execute("DELETE FROM entry_resources WHERE chapter_entry_id = %s", (entry_id,))
    deleted = execute("DELETE FROM chapter_entries WHERE id = %s", (entry_id,))
    export_all_content_to_xml()
    return deleted


def get_entry_resources(entry_id: int) -> list[dict[str, Any]]:
    return load_entry_resources_from_xml(entry_id)


def get_resource_by_id(resource_id: int) -> dict[str, Any] | None:
    return load_resource_by_id_from_xml(resource_id)


def create_entry_resource(
    chapter_entry_id: int,
    title: str,
    resource_type: str,
    summary: str | None,
    meta_text: str | None,
    thumbnail_url: str | None,
    content_text: str | None,
    display_order: int,
) -> dict[str, Any] | None:
    resource_id = execute_insert(
        """
        INSERT INTO entry_resources
          (chapter_entry_id, title, resource_type, summary, meta_text, thumbnail_url, content_text, display_order)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (chapter_entry_id, title, resource_type, summary, meta_text, thumbnail_url, content_text, display_order),
    )
    export_all_content_to_xml()
    return get_resource_by_id(resource_id)


def update_entry_resource(
    resource_id: int,
    title: str,
    resource_type: str,
    summary: str | None,
    meta_text: str | None,
    thumbnail_url: str | None,
    content_text: str | None,
    display_order: int,
) -> dict[str, Any] | None:
    execute(
        """
        UPDATE entry_resources
        SET title = %s,
            resource_type = %s,
            summary = %s,
            meta_text = %s,
            thumbnail_url = %s,
            content_text = %s,
            display_order = %s
        WHERE id = %s
        """,
        (title, resource_type, summary, meta_text, thumbnail_url, content_text, display_order, resource_id),
    )
    export_all_content_to_xml()
    return get_resource_by_id(resource_id)


def delete_entry_resource(resource_id: int) -> int:
    deleted = execute("DELETE FROM entry_resources WHERE id = %s", (resource_id,))
    export_all_content_to_xml()
    return deleted


def get_resource_quick_checks(resource_id: int) -> list[dict[str, Any]]:
    return load_resource_quick_checks_from_xml(resource_id)


def create_resource_quick_check(
    resource_id: int,
    question_text: str,
    options: list[str],
    display_order: int,
) -> dict[str, Any] | None:
    quick_check_id = execute_insert(
        """
        INSERT INTO resource_quick_checks (resource_id, question_text, options, display_order)
        VALUES (%s, %s, %s, %s)
        """,
        (resource_id, question_text, json.dumps(options), display_order),
    )
    export_all_content_to_xml()
    return get_resource_quick_check_by_id(quick_check_id)


def get_resource_quick_check_by_id(quick_check_id: int) -> dict[str, Any] | None:
    row = query_one(
        """
        SELECT id, resource_id, question_text, options, display_order
        FROM resource_quick_checks
        WHERE id = %s
        LIMIT 1
        """,
        (quick_check_id,),
    )
    if row:
        row["options"] = normalize_options(row.get("options"))
    return row


def update_resource_quick_check(
    quick_check_id: int,
    question_text: str,
    options: list[str],
    display_order: int,
) -> dict[str, Any] | None:
    execute(
        """
        UPDATE resource_quick_checks
        SET question_text = %s, options = %s, display_order = %s
        WHERE id = %s
        """,
        (question_text, json.dumps(options), display_order, quick_check_id),
    )
    export_all_content_to_xml()
    return get_resource_quick_check_by_id(quick_check_id)


def delete_resource_quick_check(quick_check_id: int) -> int:
    deleted = execute("DELETE FROM resource_quick_checks WHERE id = %s", (quick_check_id,))
    export_all_content_to_xml()
    return deleted


def _render_quick_check_block(resource: dict[str, Any]) -> str:
    resource_id = int(resource.get("id") or 0)
    quick_checks = get_resource_quick_checks(resource_id) if resource_id else []
    if not quick_checks:
        return ""

    blocks: list[str] = []
    for index, item in enumerate(quick_checks, start=1):
        options_html = "".join(f"<li>{option}</li>" for option in item.get("options") or [])
        margin_style = "margin-bottom:10px" if index < len(quick_checks) else ""
        blocks.append(
            f"""
        <div style="padding:12px;border:1px solid #e5e7eb;border-radius:10px;{margin_style}">
          <p style="font-weight:600;margin-bottom:6px">Q{index}. {item.get("question_text") or ""}</p>
          <ul>{options_html}</ul>
        </div>
        """.strip()
        )

    return """
      <section class="resource-section">
        <h4>Quick Self-Check</h4>
        {content}
      </section>
    """.replace("{content}", "".join(blocks))


def build_article_html(resource: dict[str, Any]) -> str:
    title = resource.get("title") or ""

    if title == "Laxmikanth Summary: Historical Development of the Constitution of India":
        return """
        <article class="xml-article">
          <section class="resource-section">
            <h4>Historical Development of the Constitution of India</h4>
            <p>
              This page presents a complete long-form historical timeline from Company rule to constitutional
              democracy, designed for revision, PYQ practice, and mains answer framing.
            </p>
            <img class="resource-banner" src="http://localhost:8001/assets/polity-guide/revision-1.svg" alt="Historical Development">
          </section>

          <section class="resource-section">
            <h4>1. Regulating Act, 1773</h4>
            <p>
              The first major parliamentary intervention in Company governance. It introduced central supervision and
              marked the beginning of constitutional control over the East India Company.
            </p>
            <ul>
              <li>Governor of Bengal became Governor-General of Bengal.</li>
              <li>Executive council created for governance decisions.</li>
              <li>Supreme Court established at Calcutta.</li>
            </ul>
          </section>

          <section class="resource-section">
            <h4>2. Pitt’s India Act, 1784</h4>
            <p>
              Established dual control system: Company for commerce, British Crown through Board of Control for
              political administration.
            </p>
            <ul>
              <li>Greater Crown oversight in Indian affairs.</li>
              <li>Strengthened central policy direction.</li>
              <li>Prepared ground for later centralization.</li>
            </ul>
          </section>

          <section class="resource-section">
            <h4>3. Charter Acts (1793, 1813, 1833, 1853)</h4>
            <p>
              Charter Acts progressively transformed Company rule from trade-centered entity to administrative authority.
            </p>
            <img class="resource-banner" src="http://localhost:8001/assets/local-gov/infographics.svg" alt="Charter Acts timeline">
            <ul>
              <li>1813: Company trade monopoly ended (except tea and China trade initially).</li>
              <li>1833: Governor-General of Bengal became Governor-General of India.</li>
              <li>1853: Legislative and executive functions began separating.</li>
            </ul>
          </section>

          <section class="resource-section">
            <h4>4. Government of India Act, 1858</h4>
            <p>
              After the Revolt of 1857, Company rule ended and power transferred directly to the British Crown.
            </p>
            <ul>
              <li>Secretary of State for India created.</li>
              <li>Viceroy became Crown representative in India.</li>
              <li>Start of formal Crown rule period.</li>
            </ul>
          </section>

          <section class="resource-section">
            <h4>5. Indian Councils Acts (1861, 1892, 1909)</h4>
            <p>
              These acts gradually expanded legislative councils and representation, though real power remained limited.
            </p>
            <ul>
              <li>1861: Legislative councils revived and expanded.</li>
              <li>1892: Indirect election elements introduced.</li>
              <li>1909 (Morley-Minto): Separate electorates introduced.</li>
            </ul>
          </section>

          <section class="resource-section">
            <h4>6. Government of India Act, 1919</h4>
            <p>
              Introduced dyarchy in provinces and expanded participation, but retained strong executive control at
              higher levels.
            </p>
            <ul>
              <li>Central and provincial subjects distinguished.</li>
              <li>Provincial dyarchy: transferred and reserved subjects.</li>
              <li>Bicameralism introduced at center.</li>
            </ul>
          </section>

          <section class="resource-section">
            <h4>7. Government of India Act, 1935</h4>
            <p>
              The most influential pre-independence constitutional framework; many administrative features influenced
              post-independence governance.
            </p>
            <img class="resource-banner" src="http://localhost:8001/assets/judgements/landmark-2.svg" alt="GOI Act 1935">
            <ul>
              <li>Provincial autonomy introduced.</li>
              <li>Federal scheme proposed (not fully implemented).</li>
              <li>Federal Court established.</li>
            </ul>
          </section>

          <section class="resource-section">
            <h4>8. Towards Independence (1940-1947)</h4>
            <ul>
              <li>August Offer (1940)</li>
              <li>Cripps Mission (1942)</li>
              <li>Cabinet Mission Plan (1946)</li>
              <li>Indian Independence Act (1947)</li>
            </ul>
            <p>
              These political-constitutional proposals eventually led to partition and formation of sovereign India.
            </p>
          </section>

          <section class="resource-section">
            <h4>9. Compact Revision Table</h4>
            <table style="width:100%;border-collapse:collapse;font-size:14px">
              <thead>
                <tr>
                  <th style="text-align:left;padding:8px;border:1px solid #d1d5db">Act / Phase</th>
                  <th style="text-align:left;padding:8px;border:1px solid #d1d5db">Core Constitutional Contribution</th>
                </tr>
              </thead>
              <tbody>
                <tr><td style="padding:8px;border:1px solid #d1d5db">1773</td><td style="padding:8px;border:1px solid #d1d5db">Parliamentary supervision begins</td></tr>
                <tr><td style="padding:8px;border:1px solid #d1d5db">1784</td><td style="padding:8px;border:1px solid #d1d5db">Dual control system</td></tr>
                <tr><td style="padding:8px;border:1px solid #d1d5db">1833</td><td style="padding:8px;border:1px solid #d1d5db">Administrative centralization</td></tr>
                <tr><td style="padding:8px;border:1px solid #d1d5db">1858</td><td style="padding:8px;border:1px solid #d1d5db">Crown rule starts</td></tr>
                <tr><td style="padding:8px;border:1px solid #d1d5db">1909</td><td style="padding:8px;border:1px solid #d1d5db">Separate electorates</td></tr>
                <tr><td style="padding:8px;border:1px solid #d1d5db">1919</td><td style="padding:8px;border:1px solid #d1d5db">Dyarchy in provinces</td></tr>
                <tr><td style="padding:8px;border:1px solid #d1d5db">1935</td><td style="padding:8px;border:1px solid #d1d5db">Provincial autonomy + federal blueprint</td></tr>
                <tr><td style="padding:8px;border:1px solid #d1d5db">1947</td><td style="padding:8px;border:1px solid #d1d5db">Sovereign transfer of power</td></tr>
              </tbody>
            </table>
          </section>

          <section class="resource-section">
            <h4>10. PYQ Focus and Mains Framing</h4>
            <ul>
              <li>Prelims: Act-year-feature matching questions.</li>
              <li>Mains: Evolution from colonial governance to democratic constitutionalism.</li>
              <li>Compare 1919 vs 1935 frequently for analytical answers.</li>
            </ul>
          </section>
        </article>
        """.strip()

    if title == "Laxmikanth Summary: Making of the Constitution":
        return """
        <article class="xml-article">
          <section class="resource-section">
            <h4>Laxmikanth Summary: Making of the Constitution</h4>
            <p>
              Full preparation page with chapter notes, timeline memory aids, committee matrix, quick quiz checks,
              and exam-oriented revision flow. This is designed to feel like a live study session.
            </p>
            <img class="resource-banner" src="http://localhost:8001/assets/judgements/landmark-4.svg" alt="Making of the Constitution">
          </section>

          <section class="resource-section">
            <h4>Table of Contents</h4>
            <ul>
              <li>Making of the Constitution: Idea and demand</li>
              <li>Constituent Assembly: composition and elections</li>
              <li>Working of the Assembly</li>
              <li>Committees of the Constituent Assembly</li>
              <li>Enforcement and commencement</li>
              <li>Criticism and evaluation</li>
            </ul>
          </section>

          <section class="resource-section">
            <h4>1. Making of the Constitution: Origin of the Idea</h4>
            <ul>
              <li>The idea of a Constituent Assembly gained momentum in the 1930s.</li>
              <li>National leadership demanded an Indian-made Constitution for a free India.</li>
              <li>Constitutional framing finally moved forward through the Cabinet Mission framework.</li>
            </ul>
            <p>
              In exam terms, remember the sequence: ideological demand -> political negotiation -> institutional setup.
            </p>
          </section>

          <section class="resource-section">
            <h4>2. Constituent Assembly: Composition and Election Method</h4>
            <p>
              The Constituent Assembly had representation from provinces and princely states, with indirect election
              for provincial seats and nomination-based participation from princely states.
            </p>
            <img class="resource-banner" src="http://localhost:8001/assets/polity-guide/revision-2.svg" alt="Constituent Assembly composition">
            <ul>
              <li>Original strength often remembered as 389 (pre-partition context).</li>
              <li>Provincial seats and state seats followed population-linked allocation principles.</li>
              <li>Partition changed the effective total and composition.</li>
            </ul>
          </section>

          <section class="resource-section">
            <h4>3. Working of the Constituent Assembly</h4>
            <ul>
              <li>First meeting: 9 December 1946.</li>
              <li>Temporary presiding arrangement followed by permanent president election.</li>
              <li>Objective Resolution laid ideological foundation for constitutional vision.</li>
              <li>Debates, amendments, and committee reports shaped the final draft.</li>
            </ul>
            <p>
              For prelims, keep dates crisp. For mains, focus on inclusive deliberation and constitutional philosophy.
            </p>
          </section>

          <section class="resource-section">
            <h4>4. Committees of the Constituent Assembly</h4>
            <p>
              Committee system was central to drafting quality. The Drafting Committee synthesized recommendations from
              multiple thematic committees into constitutional text.
            </p>
            <table style="width:100%;border-collapse:collapse;font-size:14px">
              <thead>
                <tr>
                  <th style="text-align:left;padding:8px;border:1px solid #d1d5db">Committee</th>
                  <th style="text-align:left;padding:8px;border:1px solid #d1d5db">Key Role</th>
                </tr>
              </thead>
              <tbody>
                <tr><td style="padding:8px;border:1px solid #d1d5db">Drafting Committee</td><td style="padding:8px;border:1px solid #d1d5db">Final text preparation and legal structuring</td></tr>
                <tr><td style="padding:8px;border:1px solid #d1d5db">Union Powers Committee</td><td style="padding:8px;border:1px solid #d1d5db">Distribution of central powers</td></tr>
                <tr><td style="padding:8px;border:1px solid #d1d5db">Union Constitution Committee</td><td style="padding:8px;border:1px solid #d1d5db">Framework of union governance</td></tr>
                <tr><td style="padding:8px;border:1px solid #d1d5db">Advisory Committee</td><td style="padding:8px;border:1px solid #d1d5db">Rights, minorities and safeguards</td></tr>
              </tbody>
            </table>
          </section>

          <section class="resource-section">
            <h4>5. Enactment and Enforcement</h4>
            <ul>
              <li>Draft discussed through readings and detailed clause scrutiny.</li>
              <li>Constitution adopted on 26 November 1949.</li>
              <li>Constitution came into force on 26 January 1950.</li>
            </ul>
            <img class="resource-banner" src="http://localhost:8001/assets/judgements/landmark-1.svg" alt="Enactment timeline">
          </section>

          <section class="resource-section">
            <h4>6. Criticism and Evaluation</h4>
            <p>
              Common criticisms include limited franchise context and indirect representation at that time. Yet, the
              Assembly is also recognized for depth of debate, accommodation of diversity, and institutional foresight.
            </p>
            <ul>
              <li>Not fully based on universal adult participation in original electoral setup.</li>
              <li>Still included broad ideological and social representation for its time.</li>
              <li>Produced a durable framework balancing rights, governance, and social change.</li>
            </ul>
          </section>

          <section class="resource-section">
            <h4>7. Quick Quiz Check (Live Practice)</h4>
            <div style="padding:12px;border:1px solid #e5e7eb;border-radius:10px;margin-bottom:10px">
              <p style="font-weight:600;margin-bottom:6px">Q1. Which sequence is correct?</p>
              <ul>
                <li>A. Enforcement -> Adoption -> First Meeting</li>
                <li>B. First Meeting -> Adoption -> Enforcement</li>
                <li>C. Adoption -> First Meeting -> Enforcement</li>
                <li>D. None of the above</li>
              </ul>
            </div>
            <div style="padding:12px;border:1px solid #e5e7eb;border-radius:10px">
              <p style="font-weight:600;margin-bottom:6px">Q2. For prelims, most tested area is:</p>
              <ul>
                <li>A. Poetry in debates</li>
                <li>B. Date-event and committee-chairperson mapping</li>
                <li>C. Only personalities</li>
                <li>D. Only chronology without institutions</li>
              </ul>
            </div>
          </section>

          <section class="resource-section">
            <h4>8. Final Revision Sheet</h4>
            <ul>
              <li>First meeting: 9 Dec 1946</li>
              <li>Drafting Committee: 29 Aug 1947</li>
              <li>Adoption: 26 Nov 1949</li>
              <li>Commencement: 26 Jan 1950</li>
              <li>Remember: adoption date is not same as commencement date</li>
            </ul>
          </section>
        </article>
        """.strip()

    resource_type = (resource.get("resource_type") or "document").lower()
    summary = resource.get("summary") or "Topic summary"
    meta_text = resource.get("meta_text") or "Study material"
    content_text = resource.get("content_text") or (
        f'This resource gives a structured preparation path for "{title}" with concept clarity, revision points, and exam focus.'
    )
    image_url = resource.get("thumbnail_url") or "http://localhost:8001/assets/local-gov/cheat-sheet.svg"

    study_flow_block = """
      <section class="resource-section">
        <h4>Study Flow (Live Prep Mode)</h4>
        <ul>
          <li>Step 1: Read the concept note end-to-end once.</li>
          <li>Step 2: Mark high-yield facts and constitutional keywords.</li>
          <li>Step 3: Attempt a quick MCQ check.</li>
          <li>Step 4: Revise with one-page pointers and return to PYQs.</li>
        </ul>
      </section>
    """

    if resource_type == "video":
        mode_block = """
          <section class="resource-section">
            <h4>Video Learning Plan</h4>
            <ul>
              <li>Watch once at normal speed for concept understanding.</li>
              <li>Rewatch key timestamps and build short notes.</li>
              <li>Convert notes into 5 bullet revision points.</li>
            </ul>
          </section>
        """
    elif resource_type == "quiz":
        mode_block = """
          <section class="resource-section">
            <h4>Quiz Attempt Strategy</h4>
            <ul>
              <li>First pass: answer with elimination method.</li>
              <li>Second pass: review wrong answers with reason tags.</li>
              <li>Third pass: revise weak subtopics only.</li>
            </ul>
          </section>
        """
    elif resource_type == "audio":
        mode_block = """
          <section class="resource-section">
            <h4>Audio Revision Strategy</h4>
            <ul>
              <li>Listen once for flow and overall narrative.</li>
              <li>Replay difficult segments and note key terms.</li>
              <li>Use notes for fast pre-exam recap.</li>
            </ul>
          </section>
        """
    elif resource_type == "flashcard":
        mode_block = """
          <section class="resource-section">
            <h4>Flashcard Drill Plan</h4>
            <ul>
              <li>Round 1: complete all cards for recall exposure.</li>
              <li>Round 2: separate weak cards and repeat.</li>
              <li>Round 3: convert weak cards into one-line notes.</li>
            </ul>
          </section>
        """
    else:
        mode_block = """
          <section class="resource-section">
            <h4>Document Reading Strategy</h4>
            <ul>
              <li>First read for structure and sequence.</li>
              <li>Second read for facts, articles, dates, committees.</li>
              <li>Third read for exam framing and PYQ links.</li>
            </ul>
          </section>
        """

    historical_block = ""
    if "historical" in title.lower() or "development" in title.lower():
        historical_block = """
          <section class="resource-section">
            <h4>Historical Timeline Focus</h4>
            <table style="width:100%;border-collapse:collapse;font-size:14px">
              <thead>
                <tr>
                  <th style="text-align:left;padding:8px;border:1px solid #d1d5db">Phase</th>
                  <th style="text-align:left;padding:8px;border:1px solid #d1d5db">What to Remember</th>
                </tr>
              </thead>
              <tbody>
                <tr><td style="padding:8px;border:1px solid #d1d5db">Company Rule</td><td style="padding:8px;border:1px solid #d1d5db">Regulating Act, Pitt's Act, Charter Acts</td></tr>
                <tr><td style="padding:8px;border:1px solid #d1d5db">Crown Rule</td><td style="padding:8px;border:1px solid #d1d5db">1858 transfer of power, councils reforms</td></tr>
                <tr><td style="padding:8px;border:1px solid #d1d5db">Late Colonial</td><td style="padding:8px;border:1px solid #d1d5db">1919, 1935 and constitutional evolution</td></tr>
                <tr><td style="padding:8px;border:1px solid #d1d5db">Transition</td><td style="padding:8px;border:1px solid #d1d5db">1946 Assembly to 1950 commencement</td></tr>
              </tbody>
            </table>
          </section>
        """

    self_check_block = _render_quick_check_block(resource)

    return f"""
    <article class="xml-article">
      <section class="resource-section">
        <h4>{title}</h4>
        <p>{summary} · {meta_text}</p>
        <p>{content_text}</p>
        <img class="resource-banner" src="{image_url}" alt="{title}">
      </section>
      {study_flow_block}
      {mode_block}
      {historical_block}
      {self_check_block}
      <section class="resource-section">
        <h4>Exam Action Checklist</h4>
        <ul>
          <li>Mark key terms and constitutional/legal anchors.</li>
          <li>Revise this page once in 24 hours.</li>
          <li>Attempt one topic test and one PYQ set.</li>
          <li>Write 5-line mains-ready summary.</li>
        </ul>
      </section>
    </article>
    """.strip()


def build_aside_html(resource: dict[str, Any]) -> str:
    return (
        "<div class=\"resource-sidecard\"><h5>Resource Info</h5>"
        f"<p>{resource.get('summary') or 'Study material'}</p>"
        f"<p style=\"margin-top:8px\">{resource.get('meta_text') or 'Exam preparation content'}</p></div>"
        "<div class=\"resource-sidecard\"><h5>How To Use</h5>"
        "<ul><li>Read complete timeline once.</li><li>Revise table + checklist.</li><li>Solve MCQs and PYQs.</li></ul></div>"
        "<div class=\"resource-sidecard\"><h5>Target</h5>"
        "<p>Finish this page in one focused session and revise again before prelims practice.</p></div>"
    )


def build_sections(resource: dict[str, Any]) -> list[dict[str, Any]]:
    title = resource.get("title") or ""
    if title == "Laxmikanth Summary: Making of the Constitution":
        return [
            {
                "heading": "Overview",
                "body": "This study note explains how the Indian Constitution was framed and why the Constituent Assembly is important.",
                "image_url": resource.get("thumbnail_url"),
                "bullets": [
                    "Cabinet Mission Plan laid the foundation.",
                    "Assembly included jurists and political leaders.",
                    "Drafting and debates were iterative.",
                ],
            }
        ]
    return [
        {
            "heading": "Overview",
            "body": resource.get("content_text")
            or f"This resource covers the core preparation angle for \"{title}\" with exam-oriented framing.",
            "image_url": resource.get("thumbnail_url"),
            "bullets": [
                f"Primary focus: {resource.get('summary') or 'Topic understanding'}",
                f"Study metadata: {resource.get('meta_text') or 'Structured revision'}",
            ],
        }
    ]
