import json
from pathlib import Path
from xml.etree import ElementTree as ET

from .config import BASE_DIR
from .db import query_all


XML_CONTENT_DIR = BASE_DIR / "python-backend" / "content_xml"
SUBJECT_DIR = XML_CONTENT_DIR / "subjects"
CHAPTER_DIR = XML_CONTENT_DIR / "chapters"
TOPIC_DIR = XML_CONTENT_DIR / "topics"
QUESTION_DIR = XML_CONTENT_DIR / "questions"
CHAPTER_ENTRY_DIR = XML_CONTENT_DIR / "chapter_entries"
ENTRY_RESOURCE_DIR = XML_CONTENT_DIR / "entry_resources"
QUICK_CHECK_DIR = XML_CONTENT_DIR / "resource_quick_checks"
FOLDER_SUBJECTS = [
    {
        "id": 7,
        "name": "Maths",
        "exam_id": "JEE",
        "icon": "M",
        "priority_level": "High Priority",
        "supported_exams": ["JEE Main", "JEE Advanced", "Board Exams"],
        "accent_color": "#2563EB",
        "root": XML_CONTENT_DIR / "maths" / "Maths",
    },
    {
        "id": 8,
        "name": "NDA",
        "exam_id": "NDA",
        "icon": "N",
        "priority_level": "High Priority",
        "supported_exams": ["NDA"],
        "accent_color": "#0F766E",
        "root": XML_CONTENT_DIR / "nda" / "NDA",
    },
]


def _ensure_dirs() -> None:
    for path in (
        XML_CONTENT_DIR,
        SUBJECT_DIR,
        CHAPTER_DIR,
        TOPIC_DIR,
        QUESTION_DIR,
        CHAPTER_ENTRY_DIR,
        ENTRY_RESOURCE_DIR,
        QUICK_CHECK_DIR,
    ):
        path.mkdir(parents=True, exist_ok=True)


def _clear_xml_files(directory: Path) -> None:
    if not directory.exists():
        return
    for file_path in directory.glob("*.xml"):
        file_path.unlink()


def _append_text(parent: ET.Element, tag: str, value: object) -> None:
    child = ET.SubElement(parent, tag)
    child.text = "" if value is None else str(value)


def _write_xml(path: Path, root: ET.Element) -> None:
    tree = ET.ElementTree(root)
    tree.write(path, encoding="utf-8", xml_declaration=True)


def _to_int(value: str | None, default: int = 0) -> int:
    try:
        return int((value or "").strip())
    except Exception:
        return default


def _to_optional_text(value: str | None) -> str | None:
    text = (value or "").strip()
    return text or None


def _parse_options(root: ET.Element) -> list[str]:
    options_parent = root.find("options")
    if options_parent is None:
        return []
    return [str((item.text or "")).strip() for item in options_parent.findall("option")]


def _folder_subject_by_id(subject_id: int) -> dict[str, object] | None:
    return next((item for item in FOLDER_SUBJECTS if int(item["id"]) == int(subject_id)), None)


def _iter_leaf_content_files(root: Path) -> list[Path]:
    if not root.exists():
        return []
    paths = sorted(root.rglob("content.xml"))
    return [path for path in paths if path.is_file()]


def _parse_folder_content_xml(path: Path) -> dict[str, object]:
    root = ET.parse(path).getroot()
    paragraphs = [str((item.text or "")).strip() for item in root.findall("./last_page_content/paragraph") if (item.text or "").strip()]
    full_paragraphs = [str((item.text or "")).strip() for item in root.findall("./full_content/paragraph") if (item.text or "").strip()]
    images = []
    for item in root.findall("./images/image"):
        data_uri = str(item.text or "").strip()
        if not data_uri:
            continue
        images.append(
            {
                "index": _to_int(item.attrib.get("index"), len(images) + 1),
                "page_number": _to_int(item.attrib.get("page_number")),
                "page_index": _to_int(item.attrib.get("page_index"), 1),
                "is_last_page": str(item.attrib.get("is_last_page", "")).strip().lower() == "true",
                "filename": str(item.attrib.get("filename", "")).strip(),
                "content_type": str(item.attrib.get("content_type", "")).strip(),
                "data_uri": data_uri,
            }
        )
    last_page_images = [dict(item) for item in images if bool(item["is_last_page"])]
    return {
        "path": path,
        "main_topic": root.findtext("main_topic") or "",
        "date_folder": root.findtext("date_folder") or "",
        "unit_title": root.findtext("unit_title") or root.findtext("date_folder") or path.parent.name,
        "side_heading": root.findtext("side_heading") or path.parent.name,
        "subject": root.findtext("subject") or "",
        "source_file": root.findtext("source_file") or "",
        "source_drive_folder_id": root.findtext("source_drive_folder_id") or "",
        "total_pages_detected": _to_int(root.findtext("total_pages_detected")),
        "last_page_number": _to_int(root.findtext("last_page_number")),
        "full_paragraph_count": _to_int(root.findtext("full_paragraph_count")),
        "paragraph_count": _to_int(root.findtext("paragraph_count")),
        "image_count": _to_int(root.findtext("image_count"), len(images)),
        "last_page_image_count": _to_int(root.findtext("last_page_image_count"), len(last_page_images)),
        "note": root.findtext("note") or "",
        "full_text": root.findtext("full_text") or "",
        "last_page_text": root.findtext("last_page_text") or "",
        "full_paragraphs": full_paragraphs,
        "paragraphs": paragraphs,
        "images": images,
        "last_page_images": last_page_images,
    }


