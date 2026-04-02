from __future__ import annotations

import base64
import html
import re
import shutil
import time
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from .config import BASE_DIR


CONTENT_XML_DIR = BASE_DIR / "python-backend" / "content_xml"
TMP_ROOT = BASE_DIR / "python-backend" / ".tmp"
MATHS_OUTPUT_ROOT = CONTENT_XML_DIR / "maths" / "Maths"
NDA_OUTPUT_ROOT = CONTENT_XML_DIR / "nda" / "NDA"
MATHS_TMP_DIR = TMP_ROOT / "maths_folder_build"
NDA_TMP_DIR = TMP_ROOT / "nda_folder_build"
NDA_ROOT_FOLDER_ID = "18WVt-_eexmJct5SErKD01jp7MCgk-aoP"
NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
MATHS_UNIT_LINKS = [
    ("1KKXzytIiY3GDvtQ_xb1joWcsq1720A7k", "Unit -1 Sets, Relations, and Functions"),
    ("1xJhltNhptw-Nvphs7JNg7S24bbheLugV", "Unit -2 Complex Numbers and Quadratic Equations"),
    ("1K5vMJhmd8V1E50f2gepq0Zlu73XRjR9_", "Unit -3 Matrices and Determinants"),
    ("133gnbOrQGcBmQUfBKq_oP4fjoK9clHo3", "Unit -4 Permutations and Combinations"),
    ("18yv0QtXmcFA0_piBHTYLPqNMMtGsfL9O", "Unit -5 Binomial Theorem"),
    ("1P6ZiZYdbjKk6WdT-raWA9ZCX5SDfyTip", "Unit -6 Sequence and Series"),
    ("1lrBYG-WpvyKfPLWiTmTm6pigICygpobi", "Unit -7 Limit, Continuity, and Differentiability in Calculus"),
    ("1m-HTrCqJTVar2-ORn_pAa9i7nE7j3M-9", "Unit -8 Integral Calculus"),
    ("1ijLMf5JK74Fkqbakvr1isWQBxES4w1gh", "Unit -9 Differential Equations"),
    ("1bwSabKWjIlgt8HsEmElcu-PjyxaWRMxg", "Unit -10 Coordinate Geometry"),
    ("1qqH4MvBmyhj9NeASicY-haVu8sTMZXsW", "Unit -11 3D Geometry"),
    ("1xBguxUbhCGc-4MD3Ur5t6N_gfIweb-XQ", "Unit -12 Vector Algebra"),
    ("15Nout6f1kuQ7XcVKlFTHyu9oRzkUAX5i", "Unit -13 Statistics and Probability"),
    ("1kGWQ3gL1BkjKk95yI5C2VrIYm2HFgOO7", "Unit -14 Trigonometry"),
]


def _clean_text(value: str) -> str:
    text = html.unescape(value)
    if any(marker in text for marker in ("Ã¢", "Ãƒ", "ï¿½")):
        try:
            text = text.encode("cp1252").decode("utf-8")
        except Exception:
            pass
    replacements = {
        "Ã¢Å¸Â¹": "âŸ¹",
        "Ã¢ÂÂ»Ã‚Â¹": "â»Â¹",
        "Ã¢Ë†Ëœ": "âˆ˜",
        "Ã¢Ë†Ë†": "âˆˆ",
        "Ã¢Ë†â€°": "âˆ‰",
        "Ã¢Å â€ ": "âŠ†",
        "Ã¢Å â€š": "âŠ‚",
        "Ã¢â€°Â ": "â‰ ",
        "Ã¢Ë†â€¦": "âˆ…",
        "Ã¢Ë†Â£": "âˆ£",
        "Ã¢Ë†Âª": "âˆª",
        "Ã¢Ë†Â©": "âˆ©",
        "Ã¢Ë†Â¶": "âˆ¶",
        "Ã¢Ë†â‚¬": "âˆ€",
        "Ã¢â€¡â€™": "â‡’",
    }
    for source, target in replacements.items():
        text = text.replace(source, target)
    text = (
        text.replace("\u00a0", " ")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )
    return re.sub(r"\s+", " ", text).strip()


def _folder_safe(value: str) -> str:
    return re.sub(r'[<>:"/\\|?*]+', "", value).strip()


def _clean_maths_heading(value: str) -> str:
    text = re.sub(r"^Unit\s*-\s*\d+\s*", "", value, flags=re.IGNORECASE).strip()
    return text or value.strip()


