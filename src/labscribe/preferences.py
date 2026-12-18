from __future__ import annotations

import contextlib
import json
import os
import threading
import time
from pathlib import Path
from typing import Any

DEFAULT_PROVIDER = "deepseek"
DEFAULT_MODEL = "deepseek-flash"
DEFAULT_BASE_URL = "https://api.deepseek.com"


def _m(model_id: str, name: str | None = None) -> dict[str, str]:
    return {"id": model_id, "name": name or model_id}


PROVIDER_PRESETS: list[dict[str, Any]] = [
    {
        "id": "deepseek",
        "name": "DeepSeek",
        "slug": "deepseek-official",
        "default_base_url": "https://api.deepseek.com",
        "models": [
            _m("deepseek-flash", "DeepSeek-V4.1-Flash"),
            _m("deepseek-v4-pro", "DeepSeek-V4-Pro"),
            _m("deepseek-chat", "DeepSeek-Chat"),
            _m("deepseek-reasoner", "DeepSeek-Reasoner"),
        ],
        "requires_key": True,
        "supports_thinking": True,
    },
    {
        "id": "qwen",
        "name": "通义千问 (阿里云百炼)",
        "slug": "dashscope-qwen",
        "default_base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "models": [
            _m("qwen-vl-max", "Qwen-VL-Max"),
            _m("qwen-vl-plus", "Qwen-VL-Plus"),
            _m("qwen3-vl-plus", "Qwen3-VL-Plus"),
            _m("qwen2.5-vl-72b-instruct", "Qwen2.5-VL-72B"),
        ],
        "requires_key": True,
        "supports_thinking": False,
    },
    {
        "id": "zhipu",
        "name": "智谱 GLM",
        "slug": "zhipu-bigmodel",
        "default_base_url": "https://open.bigmodel.cn/api/paas/v4",
        "models": [
            _m("glm-4.5v", "GLM-4.5V"),
            _m("glm-4v-plus", "GLM-4V-Plus"),
            _m("glm-4v-flash", "GLM-4V-Flash"),
        ],
        "requires_key": True,
        "supports_thinking": False,
    },
    {
        "id": "moonshot",
        "name": "Kimi (Moonshot)",
        "slug": "moonshot-ai",
        "default_base_url": "https://api.moonshot.cn/v1",
        "models": [
            _m("moonshot-v1-8k-vision-preview", "Moonshot Vision 8K"),
            _m("moonshot-v1-32k-vision-preview", "Moonshot Vision 32K"),
        ],
        "requires_key": True,
        "supports_thinking": False,
    },
    {
        "id": "openai",
        "name": "OpenAI",
        "slug": "openai-official",
        "default_base_url": "https://api.openai.com/v1",
        "models": [
            _m("gpt-4o", "GPT-4o"),
            _m("gpt-4o-mini", "GPT-4o mini"),
            _m("gpt-4.1", "GPT-4.1"),
        ],
        "requires_key": True,
        "supports_thinking": False,
    },
    {
        "id": "gemini",
        "name": "Google Gemini",
        "slug": "gemini-openai-compat",
        "default_base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "models": [
            _m("gemini-2.5-flash", "Gemini 2.5 Flash"),
            _m("gemini-2.5-pro", "Gemini 2.5 Pro"),
        ],
        "requires_key": True,
        "supports_thinking": False,
    },
    {
        "id": "siliconflow",
        "name": "硅基流动 (SiliconFlow)",
        "slug": "siliconflow",
        "default_base_url": "https://api.siliconflow.cn/v1",
        "models": [
            _m("Qwen/Qwen2.5-VL-72B-Instruct", "Qwen2.5-VL-72B"),
            _m("Pro/Qwen/Qwen2.5-VL-7B-Instruct", "Qwen2.5-VL-7B (Pro)"),
        ],
        "requires_key": True,
        "supports_thinking": False,
    },
    {
        "id": "openrouter",
        "name": "OpenRouter",
        "slug": "openrouter",
        "default_base_url": "https://openrouter.ai/api/v1",
        "models": [
            _m("google/gemini-2.5-flash", "Gemini 2.5 Flash"),
            _m("qwen/qwen-2.5-vl-72b-instruct", "Qwen2.5-VL-72B"),
            _m("openai/gpt-4o", "GPT-4o"),
        ],
        "requires_key": True,
        "supports_thinking": False,
    },
    {
        "id": "ollama",
        "name": "本地 Ollama",
        "slug": "ollama-local",
        "default_base_url": "http://127.0.0.1:11434/v1",
        "models": [
            _m("qwen2.5vl:7b", "Qwen2.5-VL 7B"),
            _m("qwen2.5vl:32b", "Qwen2.5-VL 32B"),
            _m("llama3.2-vision", "Llama 3.2 Vision"),
        ],
        "requires_key": False,
        "supports_thinking": False,
    },
    {
        "id": "vllm",
        "name": "本地 vLLM / LM Studio",
        "slug": "vllm-local",
        "default_base_url": "http://127.0.0.1:8000/v1",
        "models": [
            _m("Qwen/Qwen2.5-VL-7B-Instruct", "Qwen2.5-VL-7B"),
        ],
        "requires_key": False,
        "supports_thinking": False,
    },
    {
        "id": "custom",
        "name": "自定义 OpenAI 兼容",
        "slug": "custom-openai",
        "default_base_url": "http://127.0.0.1:8000/v1",
        "models": [],
        "requires_key": False,
        "supports_thinking": False,
    },
]

