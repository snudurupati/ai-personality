"""Minimal client for any OpenAI-compatible chat completions server.

Works with vLLM, llama.cpp server, LM Studio, Ollama's OpenAI shim.
Local servers usually ignore the api key; pass one only if yours needs it.
"""

import time

import requests

DEFAULT_TIMEOUT = 180


class ChatClient:
    def __init__(self, base_url, model, api_key=None, timeout=DEFAULT_TIMEOUT,
                 max_retries=3, backoff=2.0, session=None,
                 extra_payload=None):
        self.base_url = str(base_url).rstrip("/")
        self.model = model
        self.api_key = api_key or ""
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff = backoff
        self.session = session or requests.Session()
        self.extra_payload = dict(extra_payload or {})

    def chat(self, messages, temperature=0.7, seed=None, max_tokens=None):
        """One chat completion. Returns the assistant text."""
        url = self.base_url + "/chat/completions"
        payload = {"model": self.model, "messages": messages,
                   "temperature": temperature}
        if seed is not None:
            payload["seed"] = int(seed)
        if max_tokens:
            payload["max_tokens"] = int(max_tokens)
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key

        last_err = None
        for attempt in range(self.max_retries):
            try:
                r = self.session.post(url, json=payload, headers=headers,
                                      timeout=self.timeout)
                if r.status_code == 429 or r.status_code >= 500:
                    last_err = RuntimeError(
                        "HTTP %d: %s" % (r.status_code, r.text[:200]))
                else:
                    r.raise_for_status()
                    data = r.json()
                    return data["choices"][0]["message"]["content"]
            except (requests.RequestException, KeyError, IndexError,
                    ValueError) as exc:
                last_err = exc
            time.sleep(self.backoff * (2 ** attempt))
        raise RuntimeError("chat failed after %d attempts: %s"
                           % (self.max_retries, last_err))
