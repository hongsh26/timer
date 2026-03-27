# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Flask 기반 타이머 웹 애플리케이션. 로그인/회원가입 인증과 관리자 계정 관리 기능을 포함한다.
UI와 코드 주석은 한국어로 작성되어 있다.

## Running the Application

```bash
pip install flask
python app.py
```

서버는 `http://localhost:5000`에서 실행된다 (debug=True).

## Architecture

- **`app.py`** — Flask 라우트 및 접근 제어 데코레이터 (`login_required`, `admin_required`)
- **`auth.py`** — 인증/사용자 관리 모듈. `users.txt` 평문 파일 기반이며, DB 전환 시 이 모듈의 함수들만 교체하도록 설계됨
- **`users.txt`** — `username:password` 형식의 사용자 데이터. 관리자 계정은 `admin` (auth.py의 `ADMIN_USERNAME` 상수)

접근 제어 흐름: 공개(`/login`, `/register`) → 로그인 필요(`/timer`) → 관리자 전용(`/admin/*`)

프론트엔드는 Jinja2 템플릿(`templates/`) + 분리된 CSS(`static/css/`) + JS(`static/js/`). 타이머 로직은 전부 클라이언트 사이드 JavaScript(`static/js/timer.js`).

### auth.py 함수 인터페이스

DB 전환 시 아래 함수들의 시그니처를 유지하고 내부 구현만 교체:

- `authenticate_user(username, password) → (bool, str)`
- `register_user(username, password) → (bool, str)`
- `is_admin(username) → bool`
- `get_all_users() → (bool, list[str] | str)`
- `delete_user(username) → (bool, str)`
- `reset_password(username, new_password) → (bool, str)`

모든 변경 함수는 `(성공여부, 메시지)` 튜플을 반환한다.

### 템플릿 구조

`base.html`이 레이아웃과 flash 메시지 렌더링을 담당하며, 나머지 템플릿이 `{% block content %}`와 `{% block scripts %}`를 오버라이드한다.

## Key Design Decisions

- `app.secret_key`가 매 실행마다 랜덤 생성되므로 재시작 시 세션이 초기화됨
- 비밀번호는 현재 평문 저장. `auth.py`의 함수 인터페이스를 유지하면서 내부 구현만 바꾸면 DB/해싱으로 전환 가능
- 관리자 계정(`admin`)은 삭제 불가 — `delete_user()`에서 차단됨
- `main.py`는 프로젝트와 무관한 테스트 파일