def _clean_nda_heading(value: str | None) -> str:
    if not value:
        return ""
    text = re.sub(r"^\d+\s+", "", value).strip()
    return text or value.strip()


def _parse_drive_folder_id(value: str | None) -> str | None:
    text = (value or "").strip()
    if not text:
        return None
    match = re.search(r"/folders/([a-zA-Z0-9_-]+)", text)
    if match:
        return match.group(1)
    if re.fullmatch(r"[a-zA-Z0-9_-]{10,}", text):
        return text
    return None


def _extract_numeric_prefix(value: str) -> int:
    match = re.search(r"(\d+)", value or "")
    return int(match.group(1)) if match else 0


def _resolve_maths_unit_sources(root_folder_id: str) -> list[tuple[str, str]]:
    level_one = _extract_entries(root_folder_id)
    if any("unit" in str(item["title"]).lower() for item in level_one):
        units = level_one
    elif len(level_one) == 1:
        level_two = _extract_entries(level_one[0]["id"])
        maths_folder = next((item for item in level_two if "maths" in str(item["title"]).lower()), None)
        units = _extract_entries(maths_folder["id"]) if maths_folder else level_two
    else:
        units = level_one
    units.sort(key=lambda item: (_extract_numeric_prefix(item["title"]), item["title"].lower()))
    return [(item["id"], item["title"]) for item in units]


def _indent(elem: ET.Element, level: int = 0) -> None:
    newline = "\n" + "  " * level
    if len(elem):
        if not elem.text or not elem.text.strip():
            elem.text = newline + "  "
        for child in elem:
            _indent(child, level + 1)
        if not child.tail or not child.tail.strip():
            child.tail = newline
    elif level and (not elem.tail or not elem.tail.strip()):
        elem.tail = newline


def _fetch_text(url: str) -> str:
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read().decode("utf-8", errors="replace")
        except Exception as exc:
            last_error = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}") from last_error


def _download_file(url: str, destination: Path) -> None:
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=120) as response, destination.open("wb") as handle:
                shutil.copyfileobj(response, handle)
            return
        except Exception as exc:
            last_error = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Failed to download {url}") from last_error


def _extract_file_listing(folder_id: str) -> list[dict[str, str]]:
    content = _fetch_text(f"https://drive.google.com/embeddedfolderview?id={folder_id}#list")
    pattern = re.compile(
        r'href="https://drive\.google\.com/file/d/([^/]+)/view\?usp=drive_web".*?'
        r'<div class="flip-entry-title">(.*?)</div>',
        re.DOTALL,
    )
    return [{"id": file_id, "title": _clean_text(title)} for file_id, title in pattern.findall(content)]


def _extract_entries(folder_id: str) -> list[dict[str, str]]:
    content = _fetch_text(f"https://drive.google.com/embeddedfolderview?id={folder_id}#list")
    pattern = re.compile(
        r'<div class="flip-entry" id="entry-([^"]+)".*?<div class="flip-entry-title">(.*?)</div>',
        re.DOTALL,
    )
    return [{"id": entry_id, "title": _clean_text(title)} for entry_id, title in pattern.findall(content)]


def _pick_source_docx(files: list[dict[str, str]]) -> dict[str, str]:
    for item in files:
        name = item["title"].lower()
        if name.endswith(".docx") and "(images)" not in name:
            return item
    raise RuntimeError("No primary .docx file found.")


def _content_type_for_name(filename: str) -> str:
    lower = filename.lower()
    if lower.endswith(".png"):
        return "image/png"
    if lower.endswith((".jpg", ".jpeg")):
        return "image/jpeg"
    if lower.endswith(".gif"):
        return "image/gif"
    if lower.endswith(".webp"):
        return "image/webp"
    if lower.endswith(".bmp"):
        return "image/bmp"
    if lower.endswith(".svg"):
        return "image/svg+xml"
    return "application/octet-stream"


def _docx_relationships(archive: zipfile.ZipFile) -> dict[str, str]:
    try:
        xml_bytes = archive.read("word/_rels/document.xml.rels")
    except KeyError:
        return {}
    root = ET.fromstring(xml_bytes)
    rel_tag = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"
    mapping: dict[str, str] = {}
    for rel in root.findall(rel_tag):
        rel_id = rel.attrib.get("Id", "").strip()
        target = rel.attrib.get("Target", "").strip()
        if not rel_id or not target:
            continue
        if target.startswith("/"):
            target_path = target.lstrip("/")
        elif target.startswith("word/"):
            target_path = target
        else:
            target_path = f"word/{target}"
        mapping[rel_id] = target_path
    return mapping


