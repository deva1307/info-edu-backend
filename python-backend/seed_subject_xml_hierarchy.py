from __future__ import annotations

import json
from pathlib import Path
import xml.etree.ElementTree as ET


BASE_DIR = Path(__file__).resolve().parent / "content_xml"
SUBJECTS_DIR = BASE_DIR / "subjects"
CHAPTERS_DIR = BASE_DIR / "chapters"
ENTRIES_DIR = BASE_DIR / "chapter_entries"
RESOURCES_DIR = BASE_DIR / "entry_resources"


SUBJECT_PLANS = {
    2: {
        "title": "Indian History",
        "chapters": [
            "Ancient India Foundations",
            "Medieval India Developments",
            "Modern India and British Rule",
            "Freedom Struggle",
            "Art and Culture",
            "Post-Independence India",
        ],
    },
    3: {
        "title": "Indian Geography",
        "chapters": [
            "Physiography of India",
            "Climate and Monsoon",
            "Rivers and Water Resources",
            "Soils, Vegetation and Agriculture",
            "Minerals, Industries and Energy",
            "Transport and Regional Geography",
        ],
    },
    4: {
        "title": "Indian Economy",
        "chapters": [
            "Economy Basics and Planning",
            "National Income and Growth",
            "Banking and Financial System",
            "Budget, Taxation and Fiscal Policy",
            "External Sector and Trade",
            "Inclusive Development and Welfare",
        ],
    },
    5: {
        "title": "Environment & Ecology",
        "chapters": [
            "Ecology Basics",
            "Biodiversity and Conservation",
            "Climate Change",
            "Pollution and Waste Management",
            "Protected Areas and Species",
            "Environmental Governance",
        ],
    },
    6: {
        "title": "Science & Technology",
        "chapters": [
            "Space Technology",
            "Defence Technology",
            "Biotechnology",
            "Digital Technology and AI",
            "Health and Medical Science",
            "Energy and Emerging Tech",
        ],
    },
}


ENTRY_BLUEPRINTS = [
    ("Core Concepts", "subtopic"),
    ("Revision Notes", "document"),
    ("Practice and PYQs", "test"),
]


RESOURCE_BLUEPRINTS = [
    ("Summary", "document"),
    ("Deep Revision", "document"),
]


def indent(elem: ET.Element, level: int = 0) -> None:
    newline = "\n" + "  " * level
    if len(elem):
        if not elem.text or not elem.text.strip():
            elem.text = newline + "  "
        for child in elem:
            indent(child, level + 1)
        if not child.tail or not child.tail.strip():
            child.tail = newline
    elif level and (not elem.tail or not elem.tail.strip()):
        elem.tail = newline


