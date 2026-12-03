# -*- coding: utf-8 -*-
"""
SERVER-SIDE TELEMETRY
Mọi chỉ số hành vi dùng cho quy tắc sư phạm, rubric và xuất dữ liệu nghiên cứu được tính ở máy chủ
từ ``event_logs`` (sự kiện thô do Web IDE gửi qua EventBuffer), ``run_logs``, ``submissions``,
``llm_interaction_logs`` và ``code_tracing_logs``. Không tin các trường do trình duyệt tự khai báo
(self-edit ratio, similarity, tracing passed, debug duration...).

Sự kiện thô từ IDE (object_id = task_id):
  task_open {}
  edit {inserted_chars, removed_chars, origin: '+input'|'+delete'|'paste'|'drop'|'cut'|'undo'|'redo'|'setValue'|...}
  paste {chars}
  focus / blur (và page_focus / page_blur của COMMON_JS)
Sự kiện do máy chủ ghi: run_tests, submit, hint_request.

Định nghĩa
  typed_chars   = Σ inserted_chars của edit có origin '+input' hoặc '*compose'
                  (setValue/undo/redo KHÔNG tính là gõ phím)
  pasted_chars  = Σ inserted_chars của edit có origin 'paste' | 'drop'
                  (nếu không có, dùng Σ chars của sự kiện 'paste')
  student_self_edit_ratio = typed / (typed + pasted); None nếu không có dữ liệu gõ/dán
  active_time_s = tổng các khoảng giữa hai sự kiện liên tiếp <= IDLE_GAP_S, không tính lúc rời tab
  idle_gaps     = số khoảng > IDLE_GAP_S
  time_on_task_s= now − mốc bắt đầu cửa sổ (task_open gần nhất trong 24h, nếu không có: sự kiện đầu tiên)
  ai_prompt_copy_paste_similarity = max difflib ratio giữa mã nộp và các phản hồi LLM mà chính
                  sinh viên nhận được cho bài này (KHÔNG so với lời giải mẫu).
Thời điểm sự kiện: dùng client_ts nếu hợp lệ và nằm trong [server_ts − 15 phút, server_ts + 60 giây],
ngược lại dùng server_ts (sự kiện được gửi theo lô mỗi ~10 giây).
"""

import datetime as _dt
import json
from typing import Any, Dict, List, Optional

from packages.common.config import utcnow
from .ai_dependency_detector import AIDependencyDetector
from .database import RM, CodeTracingLog, RuleAlertLog, RunLog, Submission
from .pedagogical_guard import HINT_1

IDLE_GAP_S = AIDependencyDetector.HESITATION_PAUSE_SEC
WINDOW = _dt.timedelta(hours=24)
TYPED_ORIGINS = {"+input", "*compose"}
PASTE_ORIGINS = {"paste", "drop"}
BLUR_TYPES = {"blur", "page_blur"}
FOCUS_TYPES = {"focus", "page_focus"}
MAX_CHARS_PER_EVENT = 5000
CLIENT_EVENT_TYPES = {"task_open", "edit", "paste", "focus", "blur", "page_focus", "page_blur",
                      "tracing_open", "assistant_open", "edge_test_added", "edge_test_removed"}


def _payload(ev) -> Dict[str, Any]:
    try:
        p = json.loads(ev.payload or "{}")
        return p if isinstance(p, dict) else {}
    except ValueError:
        return {}


def _int(v: Any) -> int:
    try:
        return max(0, min(MAX_CHARS_PER_EVENT, int(v)))
    except (TypeError, ValueError):
        return 0


def event_time(ev) -> _dt.datetime:
    st = ev.server_ts
    raw = (ev.client_ts or "").strip()
    if raw:
        try:
            ct = _dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if ct.tzinfo is not None:
                ct = ct.astimezone(_dt.timezone.utc).replace(tzinfo=None)
            if st - _dt.timedelta(minutes=15) <= ct <= st + _dt.timedelta(seconds=60):
                return ct
        except ValueError:
            pass
    return st


def window_start(db, user_id: str, task_id: str, now: Optional[_dt.datetime] = None) -> Optional[_dt.datetime]:
    now = now or utcnow()
    since = now - WINDOW
    ev = (db.query(RM.EventLog)
          .filter(RM.EventLog.user_id == str(user_id), RM.EventLog.event_type == "task_open",
                  RM.EventLog.object_id == task_id, RM.EventLog.server_ts >= since)
          .order_by(RM.EventLog.server_ts.desc(), RM.EventLog.id.desc()).first())
    return ev.server_ts if ev else None


def task_events(db, user_id: str, task_id: str, start: _dt.datetime) -> List[Any]:
    E = RM.EventLog
    rows = (db.query(E).filter(E.user_id == str(user_id), E.server_ts >= start)
            .filter((E.object_id == task_id) | (E.event_type.in_(sorted(BLUR_TYPES | FOCUS_TYPES))))
            .order_by(E.server_ts, E.id).all())
    return rows


def llm_responses(db, user_id: str, task_id: str) -> List[str]:
    L = RM.LLMInteractionLog
    return [r.response or "" for r in db.query(L).filter(L.user_id == str(user_id), L.object_id == task_id).all()]


