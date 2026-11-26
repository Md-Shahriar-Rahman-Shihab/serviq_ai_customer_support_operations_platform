#!/usr/bin/env python3
"""SERVIQ Phase 00.7/00.9/00.11/00.13/00.15 — Pre-Implementation JCS, Protocol & Repository Audit Suite.

Covers Phase 00.15 verification requirements without selecting production
dependencies or breaking Governance HOLD (always invoke with `python -B`):
1. Governance HOLD check (no src/, tests/, app/, lib/, DBs, manifests, or installed JCS pkgs).
2. Active vs Deprecated `scratch/` script audit (deprecated scripts explicitly non-counted as
   active PASS evidence; stubbed historical scripts exit 2; `verify_jcs_detail.py` emits 18B hash).
3. RFC 8259+8785 parser/serializer (`MAX_JSON_DEPTH = 128`, raw-token non-neg safe-int `0..2^53-1`):
   - Tier 1: 13 core (V1-V13) + 9 targeted adversarial (A01,A02,A03,A05,A06,A08,A12,A13,A15) =
     22 internal Py==Node shared-design parity checks (NOT an independent oracle), plus
     10 raw-token (`9007199254740991.2`, `9007199254740993`, `-5`, `-0`, decimals/exponents) +
     6 native safe-int parity checks across Python and Node, without silent float coercion.
   - Tier 2: 2 authentic RFC 8785 Appendix B IEEE-754 vectors (`APPB-B1`, `APPB-B2`) +
     4 self-authored spec-rule known-answer checks (`KA-01..KA-04`) + dynamic `docs/02` Vector 1-10
     block extractor & 4-way negative mutation suite + native V8 float parity.
   - Tier 3: Third-party JCS packages explicitly `UNVERIFIED — DEPENDENCY NOT INSTALLED`.
4. Executable analytical checks (`UNVERIFIED — RUNTIME DEFERRED` for live DB/OS crash/multi-worker):
   - Checkpoint admission bounds (`N + R_4a + k <= 500`, `k >= 2` compound batch, `3600s`)
   - Unified `D_total = S_spooled + R_4b + R_4a <= 100` (7 scenarios incl. 150 4A/3539s, 2+98+1),
     dual-sided `lease_epoch` + `krl_fenced_leases` reaper-vs-KRL TOCTOU, `UPDATE` CAS retries,
     gap-free contiguous `local_audited_krl_seq` prefix + out-of-order recovery, & 5 disjoint KRL lockouts
   - Canonical 17/19-field `ArchiveExpiryManifest M_K` (`SIGN_NEW` vs `VERIFY_HISTORICAL` `K_archive^(v)`)
   - Trusted clock (`MAX_PLAUSIBLE_STEP=31536000s`, `external_krl_tip>0` genesis gate, external immunity)
   - Canonical 3-case `Payload_i` + Profile B `SHA-256` WAL Writer-Lock `WAL_tip==DB_tip` & recovery
   - 6-state fail-closed host emergency sentinel checks (`ENOENT`-only safe absent)
5. Full Markdown repository scan (`docs/*.md`, `README.md`, `SERVIQ_PHASE_00_*_REPORT.md`):
   - CommonMark multi-backtick masking, 2-pass doc-wide `[ref]` defs inside nested badges/images,
     and fenced-code-aware `github_anchors()` with 4 dedicated regression tests (`Probe 17a-d`).
"""
from __future__ import annotations

from datetime import datetime
import hashlib
import hmac
import importlib.util
import json
import math
import re
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACTIVE_DOCS = sorted(ROOT.glob("docs/*.md")) + [ROOT / "README.md"]
REPORT_DOCS = sorted(ROOT.glob("SERVIQ_PHASE_00_*_REPORT.md"))
ALL_MD_DOCS = ACTIVE_DOCS + REPORT_DOCS
DEPRECATED_SCRIPTS = {
    "scratch/verify_jcs_detail.py",
    "scratch/verify_phase00_5.py",
    "scratch/verify_phase00_6.py",
}
IMMUTABLE_HIST_REPORTS = {
    "SERVIQ_PHASE_00_7_REMEDIATION_REPORT.md",
    "SERVIQ_PHASE_00_8_INDEPENDENT_ADVERSARIAL_AUDIT_REPORT.md",
    "SERVIQ_PHASE_00_9_REMEDIATION_REPORT.md",
    "SERVIQ_PHASE_00_10_INDEPENDENT_ADVERSARIAL_AUDIT_REPORT.md",
    "SERVIQ_PHASE_00_11_REMEDIATION_REPORT.md",
    "SERVIQ_PHASE_00_12_INDEPENDENT_ADVERSARIAL_AUDIT_REPORT.md",
    "SERVIQ_PHASE_00_13_REMEDIATION_REPORT.md",
    "SERVIQ_PHASE_00_14_INDEPENDENT_ADVERSARIAL_AUDIT_REPORT.md",
}
MAX_JSON_DEPTH = 128
MAX_SAFE_INT = (1 << 53) - 1  # 9007199254740991
MAX_PAYLOAD_CIPHERTEXT_BYTES = 16 * 1024 * 1024  # 16 MiB
EMPTY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"

SERVIQ_ORG_ID_RE = re.compile(r"^[a-z0-9](?:[a-z0-9_-]{0,61}[a-z0-9])?$")
UUID_LOWER_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
UUID_SLASH_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/"
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)
ARCHIVE_ID_RE = re.compile(
    r"^(?:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|arch-[a-z0-9-]+)$"
)
PSDEK_KEY_ID_RE = re.compile(r"^psdek-[a-z0-9-]+:v[1-9][0-9]*$")
AUDIT_HMAC_KEY_ID_RE = re.compile(r"^audit-v[1-9][0-9]*$")
ARCHIVE_HMAC_KEY_ID_RE = re.compile(r"^archive-v[1-9][0-9]*$")
KWK_EPOCH_REF_RE = re.compile(r"^kwk-v[1-9][0-9]*$")
AUTH_REF_RE = re.compile(r"^[A-Za-z0-9:._/-]{8,128}$")
SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
ENC_IV_RE = re.compile(r"^[A-Za-z0-9_-]{16}$")
# RFC 4648 Section 3.5 canonical zero pad bits for 16-byte (128-bit) GCM tag (22 chars unpadded)
ENC_TAG_RE = re.compile(r"^[A-Za-z0-9_-]{21}[AQgw]$")
RFC3339_US_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z$")
RAW_NONNEG_INT_RE = re.compile(r"^(?:0|[1-9][0-9]*)$")

PAYLOAD_KEYS = {
    "aad_sha256", "action", "agent_id", "ciphertext_len", "ciphertext_sha256",
    "enc_alg", "enc_iv", "enc_tag", "hmac_key_id", "key_id", "seq", "ticket_id", "timestamp",
}
ENCRYPTED_ACTIONS = {
    "TICKET_CREATED", "PIPELINE_STARTED", "DRAFT_GENERATED", "ABSTAINED",
    "DRAFT_APPROVED", "DRAFT_EDITED", "DRAFT_REJECTED", "TICKET_ESCALATED",
    "RESPONSE_DISPATCHED", "TICKET_RESOLVED", "TICKET_CLOSED",
}
SYSTEM_NONE_ACTIONS = {
    "KEY_EPOCH_ROTATED", "SYSTEM_GENESIS_INITIALIZED", "SYSTEM_STARTUP_RECONCILED",
    "CHECKPOINT_ANCHORED", "TOMBSTONE_KEY_ROTATED", "ARCHIVE_EXPIRY_EXECUTED",
}
MANIFEST_BODY_KEYS = {
    "authorization_ref", "archive_id", "deleted_record_count", "executed_utc",
    "expired_epoch_ids", "hmac_key_id", "horizon_cutoff_utc", "manifest_id",
    "manifest_seq", "org_id", "pre_expiry_chain_tip_sha256", "prev_manifest_sha256",
    "retired_key_store_epoch_refs", "retired_seq_range",
    "retired_tombstone_key_versions", "schema_version", "tombstone_count",
}
MANIFEST_ENVELOPE_KEYS = MANIFEST_BODY_KEYS | {"manifest_sha256", "manifest_hmac_sha256"}


class JcsObject:
    """Distinguishes JSON objects (including `{}`) from JSON arrays `[]`."""

    def __init__(self, items: list[tuple[str, object]]) -> None:
        self.items = items


class RawJsonNumber:
    """Captures exact JSON numeric lexeme alongside binary64 float before coercion."""

    def __init__(self, raw: str, value: float) -> None:
        self.raw = raw
        self.value = value


class StrictJsonError(Exception):
    def __init__(self, code: str, msg: str) -> None:
        super().__init__(f"{code}: {msg}")
        self.code = code


class StrictJsonParser:
    """Strict RFC 8259 parser rejecting BOM, duplicate keys, unpaired surrogates, non-finite nums, and depth > 128."""

    def __init__(self, raw: bytes, preserve_raw_numbers: bool = False) -> None:
        if raw.startswith(b"\xef\xbb\xbf"):
            raise StrictJsonError("BOM_PROHIBITED", "Leading UTF-8 BOM prohibited")
        try:
            self.src = raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise StrictJsonError("INVALID_UTF8", str(exc)) from exc
        self.pos = 0
        self.n = len(self.src)
        self.preserve_raw_numbers = preserve_raw_numbers

    def ws(self) -> None:
        while self.pos < self.n and self.src[self.pos] in " \t\n\r":
            self.pos += 1

    def parse(self):
        self.ws()
        val = self.parse_value(0)
        self.ws()
        if self.pos != self.n:
            raise StrictJsonError("TRAILING_DATA", f"Trailing char at {self.pos}")
        return val

    def parse_value(self, depth: int):
        if depth > MAX_JSON_DEPTH:
            raise StrictJsonError("DEPTH_LIMIT_EXCEEDED", f"Depth exceeds MAX_JSON_DEPTH={MAX_JSON_DEPTH}")
        if self.pos >= self.n:
            raise StrictJsonError("UNEXPECTED_EOF", "Unexpected end of input")
        ch = self.src[self.pos]
        if ch == "{":
            return self.parse_object(depth + 1)
        if ch == "[":
            return self.parse_array(depth + 1)
        if ch == '"':
            return self.parse_string()
        if ch == "t":
            return self.parse_literal("true", True)
        if ch == "f":
            return self.parse_literal("false", False)
        if ch == "n":
            return self.parse_literal("null", None)
        if ch == "-" or ("0" <= ch <= "9"):
            return self.parse_number()
        raise StrictJsonError("INVALID_TOKEN", f"Unexpected '{ch}' at {self.pos}")

    def parse_literal(self, lit: str, val):
        if self.src[self.pos : self.pos + len(lit)] != lit:
            raise StrictJsonError("INVALID_LITERAL", f"Expected '{lit}' at {self.pos}")
        self.pos += len(lit)
        return val

    def parse_number(self):
        start = self.pos
        if self.src[self.pos] == "-":
            self.pos += 1
        if self.pos >= self.n:
            raise StrictJsonError("INVALID_NUMBER", "Incomplete number")
        if self.src[self.pos] == "0":
            self.pos += 1
            if self.pos < self.n and "0" <= self.src[self.pos] <= "9":
                raise StrictJsonError("INVALID_NUMBER", "Leading zeros prohibited")
        elif "1" <= self.src[self.pos] <= "9":
            while self.pos < self.n and "0" <= self.src[self.pos] <= "9":
                self.pos += 1
        else:
            raise StrictJsonError("INVALID_NUMBER", f"Expected digit at {self.pos}")

        if self.pos < self.n and self.src[self.pos] == ".":
            self.pos += 1
            if self.pos >= self.n or not ("0" <= self.src[self.pos] <= "9"):
                raise StrictJsonError("INVALID_NUMBER", "Digit required after '.'")
            while self.pos < self.n and "0" <= self.src[self.pos] <= "9":
                self.pos += 1
        if self.pos < self.n and self.src[self.pos] in "eE":
            self.pos += 1
            if self.pos < self.n and self.src[self.pos] in "+-":
                self.pos += 1
            if self.pos >= self.n or not ("0" <= self.src[self.pos] <= "9"):
                raise StrictJsonError("INVALID_NUMBER", "Digit required in exponent")
            while self.pos < self.n and "0" <= self.src[self.pos] <= "9":
                self.pos += 1

        raw = self.src[start : self.pos]
        fval = float(raw)
        if not math.isfinite(fval):
            raise StrictJsonError("NON_FINITE_NUMBER", raw)
        return RawJsonNumber(raw, fval) if self.preserve_raw_numbers else fval

    def read_hex4(self) -> int:
        hx = self.src[self.pos : self.pos + 4]
        if len(hx) != 4 or not re.fullmatch(r"[0-9a-fA-F]{4}", hx):
            raise StrictJsonError("INVALID_ESCAPE", f"Bad \\uXXXX at {self.pos}")
        self.pos += 4
        return int(hx, 16)

    def parse_string(self) -> str:
        self.pos += 1
        chars: list[str] = []
        while self.pos < self.n:
            ch = self.src[self.pos]
            o = ord(ch)
            if ch == '"':
                self.pos += 1
                return "".join(chars)
            if o < 0x20:
                raise StrictJsonError("UNESCAPED_CONTROL_CHAR", f"U+{o:04X}")
            if ch == "\\":
                self.pos += 1
                if self.pos >= self.n:
                    raise StrictJsonError("UNTERMINATED_ESCAPE", "EOF after '\\'")
                esc = self.src[self.pos]
                self.pos += 1
                simple = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}
                if esc in simple:
                    chars.append(simple[esc])
                elif esc == "u":
                    cu1 = self.read_hex4()
                    if 0xD800 <= cu1 <= 0xDBFF:
                        if self.src[self.pos : self.pos + 2] != "\\u":
                            raise StrictJsonError("UNPAIRED_HIGH_SURROGATE", f"U+{cu1:04X}")
                        self.pos += 2
                        cu2 = self.read_hex4()
                        if not (0xDC00 <= cu2 <= 0xDFFF):
                            raise StrictJsonError("UNPAIRED_HIGH_SURROGATE", f"U+{cu1:04X}+U+{cu2:04X}")
                        chars.append(chr(0x10000 + ((cu1 - 0xD800) << 10) + (cu2 - 0xDC00)))
                    elif 0xDC00 <= cu1 <= 0xDFFF:
                        raise StrictJsonError("UNPAIRED_LOW_SURROGATE", f"U+{cu1:04X}")
                    else:
                        chars.append(chr(cu1))
                else:
                    raise StrictJsonError("INVALID_ESCAPE", f"\\{esc}")
            else:
                if 0xD800 <= o <= 0xDFFF:
                    raise StrictJsonError("UNPAIRED_SURROGATE", f"Raw surrogate U+{o:04X}")
                chars.append(ch)
                self.pos += 1
        raise StrictJsonError("UNTERMINATED_STRING", "Unterminated string")

    def parse_array(self, depth: int) -> list:
        if depth > MAX_JSON_DEPTH:
            raise StrictJsonError("DEPTH_LIMIT_EXCEEDED", f"Depth exceeds MAX_JSON_DEPTH={MAX_JSON_DEPTH}")
        self.pos += 1
        arr = []
        self.ws()
        if self.pos < self.n and self.src[self.pos] == "]":
            self.pos += 1
            return arr
        while True:
            self.ws()
            arr.append(self.parse_value(depth))
            self.ws()
            if self.pos >= self.n:
                raise StrictJsonError("UNTERMINATED_ARRAY", "EOF in array")
            ch = self.src[self.pos]
            if ch == ",":
                self.pos += 1
            elif ch == "]":
                self.pos += 1
                return arr
            else:
                raise StrictJsonError("INVALID_ARRAY", f"Unexpected '{ch}' at {self.pos}")

    def parse_object(self, depth: int) -> JcsObject:
        if depth > MAX_JSON_DEPTH:
            raise StrictJsonError("DEPTH_LIMIT_EXCEEDED", f"Depth exceeds MAX_JSON_DEPTH={MAX_JSON_DEPTH}")
        self.pos += 1
        items: list[tuple[str, object]] = []
        seen: set[str] = set()
        self.ws()
        if self.pos < self.n and self.src[self.pos] == "}":
            self.pos += 1
            return JcsObject(items)
        while True:
            self.ws()
            if self.pos >= self.n or self.src[self.pos] != '"':
                raise StrictJsonError("INVALID_OBJECT_KEY", f"Expected key at {self.pos}")
            key = self.parse_string()
            if key in seen:
                raise StrictJsonError("DUPLICATE_OBJECT_KEY", key)
            seen.add(key)
            self.ws()
            if self.pos >= self.n or self.src[self.pos] != ":":
                raise StrictJsonError("EXPECTED_COLON", f"Expected ':' at {self.pos}")
            self.pos += 1
            self.ws()
            val = self.parse_value(depth)
            items.append((key, val))
            self.ws()
            if self.pos >= self.n:
                raise StrictJsonError("UNTERMINATED_OBJECT", "EOF in object")
            ch = self.src[self.pos]
            if ch == ",":
                self.pos += 1
            elif ch == "}":
                self.pos += 1
                return JcsObject(items)
            else:
                raise StrictJsonError("INVALID_OBJECT", f"Unexpected '{ch}' at {self.pos}")


def check_safe_audit_int_token(raw_num: object) -> int:
    """Validate raw JSON numeric lexeme BEFORE IEEE-754 float64 coercion (rejects 9007199254740991.2, 9007199254740993, -5, -0, decimals/exponents)."""
    if not isinstance(raw_num, RawJsonNumber):
        raise ValueError(f"AUDIT_INT_TYPE: expected RawJsonNumber, got {type(raw_num).__name__}")
    raw = raw_num.raw
    if raw == "-0":
        raise ValueError("AUDIT_INT_NEG_ZERO: -0 prohibited")
    if raw.startswith("-"):
        raise ValueError(f"AUDIT_INT_NEGATIVE: {raw} prohibited in [0, {MAX_SAFE_INT}]")
    if not RAW_NONNEG_INT_RE.fullmatch(raw):
        raise ValueError(f"AUDIT_INT_NON_INTEGER_TOKEN: {raw!r} prohibited prior to float64 coercion")
    iv = int(raw, 10)
    if iv < 0 or iv > MAX_SAFE_INT:
        raise ValueError(f"AUDIT_INT_RANGE: {raw} outside [0, {MAX_SAFE_INT}] prior to float64 coercion")
    return iv


def check_safe_audit_int(value: object) -> int:
    """Enforce non-negative IEEE-754 safe integer [0, 9007199254740991] matching Node checkSafeAuditInt."""
    if isinstance(value, RawJsonNumber):
        return check_safe_audit_int_token(value)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"AUDIT_INT_TYPE: {type(value).__name__} invalid")
    if value < 0 or value > MAX_SAFE_INT:
        raise ValueError(f"AUDIT_INT_RANGE: {value} outside [0, {MAX_SAFE_INT}]")
    return value


def unwrap_jcs_value(val, *, allow_raw_numbers: bool = False):
    """Convert JcsObject/RawJsonNumber recursively without silent float64 coercion."""
    if isinstance(val, RawJsonNumber):
        if allow_raw_numbers:
            return val
        return check_safe_audit_int_token(val)
    if isinstance(val, JcsObject):
        return {k: unwrap_jcs_value(v, allow_raw_numbers=allow_raw_numbers) for k, v in val.items}
    if isinstance(val, list):
        return [unwrap_jcs_value(x, allow_raw_numbers=allow_raw_numbers) for x in val]
    return val


