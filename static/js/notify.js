// ── 브라우저 알림 모듈 ────────────────────────────────────────────
// 흐름: 이벤트 발생 → sendNotify() 호출 → 권한 확인 → 브라우저 알림 or fallback

/**
 * 브라우저가 Notification API를 지원하는지 확인한다.
 */
function isNotificationSupported() {
    return "Notification" in window;
}

/**
 * 알림 권한을 요청한다.
 * 흐름: 지원 여부 확인 → 권한 상태 체크 → 미결정이면 요청
 */
function requestNotificationPermission() {
    if (!isNotificationSupported()) return;
    if (Notification.permission === "default") {
        Notification.requestPermission();
    }
}

/**
 * 브라우저 알림을 전송한다.
 * Notification API 미지원 또는 권한 거부 시 fallback(인페이지 배너)을 표시한다.
 *
 * @param {string} title - 알림 제목
 * @param {string} body  - 알림 본문 (커스터마이징 가능)
 * @param {object} options - 추가 옵션 (tag, icon 등)
 */
function sendNotify(title, body, options = {}) {
    // 브라우저 알림 시도
    if (isNotificationSupported() && Notification.permission === "granted") {
        const notification = new Notification(title, {
            body: body,
            tag: options.tag || "timer-notify",
            ...options,
        });
        // 클릭 시 창 포커스
        notification.onclick = function () {
            window.focus();
            notification.close();
        };
        return;
    }

    // fallback: 인페이지 알림 배너 표시
    showFallbackNotify(title, body);
}

/**
 * Notification API를 사용할 수 없을 때 페이지 내 배너로 알림을 표시한다.
 * 흐름: 배너 생성 → DOM에 삽입 → 5초 후 자동 제거
 */
function showFallbackNotify(title, body) {
    const banner = document.createElement("div");
    banner.className = "notify-banner";
    banner.innerHTML = `<strong>${title}</strong><span>${body}</span>`;
    document.body.appendChild(banner);

    // 애니메이션을 위해 약간 지연 후 visible 클래스 추가
    requestAnimationFrame(() => banner.classList.add("visible"));

    // 5초 후 자동 제거
    setTimeout(() => {
        banner.classList.remove("visible");
        banner.addEventListener("transitionend", () => banner.remove());
    }, 5000);

    // 클릭으로 즉시 닫기
    banner.addEventListener("click", () => {
        banner.classList.remove("visible");
        banner.addEventListener("transitionend", () => banner.remove());
    });
}

// ── 공지 알림 배너 ──────────────────────────────────────────────
// 흐름: 페이지 로드 → 읽지 않은 공지 확인 → 인페이지 공지 배너 표시

/**
 * 공지 배너를 닫고 읽음 처리한다.
 */
function dismissNotice(noticeId, element) {
    // 서버에 읽음 처리 요청
    fetch("/api/notice/read", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ notice_id: noticeId }),
    });

    // 배너 제거 애니메이션
    element.classList.remove("visible");
    element.addEventListener("transitionend", () => element.remove());
}

/**
 * 모든 공지를 읽음 처리한다.
 */
function dismissAllNotices() {
    fetch("/api/notice/read-all", { method: "POST" });

    document.querySelectorAll(".notice-banner").forEach((el) => {
        el.classList.remove("visible");
        el.addEventListener("transitionend", () => el.remove());
    });
}

/**
 * 읽지 않은 공지가 있으면 배너를 표시한다.
 * 페이지 로드 시 자동 호출된다.
 */
function showUnreadNotices() {
    // UNREAD_NOTICES는 템플릿에서 JSON으로 주입된다
    if (typeof UNREAD_NOTICES === "undefined" || UNREAD_NOTICES.length === 0) return;

    const container = document.createElement("div");
    container.className = "notice-container";
    container.id = "notice-container";

    // 여러 개 공지가 있으면 "모두 읽음" 버튼
    if (UNREAD_NOTICES.length > 1) {
        const dismissAll = document.createElement("button");
        dismissAll.className = "btn btn-sm btn-outline notice-dismiss-all";
        dismissAll.textContent = "모두 읽음";
        dismissAll.onclick = dismissAllNotices;
        container.appendChild(dismissAll);
    }

    UNREAD_NOTICES.forEach((notice) => {
        const banner = document.createElement("div");
        banner.className = "notice-banner";
        banner.innerHTML =
            `<div class="notice-content">` +
            `<strong>${notice.title}</strong>` +
            `<span>${notice.message}</span>` +
            `<small>${notice.created_at}</small>` +
            `</div>` +
            `<button class="notice-close" onclick="dismissNotice(${notice.id}, this.parentElement)">&#x2715;</button>`;
        container.appendChild(banner);
        // 애니메이션 트리거
        requestAnimationFrame(() => banner.classList.add("visible"));
    });

    document.body.appendChild(container);
}

// 페이지 로드 시 알림 권한 요청 + 공지 표시
document.addEventListener("DOMContentLoaded", () => {
    requestNotificationPermission();
    showUnreadNotices();
});
