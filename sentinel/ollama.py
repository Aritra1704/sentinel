from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any
from urllib import error, request


LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class OllamaClient:
    base_url: str
    enabled: bool

    def generate(self, model: str, prompt: str) -> str | None:
        if not self.enabled:
            return None

        body = json.dumps(
            {
                "model": model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.1},
            }
        ).encode("utf-8")
        endpoint = f"{self.base_url.rstrip('/')}/api/generate"
        req = request.Request(
            endpoint,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with request.urlopen(req, timeout=90) as response:
                payload: dict[str, Any] = json.loads(response.read().decode("utf-8"))
        except (error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            LOGGER.warning("Ollama request failed: %s", exc)
            return None

        result = payload.get("response")
        return result.strip() if isinstance(result, str) else None
