// ── 상태 ──────────────────────────────────────────────────────────
let intervalId = null;
let elapsedMs = 0;           // 스톱워치: 경과 시간
let countdownMs = 0;         // 카운트다운: 남은 시간
let mode = "stopwatch";      // "stopwatch" | "countdown"
let timerStartedAt = null;   // 타이머가 처음 시작된 시각 (기록 저장용)
let countdownInitialMs = 0;  // 카운트다운 설정 시간 (기록 저장용)

const display   = document.getElementById("display");
const btnStart  = document.getElementById("btn-start");
const btnPause  = document.getElementById("btn-pause");
const btnStop   = document.getElementById("btn-stop");
const btnReset  = document.getElementById("btn-reset");
const modeLabel = document.getElementById("mode-label");

// 원형 진행 바 요소
const ringProgress = document.getElementById("timer-ring-progress");
const RING_CIRCUMFERENCE = 2 * Math.PI * 90; // r=90 → 둘레 ≈ 565.49

// ── 시간 변환 유틸 (분리) ─────────────────────────────────────────
// 초 단위 지원 추가: 시간 변환 함수를 분리하여 일관된 변환 보장

/**
 * 분과 초를 총 초(seconds)로 변환한다.
 * @param {number} minutes - 분
 * @param {number} seconds - 초 (0~59)
 * @returns {number} 총 초
 */
function toSeconds(minutes, seconds) {
    return minutes * 60 + seconds;
}

/**
 * 밀리초를 MM:SS.cc 형식 문자열로 변환한다. (소수점 시간 처리)
 * 내부 시간(ms)은 그대로 유지하고 표시만 분:초.센티초로 변경.
 * 예: 72120ms → "01:12.12", 7050ms → "00:07.05"
 * @param {number} ms - 밀리초 (소수점 포함 가능)
 * @returns {string} "MM:SS.cc" 형식 (cc = 센티초, 0.01초 단위)
 */
function formatTime(ms) {
    // 소수점 시간 처리: 밀리초를 그대로 사용하여 센티초까지 계산
    const clampedMs = Math.max(0, ms);
    const totalSec = Math.floor(clampedMs / 1000);
    // 소수점 시간 처리: 밀리초의 나머지를 센티초(0.01초)로 변환
    const centisec = String(Math.floor((clampedMs % 1000) / 10)).padStart(2, "0");
    const m = String(Math.floor(totalSec / 60)).padStart(2, "0");
    const s = String(totalSec % 60).padStart(2, "0");
    return `${m}:${s}.${centisec}`;
}

/**
 * 총 초를 "N분 N초" 형태의 라벨로 변환한다. (초 단위 지원 추가)
 * @param {number} totalSec - 총 초
 * @returns {string} 읽기 좋은 한국어 라벨
 */
function formatLabel(totalSec) {
    const m = Math.floor(totalSec / 60);
    const s = totalSec % 60;
    const parts = [];
    if (m > 0) parts.push(`${m}분`);
    if (s > 0) parts.push(`${s}초`);
    return parts.length > 0 ? parts.join(" ") : "0초";
}

// ── 특정 시간 패턴 감지 (반복 숫자) ──────────────────────────────
// 패턴 조건: 정수 부분과 소수 부분이 동일한 숫자의 반복으로 구성
// 예: 11.11 → 정수 "11"(1 반복), 소수 "11"(1 반복) → 같은 숫자 → true
//     22.22, 33.33, 5.55 (→ "05.05"처럼 2자리 기준) 등

/**
 * 밀리초를 초 단위 float로 변환한 뒤, 소수점 둘째 자리 기준으로
 * 정수부와 소수부가 동일한 단일 숫자 반복인지 판별한다.
 *
 * 판별 기준 (소수점 둘째 자리 기준):
 *  1) 밀리초 → SS.cc (초.센티초) 형태로 변환
 *  2) 정수부(SS)의 모든 자릿수가 같은 숫자로 구성 (예: 11, 22, 33)
 *  3) 소수부(cc)의 모든 자릿수가 같은 숫자로 구성
 *  4) 정수부와 소수부의 반복 숫자가 동일 (예: 11과 11 → 둘 다 '1')
 *
 * @param {number} ms - 밀리초
 * @returns {boolean} 반복 숫자 패턴 일치 여부
 */
