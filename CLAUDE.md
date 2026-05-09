# CLAUDE.md

This file orients Claude Code (and other AI coding assistants) to the **Thak Thai** codebase.
Read this first before making changes.

---

## Project context

**Thak Thai (ถักไทย)** is a competition entry for the *Digital Worker Upskill 2026* program at Payap University, Chiang Mai (Thailand). The program is part of "โครงการเชียงใหม่เมืองแห่งอุตสาหกรรมและธุรกิจดิจิทัลระดับโลก".

**Pitch in one sentence:** AI-powered authenticator + Digital Product Passport (DPP) for Thai handwoven fabrics, so buyers can prove a fabric is real handcrafted work and not a machine-made imitation.

**Final pitch date:** May 18, 2026. Top 40 ideas advance to deep mentoring. The user is targeting that round.

**The user is a beginner.** They self-described as "some basics" — they've used computers but never built software. Be kind, explain commands, don't assume Linux/Mac/Git fluency. Their machine is **Windows + Python + VS Code**.

---

## What the app does

1. Buyer opens the web app (mobile-first), points camera at a fabric.
2. Backend runs a **MobileNetV2 binary classifier** (transfer-learned on ImageNet) to predict `handwoven` vs `machine_made`.
3. If a `fabric_id` is also passed (from a scanned QR code), the system shows the **Digital Product Passport** — weaver name, technique, material, story, price, plus an HMAC-SHA256 integrity hash so the certificate can't be silently edited.
4. Every scan is logged to a `scans` table that powers the "Heritage Data Insights" revenue stream in the pitch deck.

The pitch deck originally claimed **EfficientDet-D0**. We chose **MobileNetV2** instead because the task is binary classification (not object detection), MobileNetV2 is ~95% smaller, and inference is mobile-friendly. This swap is intentional and should be defended in the pitch — see "Pitch talking points" below.

---

## Folder layout

```
thak-thai/
├── app.py                      # Flask app entry — `python app.py`
├── requirements.txt            # Python deps. tensorflow==2.15, flask, qrcode, PIL.
├── .env.example                # Copy to .env. Holds DPP_SIGNING_KEY + PUBLIC_BASE_URL.
├── README.md                   # User-facing summary
├── SETUP.md                    # Step-by-step install for the (beginner) user
├── CLAUDE.md                   # ← this file
│
├── model/
│   ├── predict.py              # Lazy-loads .keras model. Heuristic fallback for demos.
│   ├── train.py                # MobileNetV2 transfer learning + fine-tune
│   └── thakthai_classifier.keras  # Trained model (only after `python -m model.train`)
│
├── utils/
│   ├── database.py             # SQLite + HMAC integrity hashing. Self-contained.
│   └── qr_generator.py         # qrcode + StyledPilImage. Outputs to static/qrcodes/.
│
├── templates/                  # Jinja2 HTML
│   ├── base.html               # Shared shell. Pulls Sarabun + Inter from Google Fonts.
│   ├── index.html              # Camera scanner (entry page)
│   ├── certificate.html        # DPP display
│   ├── admin.html              # Weaver portal — register weavers + fabrics
│   └── not_found.html          # 404
│
├── static/
│   ├── css/style.css           # Pitch-deck-matched navy + antique gold theme
│   ├── js/scanner.js           # Camera + file fallback + /api/scan POST
│   ├── qrcodes/                # Generated PNG QRs (gitignored)
│   └── uploads/                # Scanned/uploaded photos (gitignored)
│
├── sample_data/
│   ├── seed_data.py            # Generates synthetic textures + seeds 3 weavers + 3 fabrics
│   ├── handwoven/              # Drop real handwoven training images here
│   └── machine_made/           # Drop real machine-made training images here
│
└── database/
    └── thakthai.db             # SQLite (gitignored, auto-created on first run)
```

---

## Common commands

```bash
# Activate venv (every new terminal)
.venv\Scripts\activate                    # Windows
source .venv/bin/activate                 # macOS/Linux

# Install / update deps
pip install -r requirements.txt

# Seed demo data + synthetic training images (idempotent for synthetic, NOT for DB)
python sample_data\seed_data.py

# Train the AI (requires images in sample_data/handwoven/ and sample_data/machine_made/)
python -m model.train

# Run the server
python app.py                             # Defaults to port 5000
PORT=5050 python app.py                   # macOS/Linux
set PORT=5050 && python app.py            # Windows cmd

# Self-test individual modules
python -m utils.database                  # init DB + print stats
python -m model.predict <image_path>      # one-off inference
python -m utils.qr_generator              # generate test QR
```

---

## API surface

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Scanner UI |
| GET | `/cert/<fabric_id>` | Digital Product Passport certificate page |
| GET | `/admin` | Weaver portal (add weaver, register fabric, see recent scans) |
| POST | `/api/scan` | Buyer-side. Accepts `image` (multipart) and optional `fabric_id`. Returns AI verdict + fabric data + integrity check. Always logs a `scans` row. |
| POST | `/api/register` | Producer-side. Registers a new fabric, runs AI on the photo, generates QR, returns IDs. |
| POST | `/api/weaver` | Add a new weaver. Returns `weaver_id`. |
| GET | `/api/stats` | Dashboard counts. |
| GET | `/api/health` | `{"ok": true, ...}` — for uptime checks. |