def _extract_unit_order(title: str) -> int:
    import re

    match = re.search(r"unit\s*-\s*(\d+)", title, re.IGNORECASE)
    return int(match.group(1)) if match else 0


def _folder_chapters(subject_id: int) -> list[dict[str, object]]:
    subject = _folder_subject_by_id(subject_id)
    if not subject:
        return []
    root = Path(subject["root"])
    if not root.exists():
        return []
    children = [path for path in root.iterdir() if path.is_dir()]
    chapters: list[dict[str, object]] = []
    for index, child in enumerate(children, start=1):
        leaf_files = _iter_leaf_content_files(child)
        title = child.name
        sort_key = index
        if int(subject_id) == 7 and leaf_files:
            first_payload = _parse_folder_content_xml(leaf_files[0])
            sort_key = _extract_unit_order(str(first_payload["unit_title"])) or index
        chapters.append(
            {
                "id": int(subject_id) * 1000 + index,
                "subject_id": int(subject_id),
                "title": title,
                "total_topics": len(leaf_files) or 1,
                "resource_summary": f"{len(leaf_files) or 1} imported item",
                "topic_count": len(leaf_files) or 1,
                "completed_topics": 0,
                "progress_percent": 0,
                "_path": child,
                "_sort_key": sort_key,
            }
        )
    chapters.sort(key=lambda item: (int(item["_sort_key"]), str(item["title"]).lower()))
    for new_index, item in enumerate(chapters, start=1):
        item["id"] = int(subject_id) * 1000 + new_index
    return chapters


def _folder_topics(chapter_id: int) -> list[dict[str, object]]:
    subject_id = int(chapter_id) // 1000
    chapters = _folder_chapters(subject_id)
    chapter = next((item for item in chapters if int(item["id"]) == int(chapter_id)), None)
    if not chapter:
        return []
    leaf_files = _iter_leaf_content_files(Path(chapter["_path"]))
    items: list[dict[str, object]] = []
    for index, path in enumerate(leaf_files, start=1):
        payload = _parse_folder_content_xml(path)
        title = str(payload["side_heading"] or payload["unit_title"] or path.parent.name)
        items.append(
            {
                "id": int(chapter_id) * 10 + index,
                "chapter_id": int(chapter_id),
                "title": title,
                "difficulty": "Medium",
                "is_important": 1,
                "is_completed": 0,
                "_path": path,
            }
        )
    return items


def _folder_chapter_entries(chapter_id: int) -> list[dict[str, object]]:
    topics = _folder_topics(chapter_id)
    items: list[dict[str, object]] = []
    for index, topic in enumerate(topics, start=1):
        payload = _parse_folder_content_xml(Path(topic["_path"]))
        meta_parts = []
        if int(payload["total_pages_detected"]):
            meta_parts.append(f"Doc | {int(payload['total_pages_detected'])} pages")
        if str(payload["note"]).strip():
            meta_parts.append(str(payload["note"]).strip())
        items.append(
            {
                "id": int(chapter_id) * 100 + index,
                "chapter_id": int(chapter_id),
                "title": str(topic["title"]),
                "entry_type": "document",
                "meta_text": " | ".join(meta_parts) or "Imported content",
                "image_url": None,
                "display_order": index,
                "_path": topic["_path"],
            }
        )
    return items


def _split_inline_options(text: str) -> list[str]:
    import re

    normalized = " ".join((text or "").split())
    matches = re.findall(r"([a-dA-D]\)\s.*?)(?=\s+[a-dA-D]\)\s|$)", normalized)
    return [item.strip() for item in matches if item.strip()]


def _split_answer_explanation(text: str) -> tuple[str, str | None]:
    import re

    normalized = " ".join((text or "").split())
    match = re.match(r"^(Answer:\s*.*?)(?:\s+(Explanation:\s*.*))?$", normalized, re.IGNORECASE)
    if match:
        answer = (match.group(1) or "").strip()
        explanation = (match.group(2) or "").strip() or None
        return answer, explanation
    return normalized, None


def _is_question_line(text: str) -> bool:
    import re

    return bool(re.match(r"^(Q\d+[\.\)]?|Question\s*:)", text.strip(), re.IGNORECASE))


