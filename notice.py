"""
공지 모듈 — 관리자 공지를 JSON 파일로 관리한다.

흐름: 관리자 공지 작성 → save_notice() → notices.json 저장
     사용자 로그인 → get_unread_notices() → 읽지 않은 공지 반환
     사용자 확인 → mark_notice_read() → 읽음 처리

파일 구조:
  - notices.json: 공지 리스트 [{id, title, message, created_at}, ...]
  - notices_read/{username}.json: 사용자별 읽은 공지 ID 리스트
"""

import json
import os
import time

# deploy for Render: 파일 경로를 config에서 중앙 관리
from config import NOTICES_FILE, NOTICES_READ_DIR as READ_DIR


# ── 데이터 로드/저장 (분리) ──────────────────────────────────────


def _load_json(filepath: str, default=None):
    """JSON 파일을 읽어 반환한다. 파일이 없으면 default 반환."""
    if not os.path.exists(filepath):
        return default if default is not None else []
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_json(filepath: str, data) -> None:
    """데이터를 JSON 파일에 저장한다. 디렉터리가 없으면 자동 생성."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ── 공지 작성 (관리자) ───────────────────────────────────────────


def save_notice(title: str, message: str) -> tuple[bool, str]:
    """
    새 공지를 저장한다.

    흐름: 입력 검증 → 기존 공지 로드 → 새 공지 추가 → 파일 저장
    """
    title = title.strip()
    message = message.strip()

    if not title:
        return False, "공지 제목을 입력해주세요."
    if not message:
        return False, "공지 내용을 입력해주세요."
    if len(title) > 100:
        return False, "제목은 100자 이하로 입력해주세요."

    notices = _load_json(NOTICES_FILE, [])

    notice = {
        "id": int(time.time() * 1000),
        "title": title,
        "message": message,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }

    notices.append(notice)
    _save_json(NOTICES_FILE, notices)
    return True, "공지가 등록되었습니다."


# ── 공지 조회 ────────────────────────────────────────────────────


def get_all_notices() -> list[dict]:
    """전체 공지를 최신순으로 반환한다."""
    notices = _load_json(NOTICES_FILE, [])
    notices.reverse()
    return notices


def delete_notice(notice_id: int) -> tuple[bool, str]:
    """공지를 삭제한다."""
    notices = _load_json(NOTICES_FILE, [])
    original_len = len(notices)
    notices = [n for n in notices if n["id"] != notice_id]

    if len(notices) == original_len:
        return False, "해당 공지를 찾을 수 없습니다."

    _save_json(NOTICES_FILE, notices)
    return True, "공지가 삭제되었습니다."


# ── 읽음 처리 ────────────────────────────────────────────────────


def _read_filepath(username: str) -> str:
    return os.path.join(READ_DIR, f"{username}.json")


def get_unread_notices(username: str) -> list[dict]:
    """
    사용자가 아직 읽지 않은 공지를 반환한다.

    흐름: 전체 공지 로드 → 사용자 읽음 목록 로드 → 차집합 반환
    """
    notices = _load_json(NOTICES_FILE, [])
    read_ids = set(_load_json(_read_filepath(username), []))

    unread = [n for n in notices if n["id"] not in read_ids]
    unread.reverse()
    return unread


def mark_notice_read(username: str, notice_id: int) -> None:
    """공지를 읽음 처리한다."""
    filepath = _read_filepath(username)
    read_ids = _load_json(filepath, [])
    if notice_id not in read_ids:
        read_ids.append(notice_id)
        _save_json(filepath, read_ids)


def mark_all_read(username: str) -> None:
    """모든 공지를 읽음 처리한다."""
    notices = _load_json(NOTICES_FILE, [])
    all_ids = [n["id"] for n in notices]
    _save_json(_read_filepath(username), all_ids)
