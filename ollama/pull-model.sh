#!/bin/sh
# Pull the LLM into the ollama volume once. Subsequent runs are cached.
set -e
echo "Pulling ${OLLAMA_MODEL} into Ollama (first run downloads ~5GB)…"
until ollama list >/dev/null 2>&1; do
  echo "waiting for ollama daemon…"; sleep 2
done
ollama pull "${OLLAMA_MODEL}"
echo "Model ${OLLAMA_MODEL} ready."
