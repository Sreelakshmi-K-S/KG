
from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request
from typing import Any


class OllamaClient:
    """Client for locally running Ollama language models."""

    def __init__(
        self,
        model: str = "llama3.2:3b",
        base_url: str = "http://localhost:11434",
        timeout: int = 600,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def generate(
        self,
        prompt: str,
        temperature: float = 0.1,
    ) -> str:

        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": 256,
                "num_ctx": 2048,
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

                explanation = result.get(
                    "response", ""
                ).strip()

                if not explanation:
                    raise RuntimeError(
                        "Ollama returned an empty response."
                    )

                return explanation

        except (TimeoutError, socket.timeout) as exc:
            raise RuntimeError(
                f"Ollama timed out after {self.timeout} seconds."
            ) from exc

        except urllib.error.URLError as exc:
            raise RuntimeError(
                "Could not connect to Ollama. "
                "Check that Ollama is running."
            ) from exc

        except (json.JSONDecodeError, KeyError) as exc:
            raise RuntimeError(
                "Invalid response received from Ollama."
            ) from exc
