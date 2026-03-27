"""
사용자 설정 모듈 — 사용자별 JSON 파일로 설정을 관리한다.

흐름: 설정 변경 요청 → 검증 → save_settings() → settings/{username}.json 저장
     타이머/마이페이지 로드 → load_settings() → 저장된 설정 반환

설정 항목:
  - nickname: 닉네임 (표시 이름)
  - default_timer_minutes: 기본 타이머 시간 — 분 (0이면 스톱워치 모드)
  - default_timer_seconds: 기본 타이머 시간 — 초 (0~59, 초 단위 지원 추가)
"""

import json
import os

# deploy for Render: 파일 경로를 config에서 중앙 관리
from config import SETTINGS_DIR

# 기본 설정값 — 파일이 없을 때 이 값이 사용된다
DEFAULT_SETTINGS = {
    "nickname": "",
    "default_timer_minutes": 0,
    "default_timer_seconds": 0,  # 초 단위 지원 추가
}


# ── 데이터 로드/저장 (분리) ──────────────────────────────────────


def _settings_filepath(username: str) -> str:
    """사용자별 설정 파일 경로를 반환한다."""
    return os.path.join(SETTINGS_DIR, f"{username}.json")


def _load_json(filepath: str) -> dict:
    """JSON 파일에서 설정을 읽어 반환한다. 파일이 없으면 빈 딕셔너리."""
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_json(filepath: str, data: dict) -> None:
    """설정을 JSON 파일에 저장한다. 디렉터리가 없으면 자동 생성."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ── 설정 조회 ────────────────────────────────────────────────────


def load_settings(username: str) -> dict:
    """
    사용자 설정을 반환한다.

    흐름: 파일 로드 → 기본값과 병합 → 반환
    파일이 없으면 기본 설정을 반환하고, 누락된 키는 기본값으로 채운다.
    """
    filepath = _settings_filepath(username)
    saved = _load_json(filepath)

    # 기본값과 병합 — 저장된 값이 기본값을 덮어쓴다
    settings = {**DEFAULT_SETTINGS, **saved}
    return settings


# ── 설정 변경 ────────────────────────────────────────────────────


def update_nickname(username: str, nickname: str) -> tuple[bool, str]:
    """
    닉네임을 변경한다.

    검증: 빈 문자열 허용 (기본 username 사용), 20자 이하
    """
    nickname = nickname.strip()
    if len(nickname) > 20:
        return False, "닉네임은 20자 이하로 입력해주세요."

    filepath = _settings_filepath(username)
    settings = {**DEFAULT_SETTINGS, **_load_json(filepath)}
    settings["nickname"] = nickname
    _save_json(filepath, settings)
    return True, "닉네임이 변경되었습니다."


def update_default_timer(username: str, minutes: int, seconds: int = 0) -> tuple[bool, str]:
    """
    기본 타이머 시간을 변경한다. (초 단위 지원 추가)

    검증: 분 0~1440, 초 0~59, 합산 시간이 0이면 스톱워치 모드
    """
    if minutes < 0 or minutes > 1440:
        return False, "분은 0~1440 사이로 입력해주세요."
    if seconds < 0 or seconds > 59:
        return False, "초는 0~59 사이로 입력해주세요."

    filepath = _settings_filepath(username)
    settings = {**DEFAULT_SETTINGS, **_load_json(filepath)}
    settings["default_timer_minutes"] = minutes
    settings["default_timer_seconds"] = seconds  # 초 단위 지원 추가
    _save_json(filepath, settings)

    total = minutes * 60 + seconds
    if total == 0:
        return True, "기본 타이머가 스톱워치 모드로 설정되었습니다."
    # 초 단위 지원 추가: 분+초 형태로 메시지 표시
    label = format_timer_label(minutes, seconds)
    return True, f"기본 타이머가 {label}(으)로 설정되었습니다."


def format_timer_label(minutes: int, seconds: int) -> str:
    """분·초를 읽기 좋은 문자열로 변환한다. (초 단위 지원 추가)"""
    parts = []
    if minutes > 0:
        parts.append(f"{minutes}분")
    if seconds > 0:
        parts.append(f"{seconds}초")
    return " ".join(parts) if parts else "0초"


def get_display_name(username: str) -> str:
    """표시 이름을 반환한다. 닉네임이 있으면 닉네임, 없으면 username."""
    settings = load_settings(username)
    return settings["nickname"] if settings["nickname"] else username
