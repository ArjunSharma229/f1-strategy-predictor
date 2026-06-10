"""Ollama client. Calls a local Llama model; falls back to a templated
explanation on timeout or any error so the API never blocks the UI."""
from __future__ import annotations
import logging
import requests

from app.config import OLLAMA_BASE, OLLAMA_MODEL, OLLAMA_TIMEOUT_S
from app.llm import prompts
from app.schemas import Scenario

log = logging.getLogger("llm.client")


def narrate(scn: Scenario, pred: dict) -> str:
    prompt = prompts.build(scn, pred)
    try:
        resp = requests.post(
            f"{OLLAMA_BASE}/api/generate",
            json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False,
                  "options": {"temperature": 0.6, "num_predict": 160}},
            timeout=OLLAMA_TIMEOUT_S,
        )
        resp.raise_for_status()
        text = resp.json().get("response", "").strip()
        if text:
            return text
        log.warning("empty Ollama response, using fallback")
    except requests.RequestException as e:
        log.warning("Ollama unavailable (%s), using fallback", e)
    return prompts.fallback(scn, pred)


def health() -> bool:
    try:
        r = requests.get(f"{OLLAMA_BASE}/api/tags", timeout=3)
        return r.ok
    except requests.RequestException:
        return False
