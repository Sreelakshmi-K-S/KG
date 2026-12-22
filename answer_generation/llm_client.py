
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any


class OllamaClient:
    """Client for locally running Ollama language models."""

    def __init__(
        self,
        model: str = "llama3.2:3b",
        base_url: str = "http://localhost:11434",
        timeout: int = 180,
    ) -> None:

        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def generate(
        self,
        prompt: str,
        temperature: float = 0.2,
    ) -> str:

        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
            },
        }

        request = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(
                request,
                timeout=self.timeout,
            ) as response:

                result = json.loads(
                    response.read().decode("utf-8")
                )

                return result.get("response", "").strip()

        except urllib.error.URLError as exc:
            raise RuntimeError(
                "Could not connect to Ollama. "
                "Check that Ollama is running."
            ) from exc

        except (json.JSONDecodeError, KeyError) as exc:
            raise RuntimeError(
                "Invalid response received from Ollama."
            ) from exc
