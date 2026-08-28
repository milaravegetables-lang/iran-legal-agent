"""Dependency-free local HTTP API; not a production deployment claim."""
from __future__ import annotations

import hmac
import json
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from pydantic import ValidationError as PydanticValidationError

from .errors import LegalAgentError
from .models import ActorContext, AuthorizationClass, CaseCreateRequest, DocumentUpload, RunRequest
from .service import LegalAgentService
from .version import RUNTIME_VERSION


MAX_HTTP_BODY = 17_000_000


def build_handler(service: LegalAgentService):  # type: ignore[no-untyped-def]
    class LegalAgentHTTPHandler(BaseHTTPRequestHandler):
        server_version = f"IranLegalAgentRuntime/{RUNTIME_VERSION}"

        def log_message(self, format: str, *args: Any) -> None:
            # Avoid raw paths/query/legal content in default logs.
            return

        def _send(self, status: int, payload: dict[str, Any] | list[Any]) -> None:
            data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def _authorized(self) -> bool:
            token = service.config.api_token
            if not token:
                return True
            supplied = self.headers.get("Authorization", "")
            expected = "Bearer " + token
            return hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8"))

        def _actor(self, role: AuthorizationClass) -> ActorContext:
            actor_id = self.headers.get("X-Actor-Id", "local-api-operator")[:128]
            # Caller-supplied headers never select authorization.  Each route has
            # one code-owned least-privilege role; production identity/ACL remains
            # a separate deployment requirement.
            return ActorContext(actor_id=actor_id, authorization_class=role)

        def _json_body(self) -> dict[str, Any]:
            raw_length = self.headers.get("Content-Length")
            if raw_length is None:
                raise LegalAgentError("HTTP_LENGTH_REQUIRED", "Content-Length is required")
            try:
                length = int(raw_length)
            except ValueError as exc:
                raise LegalAgentError("HTTP_LENGTH_INVALID", "Content-Length is invalid") from exc
            if not 0 <= length <= MAX_HTTP_BODY:
                raise LegalAgentError("HTTP_BODY_TOO_LARGE", "request body exceeds the configured ceiling")
            try:
                value = json.loads(self.rfile.read(length).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise LegalAgentError("HTTP_JSON_INVALID", "request body must be a UTF-8 JSON object") from exc
            if not isinstance(value, dict):
                raise LegalAgentError("HTTP_JSON_INVALID", "request body must be a JSON object")
            return value

        def _guard(self) -> bool:
            if not self._authorized():
                self._send(HTTPStatus.UNAUTHORIZED, {"error": {"code": "API_UNAUTHORIZED", "message": "authentication failed"}})
                return False
            return True

        def do_POST(self) -> None:  # noqa: N802
            if not self._guard():
                return
            try:
                body = self._json_body()
                if self.path == "/cases":
                    result = service.create_case(CaseCreateRequest.model_validate(body), self._actor(AuthorizationClass.CASE_EDITOR))
                    self._send(HTTPStatus.CREATED, result)
                    return
                match = re.fullmatch(r"/cases/(case_[A-Za-z0-9]+)/documents", self.path)
                if match:
                    result = service.add_document(match.group(1), DocumentUpload.model_validate(body), self._actor(AuthorizationClass.CASE_EDITOR))
                    self._send(HTTPStatus.CREATED, result)
                    return
                match = re.fullmatch(r"/cases/(case_[A-Za-z0-9]+)/runs", self.path)
                if match:
                    request = RunRequest(
                        task=body.get("task"),
                        actor=self._actor(AuthorizationClass.LEGAL_OPERATOR),
                        request_id=body.get("request_id"),
                        requested_workflow_ids=body.get("requested_workflow_ids", []),
                        as_of_date=body.get("as_of_date"),
                    )
                    result = service.run(match.group(1), request)
                    self._send(HTTPStatus.CREATED, result)
                    return
                self._send(HTTPStatus.NOT_FOUND, {"error": {"code": "ROUTE_NOT_FOUND", "message": "route not found"}})
            except (LegalAgentError, PydanticValidationError) as exc:
                if isinstance(exc, LegalAgentError):
                    error = exc.safe_dict()
                else:
                    error = {"code": "REQUEST_VALIDATION_FAILED", "message": "request did not satisfy the strict schema", "retryable": False}
                self._send(HTTPStatus.BAD_REQUEST, {"error": error})
            except Exception:
                self._send(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": {"code": "API_FAILED_CLOSED", "message": "request failed closed"}})

        def do_GET(self) -> None:  # noqa: N802
            if not self._guard():
                return
            try:
                if self.path == "/health":
                    verification = service.verify()
                    self._send(HTTPStatus.OK, {"status": "ok", "runtime_version": verification["runtime_version"], "core_status": verification["legal_core"]["COMPATIBILITY_STATUS"]})
                    return
                match = re.fullmatch(r"/runs/(run_[A-Za-z0-9]+)", self.path)
                if match:
                    case_id = self.headers.get("X-Case-Id", "")
                    if not re.fullmatch(r"case_[A-Za-z0-9]+", case_id):
                        raise LegalAgentError("CASE_SCOPE_REQUIRED", "X-Case-Id is required for run retrieval")
                    self._send(HTTPStatus.OK, service.get_run(case_id, match.group(1)))
                    return
                match = re.fullmatch(r"/cases/(case_[A-Za-z0-9]+)(?:/(state|timeline|questions|drafts))?", self.path)
                if match:
                    case_id, suffix = match.group(1), match.group(2)
                    if suffix is None:
                        payload: Any = service.get_case(case_id)
                    elif suffix == "state":
                        payload = service.get_state(case_id)
                    elif suffix == "timeline":
                        payload = service.get_timeline(case_id)
                    elif suffix == "questions":
                        payload = service.get_questions(case_id)
                    else:
                        payload = service.get_drafts(case_id)
                    self._send(HTTPStatus.OK, payload)
                    return
                self._send(HTTPStatus.NOT_FOUND, {"error": {"code": "ROUTE_NOT_FOUND", "message": "route not found"}})
            except LegalAgentError as exc:
                self._send(HTTPStatus.NOT_FOUND, {"error": exc.safe_dict()})
            except Exception:
                self._send(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": {"code": "API_FAILED_CLOSED", "message": "request failed closed"}})

    return LegalAgentHTTPHandler


def serve(service: LegalAgentService) -> None:
    server = ThreadingHTTPServer((service.config.api_host, service.config.api_port), build_handler(service))
    try:
        server.serve_forever(poll_interval=0.25)
    finally:
        server.server_close()