def _is_mcq_option_line(text: str) -> bool:
    return len(_split_inline_options(text)) >= 2


def _is_heading_line(text: str) -> bool:
    import re

    cleaned = text.strip()
    if not cleaned or len(cleaned) > 140:
        return False
    if _is_question_line(cleaned) or cleaned.lower().startswith(("answer:", "explanation:")):
        return False
    if _is_mcq_option_line(cleaned):
        return False
    if cleaned.lower().startswith(
        (
            "introduction",
            "conclusion",
            "balanced approach",
            "comparison table",
            "key sources",
            "key types",
            "characteristics",
            "limitations",
            "definition",
            "definitions",
            "formula",
            "formulas",
            "example questions",
            "practice questions",
            "mcqs",
            "multiple choice questions",
            "important mcq",
            "key takeaways",
        )
    ):
        return True
    if re.match(r"^[IVXLC]+\.\s+", cleaned):
        return True
    if re.match(r"^\d+(\.\d+)*\s+[A-Z]", cleaned):
        return True
    if cleaned.endswith(":") and len(cleaned.split()) <= 10:
        return True
    if "." not in cleaned and len(cleaned.split()) <= 12:
        alpha_ratio = sum(char.isalpha() for char in cleaned) / max(len(cleaned), 1)
        if alpha_ratio > 0.6:
            return True
    return False


def _group_folder_paragraphs(paragraphs: list[str], fallback_heading: str) -> list[dict[str, object]]:
    sections: list[dict[str, object]] = []
    current = {"heading": fallback_heading, "blocks": []}

    def push_current() -> None:
        nonlocal current
        if current["blocks"]:
            sections.append(current)
        current = {"heading": fallback_heading, "blocks": []}

    for raw in paragraphs:
        paragraph = str(raw).strip()
        if not paragraph:
            continue
        if _is_heading_line(paragraph):
            if not current["blocks"]:
                current["heading"] = paragraph.rstrip(":")
                continue
            push_current()
            current = {"heading": paragraph.rstrip(":"), "blocks": []}
            continue
        if _is_question_line(paragraph):
            current["blocks"].append({"type": "question", "text": paragraph})
            continue
        if _is_mcq_option_line(paragraph):
            current["blocks"].append({"type": "options", "items": _split_inline_options(paragraph)})
            continue
        if paragraph.lower().startswith("answer:"):
            answer, explanation = _split_answer_explanation(paragraph)
            current["blocks"].append({"type": "answer", "text": answer})
            if explanation:
                current["blocks"].append({"type": "explanation", "text": explanation})
            continue
        if paragraph.lower().startswith("explanation:"):
            current["blocks"].append({"type": "explanation", "text": paragraph})
            continue
        current["blocks"].append({"type": "paragraph", "text": paragraph})

    push_current()
    if sections:
        return sections
    return [
        {
            "heading": fallback_heading,
            "blocks": [{"type": "paragraph", "text": item} for item in paragraphs[:40]],
        }
    ]


def _build_folder_article_html(payload: dict[str, object]) -> str:
    import html as _html

    heading = str(payload["side_heading"] or payload["unit_title"])
    body_paragraphs = [str(item).strip() for item in list(payload["full_paragraphs"] or payload["paragraphs"]) if str(item).strip()]
    all_images = [dict(item) for item in list(payload.get("images") or []) if str(item.get("data_uri") or "").strip()]
    last_page_images = [dict(item) for item in list(payload.get("last_page_images") or []) if str(item.get("data_uri") or "").strip()]
    grouped_sections = _group_folder_paragraphs(body_paragraphs[:1600], heading)

    parts = [
        '<article class="xml-article">',
        '<section class="resource-section">',
        f"<h3>{_html.escape(heading)}</h3>",
    ]
    if payload.get("subject"):
        parts.append(f"<p><strong>Subject:</strong> {_html.escape(str(payload['subject']))}</p>")
    if payload.get("date_folder"):
        parts.append(f"<p><strong>Date Folder:</strong> {_html.escape(str(payload['date_folder']))}</p>")
    if payload.get("source_file"):
        parts.append(f"<p><strong>Source File:</strong> {_html.escape(str(payload['source_file']))}</p>")
    if all_images:
        hero_image = all_images[0]
        parts.append(
            f"<img class=\"resource-banner\" src=\"{_html.escape(str(hero_image['data_uri']))}\" "
            f"alt=\"{_html.escape(str(hero_image.get('filename') or heading))}\">"
        )
    parts.append("</section>")

    for section in grouped_sections:
        parts.append('<section class="resource-section">')
        parts.append(f"<h4>{_html.escape(str(section['heading']))}</h4>")
        options_open = False

        def close_options() -> None:
            nonlocal options_open
            if options_open:
                parts.append("</ul>")
                options_open = False

        for block in section["blocks"]:
            block_type = str(block["type"])
            if block_type == "question":
                close_options()
                parts.append(f"<h5>{_html.escape(str(block['text']))}</h5>")
            elif block_type == "options":
                if not options_open:
                    parts.append("<ul>")
                    options_open = True
                for option in block["items"]:
                    parts.append(f"<li>{_html.escape(str(option))}</li>")
            elif block_type == "answer":
                close_options()
                parts.append(f"<p><strong>{_html.escape(str(block['text']))}</strong></p>")
            elif block_type == "explanation":
                close_options()
                parts.append(f"<p>{_html.escape(str(block['text']))}</p>")
            else:
                close_options()
                parts.append(f"<p>{_html.escape(str(block['text']))}</p>")
        close_options()
        parts.append("</section>")

    if payload["paragraphs"] and payload["paragraphs"] != body_paragraphs:
        parts.append('<section class="resource-section">')
        parts.append("<h4>Last Page Content</h4>")
        for paragraph in payload["paragraphs"][:80]:
            parts.append(f"<p>{_html.escape(str(paragraph))}</p>")
        parts.append("</section>")
    if last_page_images:
        parts.append('<section class="resource-section">')
        parts.append("<h4>Last Page Images</h4>")
        for image in last_page_images[:12]:
            parts.append(
                f"<img class=\"resource-banner\" src=\"{_html.escape(str(image['data_uri']))}\" "
                f"alt=\"{_html.escape(str(image.get('filename') or heading))}\">"
            )
        parts.append("</section>")
    parts.append("</article>")
    return "".join(parts)


