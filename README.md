# Flask 타이머 앱 — Render 배포 가이드

지인 전용 타이머/스탑워치 웹 서비스.
GitHub main 브랜치에 push하면 Render에서 자동으로 재배포된다.

---

## 프로젝트 구조

```
.
├── app.py              # Flask 라우트, 접근 제어 데코레이터
├── auth.py             # 로그인/회원가입/차단 처리
├── history.py          # 타이머 기록 저장·조회
├── ranking.py          # 스탑워치 누적 시간 랭킹
├── settings.py         # 사용자 설정 (닉네임, 기본 타이머)
├── logger.py           # 시스템 로그
├── notice.py           # 관리자 공지
├── config.py           # 파일 경로 중앙 관리 (DATA_BASE_DIR 환경변수)
├── requirements.txt    # 의존성 (Flask, gunicorn)
├── render.yaml         # Render 자동 배포 설정
├── users.txt           # 사용자 계정 (username:password 평문)
├── templates/          # Jinja2 HTML 템플릿
├── static/             # CSS, JS 정적 파일
│   ├── css/style.css
│   └── js/timer.js
├── data/               # 타이머 기록, 랭킹 JSON
└── settings/           # 사용자별 설정 JSON
```

---

## 1. 로컬 실행 방법

### 의존성 설치

```bash
pip install -r requirements.txt
```

### 실행

```bash
python app.py
```

브라우저에서 `http://localhost:5000` 접속.

기본 관리자 계정: `users.txt` 참고 (admin 계정이 설정되어 있음).

---

## 2. GitHub 저장소 업로드

> **중요:** `users.txt`에 비밀번호가 평문으로 저장됩니다.
> 저장소를 반드시 **Private(비공개)** 으로 설정하세요.

```bash
# 저장소 초기화 (처음 한 번만)
git init
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git

# 최초 push
git add .
git commit -m "initial commit"
git push -u origin main

# 이후 변경 사항 push
git add .
git commit -m "변경 내용 설명"
git push
```

---

## 3. Render에서 GitHub 연결 및 첫 배포

### 방법 A: render.yaml 자동 감지 (권장)

1. [render.com](https://render.com) 로그인
2. Dashboard → **New** → **Blueprint**
3. GitHub 저장소 선택
4. Render가 `render.yaml`을 읽어 자동 설정
5. **Apply** 클릭 → 첫 배포 시작

### 방법 B: 대시보드에서 직접 설정

1. Dashboard → **New** → **Web Service**
2. GitHub 저장소 연결
3. 아래 항목 입력:

| 항목 | 값 |
|------|----|
| **Runtime** | `Python` |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --timeout 120` |
| **Branch** | `main` |

4. **Environment Variables** 탭에서 추가:

| 환경변수 | 값 | 설명 |
|----------|-----|------|
| `SECRET_KEY` | Generate 버튼 클릭 | Flask 세션 암호화 키 (필수) |
| `FLASK_DEBUG` | `false` | 배포 환경에서 debug 비활성화 |
| `DATA_BASE_DIR` | (Persistent Disk 사용 시) `/data` | 데이터 파일 저장 루트 |

5. **Create Web Service** 클릭

---

## 4. main 브랜치 push 이후 자동 배포 흐름

```
로컬 수정
   ↓
git push origin main
   ↓
GitHub에 변경 감지
   ↓
Render가 자동으로 새 빌드 시작
  - pip install -r requirements.txt
  - gunicorn app:app 실행
   ↓
새 버전 자동 서비스 전환 (다운타임 최소화)
   ↓
URL 공유 중인 지인들은 새 버전 즉시 사용
```

Render 대시보드 → 서비스 선택 → **Deploys** 탭에서 배포 상태 확인 가능.

---

## 5. 파일 기반 데이터 저장의 한계와 대응

### 왜 문제인가?

Render의 무료/기본 플랜은 **Ephemeral Filesystem**을 사용한다.
즉, **재배포할 때마다 컨테이너가 새로 생성**되어 배포 이후 생긴 파일이 사라진다.

### 데이터 파일 분류

| 파일 | 내용 | 재배포 후 |
|------|------|-----------|
| `users.txt` | 사용자 계정 (로그인 필수) | **git에 포함** → 유지됨 |
| `blocked.txt` | 차단 목록 | git에 포함 시 유지 |
| `data/{user}.json` | 타이머 기록 | git에 포함 시 배포 시점까지 유지 |
| `data/rankings.json` | 누적 랭킹 | git에 포함 시 배포 시점까지 유지 |
| `settings/{user}.json` | 사용자 설정 | git에 포함 시 유지 |
| `logs.txt` | 시스템 로그 | 사라져도 무방 |
| `notices.json` | 공지 | git에 포함 시 유지 |
| `notices_read/` | 읽음 상태 | 사라져도 무방 |

### 대응 방법

#### 단기 데모 / 소규모 운영 (현재 권장)

- 데이터 파일을 **git에 포함**해서 push
- 재배포 시 push 시점의 데이터로 복구됨
- 단점: push와 push 사이에 가입한 사용자는 재배포 후 계정 유지 안됨
- **저장소는 반드시 Private로 설정** (비밀번호 평문 보호)

#### 장기 운영 (Render Persistent Disk)

1. Render 대시보드 → 서비스 → **Disks** → Add Disk
   - Mount Path: `/data`
   - Size: 1GB (월 $7)
2. 환경변수 `DATA_BASE_DIR=/data` 설정
3. `.gitignore`의 주석 해제하여 데이터 파일 git에서 제외
4. 재배포해도 `/data` 디렉터리는 유지됨

---

## 6. 접근 제어 구조

```
공개 접근 가능
  /login    — 로그인
  /register — 회원가입

로그인 필요 (login_required)
  /timer    — 타이머/스탑워치
  /history  — 기록 조회
  /ranking  — 랭킹
  /mypage   — 내 설정

관리자 전용 (admin_required)
  /admin/*  — 계정 관리, 로그, 공지
```

URL을 알아도 로그인하지 않으면 `/login`으로 리다이렉트된다.

### 확장 포인트: 초대 코드 / 공유 비밀번호 추가

현재는 기존 로그인 기반 구조를 유지한다.
추후 진입 보호 레이어를 추가하려면 `app.py`의 `login_required` 데코레이터 앞에
아래와 같은 미들웨어를 삽입할 수 있다:

```python
# app.py — 초대 코드 보호 (확장 포인트, 현재 비활성화)
# INVITE_CODE = os.environ.get("INVITE_CODE", "")
#
# @app.before_request
# def check_invite_code():
#     """
#     공개 엔드포인트 외에는 초대 코드 쿠키를 확인한다.
#     URL 공유 시 ?code=XXXX 파라미터로 최초 인증 후 쿠키 저장.
#     """
#     pass  # 필요 시 구현
```

---

## 7. 자주 하는 실수

| 상황 | 해결 |
|------|------|
| Render 배포 후 로그인이 안 됨 | `SECRET_KEY` 환경변수 설정 여부 확인 |
| 재배포 후 계정이 사라짐 | `users.txt`가 git에 포함되어 있는지 확인 |
| 재배포 후 기록이 사라짐 | Persistent Disk 설정 또는 데이터 파일을 git에 포함 |
| `gunicorn` 명령 실패 | `requirements.txt`에 `gunicorn` 포함 여부 확인 |
| 로컬에서 실행 시 포트 충돌 | `PORT=8080 python app.py`로 포트 변경 |
