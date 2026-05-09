# Thak Thai — คู่มือการติดตั้ง / Setup Guide

> **อ่านอย่างละเอียด ทำตามลำดับ ห้ามข้ามขั้น** / Read carefully. Follow in order. Don't skip steps.

This guide assumes you are starting from zero on a Windows laptop. Estimated total time: **30–60 minutes** (most of which is waiting for `pip install`).

---

## Part 1 — Install the basics (one-time)

### 1.1 Install Python 3.10 or 3.11

Go to <https://www.python.org/downloads/> and download Python 3.11 (NOT 3.12 yet — TensorFlow doesn't fully support it).

**CRITICAL:** On the first install screen, **check the box that says "Add Python to PATH"**. If you don't, nothing else will work.

After install, open **Command Prompt** (Win key → type `cmd` → Enter) and verify:

```bash
python --version
```

You should see something like `Python 3.11.x`. If you see "command not found", reinstall and check the PATH box.

### 1.2 Install VS Code (recommended editor)

<https://code.visualstudio.com/download>

Then inside VS Code, install the **Python extension** (left sidebar → Extensions → search "Python" → Install).

### 1.3 Install Git (optional but useful)

<https://git-scm.com/download/win>

---

## Part 2 — Set up the Thak Thai project

### 2.1 Open the project in VS Code

In VS Code: **File → Open Folder → select** `Desktop\โครงการเชียงใหม่เมืองแห่งอุตสาหกรรมและธุรกิจดิจิทัลระดับโลก\thak-thai`

You should see this structure on the left:

```
thak-thai/
├── app.py                  ← main Flask app
├── requirements.txt        ← Python dependencies
├── .env.example            ← copy to .env
├── model/
│   ├── predict.py
│   └── train.py
├── utils/
│   ├── database.py
│   └── qr_generator.py
├── templates/              ← HTML pages
├── static/                 ← CSS, JS, images
├── sample_data/
│   └── seed_data.py
└── database/               ← SQLite file lives here
```

### 2.2 Open the integrated terminal