def _build_folder_sections(payload: dict[str, object]) -> list[dict[str, object]]:
    body_paragraphs = list(payload["full_paragraphs"] or payload["paragraphs"])
    all_images = [dict(item) for item in list(payload.get("images") or []) if str(item.get("data_uri") or "").strip()]
    hero_image = str((all_images[0] if all_images else {}).get("data_uri") or "") or None
    if body_paragraphs:
        grouped_sections = _group_folder_paragraphs(
            [str(item).strip() for item in body_paragraphs if str(item).strip()][:1600],
            str(payload["side_heading"] or payload["unit_title"]),
        )
        items: list[dict[str, object]] = []
        for section in grouped_sections[:20]:
            prose = [str(block["text"]) for block in section["blocks"] if str(block["type"]) in {"paragraph", "explanation"}]
            bullets: list[str] = []
            for block in section["blocks"]:
                if str(block["type"]) == "options":
                    bullets.extend([str(item) for item in block["items"][:4]])
                elif str(block["type"]) == "question" and len(bullets) < 4:
                    bullets.append(str(block["text"]))
                elif str(block["type"]) == "paragraph" and len(bullets) < 4:
                    bullets.append(str(block["text"]))
            items.append(
                {
                    "heading": str(section["heading"]),
                    "body": " ".join(prose[:3])[:1200] if prose else str(payload["note"] or ""),
                    "image_url": hero_image,
                    "bullets": bullets[:6],
                }
            )
        if items:
            return items
        return [
            {
                "heading": str(payload["side_heading"] or payload["unit_title"]),
                "body": str(payload["full_text"] or payload["last_page_text"]),
                "image_url": hero_image,
                "bullets": [str(item) for item in body_paragraphs[:6]],
            }
        ]
    return [
        {
            "heading": str(payload["side_heading"] or payload["unit_title"]),
            "body": str(payload["note"] or "Imported XML content"),
            "image_url": hero_image,
            "bullets": [],
        }
    ]

def _folder_entry_resources(entry_id: int) -> list[dict[str, object]]:
    chapter_id = int(entry_id) // 100
    entries = _folder_chapter_entries(chapter_id)
    entry = next((item for item in entries if int(item["id"]) == int(entry_id)), None)
    if not entry:
        return []
    payload = _parse_folder_content_xml(Path(entry["_path"]))
    hero_image = str(((payload.get("images") or [{}])[0]).get("data_uri") or "") or None
    return [
        {
            "id": int(entry_id) * 10 + 1,
            "chapter_entry_id": int(entry_id),
            "title": str(entry["title"]),
            "resource_type": "document",
            "summary": str(payload["side_heading"] or payload["unit_title"]),
            "meta_text": str(entry["meta_text"] or "Imported content"),
            "thumbnail_url": hero_image,
            "content_text": str(payload["full_text"] or payload["last_page_text"] or payload["note"]),
            "display_order": 1,
            "article_html": _build_folder_article_html(payload),
            "aside_html": f"<div class=\"resource-sidecard\"><h5>Source</h5><p>{payload['source_file'] or 'Folder XML'}</p></div>",
            "sections": _build_folder_sections(payload),
        }
    ]