def _extract_docx_content(docx_path: Path) -> tuple[list[str], list[str], int, list[dict[str, object]], list[dict[str, object]]]:
    with zipfile.ZipFile(docx_path) as archive:
        xml_bytes = archive.read("word/document.xml")
        rels = _docx_relationships(archive)
        archive_names = set(archive.namelist())
        root = ET.fromstring(xml_bytes)

        all_paragraphs: list[str] = []
        pages: list[list[str]] = [[]]
        pages_images: list[list[dict[str, object]]] = [[]]
        image_cache: dict[str, dict[str, object]] = {}
        for paragraph in root.findall(".//w:body/w:p", NS):
            segments: list[str] = [""]
            image_segments: list[list[dict[str, object]]] = [[]]
            paragraph_parts: list[str] = []
            for node in paragraph.iter():
                tag = node.tag
                if tag == f"{{{NS['w']}}}lastRenderedPageBreak":
                    segments.append("")
                    image_segments.append([])
                elif tag in {f"{{{NS['w']}}}t", f"{{{NS['m']}}}t"} and node.text:
                    segments[-1] += node.text
                    paragraph_parts.append(node.text)
                elif tag == f"{{{NS['w']}}}tab":
                    segments[-1] += " "
                    paragraph_parts.append(" ")
                elif tag == f"{{{NS['w']}}}br":
                    segments[-1] += " "
                    paragraph_parts.append(" ")
                elif tag == f"{{{NS['a']}}}blip":
                    rel_id = node.attrib.get(f"{{{NS['r']}}}embed", "").strip()
                    target_path = rels.get(rel_id, "")
                    if not rel_id or not target_path or target_path not in archive_names:
                        continue
                    payload = image_cache.get(rel_id)
                    if payload is None:
                        image_bytes = archive.read(target_path)
                        filename = Path(target_path).name
                        content_type = _content_type_for_name(filename)
                        payload = {
                            "filename": filename,
                            "content_type": content_type,
                            "data_uri": f"data:{content_type};base64,{base64.b64encode(image_bytes).decode('ascii')}",
                        }
                        image_cache[rel_id] = payload
                    image_segments[-1].append(dict(payload))
            full_paragraph = _clean_text("".join(paragraph_parts))
            if full_paragraph:
                all_paragraphs.append(full_paragraph)
            for index, segment in enumerate(segments):
                text = _clean_text(segment)
                if text:
                    pages[-1].append(text)
                for image in image_segments[index]:
                    pages_images[-1].append(image)
                if index < len(segments) - 1:
                    pages.append([])
                    pages_images.append([])

    normalized_pages = [
        {"paragraphs": page, "images": images}
        for page, images in zip(pages, pages_images)
        if page or images
    ]
    if not normalized_pages:
        return all_paragraphs, [], 0, [], []
    last_page = normalized_pages[-1]
    all_images: list[dict[str, object]] = []
    for page_number, page_payload in enumerate(normalized_pages, start=1):
        for image_index, image in enumerate(page_payload["images"], start=1):
            all_images.append(
                {
                    **image,
                    "page_number": page_number,
                    "index": len(all_images) + 1,
                    "page_index": image_index,
                    "is_last_page": page_number == len(normalized_pages),
                }
            )
    last_page_images = [dict(image) for image in all_images if bool(image["is_last_page"])]
    last_page_paragraphs = list(last_page["paragraphs"])
    if len(last_page_paragraphs) > 150:
        last_page_paragraphs = all_paragraphs[-40:]
    return all_paragraphs, last_page_paragraphs, len(normalized_pages), all_images, last_page_images