PRESET_MAP: dict[str, dict[str, Any]] = {item["id"]: item for item in PROVIDER_PRESETS}


def _mask_key(key: str) -> str:
    cleaned = key.strip()
    if not cleaned:
        return ""
    if len(cleaned) >= 10:
        return f"{cleaned[:4]}...{cleaned[-4:]}"
    return "已配置"


def _default_profile(preset: dict[str, Any]) -> dict[str, Any]:
    return {
        "api_key": "",
        "base_url": preset["default_base_url"],
        "model": preset["models"][0]["id"] if preset["models"] else "",
        "models": [dict(item) for item in preset["models"]],
    }


def _normalize_models(raw: Any, fallback: list[dict[str, str]]) -> list[dict[str, str]]:
    if not isinstance(raw, list):
        return [dict(item) for item in fallback]
    result: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in raw:
        if isinstance(item, str):
            mid = item.strip()
            name = mid
        elif isinstance(item, dict):
            mid = str(item.get("id") or "").strip()
            name = str(item.get("name") or mid).strip() or mid
        else:
            continue
        if not mid or len(mid) > 200 or mid in seen:
            continue
        seen.add(mid)
        result.append({"id": mid, "name": name[:200]})
    return result


def _guess_provider(base_url: str) -> str:
    low = base_url.lower()
    if "deepseek" in low:
        return "deepseek"
    if "dashscope" in low:
        return "qwen"
    if "bigmodel" in low:
        return "zhipu"
    if "moonshot" in low:
        return "moonshot"
    if "generativelanguage.googleapis" in low:
        return "gemini"
    if "siliconflow" in low:
        return "siliconflow"
    if "openrouter" in low:
        return "openrouter"
    if "11434" in low or "ollama" in low:
        return "ollama"
    if "api.openai.com" in low:
        return "openai"
    return "custom"


