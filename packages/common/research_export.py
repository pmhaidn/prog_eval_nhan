"""Safe CSV export with pseudonymisation and a variable codebook.

* Excel/SPSS friendly: UTF-8 BOM, proper quoting via the csv module.
* CSV/formula injection guard: cells starting with = + - @ TAB CR are prefixed with '.
  Numbers are left untouched.
* Pseudonyms: ``P-`` + 10 hex chars of HMAC-SHA256(RESEARCH_PSEUDONYM_KEY, user_id).
  Stable across exports, not reversible without the key. Keep the key secret
  and separate from the exported files.
"""
from __future__ import annotations

import csv
import datetime as _dt
import hashlib
import hmac
import io
import json
import os
from typing import Any, Dict, Iterable, List, Optional, Sequence

from . import config

_INJECTION_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def pseudonym_key() -> bytes:
    key = os.getenv("RESEARCH_PSEUDONYM_KEY")
    if not key:
        key = "pseudonym:" + config.secret_key()
    return key.encode("utf-8")


def pseudonymize(user_id: Any) -> str:
    if user_id is None or user_id == "":
        return ""
    digest = hmac.new(pseudonym_key(), str(user_id).encode("utf-8"), hashlib.sha256).hexdigest()
    return "P-" + digest[:10].upper()


def safe_cell(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, (_dt.datetime, _dt.date)):
        return value.isoformat()
    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False)
    s = str(value)
    if s.startswith(_INJECTION_PREFIXES):
        try:
            float(s)
            return s  # negative numbers stored as text
        except ValueError:
            return "'" + s
    return s


def to_csv(rows: Iterable[Dict[str, Any]], columns: Sequence[str],
           pseudonymize_columns: Sequence[str] = (), drop_columns: Sequence[str] = ()) -> str:
    """Render rows as CSV text (with BOM). Pseudonymises and drops PII columns."""
    cols = [c for c in columns if c not in drop_columns]
    buf = io.StringIO()
    buf.write("\ufeff")
    w = csv.writer(buf, quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
    w.writerow(cols)
    for row in rows:
        out = []
        for c in cols:
            v = row.get(c)
            if c in pseudonymize_columns:
                v = pseudonymize(v)
            out.append(safe_cell(v))
        w.writerow(out)
    return buf.getvalue()


def codebook_csv(variables: Sequence[Dict[str, Any]]) -> str:
    """variables: [{'name','label','type','values','source'}]."""
    return to_csv(variables, ["name", "label", "type", "values", "source"])


def csv_response(text: str, filename: str):
    from fastapi.responses import Response
    safe_name = "".join(ch for ch in filename if ch.isalnum() or ch in "._-") or "export.csv"
    return Response(content=text.encode("utf-8"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{safe_name}"'})