function isSpecialTimePattern(ms) {
    // 소수점 둘째 자리 기준: 밀리초 → 초.센티초로 변환
    const clampedMs = Math.max(0, ms);
    const totalCentisec = Math.floor(clampedMs / 10); // 센티초 단위
    const secPart = Math.floor(totalCentisec / 100);  // 정수부 (초)
    const centPart = totalCentisec % 100;              // 소수부 (센티초)

    // 0.00은 패턴에서 제외 (타이머 초기 상태)
    if (secPart === 0 && centPart === 0) return false;

    // 2자리 문자열로 변환 (예: 5 → "05")
    const secStr  = String(secPart).padStart(2, "0");
    const centStr = String(centPart).padStart(2, "0");

    // 각 부분이 단일 숫자의 반복인지 확인 (예: "11" → '1'과 '1')
    const isRepeating = (str) => str.split("").every(ch => ch === str[0]);

    // 정수부·소수부 모두 반복이고, 반복되는 숫자가 동일해야 함
    return isRepeating(secStr) && isRepeating(centStr) && secStr[0] === centStr[0];
}

// ── 원형 진행 바 업데이트 ─────────────────────────────────────────
function updateRing() {
    if (!ringProgress) return;

    let progress = 0;
    if (mode === "countdown" && countdownInitialMs > 0) {
        progress = countdownMs / countdownInitialMs;
    } else if (mode === "stopwatch" && intervalId) {
        const secInMinute = (elapsedMs % 60000) / 60000;
        progress = 1 - secInMinute;
    }

    const offset = RING_CIRCUMFERENCE * (1 - progress);
    ringProgress.style.strokeDashoffset = offset;
}

function render() {
    const ms = mode === "stopwatch" ? elapsedMs : countdownMs;
    display.textContent = formatTime(ms);

    // 특정 시간 패턴 감지: 반복 숫자일 때 CSS 클래스 토글
    if (isSpecialTimePattern(ms)) {
        display.classList.add("special-time");
    } else {
        display.classList.remove("special-time");
    }

    updateRing();
}

// ── 누적 시간 랭킹 시스템 추가 — 스탑워치 시간 서버 전송 ──────────
/**
 * 스탑워치 세션이 종료될 때 누적 시간을 서버에 전송한다.
 * timerStop()에서만 호출되며, 카운트다운 모드는 랭킹에 반영하지 않는다.
 *
 * 일시정지 후 재시작 정책:
 *  - 일시정지(timerPause)는 elapsedMs를 초기화하지 않으므로 누적이 유지됨
 *  - 최종 정지(timerStop) 시점에 elapsedMs 전체를 한 번만 전송
 *  - 초기화(timerReset)는 현재 세션 값만 초기화하며, 이미 저장된 누적 기록은 유지됨
 *
 * @param {number} durationMs - 이번 세션의 스탑워치 경과 시간 (밀리초)
 */
function updateRanking(durationMs) {
    const elapsedSec = durationMs / 1000;
    if (elapsedSec <= 0) return;

    fetch("/api/update-ranking", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ elapsed_sec: elapsedSec }),
    })
    .then(res => res.json())
    .then(data => {
        if (!data.success) {
            console.warn("랭킹 갱신 실패:", data.message);
        }
    })
    .catch(err => console.warn("랭킹 API 오류:", err));
}

// ── 기록 저장 (서버 전송) ─────────────────────────────────────────
function saveRecord() {
    if (!timerStartedAt) return;

    const durationMs = mode === "stopwatch"
        ? elapsedMs
        : countdownInitialMs - countdownMs;
    // 초 단위 지원 추가: 기록은 항상 초 단위(duration_sec)로 전송
    const durationSec = Math.floor(durationMs / 1000);

    if (durationSec <= 0) return;

    const endTime = new Date().toISOString();
    const category = document.getElementById("category").value;

    fetch("/api/save-record", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            start_time: timerStartedAt,
            end_time: endTime,
            duration_sec: durationSec,
            category: category,
        }),
    })
    .then(res => res.json())
    .then(data => {
        if (data.success) {
            modeLabel.textContent = "기록이 저장되었습니다!";
        }
    });
}

// ── 컨트롤 ────────────────────────────────────────────────────────
function timerStart() {
    if (intervalId) return;

    if (!timerStartedAt) {
        timerStartedAt = new Date().toISOString();
    }

    display.classList.remove("finished");

    const startTime = Date.now();
    const baseElapsed   = elapsedMs;
    const baseCountdown = countdownMs;

    // 소수점 시간 처리: 0.01초(10ms) 주기로 업데이트하여 센티초 단위 갱신
    intervalId = setInterval(() => {
        const delta = Date.now() - startTime;

        if (mode === "stopwatch") {
            elapsedMs = baseElapsed + delta;
        } else {
            countdownMs = baseCountdown - delta;
            if (countdownMs <= 0) {
                countdownMs = 0;
                timerPause();
                display.classList.add("finished");
                saveRecord();
                sendNotify(
                    "타이머 종료",
                    "카운트다운이 완료되었습니다!",
                    { tag: "timer-complete" }
                );
            }
        }
        render();
    }, 10);

    btnStart.disabled = true;
    btnPause.disabled = false;
}

