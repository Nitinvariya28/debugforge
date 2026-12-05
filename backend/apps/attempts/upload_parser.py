"""Template report upload validation and section parser (.md, .txt, .docx, .pdf)."""

from __future__ import annotations

import io
from pathlib import Path
import re
from typing import Any
import uuid
import xml.etree.ElementTree as ET
import zipfile

from django.conf import settings
from rest_framework import status

from apps.common.exceptions import ApiDomainError
from apps.common.storage import get_storage_backend

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {".md", ".txt", ".docx", ".pdf"}


def _extract_docx_text(raw: bytes) -> str:
    if not raw.startswith(b"PK\x03\x04"):
        raise ApiDomainError(
            code="UNSUPPORTED_FILE_TYPE",
            message="Invalid DOCX signature.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        paragraphs = []
        for elem in root.iter():
            if elem.tag.endswith("}t") and elem.text:
                paragraphs.append(elem.text)
            elif elem.tag.endswith("}p"):
                paragraphs.append("\n")
        return "".join(paragraphs).strip()
    except (KeyError, zipfile.BadZipFile, ET.ParseError) as exc:
        raise ApiDomainError(
            code="UNPARSEABLE_REPORT",
            message="Could not extract text from uploaded DOCX file.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc


def _extract_pdf_text(raw: bytes) -> str:
    if not raw.startswith(b"%PDF-"):
        raise ApiDomainError(
            code="UNSUPPORTED_FILE_TYPE",
            message="Invalid PDF signature.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    decoded = raw.decode("latin-1", errors="ignore")
    text_chunks = re.findall(r"\(([^()]{3,})\)", decoded)
    extracted = "\n".join(text_chunks).strip()
    if len(extracted) < 20:
        raise ApiDomainError(
            code="UNPARSEABLE_REPORT",
            message="PDF contains insufficient extractable text; upload Markdown (.md) or DOCX.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return extracted


def _normalize_status(val: str) -> str:
    low = (val or "").strip().lower()
    if "hypo" in low:
        return "Hypothesis"
    return "Confirmed"


def _normalize_severity(val: str) -> str:
    low = (val or "").strip().lower()
    if "crit" in low:
        return "Critical"
    if "high" in low:
        return "High"
    if "low" in low:
        return "Low"
    return "Medium"


def _parse_markdown_report(text: str) -> tuple[dict[str, Any], list[str]]:
    warnings: list[str] = []
    cleaned = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL).strip()
    if len(cleaned) < 20:
        raise ApiDomainError(
            code="UNPARSEABLE_REPORT",
            message="Uploaded report is too short to parse.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    summary_match = re.search(
        r"##\s*(?:1\.)?\s*Case\s*(?:Summary|Overview)\s*\n(.*?)(?=\n##\s|\n###\s*Finding|\Z)",
        cleaned,
        re.IGNORECASE | re.DOTALL,
    )
    case_summary = summary_match.group(1).strip() if summary_match else cleaned[:400].strip()
    if not summary_match:
        warnings.append("Missing explicit `## Case Summary` heading; extracted leading paragraph.")

    # Split findings before optional Finding Chains section
    findings_region = re.split(r"\n##\s*Finding\s*Chains\b", cleaned, flags=re.IGNORECASE)[0]
    finding_blocks = re.split(r"\n###\s*Finding\s*\d*[:\s-]*", findings_region, flags=re.IGNORECASE)
    parsed_findings: list[dict[str, str]] = []
    for blk in finding_blocks[1:]:
        lines = blk.strip().splitlines()
        title = lines[0].strip() if lines else "Untitled Finding"
        body = "\n".join(lines[1:])

        def _field(label: str) -> str:
            m = re.search(
                rf"(?:^|\n)\s*(?:-\s*)?(?:\*\*)?{label}(?:\*\*)?\s*:\s*(?:\*\*)?\s*(.*?)(?=\n\s*(?:-\s*)?(?:\*\*)?[A-Za-z][^:\n]{{1,32}}(?:\*\*)?\s*:|\Z)",
                body,
                re.IGNORECASE | re.DOTALL,
            )
            return m.group(1).strip() if m else ""

        parsed_findings.append(
            {
                "title": title,
                "status": _normalize_status(_field("Status")),
                "severity": _normalize_severity(_field("Severity")),
                "location": _field("Location(?:\\s*&\\s*Evidence)?"),
                "root_cause": _field("Root\\s*Cause"),
                "expected_vs_actual": _field("Expected\\s*vs\\.?\\s*Actual(?:\\s*Behavior)?"),
                "impact": _field("Impact(?:\\s*&\\s*Risk)?"),
                "correction": _field("(?:Proposed\\s*)?(?:Correction|Fix)"),
                "prevention": _field("Prevention(?:\\s*(?:&|and)\\s*Validation)?"),
            }
        )

    if not parsed_findings:
        warnings.append("No `### Finding` blocks detected; please review and add findings before submit.")

    # Optional L15 Finding Chains section
    parsed_chains: list[dict[str, str]] = []
    chains_split = re.split(r"\n##\s*Finding\s*Chains\b", cleaned, flags=re.IGNORECASE)
    if len(chains_split) > 1:
        chain_blocks = re.split(r"\n###\s*Chain\s*\d*[:\s-]*", chains_split[1], flags=re.IGNORECASE)
        for cblk in chain_blocks[1:]:
            clines = cblk.strip().splitlines()
            ctitle = clines[0].strip() if clines else ""
            cbody = "\n".join(clines[1:])
            rc_m = re.search(r"Root\s*Cause(?:\*\*)?\s*:\s*(.*?)(?=\n\s*(?:-\s*)?(?:\*\*)?System|\Z)", cbody, re.IGNORECASE | re.DOTALL)
            si_m = re.search(r"System\s*Impact(?:\*\*)?\s*:\s*(.*)", cbody, re.IGNORECASE | re.DOTALL)
            if ctitle or rc_m:
                parsed_chains.append(
                    {
                        "chain_title": ctitle,
                        "root_cause": rc_m.group(1).strip() if rc_m else cbody.strip(),
                        "system_impact": si_m.group(1).strip() if si_m else "",
                    }
                )

    return {
        "case_summary": case_summary,
        "findings": parsed_findings,
        "finding_chains": parsed_chains,
    }, warnings


def store_and_parse_upload(attempt_id: str, uploaded_file) -> dict[str, Any]:
    """Validate uploaded report file, store safely under UUID key, and parse JSON sections."""
    filename = Path(getattr(uploaded_file, "name", "") or "").name
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ApiDomainError(
            code="UNSUPPORTED_FILE_TYPE",
            message=f"Allowed file extensions: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    size = getattr(uploaded_file, "size", None)
    if size is not None and size > MAX_UPLOAD_BYTES:
        raise ApiDomainError(
            code="FILE_TOO_LARGE",
            message="Uploaded report exceeds 5 MB limit.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    raw_bytes = uploaded_file.read()
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise ApiDomainError(
            code="FILE_TOO_LARGE",
            message="Uploaded report exceeds 5 MB limit.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if ext in {".md", ".txt"}:
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ApiDomainError(
                code="UNPARSEABLE_REPORT",
                message="Text/Markdown file must be UTF-8 encoded.",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc
    elif ext == ".docx":
        text = _extract_docx_text(raw_bytes)
    else:
        text = _extract_pdf_text(raw_bytes)

    parsed_json, warnings = _parse_markdown_report(text)
    rel_key = f"uploads/attempts/{attempt_id}/{uuid.uuid4().hex}{ext}"
    content_type = getattr(uploaded_file, "content_type", None) or "application/octet-stream"
    get_storage_backend().put_bytes(rel_key, raw_bytes, content_type=content_type)

    return {
        "upload_key": rel_key,
        "word_count": len(text.split()),
        "parsed_content_json": parsed_json,
        "warnings": warnings,
    }
