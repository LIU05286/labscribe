"""Prompting, providers, and offline report rendering."""

from .fallback import render_fallback_report
from .prompt import build_messages, load_image_data_url
from .providers import OpenAICompatibleProvider

__all__ = [
    "OpenAICompatibleProvider",
    "build_messages",
    "load_image_data_url",
    "render_fallback_report",
]