class UserPreferences:
    """Local console settings; API responses never contain saved raw secrets."""

    def __init__(
        self, path: Path, *, board: str = "sunrise@10.42.0.111", remote_dir: str = "labscribe"
    ) -> None:
        self.path = path
        self._lock = threading.RLock()
        self._data: dict[str, Any] = {
            "active_provider": DEFAULT_PROVIDER,
            "enabled_providers": [DEFAULT_PROVIDER],
            "remember_api_key": True,
            "board": board,
            "remote_dir": remote_dir,
            "profiles": {pid: _default_profile(p) for pid, p in PRESET_MAP.items()},
        }
        if path.is_file():
            try:
                saved = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                saved = {}
            if isinstance(saved, dict):
                self._load_saved(saved)
        elif os.environ.get("LABSCRIBE_API_KEY"):
            base_url = os.environ.get("LABSCRIBE_BASE_URL", DEFAULT_BASE_URL)
            model = os.environ.get("LABSCRIBE_MODEL", DEFAULT_MODEL)
            pid = _guess_provider(base_url)
            self._data["active_provider"] = pid
            self._data["enabled_providers"] = [pid]
            self._data["remember_api_key"] = False
            self._data["profiles"][pid]["api_key"] = os.environ["LABSCRIBE_API_KEY"]
            self._data["profiles"][pid]["base_url"] = base_url
            self._data["profiles"][pid]["model"] = model
            self._ensure_model_entry(pid, model)
        self._sync_enabled()
        self._apply_environment()

    def _ensure_model_entry(self, pid: str, model_id: str) -> None:
        mid = model_id.strip()
        if not mid:
            return
        models = self._data["profiles"][pid]["models"]
        if not any(m["id"] == mid for m in models):
            models.append({"id": mid, "name": mid})

    def _sync_enabled(self) -> None:
        enabled = [p for p in self._data.get("enabled_providers", []) if p in PRESET_MAP]
        active = self._data["active_provider"]
        if active in PRESET_MAP and active not in enabled:
            enabled.insert(0, active)
        for pid, row in self._data["profiles"].items():
            if row["api_key"].strip() and pid not in enabled:
                enabled.append(pid)
        if not enabled:
            enabled = [DEFAULT_PROVIDER]
        self._data["enabled_providers"] = enabled

    def _load_saved(self, saved: dict[str, Any]) -> None:
        for key in ("remember_api_key", "board", "remote_dir"):
            if isinstance(saved.get(key), type(self._data[key])):
                self._data[key] = saved[key]
        raw_enabled = saved.get("enabled_providers")
        if isinstance(raw_enabled, list):
            self._data["enabled_providers"] = [
                p for p in raw_enabled if isinstance(p, str) and p in PRESET_MAP
            ]
        raw_profiles = saved.get("profiles")
        if isinstance(raw_profiles, dict):
            for pid, preset in PRESET_MAP.items():
                row = raw_profiles.get(pid)
                if not isinstance(row, dict):
                    continue
                profile = self._data["profiles"][pid]
                for field in ("api_key", "base_url", "model"):
                    if isinstance(row.get(field), str):
                        profile[field] = row[field]
                if "models" in row:
                    profile["models"] = _normalize_models(row["models"], preset["models"])
                elif isinstance(row.get("custom_models"), list):
                    # Migrate previous custom_models list format.
                    merged = [dict(m) for m in preset["models"]]
                    seen = {m["id"] for m in merged}
                    for cm in row["custom_models"]:
                        if isinstance(cm, str) and cm.strip() and cm.strip() not in seen:
                            merged.append({"id": cm.strip(), "name": cm.strip()})
                            seen.add(cm.strip())
                    profile["models"] = merged
                if not profile["base_url"]:
                    profile["base_url"] = preset["default_base_url"]
                self._ensure_model_entry(pid, profile["model"])
            active = saved.get("active_provider")
            if isinstance(active, str) and active in PRESET_MAP:
                self._data["active_provider"] = active
        else:
            # Backward-compatible migration from single-provider v0.2 settings.json.
            base_url = saved.get("base_url") if isinstance(saved.get("base_url"), str) else DEFAULT_BASE_URL
            model = saved.get("model") if isinstance(saved.get("model"), str) else DEFAULT_MODEL
            api_key = saved.get("api_key") if isinstance(saved.get("api_key"), str) else ""
            pid = _guess_provider(base_url) if base_url else DEFAULT_PROVIDER
            self._data["active_provider"] = pid
            self._data["enabled_providers"] = [pid]
            profile = self._data["profiles"][pid]
            if base_url.strip():
                profile["base_url"] = base_url.strip()
            if model.strip():
                profile["model"] = model.strip()
                self._ensure_model_entry(pid, profile["model"])
            if api_key.strip():
                profile["api_key"] = api_key.strip()

    def _apply_environment(self) -> None:
        pid = self._data["active_provider"]
        profile = self._data["profiles"][pid]
        if profile["api_key"]:
            os.environ["LABSCRIBE_API_KEY"] = profile["api_key"]
        else:
            os.environ.pop("LABSCRIBE_API_KEY", None)
        if profile["model"]:
            os.environ["LABSCRIBE_MODEL"] = profile["model"]
        if profile["base_url"]:
            os.environ["LABSCRIBE_BASE_URL"] = profile["base_url"]

    def resolve_provider(
        self, provider_id: str | None = None, model_override: str = ""
    ) -> tuple[str, str, str, dict[str, Any]]:
        """Return (base_url, model, api_key, preset) for the requested provider."""
        with self._lock:
            pid = provider_id if provider_id in PRESET_MAP else self._data["active_provider"]
            preset = PRESET_MAP[pid]
            profile = self._data["profiles"][pid]
            base_url = profile["base_url"].strip() or preset["default_base_url"]
            model = model_override.strip() or profile["model"].strip()
            if not model and profile["models"]:
                model = profile["models"][0]["id"]
            api_key = profile["api_key"].strip()
            if not api_key and pid == self._data["active_provider"]:
                api_key = os.environ.get("LABSCRIBE_API_KEY", "").strip()
            if not api_key and not preset["requires_key"]:
                api_key = "local"
            return base_url, model, api_key, preset

    def public(self) -> dict[str, Any]:
        with self._lock:
            active_id = self._data["active_provider"]
            active = self._data["profiles"][active_id]
            profiles_pub = {}
            for pid, preset in PRESET_MAP.items():
                row = self._data["profiles"][pid]
                profiles_pub[pid] = {
                    "configured": bool(row["api_key"].strip()) or not preset["requires_key"],
                    "has_key": bool(row["api_key"].strip()),
                    "key_hint": _mask_key(row["api_key"]),
                    "base_url": row["base_url"],
                    "model": row["model"],
                    "models": [dict(m) for m in row["models"]],
                }
            return {
                "active_provider": active_id,
                "enabled_providers": list(self._data["enabled_providers"]),
                "configured": profiles_pub[active_id]["configured"],
                "key_hint": profiles_pub[active_id]["key_hint"],
                "remember_api_key": self._data["remember_api_key"],
                "model": active["model"],
                "base_url": active["base_url"],
                "board": self._data["board"],
                "remote_dir": self._data["remote_dir"],
                "providers": PROVIDER_PRESETS,
                "profiles": profiles_pub,
            }

    @staticmethod
    def _clean_str(value: Any, name: str, *, allow_empty: bool = False) -> str:
        if not isinstance(value, str):
            raise ValueError(f"{name} must be a string")
        cleaned = value.strip()
        if not allow_empty and not cleaned:
            raise ValueError(f"{name} must not be empty")
        if len(cleaned) > 500 or any(ord(ch) < 32 for ch in cleaned):
            raise ValueError(f"{name} contains invalid characters")
        return cleaned

    def update(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if "remember_api_key" in payload:
                if not isinstance(payload["remember_api_key"], bool):
                    raise ValueError("remember_api_key must be a boolean")
                self._data["remember_api_key"] = payload["remember_api_key"]
            for key in ("board", "remote_dir"):
                if key in payload:
                    self._data[key] = self._clean_str(payload[key], key)

            remove_pid = payload.get("remove_provider")
            if isinstance(remove_pid, str) and remove_pid in PRESET_MAP:
                self._data["enabled_providers"] = [
                    p for p in self._data["enabled_providers"] if p != remove_pid
                ]
                self._data["profiles"][remove_pid]["api_key"] = ""
                if self._data["active_provider"] == remove_pid:
                    self._data["active_provider"] = (
                        self._data["enabled_providers"][0]
                        if self._data["enabled_providers"]
                        else DEFAULT_PROVIDER
                    )
                self._sync_enabled()
                self._apply_environment()
                self._save()
                return self.public()

            add_pid = payload.get("add_provider")
            if isinstance(add_pid, str) and add_pid in PRESET_MAP:
                if add_pid not in self._data["enabled_providers"]:
                    self._data["enabled_providers"].append(add_pid)
                self._save()
                return self.public()

            target_id = payload.get("provider") or payload.get("active_provider")
            if target_id is not None:
                if not isinstance(target_id, str) or target_id not in PRESET_MAP:
                    raise ValueError(f"unsupported provider: {target_id}")
                if target_id not in self._data["enabled_providers"]:
                    self._data["enabled_providers"].append(target_id)
                if payload.get("set_active") is True:
                    self._data["active_provider"] = target_id
                profile = self._data["profiles"][target_id]
                preset = PRESET_MAP[target_id]

                if "base_url" in payload:
                    profile["base_url"] = self._clean_str(
                        payload["base_url"], "base_url", allow_empty=True
                    ) or preset["default_base_url"]
                if "models" in payload:
                    profile["models"] = _normalize_models(payload["models"], [])
                if "model" in payload:
                    profile["model"] = self._clean_str(payload["model"], "model", allow_empty=True)
                    self._ensure_model_entry(target_id, profile["model"])
                if not profile["model"] and profile["models"]:
                    profile["model"] = profile["models"][0]["id"]
                api_key = payload.get("api_key")
                if api_key is not None:
                    cleaned_key = self._clean_str(api_key, "api_key", allow_empty=True)
                    if cleaned_key:
                        profile["api_key"] = cleaned_key
                if payload.get("clear_api_key") is True:
                    profile["api_key"] = ""

            self._sync_enabled()
            self._apply_environment()
            self._save()
            return self.public()

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        persisted_profiles = {}
        for pid, row in self._data["profiles"].items():
            copy = dict(row)
            if not self._data["remember_api_key"]:
                copy["api_key"] = ""
            persisted_profiles[pid] = copy
        persisted = {
            "active_provider": self._data["active_provider"],
            "enabled_providers": list(self._data["enabled_providers"]),
            "remember_api_key": self._data["remember_api_key"],
            "board": self._data["board"],
            "remote_dir": self._data["remote_dir"],
            "profiles": persisted_profiles,
        }
        temporary = self.path.with_suffix(f"{self.path.suffix}.{threading.get_ident()}.tmp")
        temporary.write_text(
            json.dumps(persisted, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        with contextlib.suppress(OSError):
            temporary.chmod(0o600)
        try:
            for attempt in range(25):
                try:
                    temporary.replace(self.path)
                    return
                except PermissionError:
                    if attempt == 24:
                        raise
                    time.sleep(0.02)
        finally:
            if temporary.exists():
                with contextlib.suppress(OSError):
                    temporary.unlink()
