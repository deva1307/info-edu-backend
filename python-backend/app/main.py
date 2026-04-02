from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import BASE_DIR, DB_CONFIG
from .db import create_dashboard_seed_for_user, initialize_database
from .folder_content_builder import build_folder_content
from .services import (
    build_article_html,
    build_aside_html,
    build_sections,
    build_token,
    create_chapter_entry,
    create_entry_resource,
    create_resource_quick_check,
    create_user,
    delete_chapter_entry,
    delete_entry_resource,
    delete_resource_quick_check,
    find_user_by_email,
    get_all_subjects,
    get_chapter_entry_by_id,
    get_chapter_entries,
    get_chapters_by_subject,
    get_content_import_flow,
    get_dashboard,
    get_entry_resources,
    get_progress_by_user,
    get_questions_by_chapter,
    get_resource_by_id,
    get_resource_quick_check_by_id,
    get_resource_quick_checks,
    get_topics_by_chapter,
    get_unread_count,
    toggle_bookmark,
    update_chapter_entry,
    update_entry_resource,
    update_resource_quick_check,
    update_progress,
    verify_password,
)
from .xml_utils import parse_request_payload, send_payload
from .xml_content_store import export_all_content_to_xml


app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

ASSETS_DIR = BASE_DIR / "python-backend" / "public"
FAVICON_PATH = ASSETS_DIR / "favicon.ico"

if ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")


