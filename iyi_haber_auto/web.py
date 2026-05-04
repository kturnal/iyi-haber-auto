from __future__ import annotations

import html
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from .config import Settings
from .db import Repository, connect, init_db, loads_json
from .drafts import generate_draft
from .models import ReviewStatus
from .pipeline import run_daily_scan
from .text import compact_excerpt


def serve(settings: Settings, host: str = "127.0.0.1", port: int = 8000) -> None:
    handler = make_handler(settings)
    server = ThreadingHTTPServer((host, port), handler)
    print(f"Iyi Haber Auto admin dashboard running at http://{host}:{port}")
    server.serve_forever()


def make_handler(settings: Settings) -> type[BaseHTTPRequestHandler]:
    class IyiHaberHandler(BaseHTTPRequestHandler):
        server_version = "IyiHaberAuto/0.1"

        def do_GET(self) -> None:  # noqa: N802 - stdlib handler naming
            if not self._authorized():
                self._send_json({"error": "unauthorized"}, HTTPStatus.UNAUTHORIZED)
                return
            parsed = urlparse(self.path)
            if parsed.path == "/":
                self._send_html(render_dashboard(settings))
            elif parsed.path == "/drafts":
                self._send_html(render_drafts(settings))
            elif parsed.path == "/api/candidates":
                self._send_json(api_candidates(settings))
            elif parsed.path == "/api/metrics/daily":
                self._send_json(api_metrics(settings))
            else:
                self._send_json({"error": "not_found"}, HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:  # noqa: N802 - stdlib handler naming
            if not self._authorized():
                self._send_json({"error": "unauthorized"}, HTTPStatus.UNAUTHORIZED)
                return
            parsed = urlparse(self.path)
            if parsed.path == "/api/scan":
                metrics = run_daily_scan(settings)
                if "text/html" in self.headers.get("Accept", ""):
                    self.send_response(HTTPStatus.SEE_OTHER)
                    self.send_header("Location", "/")
                    self.end_headers()
                else:
                    self._send_json(metrics)
                return

            parts = [part for part in parsed.path.split("/") if part]
            if len(parts) == 4 and parts[:2] == ["api", "candidates"] and parts[3] == "review":
                self._review_candidate(int(parts[2]))
                return
            if len(parts) == 4 and parts[:2] == ["api", "candidates"] and parts[3] == "draft":
                self._draft_candidate(int(parts[2]))
                return
            self._send_json({"error": "not_found"}, HTTPStatus.NOT_FOUND)

        def log_message(self, fmt: str, *args: Any) -> None:
            print(f"{self.address_string()} - {fmt % args}")

        def _authorized(self) -> bool:
            if not settings.admin_token:
                return True
            parsed = urlparse(self.path)
            query = parse_qs(parsed.query)
            token = query.get("token", [""])[0]
            auth_header = self.headers.get("Authorization", "")
            bearer = auth_header.removeprefix("Bearer ").strip()
            return token == settings.admin_token or bearer == settings.admin_token

        def _read_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or 0)
            raw = self.rfile.read(length).decode("utf-8") if length else ""
            content_type = self.headers.get("Content-Type", "")
            if "application/json" in content_type and raw:
                return json.loads(raw)
            parsed = parse_qs(raw)
            return {key: values[-1] if values else "" for key, values in parsed.items()}

        def _review_candidate(self, candidate_id: int) -> None:
            body = self._read_body()
            action = str(body.get("action", "needs_edit"))
            note = str(body.get("note", ""))
            rejection_reason = str(body.get("rejection_reason", ""))
            status = {
                "approve": ReviewStatus.APPROVED,
                "approved": ReviewStatus.APPROVED,
                "reject": ReviewStatus.REJECTED,
                "rejected": ReviewStatus.REJECTED,
                "needs_edit": ReviewStatus.NEEDS_EDIT,
                "edit": ReviewStatus.NEEDS_EDIT,
            }.get(action, ReviewStatus.NEEDS_EDIT)
            with connect(settings.database_path) as conn:
                init_db(conn)
                repo = Repository(conn)
                if not repo.get_candidate(candidate_id):
                    self._send_json({"error": "candidate_not_found"}, HTTPStatus.NOT_FOUND)
                    return
                repo.record_review(candidate_id, status, note=note, rejection_reason=rejection_reason)
            if "text/html" in self.headers.get("Accept", ""):
                self.send_response(HTTPStatus.SEE_OTHER)
                self.send_header("Location", "/")
                self.end_headers()
            else:
                self._send_json({"candidate_id": candidate_id, "review_status": status.value})

        def _draft_candidate(self, candidate_id: int) -> None:
            body = self._read_body()
            framing_note = str(body.get("framing_note", ""))
            with connect(settings.database_path) as conn:
                init_db(conn)
                repo = Repository(conn)
                candidate = repo.get_candidate(candidate_id)
                if not candidate:
                    self._send_json({"error": "candidate_not_found"}, HTTPStatus.NOT_FOUND)
                    return
                if candidate["review_status"] != ReviewStatus.APPROVED.value:
                    self._send_json(
                        {"error": "candidate_not_approved", "message": "Approve the candidate before generating a draft."},
                        HTTPStatus.CONFLICT,
                    )
                    return
                try:
                    draft = generate_draft(dict(candidate), framing_note=framing_note)
                    draft_id = repo.insert_draft(candidate_id, draft)
                except Exception as exc:  # noqa: BLE001 - visible operator failure
                    repo.record_generation_failure(candidate_id, "draft_generation", f"{type(exc).__name__}: {exc}")
                    self._send_json({"error": "draft_generation_failed", "message": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)
                    return
            if "text/html" in self.headers.get("Accept", ""):
                self.send_response(HTTPStatus.SEE_OTHER)
                self.send_header("Location", "/drafts")
                self.end_headers()
            else:
                self._send_json({"candidate_id": candidate_id, "draft_id": draft_id})

        def _send_json(self, payload: dict[str, Any] | list[Any], status: HTTPStatus = HTTPStatus.OK) -> None:
            encoded = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def _send_html(self, payload: str, status: HTTPStatus = HTTPStatus.OK) -> None:
            encoded = payload.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

    return IyiHaberHandler


def api_candidates(settings: Settings) -> dict[str, Any]:
    with connect(settings.database_path) as conn:
        init_db(conn)
        repo = Repository(conn)
        rows = repo.list_candidates(
            statuses=[ReviewStatus.PENDING.value, ReviewStatus.NEEDS_EDIT.value, ReviewStatus.APPROVED.value],
            limit=100,
        )
        return {"candidates": [_candidate_payload(row) for row in rows]}


def api_metrics(settings: Settings) -> dict[str, Any]:
    with connect(settings.database_path) as conn:
        init_db(conn)
        return Repository(conn).latest_metrics()


def render_dashboard(settings: Settings) -> str:
    with connect(settings.database_path) as conn:
        init_db(conn)
        repo = Repository(conn)
        candidates = repo.list_candidates(
            statuses=[ReviewStatus.PENDING.value, ReviewStatus.NEEDS_EDIT.value, ReviewStatus.APPROVED.value],
            limit=100,
        )
        metrics = repo.latest_metrics()
    cards = "\n".join(render_candidate_card(row) for row in candidates)
    if not cards:
        cards = "<p class='empty'>No reviewable candidates yet. Run a scan to populate the queue.</p>"
    return layout(
        "Review Queue",
        f"""
        <section class="toolbar">
          <form method="post" action="/api/scan" accept-charset="utf-8">
            <button type="submit">Run daily scan</button>
          </form>
          <a class="button secondary" href="/drafts">Drafts</a>
          <span class="metric">24h articles: {metrics['articles_ingested_24h']}</span>
          <span class="metric">24h candidates: {metrics['candidates_24h']}</span>
          <span class="metric">24h drafts: {metrics['drafts_24h']}</span>
        </section>
        <main class="queue">{cards}</main>
        """,
    )


def render_candidate_card(row: Any) -> str:
    breakdown = loads_json(row["score_breakdown_json"], {})
    body = compact_excerpt(row["body"] or row["summary"], 420)
    score_parts = " ".join(
        f"<span>{html.escape(key.replace('_score', ''))}: {float(value):.2f}</span>"
        for key, value in breakdown.items()
    )
    rank = row["rank_position"] or "-"
    return f"""
    <article class="candidate">
      <header>
        <div>
          <span class="rank">#{rank}</span>
          <span class="source">{html.escape(row['source_name'])} / {html.escape(row['country'])}</span>
        </div>
        <strong class="score">{float(row['final_score']):.1f}</strong>
      </header>
      <h2>{html.escape(row['title'])}</h2>
      <p>{html.escape(body)}</p>
      <p class="rationale">{html.escape(row['ai_rationale'])}</p>
      <div class="breakdown">{score_parts}</div>
      <a href="{html.escape(row['original_url'])}" target="_blank" rel="noreferrer">Open source</a>
      <form class="review" method="post" action="/api/candidates/{int(row['id'])}/review" accept-charset="utf-8">
        <textarea name="note" placeholder="Admin note or framing edit">{html.escape(row['review_note'] or '')}</textarea>
        <input name="rejection_reason" placeholder="Rejection reason if rejecting">
        <button name="action" value="approve">Approve</button>
        <button name="action" value="needs_edit" class="secondary">Needs edit</button>
        <button name="action" value="reject" class="danger">Reject</button>
      </form>
      {render_draft_form(row)}
    </article>
    """


def render_draft_form(row: Any) -> str:
    if row["review_status"] != ReviewStatus.APPROVED.value:
        return "<p class='source'>Approve this candidate before generating an Instagram draft.</p>"
    return f"""
    <form method="post" action="/api/candidates/{int(row['id'])}/draft" accept-charset="utf-8">
      <input name="framing_note" placeholder="Optional framing note for draft">
      <button type="submit">Generate draft</button>
    </form>
    """


def render_drafts(settings: Settings) -> str:
    with connect(settings.database_path) as conn:
        init_db(conn)
        drafts = Repository(conn).list_drafts()
    draft_cards = "\n".join(render_draft_card(row) for row in drafts)
    if not draft_cards:
        draft_cards = "<p class='empty'>No drafts have been generated yet.</p>"
    return layout(
        "Drafts",
        f"""
        <section class="toolbar">
          <a class="button secondary" href="/">Review queue</a>
        </section>
        <main class="queue">{draft_cards}</main>
        """,
    )


def render_draft_card(row: Any) -> str:
    hashtags = " ".join(loads_json(row["hashtags_json"], []))
    quality = loads_json(row["quality_checks_json"], {})
    checks = " ".join(f"<span>{html.escape(key)}: {bool(value)}</span>" for key, value in quality.items())
    return f"""
    <article class="candidate">
      <header>
        <div>
          <span class="rank">v{int(row['version'])}</span>
          <span class="source">{html.escape(row['source_name'])}</span>
        </div>
      </header>
      <h2>{html.escape(row['hook'])}</h2>
      <textarea class="draft-text" readonly>{html.escape(row['editable_text'])}</textarea>
      <p><strong>Hashtags:</strong> {html.escape(hashtags)}</p>
      <p><strong>Visual brief:</strong> {html.escape(row['visual_brief'])}</p>
      <div class="breakdown">{checks}</div>
      <a href="{html.escape(row['original_url'])}" target="_blank" rel="noreferrer">Open source</a>
    </article>
    """


def _candidate_payload(row: Any) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "rank_position": row["rank_position"],
        "review_status": row["review_status"],
        "final_score": row["final_score"],
        "score_breakdown": loads_json(row["score_breakdown_json"], {}),
        "rationale": row["ai_rationale"],
        "title": row["title"],
        "summary": row["summary"],
        "source_name": row["source_name"],
        "country": row["country"],
        "language": row["language"],
        "category": row["category"],
        "url": row["original_url"],
        "published_at": row["published_at"],
    }


