"""Flask 타이머 웹 애플리케이션."""

import os  # deploy for Render: PORT·SECRET_KEY 환경변수 읽기용
import secrets
from functools import wraps

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from auth import (
    authenticate_user,
    block_user,
    change_password,
    delete_user,
    get_all_users,
    is_admin,
    is_blocked,
    register_user,
    reset_password,
    unblock_user,
)
from history import get_statistics, load_records, save_record
from settings import (
    get_display_name,
    load_settings,
    update_default_timer,
    update_nickname,
)
from logger import (
    load_logs,
    log_admin_action,
    log_error,
    log_login_fail,
    log_login_success,
    log_timer_save,
)
from notice import (
    delete_notice,
    get_all_notices,
    get_unread_notices,
    mark_all_read,
    mark_notice_read,
    save_notice,
)

# 누적 시간 랭킹 시스템 추가
from ranking import (
    get_ranking_list,
    reset_all_rankings,
    reset_user_ranking,
    update_user_ranking,
)

app = Flask(__name__)

# deploy for Render: SECRET_KEY 환경변수에서 읽기
# 환경변수가 없으면 랜덤 생성 → 재시작마다 세션 초기화됨 (개발 환경 허용)
# Render 배포 시에는 반드시 SECRET_KEY 환경변수를 설정할 것 (render.yaml 또는 대시보드)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)


# ── 템플릿 전역 변수: 읽지 않은 공지를 모든 페이지에 자동 주입 ────


@app.context_processor
def inject_unread_notices():
    """로그인 상태이면 읽지 않은 공지를 템플릿 컨텍스트에 주입한다."""
    if "username" in session:
        return {"unread_notices": get_unread_notices(session["username"])}
    return {"unread_notices": []}


# ── 접근 제어 데코레이터 ──────────────────────────────────────────