@app.on_event("startup")
def on_startup() -> None:
    initialize_database()
    print("Application startup complete")


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404:
        return send_payload(
            request,
            {
                "success": False,
                "message": f"Route not found: {request.method} {request.url.path}",
            },
            status_code=404,
        )
    return send_payload(
        request,
        {"success": False, "message": str(exc.detail)},
        status_code=exc.status_code,
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    return send_payload(
        request,
        {
            "success": False,
            "message": str(exc) or "Internal server error",
        },
        status_code=500,
    )


@app.get("/")
async def root(request: Request):
    return send_payload(
        request,
        {
            "success": True,
            "message": "Content import flow loaded successfully",
            "data": get_content_import_flow(),
        },
    )


@app.get("/favicon.ico")
async def favicon():
    if FAVICON_PATH.exists():
        return FileResponse(str(FAVICON_PATH))
    return Response(status_code=204)


@app.get("/api/health")
async def health(request: Request):
    return send_payload(request, {"success": True, "message": "API healthy"})


@app.get("/api/content-import-flow")
async def content_import_flow(request: Request):
    return send_payload(
        request,
        {
            "success": True,
            "data": get_content_import_flow(),
        },
    )


@app.post("/api/xml/export")
async def export_xml(request: Request):
    export_all_content_to_xml()
    return send_payload(
        request,
        {"success": True, "message": "XML files exported successfully"},
    )


@app.post("/api/folder-content/build")
async def folder_content_build(request: Request):
    body = await parse_request_payload(request)
    target = str(body.get("target", "all")).strip().lower() or "all"
    source_folder = (
        str(
            body.get("source_folder")
            or body.get("source_folder_url")
            or body.get("folder_url")
            or body.get("drive_link")
            or ""
        ).strip()
        or None
    )
    result = build_folder_content(target, source_folder)
    return send_payload(
        request,
        {
            "success": True,
            "message": "Folder content built successfully",
            "data": result,
        },
    )


@app.post("/api/auth/register")
async def register(request: Request):
    body = await parse_request_payload(request)
    name = str(body.get("name", "")).strip()
    email = str(body.get("email", body.get("userEmail", ""))).strip()
    password = str(body.get("password", "")).strip()
    exam_selected = str(body.get("exam_selected", body.get("examSelected", ""))).strip()

    if not name or not email or not password or not exam_selected:
        return send_payload(
            request,
            {
                "success": False,
                "message": "name, email, password, exam_selected are required",
            },
            status_code=400,
        )

    existing = find_user_by_email(email)
    if existing:
        return send_payload(
            request,
            {"success": False, "message": "Email already registered"},
            status_code=409,
        )

    user = create_user(name, email, password, exam_selected)
    token_user = {
        "id": user["id"],
        "email": email,
        "exam_selected": exam_selected,
    }

    return send_payload(
        request,
        {
            "success": True,
            "message": "User registered successfully",
            "user": user,
            "token": build_token(token_user),
        },
        status_code=201,
    )


@app.post("/api/auth/login")
async def login(request: Request):
    body = await parse_request_payload(request)
    email = str(body.get("email", body.get("userEmail", ""))).strip()
    password = str(body.get("password", "")).strip()

    if not email or not password:
        return send_payload(
            request,
            {"success": False, "message": "email and password are required"},
            status_code=400,
        )

    user = find_user_by_email(email)
    if not user:
        return send_payload(
            request,
            {"success": False, "message": "Invalid email or password"},
            status_code=401,
        )

    if not verify_password(password, str(user["password"])):
        return send_payload(
            request,
            {"success": False, "message": "Invalid email or password"},
            status_code=401,
        )

    return send_payload(
        request,
        {
            "success": True,
            "message": "Login successful",
            "user": {
                "id": user["id"],
                "name": user["name"],
                "email": user["email"],
                "exam_selected": user["exam_selected"],
            },
            "token": build_token(user),
        },
    )


@app.get("/api/subjects")
async def subjects(request: Request):
    exam = request.query_params.get("exam", "")
    user_id = request.query_params.get("userId")
    search = request.query_params.get("search", "")
    status = request.query_params.get("status", "")
    bookmarked = request.query_params.get("bookmarked", "false").lower() == "true"

    data = get_all_subjects(
        exam,
        int(user_id) if user_id else None,
        search,
        status,
        bookmarked,
    )
    return send_payload(request, {"success": True, "count": len(data), "data": data})


@app.post("/api/subjects/bookmark")
async def subjects_bookmark(request: Request):
    body = await parse_request_payload(request)
    user_id = body.get("user_id")
    subject_id = body.get("subject_id")
    is_bookmarked = body.get("is_bookmarked")

    if not user_id or not subject_id or not isinstance(is_bookmarked, bool):
        return send_payload(
            request,
            {
                "success": False,
                "message": "user_id, subject_id and boolean is_bookmarked are required",
            },
            status_code=400,
        )

    result = toggle_bookmark(int(user_id), int(subject_id), bool(is_bookmarked))
    return send_payload(request, {"success": True, "data": result})


@app.get("/api/chapters/{subject_id}")
async def chapters(request: Request, subject_id: int):
    user_id = int(request.query_params.get("userId", "0") or 0)
    data = get_chapters_by_subject(subject_id, user_id)
    return send_payload(request, {"success": True, "count": len(data), "data": data})


@app.get("/api/chapters/detail/{chapter_id}/topics")
async def chapter_topics(request: Request, chapter_id: int):
    user_id = int(request.query_params.get("userId", "0") or 0)
    data = get_topics_by_chapter(chapter_id, user_id)
    return send_payload(request, {"success": True, "count": len(data), "data": data})


@app.get("/api/topics/{chapter_id}")
async def topics(request: Request, chapter_id: int):
    user_id = int(request.query_params.get("userId", "0") or 0)
    data = get_topics_by_chapter(chapter_id, user_id)
    return send_payload(request, {"success": True, "count": len(data), "data": data})


@app.get("/api/questions/{chapter_id}")
async def questions(request: Request, chapter_id: int):
    exam = request.query_params.get("exam")
    data = get_questions_by_chapter(chapter_id, exam)
    return send_payload(request, {"success": True, "count": len(data), "data": data})


@app.post("/api/progress/update")
async def progress_update(request: Request):
    body = await parse_request_payload(request)
    user_id = body.get("user_id")
    topic_id = body.get("topic_id")
    is_completed = body.get("is_completed")

    if not user_id or not topic_id or not isinstance(is_completed, bool):
        return send_payload(
            request,
            {
                "success": False,
                "message": "user_id, topic_id and boolean is_completed are required",
            },
            status_code=400,
        )

    data = update_progress(int(user_id), int(topic_id), bool(is_completed))
    return send_payload(
        request,
        {
            "success": True,
            "message": "Progress updated successfully",
            "data": data,
        },
    )


@app.get("/api/progress/{user_id}")
async def progress(request: Request, user_id: int):
    data = get_progress_by_user(user_id)
    return send_payload(request, {"success": True, "data": data})


@app.get("/api/dashboard/{user_id}")
async def dashboard(request: Request, user_id: int):
    create_dashboard_seed_for_user(user_id)
    data = get_dashboard(user_id)

    if not data:
        return send_payload(
            request,
            {"success": False,
            "message": "User not found"},
            status_code=404,
        )

    return send_payload(request, {"success": True, "data": data})


@app.get("/api/chat/unread-count")
async def unread_count(request: Request):
    user_id = int(request.query_params.get("userId", "1") or 1)
    count = get_unread_count(user_id)
    return send_payload(request, {"success": True, "count": count})


@app.get("/api/chapter-content/{chapter_id}")
async def chapter_content(request: Request, chapter_id: int):
    data = get_chapter_entries(chapter_id)
    return send_payload(request, {"success": True, "count": len(data), "data": data})


@app.get("/api/chapter-entry/{entry_id}")
async def chapter_entry_detail(request: Request, entry_id: int):
    entry = get_chapter_entry_by_id(entry_id)

    if not entry:
        return send_payload(
            request,
            {"success": False, "message": "Chapter entry not found"},
            status_code=404,
        )

    return send_payload(request, {"success": True, "data": entry})


@app.post("/api/chapter-entry")
async def chapter_entry_create(request: Request):
    body = await parse_request_payload(request)
    chapter_id = body.get("chapter_id")
    title = str(body.get("title", "")).strip()
    entry_type = str(body.get("entry_type", "document")).strip().lower()
    meta_text = str(body.get("meta_text", "")).strip() or None
    image_url = str(body.get("image_url", "")).strip() or None
    display_order = int(body.get("display_order", 1) or 1)

    if not chapter_id or not title:
        return send_payload(
            request,
            {"success": False, "message": "chapter_id and title are required"},
            status_code=400,
        )

    entry = create_chapter_entry(
        int(chapter_id),
        title,
        entry_type,
        meta_text,
        image_url,
        display_order,
    )
    return send_payload(
        request,
        {"success": True, "message": "Chapter entry created", "data": entry},
        status_code=201,
    )


@app.put("/api/chapter-entry/{entry_id}")
async def chapter_entry_update(request: Request, entry_id: int):
    existing = get_chapter_entry_by_id(entry_id)

    if not existing:
        return send_payload(
            request,
            {"success": False, "message": "Chapter entry not found"},
            status_code=404,
        )

    body = await parse_request_payload(request)
    title = str(body.get("title", existing.get("title") or "")).strip()
    entry_type = str(body.get("entry_type", existing.get("entry_type") or "document")).strip().lower()
    meta_text = str(body.get("meta_text", existing.get("meta_text") or "")).strip() or None
    image_url = str(body.get("image_url", existing.get("image_url") or "")).strip() or None
    display_order = int(body.get("display_order", existing.get("display_order") or 1) or 1)

    if not title:
        return send_payload(
            request,
            {"success": False, "message": "title is required"},
            status_code=400,
        )

    entry = update_chapter_entry(
        entry_id,
        title,
        entry_type,
        meta_text,
        image_url,
        display_order,
    )
    return send_payload(
        request,
        {"success": True, "message": "Chapter entry updated", "data": entry},
    )


@app.delete("/api/chapter-entry/{entry_id}")
async def chapter_entry_delete(request: Request, entry_id: int):
    deleted = delete_chapter_entry(entry_id)

    if deleted == 0:
        return send_payload(
            request,
            {"success": False, "message": "Chapter entry not found"},
            status_code=404,
        )

    return send_payload(request, {"success": True, "message": "Chapter entry deleted"})


@app.get("/api/entry-content/{entry_id}")
async def entry_content(request: Request, entry_id: int):
    data = get_entry_resources(entry_id)
    return send_payload(request, {"success": True, "count": len(data), "data": data})


@app.post("/api/entry-resource")
async def entry_resource_create(request: Request):
    body = await parse_request_payload(request)
    chapter_entry_id = body.get("chapter_entry_id")
    title = str(body.get("title", "")).strip()
    resource_type = str(body.get("resource_type", "document")).strip().lower()
    summary = str(body.get("summary", "")).strip() or None
    meta_text = str(body.get("meta_text", "")).strip() or None
    thumbnail_url = str(body.get("thumbnail_url", "")).strip() or None
    content_text = str(body.get("content_text", "")).strip() or None
    display_order = int(body.get("display_order", 1) or 1)

    if not chapter_entry_id or not title:
        return send_payload(
            request,
            {"success": False, "message": "chapter_entry_id and title are required"},
            status_code=400,
        )

    resource = create_entry_resource(
        int(chapter_entry_id),
        title,
        resource_type,
        summary,
        meta_text,
        thumbnail_url,
        content_text,
        display_order,
    )
    return send_payload(
        request,
        {"success": True, "message": "Entry resource created", "data": resource},
        status_code=201,
    )


@app.put("/api/entry-resource/{resource_id}")
async def entry_resource_update(request: Request, resource_id: int):
    existing = get_resource_by_id(resource_id)

    if not existing:
        return send_payload(
            request,
            {"success": False, "message": "Resource not found"},
            status_code=404,
        )

    body = await parse_request_payload(request)
    title = str(body.get("title", existing.get("title") or "")).strip()
    resource_type = str(body.get("resource_type", existing.get("resource_type") or "document")).strip().lower()
    summary = str(body.get("summary", existing.get("summary") or "")).strip() or None
    meta_text = str(body.get("meta_text", existing.get("meta_text") or "")).strip() or None
    thumbnail_url = str(body.get("thumbnail_url", existing.get("thumbnail_url") or "")).strip() or None

    content_text = body.get("content_text", existing.get("content_text"))
    content_text = str(content_text).strip() if content_text is not None else None

    display_order = int(body.get("display_order", existing.get("display_order") or 1) or 1)

    if not title:
        return send_payload(
            request,
            {"success": False, "message": "title is required"},
            status_code=400,
        )

    resource = update_entry_resource(
        resource_id,
        title,
        resource_type,
        summary,
        meta_text,
        thumbnail_url,
        content_text,
        display_order,
    )
    return send_payload(
        request,
        {"success": True, "message": "Entry resource updated", "data": resource},
    )


@app.delete("/api/entry-resource/{resource_id}")
async def entry_resource_delete(request: Request, resource_id: int):
    deleted = delete_entry_resource(resource_id)

    if deleted == 0:
        return send_payload(
            request,
            {"success": False, "message": "Resource not found"},
            status_code=404,
        )

    return send_payload(request, {"success": True, "message": "Entry resource deleted"})


@app.get("/api/resource-detail/{resource_id}")
async def resource_detail(request: Request, resource_id: int):
    resource = get_resource_by_id(resource_id)

    if not resource:
        return send_payload(
            request,
            {"success": False, "message": "Resource not found"},
            status_code=404,
        )

    return send_payload(
        request,
        {
            "success": True,
            "data": {
                "resource": resource,
                "article_html": resource.get("article_html") or "",
                "aside_html": resource.get("aside_html") or "",
                "sections": resource.get("sections") or [],
            },
        },
    )


@app.get("/api/resource-quick-check/{resource_id}")
async def resource_quick_check_list(request: Request, resource_id: int):
    data = get_resource_quick_checks(resource_id)
    return send_payload(request, {"success": True, "count": len(data), "data": data})


@app.post("/api/resource-quick-check")
async def resource_quick_check_create(request: Request):
    body = await parse_request_payload(request)
    resource_id = body.get("resource_id")
    question_text = str(body.get("question_text", "")).strip()
    options = body.get("options") or []
    display_order = int(body.get("display_order", 1) or 1)

    if not resource_id or not question_text or not isinstance(options, list) or not options:
        return send_payload(
            request,
            {
                "success": False,
                "message": "resource_id, question_text and non-empty options array are required",
            },
            status_code=400,
        )

    item = create_resource_quick_check(
        int(resource_id),
        question_text,
        [str(opt) for opt in options],
        display_order,
    )
    return send_payload(
        request,
        {"success": True, "message": "Quick check created", "data": item},
        status_code=201,
    )


@app.put("/api/resource-quick-check/{quick_check_id}")
async def resource_quick_check_update(request: Request, quick_check_id: int):
    existing = get_resource_quick_check_by_id(quick_check_id)

    if not existing:
        return send_payload(
            request,
            {"success": False, "message": "Quick check not found"},
            status_code=404,
        )

    body = await parse_request_payload(request)
    question_text = str(body.get("question_text", existing.get("question_text") or "")).strip()
    options = body.get("options", existing.get("options") or [])
    display_order = int(body.get("display_order", existing.get("display_order") or 1) or 1)

    if not question_text or not isinstance(options, list) or not options:
        return send_payload(
            request,
            {
                "success": False,
                "message": "question_text and non-empty options array are required",
            },
            status_code=400,
        )

    item = update_resource_quick_check(
        quick_check_id,
        question_text,
        [str(opt) for opt in options],
        display_order,
    )
    return send_payload(
        request,
        {"success": True, "message": "Quick check updated", "data": item},
    )


@app.delete("/api/resource-quick-check/{quick_check_id}")
async def resource_quick_check_delete(request: Request, quick_check_id: int):
    deleted = delete_resource_quick_check(quick_check_id)

    if deleted == 0:
        return send_payload(
            request,
            {"success": False, "message": "Quick check not found"},
            status_code=404,
        )

    return send_payload(request, {"success": True, "message": "Quick check deleted"})