def layout(title: str, body: str) -> str:
    return f"""
    <!doctype html>
    <html lang="en">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>{html.escape(title)} - Iyi Haber Auto</title>
      <style>
        :root {{
          --bg: #f7f7f4;
          --ink: #1e2422;
          --muted: #5e6863;
          --line: #d8ddd6;
          --accent: #28735f;
          --danger: #a23434;
          --panel: #ffffff;
        }}
        * {{ box-sizing: border-box; }}
        body {{
          margin: 0;
          font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
          background: var(--bg);
          color: var(--ink);
          line-height: 1.5;
        }}
        .page-header {{
          padding: 24px clamp(16px, 4vw, 40px);
          border-bottom: 1px solid var(--line);
          background: var(--panel);
        }}
        h1 {{ margin: 0; font-size: 24px; }}
        .toolbar {{
          display: flex;
          gap: 12px;
          align-items: center;
          flex-wrap: wrap;
          padding: 16px clamp(16px, 4vw, 40px);
          border-bottom: 1px solid var(--line);
        }}
        .queue {{
          display: grid;
          gap: 16px;
          padding: 20px clamp(16px, 4vw, 40px) 48px;
          max-width: 1120px;
        }}
        .candidate {{
          background: var(--panel);
          border: 1px solid var(--line);
          border-radius: 8px;
          padding: 18px;
        }}
        .candidate header, .breakdown, .review {{
          display: flex;
          gap: 10px;
          flex-wrap: wrap;
          align-items: center;
        }}
        .candidate header {{ justify-content: space-between; }}
        .candidate h2 {{ margin: 10px 0; font-size: 20px; line-height: 1.25; }}
        .rank, .metric, .breakdown span {{
          display: inline-flex;
          border: 1px solid var(--line);
          border-radius: 999px;
          padding: 3px 9px;
          color: var(--muted);
          font-size: 13px;
          background: #fbfbf8;
        }}
        .source, .rationale {{ color: var(--muted); }}
        .score {{ color: var(--accent); font-size: 24px; }}
        button, .button {{
          appearance: none;
          border: 1px solid var(--accent);
          border-radius: 6px;
          background: var(--accent);
          color: white;
          padding: 8px 12px;
          font: inherit;
          cursor: pointer;
          text-decoration: none;
        }}
        button.secondary, .button.secondary {{
          color: var(--accent);
          background: transparent;
        }}
        button.danger {{
          border-color: var(--danger);
          background: var(--danger);
        }}
        input, textarea {{
          width: min(100%, 360px);
          min-height: 38px;
          border: 1px solid var(--line);
          border-radius: 6px;
          padding: 8px 10px;
          font: inherit;
        }}
        textarea {{ min-height: 76px; }}
        .draft-text {{
          width: 100%;
          min-height: 280px;
          font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
        }}
        .empty {{ padding: 24px; color: var(--muted); }}
        a {{ color: var(--accent); }}
      </style>
    </head>
    <body>
      <header class="page-header">
        <h1>{html.escape(title)}</h1>
      </header>
      {body}
    </body>
    </html>
    """
