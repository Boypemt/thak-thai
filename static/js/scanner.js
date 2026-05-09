/**
 * Thak Thai - Mobile camera scanner
 *
 * Two flows:
 *   1) Live camera (getUserMedia) — for desktop testing
 *   2) Native camera capture (input[type=file] capture="environment") — for phones
 */

const els = {
    video: document.getElementById("scannerVideo"),
    canvas: document.getElementById("scannerCanvas"),
    preview: document.getElementById("scannerPreview"),
    fileInput: document.getElementById("fileInput"),
    captureBtn: document.getElementById("captureBtn"),
    uploadBtn: document.getElementById("uploadBtn"),
    retryBtn: document.getElementById("retryBtn"),
    result: document.getElementById("result"),
    status: document.getElementById("status"),
};

let stream = null;

async function startCamera() {
    try {
        stream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: { ideal: "environment" }, width: 1280, height: 1280 },
            audio: false,
        });
        els.video.srcObject = stream;
        els.video.style.display = "block";
        els.preview.style.display = "none";
        if (els.captureBtn) els.captureBtn.disabled = false;
    } catch (err) {
        console.warn("Camera unavailable, falling back to file picker", err);
        if (els.captureBtn) els.captureBtn.style.display = "none";
    }
}

function stopCamera() {
    if (stream) {
        stream.getTracks().forEach((t) => t.stop());
        stream = null;
    }
}

function captureFromVideo() {
    const w = els.video.videoWidth;
    const h = els.video.videoHeight;
    if (!w || !h) return null;
    els.canvas.width = w;
    els.canvas.height = h;
    els.canvas.getContext("2d").drawImage(els.video, 0, 0, w, h);
    return new Promise((resolve) => els.canvas.toBlob(resolve, "image/jpeg", 0.85));
}

async function uploadAndScan(blob) {
    setStatus("กำลังตรวจสอบด้วย AI... / Scanning with AI...");
    showSpinner(true);

    const formData = new FormData();
    formData.append("image", blob, "scan.jpg");

    // Pass through any fabric_id from the URL (when scanning from a QR)
    const urlParams = new URLSearchParams(window.location.search);
    if (urlParams.get("fabric_id")) {
        formData.append("fabric_id", urlParams.get("fabric_id"));
    }

    try {
        const res = await fetch("/api/scan", { method: "POST", body: formData });
        if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            throw new Error(err.error || `HTTP ${res.status}`);
        }
        const data = await res.json();
        renderResult(data);
    } catch (err) {
        renderError(err.message);
    } finally {
        showSpinner(false);
    }
}

function renderResult(data) {
    const v = data.verdict;
    const ai = data.ai;

    const colorClass =
        v.color === "green" ? "verdict-green" :
        v.color === "amber" ? "verdict-amber" : "verdict-red";

    const icon =
        v.color === "green" ? "✅" :
        v.color === "amber" ? "⚠️" : "❌";

    const conf = (ai.confidence * 100).toFixed(1);

    let html = `
        <div class="verdict ${colorClass}">
            <div class="verdict-icon">${icon}</div>
            <div class="verdict-title">${v.label_th}</div>
            <div style="opacity:0.85;">${v.label_en}</div>
            <div class="verdict-confidence">
                AI Confidence: ${conf}%
                <span class="muted">(${ai.model})</span>
            </div>
        </div>
    `;

    if (data.fabric) {
        const f = data.fabric;
        html += `
            <div class="card card-gold">
                <h3>📜 ใบรับรองดิจิทัล (Digital Product Passport)</h3>
                <p><strong>${f.pattern_name}</strong> ${f.pattern_name_en ? "/ " + f.pattern_name_en : ""}</p>
                <p class="muted">ทอโดย ${f.weaver_name} — ${f.village || ""}, ${f.province || ""}</p>
                ${f.story ? `<p style="margin-top:10px;">${f.story}</p>` : ""}
                <a href="${data.certificate_url}" class="btn btn-primary btn-block" style="margin-top:14px;">
                    ดูใบรับรองเต็ม / View full certificate
                </a>
            </div>
        `;
    } else if (v.code === "AUTHENTIC") {
        html += `
            <div class="card">
                <p>ผ้านี้ดูเป็นงานทอมือ แต่ยังไม่ได้ลงทะเบียน Digital Product Passport</p>
                <p class="muted">This fabric appears handwoven but is not yet registered.</p>
                <a href="/admin" class="btn btn-secondary btn-block" style="margin-top:10px;">
                    ลงทะเบียนผ้า / Register this fabric
                </a>
            </div>
        `;
    }

    els.result.innerHTML = html;
    els.result.scrollIntoView({ behavior: "smooth", block: "start" });
}

function renderError(message) {
    els.result.innerHTML = `
        <div class="verdict verdict-red">
            <div class="verdict-icon">⚠️</div>
            <div class="verdict-title">เกิดข้อผิดพลาด / Error</div>
            <div>${message}</div>
        </div>
    `;
}

function setStatus(msg) {
    if (els.status) els.status.textContent = msg;
}

function showSpinner(show) {
    if (!els.result) return;
    if (show) {
        els.result.innerHTML = '<div class="spinner"></div><p class="muted" style="text-align:center;margin-top:8px;">' + (els.status?.textContent || "") + '</p>';
    }
}

// Live camera capture
if (els.captureBtn) {
    els.captureBtn.addEventListener("click", async () => {
        const blob = await captureFromVideo();
        if (blob) {
            const url = URL.createObjectURL(blob);
            els.preview.src = url;
            els.preview.style.display = "block";
            els.video.style.display = "none";
            stopCamera();
            await uploadAndScan(blob);
        }
    });
}

// File picker (phone native camera or upload)
if (els.uploadBtn && els.fileInput) {
    els.uploadBtn.addEventListener("click", () => els.fileInput.click());
    els.fileInput.addEventListener("change", async (e) => {
        const file = e.target.files[0];
        if (!file) return;
        const url = URL.createObjectURL(file);
        els.preview.src = url;
        els.preview.style.display = "block";
        if (els.video) els.video.style.display = "none";
        stopCamera();
        await uploadAndScan(file);
    });
}

if (els.retryBtn) {
    els.retryBtn.addEventListener("click", () => {
        els.result.innerHTML = "";
        els.preview.style.display = "none";
        if (els.video) els.video.style.display = "block";
        startCamera();
    });
}

// Auto-start camera on page load
if (els.video) {
    startCamera();
}
