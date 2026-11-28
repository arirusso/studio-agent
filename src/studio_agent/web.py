"""A local web page for the agent: a thin layer over ask_agentic().

  1. browser  --POST /ask {question, model}-->  this server
  2. server   calls ask_agentic(), which makes all the OpenAI calls
  3. browser  <--JSON {answer, searches, cost}--  server

On load the page also asks GET /status, and shows a warning if the index is
missing or out of date.

The API key stays in this process; the browser only ever talks to localhost.

Run:  .venv/bin/python -m studio_agent.web      then open http://localhost:5001
"""
from pathlib import Path

from flask import Flask, jsonify, request, send_file

from studio_agent.ask_agentic import ask_agentic
from studio_agent.citation import location
from studio_agent.config import CHAT_MODELS, DEFAULT_CHAT_MODEL
from studio_agent.search import index_status, status_message

PAGE = Path(__file__).parent / "web" / "index.html"
PORT = 5001  # Flask's usual 5000 is taken by AirPlay Receiver on macOS

app = Flask(__name__)


# @app.get("/") is a decorator: it registers the function below as the handler
# for GET /, like get "/" do ... end in Sinatra.
@app.get("/")
def index():
    return send_file(PAGE)


@app.get("/models")
def models():
    return jsonify(models=CHAT_MODELS, default=DEFAULT_CHAT_MODEL)


@app.get("/status")
def status():
    """A warning about the index, or null: checked on every page load (instant)."""
    return jsonify(warning=status_message(index_status()))


@app.post("/ask")
def ask():
    body = request.get_json()
    question = (body.get("question") or "").strip()
    model = body.get("model") or DEFAULT_CHAT_MODEL
    if not question:
        return jsonify(error="Empty question."), 400
    if model not in CHAT_MODELS:
        return jsonify(error=f"Unknown model {model!r}."), 400
    if index_status() is None:
        return jsonify(error=status_message(None)), 400

    # log=print: the turn-by-turn progress still shows in the server's terminal.
    result = ask_agentic(question, model, log=print)

    # The page needs each result's label and score, not the full chunk text.
    for s in result["searches"]:
        s["results"] = [
            {"device": c["device"], "location": location(c), "score": round(c["score"], 3)}
            for c in s["results"]
        ]
    return jsonify(result)


if __name__ == "__main__":
    # 127.0.0.1: reachable from this machine only, not from the rest of the network.
    app.run(host="127.0.0.1", port=PORT)
