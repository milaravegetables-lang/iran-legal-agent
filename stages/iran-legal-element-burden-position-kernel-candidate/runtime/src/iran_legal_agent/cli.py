"""Local CLI and test harness for the advisory runtime."""
from __future__ import annotations

import argparse
import base64
import json
import sys
import uuid
from pathlib import Path
from typing import Any

from pydantic import ValidationError as PydanticValidationError

from .api import serve
from .errors import LegalAgentError
from .models import CaseCreateRequest, DocumentUpload, RunRequest
from .service import LegalAgentService


def _render(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="legal-agent", description="Local advisory Iran Legal Agent Runtime")
    parser.add_argument("--runtime-root", type=Path, default=None)
    parser.add_argument("--data-root", type=Path, default=None)
    sub = parser.add_subparsers(dest="command", required=True)

    core = sub.add_parser("core", help="Verify the immutable protected Legal Core")
    core.add_subparsers(dest="core_command", required=True).add_parser("verify")

    case = sub.add_parser("case", help="Create or inspect a case")
    case_sub = case.add_subparsers(dest="case_command", required=True)
    create = case_sub.add_parser("create")
    create.add_argument("--title", default=None)
    create.add_argument("--idempotency-key", default=None)
    show = case_sub.add_parser("show")
    show.add_argument("case_id")
    state = case_sub.add_parser("state")
    state.add_argument("case_id")

    document = sub.add_parser("document", help="Register immutable user-selected document bytes")
    document_sub = document.add_subparsers(dest="document_command", required=True)
    add = document_sub.add_parser("add")
    add.add_argument("case_id")
    add.add_argument("file", type=Path)
    add.add_argument("--idempotency-key", default=None)

    run = sub.add_parser("run", help="Execute one finite advisory run")
    run.add_argument("case_id")
    run.add_argument("task")
    run.add_argument("--workflow", action="append", default=[])
    run.add_argument("--as-of", default=None)
    run.add_argument("--request-id", default=None)

    for name in ("timeline", "questions", "drafts", "blockers"):
        command = sub.add_parser(name)
        command.add_argument("case_id")

    freshness = sub.add_parser("source-freshness", help="Inspect or record bounded local source-freshness observations; never fetches a network source")
    freshness_sub = freshness.add_subparsers(dest="freshness_command", required=True)
    freshness_status = freshness_sub.add_parser("status")
    freshness_status.add_argument("case_id")
    freshness_status.add_argument("--observed-at", default=None)
    freshness_register = freshness_sub.add_parser("register")
    freshness_register.add_argument("case_id")
    freshness_register.add_argument("snapshot_id")
    freshness_register.add_argument("document_key")
    freshness_register.add_argument("--tier", choices=("P0", "P1", "P2"), default="P0")
    freshness_register.add_argument("--observed-at", default=None)
    freshness_observe = freshness_sub.add_parser("observe")
    freshness_observe.add_argument("case_id")
    freshness_observe.add_argument("watch_id")
    freshness_observe.add_argument("candidate_snapshot_id")
    freshness_observe.add_argument("document_key")
    freshness_observe.add_argument("--observed-at", default=None)

    server = sub.add_parser("server", help="Start the local HTTP API")
    server.add_subparsers(dest="server_command", required=True).add_parser("start")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        service = LegalAgentService.from_env(args.runtime_root, args.data_root)
        if args.command == "core":
            _render(service.verify())
        elif args.command == "case" and args.case_command == "create":
            _render(service.create_case(CaseCreateRequest(title=args.title, metadata={}, provenance={"source": "local-cli"}, idempotency_key=args.idempotency_key)))
        elif args.command == "case" and args.case_command == "show":
            _render(service.get_case(args.case_id))
        elif args.command == "case" and args.case_command == "state":
            _render(service.get_state(args.case_id))
        elif args.command == "document":
            path = args.file.expanduser().resolve()
            if path.is_symlink() or not path.is_file():
                raise LegalAgentError("DOCUMENT_FILE_INVALID", "CLI file must be an existing regular non-symlink file")
            if path.stat().st_size > service.config.max_document_bytes:
                raise LegalAgentError("DOCUMENT_TOO_LARGE", "document exceeds the configured byte ceiling")
            upload = DocumentUpload(
                filename=path.name,
                content_base64=base64.b64encode(path.read_bytes()).decode("ascii"),
                provenance={"source": "local-cli-user-selected-file"},
                idempotency_key=args.idempotency_key,
            )
            _render(service.add_document(args.case_id, upload))
        elif args.command == "run":
            request = RunRequest(
                task=args.task,
                actor=service.local_actor(),
                request_id=args.request_id or "cli-run-" + uuid.uuid4().hex,
                requested_workflow_ids=args.workflow,
                as_of_date=args.as_of,
            )
            _render(service.run(args.case_id, request))
        elif args.command == "timeline":
            _render(service.get_timeline(args.case_id))
        elif args.command == "questions":
            _render(service.get_questions(args.case_id))
        elif args.command == "drafts":
            _render(service.get_drafts(args.case_id, include_stale=True))
        elif args.command == "blockers":
            _render(service.list_blockers(args.case_id))
        elif args.command == "source-freshness" and args.freshness_command == "status":
            _render(service.get_source_freshness(args.case_id, observed_at=args.observed_at))
        elif args.command == "source-freshness" and args.freshness_command == "register":
            _render(service.register_source_watch(args.case_id, args.snapshot_id, args.document_key, args.tier, observed_at=args.observed_at))
        elif args.command == "source-freshness" and args.freshness_command == "observe":
            _render(service.observe_source_snapshot(args.case_id, args.watch_id, args.candidate_snapshot_id, args.document_key, observed_at=args.observed_at))
        elif args.command == "server":
            serve(service)
        return 0
    except (LegalAgentError, PydanticValidationError) as exc:
        if isinstance(exc, LegalAgentError):
            error = exc.safe_dict()
        else:
            error = {"code": "REQUEST_VALIDATION_FAILED", "message": "input did not satisfy the strict schema", "retryable": False}
        print(json.dumps({"error": error}, ensure_ascii=False), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    except Exception:
        print(json.dumps({"error": {"code": "CLI_FAILED_CLOSED", "message": "command failed closed"}}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