In VS Code: **Terminal → New Terminal** (or press `Ctrl + ` `).

You should see a prompt like:
```
PS C:\Users\ROG\OneDrive\Desktop\...\thak-thai>
```

All commands below run in this terminal.

### 2.3 Create a virtual environment

This keeps Thak Thai's Python packages separate from anything else on your computer.

```bash
python -m venv .venv
```

Then activate it:

```bash
.venv\Scripts\activate
```

Your prompt should now start with `(.venv)`. **Activate it every time you open a new terminal.**

### 2.4 Install dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

This will take **5–15 minutes** because TensorFlow is large (~500 MB). Be patient. Don't close the terminal.

If you see `ERROR: Could not find a version that satisfies tensorflow`, your Python version is wrong — go back to step 1.1.

### 2.5 Create your `.env` file

Copy `.env.example` to `.env`:

```bash
copy .env.example .env
```

Open `.env` in VS Code. **Change `DPP_SIGNING_KEY`** to a random long string. You can generate one with:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Paste the output as `DPP_SIGNING_KEY=...`.

### 2.6 Seed sample data

This creates demo weavers, fabrics, QR codes, and synthetic training images:

```bash
python sample_data\seed_data.py
```

You should see output like:
```
Generating 30 synthetic images per class...
Seeding demo database...
  ➕ Weaver: แม่ป้อ ใจเย็น (WV-XXXXXXXX)
  🧵 Fabric: ลายขอเจ้าฟ้าสิริวัณณวรี (TT-XXXXXXXXXX)
  ...
✅ Done!
```

---

## Part 3 — Run the app

### 3.1 Start the server

```bash
python app.py
```

You should see:
```
🌿 Thak Thai is running on http://localhost:5000
   Admin panel:  http://localhost:5000/admin
```

### 3.2 Open in browser

- **Scanner:** <http://localhost:5000>
- **Admin:** <http://localhost:5000/admin>
- **Sample certificate:** click any "View →" link in the admin panel

The scanner uses your laptop's webcam. To test the AI, point the webcam at any fabric (your shirt works) or click "Upload photo" and pick one of the synthetic images from `sample_data/handwoven/`.

### 3.3 Stop the server

`Ctrl + C` in the terminal.

---

## Part 4 — Train the AI model (when you have real fabric photos)

The app works in **heuristic fallback mode** out of the box (sees texture irregularity, makes a guess). For pitch day you want a real trained model.

### 4.1 Replace synthetic images with real ones

The synthetic images in `sample_data/handwoven/` and `sample_data/machine_made/` are placeholders. Replace them with REAL photos:

- **Where to get real photos:**
  1. Go to ศูนย์ศิลปาชีพ in Chiang Mai and ask to photograph their fabrics (5–10 cm close-up of the weave)
  2. Search Kaggle: <https://www.kaggle.com/datasets?search=fabric+texture>
  3. Photograph fabric samples from local markets
- **Target:** at least **50 photos per class** before pitching. More = better accuracy.
- **Photo tips:**
  - Hold phone ~10 cm from fabric
  - Even lighting, no shadows
  - Fill the frame with fabric texture
  - Save as `.jpg` files in the right folder

### 4.2 Train

```bash
python -m model.train
```

This takes **3–10 minutes** on a CPU. Watch the validation accuracy (`val_accuracy`). You want > 85%. If lower, you need more/better photos.

The trained model is saved to `model/thakthai_classifier.keras`. The Flask app will pick it up automatically the next time someone scans.

---

## Part 5 — Test on your phone (CRITICAL for the pitch)

Judges will scan with their phones. You MUST verify this works before May 18.

### 5.1 Find your laptop's local IP

In Command Prompt:

```bash
ipconfig
```

Look for `IPv4 Address` under your active Wi-Fi adapter — e.g. `192.168.1.42`.

### 5.2 Update `.env`

Set:

```
PUBLIC_BASE_URL=http://192.168.1.42:5000
```

(Use your actual IP.) Then re-seed to regenerate QR codes:

```bash
python sample_data\seed_data.py
```

(Or just register new fabrics — old ones will keep their old QR URLs.)

### 5.3 Allow Windows Firewall

When you first run `python app.py`, Windows will pop up a firewall dialog. Click **Allow access** (Private networks at minimum).

### 5.4 Open on phone

Phone must be on the **same Wi-Fi** as your laptop. Then in your phone browser visit:

```
http://192.168.1.42:5000
```

(Use your IP.) The camera should ask for permission and the scanner should work.

> **Note:** Modern phones require **HTTPS** for camera access in some browsers. If the camera doesn't open on phone:
> - Use Chrome on Android (more forgiving than Safari)
> - Or use the "Upload photo" button which uses the native camera
> - For real production deploy, use ngrok or a real HTTPS URL

---

## Part 6 — Common errors and fixes

| Error | Fix |
|---|---|
| `ModuleNotFoundError: No module named 'flask'` | You forgot to `.venv\Scripts\activate` |
| `Address already in use` | Another app is on port 5000. Either close it, or run `python app.py` after `set PORT=5050` |
| `tensorflow` install fails | Use Python 3.10 or 3.11, not 3.12 |
| Camera shows black screen | Browser blocked it. Click the camera icon in the URL bar → Allow. Try Chrome. |
| QR code points to `localhost` on phone | Update `PUBLIC_BASE_URL` in `.env` to your laptop's local IP, then re-register fabrics |
| `(unicode error)` in Thai paths | Make sure VS Code terminal uses UTF-8: View → Command Palette → "Change File Encoding" → UTF-8 |

---

## Part 7 — What to do each day before pitch

| Day | Task |
|---|---|
| Today (May 9) | Finish Part 1 + 2 + 3. Get the app running locally. |
| May 10 | Workshop: refine User Journey. Add features judges will appreciate (multilingual switch, share button). |
| May 11 | Visit ศูนย์ศิลปาชีพ. Take 50+ real fabric photos. |
| May 12 | Replace sample images with real photos. Run `python -m model.train`. Iterate. |
| May 13 | Polish UI. Add real weaver bios/stories from your interviews. |
| May 14 | Test on phone. Fix any HTTPS/firewall issues. |
| May 15 | Buffer day. Fix bugs. Pre-record a backup demo video in case Wi-Fi fails on stage. |
| May 16 | Workshop in class — refine prototype with mentors. |
| May 17 | Build pitch deck (we'll do this together). Rehearse. |
| May 18 | **Pitch day.** Bring 2 backup laptops. Have demo video ready. |

---

## Part 8 — Where things live

```
C:\Users\ROG\OneDrive\Desktop\
└── โครงการเชียงใหม่เมืองแห่งอุตสาหกรรมและธุรกิจดิจิทัลระดับโลก\
    └── thak-thai\
        ├── app.py                         ← run this
        ├── database\thakthai.db           ← all data lives here
        ├── model\thakthai_classifier.keras ← AI model (after training)
        ├── static\qrcodes\                ← generated QR PNGs
        ├── static\uploads\                ← user-uploaded scan photos
        └── sample_data\                   ← put real fabric photos here
```

---

ขอให้โชคดีในการแข่งขัน 🌿
Good luck with the competition!
