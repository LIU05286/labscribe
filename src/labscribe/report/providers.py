from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Protocol


class ChatProvider(Protocol):
    def complete(self, messages: list[dict[str, Any]]) -> str: ...


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout_s: float = 240.0,
        extra_payload: dict[str, Any] | None = None,
    ) -> None:
        if not api_key.strip():
            raise ValueError("api_key must not be empty")
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_s = timeout_s
        self.last_usage: dict[str, Any] | None = None
        self.extra_payload = dict(extra_payload or {})

    @property
    def endpoint(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return f"{self.base_url}/chat/completions"

    def complete(self, messages: list[dict[str, Any]]) -> str:
        self.last_usage = None
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.1,
        }
        payload.update(self.extra_payload)
        request = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "User-Agent": "labscribe/0.1",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:2000]
            raise RuntimeError(f"report API returned HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"report API is unreachable: {exc.reason}") from exc
        try:
            data = json.loads(body)
            usage = data.get("usage")
            if isinstance(usage, dict):
                self.last_usage = usage
            content = data["choices"][0]["message"]["content"]
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("report API returned an unexpected response") from exc
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("report API returned empty content")
        return content.strip() + "\n"