def export_all_content_to_xml() -> None:
    from .services import build_article_html, build_aside_html, build_sections

    _ensure_dirs()
    _clear_xml_files(SUBJECT_DIR)
    _clear_xml_files(CHAPTER_DIR)
    _clear_xml_files(TOPIC_DIR)
    _clear_xml_files(QUESTION_DIR)
    _clear_xml_files(CHAPTER_ENTRY_DIR)
    _clear_xml_files(ENTRY_RESOURCE_DIR)
    _clear_xml_files(QUICK_CHECK_DIR)

    subjects = query_all(
        """
        SELECT id, name, exam_id, icon, total_chapters, priority_level, supported_exams, preview_points, accent_color
        FROM subjects
        ORDER BY id
        """
    )
    for row in subjects:
        root = ET.Element("subject")
        _append_text(root, "id", row.get("id"))
        _append_text(root, "name", row.get("name"))
        _append_text(root, "exam_id", row.get("exam_id"))
        _append_text(root, "icon", row.get("icon"))
        _append_text(root, "total_chapters", row.get("total_chapters"))
        _append_text(root, "priority_level", row.get("priority_level"))
        _append_text(root, "supported_exams_json", row.get("supported_exams"))
        _append_text(root, "preview_points_json", row.get("preview_points"))
        _append_text(root, "accent_color", row.get("accent_color"))
        _write_xml(SUBJECT_DIR / f"{int(row['id'])}.xml", root)

    chapters = query_all(
        """
        SELECT id, subject_id, title, total_topics, resource_summary
        FROM chapters
        ORDER BY id
        """
    )
    for row in chapters:
        root = ET.Element("chapter")
        _append_text(root, "id", row.get("id"))
        _append_text(root, "subject_id", row.get("subject_id"))
        _append_text(root, "title", row.get("title"))
        _append_text(root, "total_topics", row.get("total_topics"))
        _append_text(root, "resource_summary", row.get("resource_summary"))
        _write_xml(CHAPTER_DIR / f"{int(row['id'])}.xml", root)

    topics = query_all(
        """
        SELECT id, chapter_id, title, difficulty, is_important
        FROM topics
        ORDER BY id
        """
    )
    for row in topics:
        root = ET.Element("topic")
        _append_text(root, "id", row.get("id"))
        _append_text(root, "chapter_id", row.get("chapter_id"))
        _append_text(root, "title", row.get("title"))
        _append_text(root, "difficulty", row.get("difficulty"))
        _append_text(root, "is_important", row.get("is_important"))
        _write_xml(TOPIC_DIR / f"{int(row['id'])}.xml", root)

    questions = query_all(
        """
        SELECT q.id, q.topic_id, t.chapter_id, q.question, q.options, q.answer, q.year, q.exam
        FROM questions q
        INNER JOIN topics t ON t.id = q.topic_id
        ORDER BY q.id
        """
    )
    for row in questions:
        root = ET.Element("question")
        _append_text(root, "id", row.get("id"))
        _append_text(root, "topic_id", row.get("topic_id"))
        _append_text(root, "chapter_id", row.get("chapter_id"))
        _append_text(root, "question_text", row.get("question"))
        options_parent = ET.SubElement(root, "options")
        raw_options = row.get("options")
        try:
            options = json.loads(raw_options) if isinstance(raw_options, str) else list(raw_options or [])
        except Exception:
            options = []
        for option in options:
            _append_text(options_parent, "option", option)
        _append_text(root, "answer", row.get("answer"))
        _append_text(root, "year", row.get("year"))
        _append_text(root, "exam", row.get("exam"))
        _write_xml(QUESTION_DIR / f"{int(row['id'])}.xml", root)

    chapter_entries = query_all(
        "SELECT id, chapter_id, title, entry_type, meta_text, image_url, display_order FROM chapter_entries ORDER BY id"
    )
    for row in chapter_entries:
        root = ET.Element("chapter_entry")
        _append_text(root, "id", row.get("id"))
        _append_text(root, "chapter_id", row.get("chapter_id"))
        _append_text(root, "title", row.get("title"))
        _append_text(root, "entry_type", row.get("entry_type"))
        _append_text(root, "meta_text", row.get("meta_text"))
        _append_text(root, "image_url", row.get("image_url"))
        _append_text(root, "display_order", row.get("display_order"))
        _write_xml(CHAPTER_ENTRY_DIR / f"{int(row['id'])}.xml", root)

    entry_resources = query_all(
        """
        SELECT id, chapter_entry_id, title, resource_type, summary, meta_text, thumbnail_url, content_text, display_order
        FROM entry_resources
        ORDER BY id
        """
    )
    for row in entry_resources:
        resource_payload = {
            "id": row.get("id"),
            "chapter_entry_id": row.get("chapter_entry_id"),
            "title": row.get("title"),
            "resource_type": row.get("resource_type"),
            "summary": row.get("summary"),
            "meta_text": row.get("meta_text"),
            "thumbnail_url": row.get("thumbnail_url"),
            "content_text": row.get("content_text"),
            "display_order": row.get("display_order"),
        }
        root = ET.Element("entry_resource")
        _append_text(root, "id", row.get("id"))
        _append_text(root, "chapter_entry_id", row.get("chapter_entry_id"))
        _append_text(root, "title", row.get("title"))
        _append_text(root, "resource_type", row.get("resource_type"))
        _append_text(root, "summary", row.get("summary"))
        _append_text(root, "meta_text", row.get("meta_text"))
        _append_text(root, "thumbnail_url", row.get("thumbnail_url"))
        _append_text(root, "content_text", row.get("content_text"))
        _append_text(root, "display_order", row.get("display_order"))
        _append_text(root, "article_html", build_article_html(resource_payload))
        _append_text(root, "aside_html", build_aside_html(resource_payload))
        _append_text(root, "sections_json", json.dumps(build_sections(resource_payload)))
        _write_xml(ENTRY_RESOURCE_DIR / f"{int(row['id'])}.xml", root)

    quick_checks = query_all(
        "SELECT id, resource_id, question_text, options, display_order FROM resource_quick_checks ORDER BY id"
    )
    for row in quick_checks:
        root = ET.Element("resource_quick_check")
        _append_text(root, "id", row.get("id"))
        _append_text(root, "resource_id", row.get("resource_id"))
        _append_text(root, "question_text", row.get("question_text"))
        options_parent = ET.SubElement(root, "options")
        raw_options = row.get("options")
        try:
            options = json.loads(raw_options) if isinstance(raw_options, str) else list(raw_options or [])
        except Exception:
            options = []
        for option in options:
            _append_text(options_parent, "option", option)
        _append_text(root, "display_order", row.get("display_order"))
        _write_xml(QUICK_CHECK_DIR / f"{int(row['id'])}.xml", root)


