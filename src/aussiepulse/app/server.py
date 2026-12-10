"""Show two facts in a browser: the latest price change, and the last daily run.

The page is ordinary HTML. This file asks PostgreSQL for the facts,
turns them into HTML, and hands that text to the browser.
"""

from __future__ import annotations

import html
import os
from datetime import timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import psycopg

from aussiepulse.app.answer import answer_question
from aussiepulse.warehouse.build_gold import latest_comparison
from aussiepulse.warehouse.forecast import latest_forecast_error
from aussiepulse.warehouse.guess import latest_guess
from aussiepulse.warehouse.load_bronze import ROOT, read_dotenv

# 8741 is often inside a port block Docker reserves on Windows, so the browser
# connects and then gets nothing. 18741 stays clear of those blocks.
PORT = int(os.environ.get("AUSSIEPULSE_PORT", "18741"))


def latest_run(database_url: str) -> dict | None:
    """Read the newest diary row. Return None when the diary table is missing."""

    query = """
        SELECT run_id, status, error_message, started_at, months_stored, comparisons, sha256
        FROM pipeline.run
        ORDER BY run_id DESC
        LIMIT 1
    """
    try:
        with psycopg.connect(database_url) as connection:
            record = connection.execute(query).fetchone()
    except psycopg.Error:
        return None
    if record is None:
        return None
    return {
        "run_id": record[0],
        "status": record[1],
        "error_message": record[2],
        "started_at": record[3],
        "months_stored": record[4],
        "comparisons": record[5],
        "sha256": record[6],
    }


def render_page(database_url: str, question: str = "") -> str:
    """Build the HTML for the one page."""

    run = latest_run(database_url)
    sha256 = run.get("sha256") if run and run.get("status") == "success" else None
    try:
        change = latest_comparison(database_url, sha256)
    except psycopg.Error:
        change = None

    try:
        guess = latest_guess(database_url, sha256)
    except psycopg.Error:
        guess = None
    if guess is None:
        guess_html = "<p>No guess is stored yet. A guess needs one year-ago comparison.</p>"
    else:
        guess_html = (
            "<p>This is a <strong>{label}</strong>. "
            "Starting from <strong>{base}</strong> in {based_on}, "
            "adding the last year-ago change of {points} points "
            "gives <strong>{guess_value}</strong> for {guess_month}. "
            "The ABS did not publish that number.</p>"
        ).format(
            label=html.escape(guess.label),
            base=html.escape(str(guess.based_on_index_value)),
            based_on=html.escape(guess.based_on_time_period),
            points=html.escape(str(guess.index_change)),
            guess_value=html.escape(str(guess.guess_value)),
            guess_month=html.escape(guess.guess_time_period),
        )

    try:
        error = latest_forecast_error(database_url, sha256)
    except psycopg.Error:
        error = None
    if error is None:
        error_html = (
            "<p>No forecast error is stored yet. "
            "That appears after a later file contains the guessed month.</p>"
        )
    else:
        error_html = (
            "<p>This is a <strong>{label}</strong>. "
            "For {period} the real index was <strong>{actual}</strong> "
            "and the earlier guess was {guess_value}. "
            "The difference is <strong>{error_value}</strong> (real minus guess).</p>"
        ).format(
            label=html.escape(error.label),
            period=html.escape(error.guess_time_period),
            actual=html.escape(str(error.actual_index_value)),
            guess_value=html.escape(str(error.guess_value)),
            error_value=html.escape(str(error.error_value)),
        )

    if change is None:
        change_html = "<p>No year-ago comparison is stored yet. Run the daily pipeline first.</p>"
    else:
        change_html = (
            "<p>In <strong>{period}</strong> the index was <strong>{value}</strong>. "
            "In {previous} it was {previous_value}. "
            "That is a change of <strong>{points}</strong> points, "
            "or <strong>{percent}%</strong>.</p>"
        ).format(
            period=html.escape(change.time_period),
            value=html.escape(str(change.index_value)),
            previous=html.escape(change.previous_time_period or ""),
            previous_value=html.escape(str(change.previous_index_value)),
            points=html.escape(str(change.index_change)),
            percent=html.escape(str(change.percent_change)),
        )

    if run is None:
        run_html = "<p>No daily run has been recorded yet.</p>"
    else:
        started = run["started_at"]
        when = started.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if started else ""
        detail = ""
        if run["status"] == "failed" and run["error_message"]:
            detail = f"<p>Error: {html.escape(run['error_message'])}</p>"
        elif run["status"] == "success":
            detail = (
                f"<p>Months stored: {html.escape(str(run['months_stored']))}. "
                f"Comparisons: {html.escape(str(run['comparisons']))}.</p>"
            )
        run_html = (
            f"<p>Run {html.escape(str(run['run_id']))} at {html.escape(when)} "
            f"finished as <strong>{html.escape(run['status'])}</strong>.</p>{detail}"
        )

    question_html = ""
    if question.strip():
        reply = answer_question(database_url, question, sha256)
        question_html = f"<p>{html.escape(reply)}</p>"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>AussiePulse</title>
  <style>
    body {{ font-family: Georgia, serif; margin: 2rem auto; max-width: 40rem; line-height: 1.5; color: #1c1917; }}
    h1 {{ font-size: 1.8rem; }}
    section {{ margin-top: 1.5rem; }}
  </style>
</head>
<body>
  <h1>AussiePulse</h1>
  <p>Australian consumer prices, from the ABS file stored in this project.</p>
  <section>
    <h2>Latest change from a year earlier</h2>
    {change_html}
  </section>
  <section>
    <h2>Guess for the next month</h2>
    {guess_html}
  </section>
  <section>
    <h2>Forecast error</h2>
    {error_html}
  </section>
  <section>
    <h2>Last daily run</h2>
    {run_html}
  </section>
  <section>
    <h2>Ask about a stored month</h2>
    <form method="get" action="/">
      <input name="q" value="{html.escape(question)}" size="48" placeholder="What changed in December 2025?">
      <button type="submit">Ask</button>
    </form>
    {question_html}
  </section>
</body>
</html>
"""


def main() -> None:
    read_dotenv(ROOT / ".env")
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("Set DATABASE_URL. Copy .env.example to .env and start the database.")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            try:
                parsed = urlparse(self.path)
                if parsed.path != "/":
                    self.send_error(404)
                    return
                question = parse_qs(parsed.query).get("q", [""])[0]
                body = render_page(database_url, question).encode("utf-8")
                status = 200
                content_type = "text/html; charset=utf-8"
            except Exception as error:
                body = f"The page failed: {error}".encode("utf-8")
                status = 500
                content_type = "text/plain; charset=utf-8"
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt: str, *args) -> None:
            print(f"{self.address_string()} {fmt % args}")

    # 0.0.0.0 lets a browser reach the page through the machine address, not only 127.0.0.1.
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Open http://127.0.0.1:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