def compute_task_telemetry(db, user_id: str, task_id: str, code: str = "",
                           now: Optional[_dt.datetime] = None) -> Dict[str, Any]:
    now = now or utcnow()
    opened_at = window_start(db, user_id, task_id, now)
    start = opened_at or (now - WINDOW)
    events = task_events(db, user_id, task_id, start)

    typed = pasted = paste_edit_events = 0
    dom_paste_chars = dom_paste_events = 0
    setvalue_chars = undo_redo_events = edit_events = 0
    for ev in events:
        if ev.event_type == "edit":
            p = _payload(ev)
            origin = str(p.get("origin") or "")
            n = _int(p.get("inserted_chars"))
            edit_events += 1
            if origin in TYPED_ORIGINS:
                typed += n
            elif origin in PASTE_ORIGINS:
                pasted += n
                paste_edit_events += 1
            elif origin == "setValue":
                setvalue_chars += n
            elif origin in ("undo", "redo"):
                undo_redo_events += 1
        elif ev.event_type == "paste":
            dom_paste_events += 1
            dom_paste_chars += _int(_payload(ev).get("chars"))
    paste_events = paste_edit_events
    if paste_edit_events == 0 and dom_paste_events:
        pasted, paste_events = dom_paste_chars, dom_paste_events
    total = typed + pasted
    ratio = round(typed / total, 3) if total > 0 else None

    # timing
    times = sorted((event_time(ev), ev.event_type) for ev in events)
    active = idle_total = off_task = 0.0
    idle_gaps = 0
    max_gap = 0.0
    for (t0, typ0), (t1, _typ1) in zip(times, times[1:]):
        dt = max(0.0, (t1 - t0).total_seconds())
        if typ0 in BLUR_TYPES:
            off_task += dt
        elif dt > IDLE_GAP_S:
            idle_gaps += 1
            idle_total += dt
            max_gap = max(max_gap, dt)
        else:
            active += dt
    first_t = opened_at or (times[0][0] if times else None)
    time_on_task = max(0.0, (now - first_t).total_seconds()) if first_t else 0.0
    last_activity = times[-1][0] if times else None
    idle_since_last = max(0.0, (now - last_activity).total_seconds()) if last_activity else 0.0

    sim = AIDependencyDetector.max_similarity_to_responses(code or "", llm_responses(db, user_id, task_id)) if code else 0.0

    return {
        "window_start": start.isoformat(), "task_opened_at": opened_at.isoformat() if opened_at else None,
        "event_count": len(events), "edit_events": edit_events,
        "typed_chars": typed, "pasted_chars": pasted, "paste_events": paste_events,
        "setvalue_chars_ignored": setvalue_chars, "undo_redo_events": undo_redo_events,
        "student_self_edit_ratio": ratio, "telemetry_missing": total == 0,
        "active_time_s": round(active, 1), "idle_gaps": idle_gaps, "idle_time_s": round(idle_total, 1),
        "max_idle_gap_s": round(max_gap, 1), "off_task_time_s": round(off_task, 1),
        "time_on_task_s": round(time_on_task, 1), "idle_since_last_event_s": round(idle_since_last, 1),
        "ai_prompt_copy_paste_similarity": sim,
    }


def attempt_history(db, user_id: str, task_id: str) -> List[Dict[str, Any]]:
    runs = db.query(RunLog).filter(RunLog.student_id == str(user_id), RunLog.task_id == task_id).all()
    subs = db.query(Submission).filter(Submission.student_id == str(user_id), Submission.task_id == task_id).all()
    items = [{"t": r.created_at, "ok": (r.pass_ratio or 0.0) >= 1.0, "kind": "run"} for r in runs]
    items += [{"t": s.created_at, "ok": (s.test_cases_passed_ratio or 0.0) >= 1.0 and s.status != "error",
               "kind": "submit"} for s in subs]
    items.sort(key=lambda x: x["t"] or _dt.datetime.min, reverse=True)
    return items


def stuck_attempts(db, user_id: str, task_id: str) -> int:
    """Number of consecutive failed run/submit attempts (most recent first) for this user+task."""
    n = 0
    for it in attempt_history(db, user_id, task_id):
        if it["ok"]:
            break
        n += 1
    return n


def last_hint_tier(db, user_id: str, task_id: str) -> str:
    E = RM.EventLog
    ev = (db.query(E).filter(E.user_id == str(user_id), E.object_id == task_id, E.event_type == "hint_request")
          .order_by(E.server_ts.desc(), E.id.desc()).first())
    if not ev:
        return HINT_1
    return str(_payload(ev).get("tier") or HINT_1)


def latest_dependency_warning(db, user_id: str, task_id: str):
    return (db.query(RuleAlertLog)
            .filter(RuleAlertLog.student_id == str(user_id), RuleAlertLog.task_id == task_id,
                    RuleAlertLog.rule_id == "RULE_AI_DEPENDENCY_WARNING",
                    RuleAlertLog.intervention == "TRIGGER_CODE_TRACING_CHALLENGE")
            .order_by(RuleAlertLog.created_at.desc()).first())


def code_tracing_passed(db, user_id: str, task_id: str) -> Dict[str, Any]:
    """True only if a passed CodeTracingLog exists for user+task created AFTER the latest blocking
    RULE_AI_DEPENDENCY_WARNING. Without any prior warning the result is False (voluntary practice
    logs stay in code_tracing_logs but do not pre-clear a future warning)."""
    warn = latest_dependency_warning(db, user_id, task_id)
    log = None
    if warn is not None:
        log = (db.query(CodeTracingLog)
               .filter(CodeTracingLog.student_id == str(user_id), CodeTracingLog.task_id == task_id,
                       CodeTracingLog.passed == True,  # noqa: E712
                       CodeTracingLog.created_at > warn.created_at)
               .order_by(CodeTracingLog.created_at.desc()).first())
    return {"passed": log is not None, "log_id": log.id if log else None,
            "challenge_id": log.challenge_id if log else None,
            "warning_at": warn.created_at.isoformat() if warn else None}
