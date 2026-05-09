# ถักไทย · Thak Thai

**พิสูจน์คุณค่า รักษาภูมิปัญญา ยกระดับผ้าไทยสู่สากล**
*Prove the value, preserve the wisdom, elevate Thai fabric to global standards.*

AI-powered fabric authentication + Digital Product Passport for Thai handwoven textiles.

Built for: **โครงการเชียงใหม่เมืองแห่งอุตสาหกรรมและธุรกิจดิจิทัลระดับโลก** — Digital Worker Upskill 2026 (Payap University, Chiang Mai)

---

## What it does

1. **Buyer scans fabric** with phone camera
2. **AI** (MobileNetV2 transfer learning) verifies whether it's handwoven or machine-made
3. If the fabric has a registered **QR code**, the system shows the **Digital Product Passport** — weaver name, technique, story, price, tamper-proof signature
4. Every scan is logged for **Trend Analytics** (revenue stream)

## Architecture

```
┌────────────────┐    HTTPS     ┌─────────────────┐
│  Phone Camera  │  ─────────►  │  Flask Backend  │
│  (HTML/JS UI)  │              │     (app.py)    │
└────────────────┘              └────────┬────────┘
                                         │
                          ┌──────────────┼──────────────┐
                          ▼              ▼              ▼
                   ┌──────────────┐ ┌─────────┐ ┌──────────────┐
                   │ MobileNetV2  │ │ SQLite  │ │ QR Generator │
                   │  Classifier  │ │   DPP   │ │   (qrcode)   │
                   └──────────────┘ └─────────┘ └──────────────┘
```

## Tech stack

- **Backend:** Python 3.11, Flask, Flask-CORS
- **AI:** TensorFlow / Keras, MobileNetV2 (transfer learning from ImageNet)
- **Storage:** SQLite + HMAC-SHA256 integrity hashing
- **Frontend:** Vanilla HTML/CSS/JS (no build step), mobile-camera capture
- **QR:** `qrcode` Python library with styled output

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python sample_data\seed_data.py
python app.py
```

Then open <http://localhost:5000>.

For full step-by-step instructions including phone testing, see **[SETUP.md](SETUP.md)**.

## Revenue model (from pitch deck)

1. **Fee-per-Certification** — fee per Digital Product Passport issued
2. **SaaS** (tiered subscription) — software for shops/brands
3. **Verified Marketplace Commission** — 5–10% on verified sales
4. **Heritage Data Insights** — sell trend analytics to กรมส่งเสริมการค้าระหว่างประเทศ, ESG reporting for brands

## Roadmap

- [x] MVP scaffold (May 9)
- [ ] Real training data from ศูนย์ศิลปาชีพ (May 11)
- [ ] Trained MobileNetV2 model > 85% val acc (May 12)
- [ ] Phone testing on real Wi-Fi (May 14)
- [ ] Pitch deck v1 (May 17)
- [ ] Pitch (May 18)

## License

For competition use. © Thak Thai team, 2026.
