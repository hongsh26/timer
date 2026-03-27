"""
타이머 기록 모듈 — 사용자별 JSON 파일로 기록을 관리한다.

흐름: 타이머 종료 → save_record() → data/{username}.json 에 기록 추가
     히스토리 조회 → load_records() → 기록 목록 반환
     통계 계산 → get_statistics() → 누적·카테고리별 시간 집계
"""

import json
import os
from datetime import datetime

# deploy for Render: 파일 경로를 config에서 중앙 관리
from config import RECORDS_DIR as DATA_DIR


def _user_filepath(username: str) -> str:
    """사용자별 JSON 파일 경로를 반환한다."""
    return os.path.join(DATA_DIR, f"{username}.json")


# ── 데이터 로드/저장 (분리) ──────────────────────────────────────


def _load_json(filepath: str) -> list[dict]:
    """JSON 파일에서 기록 리스트를 읽어 반환한다. 파일이 없으면 빈 리스트."""
    if not os.path.exists(filepath):
        return []
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_json(filepath: str, records: list[dict]) -> None:
    """기록 리스트를 JSON 파일에 저장한다. 디렉터리가 없으면 자동 생성."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)


# ── 기록 저장 ────────────────────────────────────────────────────


def save_record(
    username: str,
    start_time: str,
    end_time: str,
    duration_sec: int,
    category: str = "",
) -> tuple[bool, str]:
    """
    타이머 기록 한 건을 저장한다.

    흐름: 기존 기록 로드 → 새 기록 추가 → 파일에 저장

    Args:
        username: 사용자 ID
        start_time: 시작 시각 (ISO 형식 문자열)
        end_time: 종료 시각 (ISO 형식 문자열)
        duration_sec: 총 사용 시간 (초)
        category: 카테고리 (선택, 기본값 "")

    Returns:
        (성공 여부, 메시지)
    """
    if duration_sec <= 0:
        return False, "기록 시간이 0초 이하입니다."

    filepath = _user_filepath(username)
    records = _load_json(filepath)

    # 새 기록 구성
    record = {
        "start_time": start_time,
        "end_time": end_time,
        "duration_sec": duration_sec,
        "category": category.strip() if category else "",
    }

    records.append(record)
    _save_json(filepath, records)

    return True, "기록이 저장되었습니다."


# ── 기록 조회 ────────────────────────────────────────────────────


def load_records(username: str) -> list[dict]:
    """사용자의 전체 기록을 최신순으로 반환한다."""
    filepath = _user_filepath(username)
    records = _load_json(filepath)
    # 최신 기록이 위에 오도록 역순 정렬
    records.reverse()
    return records


# ── 통계 계산 ────────────────────────────────────────────────────


def get_statistics(username: str) -> dict:
    """
    사용자의 기록 통계를 계산한다.

    흐름: 전체 기록 로드 → 누적 시간 합산 → 카테고리별 분류·집계

    Returns:
        {
            "total_seconds": int,          # 총 누적 시간 (초)
            "total_count": int,            # 총 기록 수
            "by_category": {               # 카테고리별 통계
                "카테고리명": {"seconds": int, "count": int},
                ...
            }
        }
    """
    filepath = _user_filepath(username)
    records = _load_json(filepath)

    total_seconds = 0
    by_category: dict[str, dict] = {}

    for r in records:
        dur = r.get("duration_sec", 0)
        total_seconds += dur

        cat = r.get("category", "") or "미분류"
        if cat not in by_category:
            by_category[cat] = {"seconds": 0, "count": 0}
        by_category[cat]["seconds"] += dur
        by_category[cat]["count"] += 1

    return {
        "total_seconds": total_seconds,
        "total_count": len(records),
        "by_category": by_category,
    }
