"""
deploy for Render — 파일 경로 중앙 관리 모듈

모든 모듈의 데이터 파일 경로를 이 파일 한 곳에서 관리한다.

로컬 개발:   DATA_BASE_DIR = 프로젝트 루트 (기본값, 환경변수 미설정 시)
Render 배포: DATA_BASE_DIR = /data  (Persistent Disk 마운트 경로)

Render에서 Persistent Disk 없이 쓸 경우, 재배포 시 모든 파일 데이터가
초기화된다는 점에 주의한다. (README의 '파일 기반 데이터 주의사항' 참고)
"""

import os

# deploy for Render: 데이터 저장 루트를 환경변수로 교체 가능
# 기본값: 프로젝트 디렉터리 (로컬 개발 환경)
_PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_BASE_DIR = os.environ.get("DATA_BASE_DIR", _PROJECT_DIR)

# ── 파일/디렉터리 경로 상수 (모든 모듈이 여기서 import) ───────────

# 인증 관련
USERS_FILE   = os.path.join(DATA_BASE_DIR, "users.txt")
BLOCKED_FILE = os.path.join(DATA_BASE_DIR, "blocked.txt")

# 로그
LOGS_FILE = os.path.join(DATA_BASE_DIR, "logs.txt")

# 공지
NOTICES_FILE     = os.path.join(DATA_BASE_DIR, "notices.json")
NOTICES_READ_DIR = os.path.join(DATA_BASE_DIR, "notices_read")

# 타이머 기록 (data/{username}.json)
RECORDS_DIR = os.path.join(DATA_BASE_DIR, "data")

# 사용자 설정 (settings/{username}.json)
SETTINGS_DIR = os.path.join(DATA_BASE_DIR, "settings")

# 랭킹
RANKING_FILE = os.path.join(DATA_BASE_DIR, "data", "rankings.json")