function timerPause() {
    clearInterval(intervalId);
    intervalId = null;
    btnStart.disabled = false;
    btnPause.disabled = true;
}

function timerStop() {
    timerPause();

    const durationMs = mode === "stopwatch" ? elapsedMs : (countdownInitialMs - countdownMs);
    if (Math.floor(durationMs / 1000) <= 0) {
        modeLabel.textContent = "저장할 기록이 없습니다.";
        return;
    }

    saveRecord();

    // 누적 시간 랭킹 시스템 추가 — 스탑워치 모드일 때만 랭킹 갱신
    // 카운트다운은 랭킹에 반영하지 않음 (목표 달성 여부가 다르기 때문)
    if (mode === "stopwatch") {
        updateRanking(elapsedMs);
    }

    sendNotify("기록 저장 완료", "타이머 기록이 저장되었습니다.", { tag: "timer-saved" });

    timerStartedAt = null;
    elapsedMs = 0;
    countdownMs = 0;
    display.classList.remove("finished");
    render();
}

function timerReset() {
    timerPause();
    timerStartedAt = null;
    elapsedMs = 0;
    countdownMs = 0;
    mode = "stopwatch";
    modeLabel.textContent = "스톱워치 모드";
    display.classList.remove("finished");
    render();
}

// 초 단위 지원 추가: 분+초 입력을 읽어 총 초로 변환 후 카운트다운 설정
function timerSetCountdown() {
    const minInput = document.getElementById("timer-minutes");
    const secInput = document.getElementById("timer-seconds");
    const minutes = parseInt(minInput.value, 10) || 0;
    const seconds = parseInt(secInput.value, 10) || 0;

    // 입력값 검증: 분은 0 이상, 초는 0~59, 합산이 1초 이상
    if (minutes < 0 || isNaN(minutes)) {
        alert("분은 0 이상의 정수를 입력해주세요.");
        return;
    }
    if (seconds < 0 || seconds > 59 || isNaN(seconds)) {
        alert("초는 0~59 사이의 정수를 입력해주세요.");
        return;
    }

    const totalSec = toSeconds(minutes, seconds);
    if (totalSec <= 0) {
        alert("1초 이상의 시간을 설정해주세요.");
        return;
    }

    timerPause();
    timerStartedAt = null;
    mode = "countdown";
    // 초 단위 지원 추가: 총 초를 밀리초로 변환하여 내부적으로 통일
    countdownMs = totalSec * 1000;
    countdownInitialMs = countdownMs;
    modeLabel.textContent = `카운트다운 모드 (${formatLabel(totalSec)})`;
    display.classList.remove("finished");
    render();
}

// ── 단축키 ────────────────────────────────────────────────────────
// Space: 시작/일시정지 토글, R: 초기화
document.addEventListener("keydown", (e) => {
    const tag = e.target.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

    if (e.code === "Space") {
        e.preventDefault();
        if (intervalId) {
            timerPause();
        } else {
            timerStart();
        }
    } else if (e.code === "KeyR") {
        e.preventDefault();
        timerReset();
    }
});

// ── 초기화: 사용자 설정에서 기본 타이머 적용 ──────────────────────
// 초 단위 지원 추가: DEFAULT_TIMER_MINUTES + DEFAULT_TIMER_SECONDS 모두 반영
(function applyDefaultTimer() {
    const defMin = (typeof DEFAULT_TIMER_MINUTES !== "undefined") ? DEFAULT_TIMER_MINUTES : 0;
    const defSec = (typeof DEFAULT_TIMER_SECONDS !== "undefined") ? DEFAULT_TIMER_SECONDS : 0;
    const totalSec = toSeconds(defMin, defSec);

    if (totalSec > 0) {
        document.getElementById("timer-minutes").value = defMin;
        document.getElementById("timer-seconds").value = defSec;
        mode = "countdown";
        countdownMs = totalSec * 1000;
        countdownInitialMs = countdownMs;
        modeLabel.textContent = `카운트다운 모드 (${formatLabel(totalSec)})`;
        render();
    }
})();