def _write_xml(path: Path, root: ET.Element) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _indent(root)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def _write_maths_xml(
    unit_dir: Path,
    folder_id: str,
    chapter_title: str,
    source_file: str,
    page_count: int,
    full_paragraphs: list[str],
    last_page_paragraphs: list[str],
    images: list[dict[str, object]],
    last_page_images: list[dict[str, object]],
) -> None:
    root = ET.Element("content")
    fields = {
        "main_topic": "Maths",
        "unit_title": chapter_title,
        "side_heading": _clean_maths_heading(chapter_title),
        "subject": "Maths",
        "source_drive_folder_id": folder_id,
        "source_file": source_file,
        "total_pages_detected": str(page_count),
        "last_page_number": str(page_count),
        "full_paragraph_count": str(len(full_paragraphs)),
        "paragraph_count": str(len(last_page_paragraphs)),
        "image_count": str(len(images)),
        "last_page_image_count": str(len(last_page_images)),
        "note": "",
    }
    for key, value in fields.items():
        child = ET.SubElement(root, key)
        child.text = value

    content = ET.SubElement(root, "last_page_content")
    for index, paragraph in enumerate(last_page_paragraphs, start=1):
        child = ET.SubElement(content, "paragraph", index=str(index))
        child.text = paragraph

    full_content = ET.SubElement(root, "full_content")
    for index, paragraph in enumerate(full_paragraphs, start=1):
        child = ET.SubElement(full_content, "paragraph", index=str(index))
        child.text = paragraph

    images_root = ET.SubElement(root, "images")
    for image in images:
        image_node = ET.SubElement(
            images_root,
            "image",
            index=str(image["index"]),
            page_number=str(image["page_number"]),
            page_index=str(image["page_index"]),
            is_last_page=str(image["is_last_page"]).lower(),
            filename=str(image["filename"]),
            content_type=str(image["content_type"]),
        )
        image_node.text = str(image["data_uri"])

    ET.SubElement(root, "full_text").text = " ".join(full_paragraphs)
    ET.SubElement(root, "last_page_text").text = " ".join(last_page_paragraphs)
    _write_xml(unit_dir / "content.xml", root)


def _write_nda_xml(
    target_dir: Path,
    date_label: str,
    subject_label: str | None,
    source_file: str | None,
    source_folder_id: str,
    page_count: int,
    full_paragraphs: list[str],
    paragraphs: list[str],
    images: list[dict[str, object]],
    last_page_images: list[dict[str, object]],
    note: str | None = None,
) -> None:
    root = ET.Element("content")
    fields = {
        "main_topic": "NDA",
        "date_folder": date_label,
        "subject": subject_label or "",
        "side_heading": _clean_nda_heading(subject_label) if subject_label else date_label,
        "source_drive_folder_id": source_folder_id,
        "source_file": source_file or "",
        "total_pages_detected": str(page_count),
        "last_page_number": str(page_count if page_count else 0),
        "full_paragraph_count": str(len(full_paragraphs)),
        "paragraph_count": str(len(paragraphs)),
        "image_count": str(len(images)),
        "last_page_image_count": str(len(last_page_images)),
        "note": note or "",
    }
    for key, value in fields.items():
        child = ET.SubElement(root, key)
        child.text = value

    content = ET.SubElement(root, "last_page_content")
    for index, paragraph in enumerate(paragraphs, start=1):
        child = ET.SubElement(content, "paragraph", index=str(index))
        child.text = paragraph

    full_content = ET.SubElement(root, "full_content")
    for index, paragraph in enumerate(full_paragraphs, start=1):
        child = ET.SubElement(full_content, "paragraph", index=str(index))
        child.text = paragraph

    images_root = ET.SubElement(root, "images")
    for image in images:
        image_node = ET.SubElement(
            images_root,
            "image",
            index=str(image["index"]),
            page_number=str(image["page_number"]),
            page_index=str(image["page_index"]),
            is_last_page=str(image["is_last_page"]).lower(),
            filename=str(image["filename"]),
            content_type=str(image["content_type"]),
        )
        image_node.text = str(image["data_uri"])

    ET.SubElement(root, "full_text").text = " ".join(full_paragraphs)
    ET.SubElement(root, "last_page_text").text = " ".join(paragraphs)
    _write_xml(target_dir / "content.xml", root)


def build_maths_folder_content(source_folder: str | None = None) -> dict[str, object]:
    shutil.rmtree(MATHS_OUTPUT_ROOT.parent, ignore_errors=True)
    shutil.rmtree(MATHS_TMP_DIR, ignore_errors=True)
    MATHS_OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    MATHS_TMP_DIR.mkdir(parents=True, exist_ok=True)

    built_units: list[str] = []
    root_folder_id = _parse_drive_folder_id(source_folder)
    if root_folder_id:
        unit_sources = _resolve_maths_unit_sources(root_folder_id)
    else:
        unit_sources = list(MATHS_UNIT_LINKS)
    try:
        for index, (folder_id, chapter_title) in enumerate(unit_sources, start=1):
            files = _extract_file_listing(folder_id)
            source_doc = _pick_source_docx(files)
            docx_path = MATHS_TMP_DIR / f"{index:02d}.docx"
            _download_file(f"https://drive.google.com/uc?export=download&id={source_doc['id']}", docx_path)
            full_paragraphs, last_page_paragraphs, page_count, images, last_page_images = _extract_docx_content(docx_path)

            unit_dir = MATHS_OUTPUT_ROOT / _folder_safe(_clean_maths_heading(chapter_title))
            unit_dir.mkdir(parents=True, exist_ok=True)
            _write_maths_xml(
                unit_dir,
                folder_id,
                chapter_title,
                source_doc["title"],
                page_count,
                full_paragraphs,
                last_page_paragraphs,
                images,
                last_page_images,
            )
            built_units.append(unit_dir.name)
    finally:
        shutil.rmtree(MATHS_TMP_DIR, ignore_errors=True)

    return {
        "target": "maths",
        "source_folder_id": root_folder_id or "",
        "root": str(MATHS_OUTPUT_ROOT),
        "count": len(built_units),
        "items": built_units,
    }


