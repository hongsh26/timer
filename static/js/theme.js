// ── 테마 토글 (다크/라이트) ───────────────────────────────────────
// 흐름: 페이지 로드 → localStorage에서 테마 복원 → 토글 시 저장

(function initTheme() {
    const saved = localStorage.getItem("theme");
    if (saved === "light") {
        document.documentElement.setAttribute("data-theme", "light");
    }
})();

function toggleTheme() {
    const html = document.documentElement;
    const isLight = html.getAttribute("data-theme") === "light";

    if (isLight) {
        html.removeAttribute("data-theme");
        localStorage.setItem("theme", "dark");
    } else {
        html.setAttribute("data-theme", "light");
        localStorage.setItem("theme", "light");
    }
}
