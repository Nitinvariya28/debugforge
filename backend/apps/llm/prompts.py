"""Safe file-based prompt template renderer using string.Template."""

from __future__ import annotations

from pathlib import Path
from string import Template

from django.conf import settings


def render_prompt(template_name: str, version: str = "v1", **context: object) -> str:
    """Load prompt file from backend/prompts/<name>_<version>.txt and safely substitute $vars."""
    prompts_dir = Path(settings.BASE_DIR) / "prompts"
    tpl_path = prompts_dir / f"{template_name}_{version}.txt"
    raw = tpl_path.read_text(encoding="utf-8")
    str_ctx = {k: str(v) for k, v in context.items()}
    return Template(raw).safe_substitute(str_ctx)
