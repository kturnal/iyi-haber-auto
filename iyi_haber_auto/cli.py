from __future__ import annotations

import argparse
import json
import sys

from .config import get_settings
from .db import Repository, connect, init_db
from .drafts import generate_draft
from .models import ReviewStatus
from .pipeline import rescore_candidates, run_daily_scan
from .web import serve


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="iyi-haber", description="Iyi Haber Auto MVP")
    parser.add_argument("--env", default=".env", help="Path to env file")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init-db", help="Initialize or migrate the SQLite database")

    scan_parser = subparsers.add_parser("scan", help="Scan configured sources and score candidates")
    scan_parser.add_argument("--limit-per-source", type=int, default=None)
    scan_parser.add_argument("--top", type=int, default=None)

    rescore_parser = subparsers.add_parser("rescore", help="Recompute scores for stored non-duplicate articles")
    rescore_parser.add_argument("--top", type=int, default=None)
    rescore_parser.add_argument("--limit", type=int, default=None)

    serve_parser = subparsers.add_parser("serve", help="Run the local admin dashboard")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8000)

    subparsers.add_parser("metrics", help="Print daily operating metrics")

    draft_parser = subparsers.add_parser("draft", help="Generate an Instagram draft for a candidate")
    draft_parser.add_argument("--candidate-id", type=int, required=True)
    draft_parser.add_argument("--framing-note", default="")

    args = parser.parse_args(argv)
    settings = get_settings(args.env)

    if args.command == "init-db":
        with connect(settings.database_path) as conn:
            init_db(conn)
        print(f"Initialized database at {settings.database_path}")
        return 0

    if args.command == "scan":
        metrics = run_daily_scan(settings, limit_per_source=args.limit_per_source, top_n=args.top)
        print(json.dumps(metrics, ensure_ascii=False, indent=2))
        return 0

    if args.command == "rescore":
        metrics = rescore_candidates(settings, top_n=args.top, limit=args.limit)
        print(json.dumps(metrics, ensure_ascii=False, indent=2))
        return 0

    if args.command == "serve":
        serve(settings, host=args.host, port=args.port)
        return 0

    if args.command == "metrics":
        with connect(settings.database_path) as conn:
            init_db(conn)
            metrics = Repository(conn).latest_metrics()
        print(json.dumps(metrics, ensure_ascii=False, indent=2))
        return 0

    if args.command == "draft":
        with connect(settings.database_path) as conn:
            init_db(conn)
            repo = Repository(conn)
            candidate = repo.get_candidate(args.candidate_id)
            if not candidate:
                print(f"Candidate {args.candidate_id} not found", file=sys.stderr)
                return 2
            if candidate["review_status"] != ReviewStatus.APPROVED.value:
                print("Candidate must be approved before draft generation", file=sys.stderr)
                return 3
            draft = generate_draft(dict(candidate), framing_note=args.framing_note)
            draft_id = repo.insert_draft(args.candidate_id, draft)
        print(json.dumps({"draft_id": draft_id, "candidate_id": args.candidate_id}, indent=2))
        return 0

    parser.print_help()
    return 2