def login_required(f):
    """세션에 로그인 정보가 없으면 로그인 페이지로 리다이렉트."""

    @wraps(f)
    def decorated(*args, **kwargs):
        if "username" not in session:
            flash("로그인이 필요합니다.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)

    return decorated


def admin_required(f):
    """관리자가 아니면 타이머 페이지로 리다이렉트."""

    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if not is_admin(session["username"]):
            flash("관리자만 접근할 수 있습니다.", "error")
            return redirect(url_for("timer"))
        return f(*args, **kwargs)

    return decorated


# ── 라우트 ─────────────────────────────────────────────────────────


@app.route("/")
def index():
    """루트 → 로그인 상태면 타이머, 아니면 로그인 페이지."""
    if "username" in session:
        return redirect(url_for("timer"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    """로그인 페이지 및 인증 처리."""
    if "username" in session:
        return redirect(url_for("timer"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("아이디와 비밀번호를 모두 입력해주세요.", "error")
            return render_template("login.html")

        success, message = authenticate_user(username, password)

        if success:
            # 흐름: 인증 성공 → 로그 기록 → 세션 생성 → 타이머 페이지로
            log_login_success(username)
            session["username"] = username
            return redirect(url_for("timer"))

        # 흐름: 인증 실패 → 실패 로그 기록 → 에러 메시지 표시
        log_login_fail(username, message)
        flash(message, "error")

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    """회원가입 페이지 및 처리."""
    if "username" in session:
        return redirect(url_for("timer"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        password_confirm = request.form.get("password_confirm", "")

        if password != password_confirm:
            flash("비밀번호가 서로 일치하지 않습니다.", "error")
            return render_template("register.html")

        success, message = register_user(username, password)

        if success:
            flash(message, "info")
            return redirect(url_for("login"))

        flash(message, "error")

    return render_template("register.html")


@app.route("/logout")
def logout():
    """세션을 제거하고 로그인 페이지로 이동."""
    session.clear()
    flash("로그아웃 되었습니다.", "info")
    return redirect(url_for("login"))


@app.route("/timer")
@login_required
def timer():
    """타이머 페이지 — 로그인된 사용자만 접근 가능."""
    # 흐름: 사용자 설정 로드 → 닉네임·기본 타이머 시간을 템플릿에 전달
    username = session["username"]
    user_settings = load_settings(username)
    display_name = get_display_name(username)
    # 초 단위 지원 추가: 분과 초를 모두 템플릿에 전달
    return render_template(
        "timer.html",
        username=username,
        display_name=display_name,
        is_admin=is_admin(username),
        default_timer_minutes=user_settings["default_timer_minutes"],
        default_timer_seconds=user_settings.get("default_timer_seconds", 0),
    )


# ── 타이머 기록 라우트 ─────────────────────────────────────────────
# 흐름: 타이머 종료(JS) → /api/save-record 호출 → history.save_record() → JSON 파일 저장


@app.route("/api/save-record", methods=["POST"])
@login_required
def api_save_record():
    """타이머 종료 시 기록을 저장하는 API 엔드포인트."""
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"success": False, "message": "잘못된 요청입니다."}), 400

    duration = int(data.get("duration_sec", 0))
    category = data.get("category", "")

    success, message = save_record(
        username=session["username"],
        start_time=data.get("start_time", ""),
        end_time=data.get("end_time", ""),
        duration_sec=duration,
        category=category,
    )

    # 흐름: 기록 저장 성공 → 타이머 사용 로그 기록
    if success:
        log_timer_save(session["username"], duration, category)

    return jsonify({"success": success, "message": message})


@app.route("/history")
@login_required
def history():
    """히스토리 페이지 — 사용자별 기록 목록과 통계를 표시한다."""
    # 흐름: 기록 로드 → 통계 계산 → 템플릿 렌더링
    username = session["username"]
    records = load_records(username)
    stats = get_statistics(username)
    return render_template(
        "history.html",
        username=username,
        is_admin=is_admin(username),
        records=records,
        stats=stats,
    )


# ── 마이페이지 라우트 ──────────────────────────────────────────────
# 흐름: 마이페이지 → 설정 조회/변경, 기록 요약 표시


@app.route("/mypage")
@login_required
def mypage():
    """마이페이지 — 사용자 정보, 최근 기록 요약, 설정 관리."""
    username = session["username"]
    user_settings = load_settings(username)
    display_name = get_display_name(username)
    stats = get_statistics(username)
    recent = load_records(username)[:5]
    return render_template(
        "mypage.html",
        username=username,
        display_name=display_name,
        is_admin=is_admin(username),
        settings=user_settings,
        stats=stats,
        recent_records=recent,
    )


@app.route("/mypage/nickname", methods=["POST"])
@login_required
def mypage_nickname():
    """닉네임 변경 처리."""
    nickname = request.form.get("nickname", "").strip()
    success, message = update_nickname(session["username"], nickname)
    flash(message, "info" if success else "error")
    return redirect(url_for("mypage"))


@app.route("/mypage/default-timer", methods=["POST"])
@login_required
def mypage_default_timer():
    """기본 타이머 시간 변경 처리. (초 단위 지원 추가)"""
    try:
        minutes = int(request.form.get("default_timer_minutes", 0))
        seconds = int(request.form.get("default_timer_seconds", 0))
    except ValueError:
        flash("올바른 숫자를 입력해주세요.", "error")
        return redirect(url_for("mypage"))

    success, message = update_default_timer(session["username"], minutes, seconds)
    flash(message, "info" if success else "error")
    return redirect(url_for("mypage"))


@app.route("/mypage/password", methods=["POST"])
@login_required
def mypage_password():
    """비밀번호 변경 처리."""
    current = request.form.get("current_password", "")
    new_pw = request.form.get("new_password", "")
    confirm = request.form.get("new_password_confirm", "")

    if not current or not new_pw:
        flash("모든 비밀번호 필드를 입력해주세요.", "error")
        return redirect(url_for("mypage"))

    if new_pw != confirm:
        flash("새 비밀번호가 서로 일치하지 않습니다.", "error")
        return redirect(url_for("mypage"))

    success, message = change_password(session["username"], current, new_pw)
    flash(message, "info" if success else "error")
    return redirect(url_for("mypage"))


# ── 관리자 라우트 ──────────────────────────────────────────────────


@app.route("/admin")
@admin_required
def admin_panel():
    """관리자 패널 — 사용자 목록 및 차단 상태 조회."""
    success, result = get_all_users()
    if not success:
        flash(result, "error")
        return redirect(url_for("timer"))

    # 각 사용자의 차단 상태를 함께 전달
    user_status = [{"name": u, "blocked": is_blocked(u)} for u in result]
    return render_template(
        "admin.html",
        users=result,
        user_status=user_status,
        username=session["username"],
    )


@app.route("/admin/delete/<target>", methods=["POST"])
@admin_required
def admin_delete(target):
    """사용자 삭제."""
    success, message = delete_user(target)
    if success:
        log_admin_action(session["username"], "사용자 삭제", target)
    flash(message, "info" if success else "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/block/<target>", methods=["POST"])
@admin_required
def admin_block(target):
    """사용자 차단 — 로그인 불가 처리."""
    success, message = block_user(target)
    if success:
        log_admin_action(session["username"], "사용자 차단", target)
    flash(message, "info" if success else "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/unblock/<target>", methods=["POST"])
@admin_required
def admin_unblock(target):
    """사용자 차단 해제."""
    success, message = unblock_user(target)
    if success:
        log_admin_action(session["username"], "차단 해제", target)
    flash(message, "info" if success else "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/user-records/<target>")
@admin_required
def admin_user_records(target):
    """특정 사용자의 타이머 기록 조회."""
    records = load_records(target)
    stats = get_statistics(target)
    return render_template(
        "admin_user_records.html",
        target=target,
        records=records,
        stats=stats,
        username=session["username"],
    )


@app.route("/admin/reset-password", methods=["POST"])
@admin_required
def admin_reset_password():
    """사용자 비밀번호 초기화."""
    target = request.form.get("username", "").strip()
    new_password = request.form.get("new_password", "")

    if not target or not new_password:
        flash("사용자와 새 비밀번호를 모두 입력해주세요.", "error")
        return redirect(url_for("admin_panel"))

    success, message = reset_password(target, new_password)
    if success:
        log_admin_action(session["username"], "비밀번호 초기화", target)
    flash(message, "info" if success else "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/notices")
@admin_required
def admin_notices():
    """공지 관리 페이지 — 공지 목록 조회 및 작성."""
    notices = get_all_notices()
    return render_template(
        "admin_notices.html", notices=notices, username=session["username"]
    )


@app.route("/admin/notices/create", methods=["POST"])
@admin_required
def admin_notice_create():
    """새 공지 등록."""
    title = request.form.get("title", "").strip()
    message = request.form.get("message", "").strip()

    success, msg = save_notice(title, message)
    if success:
        log_admin_action(session["username"], "공지 등록", title)
    flash(msg, "info" if success else "error")
    return redirect(url_for("admin_notices"))


@app.route("/admin/notices/delete/<int:notice_id>", methods=["POST"])
@admin_required
def admin_notice_delete(notice_id):
    """공지 삭제."""
    success, msg = delete_notice(notice_id)
    if success:
        log_admin_action(session["username"], "공지 삭제", str(notice_id))
    flash(msg, "info" if success else "error")
    return redirect(url_for("admin_notices"))


# ── 공지 읽음 처리 API ──────────────────────────────────────────


@app.route("/api/notice/read", methods=["POST"])
@login_required
def api_notice_read():
    """개별 공지 읽음 처리."""
    data = request.get_json(silent=True)
    if not data or "notice_id" not in data:
        return jsonify({"success": False}), 400
    mark_notice_read(session["username"], data["notice_id"])
    return jsonify({"success": True})


@app.route("/api/notice/read-all", methods=["POST"])
@login_required
def api_notice_read_all():
    """모든 공지 읽음 처리."""
    mark_all_read(session["username"])
    return jsonify({"success": True})


# ── 누적 시간 랭킹 시스템 추가 — 랭킹 라우트 ─────────────────────────────


@app.route("/ranking")
@login_required
def ranking():
    """랭킹 페이지 — 전체 사용자의 스탑워치 누적 시간을 순위 순으로 표시."""
    # 흐름: 랭킹 데이터 로드 → 정렬 → 현재 사용자 강조 → 템플릿 렌더링
    username = session["username"]
    ranking_list = get_ranking_list()

    # 현재 사용자의 순위 정보를 별도로 추출
    my_entry = next((r for r in ranking_list if r["username"] == username), None)

    return render_template(
        "ranking.html",
        username=username,
        is_admin=is_admin(username),
        ranking_list=ranking_list,
        my_entry=my_entry,
    )


@app.route("/api/update-ranking", methods=["POST"])
@login_required
def api_update_ranking():
    """
    스탑워치 종료 시 누적 시간을 갱신하는 API 엔드포인트.

    누적 시간 랭킹 시스템 추가 — JS의 timerStop()에서 호출된다.
    """
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"success": False, "message": "잘못된 요청입니다."}), 400

    elapsed_sec = data.get("elapsed_sec", 0)

    # 유효성 검사: 양수인 숫자여야 함
    try:
        elapsed_sec = float(elapsed_sec)
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "유효하지 않은 시간 값입니다."}), 400

    success, message = update_user_ranking(session["username"], elapsed_sec)
    return jsonify({"success": success, "message": message})


@app.route("/admin/ranking/reset-user", methods=["POST"])
@admin_required
def admin_ranking_reset_user():
    """특정 사용자의 랭킹 기록 초기화 — 관리자 전용."""
    target = request.form.get("username", "").strip()
    if not target:
        flash("사용자를 입력해주세요.", "error")
        return redirect(url_for("ranking"))

    success, message = reset_user_ranking(target)
    if success:
        log_admin_action(session["username"], "랭킹 초기화", target)
    flash(message, "info" if success else "error")
    return redirect(url_for("ranking"))


@app.route("/admin/ranking/reset-all", methods=["POST"])
@admin_required
def admin_ranking_reset_all():
    """전체 랭킹 초기화 — 관리자 전용."""
    success, message = reset_all_rankings()
    if success:
        log_admin_action(session["username"], "전체 랭킹 초기화", "all")
    flash(message, "info" if success else "error")
    return redirect(url_for("ranking"))


@app.route("/admin/logs")
@admin_required
def admin_logs():
    """로그 조회 페이지 — 시스템 로그를 표 형태로 표시."""
    logs = load_logs()
    return render_template("admin_logs.html", logs=logs, username=session["username"])


# ── 에러 핸들러 ────────────────────────────────────────────────────


@app.errorhandler(404)
def not_found(_e):
    log_error(session.get("username", "anonymous"), f"404 — {request.path}")
    return render_template("error.html", code=404, message="페이지를 찾을 수 없습니다."), 404


@app.errorhandler(500)
def internal_error(_e):
    log_error(session.get("username", "anonymous"), f"500 — {request.path}")
    return render_template("error.html", code=500, message="서버 내부 오류가 발생했습니다."), 500


if __name__ == "__main__":
    # deploy for Render: PORT 환경변수 지원, debug는 FLASK_DEBUG 환경변수로 제어
    # 로컬: python app.py → localhost:5000, debug=True
    # Render: gunicorn이 직접 실행하므로 이 블록은 호출되지 않음
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "true").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug)
