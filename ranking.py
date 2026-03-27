"""
누적 시간 랭킹 시스템 추가 — ranking.py

스탑워치 사용 시간을 누적 저장하고, 전체 사용자를 순위 순으로 정렬하여 반환한다.
저장 형식: data/rankings.json
{
    "username": {
        "total_sec": 125.75,
        "last_updated": "2026-03-27T12:34:56.789Z"
    },
    ...
}
"""

import json
import os
from datetime import datetime, timezone

# 누적 시간 랭킹 시스템 추가 — 저장 파일 경로 (data/ 디렉터리 사용)
# deploy for Render: 파일 경로를 config에서 중앙 관리
from config import RANKING_FILE


def load_ranking_data() -> dict:
    """
    rankings.json에서 랭킹 데이터를 읽어 딕셔너리로 반환한다.

    파일이 없거나 손상되었을 경우 빈 딕셔너리를 반환한다.

    Returns:
        {username: {"total_sec": float, "last_updated": str}, ...}
    """
    if not os.path.exists(RANKING_FILE):
        return {}

    try:
        with open(RANKING_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            # 데이터 무결성 검사: 딕셔너리가 아니면 초기화
            if not isinstance(data, dict):
                return {}
            return data
    except (json.JSONDecodeError, OSError):
        # 데이터 손상 시 예외 처리 — 빈 상태로 복구
        return {}


def save_ranking_data(data: dict) -> None:
    """
    랭킹 데이터를 rankings.json에 저장한다.

    파일이 없으면 자동 생성한다.

    Args:
        data: {username: {"total_sec": float, "last_updated": str}, ...}
    """
    os.makedirs(os.path.dirname(RANKING_FILE), exist_ok=True)
    with open(RANKING_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def update_user_ranking(username: str, elapsed_sec: float) -> tuple[bool, str]:
    """
    특정 사용자의 누적 스탑워치 시간을 갱신한다.

    스탑워치가 정지될 때 호출된다.
    일시정지 후 재시작해도 timerStop() 시점에 한 번만 누적되므로 흐름이 끊기지 않는다.

    Args:
        username:    사용자 아이디
        elapsed_sec: 이번 세션에서 측정된 스탑워치 시간 (초, 소수점 포함)

    Returns:
        (성공 여부, 메시지)
    """
    if elapsed_sec <= 0:
        return False, "유효하지 않은 시간입니다."

    try:
        data = load_ranking_data()

        # 기존 누적 시간에 이번 세션 시간을 더함
        prev_total = data.get(username, {}).get("total_sec", 0.0)
        new_total = prev_total + elapsed_sec

        data[username] = {
            "total_sec": round(new_total, 2),
            "last_updated": datetime.now(timezone.utc).isoformat(),
        }

        save_ranking_data(data)
        return True, "랭킹이 갱신되었습니다."

    except OSError as e:
        return False, f"파일 저장 오류: {e}"


def get_ranking_list() -> list[dict]:
    """
    전체 사용자를 누적 시간 내림차순으로 정렬하여 랭킹 리스트를 반환한다.

    동일 시간이면 같은 순위를 부여한다 (dense ranking).

    Returns:
        [
            {
                "rank":         int,      # 순위 (동점자 동일 순위)
                "username":     str,
                "total_sec":    float,
                "display_time": str,      # 사람이 읽기 쉬운 형식 (예: "02:05.75")
                "last_updated": str,      # ISO 8601 문자열
            },
            ...
        ]
    """
    data = load_ranking_data()

    if not data:
        return []

    # 누적 시간 내림차순 정렬
    sorted_users = sorted(
        data.items(),
        key=lambda item: item[1].get("total_sec", 0.0),
        reverse=True,
    )

    ranking = []
    current_rank = 1
    prev_total = None

    for i, (username, record) in enumerate(sorted_users):
        total_sec = record.get("total_sec", 0.0)
        last_updated = record.get("last_updated", "")

        # 공동 순위 처리: 이전과 같은 시간이면 같은 순위 유지
        if prev_total is not None and total_sec != prev_total:
            current_rank = i + 1

        ranking.append({
            "rank": current_rank,
            "username": username,
            "total_sec": total_sec,
            "display_time": _format_seconds(total_sec),
            "last_updated": last_updated,
        })

        prev_total = total_sec

    return ranking


def reset_user_ranking(username: str) -> tuple[bool, str]:
    """
    특정 사용자의 누적 랭킹 기록을 초기화한다. (관리자 전용)

    현재 세션 값과 무관하게 저장된 누적 기록만 삭제한다.

    Args:
        username: 초기화할 사용자 아이디

    Returns:
        (성공 여부, 메시지)
    """
    try:
        data = load_ranking_data()

        if username not in data:
            return False, f"'{username}'의 랭킹 기록이 없습니다."

        del data[username]
        save_ranking_data(data)
        return True, f"'{username}'의 랭킹 기록이 초기화되었습니다."

    except OSError as e:
        return False, f"파일 오류: {e}"


def reset_all_rankings() -> tuple[bool, str]:
    """
    전체 랭킹 기록을 초기화한다. (관리자 전용)

    Returns:
        (성공 여부, 메시지)
    """
    try:
        save_ranking_data({})
        return True, "전체 랭킹 기록이 초기화되었습니다."
    except OSError as e:
        return False, f"파일 오류: {e}"


def _format_seconds(total_sec: float) -> str:
    """
    초(float)를 MM:SS.cc 형식으로 변환한다.

    예: 125.75 → "02:05.75"
        7.5    → "00:07.50"

    Args:
        total_sec: 총 초 (소수점 포함)

    Returns:
        "MM:SS.cc" 형식 문자열
    """
    if total_sec < 0:
        total_sec = 0.0

    total_centisec = int(total_sec * 100)
    centisec = total_centisec % 100
    total_int_sec = total_centisec // 100
    minutes = total_int_sec // 60
    seconds = total_int_sec % 60

    return f"{minutes:02d}:{seconds:02d}.{centisec:02d}"
