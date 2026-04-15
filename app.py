import json
import logging
import os
from datetime import datetime, timezone

import requests
from flask import Flask, Response, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest

PRIMARY_URL = "https://jsonplaceholder.typicode.com/todos"
FALLBACK_URL = "https://dummyjson.com/todos"
REQUEST_TIMEOUT_SECONDS = 4

app = Flask(__name__)

fallback_counter = Counter(
    "fallback_triggered_total",
    "Total number of times fallback backend was used",
)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
        }
        if hasattr(record, "extra"):
            payload.update(record.extra)
        return json.dumps(payload, ensure_ascii=True)


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root_logger = logging.getLogger()
    root_logger.handlers = [handler]
    root_logger.setLevel(logging.INFO)


configure_logging()
logger = logging.getLogger("fallback-service")


def _normalize_todos(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        if isinstance(data.get("todos"), list):
            return data["todos"]
    return []


def fetch_todos(force_fallback: bool = False):
    if force_fallback:
        fallback_counter.inc()
        logger.warning(
            "Fallback activated (forced)",
            extra={
                "extra": {
                    "event": "fallback_triggered",
                    "reason": "forced_by_query_param",
                    "primary_url": PRIMARY_URL,
                    "fallback_url": FALLBACK_URL,
                }
            },
        )
        fallback_response = requests.get(FALLBACK_URL, timeout=REQUEST_TIMEOUT_SECONDS)
        fallback_response.raise_for_status()
        return _normalize_todos(fallback_response.json()), "fallback"

    try:
        primary_response = requests.get(PRIMARY_URL, timeout=REQUEST_TIMEOUT_SECONDS)
        primary_response.raise_for_status()
        return _normalize_todos(primary_response.json()), "primary"
    except requests.RequestException as primary_error:
        fallback_counter.inc()
        logger.warning(
            "Fallback activated",
            extra={
                "extra": {
                    "event": "fallback_triggered",
                    "primary_url": PRIMARY_URL,
                    "fallback_url": FALLBACK_URL,
                    "error": str(primary_error),
                }
            },
        )
        fallback_response = requests.get(FALLBACK_URL, timeout=REQUEST_TIMEOUT_SECONDS)
        fallback_response.raise_for_status()
        return _normalize_todos(fallback_response.json()), "fallback"


@app.get("/todos")
def get_todos():
    try:
        force_fallback = request.args.get("force_fallback") == "1"
        todos, source = fetch_todos(force_fallback=force_fallback)
        return jsonify({"source": source, "count": len(todos), "todos": todos[:20]})
    except requests.RequestException as error:
        logger.error(
            "Both backends failed",
            extra={"extra": {"event": "all_backends_failed", "error": str(error)}},
        )
        return jsonify({"error": "Unable to fetch todos from both backends"}), 502


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    app.run(host="0.0.0.0", port=port)