---

## Data model (SQLite)

```
weavers(weaver_id PK, name, village, province, bio, photo_url, created_at)
fabrics(fabric_id PK, weaver_id FK, pattern_name, pattern_name_en, technique,
        material, dimensions, woven_date, image_path, qr_code_path,
        ai_confidence, is_handwoven, story, price_thb,
        integrity_hash, created_at)
scans(scan_id PK, fabric_id FK, scanned_at, location, user_agent,
      ai_predicted_handwoven, ai_confidence)
```

**Integrity hash** is computed in `utils/database.compute_integrity_hash()` over a canonical JSON of the fabric record using HMAC-SHA256 with `DPP_SIGNING_KEY`. The certificate page calls `verify_integrity(row)` and shows a tamper warning if the hash doesn't match. This is the project's "blockchain-like trust" feature — but using HMAC instead of an actual chain (intentional simplicity).

**Do not** add columns to `fabrics` without also updating `compute_integrity_hash`'s `fields_to_hash` list, or every existing row will fail integrity check.

---

## AI predictor contract

`model.predict.predict(image_input)` returns:

```python
{
  "is_handwoven": bool,               # True if score >= 0.5
  "confidence": float,                 # in [0, 1] — score if handwoven else 1-score
  "raw_score_handwoven": float,        # in [0, 1] — raw model output
  "model": str,                        # "MobileNetV2-thakthai-v1" or "heuristic-v1 (fallback ...)"
  "needs_human_review": bool,          # True when confidence < AI_CONFIDENCE_THRESHOLD
}
```

**Smart fallback:** if `model/thakthai_classifier.keras` doesn't exist, it falls back to a hand-crafted heuristic based on local pixel-intensity standard deviation + color jitter. This means **the UI works on day one even before you've trained the real model.** Don't remove the fallback — the user demos the app to mentors before the model is ready.

`image_input` accepts:
- `str` / `Path` (file path)
- `bytes` (raw image bytes)
- `PIL.Image.Image`

---

## Conventions

- **All new files** that touch user-facing strings should be **bilingual Thai + English**, with Thai first (the audience is Thai judges + university mentors).
- **CSS** uses CSS variables in `:root` (see top of `style.css`). New components must use these vars — don't hardcode the navy/gold.
- **Imports** in Python modules: lazy-import `tensorflow` only inside functions that need it. TensorFlow is heavy and slows `--help` runs.
- **No new dependencies** without updating `requirements.txt`. Pin versions.
- **Never log image bytes**, only paths and metadata. The user's `static/uploads/` may contain personal data.
- **`.env` must never be committed** — already in `.gitignore`.

---

## Pitch talking points (so AI assistants don't "improve" them away)

These claims are deliberate and should be preserved when refactoring:

1. **"We evaluated EfficientDet-D0 and chose MobileNetV2 for mobile-first inference speed and 95% smaller model size."** — Don't switch back to EfficientDet without checking with the user.
2. **"Tamper-proof Digital Product Passport via HMAC-SHA256."** — Don't replace HMAC with a plain hash; the keyed-hash IS the security argument.
3. **"Heritage Data Insights revenue stream."** — Every scan is logged to `scans` for this. Don't remove the `log_scan` calls.
4. **"Works offline-first on the buyer's phone."** — The frontend is plain HTML/JS with no SPA framework. Don't introduce React/Vue without good reason.
5. **"Human-in-the-loop for low-confidence cases."** — The `needs_human_review` flag in predictor output should always be respected by UI verdict logic (`_verdict_from_result` in `app.py`).

---

## Known follow-ups (for future Claude sessions)

- [ ] Replace synthetic training images in `sample_data/` with real photos from ศูนย์ศิลปาชีพ Chiang Mai
- [ ] Train the real model: `python -m model.train` — target val_accuracy > 0.85
- [ ] Test on a real phone over Wi-Fi (set `PUBLIC_BASE_URL` to laptop's local IP)
- [ ] Build the pitch deck (`docs/pitch_deck.pptx`) — content already lives in `ถักไทย (2)_compressed.pdf` in the parent folder
- [ ] Pre-record a 90-second backup demo video in case Wi-Fi fails on stage
- [ ] (Stretch) Add a `/api/marketplace` endpoint for the "Verified Marketplace Commission" revenue line
- [ ] (Stretch) Multi-language toggle (TH / EN / ZH for Chinese tourists)

---

## How to help the user

The user is a beginner. When they ask for changes:

1. **Read this file first.**
2. Check `SETUP.md` to see what step they're on.
3. Default to **explaining commands**, not just running them. Tell them what each line does.
4. **Test on Windows in mind** — paths use `\`, terminals often default to non-UTF-8 (Thai filenames break).
5. Pitch is May 18 — every change should make demo day better, not introduce risk. **Don't refactor for elegance.** Refactor for "judge-proof".
6. If the user asks "is this good enough to win?" — be honest, point at concrete gaps (real training data, phone testing, polished pitch deck), don't placate.