def load_chapter_entries_from_xml(chapter_id: int) -> list[dict[str, object]]:
    folder_items = _folder_chapter_entries(chapter_id)
    if folder_items:
        return folder_items
    if not CHAPTER_ENTRY_DIR.exists():
        return []
    items: list[dict[str, object]] = []
    for path in CHAPTER_ENTRY_DIR.glob("*.xml"):
        root = ET.parse(path).getroot()
        item = {
            "id": _to_int(root.findtext("id")),
            "chapter_id": _to_int(root.findtext("chapter_id")),
            "title": root.findtext("title") or "",
            "entry_type": root.findtext("entry_type") or "subtopic",
            "meta_text": _to_optional_text(root.findtext("meta_text")),
            "image_url": _to_optional_text(root.findtext("image_url")),
            "display_order": _to_int(root.findtext("display_order"), 1),
        }
        if int(item["chapter_id"]) == int(chapter_id):
            items.append(item)
    items.sort(key=lambda item: (int(item["display_order"]), int(item["id"])))
    return items


def load_subjects_from_xml(exam_id: str = "", search: str = "") -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    exam_id = exam_id.strip().lower()
    search = search.strip().lower()
    if SUBJECT_DIR.exists():
        for path in SUBJECT_DIR.glob("*.xml"):
            root = ET.parse(path).getroot()
            supported_exams_json = root.findtext("supported_exams_json") or "[]"
            preview_points_json = root.findtext("preview_points_json") or "[]"
            try:
                supported_exams = json.loads(supported_exams_json)
            except Exception:
                supported_exams = []
            try:
                preview_points = json.loads(preview_points_json)
            except Exception:
                preview_points = []
            item = {
                "id": _to_int(root.findtext("id")),
                "name": root.findtext("name") or "",
                "exam_id": root.findtext("exam_id") or "",
                "icon": _to_optional_text(root.findtext("icon")),
                "total_chapters": _to_int(root.findtext("total_chapters")),
                "priority_level": _to_optional_text(root.findtext("priority_level")),
                "supported_exams": supported_exams,
                "preview_points": preview_points,
                "accent_color": _to_optional_text(root.findtext("accent_color")),
                "chapter_count": _to_int(root.findtext("total_chapters")),
                "topic_count": len(load_topics_from_xml_by_subject(_to_int(root.findtext("id")))),
                "completed_topics": 0,
                "progress_percent": 0,
                "learning_status": "not_started",
                "action_label": "Start",
                "is_bookmarked": False,
            }
            if exam_id and str(item["exam_id"]).lower() != exam_id:
                continue
            if search and search not in str(item["name"]).lower():
                continue
            items.append(item)
    for subject in FOLDER_SUBJECTS:
        chapters = _folder_chapters(int(subject["id"]))
        if not chapters:
            continue
        item = {
            "id": int(subject["id"]),
            "name": str(subject["name"]),
            "exam_id": str(subject["exam_id"]),
            "icon": str(subject["icon"]),
            "total_chapters": len(chapters),
            "priority_level": str(subject["priority_level"]),
            "supported_exams": list(subject["supported_exams"]),
            "preview_points": [str(chapter["title"]) for chapter in chapters[:3]],
            "accent_color": str(subject["accent_color"]),
            "chapter_count": len(chapters),
            "topic_count": sum(len(_folder_topics(int(chapter["id"]))) for chapter in chapters),
            "completed_topics": 0,
            "progress_percent": 0,
            "learning_status": "not_started",
            "action_label": "Start",
            "is_bookmarked": False,
        }
        if exam_id and str(item["exam_id"]).lower() != exam_id:
            continue
        if search and search not in str(item["name"]).lower():
            continue
        items.append(item)
    items.sort(key=lambda item: int(item["id"]))
    return items


