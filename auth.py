"""
인증 모듈 — 사용자 검증 로직을 분리하여 향후 DB 전환이 용이하도록 구성.

현재: users.txt (평문 텍스트 파일) 기반
향후: authenticate_user() 내부만 DB 쿼리로 교체하면 됨.

차단: blocked.txt에 차단된 사용자 목록을 저장. 차단된 사용자는 로그인 불가.
"""

import os

# deploy for Render: 파일 경로를 config에서 중앙 관리
from config import USERS_FILE, BLOCKED_FILE

ADMIN_USERNAME = "admin"


def _load_users_from_file(filepath: str) -> dict[str, str]:
    """텍스트 파일에서 사용자 목록을 읽어 {username: password} 딕셔너리로 반환."""
    users: dict[str, str] = {}

    if not os.path.exists(filepath):
        raise FileNotFoundError(f"사용자 파일을 찾을 수 없습니다: {filepath}")

    with open(filepath, "r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if ":" not in line:
                raise ValueError(
                    f"users.txt {line_no}번째 줄 형식 오류 — 'username:password' 형식이어야 합니다."
                )
            username, password = line.split(":", maxsplit=1)
            users[username.strip()] = password.strip()

    return users


def authenticate_user(username: str, password: str) -> tuple[bool, str]:
    """
    사용자 인증을 수행한다.

    Returns:
        (성공 여부, 메시지)
    """
    try:
        users = _load_users_from_file(USERS_FILE)
    except FileNotFoundError:
        return False, "서버 오류: 사용자 데이터를 불러올 수 없습니다. 관리자에게 문의하세요."
    except ValueError as e:
        return False, f"서버 오류: 사용자 데이터 형식이 올바르지 않습니다. ({e})"

    if username not in users:
        return False, "존재하지 않는 사용자입니다."

    if users[username] != password:
        return False, "비밀번호가 일치하지 않습니다."

    # 차단된 사용자 체크 — 인증 성공 후 차단 여부 확인
    if is_blocked(username):
        return False, "차단된 계정입니다. 관리자에게 문의하세요."

    return True, "로그인 성공"


def register_user(username: str, password: str) -> tuple[bool, str]:
    """
    새 사용자를 등록한다.

    Returns:
        (성공 여부, 메시지)
    """
    if not username or not password:
        return False, "아이디와 비밀번호를 모두 입력해주세요."

    if ":" in username:
        return False, "아이디에 ':' 문자는 사용할 수 없습니다."

    if len(username) < 2:
        return False, "아이디는 2자 이상이어야 합니다."

    if len(password) < 4:
        return False, "비밀번호는 4자 이상이어야 합니다."

    try:
        users = _load_users_from_file(USERS_FILE)
    except FileNotFoundError:
        users = {}
    except ValueError as e:
        return False, f"서버 오류: 사용자 데이터 형식이 올바르지 않습니다. ({e})"

    if username in users:
        return False, "이미 존재하는 아이디입니다."

    with open(USERS_FILE, "a", encoding="utf-8") as f:
        f.write(f"{username}:{password}\n")

    return True, "회원가입이 완료되었습니다. 로그인해주세요."


def is_admin(username: str) -> bool:
    """관리자 여부를 확인한다."""
    return username == ADMIN_USERNAME


def get_all_users() -> tuple[bool, str | list[str]]:
    """
    전체 사용자 목록을 반환한다.

    Returns:
        (성공 여부, 사용자 목록 또는 에러 메시지)
    """
    try:
        users = _load_users_from_file(USERS_FILE)
    except FileNotFoundError:
        return False, "사용자 파일을 찾을 수 없습니다."
    except ValueError as e:
        return False, str(e)

    return True, list(users.keys())


def delete_user(username: str) -> tuple[bool, str]:
    """사용자를 삭제한다."""
    if username == ADMIN_USERNAME:
        return False, "관리자 계정은 삭제할 수 없습니다."

    try:
        users = _load_users_from_file(USERS_FILE)
    except (FileNotFoundError, ValueError) as e:
        return False, f"서버 오류: {e}"

    if username not in users:
        return False, "존재하지 않는 사용자입니다."

    del users[username]
    _save_users_to_file(USERS_FILE, users)
    return True, f"'{username}' 계정이 삭제되었습니다."


def change_password(username: str, current_password: str, new_password: str) -> tuple[bool, str]:
    """사용자 본인이 비밀번호를 변경한다. 현재 비밀번호 확인 후 변경."""
    if len(new_password) < 4:
        return False, "새 비밀번호는 4자 이상이어야 합니다."

    try:
        users = _load_users_from_file(USERS_FILE)
    except (FileNotFoundError, ValueError) as e:
        return False, f"서버 오류: {e}"

    if username not in users:
        return False, "존재하지 않는 사용자입니다."

    if users[username] != current_password:
        return False, "현재 비밀번호가 일치하지 않습니다."

    if current_password == new_password:
        return False, "새 비밀번호가 현재 비밀번호와 같습니다."

    users[username] = new_password
    _save_users_to_file(USERS_FILE, users)
    return True, "비밀번호가 변경되었습니다."


def reset_password(username: str, new_password: str) -> tuple[bool, str]:
    """사용자의 비밀번호를 초기화한다."""
    if len(new_password) < 4:
        return False, "비밀번호는 4자 이상이어야 합니다."

    try:
        users = _load_users_from_file(USERS_FILE)
    except (FileNotFoundError, ValueError) as e:
        return False, f"서버 오류: {e}"

    if username not in users:
        return False, "존재하지 않는 사용자입니다."

    users[username] = new_password
    _save_users_to_file(USERS_FILE, users)
    return True, f"'{username}' 비밀번호가 변경되었습니다."


def _save_users_to_file(filepath: str, users: dict[str, str]) -> None:
    """사용자 딕셔너리를 텍스트 파일에 저장한다."""
    with open(filepath, "w", encoding="utf-8") as f:
        for username, password in users.items():
            f.write(f"{username}:{password}\n")


# ── 차단 관리 ────────────────────────────────────────────────────


def _load_blocked() -> set[str]:
    """차단 목록 파일에서 차단된 사용자 집합을 반환한다. 파일이 없으면 빈 집합."""
    if not os.path.exists(BLOCKED_FILE):
        return set()
    with open(BLOCKED_FILE, "r", encoding="utf-8") as f:
        return {line.strip() for line in f if line.strip()}


def _save_blocked(blocked: set[str]) -> None:
    """차단된 사용자 집합을 파일에 저장한다."""
    with open(BLOCKED_FILE, "w", encoding="utf-8") as f:
        for username in sorted(blocked):
            f.write(f"{username}\n")


def is_blocked(username: str) -> bool:
    """사용자가 차단되었는지 확인한다."""
    return username in _load_blocked()


def block_user(username: str) -> tuple[bool, str]:
    """사용자를 차단한다 (로그인 불가 처리)."""
    if username == ADMIN_USERNAME:
        return False, "관리자 계정은 차단할 수 없습니다."

    blocked = _load_blocked()
    if username in blocked:
        return False, f"'{username}'은(는) 이미 차단된 사용자입니다."

    blocked.add(username)
    _save_blocked(blocked)
    return True, f"'{username}'이(가) 차단되었습니다."


def unblock_user(username: str) -> tuple[bool, str]:
    """사용자 차단을 해제한다."""
    blocked = _load_blocked()
    if username not in blocked:
        return False, f"'{username}'은(는) 차단 목록에 없습니다."

    blocked.discard(username)
    _save_blocked(blocked)
    return True, f"'{username}' 차단이 해제되었습니다."
