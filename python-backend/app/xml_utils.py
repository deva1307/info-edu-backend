from typing import Any
from xml.etree import ElementTree

from fastapi import Request
from fastapi.responses import JSONResponse, Response


def escape_xml(value: Any) -> str:
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def singularize(tag_name: str) -> str:
    if tag_name.endswith("ies"):
        return f"{tag_name[:-3]}y"
    if tag_name.endswith("s"):
        return tag_name[:-1]
    return "item"


def to_xml(value: Any, tag_name: str) -> str:
    if value is None:
        return f"<{tag_name}></{tag_name}>"
    if isinstance(value, list):
        item_tag = singularize(tag_name)
        inner = "".join(to_xml(item, item_tag) for item in value)
        return f"<{tag_name}>{inner}</{tag_name}>"
    if isinstance(value, dict):
        inner = "".join(to_xml(child, str(key)) for key, child in value.items())
        return f"<{tag_name}>{inner}</{tag_name}>"
    return f"<{tag_name}>{escape_xml(value)}</{tag_name}>"


def wants_xml(request: Request) -> bool:
    format_value = str(request.query_params.get("format", "")).lower()
    accept = str(request.headers.get("accept", "")).lower()
    content_type = str(request.headers.get("content-type", "")).lower()
    return (
        format_value == "xml"
        or "application/xml" in accept
        or "text/xml" in accept
        or "+xml" in accept
        or "application/xml" in content_type
        or "text/xml" in content_type
        or "+xml" in content_type
    )


def send_payload(request: Request, payload: dict[str, Any], status_code: int = 200) -> Response:
    if wants_xml(request):
        xml = f'<?xml version="1.0" encoding="UTF-8"?>{to_xml(payload, "response")}'
        return Response(content=xml, status_code=status_code, media_type="application/xml")
    return JSONResponse(content=payload, status_code=status_code)


def coerce_scalar(value: str) -> Any:
    text = value.strip()
    if text == "":
        return ""
    lowered = text.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if lowered == "null":
        return None
    try:
        if "." in text:
            return float(text)
        return int(text)
    except Exception:
        return text


def xml_element_to_value(elem: ElementTree.Element) -> Any:
    children = list(elem)
    if not children:
        return coerce_scalar(elem.text or "")
    result: dict[str, Any] = {}
    for child in children:
        child_val = xml_element_to_value(child)
        if child.tag in result:
            if isinstance(result[child.tag], list):
                result[child.tag].append(child_val)
            else:
                result[child.tag] = [result[child.tag], child_val]
        else:
            result[child.tag] = child_val
    return result


def parse_xml_body(raw_xml: str) -> dict[str, Any]:
    raw_xml = raw_xml.strip()
    if not raw_xml:
        return {}
    root = ElementTree.fromstring(raw_xml)
    value = xml_element_to_value(root)
    if isinstance(value, dict):
        return value
    return {root.tag: value}


async def parse_request_payload(request: Request) -> dict[str, Any]:
    content_type = str(request.headers.get("content-type", "")).lower()
    if "application/xml" in content_type or "text/xml" in content_type or "+xml" in content_type:
        raw = (await request.body()).decode("utf-8", errors="ignore")
        return parse_xml_body(raw)
    if "application/x-www-form-urlencoded" in content_type or "multipart/form-data" in content_type:
        try:
            form = await request.form()
            return {str(key): value for key, value in form.items()}
        except Exception:
            return {}
    if "application/json" in content_type:
        try:
            data = await request.json()
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}
    # Fallback for clients that forget to set Content-Type but still send JSON.
    try:
        data = await request.json()
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}