def load_chapters_from_xml(subject_id: int) -> list[dict[str, object]]:
    folder_items = _folder_chapters(subject_id)
    if folder_items:
        return [
            {key: value for key, value in item.items() if not str(key).startswith("_")}
            for item in folder_items
        ]
    if not CHAPTER_DIR.exists():
        return []
    items: list[dict[str, object]] = []
    for path in CHAPTER_DIR.glob("*.xml"):
        root = ET.parse(path).getroot()
        item = {
            "id": _to_int(root.findtext("id")),
            "subject_id": _to_int(root.findtext("subject_id")),
            "title": root.findtext("title") or "",
            "total_topics": _to_int(root.findtext("total_topics")),
            "resource_summary": _to_optional_text(root.findtext("resource_summary")),
            "topic_count": len(load_topics_from_xml(_to_int(root.findtext("id")))),
            "completed_topics": 0,
            "progress_percent": 0,
        }
        if int(item["subject_id"]) == int(subject_id):
            items.append(item)
    items.sort(key=lambda item: int(item["id"]))
    return items


def load_topics_from_xml(chapter_id: int) -> list[dict[str, object]]:
    folder_items = _folder_topics(chapter_id)
    if folder_items:
        return [
            {key: value for key, value in item.items() if not str(key).startswith("_")}
            for item in folder_items
        ]
    if not TOPIC_DIR.exists():
        return []
    items: list[dict[str, object]] = []
    for path in TOPIC_DIR.glob("*.xml"):
        root = ET.parse(path).getroot()
        item = {
            "id": _to_int(root.findtext("id")),
            "chapter_id": _to_int(root.findtext("chapter_id")),
            "title": root.findtext("title") or "",
            "difficulty": root.findtext("difficulty") or "Medium",
            "is_important": _to_int(root.findtext("is_important")),
            "is_completed": 0,
        }
        if int(item["chapter_id"]) == int(chapter_id):
            items.append(item)
    items.sort(key=lambda item: int(item["id"]))
    return items


def load_topics_from_xml_by_subject(subject_id: int) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    for chapter in load_chapters_from_xml(subject_id):
        items.extend(load_topics_from_xml(int(chapter["id"])))
    return items


def load_questions_from_xml(chapter_id: int, exam: str | None = None) -> list[dict[str, object]]:
    if not QUESTION_DIR.exists():
        return []
    items: list[dict[str, object]] = []
    normalized_exam = (exam or "").strip().lower()
    chapter_topics = {int(topic["id"]): topic for topic in load_topics_from_xml(chapter_id)}
    chapter = next((item for item in load_chapters_from_xml_by_id(chapter_id)), None)
    chapter_title = str(chapter.get("title") or "") if chapter else ""
    for path in QUESTION_DIR.glob("*.xml"):
        root = ET.parse(path).getroot()
        current_chapter_id = _to_int(root.findtext("chapter_id"))
        if current_chapter_id != int(chapter_id):
            continue
        current_exam = root.findtext("exam") or ""
        if normalized_exam and current_exam.lower() != normalized_exam:
            continue
        topic_id = _to_int(root.findtext("topic_id"))
        items.append(
            {
                "id": _to_int(root.findtext("id")),
                "topic_id": topic_id,
                "topic_title": str((chapter_topics.get(topic_id) or {}).get("title") or ""),
                "chapter_id": current_chapter_id,
                "chapter_title": chapter_title,
                "question": root.findtext("question_text") or "",
                "options": _parse_options(root),
                "answer": root.findtext("answer") or "",
                "year": _to_int(root.findtext("year")),
                "exam": current_exam,
            }
        )
    items.sort(key=lambda item: (-int(item["year"]), int(item["id"])))
    return items