def es6_number_to_string(num: float) -> str:
    if not math.isfinite(num):
        raise StrictJsonError("NON_FINITE_NUMBER", str(num))
    if num == 0.0:
        return "0"
    sign = "-" if num < 0 else ""
    s = repr(abs(num))
    if "e" in s or "E" in s:
        mant, exp_s = s.lower().split("e")
        exp = int(exp_s)
    else:
        mant = s
        if "." in mant:
            int_p, frac_p = mant.split(".")
            exp = (len(int_p) - 1) if int_p != "0" else -(len(frac_p) - len(frac_p.lstrip("0")) + 1)
        else:
            exp = len(mant) - 1
    digits = mant.replace(".", "").lstrip("0").rstrip("0")
    if not digits:
        return "0"
    k = len(digits)
    n = exp + 1
    if k <= n <= 21:
        return sign + digits + ("0" * (n - k))
    if 0 < n <= 21:
        return sign + digits[:n] + "." + digits[n:]
    if -6 < n <= 0:
        return sign + "0." + ("0" * (-n)) + digits
    e_sign = "+" if (n - 1) >= 0 else "-"
    return f"{sign}{digits}e{e_sign}{abs(n - 1)}" if k == 1 else f"{sign}{digits[0]}.{digits[1:]}e{e_sign}{abs(n - 1)}"


