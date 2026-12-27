"""Sends one request to a model running on this computer through Ollama."""
import json
import os
import urllib.error
import urllib.request

class ModelError(Exception):
    """The model started but could not finish its reply."""


URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")


def ask(model, system, user, seed, temperature, schema=None, longest=300):
    """Return the model's reply as text.

    The seed picks the random choices the model makes. The same seed normally
    repeats an answer, and different seeds show how much answers vary.
    """
    # Every setting that changes the choice of words is spelled out here. Models come with their own
    # defaults, and one of them ("presence_penalty", which punishes repeated words) made the judge worse.
    options = {
        "seed": seed,
        "temperature": temperature,
        "top_k": 40,
        "top_p": 0.9,
        "repeat_penalty": 1.0,
        "presence_penalty": 0.0,
        "frequency_penalty": 0.0,
        "num_ctx": 4096,
        "num_predict": longest,
    }
    # "think" is off so that models with a hidden reasoning step answer directly, which is much faster.
    body = {
        "model": model,
        "stream": False,
        "think": False,
        "messages": [{"role": "system", "content": system}] if system else [],
        "options": options,
    }
    body["messages"].append({"role": "user", "content": user})
    if schema:
        body["format"] = schema
    request = urllib.request.Request(
        f"{URL}/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            return json.load(response)["message"]["content"].strip()
    except urllib.error.HTTPError as error:
        detail = error.read().decode(errors="replace")
        if error.code >= 500:
            raise ModelError(detail)
        raise SystemExit(f"Ollama refused the request: {detail}\nIs the model there? Try: ollama pull {model}")
    except urllib.error.URLError as error:
        raise SystemExit(f"Cannot reach Ollama at {URL} ({error.reason}). Open the Ollama app and try again.")
