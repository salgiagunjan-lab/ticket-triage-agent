"""Shared output path helpers."""

from datetime import datetime
from pathlib import Path


def _safe_filename_part(value):
    return str(value).strip().replace("/", "-").replace("\\", "-").replace(" ", "_")


def build_output_path(model_name, thinking, root, extension, prefix="eval"):
    """Build a timestamped output path with model and thinking mode."""
    safe_model = _safe_filename_part(model_name)
    safe_thinking = _safe_filename_part(thinking)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    filename = f"{prefix}_{safe_model}_{safe_thinking}_{timestamp}.{extension}"
    return Path(root) / "output" / filename
