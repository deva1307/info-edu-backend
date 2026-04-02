# Python Backend (FastAPI)

This is a Python port of the Node.js backend, with the same API paths and XML/JSON response behavior.

## Run

```bat
cd /d C:\Users\punni\Documents\Python\info-edu-backend\python-backend
start-python-backend.bat
```

By default it runs on `http://localhost:8001`.

## Notes

- Reads DB/JWT config from:
  - `python-backend/.env` (if present)
  - otherwise `backend/.env`
- Supports:
  - `?format=xml` OR `Accept: application/xml` for XML response
  - JSON and XML request bodies for POST APIs
- Static assets are served from `backend/public` at `/assets`.

## Content Import Flow

```text
Google Drive/docx source
-> folder_content_builder.py
-> content.xml file
-> xml_content_store.py
-> _parse_folder_content_xml(path)
-> _folder_entry_resources(entry_id) / _folder_topics() / _folder_chapters()
-> load_*_from_xml() functions
-> services.py get_*() functions
-> main.py API route
-> frontend
```

### Main imports

- `app/main.py`
  `from .folder_content_builder import build_folder_content`

- `app/folder_content_builder.py`
  `build_folder_content(target="all")`

- `app/services.py`
  `from .xml_content_store import load_chapters_from_xml, load_entry_resources_from_xml, ...`

- `app/xml_content_store.py`
  `XML_CONTENT_DIR = BASE_DIR / "python-backend" / "content_xml"`

### Meaning

- `folder_content_builder.py` builds the Maths and NDA folder content directly inside the app.
- `content_xml` folder is the source.
- `xml_content_store.py` reads and converts the XML content.
- `services.py` uses those loader functions.
- `main.py` exposes the content through API routes.

### One-line

`folder_content_builder` -> `content_xml` -> `xml_content_store` -> `services` -> `main.py` API

## Build Maths/NDA Folder Content

Use the API route below to build folder content directly from the backend:

```http
POST /api/folder-content/build
Content-Type: application/json

{
  "target": "all"
}
```

`target` supports `all`, `maths`, or `nda`.