def _build_nda_leaf(target_dir: Path, date_label: str, subject_label: str | None, folder_id: str, file_entry: dict[str, str]) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    docx_name = f"{_folder_safe(date_label)}-{_folder_safe(subject_label or file_entry['title'])}.docx"
    docx_path = NDA_TMP_DIR / docx_name
    _download_file(f"https://drive.google.com/uc?export=download&id={file_entry['id']}", docx_path)
    full_paragraphs, last_page_paragraphs, page_count, images, last_page_images = _extract_docx_content(docx_path)
    _write_nda_xml(
        target_dir,
        date_label,
        subject_label,
        file_entry["title"],
        folder_id,
        page_count,
        full_paragraphs,
        last_page_paragraphs,
        images,
        last_page_images,
    )


def build_nda_folder_content(source_folder: str | None = None) -> dict[str, object]:
    shutil.rmtree(NDA_OUTPUT_ROOT.parent, ignore_errors=True)
    shutil.rmtree(NDA_TMP_DIR, ignore_errors=True)
    NDA_OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    NDA_TMP_DIR.mkdir(parents=True, exist_ok=True)

    built_items: list[str] = []
    root_folder_id = _parse_drive_folder_id(source_folder) or NDA_ROOT_FOLDER_ID
    try:
        date_entries = _extract_entries(root_folder_id)
        for date_entry in date_entries:
            date_label = date_entry["title"]
            date_dir = NDA_OUTPUT_ROOT / _folder_safe(date_label)
            date_dir.mkdir(parents=True, exist_ok=True)
            children = _extract_entries(date_entry["id"])

            if not children:
                _write_nda_xml(
                    date_dir,
                    date_label,
                    None,
                    None,
                    date_entry["id"],
                    0,
                    [],
                    [],
                    [],
                    [],
                    note="Source Drive folder is currently empty.",
                )
                built_items.append(date_label)
                continue

            direct_docx = [item for item in children if item["title"].lower().endswith(".docx")]
            subfolders = [item for item in children if not item["title"].lower().endswith(".docx")]

            if direct_docx:
                _build_nda_leaf(date_dir, date_label, None, date_entry["id"], direct_docx[0])
                built_items.append(date_label)

            for subfolder in subfolders:
                subject_dir = date_dir / _folder_safe(subfolder["title"])
                nested = _extract_entries(subfolder["id"])
                nested_docx = next((item for item in nested if item["title"].lower().endswith(".docx")), None)
                if nested_docx is None:
                    _write_nda_xml(
                        subject_dir,
                        date_label,
                        subfolder["title"],
                        None,
                        subfolder["id"],
                        0,
                        [],
                        [],
                        [],
                        [],
                        note="No .docx source file found in this folder.",
                    )
                else:
                    _build_nda_leaf(subject_dir, date_label, subfolder["title"], subfolder["id"], nested_docx)
                built_items.append(f"{date_label}/{subfolder['title']}")
    finally:
        shutil.rmtree(NDA_TMP_DIR, ignore_errors=True)

    return {
        "target": "nda",
        "source_folder_id": root_folder_id,
        "root": str(NDA_OUTPUT_ROOT),
        "count": len(built_items),
        "items": built_items,
    }


def build_folder_content(target: str = "all", source_folder: str | None = None) -> dict[str, object]:
    normalized = (target or "all").strip().lower()
    results: list[dict[str, object]] = []

    if normalized in {"all", "maths"}:
        results.append(build_maths_folder_content(source_folder))
    if normalized in {"all", "nda"}:
        results.append(build_nda_folder_content(source_folder))
    if normalized not in {"all", "maths", "nda"}:
        raise ValueError("target must be one of: all, maths, nda")

    return {
        "target": normalized,
        "results": results,
        "total_items": sum(int(item["count"]) for item in results),
    }