def load_chapters_from_xml_by_id(chapter_id: int) -> list[dict[str, object]]:
    subject_id = int(chapter_id) // 1000
    folder_items = _folder_chapters(subject_id)
    if folder_items:
        item = next((chapter for chapter in folder_items if int(chapter["id"]) == int(chapter_id)), None)
        if item:
            return [
                {
                    "id": int(item["id"]),
                    "subject_id": int(item["subject_id"]),
                    "title": str(item["title"]),
                    "total_topics": int(item["total_topics"]),
                    "resource_summary": item.get("resource_summary"),
                }
            ]
    path = CHAPTER_DIR / f"{int(chapter_id)}.xml"
    if not path.exists():
        return []
    root = ET.parse(path).getroot()
    return [
        {
            "id": _to_int(root.findtext("id")),
            "subject_id": _to_int(root.findtext("subject_id")),
            "title": root.findtext("title") or "",
            "total_topics": _to_int(root.findtext("total_topics")),
            "resource_summary": _to_optional_text(root.findtext("resource_summary")),
        }
    ]


def load_chapter_entry_by_id_from_xml(entry_id: int) -> dict[str, object] | None:
    chapter_id = int(entry_id) // 100
    folder_items = _folder_chapter_entries(chapter_id)
    if folder_items:
        item = next((entry for entry in folder_items if int(entry["id"]) == int(entry_id)), None)
        if item:
            return {key: value for key, value in item.items() if not str(key).startswith("_")}
    path = CHAPTER_ENTRY_DIR / f"{int(entry_id)}.xml"
    if not path.exists():
        return None
    root = ET.parse(path).getroot()
    return {
        "id": _to_int(root.findtext("id")),
        "chapter_id": _to_int(root.findtext("chapter_id")),
        "title": root.findtext("title") or "",
        "entry_type": root.findtext("entry_type") or "subtopic",
        "meta_text": _to_optional_text(root.findtext("meta_text")),
        "image_url": _to_optional_text(root.findtext("image_url")),
        "display_order": _to_int(root.findtext("display_order"), 1),
    }


def load_entry_resources_from_xml(entry_id: int) -> list[dict[str, object]]:
    folder_items = _folder_entry_resources(entry_id)
    if folder_items:
        return folder_items
    if not ENTRY_RESOURCE_DIR.exists():
        return []
    items: list[dict[str, object]] = []
    for path in ENTRY_RESOURCE_DIR.glob("*.xml"):
        root = ET.parse(path).getroot()
        item = {
            "id": _to_int(root.findtext("id")),
            "chapter_entry_id": _to_int(root.findtext("chapter_entry_id")),
            "title": root.findtext("title") or "",
            "resource_type": root.findtext("resource_type") or "document",
            "summary": _to_optional_text(root.findtext("summary")),
            "meta_text": _to_optional_text(root.findtext("meta_text")),
            "thumbnail_url": _to_optional_text(root.findtext("thumbnail_url")),
            "content_text": _to_optional_text(root.findtext("content_text")),
            "display_order": _to_int(root.findtext("display_order"), 1),
        }
        if int(item["chapter_entry_id"]) == int(entry_id):
            items.append(item)
    items.sort(key=lambda item: (int(item["display_order"]), int(item["id"])))
    return items


def load_resource_by_id_from_xml(resource_id: int) -> dict[str, object] | None:
    entry_id = int(resource_id) // 10
    folder_items = _folder_entry_resources(entry_id)
    if folder_items:
        item = next((resource for resource in folder_items if int(resource["id"]) == int(resource_id)), None)
        if item:
            return item
    path = ENTRY_RESOURCE_DIR / f"{int(resource_id)}.xml"
    if not path.exists():
        return None
    root = ET.parse(path).getroot()
    sections_json = root.findtext("sections_json") or "[]"
    try:
        sections = json.loads(sections_json)
    except Exception:
        sections = []
    return {
        "id": _to_int(root.findtext("id")),
        "chapter_entry_id": _to_int(root.findtext("chapter_entry_id")),
        "title": root.findtext("title") or "",
        "resource_type": root.findtext("resource_type") or "document",
        "summary": _to_optional_text(root.findtext("summary")),
        "meta_text": _to_optional_text(root.findtext("meta_text")),
        "thumbnail_url": _to_optional_text(root.findtext("thumbnail_url")),
        "content_text": _to_optional_text(root.findtext("content_text")),
        "display_order": _to_int(root.findtext("display_order"), 1),
        "article_html": _to_optional_text(root.findtext("article_html")),
        "aside_html": _to_optional_text(root.findtext("aside_html")),
        "sections": sections,
    }


def load_resource_quick_checks_from_xml(resource_id: int) -> list[dict[str, object]]:
    if not QUICK_CHECK_DIR.exists():
        return []
    items: list[dict[str, object]] = []
    for path in QUICK_CHECK_DIR.glob("*.xml"):
        root = ET.parse(path).getroot()
        item = {
            "id": _to_int(root.findtext("id")),
            "resource_id": _to_int(root.findtext("resource_id")),
            "question_text": root.findtext("question_text") or "",
            "options": _parse_options(root),
            "display_order": _to_int(root.findtext("display_order"), 1),
        }
        if int(item["resource_id"]) == int(resource_id):
            items.append(item)
    items.sort(key=lambda item: (int(item["display_order"]), int(item["id"])))
    return items


