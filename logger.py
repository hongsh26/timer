"""
로그 모듈 — 사용자 행동과 시스템 이벤트를 logs.txt에 기록한다.

흐름: 사용자 행동 발생 → log_*() 호출 → _write_log()로 파일에 한 줄 추가
     관리자 조회 → load_logs() → 로그 목록 반환

로그 형식: [시각] [레벨] [사용자] 메시지
"""

import os
from datetime import datetime

# deploy for Render: 파일 경로를 config에서 중앙 관리
from config import LOGS_FILE


# ── 로그 기록 (핵심 함수, 분리됨) ────────────────────────────────


def _write_log(level: str, username: str, message: str) -> None:
    """로그 한 줄을 파일에 추가한다. 파일이 없으면 자동 생성."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] [{level}] [{username}] {message}\n"
    with open(LOGS_FILE, "a", encoding="utf-8") as f:
        f.write(line)


# ── 용도별 로그 함수 (분리) ──────────────────────────────────────


def log_login_success(username: str) -> None:
    """로그인 성공 기록."""
    _write_log("INFO", username, "로그인 성공")


def log_login_fail(username: str, reason: str) -> None:
    """로그인 실패 기록."""
    _write_log("WARN", username, f"로그인 실패 — {reason}")


def log_timer_save(username: str, duration_sec: int, category: str) -> None:
    """타이머 기록 저장 이벤트."""
    cat_label = category if category else "미분류"
    _write_log("INFO", username, f"타이머 기록 저장 — {duration_sec}초, 카테고리: {cat_label}")


def log_admin_action(admin: str, action: str, target: str) -> None:
    """관리자 조작 기록 (삭제, 차단, 비밀번호 초기화 등)."""
    _write_log("ADMIN", admin, f"{action} — 대상: {target}")


def log_error(username: str, message: str) -> None:
    """에러 로그."""
    _write_log("ERROR", username, message)


# ── 로그 조회 (관리자용) ─────────────────────────────────────────


def load_logs(limit: int = 200) -> list[str]:
    """
    로그 파일에서 최근 로그를 반환한다.

    흐름: 파일 읽기 → 최신순 정렬 → limit 개수만큼 반환

    Returns:
        로그 문자열 리스트 (최신순)
    """
    if not os.path.exists(LOGS_FILE):
        return []

    with open(LOGS_FILE, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]

    # 최신 로그가 위에 오도록 역순
    lines.reverse()
    return lines[:limit]