def write_xml(path: Path, root_name: str, payload: dict[str, object]) -> None:
    root = ET.Element(root_name)
    for key, value in payload.items():
        child = ET.SubElement(root, key)
        if isinstance(value, (list, dict)):
            child.text = json.dumps(value, ensure_ascii=True)
        else:
            child.text = "" if value is None else str(value)
    indent(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def update_subject(subject_id: int, total_chapters: int) -> None:
    path = SUBJECTS_DIR / f"{subject_id}.xml"
    tree = ET.parse(path)
    root = tree.getroot()
    total_node = root.find("total_chapters")
    if total_node is None:
        total_node = ET.SubElement(root, "total_chapters")
    total_node.text = str(total_chapters)
    indent(root)
    tree.write(path, encoding="utf-8", xml_declaration=True)


def build_article_html(subject_title: str, chapter_title: str, entry_title: str, resource_title: str) -> str:
    points = [
        f"Start with the conceptual core of {chapter_title}.",
        f"Use {entry_title.lower()} for quick revision before MCQs.",
        f"Link static concepts from {subject_title} with exam application.",
    ]
    bullets = "".join(f"<li>{point}</li>" for point in points)
    return f"""
<article class="xml-article">
  <section class="resource-section">
    <h4>{resource_title}</h4>
    <p>This XML-backed page covers the most important ideas from {chapter_title} in {subject_title}.</p>
    <img class="resource-banner" src="http://localhost:8000/assets/judgements/landmark-2.svg" alt="{chapter_title}">
  </section>
  <section class="resource-section">
    <h4>Study Flow</h4>
    <ul>{bullets}</ul>
  </section>
  <section class="resource-section">
    <h4>Quick Revision</h4>
    <p>Read the concept once, revise facts twice, then move to PYQs and elimination practice.</p>
  </section>
</article>
""".strip()


def build_aside_html(subject_title: str, chapter_title: str, entry_kind: str) -> str:
    return (
        f"<div class=\"resource-sidecard\"><h5>Resource Info</h5><p>{subject_title}</p>"
        f"<p style=\"margin-top:8px\">{chapter_title}</p></div>"
        f"<div class=\"resource-sidecard\"><h5>How To Use</h5><ul>"
        f"<li>Read the core explanation once.</li>"
        f"<li>Revise keywords and facts.</li>"
        f"<li>Use this for {entry_kind.lower()} workflow.</li></ul></div>"
    )


def seed_subject(subject_id: int, plan: dict[str, object]) -> None:
    subject_title = str(plan["title"])
    chapter_titles = list(plan["chapters"])
    update_subject(subject_id, len(chapter_titles))

    for chapter_index, chapter_title in enumerate(chapter_titles, start=1):
        chapter_id = subject_id * 100 + chapter_index
        chapter_payload = {
            "id": chapter_id,
            "subject_id": subject_id,
            "title": chapter_title,
            "total_topics": len(ENTRY_BLUEPRINTS),
            "resource_summary": f"{len(ENTRY_BLUEPRINTS)} subtopics",
        }
        write_xml(CHAPTERS_DIR / f"{chapter_id}.xml", "chapter", chapter_payload)

        for entry_index, (entry_label, entry_type) in enumerate(ENTRY_BLUEPRINTS, start=1):
            entry_id = subject_id * 10000 + chapter_index * 10 + entry_index
            entry_title = f"{chapter_title}: {entry_label}"
            entry_payload = {
                "id": entry_id,
                "chapter_id": chapter_id,
                "title": entry_title,
                "entry_type": entry_type,
                "meta_text": "2 docs | 1 test" if entry_type != "test" else "1 checklist | 1 test",
                "image_url": "",
                "display_order": entry_index,
            }
            write_xml(ENTRIES_DIR / f"{entry_id}.xml", "chapter_entry", entry_payload)

            for resource_index, (resource_suffix, resource_type) in enumerate(RESOURCE_BLUEPRINTS, start=1):
                resource_id = subject_id * 100000 + chapter_index * 100 + entry_index * 10 + resource_index
                resource_title = f"{entry_title} - {resource_suffix}"
                article_html = build_article_html(subject_title, chapter_title, entry_title, resource_title)
                resource_payload = {
                    "id": resource_id,
                    "chapter_entry_id": entry_id,
                    "title": resource_title,
                    "resource_type": resource_type,
                    "summary": f"{chapter_title} {resource_suffix.lower()} page",
                    "meta_text": "Doc | 8 pages",
                    "thumbnail_url": "http://localhost:8000/assets/judgements/landmark-2.svg",
                    "content_text": f"{resource_title} for {subject_title}.",
                    "display_order": resource_index,
                    "article_html": article_html,
                    "aside_html": build_aside_html(subject_title, chapter_title, entry_label),
                    "sections_json": [
                        {
                            "heading": "Overview",
                            "body": f"This resource explains {chapter_title} for {subject_title}.",
                            "image_url": "http://localhost:8000/assets/judgements/landmark-2.svg",
                            "bullets": [
                                f"Core coverage: {chapter_title}",
                                f"Entry block: {entry_label}",
                                "Built fully from XML source files.",
                            ],
                        }
                    ],
                }
                write_xml(RESOURCES_DIR / f"{resource_id}.xml", "entry_resource", resource_payload)


def main() -> None:
    for subject_id, plan in SUBJECT_PLANS.items():
        seed_subject(subject_id, plan)
    print("Seeded XML hierarchy for subjects 2 to 6.")


if __name__ == "__main__":
    main()
