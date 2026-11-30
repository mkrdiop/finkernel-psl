"""Version-isolated PSL 1.1 source compiler.

IP-01 performs strict parsing, schema validation and typed immutable AST
construction only. FIR emission and runtime execution belong to IP-02/IP-03.
The PSL 1.0 compiler remains untouched.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional, Tuple

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from finkernel.core.errors import PSLSyntaxError
from finkernel.psl.parser.yaml_parser import parse_yaml_strict
from .ast import PSL11DocumentAST, build_ast

PSL11_COMPILER_VERSION = "1.1.0"
PSL11_SCHEMA_VERSION = "1.1"
_SCHEMA_PATH = (
    Path(__file__).resolve().parents[4]
    / "schemas" / "psl" / "v1_1" / "psl.schema.json"
)


@dataclass(frozen=True)
class PSL11Diagnostic:
    code: str
    message: str
    path: str = ""


@dataclass(frozen=True)
class PSL11CompilationResult:
    success: bool
    document: Optional[PSL11DocumentAST]
    diagnostics: Tuple[PSL11Diagnostic, ...]


class PSL11Compiler:
    """Strict YAML parser + PSL 1.1 schema validator + typed AST builder."""

    COMPILER_VERSION = PSL11_COMPILER_VERSION

    def __init__(self, schema_path: Optional[Path] = None) -> None:
        self._schema_path = schema_path or _SCHEMA_PATH
        self._validator = self._load_validator(self._schema_path)

    @staticmethod
    def _load_validator(path: Path) -> Draft202012Validator:
        try:
            schema = json.loads(path.read_text(encoding="utf-8"))
            Draft202012Validator.check_schema(schema)
            return Draft202012Validator(schema)
        except (OSError, json.JSONDecodeError, SchemaError) as exc:
            raise RuntimeError(f"PSL 1.1 schema cannot be loaded: {exc}") from exc

    def compile(self, source: str) -> PSL11CompilationResult:
        try:
            parsed = parse_yaml_strict(source)
        except PSLSyntaxError as exc:
            return PSL11CompilationResult(
                False, None,
                (PSL11Diagnostic("PSL11-E-SYNTAX-001", str(exc)),),
            )

        document = parsed.data
        if not isinstance(document, dict) or document.get("psl_version") != PSL11_SCHEMA_VERSION:
            return PSL11CompilationResult(
                False, None,
                (PSL11Diagnostic(
                    "PSL11-E-VERSION-001",
                    "PSL 1.1 compiler accepts only psl_version: '1.1'; "
                    "PSL 1.0 documents must use the PSL 1.0 compiler.",
                    "psl_version",
                ),),
            )

        errors = sorted(
            self._validator.iter_errors(document),
            key=lambda error: (
                tuple(str(part) for part in error.absolute_path), error.message
            ),
        )
        if errors:
            diagnostics = tuple(
                PSL11Diagnostic(
                    self._diagnostic_code(error),
                    error.message,
                    ".".join(str(part) for part in error.absolute_path),
                )
                for error in errors
            )
            return PSL11CompilationResult(False, None, diagnostics)

        # Schema-valid input is now materialized as a recursively immutable,
        # version-specific AST. It is not normalized to PSL 1.0 or emitted as FIR.
        return PSL11CompilationResult(True, build_ast(document), ())

    @staticmethod
    def _diagnostic_code(error: Any) -> str:
        path = tuple(str(part) for part in error.absolute_path)
        if "coupon_memory_disposition" in path or "maturity_redemption" in path:
            return "PSL11-E-MATURITY-001"
        if "settlement_precision" in path:
            return "PSL11-E-PRECISION-001"
        if "rounding_mode" in path:
            return "PSL11-E-ROUNDING-001"
        if "settlement_currency" in path:
            return "PSL11-E-CURRENCY-001"
        if path and path[0] == "psl_version":
            return "PSL11-E-VERSION-001"
        return "PSL11-E-TERMS-001"