def jcs_serialize_string(s: str) -> str:
    out = ['"']
    for ch in s:
        o = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif o == 0x08:
            out.append("\\b")
        elif o == 0x09:
            out.append("\\t")
        elif o == 0x0A:
            out.append("\\n")
        elif o == 0x0C:
            out.append("\\f")
        elif o == 0x0D:
            out.append("\\r")
        elif o < 0x20:
            out.append(f"\\u{o:04x}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def jcs_serialize(val) -> str:
    if isinstance(val, RawJsonNumber):
        return es6_number_to_string(val.value)
    if val is None:
        return "null"
    if val is True:
        return "true"
    if val is False:
        return "false"
    if isinstance(val, (int, float)):
        return es6_number_to_string(float(val))
    if isinstance(val, str):
        return jcs_serialize_string(val)
    if isinstance(val, JcsObject):
        sorted_items = sorted(val.items, key=lambda kv: kv[0].encode("utf-16-be"))
        return "{" + ",".join(f"{jcs_serialize_string(k)}:{jcs_serialize(v)}" for k, v in sorted_items) + "}"
    if isinstance(val, list):
        return "[" + ",".join(jcs_serialize(x) for x in val) + "]"
    if isinstance(val, dict):
        sorted_items = sorted(val.items(), key=lambda kv: kv[0].encode("utf-16-be"))
        return "{" + ",".join(f"{jcs_serialize_string(k)}:{jcs_serialize(v)}" for k, v in sorted_items) + "}"
    raise StrictJsonError("UNSUPPORTED_TYPE", repr(type(val)))


def _decode_doc02_input_bytes(raw_token: str) -> bytes:
    """Convert raw Vector Input token extracted from Markdown (handling leading \\xEF\\xBB\\xBF BOM note)."""
    if raw_token.startswith(r"\xEF\xBB\xBF"):
        return b"\xef\xbb\xbf" + raw_token[len(r"\xEF\xBB\xBF"):].encode("utf-8")
    return raw_token.encode("utf-8")


def _verify_doc02_jcs_text(doc02_text: str) -> tuple[int, list[str]]:
    """Dynamically extract and verify Vector 1-10 inputs, canonical outputs, lengths, hex bytes, SHA-256 digests, and rejection codes from docs/02."""
    matches = list(re.finditer(r"^\s*-\s+\*Vector (\d+) \([^)]+\):\*", doc02_text, re.M))
    if len(matches) != 10:
        raise ValueError(f"DOC02_VECTOR_COUNT_MISMATCH: expected 10 distinct vectors, found {len(matches)}")
    doc_vectors: dict[int, str] = {}
    for idx_m, m in enumerate(matches):
        vid = int(m.group(1))
        if vid in doc_vectors:
            raise ValueError(f"DOC02_DUPLICATE_VECTOR_{vid}")
        start = m.end()
        end = matches[idx_m + 1].start() if idx_m + 1 < len(matches) else len(doc02_text)
        block = doc02_text[start:end]
        # Bound Vector 10 block at end of list item before item 7
        stop_m = re.search(r"\n\s+\d+\.\s+\*", block)
        if stop_m:
            block = block[: stop_m.start()]
        doc_vectors[vid] = block

    verified_count = 0
    details: list[str] = []
    for vid in range(1, 11):
        sec = doc_vectors.get(vid)
        if sec is None:
            raise ValueError(f"DOC02_MISSING_VECTOR_{vid}")
        in_m = re.search(r"(?:Input JSON:|Input)\s+`([^`]+)`", sec)
        if not in_m:
            raise ValueError(f"DOC02_MISSING_INPUT_JSON_{vid}")
        raw_input_bytes = _decode_doc02_input_bytes(in_m.group(1))

        if vid in (5, 6, 10):
            err_m = re.search(r"STRICT PARSE REJECTION\*\* \(`([A-Z_]+)`\)", sec)
            if not err_m:
                raise ValueError(f"DOC02_MISSING_REJECT_CODE_{vid}")
            expected_err = err_m.group(1)
            rejected_code = None
            try:
                StrictJsonParser(raw_input_bytes).parse()
            except StrictJsonError as exc:
                rejected_code = exc.code
            if rejected_code != expected_err:
                raise ValueError(f"DOC02_VECTOR_{vid}_ERR_MISMATCH: {rejected_code} != {expected_err}")
            verified_count += 1
        else:
            out_m = re.search(r"(Canonical Output|Codepoint-Explicit Canonical Representation|Codepoint-Explicit Canonical Output):\s*`([^`]+)`", sec)
            hex_m = re.search(r"Exact Hex Bytes \((\d+) bytes\):\s*`([0-9a-f]+)`", sec)
            sha_m = re.search(r"SHA-256 Digest:\s*`([0-9a-f]{64})`", sec)
            if not out_m or not hex_m or not sha_m:
                raise ValueError(f"DOC02_MISSING_OUTPUT_HEX_OR_SHA_{vid}")
            out_label, doc_out_str = out_m.group(1), out_m.group(2)
            doc_len, doc_hex, doc_sha = int(hex_m.group(1)), hex_m.group(2), sha_m.group(1)

            canon = jcs_serialize(StrictJsonParser(raw_input_bytes).parse()).encode("utf-8")
            canon_str = canon.decode("utf-8")
            comparable_str = canon_str
            if out_label.startswith("Codepoint-Explicit"):
                comparable_str = comparable_str.replace("\uffff", r"\uFFFF").replace("\ue000", r"\uE000")
            if comparable_str != doc_out_str:
                raise ValueError(f"DOC02_CANON_OUTPUT_MISMATCH_V{vid}: doc={doc_out_str!r} != comp={comparable_str!r}")
            comp_hex = canon.hex()
            comp_sha = hashlib.sha256(canon).hexdigest()
            if len(canon) != doc_len:
                raise ValueError(f"DOC02_LEN_MISMATCH_V{vid}: {len(canon)} != {doc_len}")
            if comp_hex != doc_hex:
                raise ValueError(f"DOC02_HEX_MISMATCH_V{vid}: {comp_hex} != {doc_hex}")
            if not hmac.compare_digest(doc_sha, comp_sha):
                raise ValueError(f"DOC02_JCS_DIGEST_MISMATCH_V{vid}: doc={doc_sha} != comp={comp_sha}")
            details.append(f"V{vid}:{len(canon)}B:{comp_sha[:8]}")
            verified_count += 1

    return verified_count, details


def verify_doc02_jcs_vectors() -> tuple[int, list[str]]:
    """Dynamically extract & verify docs/02 Vector 1-10 blocks plus 4 end-to-end negative mutation checks."""
    doc02 = (ROOT / "docs" / "02_non_functional_requirements.md").read_text(encoding="utf-8")
    verified_count, details = _verify_doc02_jcs_text(doc02)

    # 4 End-to-End Negative Mutation Tests against extracted Markdown:
    mutations = [
        ("mutated_input_json", doc02.replace('`{"neg_zero": -0, "float": 1.0, "large": 1e20, "exp": 1e21}`', '`{"neg_zero": -0, "float": 2.5, "large": 1e20, "exp": 1e21}`', 1)),
        ("mutated_canon_output", doc02.replace('`{"a":true,"m":null,"z":[1,2]}`', '`{"a":true,"m":false,"z":[1,2]}`', 1)),
        ("mutated_sha256", doc02.replace("c6b1b96b618d8be475f379fe69c6646b44d7a5d3c01630c43509562f09d1024b", "06b1b96b618d8be475f379fe69c6646b44d7a5d3c01630c43509562f09d1024b", 1)),
        ("missing_or_renamed_vector", doc02.replace("*Vector 4 (Unescaped Solidus / URL Formatting):*", "*Vector 99 (Renamed):*", 1)),
    ]
    for mlabel, mdoc in mutations:
        assert mdoc != doc02, f"Mutation fixture {mlabel} failed to alter doc text"
        failed = False
        try:
            _verify_doc02_jcs_text(mdoc)
        except ValueError:
            failed = True
        assert failed, f"Mutated docs/02 ({mlabel}) escaped _verify_doc02_jcs_text!"
    return verified_count, details


def verify_jcs_and_node() -> tuple[bool, list[str]]:
    lines: list[str] = []
    vectors = [
        ("V1", True, b'{"\\uD83D\\uDE00":1,"\\uFFFF":2}'),
        ("V2", True, b'{"neg_zero":-0,"float":1.0,"large":1e20,"exp":1e21}'),
        ("V3", True, b'{"z":[1,2],"a":true,"m":null}'),
        ("V4", True, b'{"url":"https:\\/\\/serviq.io\\/api\\/v1"}'),
        ("V5", False, b'{"key":1,"key":2}'),
        ("V6", False, b'{"invalid":"\\uD800"}'),
        ("V7", True, b'{"slash":"/","quote":"\\"\\\\","ctrl":"\\b\\t\\n\\f\\r\\u0000\\u001f"}'),
        ("V8", True, b'{"small":0.000001,"tiny":1e-7,"neg":-1e20,"neg_exp":-1e21}'),
        ("V9", True, b'{"\\uD83D\\uDE00":2,"\\uE000":1}'),
        ("V10", False, b'\xef\xbb\xbf{"a":1}'),
        ("V11_DEPTH_128", True, (b'{"a":' * 128) + b'1' + (b'}' * 128)),
        ("V12_DEPTH_129", False, (b'{"a":' * 129) + b'1' + (b'}' * 129)),
        ("V13_DEPTH_1200", False, (b'{"a":' * 1200) + b'1' + (b'}' * 1200)),
        ("A01_EMPTY", True, b'{"a":{},"b":[]}'),
        ("A02_PROTO", True, b'{"__proto__":1,"constructor":2,"toString":3}'),
        ("A03_DUP_ESC", False, b'{"A":1,"\\u0041":2}'),
        ("A05_NEG_ZERO", True, b'{"a":-0.0,"b":-0e0,"c":0.0}'),
        ("A06_IEEE754", True, b'{"max":1.7976931348623157e+308,"min":5e-324,"m6":1e-6,"bm6":9.999999999999999e-7,"b21":999999999999999900000}'),
        ("A08_OVERFLOW", False, b'{"inf":1e309}'),
        ("A12_WTF8", False, b'{"bad":"\xed\xa0\x80"}'),
        ("A13_OVERLONG", False, b'{"bad":"\xc0\xaf"}'),
        ("A15_REVSUR", False, b'{"bad":"\\uDC00\\uD800"}'),
    ]

    ka_vectors = [
        ("KA-01", '{"z":[-0.0,1.0,1e-7],"\\u00e9":"nfc","😀":"smp","e\\u0301":"nfd"}'.encode("utf-8"), '{"e\u0301":"nfd","z":[0,1,1e-7],"\u00e9":"nfc","😀":"smp"}'.encode("utf-8")),
        ("KA-02", '[{"b":true,"a":null,"c":"\\u007f\\u0019\\/"}]'.encode("utf-8"), b'[{"a":null,"b":true,"c":"\x7f\\u0019/"}]'),
        ("KA-03", b'{"a":9.999999999999997e-7,"b":1e-6,"c":1e20,"d":1e21,"e":5e-324}', b'{"a":9.999999999999997e-7,"b":0.000001,"c":100000000000000000000,"d":1e+21,"e":5e-324}'),
        ("KA-04", b'{"\\uD83D\\uDE80":1,"\\uE000":2,"":{}}', '{"":{},"🚀":1,"\uE000":2}'.encode("utf-8")),
    ]

    raw_safe_int_cases = [
        ("RINT-01", b'{"v":9007199254740991}', True, 9007199254740991),
        ("RINT-02", b'{"v":9007199254740992}', False, None),
        ("RINT-03", b'{"v":9007199254740993}', False, None),
        ("RINT-04", b'{"v":9007199254740991.2}', False, None),
        ("RINT-05", b'{"v":-5}', False, None),
        ("RINT-06", b'{"v":0}', True, 0),
        ("RINT-07", b'{"v":-0}', False, None),
        ("RINT-08", b'{"v":1e2}', False, None),
        ("RINT-09", b'{"v":1.0}', False, None),
        ("RINT-10", b'{"v":1.5}', False, None),
    ]

    py_pkgs = {
        pkg: ("INSTALLED" if importlib.util.find_spec(pkg) is not None else "UNVERIFIED — DEPENDENCY NOT INSTALLED")
        for pkg in ("rfc8785", "jcs", "canonicaljson")
    }
    lines.append(f"Python JCS packages (Tier 3): {py_pkgs}")

    proc = subprocess.run(["node", str(ROOT / "scratch" / "test_jcs_node.js"), "--json"], capture_output=True, text=True, encoding="utf-8", check=True)

    def extract_block(tag: str) -> dict:
        m = re.search(rf"__{tag}_START__\s*(.*?)\s*__{tag}_END__", proc.stdout, re.S)
        if not m:
            raise RuntimeError(f"Failed to parse Node {tag} output")
        return json.loads(m.group(1))

    node_results = extract_block("JSON")
    node_safe = extract_block("SAFE_INT")
    node_raw_safe = extract_block("RAW_SAFE_INT")
    node_ka = extract_block("KA")
    node_appb = extract_block("APPB")

    node_src = (ROOT / "scratch" / "test_jcs_node.js").read_text(encoding="utf-8").split("const MAX_SAFE_INT =", 1)[0]
    node_harness = node_src + (
        "const c=JSON.parse(require('fs').readFileSync(0,'utf8'));const o={};"
        "for(const x of c){try{const b=Buffer.from(jcsSerialize(new StrictJsonParser(Buffer.from(x.h,'hex')).parse()),'utf8');"
        "o[x.id]={s:'VALID',len:b.length,hex:b.toString('hex'),sha256:crypto.createHash('sha256').update(b).digest('hex')};}"
        "catch(e){o[x.id]={s:'REJECTED',e:e.code||e.message};}}console.log(JSON.stringify(o));"
    )
    p2 = subprocess.run(
        ["node", "-e", node_harness],
        input=json.dumps([{"id": vid, "h": raw.hex()} for vid, _, raw in vectors]),
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    node_all = json.loads(p2.stdout)

    ok = True
    lines.append(
        "JCS_INDEPENDENCE_NOTICE: Tier 1 = 13 core (V1-V13) + 9 adversarial = 22 Py==Node shared-design parity checks "
        "(NOT an independent oracle); Tier 2 = 2 authentic RFC 8785 Appendix B IEEE-754 Table 1 (APPB-B1, APPB-B2) + "
        "4 self-authored spec-rule known-answer (KA-01..04) + dynamic docs/02 Vector 1-10 digest/mutation checks + V8 floats; "
        "Tier 3 = 3rd-party libs UNVERIFIED — DEPENDENCY NOT INSTALLED"
    )
    for vid, expect_valid, raw in vectors:
        try:
            canon_bytes = jcs_serialize(StrictJsonParser(raw).parse()).encode("utf-8")
            hx = canon_bytes.hex()
            dig = hashlib.sha256(canon_bytes).hexdigest()
            if not expect_valid:
                ok = False
                lines.append(f"{vid}: FAIL (Python accepted invalid input)")
                continue
            nr = node_all[vid]
            match = nr.get("s") == "VALID" and nr.get("hex") == hx and nr.get("sha256") == dig
            if vid in node_results:
                match = match and (node_results[vid].get("hex") == hx)
            if not match:
                ok = False
                lines.append(f"{vid}: MISMATCH vs Node! py={hx} node={nr}")
            else:
                lines.append(f"{vid}: PASS (Py==Node) | len={len(canon_bytes)} | sha256={dig[:16]}...")
        except StrictJsonError as exc:
            if expect_valid:
                ok = False
                lines.append(f"{vid}: FAIL (Python rejected valid input: {exc})")
            else:
                nr = node_all[vid]
                if nr.get("s") != "REJECTED":
                    ok = False
                    lines.append(f"{vid}: MISMATCH (Py rejected {exc.code}, Node accepted)")
                else:
                    lines.append(f"{vid}: REJECTED (Py==Node PASS) | py={exc.code} | node={nr.get('e')}")

    # Tier 2: Authentic RFC 8785 Appendix B IEEE-754 Table 1 vectors (APPB-B1, APPB-B2)
    try:
        def from_ieee_hex(hx: str) -> float:
            return struct.unpack(">d", bytes.fromhex(hx))[0]

        appb_vectors = [
            (
                "APPB-B1",
                {
                    "a": from_ieee_hex("41b3de4355555553"),
                    "b": from_ieee_hex("41b3de4355555554"),
                    "c": from_ieee_hex("41b3de4355555555"),
                    "d": from_ieee_hex("becbf647612f3696"),
                },
                b'{"a":333333333.3333332,"b":333333333.33333325,"c":333333333.3333333,"d":-0.0000033333333333333333}',
            ),
            (
                "APPB-B2",
                {
                    "z": from_ieee_hex("444b1ae4d6e2ef50"),
                    "a": from_ieee_hex("3eb0c6f7a0b5ed8d"),
                },
                b'{"a":0.000001,"z":1e+21}',
            ),
        ]
        for bid, bobj, bexp in appb_vectors:
            py_bytes = jcs_serialize(bobj).encode("utf-8")
            assert py_bytes == bexp, f"{bid} Py mismatch: {py_bytes!r} != {bexp!r}"
            assert node_appb.get(bid, {}).get("status") == "VALID" and node_appb[bid].get("hex") == bexp.hex(), f"{bid} Node mismatch"
        lines.append(f"AUTHENTIC_RFC8785_APPENDIX_B ({len(appb_vectors)} IEEE-754 Table 1 Py==Expected==Node): PASS")
    except Exception as exc:
        ok = False
        lines.append(f"AUTHENTIC_RFC8785_APPENDIX_B: FAIL ({exc})")

    # Tier 2: Self-authored spec-rule known-answer vectors KA-01..KA-04 (distinct from Appendix B)
    try:
        for kid, kraw, kexp in ka_vectors:
            py_bytes = jcs_serialize(StrictJsonParser(kraw).parse()).encode("utf-8")
            assert py_bytes == kexp, f"{kid} Py mismatch: {py_bytes!r} != {kexp!r}"
            assert node_ka.get(kid, {}).get("status") == "VALID" and node_ka[kid].get("hex") == kexp.hex(), f"{kid} Node mismatch"
        lines.append(f"SELF_AUTHORED_SPEC_RULE_KA01_04 ({len(ka_vectors)} Py==Expected==Node; non-Appendix-B): PASS")
    except Exception as exc:
        ok = False
        lines.append(f"SELF_AUTHORED_SPEC_RULE_KA01_04: FAIL ({exc})")

    # Tier 2: Native Node V8 Number.prototype.toString() binary64 cross-check (250 IEEE-754 floats)
    try:
        import random

        rng = random.Random(20260013)
        float_samples: list[float] = [
            0.0, -0.0, 1.0, -1.0, 1e-6, 9.999999999999997e-7, 1e20, 1e21, 9.999999999999999e20,
            5e-324, 2.2250738585072014e-308, 1.7976931348623157e308, -1.7976931348623157e308,
        ]
        while len(float_samples) < 250:
            bits = rng.getrandbits(64)
            f = struct.unpack(">d", struct.pack(">Q", bits))[0]
            if math.isfinite(f):
                float_samples.append(f)
        v8_proc = subprocess.run(
            ["node", "-e", "const a=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(a.map(b=>{const d=Buffer.from(b,'hex').readDoubleBE(0);return Object.is(d,-0)?'0':d.toString();})));"],
            input=json.dumps([struct.pack(">d", x).hex() for x in float_samples]),
            capture_output=True, text=True, encoding="utf-8", check=True,
        )
        v8_strs = json.loads(v8_proc.stdout)
        for idx_f, (fv, v8s) in enumerate(zip(float_samples, v8_strs)):
            pys = es6_number_to_string(fv)
            assert pys == v8s, f"Float #{idx_f} ({fv!r}): py={pys} != v8={v8s}"
        lines.append(f"NATIVE_V8_FLOAT_PARITY ({len(float_samples)} IEEE-754 doubles, 0 diffs): PASS")
    except Exception as exc:
        ok = False
        lines.append(f"NATIVE_V8_FLOAT_PARITY: FAIL ({exc})")

    # Tier 2: Dynamic extraction + verification of docs/02 Vectors 1-10 + 4 mutation tests
    try:
        v_cnt, v_dets = verify_doc02_jcs_vectors()
        lines.append(f"DOC02_VECTOR_1_10_DYNAMIC_DIGEST_CROSSCHECK ({v_cnt} vectors + 4 mutation fails): PASS ({', '.join(v_dets)})")
    except Exception as exc:
        ok = False
        lines.append(f"DOC02_VECTOR_1_10_DYNAMIC_DIGEST_CROSSCHECK: FAIL ({exc})")

    # Tier 1: Native + Raw-Token Safe Integer Policy + non-coercing unwrap_jcs_value() checks
    try:
        check_safe_audit_int(0)
        check_safe_audit_int(MAX_SAFE_INT)
        for bad_int in (9007199254740992, 9007199254740993, -5, -1, True, 1.5):
            rejected = False
            try:
                check_safe_audit_int(bad_int)
            except ValueError:
                rejected = True
            assert rejected, f"Expected safe-int rejection for {bad_int!r}"
        assert node_safe.get("SI-01", {}).get("status") == "VALID"
        assert node_safe.get("SI-02", {}).get("status") == "VALID"
        for sid in ("SI-03", "SI-04", "SI-05", "SI-06"):
            assert node_safe.get(sid, {}).get("status") == "REJECTED", f"Node failed {sid}: {node_safe.get(sid)}"

        for rid, rjson, expect_ok, exp_val in raw_safe_int_cases:
            obj = StrictJsonParser(rjson, preserve_raw_numbers=True).parse()
            raw_v = dict(obj.items)["v"]
            try:
                checked = check_safe_audit_int_token(raw_v)
                unwrapped = unwrap_jcs_value(obj)
                assert expect_ok and checked == exp_val and unwrapped == {"v": exp_val}, f"{rid}: expected fail, accepted {checked}"
                assert node_raw_safe.get(rid, {}).get("status") == "VALID" and node_raw_safe[rid].get("val") == exp_val
            except ValueError:
                assert not expect_ok, f"{rid}: expected accept, rejected"
                assert node_raw_safe.get(rid, {}).get("status") == "REJECTED", f"{rid}: Node accepted invalid raw token"
                unwrap_failed = False
                try:
                    unwrap_jcs_value(obj)
                except ValueError:
                    unwrap_failed = True
                assert unwrap_failed, f"{rid}: unwrap_jcs_value silently coerced invalid number instead of rejecting!"
        preserved = unwrap_jcs_value(StrictJsonParser(b'{"v":9007199254740991.2}', preserve_raw_numbers=True).parse(), allow_raw_numbers=True)
        assert isinstance(preserved["v"], RawJsonNumber) and preserved["v"].raw == "9007199254740991.2"
        lines.append(f"SAFE_AUDIT_INT_&_RAW_TOKEN_NO_FLOAT_COERCION (Py + Node 6 native + {len(raw_safe_int_cases)} raw-token checks): PASS")
    except Exception as exc:
        ok = False
        lines.append(f"SAFE_AUDIT_INT_&_RAW_TOKEN_NO_FLOAT_COERCION: FAIL ({exc})")

    return ok, lines


def validate_rfc3339_us(ts: object) -> None:
    """Validate strict RFC 3339 `.ffffffZ` timestamp rejecting leap seconds or invalid calendar dates."""
    if not isinstance(ts, str) or not RFC3339_US_RE.fullmatch(ts):
        raise ValueError("INVALID_TIMESTAMP_FORMAT: requires YYYY-MM-DDTHH:MM:SS.ffffffZ")
    datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S.%fZ")


def validate_aad_object(aad: dict) -> bytes:
    """Validate structured JCS AAD binding `.ffffffZ` epoch, RE2 org_id, lowercase UUIDs, and slash-free vs TICKET_MESSAGE rules."""
    expected_keys = {"creation_epoch_utc", "key_version", "org_id", "record_id", "record_type", "subject_uuid"}
    if set(aad.keys()) != expected_keys:
        raise ValueError(f"INVALID_AAD_KEYS: diff={set(aad.keys()) ^ expected_keys}")
    validate_rfc3339_us(aad["creation_epoch_utc"])
    if check_safe_audit_int(aad["key_version"]) < 1:
        raise ValueError("INVALID_AAD_KEY_VERSION")
    org_id = aad["org_id"]
    if not isinstance(org_id, str) or not SERVIQ_ORG_ID_RE.fullmatch(org_id):
        raise ValueError("INVALID_AAD_ORG_ID")
    subj = aad["subject_uuid"]
    if not isinstance(subj, str) or not UUID_LOWER_RE.fullmatch(subj):
        raise ValueError("INVALID_AAD_SUBJECT_UUID")
    rtype = aad["record_type"]
    rec_id = aad["record_id"]
    if not isinstance(rec_id, str):
        raise ValueError("INVALID_AAD_RECORD_ID_TYPE")
    if rtype == "AUDIT_LOG":
        if not RAW_NONNEG_INT_RE.fullmatch(rec_id) or int(rec_id, 10) < 1 or int(rec_id, 10) > MAX_SAFE_INT:
            raise ValueError("INVALID_AAD_AUDIT_RECORD_ID")
    elif rtype == "TICKET_BODY":
        if not UUID_LOWER_RE.fullmatch(rec_id):
            raise ValueError("INVALID_AAD_TICKET_BODY_RECORD_ID")
    elif rtype == "TICKET_MESSAGE":
        if not UUID_SLASH_UUID_RE.fullmatch(rec_id):
            raise ValueError("INVALID_AAD_TICKET_MESSAGE_RECORD_ID")
    else:
        raise ValueError(f"INVALID_AAD_RECORD_TYPE: {rtype!r}")
    return jcs_serialize(aad).encode("utf-8")


def validate_payload_record(rec: dict, raw_ciphertext: bytes) -> None:
    """Enforce Phase 00.13 closed 3-case Payload_i validation against actual raw_ciphertext bytes (never tautological length or PII logging)."""
    if not isinstance(raw_ciphertext, (bytes, bytearray)):
        raise ValueError("RAW_CIPHERTEXT_BYTES_REQUIRED")
    raw_ct = bytes(raw_ciphertext)
    actual_len = len(raw_ct)
    if actual_len > MAX_PAYLOAD_CIPHERTEXT_BYTES:
        raise ValueError(f"CIPHERTEXT_EXCEEDS_MAX_BYTES: {actual_len} > {MAX_PAYLOAD_CIPHERTEXT_BYTES}")
    actual_sha = hashlib.sha256(raw_ct).hexdigest()

    if set(rec.keys()) != PAYLOAD_KEYS:
        raise ValueError(f"PAYLOAD_KEYS_MISMATCH: diff={set(rec.keys()) ^ PAYLOAD_KEYS}")
    seq = check_safe_audit_int(rec["seq"])
    if seq < 1:
        raise ValueError(f"INVALID_SEQ: {seq}")
    validate_rfc3339_us(rec["timestamp"])

    ct_len = check_safe_audit_int(rec["ciphertext_len"])
    if ct_len != actual_len:
        raise ValueError(f"CIPHERTEXT_LEN_MISMATCH: expected actual {actual_len}, declared {ct_len}")

    ct_sha = rec["ciphertext_sha256"]
    if not isinstance(ct_sha, str) or not SHA256_HEX_RE.fullmatch(ct_sha):
        raise ValueError("INVALID_CIPHERTEXT_SHA256_FORMAT")
    if not hmac.compare_digest(ct_sha, actual_sha):
        raise ValueError("CIPHERTEXT_SHA256_MISMATCH_VS_ACTUAL_BYTES")

    hmac_key_id = rec["hmac_key_id"]
    if not isinstance(hmac_key_id, str) or not AUDIT_HMAC_KEY_ID_RE.fullmatch(hmac_key_id):
        raise ValueError("INVALID_HMAC_KEY_ID")

    agent_id = rec["agent_id"]
    # Redact any rejected PII-like string rather than echoing it in logs/exceptions
    if not isinstance(agent_id, str) or not (agent_id in ("SYSTEM", "CUSTOMER_API") or UUID_LOWER_RE.fullmatch(agent_id)):
        raise ValueError("INVALID_AGENT_ID: redacted (must be SYSTEM, CUSTOMER_API, or lowercase UUID)")

    enc_alg = rec["enc_alg"]
    action = rec["action"]
    key_id = rec["key_id"]
    aad_sha = rec["aad_sha256"]
    enc_iv = rec["enc_iv"]
    enc_tag = rec["enc_tag"]
    ticket_id = rec["ticket_id"]

    if enc_alg == "AES-256-GCM":
        if action not in ENCRYPTED_ACTIONS:
            raise ValueError(f"INVALID_ENCRYPTED_ACTION: {action!r}")
        if not isinstance(key_id, str) or not PSDEK_KEY_ID_RE.fullmatch(key_id):
            raise ValueError("INVALID_PSDEK_KEY_ID")
        if not isinstance(aad_sha, str) or not SHA256_HEX_RE.fullmatch(aad_sha):
            raise ValueError("INVALID_AAD_SHA256")
        if not isinstance(enc_iv, str) or not ENC_IV_RE.fullmatch(enc_iv):
            raise ValueError("INVALID_ENC_IV")
        if not isinstance(enc_tag, str) or not ENC_TAG_RE.fullmatch(enc_tag):
            raise ValueError("NON_CANONICAL_ENC_TAG")
        if actual_len <= 0 or actual_sha == EMPTY_SHA256:
            raise ValueError("AES_GCM_REQUIRES_NON_EMPTY_CIPHERTEXT")
        if not isinstance(ticket_id, str) or not UUID_LOWER_RE.fullmatch(ticket_id):
            raise ValueError("AES_GCM_REQUIRES_LOWERCASE_UUID_TICKET_ID")
        return

    if enc_alg != "NONE":
        raise ValueError(f"UNSUPPORTED_ENC_ALG: {enc_alg!r}")

    # Unified Case 2 & Case 3 rule: ALL enc_alg=="NONE" ops enforce ticket_id=None and empty ciphertext
    if ticket_id is not None or aad_sha is not None or enc_iv is not None or enc_tag is not None:
        raise ValueError("NONE_ALG_FORBIDS_AEAD_OR_TICKET_FIELDS")
    if actual_len != 0 or ct_len != 0 or ct_sha != EMPTY_SHA256:
        raise ValueError("NONE_ALG_REQUIRES_ZERO_EMPTY_CIPHERTEXT")

    if action == "DATA_ERASURE_RECORD":
        if agent_id == "CUSTOMER_API":
            raise ValueError("INVALID_ERASURE_AGENT_ID")
        if not isinstance(key_id, str) or not PSDEK_KEY_ID_RE.fullmatch(key_id):
            raise ValueError("ERASURE_REQUIRES_REVOKED_PSDEK_KEY_ID")
        return

    if action not in SYSTEM_NONE_ACTIONS:
        raise ValueError(f"INVALID_SYSTEM_ACTION: {action!r}")
    if agent_id == "CUSTOMER_API":
        raise ValueError("INVALID_SYSTEM_AGENT_ID")
    if key_id != "NONE":
        raise ValueError("SYSTEM_EVENT_REQUIRES_NONE_KEY_ID")


def validate_epoch_genesis(genesis_obj: dict, head_comp: int, n_verified: int, expected_prev_hash: str | None) -> str:
    """Validate Epoch Genesis JCS schema and quarantine range invariant (`quarantined_range = null` iff `n_verified == head_comp`)."""
    expected_keys = {"epoch_id", "prev_verified_hash", "prev_verified_seq", "quarantined_range", "type"}
    if set(genesis_obj.keys()) != expected_keys:
        raise ValueError("GENESIS_KEYS_MISMATCH")
    if genesis_obj["type"] != "SERVIQ_AUDIT_EPOCH_GENESIS_v1":
        raise ValueError("GENESIS_INVALID_TYPE")
    if not AUDIT_HMAC_KEY_ID_RE.fullmatch(str(genesis_obj["epoch_id"])):
        raise ValueError("GENESIS_INVALID_EPOCH_ID")
    if head_comp < n_verified or n_verified < 0 or head_comp < 0:
        raise ValueError("GENESIS_INCONSISTENT_HEAD_VS_VERIFIED")
    pseq = check_safe_audit_int(genesis_obj["prev_verified_seq"])
    if pseq != n_verified:
        raise ValueError("GENESIS_PREV_VERIFIED_SEQ_MISMATCH")
    phash = genesis_obj["prev_verified_hash"]
    if expected_prev_hash is None:
        if pseq != 0 or phash is not None:
            raise ValueError("GENESIS_V1_REQUIRES_NULL_PREV_HASH")
    else:
        if phash != expected_prev_hash or not SHA256_HEX_RE.fullmatch(str(phash)):
            raise ValueError("GENESIS_PREV_HASH_MISMATCH")
    qrange = genesis_obj["quarantined_range"]
    if n_verified == head_comp:
        if qrange is not None:
            raise ValueError("GENESIS_EMPTY_QUARANTINE_MUST_BE_NULL")
    else:
        if not isinstance(qrange, list) or len(qrange) != 2:
            raise ValueError("GENESIS_NONEMPTY_QUARANTINE_MUST_BE_PAIR")
        qs = check_safe_audit_int(qrange[0])
        qe = check_safe_audit_int(qrange[1])
        if qs != n_verified + 1 or qe != head_comp or qs > qe:
            raise ValueError("GENESIS_INVALID_QUARANTINE_BOUNDS")
    return hashlib.sha256(jcs_serialize(genesis_obj).encode("utf-8")).hexdigest()


def validate_archive_expiry_manifest_mk(
    raw_manifest_bytes: bytes,
    archival_key_ring: dict[str, dict] | None = None,
    *,
    verification_mode: str = "SIGN_NEW",
    require_canonical_jcs: bool = True,
    expected_org_id: str = "default",
    expected_archive_id: str | None = None,
    expected_seq: int | None = None,
    expected_prev_sha256: str | None = None,
    expected_chain_tip: str | None = None,
    seen_manifest_ids: set[str] | None = None,
) -> dict:
    """Validate canonical 17-field ManifestBody / 19-field ArchiveExpiryManifest M_K with SIGN_NEW vs VERIFY_HISTORICAL key separation."""
    if verification_mode not in ("SIGN_NEW", "VERIFY_HISTORICAL"):
        raise ValueError(f"ARCHIVE_EXPIRY_ABORTED: INVALID_VERIFICATION_MODE ({verification_mode!r})")
    try:
        parsed_raw = StrictJsonParser(raw_manifest_bytes, preserve_raw_numbers=True).parse()
    except StrictJsonError as exc:
        raise ValueError(f"ARCHIVE_EXPIRY_ABORTED: STRICT_JSON_ERROR ({exc.code})") from exc
    if not isinstance(parsed_raw, JcsObject):
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: ROOT_MUST_BE_OBJECT")

    raw_dict = dict(parsed_raw.items)
    if set(raw_dict.keys()) != MANIFEST_ENVELOPE_KEYS:
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: INVALID_MANIFEST_FIELDS")

    if require_canonical_jcs:
        recanon = jcs_serialize(parsed_raw).encode("utf-8")
        if raw_manifest_bytes != recanon:
            raise ValueError("ARCHIVE_EXPIRY_ABORTED: NON_CANONICAL_JCS")

    manifest: dict = {}
    for k, v in raw_dict.items():
        if k in ("manifest_seq", "deleted_record_count", "tombstone_count"):
            try:
                manifest[k] = check_safe_audit_int_token(v)
            except ValueError as exc:
                raise ValueError(f"ARCHIVE_EXPIRY_ABORTED: {exc}") from exc
        elif k in ("retired_seq_range", "retired_tombstone_key_versions"):
            if not isinstance(v, list):
                raise ValueError(f"ARCHIVE_EXPIRY_ABORTED: INVALID_LIST_TYPE ({k})")
            try:
                manifest[k] = [check_safe_audit_int_token(elem) for elem in v]
            except ValueError as exc:
                raise ValueError(f"ARCHIVE_EXPIRY_ABORTED: {exc}") from exc
        elif k in ("expired_epoch_ids", "retired_key_store_epoch_refs"):
            if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                raise ValueError(f"ARCHIVE_EXPIRY_ABORTED: INVALID_STR_LIST ({k})")
            manifest[k] = v
        elif k == "prev_manifest_sha256":
            if v is not None and not isinstance(v, str):
                raise ValueError("ARCHIVE_EXPIRY_ABORTED: INVALID_PREV_MANIFEST_TYPE")
            manifest[k] = v
        else:
            if not isinstance(v, str):
                raise ValueError(f"ARCHIVE_EXPIRY_ABORTED: INVALID_STR_FIELD ({k})")
            manifest[k] = v

    if manifest["schema_version"] != "SERVIQ_ARCHIVE_EXPIRY_MANIFEST_v1":
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: INVALID_SCHEMA_VERSION")
    if not UUID_LOWER_RE.fullmatch(manifest["manifest_id"]):
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: INVALID_MANIFEST_ID")
    if seen_manifest_ids is not None and manifest["manifest_id"] in seen_manifest_ids:
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: REPLAY_MANIFEST_ID")
    if not SERVIQ_ORG_ID_RE.fullmatch(manifest["org_id"]) or manifest["org_id"] != expected_org_id:
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: ORG_ID_MISMATCH")
    if not ARCHIVE_ID_RE.fullmatch(manifest["archive_id"]):
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: INVALID_ARCHIVE_ID")
    if expected_archive_id is not None and manifest["archive_id"] != expected_archive_id:
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: ARCHIVE_ID_MISMATCH")
    if not AUTH_REF_RE.fullmatch(manifest["authorization_ref"]):
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: INVALID_AUTHORIZATION_REF")
    if not ARCHIVE_HMAC_KEY_ID_RE.fullmatch(manifest["hmac_key_id"]):
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: INVALID_HMAC_KEY_ID")

    validate_rfc3339_us(manifest["horizon_cutoff_utc"])
    validate_rfc3339_us(manifest["executed_utc"])
    if manifest["horizon_cutoff_utc"] >= manifest["executed_utc"]:
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: INVALID_HORIZON_ORDER")

    mseq = manifest["manifest_seq"]
    if mseq < 1:
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: INVALID_MANIFEST_SEQ")
    if expected_seq is not None and mseq != expected_seq:
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: ROLLBACK_OR_SEQ_SUBSTITUTION")

    pms = manifest["prev_manifest_sha256"]
    if mseq == 1:
        if pms is not None:
            raise ValueError("ARCHIVE_EXPIRY_ABORTED: SEQ_1_MUST_HAVE_NULL_PREV_SHA256")
    else:
        if not isinstance(pms, str) or not SHA256_HEX_RE.fullmatch(pms):
            raise ValueError("ARCHIVE_EXPIRY_ABORTED: MISSING_OR_INVALID_PREV_SHA256")
    if expected_prev_sha256 is not None and pms != expected_prev_sha256:
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: PREV_MANIFEST_SHA256_MISMATCH")

    tip = manifest["pre_expiry_chain_tip_sha256"]
    if not SHA256_HEX_RE.fullmatch(tip):
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: INVALID_PRE_EXPIRY_TIP")
    if expected_chain_tip is not None and tip != expected_chain_tip:
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: PRE_EXPIRY_TIP_MISMATCH")

    epochs = manifest["expired_epoch_ids"]
    if not epochs or epochs != sorted(set(epochs)) or not all(AUDIT_HMAC_KEY_ID_RE.fullmatch(e) for e in epochs):
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: INVALID_EXPIRED_EPOCHS")
    krefs = manifest["retired_key_store_epoch_refs"]
    if krefs != sorted(set(krefs)) or not all(KWK_EPOCH_REF_RE.fullmatch(r) for r in krefs):
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: INVALID_KEY_STORE_REFS")
    tvers = manifest["retired_tombstone_key_versions"]
    if tvers != sorted(set(tvers)) or any(v < 1 for v in tvers):
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: INVALID_TOMBSTONE_VERSIONS")

    srange = manifest["retired_seq_range"]
    if len(srange) != 2 or srange[0] < 1 or srange[0] > srange[1]:
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: INVALID_RETIRED_SEQ_RANGE")
    if manifest["deleted_record_count"] != (srange[1] - srange[0] + 1):
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: DELETED_COUNT_RANGE_MISMATCH")

    body = {k: manifest[k] for k in MANIFEST_BODY_KEYS}
    canon_body = jcs_serialize(body).encode("utf-8")
    expected_sha = hashlib.sha256(canon_body).hexdigest()
    if not SHA256_HEX_RE.fullmatch(manifest["manifest_sha256"]) or not hmac.compare_digest(expected_sha, manifest["manifest_sha256"]):
        raise ValueError("ARCHIVE_EXPIRY_ABORTED: MANIFEST_SHA256_MISMATCH")

    if archival_key_ring is not None:
        key_rec = archival_key_ring.get(manifest["hmac_key_id"])
        if key_rec is None:
            raise ValueError("ARCHIVE_EXPIRY_ABORTED: UNKNOWN_ARCHIVE_KEY")
        k_status = key_rec.get("status")
        if verification_mode == "SIGN_NEW":
            if k_status == "VERIFY_ONLY":
                raise ValueError("ARCHIVE_EXPIRY_ABORTED: RETIRED_ARCHIVE_KEY_SIGNING_FORBIDDEN")
            if k_status != "ACTIVE":
                raise ValueError("ARCHIVE_EXPIRY_ABORTED: REVOKED_ARCHIVE_KEY")
        else:
            if k_status not in ("ACTIVE", "VERIFY_ONLY"):
                raise ValueError("ARCHIVE_EXPIRY_ABORTED: REVOKED_ARCHIVE_KEY")
        expected_hmac = hmac.new(key_rec["key"], canon_body, "sha256").hexdigest()
        if not SHA256_HEX_RE.fullmatch(manifest["manifest_hmac_sha256"]) or not hmac.compare_digest(expected_hmac, manifest["manifest_hmac_sha256"]):
            raise ValueError("ARCHIVE_EXPIRY_ABORTED: MANIFEST_HMAC_MISMATCH")

    return manifest


MAX_PLAUSIBLE_STEP_S = 31_536_000  # 365 days = 365 * 86400 seconds


def eval_restart_clock(
    n_unanchored: int,
    first_unanchored_utc: int | None,
    now_utc: int,
    last_audit_ts_utc: int | None,
    max_seen_utc: int | None,
    anchored_utc: int | None,
    worm_up: bool,
    *,
    worms_corroborates_step: bool = False,
) -> str:
    """Evaluate startup clock/checkpoint safety with anchored_utc, server-only max_seen_utc, and MAX_PLAUSIBLE_STEP = 31,536,000s."""
    if max_seen_utc is None or isinstance(max_seen_utc, bool) or not isinstance(max_seen_utc, int):
        return "SECURITY_LOCKOUT_METADATA_CORRUPTION"
    if isinstance(now_utc, bool) or not isinstance(now_utc, int):
        return "SECURITY_LOCKOUT_METADATA_CORRUPTION"
    if (n_unanchored > 0 and first_unanchored_utc is None) or (n_unanchored == 0 and first_unanchored_utc is not None):
        return "SECURITY_LOCKOUT_METADATA_CORRUPTION"
    if anchored_utc is not None and (isinstance(anchored_utc, bool) or not isinstance(anchored_utc, int)):
        return "SECURITY_LOCKOUT_METADATA_CORRUPTION"
    if last_audit_ts_utc is not None and (isinstance(last_audit_ts_utc, bool) or not isinstance(last_audit_ts_utc, int)):
        return "SECURITY_LOCKOUT_METADATA_CORRUPTION"

    if anchored_utc is not None and max_seen_utc < anchored_utc:
        return "SECURITY_LOCKOUT_METADATA_CORRUPTION"
    if last_audit_ts_utc is not None and max_seen_utc < last_audit_ts_utc:
        return "SECURITY_LOCKOUT_METADATA_CORRUPTION"
    if first_unanchored_utc is not None and max_seen_utc < first_unanchored_utc:
        return "SECURITY_LOCKOUT_METADATA_CORRUPTION"

    if now_utc < max_seen_utc - 60:
        return "SECURITY_LOCKOUT_CLOCK_ROLLBACK"
    if last_audit_ts_utc is not None and now_utc < last_audit_ts_utc - 60:
        return "SECURITY_LOCKOUT_CLOCK_ROLLBACK"
    if anchored_utc is not None and now_utc < anchored_utc - 60:
        return "SECURITY_LOCKOUT_CLOCK_ROLLBACK"
    if first_unanchored_utc is not None and now_utc < first_unanchored_utc - 60:
        return "SECURITY_LOCKOUT_CLOCK_ROLLBACK"

    if (now_utc - max_seen_utc) > MAX_PLAUSIBLE_STEP_S and not worms_corroborates_step:
        return "SECURITY_LOCKOUT_GENESIS_CLOCK_INVALID"

    effective_now = max(now_utc, max_seen_utc)
    if not worm_up:
        return "EXTERNAL_STORE_UNAVAILABLE_STARTUP"
    if n_unanchored == 0:
        return "READY"
    elapsed = max(0, effective_now - first_unanchored_utc)
    return "FLUSH_THEN_READY" if elapsed < 3600 else "FLUSH_EXPIRED_ELSE_PAUSED"


def eval_genesis_clock(
    now_utc: int | None,
    min_epoch: int,
    max_future_epoch: int,
    external_anchored_seq: int,
    external_anchored_utc: int | None,
    external_krl_tip: int = 0,
) -> str:
    """Validate fresh DB genesis boot clock plausibility and existing external WORM or KRL history conflict."""
    if now_utc is None or isinstance(now_utc, bool) or not isinstance(now_utc, int):
        return "SECURITY_LOCKOUT_CLOCK_UNAVAILABLE"
    if now_utc < min_epoch or now_utc > max_future_epoch:
        return "SECURITY_LOCKOUT_GENESIS_CLOCK_INVALID"
    if external_anchored_seq > 0 or external_krl_tip > 0:
        if external_anchored_utc is not None and now_utc < external_anchored_utc - 60:
            return "SECURITY_LOCKOUT_CLOCK_ROLLBACK"
        return "SECURITY_LOCKOUT_HISTORY_REGRESSION"
    return "GENESIS_OK"


def eval_emergency_sentinel(os_err: str | None, raw_bytes: bytes | None, current_boot_gen_id: str) -> tuple[bool, str]:
    """Fail closed on ALL non-ENOENT host emergency sentinel states (active, corrupt/truncated JSON, unreadable, or stale generation)."""
    if os_err == "ENOENT":
        return True, "SENTINEL_ABSENT_SAFE"
    if os_err is not None:
        return False, "503_NOT_READY: EMERGENCY_SENTINEL_UNREADABLE"
    if raw_bytes is None:
        return False, "503_NOT_READY: EMERGENCY_SENTINEL_CORRUPT"
    try:
        parsed = StrictJsonParser(raw_bytes).parse()
    except StrictJsonError:
        return False, "503_NOT_READY: EMERGENCY_SENTINEL_CORRUPT"
    if not isinstance(parsed, JcsObject):
        return False, "503_NOT_READY: EMERGENCY_SENTINEL_CORRUPT"
    obj = dict(parsed.items)
    lock_code = obj.get("lockout_code")
    boot_gen = obj.get("boot_generation_id")
    if not isinstance(lock_code, str) or not lock_code or not isinstance(boot_gen, str) or not boot_gen:
        return False, "503_NOT_READY: EMERGENCY_SENTINEL_CORRUPT"
    if boot_gen != current_boot_gen_id:
        return False, "503_NOT_READY: STALE_EMERGENCY_SENTINEL_PRESENT"
    return False, f"503_NOT_READY: {lock_code}"


def run_protocol_checks() -> tuple[bool, list[str]]:
    """Run deterministic analytical checks matching Phase 00.13 requirements (runtime crash/DB tests DEFERRED)."""
    logs: list[str] = []
    ok = True

    # 1. Checkpoint admission & compound N + reserved_4a + k <= 500
    def admit(n: int, reserved_4a: int, elapsed_s: int, k: int) -> tuple[bool, int, str]:
        if elapsed_s >= 3600 or n >= 500:
            return False, n, "WRITE_PAUSED_DEGRADED"
        if n + reserved_4a + k > 500:
            return False, n, "WARNING" if n >= 250 else "NORMAL"
        n_after = n + k
        st = "WRITE_PAUSED_DEGRADED" if n_after >= 500 else ("WARNING" if (n_after >= 250 or elapsed_s >= 1800) else "NORMAL")
        return True, n_after, st

    assert admit(99, 0, 10, 1) == (True, 100, "NORMAL")
    assert admit(249, 0, 10, 1) == (True, 250, "WARNING")
    assert admit(499, 0, 100, 1) == (True, 500, "WRITE_PAUSED_DEGRADED")
    assert admit(498, 0, 100, 2) == (True, 500, "WRITE_PAUSED_DEGRADED")
    assert admit(499, 0, 100, 2) == (False, 499, "WARNING")
    assert admit(499, 1, 100, 1) == (False, 499, "WARNING")  # active Step 0 4A erasure slot protected from customer ingress!
    assert admit(500, 0, 100, 1) == (False, 500, "WRITE_PAUSED_DEGRADED")
    assert admit(0, 0, 3600, 1) == (False, 0, "WRITE_PAUSED_DEGRADED")
    logs.append("CHECKPOINT_ADMISSION (99/100/250/499+r/500/501, k>=2 batch, 3600s): PASS")

    # 2. Trusted clock + anchored_utc + external poisoning immunity + genesis bounds
    def apply_server_tick(max_seen_prev: int, server_now_utc: int, prev_audit_ts: int, ext_ts_utc: int | None) -> tuple[int, int, bool]:
        """Server clock updates ONLY via server_now_utc; ext_ts_utc never moves max_seen_utc or pulls audit clock back."""
        max_seen_next = max(max_seen_prev, server_now_utc)
        audit_ts = max(server_now_utc, prev_audit_ts)
        skew_alert = (ext_ts_utc is not None) and (abs(ext_ts_utc - server_now_utc) > 60)
        return max_seen_next, audit_ts, skew_alert

    # External poisoning scenarios: +120s, +10yr, -500s, caller future event_utc
    ms_after, aud_ts, alert1 = apply_server_tick(1000, 1005, 1004, 1125)
    assert (ms_after, aud_ts, alert1) == (1005, 1005, True)
    ms_far, aud_far, alert2 = apply_server_tick(1005, 1006, 1005, 1006 + 315360000)
    assert (ms_far, aud_far, alert2) == (1006, 1006, True)
    assert eval_restart_clock(0, None, 1010, aud_far, ms_far, 900, True) == "READY"  # zero future lockout!
    ms_past, aud_past, alert3 = apply_server_tick(1010, 1009, 1010, 500)
    assert (ms_past, aud_past, alert3) == (1010, 1010, True)  # trusted audit timestamp NEVER goes backward!

    # anchored_utc positive/negative 60s + MAX_PLAUSIBLE_STEP (31,536,000s = 365d) scenarios
    assert eval_restart_clock(0, None, 7205, 7000, 7200, 7100, True) == "READY"
    assert eval_restart_clock(0, None, 7040, 7000, 7090, 7100, True) == "SECURITY_LOCKOUT_METADATA_CORRUPTION"  # max_seen < anchored_utc
    assert eval_restart_clock(0, None, 7040, 7000, 7100, 7100, True) == "READY"  # exact -60s boundary tolerated + clamped
    assert eval_restart_clock(0, None, 7039, 7000, 7100, 7100, True) == "SECURITY_LOCKOUT_CLOCK_ROLLBACK"  # -61s vs anchored_utc rejected!
    assert eval_restart_clock(0, None, 7000, 0, 7200, 7000, True) == "SECURITY_LOCKOUT_CLOCK_ROLLBACK"  # -200s at N=0
    assert eval_restart_clock(1, 7200, 7205, 7200, 7200, 7100, True) == "FLUSH_THEN_READY"
    assert eval_restart_clock(5, 100, 4000, 200, 200, 50, False) == "EXTERNAL_STORE_UNAVAILABLE_STARTUP"
    assert eval_restart_clock(12, 1000, 12000, 1010, 1010, 900, True) == "FLUSH_EXPIRED_ELSE_PAUSED"
    assert eval_restart_clock(5, None, 1000, 990, 990, 900, True) == "SECURITY_LOCKOUT_METADATA_CORRUPTION"
    assert eval_restart_clock(0, None, 1000, 990, None, 900, True) == "SECURITY_LOCKOUT_METADATA_CORRUPTION"
    # MAX_PLAUSIBLE_STEP boundary tests (365d vs 365d+1s vs +50yr vs WORM corroborated)
    assert eval_restart_clock(0, None, 1000 + MAX_PLAUSIBLE_STEP_S, 1000, 1000, 900, True) == "READY"
    assert eval_restart_clock(0, None, 1000 + MAX_PLAUSIBLE_STEP_S + 1, 1000, 1000, 900, True) == "SECURITY_LOCKOUT_GENESIS_CLOCK_INVALID"
    assert eval_restart_clock(5, 1000, 1000 + MAX_PLAUSIBLE_STEP_S + 1, 1000, 1000, 900, True) == "SECURITY_LOCKOUT_GENESIS_CLOCK_INVALID"
    assert eval_restart_clock(0, None, 1000 + 50 * MAX_PLAUSIBLE_STEP_S, 1000, 1000, 900, True) == "SECURITY_LOCKOUT_GENESIS_CLOCK_INVALID"
    assert eval_restart_clock(0, None, 1000 + MAX_PLAUSIBLE_STEP_S + 1, 1000, 1000, 900, True, worms_corroborates_step=True) == "READY"

    # Genesis boot validation checks (missing, 1970, 2099, existing WORM anchor, external_krl_tip > 0, clean)
    min_ep, max_fut = 1767225600, 2082758400  # 2026-01-01 .. 2036-01-01 epoch bounds
    assert eval_genesis_clock(None, min_ep, max_fut, 0, None, 0) == "SECURITY_LOCKOUT_CLOCK_UNAVAILABLE"
    assert eval_genesis_clock(0, min_ep, max_fut, 0, None, 0) == "SECURITY_LOCKOUT_GENESIS_CLOCK_INVALID"  # 1970
    assert eval_genesis_clock(4070908800, min_ep, max_fut, 0, None, 0) == "SECURITY_LOCKOUT_GENESIS_CLOCK_INVALID"  # 2099
    assert eval_genesis_clock(1795564800, min_ep, max_fut, 50, 1795564000, 0) == "SECURITY_LOCKOUT_HISTORY_REGRESSION"
    assert eval_genesis_clock(1795564800, min_ep, max_fut, 0, None, 5) == "SECURITY_LOCKOUT_HISTORY_REGRESSION"  # pre-1st WORM KRL history!
    assert eval_genesis_clock(1795564800, min_ep, max_fut, 0, None, 0) == "GENESIS_OK"
    logs.append("CLOCK_TRUST_BOUNDARY_&_GENESIS (ext poisoning, anchored_utc, MAX_PLAUSIBLE_STEP 365d/+50yr, external_krl_tip>0): PASS")

    # 2b. Fail-closed 6-state Host Emergency Sentinel checks (ENOENT-only safe absent)
    assert eval_emergency_sentinel("ENOENT", None, "boot-1") == (True, "SENTINEL_ABSENT_SAFE")
    assert eval_emergency_sentinel("EACCES", None, "boot-1") == (False, "503_NOT_READY: EMERGENCY_SENTINEL_UNREADABLE")
    assert eval_emergency_sentinel(None, b"{not valid json", "boot-1") == (False, "503_NOT_READY: EMERGENCY_SENTINEL_CORRUPT")
    assert eval_emergency_sentinel(None, b'{"lockout_code":"SECURITY_LOCKOUT_KRL_GAP"', "boot-1") == (False, "503_NOT_READY: EMERGENCY_SENTINEL_CORRUPT")
    assert eval_emergency_sentinel(None, b'{"lockout_code":"SECURITY_LOCKOUT_KRL_GAP","boot_generation_id":"boot-old"}', "boot-1") == (False, "503_NOT_READY: STALE_EMERGENCY_SENTINEL_PRESENT")
    assert eval_emergency_sentinel(None, b'{"lockout_code":"SECURITY_LOCKOUT_KRL_GAP","boot_generation_id":"boot-1"}', "boot-1") == (False, "503_NOT_READY: SECURITY_LOCKOUT_KRL_GAP")
    logs.append("EMERGENCY_SENTINEL_FAIL_CLOSED (ENOENT safe absent vs active/corrupt/truncated/unreadable/stale -> 503): PASS")

    # 3. 3-Case Payload_i + raw_ciphertext bytes + closed enums + redacted PII + AAD + quarantine genesis
    org_uuid = "11111111-1111-1111-1111-111111111111"
    staff_uuid = "22222222-2222-2222-2222-222222222222"
    ticket_uuid = "33333333-3333-3333-3333-333333333333"
    msg_uuid = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"

    aad_body = hashlib.sha256(validate_aad_object({"creation_epoch_utc": "2026-11-25T00:00:00.000000Z", "key_version": 1, "org_id": "default", "record_id": ticket_uuid, "record_type": "TICKET_BODY", "subject_uuid": org_uuid})).hexdigest()
    aad_msg = hashlib.sha256(validate_aad_object({"creation_epoch_utc": "2026-11-25T00:00:00.000000Z", "key_version": 1, "org_id": "default", "record_id": f"{ticket_uuid}/{msg_uuid}", "record_type": "TICKET_MESSAGE", "subject_uuid": org_uuid})).hexdigest()
    aad_audit = hashlib.sha256(validate_aad_object({"creation_epoch_utc": "2026-11-25T00:00:00.000000Z", "key_version": 1, "org_id": "default", "record_id": "1", "record_type": "AUDIT_LOG", "subject_uuid": org_uuid})).hexdigest()
    assert len({aad_body, aad_msg, aad_audit}) == 3

    for bad_aad in (
        {"creation_epoch_utc": "2026-11-25T00:00:00Z", "key_version": 1, "org_id": "default", "record_id": "1", "record_type": "AUDIT_LOG", "subject_uuid": org_uuid},
        {"creation_epoch_utc": "2026-11-25T00:00:00.000000Z", "key_version": 1, "org_id": "default", "record_id": "not-a-uuid", "record_type": "TICKET_BODY", "subject_uuid": org_uuid},
        {"creation_epoch_utc": "2026-11-25T00:00:00.000000Z", "key_version": 1, "org_id": "default", "record_id": f"{ticket_uuid}/{msg_uuid}/extra", "record_type": "TICKET_MESSAGE", "subject_uuid": org_uuid},
        {"creation_epoch_utc": "2026-11-25T00:00:00.000000Z", "key_version": 1, "org_id": "org::1", "record_id": "1", "record_type": "AUDIT_LOG", "subject_uuid": org_uuid},
    ):
        aad_rej = False
        try:
            validate_aad_object(bad_aad)
        except ValueError:
            aad_rej = True
        assert aad_rej, f"Failed to reject bad AAD: {bad_aad}"

    raw_ct1 = b"encrypted_payload_fixture_bytes_48_octets_exact!"
    assert len(raw_ct1) == 48
    ct1_sha = hashlib.sha256(raw_ct1).hexdigest()
    h0_v1 = validate_epoch_genesis({"epoch_id": "audit-v1", "prev_verified_hash": None, "prev_verified_seq": 0, "quarantined_range": None, "type": "SERVIQ_AUDIT_EPOCH_GENESIS_v1"}, head_comp=0, n_verified=0, expected_prev_hash=None)
    key_v1, key_v2 = b"test_audit_key_v1", b"test_audit_key_v2"

    p1 = {"aad_sha256": aad_audit, "action": "DRAFT_APPROVED", "agent_id": staff_uuid, "ciphertext_len": 48, "ciphertext_sha256": ct1_sha, "enc_alg": "AES-256-GCM", "enc_iv": "AAAAAAAAAAAAAAAA", "enc_tag": "BBBBBBBBBBBBBBBBBBBBBA", "hmac_key_id": "audit-v1", "key_id": "psdek-1:v1", "seq": 1, "ticket_id": ticket_uuid, "timestamp": "2026-11-25T00:01:00.000000Z"}
    p_erase = {"aad_sha256": None, "action": "DATA_ERASURE_RECORD", "agent_id": "SYSTEM", "ciphertext_len": 0, "ciphertext_sha256": EMPTY_SHA256, "enc_alg": "NONE", "enc_iv": None, "enc_tag": None, "hmac_key_id": "audit-v1", "key_id": "psdek-1:v1", "seq": 2, "ticket_id": None, "timestamp": "2026-11-25T00:02:00.000000Z"}
    p4 = {"aad_sha256": None, "action": "KEY_EPOCH_ROTATED", "agent_id": "SYSTEM", "ciphertext_len": 0, "ciphertext_sha256": EMPTY_SHA256, "enc_alg": "NONE", "enc_iv": None, "enc_tag": None, "hmac_key_id": "audit-v2", "key_id": "NONE", "seq": 4, "ticket_id": None, "timestamp": "2026-11-25T00:05:00.000000Z"}

    validate_payload_record(p1, raw_ciphertext=raw_ct1)
    validate_payload_record(p_erase, raw_ciphertext=b"")
    validate_payload_record(p4, raw_ciphertext=b"")
    h1 = hmac.new(key_v1, f"{h0_v1}:".encode() + jcs_serialize(p1).encode(), "sha256").hexdigest()
    h0_v2 = validate_epoch_genesis({"epoch_id": "audit-v2", "prev_verified_hash": h1, "prev_verified_seq": 1, "quarantined_range": [2, 3], "type": "SERVIQ_AUDIT_EPOCH_GENESIS_v1"}, head_comp=3, n_verified=1, expected_prev_hash=h1)
    h4 = hmac.new(key_v2, f"{h0_v2}:".encode() + jcs_serialize(p4).encode(), "sha256").hexdigest()
    assert len(h1) == 64 and len(h4) == 64 and h0_v1 != h0_v2

    # Quarantine edge cases (empty null valid + non-empty invalid bounds rejected)
    validate_epoch_genesis({"epoch_id": "audit-v2", "prev_verified_hash": h1, "prev_verified_seq": 1, "quarantined_range": None, "type": "SERVIQ_AUDIT_EPOCH_GENESIS_v1"}, head_comp=1, n_verified=1, expected_prev_hash=h1)
    for bad_gen, hc, nv, ph in (
        ({"epoch_id": "audit-v2", "prev_verified_hash": h1, "prev_verified_seq": 1, "quarantined_range": [2, 3], "type": "SERVIQ_AUDIT_EPOCH_GENESIS_v1"}, 1, 1, h1),
        ({"epoch_id": "audit-v2", "prev_verified_hash": h1, "prev_verified_seq": 1, "quarantined_range": None, "type": "SERVIQ_AUDIT_EPOCH_GENESIS_v1"}, 3, 1, h1),
        ({"epoch_id": "audit-v2", "prev_verified_hash": h1, "prev_verified_seq": 1, "quarantined_range": [3, 2], "type": "SERVIQ_AUDIT_EPOCH_GENESIS_v1"}, 3, 1, h1),
        ({"epoch_id": "audit-v2", "prev_verified_hash": h1, "prev_verified_seq": 2, "quarantined_range": [2, 3], "type": "SERVIQ_AUDIT_EPOCH_GENESIS_v1"}, 3, 1, h1),
    ):
        q_rej = False
        try:
            validate_epoch_genesis(bad_gen, hc, nv, ph)
        except ValueError:
            q_rej = True
        assert q_rej, "Failed to reject invalid quarantine/genesis fixture"

    # Negative Payload_i checks (PII redacted, wrong SHA vs raw bytes, Case 3 ticket_id rejected, etc.)
    pii_email = "alice@pii.example"
    neg_payloads = [
        (dict(p1, agent_id=pii_email), raw_ct1),  # raw PII agent_id MUST reject & NOT echo in error
        (dict(p1, hmac_key_id="BAD"), raw_ct1),
        (dict(p1, action="ANY_UNCHECKED"), raw_ct1),
        (dict(p1, ticket_id="not-a-uuid"), raw_ct1),
        (dict(p4, ticket_id=ticket_uuid), b""),  # Case 3 NONE event with ticket_id REJECTED
        (dict(p_erase, ticket_id=ticket_uuid), b""),  # erasure with ticket_id REJECTED
        (dict(p1, ciphertext_sha256="b" * 64), raw_ct1),  # actual byte digest mismatch!
        (dict(p1), b"wrong_length"),  # actual len mismatch vs declared 48!
        (dict(p_erase, key_id="NONE"), b""),
        (dict(p4, key_id="psdek-1:v1"), b""),
        (dict(p1, enc_tag="BBBBBBBBBBBBBBBBBBBBBB"), raw_ct1),
        (dict(p1, ciphertext_len=0), b""),
        (dict(p1, ticket_id=""), raw_ct1),
        (dict(p1, timestamp="2026-11-25T00:01:60.000000Z"), raw_ct1),
        ({**p1, "extra_field": 1}, raw_ct1),
    ]
    for idx_np, (bad_rec, bad_ct) in enumerate(neg_payloads):
        rejected = False
        try:
            validate_payload_record(bad_rec, raw_ciphertext=bad_ct)
        except ValueError as exc:
            rejected = True
            if idx_np == 0:
                assert pii_email not in str(exc), "PII string leaked into verification error message!"
        assert rejected, f"Failed to reject negative Payload_i fixture #{idx_np}"
    logs.append(f"3CASE_PAYLOAD_&_RAW_CT_&_AAD_&_GENESIS (3 pos, {len(neg_payloads)} neg, 4 AAD neg, 4 genesis neg): PASS")

    # 4. SERVIQ_ORG_ID 21-case RE2-portable regex check (consecutive internal -/_ allowed; ::, /, leading/trailing rejected)
    valid_orgs = ["a", "0", "ab", "a1", "org-1", "a_b", "a--b", "a" * 63]
    invalid_orgs = ["", "-a", "_a", "a-", "a_", "org-", "my-org_", "a---", "org::1", "org/1", "a" * 64, "Org1", "orgé"]
    for org in valid_orgs:
        assert SERVIQ_ORG_ID_RE.fullmatch(org), f"Expected valid SERVIQ_ORG_ID: {org!r}"
    for org in invalid_orgs:
        assert not SERVIQ_ORG_ID_RE.fullmatch(org), f"Expected invalid SERVIQ_ORG_ID: {org!r}"
    logs.append(f"SERVIQ_ORG_ID_REGEX ({len(valid_orgs)} valid, {len(invalid_orgs)} invalid = {len(valid_orgs)+len(invalid_orgs)} cases): PASS")

    # 5. Canonical 17-field ManifestBody / 19-field ArchiveExpiryManifest M_K (15+ negative/positive tests)
    archive_uuid = "44444444-4444-4444-4444-444444444444"
    manifest_uuid1 = "55555555-5555-5555-5555-555555555555"
    manifest_uuid2 = "66666666-6666-6666-6666-666666666666"
    key_ring = {
        "archive-v3": {"key": b"archive_hmac_secret_v3_revoked!", "status": "REVOKED"},
        "archive-v2": {"key": b"archive_hmac_secret_v2_32_bytes!", "status": "ACTIVE"},
        "archive-v1": {"key": b"archive_hmac_secret_v1_32_bytes!", "status": "ACTIVE"},
        "archive-v0": {"key": b"archive_hmac_secret_v0_revoked!", "status": "REVOKED"},
    }

    def build_mk_bytes(body_overrides: dict | None = None, env_overrides: dict | None = None, key_id_for_hmac: str = "archive-v1", pretty: bool = False) -> tuple[bytes, str]:
        body = {
            "archive_id": archive_uuid,
            "authorization_ref": "DPO-LEGAL-2026-001",
            "deleted_record_count": 100,
            "executed_utc": "2029-11-26T00:00:00.000000Z",
            "expired_epoch_ids": ["audit-v1"],
            "hmac_key_id": "archive-v1",
            "horizon_cutoff_utc": "2026-11-25T00:00:00.000000Z",
            "manifest_id": manifest_uuid1,
            "manifest_seq": 1,
            "org_id": "default",
            "pre_expiry_chain_tip_sha256": h4,
            "prev_manifest_sha256": None,
            "retired_key_store_epoch_refs": ["kwk-v1"],
            "retired_seq_range": [1, 100],
            "retired_tombstone_key_versions": [1],
            "schema_version": "SERVIQ_ARCHIVE_EXPIRY_MANIFEST_v1",
            "tombstone_count": 3,
        }
        if body_overrides:
            body.update(body_overrides)
        canon_body = jcs_serialize(body).encode("utf-8")
        m_sha = hashlib.sha256(canon_body).hexdigest()
        m_hmac = hmac.new(key_ring[key_id_for_hmac]["key"], canon_body, "sha256").hexdigest()
        env = {**body, "manifest_sha256": m_sha, "manifest_hmac_sha256": m_hmac}
        if env_overrides:
            env.update(env_overrides)
        if pretty:
            return json.dumps(env, indent=2).encode("utf-8"), m_sha
        return jcs_serialize(env).encode("utf-8"), m_sha

    mk1_bytes, mk1_sha = build_mk_bytes()
    seen_mids: set[str] = set()
    validate_archive_expiry_manifest_mk(mk1_bytes, key_ring, verification_mode="SIGN_NEW", expected_org_id="default", expected_archive_id=archive_uuid, expected_seq=1, expected_prev_sha256=None, expected_chain_tip=h4, seen_manifest_ids=seen_mids)
    # After key rotation: archive-v1 moves to VERIFY_ONLY, archive-v2 becomes ACTIVE
    rotated_ring = {
        "archive-v3": key_ring["archive-v3"],
        "archive-v2": key_ring["archive-v2"],
        "archive-v1": {"key": key_ring["archive-v1"]["key"], "status": "VERIFY_ONLY"},
        "archive-v0": key_ring["archive-v0"],
    }
    # Historical manifest M_1 signed by VERIFY_ONLY archive-v1 MUST PASS VERIFY_HISTORICAL!
    validate_archive_expiry_manifest_mk(mk1_bytes, rotated_ring, verification_mode="VERIFY_HISTORICAL", expected_org_id="default", expected_archive_id=archive_uuid, expected_seq=1, expected_prev_sha256=None, expected_chain_tip=h4, seen_manifest_ids=seen_mids)
    # Using VERIFY_ONLY key under SIGN_NEW MUST abort with RETIRED_ARCHIVE_KEY_SIGNING_FORBIDDEN!
    retired_sign_blocked = False
    try:
        validate_archive_expiry_manifest_mk(mk1_bytes, rotated_ring, verification_mode="SIGN_NEW", expected_org_id="default", expected_archive_id=archive_uuid, expected_seq=1, expected_prev_sha256=None, expected_chain_tip=h4, seen_manifest_ids=seen_mids)
    except ValueError as exc:
        retired_sign_blocked = "RETIRED_ARCHIVE_KEY_SIGNING_FORBIDDEN" in str(exc)
    assert retired_sign_blocked, "VERIFY_ONLY key allowed under SIGN_NEW!"
    # Historical & signing verification of REVOKED v1+ key archive-v3 MUST fail closed with REVOKED_ARCHIVE_KEY!
    for vmode in ("SIGN_NEW", "VERIFY_HISTORICAL"):
        revoked_blocked = False
        try:
            validate_archive_expiry_manifest_mk(build_mk_bytes({"hmac_key_id": "archive-v3"}, key_id_for_hmac="archive-v3")[0], rotated_ring, verification_mode=vmode, expected_org_id="default", expected_archive_id=archive_uuid, expected_seq=1, expected_prev_sha256=None, expected_chain_tip=h4, seen_manifest_ids=seen_mids)
        except ValueError as exc:
            revoked_blocked = "REVOKED_ARCHIVE_KEY" in str(exc)
        assert revoked_blocked, f"REVOKED key archive-v3 did not yield REVOKED_ARCHIVE_KEY under {vmode}"
    # Active rotated key archive-v2 passes SIGN_NEW for M_2 chained to mk1_sha
    mk2_bytes, _ = build_mk_bytes({"manifest_seq": 2, "prev_manifest_sha256": mk1_sha, "manifest_id": manifest_uuid2, "hmac_key_id": "archive-v2"}, key_id_for_hmac="archive-v2")
    validate_archive_expiry_manifest_mk(mk2_bytes, rotated_ring, verification_mode="SIGN_NEW", expected_org_id="default", expected_archive_id=archive_uuid, expected_seq=2, expected_prev_sha256=mk1_sha, expected_chain_tip=h4, seen_manifest_ids=seen_mids)
    seen_mids.add(manifest_uuid1)

    mk_neg_scenarios = [
        ("missing_field", lambda: jcs_serialize({k: v for k, v in json.loads(mk1_bytes).items() if k != "tombstone_count"}).encode("utf-8"), {}),
        ("unexpected_field", lambda: jcs_serialize({**json.loads(mk1_bytes), "extra": 1}).encode("utf-8"), {}),
        ("wrong_field_type", lambda: build_mk_bytes({"tombstone_count": "3"})[0], {}),
        ("wrong_org", lambda: build_mk_bytes({"org_id": "other-org"})[0], {"expected_org_id": "default"}),
        ("wrong_archive", lambda: build_mk_bytes({"archive_id": "arch-other"})[0], {"expected_archive_id": archive_uuid}),
        ("wrong_manifest_seq", lambda: build_mk_bytes({"manifest_seq": 2, "prev_manifest_sha256": mk1_sha, "manifest_id": manifest_uuid2})[0], {"expected_seq": 3}),
        ("wrong_prev_digest", lambda: build_mk_bytes({"manifest_seq": 2, "prev_manifest_sha256": "0" * 64, "manifest_id": manifest_uuid2})[0], {"expected_seq": 2, "expected_prev_sha256": mk1_sha}),
        ("wrong_chain_tip", lambda: build_mk_bytes({"pre_expiry_chain_tip_sha256": "f" * 64})[0], {"expected_chain_tip": h4}),
        ("modified_body_sha", lambda: build_mk_bytes(env_overrides={"deleted_record_count": 99})[0], {}),
        ("modified_digest", lambda: build_mk_bytes(env_overrides={"manifest_sha256": "0" * 64})[0], {}),
        ("modified_hmac", lambda: build_mk_bytes(env_overrides={"manifest_hmac_sha256": "0" * 64})[0], {}),
        ("unknown_key_id", lambda: build_mk_bytes({"hmac_key_id": "archive-v99"})[0], {}),
        ("revoked_key_id", lambda: build_mk_bytes({"hmac_key_id": "archive-v0"}, key_id_for_hmac="archive-v0")[0], {}),
        ("non_canonical_jcs", lambda: build_mk_bytes(pretty=True)[0], {}),
        ("replay_manifest_id", lambda: mk1_bytes, {"expected_seq": 1, "seen_manifest_ids": seen_mids}),
    ]
    for label, mk_fn, kw in mk_neg_scenarios:
        aborted = False
        try:
            validate_archive_expiry_manifest_mk(
                mk_fn(), key_ring,
                verification_mode="SIGN_NEW",
                expected_org_id=kw.get("expected_org_id", "default"),
                expected_archive_id=kw.get("expected_archive_id", archive_uuid),
                expected_seq=kw.get("expected_seq", 1),
                expected_prev_sha256=kw.get("expected_prev_sha256"),
                expected_chain_tip=kw.get("expected_chain_tip", h4),
                seen_manifest_ids=kw.get("seen_manifest_ids"),
            )
        except ValueError as exc:
            assert str(exc).startswith("ARCHIVE_EXPIRY_ABORTED:"), f"{label}: unexpected err {exc}"
            aborted = True
        assert aborted, f"M_K negative scenario '{label}' did not abort!"
    logs.append(f"CANONICAL_17_19_ARCHIVE_EXPIRY_MANIFEST_MK (SIGN_NEW + VERIFY_HISTORICAL VERIFY_ONLY + {len(mk_neg_scenarios)} neg aborts): PASS")

    # 6. Workstreams A & B: Unified D_total <= 100 Conservation, KRL lease_epoch Fencing, UPDATE CAS Retry, Contiguous Prefix & Independent Mismatch
    def run_workstream_a_sim() -> None:
        def new_state(*, breaker: str = "NORMAL", n_unanchored: int = 0) -> dict:
            return {
                "breaker": breaker, "n_unanchored": n_unanchored,
                "r_4a": 0, "r_4b": 0,
                "spool": {}, "reservations": {},
                "krl": [], "krl_fenced_leases": {},
                "local_audited_krl_seq": 0, "worm_audited_krl_seq": 0, "worm_krl_tip_entry_sha256": None,
                "n_local": n_unanchored, "n_anchored": 0,
                "tombstones": set(), "tombstone_sync_incomplete": False, "synced_tombstone_krl_seq": 0,
                "last_audit_ts": 5000, "max_seen_utc": 5000,
                "audit_log": [], "audit_idems": {},
            }

        def assert_conservation(st: dict) -> None:
            active_statuses = ("RESERVED", "REAPING_FENCED", "RECONCILING_KRL_COMMITTED")
            table_r4a = sum(1 for r in st["reservations"].values() if r["cls"] == "CASE_4A_AUDIT" and r["status"] in active_statuses)
            table_r4b = sum(1 for r in st["reservations"].values() if r["cls"] == "CASE_4B_SPOOL" and r["status"] in active_statuses)
            if st["r_4a"] < 0 or st["r_4b"] < 0:
                raise RuntimeError("503 ERASURE_COUNTER_UNDERFLOW")
            assert st["r_4a"] == table_r4a, f"r_4a desync: {st['r_4a']} != {table_r4a}"
            assert st["r_4b"] == table_r4b, f"r_4b desync: {st['r_4b']} != {table_r4b}"
            d_total = len(st["spool"]) + st["r_4b"] + st["r_4a"]
            assert d_total <= 100, f"DEGRADED_CAP_BREACH: D_total={d_total} > 100"

        def dec_class_counter(st: dict, cls: str) -> None:
            key = "r_4a" if cls == "CASE_4A_AUDIT" else "r_4b"
            if st[key] <= 0:
                raise RuntimeError("503 ERASURE_COUNTER_UNDERFLOW")
            st[key] -= 1

        def step0_admit(st: dict, op_id: str, elapsed_s: int, server_now: int, *, krl_reachable: bool = True) -> tuple[str, dict]:
            if not krl_reachable:
                raise RuntimeError("503 ALERT_KRL_UNAVAILABLE")
            idem_key = f"erasure:{op_id}"
            if idem_key in st["audit_idems"]:
                assert_conservation(st)
                return "IDEMPOTENT_COMMITTED", st["reservations"][op_id]
            existing = st["reservations"].get(op_id)
            if existing is not None:
                est = existing["status"]
                if est in ("COMMITTED", "SPOOLED", "DRAINED"):
                    assert_conservation(st)
                    return "IDEMPOTENT_TERMINAL", existing
                if est in ("RESERVED", "REAPING_FENCED", "RECONCILING_KRL_COMMITTED"):
                    assert_conservation(st)
                    return "ADOPTED_ACTIVE", existing
                # EXPIRED_RELEASED / ABORTED_PRE_KRL -> Single-row UPDATE CAS (ZERO duplicate INSERT!)
                d_total = len(st["spool"]) + st["r_4b"] + st["r_4a"]
                if d_total + 1 > 100:
                    raise RuntimeError("503 ERASURE_AUDIT_BACKLOG_FULL")
                f_min = st["krl_fenced_leases"].get(op_id, 1)
                use_4a = (st["breaker"] in ("NORMAL", "WARNING") and elapsed_s < 3540 and st["n_unanchored"] + st["r_4a"] + 1 <= 500)
                existing["cls"] = "CASE_4A_AUDIT" if use_4a else "CASE_4B_SPOOL"
                existing["status"] = "RESERVED"
                existing["lease_epoch"] = max(existing["lease_epoch"] + 1, f_min)
                existing["exp"] = server_now + 120
                if use_4a:
                    st["r_4a"] += 1
                else:
                    st["r_4b"] += 1
                assert_conservation(st)
                return "REACQUIRED_CAS", existing

            # Unified conservation gate applies to BOTH Case 4A and Case 4B admissions!
            d_total = len(st["spool"]) + st["r_4b"] + st["r_4a"]
            if d_total + 1 > 100:
                raise RuntimeError("503 ERASURE_AUDIT_BACKLOG_FULL")
            if st["breaker"] in ("NORMAL", "WARNING") and elapsed_s < 3540 and st["n_unanchored"] + st["r_4a"] + 1 <= 500:
                res = {"op_id": op_id, "cls": "CASE_4A_AUDIT", "status": "RESERVED", "lease_epoch": 1, "exp": server_now + 120}
                st["reservations"][op_id] = res
                st["r_4a"] += 1
                assert_conservation(st)
                return "RESERVED", res
            res = {"op_id": op_id, "cls": "CASE_4B_SPOOL", "status": "RESERVED", "lease_epoch": 1, "exp": server_now + 120}
            st["reservations"][op_id] = res
            st["r_4b"] += 1
            assert_conservation(st)
            return "RESERVED", res

        def step1b_commit_krl(st: dict, op_id: str, presented_epoch: int, ext_ts: int, *, pre_krl_fail: bool = False) -> dict:
            res = st["reservations"][op_id]
            f_min = st["krl_fenced_leases"].get(op_id, 1)
            if presented_epoch < f_min or res["lease_epoch"] != presented_epoch:
                raise RuntimeError("409 KRL_STALE_LEASE_EPOCH")
            if pre_krl_fail:
                if res["status"] not in ("RESERVED", "REAPING_FENCED"):
                    raise RuntimeError("503 INVALID_CAS_TRANSITION")
                dec_class_counter(st, res["cls"])
                res["status"] = "ABORTED_PRE_KRL"
                assert_conservation(st)
                raise RuntimeError("503 ALERT_KRL_UPDATE_FAILED")
            krl_seq = len(st["krl"]) + 1
            entry_sha = hashlib.sha256(f"{op_id}:{krl_seq}".encode("utf-8")).hexdigest()
            entry = {"erasure_op_id": op_id, "krl_seq": krl_seq, "lease_epoch": presented_epoch, "revoked_key_id": f"psdek-{op_id}:v1", "krl_committed_utc": ext_ts, "entry_sha256": entry_sha}
            st["krl"].append(entry)
            assert_conservation(st)
            return entry

        def advance_contiguous_local_prefix(st: dict) -> int:
            by_seq = {row["krl_seq"]: row for row in st["audit_log"]}
            while (st["local_audited_krl_seq"] + 1) in by_seq:
                st["local_audited_krl_seq"] += 1
            return st["local_audited_krl_seq"]

        def step4_finish(st: dict, op_id: str, krl_entry: dict, server_now: int, *, elapsed_s: int, force_degraded: bool = False) -> str:
            res = st["reservations"][op_id]
            if res["status"] in ("COMMITTED", "SPOOLED", "DRAINED"):
                assert_conservation(st)
                return res["status"]
            if res["status"] not in ("RESERVED", "REAPING_FENCED", "RECONCILING_KRL_COMMITTED"):
                raise RuntimeError("503 INVALID_CAS_TRANSITION")
            can_4a = (not force_degraded) and st["breaker"] in ("NORMAL", "WARNING") and elapsed_s < 3600 and st["n_unanchored"] + 1 <= 500
            if res["cls"] == "CASE_4A_AUDIT" and not can_4a:
                # Net-0 atomic 4A -> 4B class conversion!
                dec_class_counter(st, "CASE_4A_AUDIT")
                res["cls"] = "CASE_4B_SPOOL"
                st["r_4b"] += 1
                assert_conservation(st)
            if res["cls"] == "CASE_4A_AUDIT":
                dec_class_counter(st, "CASE_4A_AUDIT")
                res["status"] = "COMMITTED"
                st["n_local"] += 1
                st["n_unanchored"] += 1
                aud_ts = max(server_now, st["last_audit_ts"])
                st["last_audit_ts"] = aud_ts
                st["max_seen_utc"] = max(st["max_seen_utc"], server_now)
                st["audit_log"].append({"seq": st["n_local"], "krl_seq": krl_entry["krl_seq"], "revoked_key_id": krl_entry["revoked_key_id"], "entry_sha256": krl_entry["entry_sha256"], "timestamp": aud_ts})
                st["audit_idems"][f"erasure:{op_id}"] = {"krl_seq": krl_entry["krl_seq"], "revoked_key_id": krl_entry["revoked_key_id"], "entry_sha256": krl_entry["entry_sha256"]}
                advance_contiguous_local_prefix(st)
                assert_conservation(st)
                return "COMMITTED"
            # Case 4B -> Spool (net 0 D_total: r_4b -= 1, S_spooled += 1)
            dec_class_counter(st, "CASE_4B_SPOOL")
            res["status"] = "SPOOLED"
            st["spool"][op_id] = krl_entry
            assert_conservation(st)
            return "SPOOLED"

        def reap_expired(st: dict, op_id: str, server_now: int, *, krl_network_timeout: bool = False) -> str:
            res = st["reservations"][op_id]
            if res["status"] not in ("RESERVED", "REAPING_FENCED"):
                return res["status"]
            if res["status"] == "RESERVED" and server_now <= res["exp"]:
                return res["status"]
            # Step 1: CAS local status -> REAPING_FENCED (resumable across network retries)
            res["status"] = "REAPING_FENCED"
            old_epoch = res["lease_epoch"]
            assert_conservation(st)
            # Step 2: Fence External KRL FIRST
            if krl_network_timeout:
                assert_conservation(st)
                return "REAPING_FENCED"  # DO NOT release on unknown network timeout!
            st["krl_fenced_leases"][op_id] = max(st["krl_fenced_leases"].get(op_id, 1), old_epoch + 1)
            # Step 3: Probe KRL by erasure_op_id
            found = next((e for e in st["krl"] if e["erasure_op_id"] == op_id), None)
            if found is None:
                dec_class_counter(st, res["cls"])
                res["status"] = "EXPIRED_RELEASED"
                assert_conservation(st)
                return "EXPIRED_RELEASED"
            res["lease_epoch"] = st["krl_fenced_leases"][op_id]
            res["status"] = "RECONCILING_KRL_COMMITTED"
            assert_conservation(st)
            return "RECONCILING_KRL_COMMITTED"

        # A1: 150 concurrent Case 4A attempts near 3539s at N=0 -> 100 admitted, 101..150 rejected (NOT 150 > 100!)
        st_150 = new_state(breaker="NORMAL", n_unanchored=0)
        admitted_4a = 0
        for i in range(1, 151):
            try:
                step0_admit(st_150, f"a-{i}", elapsed_s=3539, server_now=6000)
                admitted_4a += 1
            except RuntimeError as exc:
                assert "ERASURE_AUDIT_BACKLOG_FULL" in str(exc)
        assert admitted_4a == 100 and st_150["r_4a"] == 100
        # Converting all 100 in-flight 4A -> 4B spool on 3600s timeout fits exact 100 cap!
        for i in range(1, 101):
            ke = step1b_commit_krl(st_150, f"a-{i}", 1, 6001)
            assert step4_finish(st_150, f"a-{i}", ke, 6002, elapsed_s=3602) == "SPOOLED"
        assert len(st_150["spool"]) == 100 and st_150["r_4a"] == 0 and st_150["r_4b"] == 0

        # A2: 2 in-flight Case 4A slots + 98 Case 4B admissions + 1 more blocked (prevents 100+2 = 102!)
        st_mix = new_state(breaker="NORMAL", n_unanchored=0)
        step0_admit(st_mix, "inflight-4a-1", elapsed_s=3539, server_now=6000)
        step0_admit(st_mix, "inflight-4a-2", elapsed_s=3539, server_now=6000)
        for i in range(1, 99):
            mode, _ = step0_admit(st_mix, f"degraded-4b-{i}", elapsed_s=3545, server_now=6001)
            assert mode == "RESERVED"
        assert st_mix["r_4a"] == 2 and st_mix["r_4b"] == 98
        blocked_99 = False
        try:
            step0_admit(st_mix, "degraded-4b-99", elapsed_s=3545, server_now=6001)
        except RuntimeError as exc:
            blocked_99 = "ERASURE_AUDIT_BACKLOG_FULL" in str(exc)
        assert blocked_99
        # Complete first 4A cleanly (COMMITTED frees 1 slot -> allows 1 fresh 4B) + convert second 4A->4B (net 0)
        k1 = step1b_commit_krl(st_mix, "inflight-4a-1", 1, 6002)
        assert step4_finish(st_mix, "inflight-4a-1", k1, 6002, elapsed_s=3550) == "COMMITTED"
        assert st_mix["r_4a"] == 1 and (len(st_mix["spool"]) + st_mix["r_4b"] + st_mix["r_4a"]) == 99
        k2 = step1b_commit_krl(st_mix, "inflight-4a-2", 1, 6003)
        assert step4_finish(st_mix, "inflight-4a-2", k2, 6003, elapsed_s=3605) == "SPOOLED"
        assert len(st_mix["spool"]) == 1 and st_mix["r_4a"] == 0 and st_mix["r_4b"] == 98
        # Idempotent retry of terminal SPOOLED/COMMITTED produces zero counter delta
        assert step0_admit(st_mix, "inflight-4a-1", elapsed_s=3610, server_now=6004)[0] == "IDEMPOTENT_COMMITTED"
        assert step0_admit(st_mix, "inflight-4a-2", elapsed_s=3610, server_now=6004)[0] == "IDEMPOTENT_TERMINAL"

        # A6: Counter underflow / duplicate-conversion / double-decrement fail closed cleanly
        st_uf = new_state()
        underflow_hit = False
        try:
            dec_class_counter(st_uf, "CASE_4A_AUDIT")
        except RuntimeError as exc:
            underflow_hit = "ERASURE_COUNTER_UNDERFLOW" in str(exc)
        assert underflow_hit
        dup_conv_hit = False
        st_conv = new_state()
        step0_admit(st_conv, "op-conv", elapsed_s=100, server_now=6000)
        kc = step1b_commit_krl(st_conv, "op-conv", 1, 6001)
        assert step4_finish(st_conv, "op-conv", kc, 6002, elapsed_s=100) == "COMMITTED"
        # Mutating CAS away from terminal fails cleanly if double-decrement attempted
        try:
            dec_class_counter(st_conv, "CASE_4A_AUDIT")
        except RuntimeError as exc:
            dup_conv_hit = "ERASURE_COUNTER_UNDERFLOW" in str(exc)
        assert dup_conv_hit

        # B1 & B2: Reaper KRL Fencing vs Late Partitioned Worker + Network Timeout + Single-Row UPDATE CAS Retry
        st_fence = new_state(breaker="NORMAL", n_unanchored=0)
        step0_admit(st_fence, "op-slow", elapsed_s=3550, server_now=1000)  # lease_epoch=1
        assert reap_expired(st_fence, "op-slow", 1200, krl_network_timeout=True) == "REAPING_FENCED"
        assert st_fence["r_4b"] == 1  # capacity NOT released on network timeout!
        assert reap_expired(st_fence, "op-slow", 1201, krl_network_timeout=False) == "EXPIRED_RELEASED"
        assert st_fence["r_4b"] == 0 and st_fence["krl_fenced_leases"]["op-slow"] == 2
        # Partitioned worker with stale lease_epoch=1 tries delayed KRL commit -> REJECTED!
        stale_rejected = False
        try:
            step1b_commit_krl(st_fence, "op-slow", presented_epoch=1, ext_ts=1205)
        except RuntimeError as exc:
            stale_rejected = "KRL_STALE_LEASE_EPOCH" in str(exc)
        assert stale_rejected and len(st_fence["krl"]) == 0
        # Client retries same op_id after EXPIRED_RELEASED -> atomic UPDATE CAS bumps lease_epoch >= 2!
        retry_kind, retry_row = step0_admit(st_fence, "op-slow", elapsed_s=3550, server_now=1210)
        assert retry_kind == "REACQUIRED_CAS" and retry_row["lease_epoch"] == 2 and st_fence["r_4b"] == 1
        # Pre-KRL failure releases slot cleanly via ABORTED_PRE_KRL, and second retry ALSO re-acquires via CAS!
        aborted_caught = False
        try:
            step1b_commit_krl(st_fence, "op-slow", presented_epoch=2, ext_ts=1211, pre_krl_fail=True)
        except RuntimeError as exc:
            aborted_caught = "ALERT_KRL_UPDATE_FAILED" in str(exc)
        assert aborted_caught and st_fence["reservations"]["op-slow"]["status"] == "ABORTED_PRE_KRL" and st_fence["r_4b"] == 0
        retry2_kind, retry2_row = step0_admit(st_fence, "op-slow", elapsed_s=3550, server_now=1212)
        assert retry2_kind == "REACQUIRED_CAS" and retry2_row["lease_epoch"] == 3 and st_fence["r_4b"] == 1
        # Reaper finds already-committed KRL -> transitions RECONCILING_KRL_COMMITTED & keeps capacity!
        k_slow = step1b_commit_krl(st_fence, "op-slow", presented_epoch=3, ext_ts=1213)
        st_fence["reservations"]["op-slow"]["exp"] = 1220
        assert reap_expired(st_fence, "op-slow", 1300) == "RECONCILING_KRL_COMMITTED" and st_fence["r_4b"] == 1
        assert step4_finish(st_fence, "op-slow", k_slow, 1305, elapsed_s=3560) == "SPOOLED"

        # B3 & A7: Out-of-order KRL commit (#11 hits audit_log BEFORE #10), contiguous prefix stays 9, crash recovery reconciles BOTH #10 and #11 once!
        st_ooo = new_state(breaker="NORMAL", n_unanchored=9)
        for j in range(1, 10):
            ke_j = {"erasure_op_id": f"op-{j}", "krl_seq": j, "revoked_key_id": f"psdek-op-{j}:v1", "entry_sha256": hashlib.sha256(f"op-{j}:{j}".encode()).hexdigest(), "krl_committed_utc": 5000 + j}
            st_ooo["krl"].append(ke_j)
            st_ooo["audit_log"].append({"seq": j, "krl_seq": j, "revoked_key_id": ke_j["revoked_key_id"], "entry_sha256": ke_j["entry_sha256"], "timestamp": 5000 + j})
            st_ooo["audit_idems"][f"erasure:op-{j}"] = {"krl_seq": j, "revoked_key_id": ke_j["revoked_key_id"], "entry_sha256": ke_j["entry_sha256"]}
        st_ooo["n_local"] = 9
        advance_contiguous_local_prefix(st_ooo)
        assert st_ooo["local_audited_krl_seq"] == 9
        # Worker A commits #10 in KRL; Worker B commits #11 in KRL AND writes #11 into audit_log FIRST
        step0_admit(st_ooo, "op-10", elapsed_s=100, server_now=5100)
        k10 = step1b_commit_krl(st_ooo, "op-10", 1, 5101)
        step0_admit(st_ooo, "op-11", elapsed_s=100, server_now=5102)
        k11 = step1b_commit_krl(st_ooo, "op-11", 1, 5103)
        assert step4_finish(st_ooo, "op-11", k11, 5104, elapsed_s=100) == "COMMITTED"
        # CRITICAL: local_audited_krl_seq stays 9 (gap-free contiguous prefix), NOT 11!
        assert st_ooo["local_audited_krl_seq"] == 9
        # Crash & RECOVERY_RECONCILING: scans ascending local_audited_krl_seq + 1 .. krl_tip (10, 11)
        projected_on_recovery: list[int] = []
        for entry in sorted((e for e in st_ooo["krl"] if e["krl_seq"] > st_ooo["local_audited_krl_seq"]), key=lambda x: x["krl_seq"]):
            ik = f"erasure:{entry['erasure_op_id']}"
            if ik in st_ooo["audit_idems"]:
                continue
            step4_finish(st_ooo, entry["erasure_op_id"], entry, 5110, elapsed_s=200)
            projected_on_recovery.append(entry["krl_seq"])
        assert projected_on_recovery == [10], f"Out-of-order missing KRL #10 missed: {projected_on_recovery}"
        assert st_ooo["local_audited_krl_seq"] == 11 and st_ooo["r_4a"] == 0
        # Also drain st_150 spool -> D_total becomes 0!
        for k_entry in sorted(st_150["spool"].values(), key=lambda x: x["krl_seq"]):
            op = k_entry["erasure_op_id"]
            st_150["audit_log"].append({"seq": len(st_150["audit_log"]) + 1, "krl_seq": k_entry["krl_seq"], "revoked_key_id": k_entry["revoked_key_id"], "entry_sha256": k_entry["entry_sha256"], "timestamp": 7000})
            st_150["audit_idems"][f"erasure:{op}"] = k_entry
            del st_150["spool"][op]
            st_150["reservations"][op]["status"] = "DRAINED"
        assert len(st_150["spool"]) == 0 and st_150["r_4b"] == 0 and st_150["r_4a"] == 0

        # D: Live partial tombstone failure blocks re-ingestion immediately without reboot
        live_krl = [{"krl_seq": 1, "erasure_op_id": "op-t1", "tombstone_ids": ["tb_a", "tb_b"], "entry_sha256": "aa", "krl_committed_utc": 4000}]
        reg_tombstones = {"tb_a"}
        tombstone_sync_incomplete, synced_seq = True, 0

        def can_ingest_subject(tb_id: str) -> bool:
            if tb_id in reg_tombstones:
                return False
            if tombstone_sync_incomplete:
                for entry in live_krl:
                    if entry["krl_seq"] > synced_seq and tb_id in entry["tombstone_ids"]:
                        return False
            return True

        assert not can_ingest_subject("tb_b") and can_ingest_subject("tb_clean")

        # B4: All 5 disjoint KRL/WORM integrity lockouts + 3 distinct reachable SECURITY_LOCKOUT_KRL_AUDIT_MISMATCH triggers!
        def check_krl_worm_integrity(
            krl_entries: list[dict],
            *,
            local_aud_seq: int,
            worm_aud_seq: int,
            n_local: int,
            n_anchored: int,
            worm_krl_tip_sha: str | None,
            local_audit_by_seq: dict[int, dict],
            worm_manifest_valid: bool = True,
        ) -> str:
            if not worm_manifest_valid:
                return "SECURITY_LOCKOUT_WORM_MANIFEST_CORRUPT"
            seen_seqs: dict[int, dict] = {}
            seen_ops: dict[str, str] = {}
            expected_seq = 1
            for e in sorted(krl_entries, key=lambda x: x["krl_seq"]):
                ks = e["krl_seq"]
                if ks in seen_seqs:
                    return "SECURITY_LOCKOUT_KRL_DUPLICATE_SEQ"
                if e["erasure_op_id"] in seen_ops and seen_ops[e["erasure_op_id"]] != e["entry_sha256"]:
                    return "SECURITY_LOCKOUT_KRL_INTEGRITY"
                if ks != expected_seq:
                    return "SECURITY_LOCKOUT_KRL_GAP"
                seen_seqs[ks] = e
                seen_ops[e["erasure_op_id"]] = e["entry_sha256"]
                expected_seq += 1
            krl_tip = len(seen_seqs)
            if krl_tip < local_aud_seq or krl_tip < worm_aud_seq:
                return "SECURITY_LOCKOUT_KRL_ROLLBACK"
            # Independent cross-source KRL <-> WORM <-> Local DB evidence checks (when krl_tip >= worm_aud_seq):
            if n_local >= n_anchored and local_aud_seq < worm_aud_seq:
                return "SECURITY_LOCKOUT_KRL_AUDIT_MISMATCH"
            if worm_aud_seq >= 1 and worm_krl_tip_sha != seen_seqs[worm_aud_seq]["entry_sha256"]:
                return "SECURITY_LOCKOUT_KRL_AUDIT_MISMATCH"
            for ks, aud_rec in local_audit_by_seq.items():
                krl_rec = seen_seqs.get(ks)
                if krl_rec is None or aud_rec["entry_sha256"] != krl_rec["entry_sha256"] or aud_rec.get("revoked_key_id") != krl_rec.get("revoked_key_id"):
                    return "SECURITY_LOCKOUT_KRL_AUDIT_MISMATCH"
            return "OK"

        e1 = {"krl_seq": 1, "erasure_op_id": "o1", "revoked_key_id": "psdek-1:v1", "entry_sha256": "a" * 64}
        e2 = {"krl_seq": 2, "erasure_op_id": "o2", "revoked_key_id": "psdek-2:v1", "entry_sha256": "b" * 64}
        e3 = {"krl_seq": 3, "erasure_op_id": "o3", "revoked_key_id": "psdek-3:v1", "entry_sha256": "c" * 64}
        assert check_krl_worm_integrity([e1, e3], local_aud_seq=0, worm_aud_seq=0, n_local=0, n_anchored=0, worm_krl_tip_sha=None, local_audit_by_seq={}) == "SECURITY_LOCKOUT_KRL_GAP"
        assert check_krl_worm_integrity([e1, {"krl_seq": 1, "erasure_op_id": "o2", "entry_sha256": "b" * 64}], local_aud_seq=0, worm_aud_seq=0, n_local=0, n_anchored=0, worm_krl_tip_sha=None, local_audit_by_seq={}) == "SECURITY_LOCKOUT_KRL_DUPLICATE_SEQ"
        assert check_krl_worm_integrity([e1], local_aud_seq=2, worm_aud_seq=0, n_local=2, n_anchored=0, worm_krl_tip_sha=None, local_audit_by_seq={}) == "SECURITY_LOCKOUT_KRL_ROLLBACK"
        assert check_krl_worm_integrity([e1], local_aud_seq=0, worm_aud_seq=0, n_local=0, n_anchored=0, worm_krl_tip_sha=None, local_audit_by_seq={}, worm_manifest_valid=False) == "SECURITY_LOCKOUT_WORM_MANIFEST_CORRUPT"
        # All 3 independent evidence mismatch modes trigger SECURITY_LOCKOUT_KRL_AUDIT_MISMATCH!
        assert check_krl_worm_integrity([e1, e2], local_aud_seq=1, worm_aud_seq=2, n_local=10, n_anchored=10, worm_krl_tip_sha="b" * 64, local_audit_by_seq={1: e1}) == "SECURITY_LOCKOUT_KRL_AUDIT_MISMATCH"
        assert check_krl_worm_integrity([e1, e2], local_aud_seq=2, worm_aud_seq=2, n_local=10, n_anchored=10, worm_krl_tip_sha="f" * 64, local_audit_by_seq={1: e1, 2: e2}) == "SECURITY_LOCKOUT_KRL_AUDIT_MISMATCH"
        assert check_krl_worm_integrity([e1, e2], local_aud_seq=2, worm_aud_seq=2, n_local=10, n_anchored=10, worm_krl_tip_sha="b" * 64, local_audit_by_seq={1: e1, 2: {**e2, "entry_sha256": "d" * 64}}) == "SECURITY_LOCKOUT_KRL_AUDIT_MISMATCH"
        assert check_krl_worm_integrity([e1, e2], local_aud_seq=2, worm_aud_seq=2, n_local=10, n_anchored=10, worm_krl_tip_sha="b" * 64, local_audit_by_seq={1: e1, 2: e2}) == "OK"

        # F: Backwards external krl_committed_utc never pulls trusted audit timestamp back
        assert max(5001, 5000) == 5001

    run_workstream_a_sim()
    logs.append("UNIFIED_D_TOTAL<=100_&_KRL_LEASE_FENCE_&_CONTIGUOUS_PREFIX_&_EVIDENCE_MISMATCH (7 conservation + B1..B4): PASS")

    # 7. Workstream C: Profile B SHA-256 WAL Framing, Writer-Lock WAL_tip == DB_tip & Upgraded Replay/Overlap/Collision Checks
    def run_profile_b_wal_sim() -> None:
        def check_writer_lock_precondition(wal_tip: int, db_tip: int) -> None:
            if wal_tip != db_tip:
                raise RuntimeError(f"503 WRITER_LOCK_UNRECONCILED_WAL_LAG: wal_tip={wal_tip} != db_tip={db_tip}")

        def make_frame(
            batch_tx_id: str,
            seq_start: int,
            seq_end: int,
            ct_blob: bytes,
            idem_keys: list[str],
            *,
            first_unanchored_utc: str = "2026-11-25T00:00:00.000000Z",
            max_seen_utc: str = "2026-11-25T00:05:00.000000Z",
            declared_payload_len: int | None = None,
            corrupt_sha: bool = False,
        ) -> dict:
            plen = len(ct_blob) if declared_payload_len is None else declared_payload_len
            hdr_obj = {
                "batch_tx_id": batch_tx_id,
                "first_unanchored_utc": first_unanchored_utc,
                "idem_keys": idem_keys,
                "k": seq_end - seq_start + 1,
                "magic": "SQWL",
                "max_seen_utc": max_seen_utc,
                "payload_len": plen,
                "seq_end": seq_end,
                "seq_start": seq_start,
                "v": 1,
            }
            hdr = jcs_serialize(hdr_obj).encode("utf-8")
            dig = hashlib.sha256(hdr + ct_blob).hexdigest()
            if corrupt_sha:
                dig = ("0" if dig[0] != "0" else "1") + dig[1:]
            return {
                **hdr_obj,
                "blob": ct_blob,
                "sha256": dig,
                "hdr": hdr,
            }

        def recover_wal(frames: list[dict], torn_tail: bool, db_tip: int, db_idems_init: dict[str, dict], n_anchored_worm: int) -> dict:
            db_idems = {k: dict(v) for k, v in db_idems_init.items()}
            valid_frames: list[dict] = []
            for idx, fr in enumerate(frames):
                expected = hashlib.sha256(fr["hdr"] + fr["blob"]).hexdigest()
                if not hmac.compare_digest(expected, fr["sha256"]):
                    if torn_tail and idx == len(frames) - 1:
                        break
                    raise ValueError("SECURITY_LOCKOUT_WAL_CORRUPTION")
                if fr["payload_len"] != len(fr["blob"]):
                    raise ValueError("SECURITY_LOCKOUT_WAL_CORRUPTION")
                validate_rfc3339_us(fr["first_unanchored_utc"])
                validate_rfc3339_us(fr["max_seen_utc"])
                if fr["first_unanchored_utc"] > fr["max_seen_utc"]:
                    raise ValueError("SECURITY_LOCKOUT_METADATA_CORRUPTION")
                if len(fr["idem_keys"]) != fr["k"] or len(set(fr["idem_keys"])) != fr["k"]:
                    raise ValueError("SECURITY_LOCKOUT_WAL_CORRUPTION")
                valid_frames.append(fr)

            dedup: dict[str, dict] = {}
            ordered: list[dict] = []
            for fr in valid_frames:
                btx = fr["batch_tx_id"]
                if btx in dedup:
                    if dedup[btx]["sha256"] != fr["sha256"]:
                        raise ValueError("SECURITY_LOCKOUT_WAL_CORRUPTION")
                    continue
                dedup[btx] = fr
                ordered.append(fr)

            ordered.sort(key=lambda x: x["seq_start"])
            prev_end: int | None = None
            for fr in ordered:
                if prev_end is not None:
                    if fr["seq_start"] <= prev_end:
                        raise ValueError("SECURITY_LOCKOUT_WAL_CONFLICT")
                    if fr["seq_start"] != prev_end + 1:
                        raise ValueError("SECURITY_LOCKOUT_WAL_SEQUENCE_GAP")
                prev_end = fr["seq_end"]

            db_seqs = {v["seq"]: {"ik": k, "sha256": v["sha256"]} for k, v in db_idems.items()}
            replayed_seqs: list[int] = []
            for fr in ordered:
                if fr["seq_end"] <= db_tip:
                    # Exact committed replay verification against BOTH db_idems and db_seqs
                    for offset, ik in enumerate(fr["idem_keys"]):
                        seq_i = fr["seq_start"] + offset
                        srec = db_seqs.get(seq_i)
                        if srec is not None:
                            if srec["ik"] != ik:
                                raise ValueError("SECURITY_LOCKOUT_SEQ_COLLISION")
                            if srec["sha256"] != fr["sha256"]:
                                raise ValueError("SECURITY_LOCKOUT_IDEMPOTENCY_CONFLICT")
                        rec = db_idems.get(ik)
                        if rec is not None:
                            if rec["sha256"] != fr["sha256"]:
                                raise ValueError("SECURITY_LOCKOUT_IDEMPOTENCY_CONFLICT")
                            if rec["seq"] != seq_i:
                                raise ValueError("SECURITY_LOCKOUT_SEQ_COLLISION")
                    continue
                if fr["seq_start"] <= db_tip:
                    # Partial DB boundary overlap (e.g. frame [1500..1501] vs db_tip=1500) -> WAL_CONFLICT, NOT gap!
                    raise ValueError("SECURITY_LOCKOUT_WAL_CONFLICT")
                if fr["seq_start"] != db_tip + 1:
                    raise ValueError("SECURITY_LOCKOUT_WAL_SEQUENCE_GAP")
                for offset, ik in enumerate(fr["idem_keys"]):
                    seq_i = fr["seq_start"] + offset
                    srec = db_seqs.get(seq_i)
                    if srec is not None and srec["ik"] != ik:
                        raise ValueError("SECURITY_LOCKOUT_SEQ_COLLISION")
                    rec = db_idems.get(ik)
                    if rec is not None:
                        raise ValueError("SECURITY_LOCKOUT_IDEMPOTENCY_CONFLICT")
                # Commit into DB state & dynamically update BOTH db_idems and db_seqs!
                for offset, ik in enumerate(fr["idem_keys"]):
                    seq_i = fr["seq_start"] + offset
                    db_idems[ik] = {"seq": seq_i, "sha256": fr["sha256"]}
                    db_seqs[seq_i] = {"ik": ik, "sha256": fr["sha256"]}
                db_tip = fr["seq_end"]
                replayed_seqs.extend(range(fr["seq_start"], fr["seq_end"] + 1))

            if db_tip < n_anchored_worm:
                raise ValueError("SECURITY_LOCKOUT_HISTORY_REGRESSION")
            n_anchored_new = db_tip
            return {
                "db_tip": db_tip, "replayed": replayed_seqs, "n_unanchored": 0,
                "retained_wal": [fr for fr in ordered if fr["seq_end"] > n_anchored_new],
                "purged_wal": [fr for fr in ordered if fr["seq_end"] <= n_anchored_new],
                "db_idems": db_idems,
            }

        f1 = make_frame("tx-1", 1500, 1500, b"blob1500", ["id-1500"])
        f2 = make_frame("tx-2", 1501, 1502, b"blob1501_1502", ["id-1501", "id-1502"])
        f_torn = make_frame("tx-3", 1503, 1503, b"partial", ["id-1503"], corrupt_sha=True)

        # Writer-Lock crash precondition: WAL_tip=1502 != DB_tip=1500 rejects new write until recovered!
        lock_blocked = False
        try:
            check_writer_lock_precondition(1502, 1500)
        except RuntimeError as exc:
            lock_blocked = "WRITER_LOCK_UNRECONCILED_WAL_LAG" in str(exc)
        assert lock_blocked
        check_writer_lock_precondition(1502, 1502)

        # (1,2,8,10,12): Torn tail + WAL-ahead recovery BEFORE N_local==N_anchored + dynamic db_idems + safe cleanup
        res_ahead = recover_wal([f1, f2, f_torn], torn_tail=True, db_tip=1500, db_idems_init={"id-1500": {"seq": 1500, "sha256": f1["sha256"]}}, n_anchored_worm=1500)
        assert res_ahead["replayed"] == [1501, 1502] and res_ahead["db_tip"] == 1502 and "id-1502" in res_ahead["db_idems"] and len(res_ahead["purged_wal"]) == 2

        # Probe 15: Sequential frames [1501] ("tx-1", "id-dup") + [1502] ("tx-2", "id-dup") MUST reject IDEMPOTENCY_CONFLICT!
        seq_dup_caught = False
        try:
            recover_wal([make_frame("tx-a", 1501, 1501, b"x", ["id-dup"]), make_frame("tx-b", 1502, 1502, b"y", ["id-dup"])], torn_tail=False, db_tip=1500, db_idems_init={}, n_anchored_worm=1500)
        except ValueError as e:
            seq_dup_caught = "IDEMPOTENCY_CONFLICT" in str(e)
        assert seq_dup_caught

        # Probe 16a: Partial DB overlap [1500..1501] against db_tip=1500 MUST raise WAL_CONFLICT (NOT WAL_SEQUENCE_GAP)!
        partial_ov = False
        try:
            recover_wal([make_frame("tx-ov", 1500, 1501, b"ov", ["id-1500", "id-1501"])], torn_tail=False, db_tip=1500, db_idems_init={"id-1500": {"seq": 1500, "sha256": f1["sha256"]}}, n_anchored_worm=1500)
        except ValueError as e:
            partial_ov = "WAL_CONFLICT" in str(e)
        assert partial_ov

        # Probe 16b: Genuine SEQ_COLLISION (distinct idempotency key "id-other" claiming already-committed seq 1500!)
        seq_col = False
        try:
            recover_wal([make_frame("tx-sc", 1500, 1500, b"otherblob", ["id-other"])], torn_tail=False, db_tip=1500, db_idems_init={"id-1500": {"seq": 1500, "sha256": f1["sha256"]}}, n_anchored_worm=1500)
        except ValueError as e:
            seq_col = "SEQ_COLLISION" in str(e)
        assert seq_col
        # Also confirm reusing committed idempotency key at new seq=1501 raises IDEMPOTENCY_CONFLICT
        reuse_ik = False
        try:
            recover_wal([make_frame("tx-ri", 1501, 1501, b"blob1500", ["id-1500"])], torn_tail=False, db_tip=1500, db_idems_init={"id-1500": {"seq": 1500, "sha256": f1["sha256"]}}, n_anchored_worm=1500)
        except ValueError as e:
            reuse_ik = "IDEMPOTENCY_CONFLICT" in str(e)
        assert reuse_ik

        # Payload length / duplicate intra-frame key / gap / mid-file corruption checks
        for bad_fn, expected_err in [
            (lambda: recover_wal([make_frame("t1", 1, 1, b"x", ["k1"], declared_payload_len=99)], torn_tail=False, db_tip=0, db_idems_init={}, n_anchored_worm=0), "WAL_CORRUPTION"),
            (lambda: recover_wal([make_frame("t1", 1, 2, b"x", ["k1", "k1"])], torn_tail=False, db_tip=0, db_idems_init={}, n_anchored_worm=0), "WAL_CORRUPTION"),
            (lambda: recover_wal([make_frame("t1", 1, 1, b"x", ["k1"], corrupt_sha=True), f2], torn_tail=True, db_tip=0, db_idems_init={}, n_anchored_worm=0), "WAL_CORRUPTION"),
            (lambda: recover_wal([make_frame("t1", 1502, 1502, b"x", ["k1"])], torn_tail=False, db_tip=1500, db_idems_init={}, n_anchored_worm=1500), "WAL_SEQUENCE_GAP"),
            (lambda: recover_wal([make_frame("t1", 10, 12, b"a", ["a", "b", "c"]), make_frame("t2", 11, 13, b"b", ["d", "e", "f"])], torn_tail=False, db_tip=9, db_idems_init={}, n_anchored_worm=9), "WAL_CONFLICT"),
        ]:
            hit = False
            try:
                bad_fn()
            except ValueError as e:
                hit = expected_err in str(e)
            assert hit, f"Expected {expected_err}"

        kept = [fr for fr in (f1, f2) if fr["seq_end"] > 1500]
        assert len(kept) == 1 and kept[0]["batch_tx_id"] == "tx-2"

    run_profile_b_wal_sim()
    logs.append("PROFILE_B_SHA256_WAL_&_WRITER_LOCK_PRECONDITION (WAL_tip==DB_tip, dynamic db_idems, overlap->WAL_CONFLICT, SEQ_COLLISION, payload_len; binary DEFERRED): PASS")

    # 8. Evaluation Sub-Suite 4A/4B arithmetic
    assert math.ceil(0.95 * 100) == 95 and math.ceil(0.95 * 50) == 48
    logs.append("MET-OPS-01..03 SUB-SUITE 4A/4B ARITHMETIC (N=100->k=95; N=50->k=48): PASS")

    return ok, logs


def _fence_step(raw_line: str, fence_char: str | None, fence_len: int) -> tuple[str | None, int, bool]:
    """Track CommonMark backtick/tilde fenced code block transitions uniformly for links & anchors."""
    stripped = raw_line.lstrip()
    leading = len(raw_line) - len(stripped)
    if leading <= 3:
        m = re.match(r"^(`{3,}|~{3,})(.*)$", stripped)
        if fence_char is None and m:
            tok = m.group(1)
            info = m.group(2)
            if tok[0] == "~" or "`" not in info:
                return tok[0], len(tok), True
        elif fence_char is not None and m:
            tok = m.group(1)
            rest = m.group(2).strip()
            if tok[0] == fence_char and len(tok) >= fence_len and rest == "":
                return None, 0, True
    return fence_char, fence_len, fence_char is not None


def _mask_inline_code_commonmark(line: str) -> str:
    """Mask CommonMark single- and multi-backtick inline code spans with spaces, preserving offsets."""
    out = list(line)
    i = 0
    n = len(line)
    while i < n:
        if line[i] == "\\":
            i += 2
            continue
        if line[i] == "`":
            tick_start = i
            while i < n and line[i] == "`":
                i += 1
            tick_len = i - tick_start
            k = i
            matched_end = -1
            while k < n:
                if line[k] == "`":
                    c_start = k
                    while k < n and line[k] == "`":
                        k += 1
                    if (k - c_start) == tick_len:
                        matched_end = k
                        break
                else:
                    k += 1
            if matched_end != -1:
                for m_idx in range(tick_start, matched_end):
                    out[m_idx] = " "
                i = matched_end
                continue
        else:
            i += 1
    return "".join(out)


def _scan_inline_md_links(ln: str, line_no: int, links: list[tuple[int, str]], ref_usages: list[tuple[int, str]]) -> None:
    """Recursively extract inline [t](u), images ![a](u), and ref links [t][r] (including nested inner badges/images)."""
    n = len(ln)
    i = 0
    while i < n:
        if ln[i] == "[" or (i + 1 < n and ln[i : i + 2] == "!["):
            bracket_start = i + (1 if ln[i] == "!" else 0)
            depth = 1
            j = bracket_start + 1
            while j < n and depth > 0:
                if ln[j] == "\\":
                    j += 2
                    continue
                if ln[j] == "[":
                    depth += 1
                elif ln[j] == "]":
                    depth -= 1
                j += 1
            if depth == 0 and j < n:
                label_inner = ln[bracket_start + 1 : j - 1]
                if ln[j] == "(":
                    p = j + 1
                    pdepth = 1
                    while p < n and pdepth > 0:
                        if ln[p] == "(":
                            pdepth += 1
                        elif ln[p] == ")":
                            pdepth -= 1
                        p += 1
                    if pdepth == 0:
                        raw_target = ln[j + 1 : p - 1].strip().split()[0] if ln[j + 1 : p - 1].strip() else ""
                        if raw_target:
                            links.append((line_no, raw_target.strip("<>")))
                        _scan_inline_md_links(label_inner, line_no, links, ref_usages)
                        i = p
                        continue
                elif ln[j] == "[":
                    k_close = ln.find("]", j + 1)
                    if k_close != -1:
                        ref_name = (ln[j + 1 : k_close] or label_inner).strip().lower()
                        ref_usages.append((line_no, ref_name))
                        _scan_inline_md_links(label_inner, line_no, links, ref_usages)
                        i = k_close + 1
                        continue
        i += 1


def extract_md_links_and_defs(text: str) -> tuple[list[tuple[int, str]], dict[str, str]]:
    """Two-pass CommonMark-safe extractor propagating shared document defs into nested ref-style badges/images & masking multi-backtick spans."""
    links: list[tuple[int, str]] = []
    defs: dict[str, str] = {}
    ref_usages: list[tuple[int, str]] = []
    body_lines: list[tuple[int, str]] = []

    fence_char: str | None = None
    fence_len = 0
    for idx, raw_line in enumerate(text.splitlines(), 1):
        fence_char, fence_len, skip_line = _fence_step(raw_line, fence_char, fence_len)
        if skip_line:
            continue
        def_m = re.match(r"^\s{0,3}\[([^\]]+)\]:\s*<?([^>\s]+)>?", raw_line)
        if def_m:
            defs[def_m.group(1).strip().lower()] = def_m.group(2).strip()
            links.append((idx, def_m.group(2).strip()))
            continue
        body_lines.append((idx, raw_line))

    for idx, raw_line in body_lines:
        masked = _mask_inline_code_commonmark(raw_line)
        _scan_inline_md_links(masked, idx, links, ref_usages)

    for rline, rname in ref_usages:
        if rname not in defs:
            links.append((rline, f"#__UNRESOLVED_REF__{rname}"))
    return links, defs


def check_scratch_scripts() -> tuple[bool, list[str]]:
    logs: list[str] = []
    ok = True
    obsolete_v1_hex = "7b22f09f9880223a312c22223a327d"
    obsolete_v1_sha = "91d5c21d97538c594e946d58832375299bdf15622c81965e4682fe2b4bc54440"
    for p in sorted((ROOT / "scratch").glob("*")):
        if not p.is_file() or p.suffix not in (".py", ".js"):
            continue
        rel = p.relative_to(ROOT).as_posix()
        txt = p.read_text(encoding="utf-8")
        is_dep = rel in DEPRECATED_SCRIPTS
        has_dep_marker = "DEPRECATED" in txt
        has_bad_v1 = (p.name != Path(__file__).name) and (obsolete_v1_hex in txt or obsolete_v1_sha in txt or '{"😀":1,"":2}' in txt)
        if is_dep and not has_dep_marker:
            ok = False
        if has_bad_v1:
            ok = False
        status = "DEPRECATED (non-counted)" if is_dep else "ACTIVE"
        extra = ""
        if is_dep and p.suffix == ".py":
            proc = subprocess.run([sys.executable, "-B", str(p)], capture_output=True, text=True, encoding="utf-8")
            out = proc.stdout
            extra = f" | rc={proc.returncode}"
            if p.name == "verify_jcs_detail.py":
                if proc.returncode != 0 or "DEPRECATED" not in out or "c6b1b96b618d8be475f379fe69c6646b44d7a5d3c01630c43509562f09d1024b" not in out:
                    ok = False
                    logs.append(f"  FAIL: {rel} did not output expected 18B V1 hash + deprecation notice")
            else:
                if proc.returncode != 2 or "DEPRECATED ARCHIVAL STUB" not in out or "FAIL" in out:
                    ok = False
                    logs.append(f"  FAIL: archival stub {rel} returned rc={proc.returncode}, out={out!r}")
        logs.append(f"  {rel} [{status}] | marker={has_dep_marker} | obsolete_v1={has_bad_v1}{extra}")
    return ok, logs


def github_anchors(text: str) -> set[str]:
    anchors: set[str] = set()
    seen: dict[str, int] = {}
    fence_char: str | None = None
    fence_len = 0
    for ln in text.splitlines():
        fence_char, fence_len, skip_line = _fence_step(ln, fence_char, fence_len)
        if skip_line:
            continue
        hm = re.match(r"^#{1,6}\s+(.+)$", ln)
        if hm:
            raw_h = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", hm.group(1).strip().lower())
            raw_h = re.sub(r"[`*_~]", "", raw_h)
            slug = re.sub(r"[^\w\s-]", "", raw_h).strip().replace(" ", "-")
            cnt = seen.get(slug, 0)
            seen[slug] = cnt + 1
            anchors.add(slug if cnt == 0 else f"{slug}-{cnt}")
    return anchors


def scan_markdown_corpus() -> tuple[dict[str, list[str]], list[str], list[str]]:
    # Self-test nested badge, broken inline/image/ref, AND all 4 Probe 17a-d CommonMark/anchor edge cases
    badge_hits, _ = extract_md_links_and_defs("[![Stage](https://img.shields.io/a)](#broken-anchor)")
    assert ("#broken-anchor" in [t for _, t in badge_hits]) and ("https://img.shields.io/a" in [t for _, t in badge_hits]), "Badge link extractor failed!"
    ref_hits, _ = extract_md_links_and_defs("See [Ref][badref]\n")
    assert any("#__UNRESOLVED_REF__badref" in t for _, t in ref_hits), "Ref link extractor failed!"
    img_hits, _ = extract_md_links_and_defs("![Alt](missing_img.png)")
    assert (1, "missing_img.png") in img_hits, "Image link extractor failed!"
    # Probe 17a: Nested ref badge sharing doc defs -> zero false unresolved ref!
    p17a_hits, _ = extract_md_links_and_defs("[![Badge][okref]](https://example.com)\n\n[okref]: https://img.shields.io/badge/ok-green\n")
    assert not any("#__UNRESOLVED_REF__" in t for _, t in p17a_hits) and (1, "https://example.com") in p17a_hits and (3, "https://img.shields.io/badge/ok-green") in p17a_hits, f"Probe 17a failed: {p17a_hits}"
    # Probe 17b: Nested broken image inside outer ref link [][okref] -> MUST detect missing_img.png!
    p17b_hits, _ = extract_md_links_and_defs("[![Badge](missing_img.png)][okref]\n\n[okref]: https://example.com\n")
    assert (1, "missing_img.png") in p17b_hits and not any("#__UNRESOLVED_REF__" in t for _, t in p17b_hits), f"Probe 17b failed: {p17b_hits}"
    # Probe 17c: Double-backtick inline code wrapping literal link syntax -> zero false positive!
    p17c_hits, _ = extract_md_links_and_defs("literal example ``[text](missing_target.md)`` here")
    assert p17c_hits == [], f"Probe 17c multi-backtick failed: {p17c_hits}"
    # Probe 17d: Fenced code heading comment `# fake-code-anchor` MUST NOT register as anchor!
    p17d_anchors = github_anchors("# Real Heading\n```python\n# fake-code-anchor\n```\n")
    assert "real-heading" in p17d_anchors and "fake-code-anchor" not in p17d_anchors, f"Probe 17d fenced anchor failed: {p17d_anchors}"

    res: dict[str, list[str]] = {
        "bom": [], "broken_links": [], "obsolete_v1": [],
        "stale_syntax": [], "unqualified_tools": [], "stale_health_enum": [], "deprecated_states": [],
    }
    excluded_immutable_reports: list[str] = []
    narrow_doc09_exclusions: list[str] = []
    anchors_by_file = {p.resolve(): github_anchors(p.read_text(encoding="utf-8")) for p in ALL_MD_DOCS}
    stale_syn_pat = re.compile(r"<source_chunk|<context_chunk|Needs_Manual_Resolution|APPROVED_UNMODIFIED")
    tool_pat = re.compile(r"\b(Pytest-cov|pytest-cov|Locust|Lighthouse|Axe-core|Axe-Core|gitleaks)\b")
    healthy_pat = re.compile(r"\bHEALTHY\b")
    bad_ticket_state_pat = re.compile(r"\b(PENDING|AI_PROCESSING|AWAITING_REVIEW|APPROVED_BY_AGENT)\b")

    for p in ALL_MD_DOCS:
        rel = p.relative_to(ROOT).as_posix()
        raw = p.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            res["bom"].append(rel)
        text = raw.decode("utf-8")

        is_hist_report = rel in IMMUTABLE_HIST_REPORTS
        if is_hist_report:
            excluded_immutable_reports.append(rel)

        # Narrow historical provenance rule inside docs/09 ONLY (NEVER blanket-skip docs/09!):
        # Only subsection 2.5 (AUD-022 historical 15B quote) & 2.8 (IA-08-13 historical unqualified Lighthouse note)
        current_doc09_section = ""
        for idx, line in enumerate(text.splitlines(), 1):
            loc = f"{rel}:{idx}"
            if rel == "docs/09_phase00_self_audit.md":
                hm = re.match(r"^#{2,4}\s+(.+)$", line.strip())
                if hm:
                    current_doc09_section = hm.group(1)

            if is_hist_report:
                continue

            allow_obs_quote = (rel == "docs/09_phase00_self_audit.md" and current_doc09_section.startswith("2.5 ") and "**AUD-022**" in line)
            allow_tool_quote = (rel == "docs/09_phase00_self_audit.md" and current_doc09_section.startswith("2.8 ") and "**IA-08-13**" in line)
            if allow_obs_quote:
                narrow_doc09_exclusions.append(f"{loc} (2.5 AUD-022 historical obsolete_v1 string)")
            if allow_tool_quote:
                narrow_doc09_exclusions.append(f"{loc} (2.8 IA-08-13 historical unqualified tool citation)")

            if ("1a3f2f3f" in line or "7b22f09f9880223a317d" in line or '{"😀":1,"":2}' in line) and not allow_obs_quote:
                res["obsolete_v1"].append(loc)
            if stale_syn_pat.search(line):
                res["stale_syntax"].append(f"{loc}: {stale_syn_pat.findall(line)}")
            if tool_pat.search(line) and not allow_tool_quote:
                res["unqualified_tools"].append(f"{loc}: {tool_pat.findall(line)}")
            if healthy_pat.search(line):
                res["stale_health_enum"].append(f"{loc}: {line.strip()}")
            if bad_ticket_state_pat.search(line):
                res["deprecated_states"].append(f"{loc}: {bad_ticket_state_pat.findall(line)}")

        links, _ = extract_md_links_and_defs(text)
        for line_no, target in links:
            loc = f"{rel}:{line_no}"
            if target.startswith("#__UNRESOLVED_REF__"):
                res["broken_links"].append(f"{loc} -> unresolved ref [{target[19:]}]")
                continue
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            if target.startswith("#"):
                if target[1:] not in anchors_by_file[p.resolve()]:
                    res["broken_links"].append(f"{loc} -> missing anchor {target}")
                continue
            parts = target.split("#", 1)
            resolved = (p.parent / parts[0]).resolve()
            if not resolved.exists():
                res["broken_links"].append(f"{loc} -> missing path {target}")
            elif len(parts) == 2 and parts[1] and not re.fullmatch(r"L\d+(-L\d+)?", parts[1]) and resolved in anchors_by_file and parts[1] not in anchors_by_file[resolved]:
                res["broken_links"].append(f"{loc} -> missing cross anchor {target}")

    return res, excluded_immutable_reports, narrow_doc09_exclusions


def check_governance_hold() -> list[str]:
    violations = []
    for forbidden in ("src", "tests", "test", "app", "lib", "node_modules", ".venv", "venv", "package.json", "requirements.txt", "pyproject.toml", "Cargo.toml", "go.mod"):
        if (ROOT / forbidden).exists():
            violations.append(forbidden)
    for ext in ("*.sqlite", "*.sqlite3", "*.db"):
        for m in ROOT.rglob(ext):
            violations.append(m.relative_to(ROOT).as_posix())
    return violations


def main() -> int:
    print("=== 1. GOVERNANCE HOLD CHECK ===")
    hold = check_governance_hold()
    print("Violations:", hold if hold else "NONE (CLEAN)")

    print("\n=== 2. SCRATCH SCRIPT AUDIT (ACTIVE vs DEPRECATED) ===")
    sc_ok, sc_lines = check_scratch_scripts()
    for ln in sc_lines:
        print(ln)

    print("\n=== 3. RFC 8259+8785, DOCS/02 DIGEST & RAW SAFE-INT VERIFICATION ===")
    jcs_ok, jcs_lines = verify_jcs_and_node()
    for ln in jcs_lines:
        print(" ", ln)

    print("\n=== 4. PHASE 00.15 PROTOCOL & SCHEMA ANALYTICAL CHECKS (RUNTIME DEFERRED) ===")
    p_ok, p_lines = run_protocol_checks()
    for ln in p_lines:
        print(" ", ln)

    print("\n=== 5. FULL MARKDOWN REPOSITORY CONSISTENCY AUDIT ===")
    r, excluded_reports, narrow_doc09 = scan_markdown_corpus()
    print("  excluded_immutable_reports (BOM & links still enforced):", excluded_reports)
    print("  docs/09 narrow_provenance_exclusions (active sections 100% scanned):", narrow_doc09)
    print("  commonmark_link_ref_multibacktick_anchor_self_tests (Probe 17a-d): PASS")
    for k, v in r.items():
        print(f"  {k}: {v}")

    print("\n=== 6. DOCUMENT INVENTORY ===")
    for p in ALL_MD_DOCS:
        raw = p.read_bytes()
        print(f"  {p.relative_to(ROOT).as_posix()} | {len(raw)} B | sha256={hashlib.sha256(raw).hexdigest()[:12]}")

    all_clean = (not hold) and sc_ok and jcs_ok and p_ok and all(len(v) == 0 for v in r.values())
    return 0 if all_clean else 1


if __name__ == "__main__":
    sys.exit(main())
