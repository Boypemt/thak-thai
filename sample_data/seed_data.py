"""
Seed sample data for Thak Thai
================================
Creates:
  1. Synthetic fabric texture images (handwoven & machine-made)
     so train.py can run a baseline model with no manual labeling.
  2. Demo weavers and registered fabrics with QR codes + certificates
     so the admin panel and scanner have something to demo.

Run from project root:
    python sample_data/seed_data.py

NOTE: The synthetic images are good enough to TEACH the model what
"irregular vs uniform texture" means. For the real pitch, REPLACE them
with actual photos from your weaver-partners. Suggested datasets:
  - Kaggle: "fabric-defect-dataset"
  - Kaggle: "handwoven-textile-images"
  - Direct photos from ศูนย์ศิลปาชีพ in Chiang Mai

Repo image count target before pitch:
  - 50+ handwoven photos (close-up, ~5-10 cm view)
  - 50+ machine-made photos (same scale)
"""

import sys
import os
import random
import math
from pathlib import Path

# Make sure parent dir is on path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from utils import database, qr_generator

OUT_HW = ROOT / "sample_data" / "handwoven"
OUT_MC = ROOT / "sample_data" / "machine_made"
OUT_HW.mkdir(parents=True, exist_ok=True)
OUT_MC.mkdir(parents=True, exist_ok=True)

THAI_PALETTES = [
    [(108, 60, 40), (180, 100, 60), (235, 195, 130), (50, 30, 20)],   # earthy reds
    [(40, 60, 90), (60, 90, 130), (210, 200, 170), (15, 25, 50)],     # indigo
    [(140, 100, 30), (220, 175, 70), (90, 60, 20), (245, 220, 160)],  # gold/amber
    [(70, 90, 50), (140, 165, 90), (40, 55, 30), (210, 215, 170)],    # forest
    [(120, 50, 60), (200, 100, 110), (60, 25, 30), (240, 195, 200)],  # rose
]


def _draw_handwoven(size=320, palette=None):
    """Synthetic handwoven texture: irregular thread spacing + slight color variance."""
    palette = palette or random.choice(THAI_PALETTES)
    img = Image.new("RGB", (size, size), color=palette[0])
    draw = ImageDraw.Draw(img)

    # Irregular horizontal warp
    y = 0
    while y < size:
        thickness = random.randint(2, 5)  # uneven thread thickness
        c = random.choice(palette)
        # add subtle color jitter (natural dye variation)
        c = tuple(max(0, min(255, ch + random.randint(-12, 12))) for ch in c)
        draw.rectangle([0, y, size, y + thickness], fill=c)
        y += thickness + random.randint(0, 1)

    # Irregular vertical weft on top with some transparency
    overlay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    x = 0
    while x < size:
        thickness = random.randint(2, 4)
        c = random.choice(palette)
        c = tuple(max(0, min(255, ch + random.randint(-15, 15))) for ch in c)
        odraw.rectangle([x, 0, x + thickness, size], fill=(*c, 130))
        x += thickness + random.randint(0, 2)
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")

    # Add faint pattern bands (lai/motif feel)
    if random.random() < 0.6:
        band_y = random.randint(40, size - 60)
        band_h = random.randint(20, 40)
        c = random.choice(palette)
        for i in range(band_y, band_y + band_h, 4):
            for j in range(0, size, 16):
                r = random.randint(2, 5)
                cc = tuple(max(0, min(255, ch + random.randint(-20, 20))) for ch in c)
                draw = ImageDraw.Draw(img)
                draw.ellipse([j, i, j + r, i + r], fill=cc)

    # Slight blur to soften edges (mimics fiber fuzziness)
    img = img.filter(ImageFilter.GaussianBlur(radius=0.7))
    # Add noise
    arr = np.array(img).astype(np.int16) + np.random.randint(-12, 12, (size, size, 3))
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    return Image.fromarray(arr)


def _draw_machine(size=320, palette=None):
    """Synthetic machine-made texture: very uniform thread spacing, no jitter."""
    palette = palette or random.choice(THAI_PALETTES)
    img = Image.new("RGB", (size, size), color=palette[0])
    draw = ImageDraw.Draw(img)

    # Perfectly uniform horizontal threads
    thickness = 3
    for i, y in enumerate(range(0, size, thickness)):
        c = palette[i % len(palette)]
        draw.rectangle([0, y, size, y + thickness], fill=c)

    # Perfectly uniform vertical threads
    overlay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    for i, x in enumerate(range(0, size, thickness)):
        c = palette[(i + 1) % len(palette)]
        odraw.rectangle([x, 0, x + thickness, size], fill=(*c, 100))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")

    # Tiny noise — much less than handwoven
    arr = np.array(img).astype(np.int16) + np.random.randint(-3, 3, (size, size, 3))
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    return Image.fromarray(arr)


def generate_synthetic(n_per_class: int = 30):
    print(f"Generating {n_per_class} synthetic images per class...")
    for i in range(n_per_class):
        _draw_handwoven().save(OUT_HW / f"hw_{i:03d}.jpg", quality=88)
        _draw_machine().save(OUT_MC / f"mc_{i:03d}.jpg", quality=88)
    print(f"  → {OUT_HW}  ({n_per_class} files)")
    print(f"  → {OUT_MC}  ({n_per_class} files)")


def seed_database():
    """Add demo weavers and pre-registered fabrics."""
    print("\nSeeding demo database...")
    database.init_db()

    weavers = [
        {
            "name": "แม่ป้อ ใจเย็น",
            "village": "บ้านนายาว",
            "province": "เชียงใหม่",
            "bio": "ช่างทอผ้าฝ้ายลายโบราณ สืบทอดวิชาจากคุณยาย 4 รุ่น เริ่มทอผ้าตั้งแต่อายุ 12 ปี",
        },
        {
            "name": "แม่บัวเครือ คำแสน",
            "village": "บ้านดอยปุย",
            "province": "เชียงใหม่",
            "bio": "ผู้เชี่ยวชาญลายมัดหมี่ไหม วิสาหกิจชุมชนทอผ้าบ้านดอยปุย",
        },
        {
            "name": "พ่อหลวงคำมูล",
            "village": "บ้านป่าเหมี้ยง",
            "province": "เชียงใหม่",
            "bio": "ช่างทอผ้าซิ่นตีนจกแบบดั้งเดิม ผู้สืบทอดภูมิปัญญาผ้าซิ่นเชียงใหม่",
        },
    ]

    weaver_ids = []
    for w in weavers:
        wid = database.add_weaver(**w)
        weaver_ids.append(wid)
        print(f"  ➕ Weaver: {w['name']} ({wid})")

    demos = [
        {
            "weaver_id": weaver_ids[0],
            "pattern_name": "ลายขอเจ้าฟ้าสิริวัณณวรี",
            "pattern_name_en": "Lai Khor Chaofa Sirivannavari",
            "technique": "มัดหมี่ฝ้าย",
            "material": "ฝ้าย 100%",
            "dimensions": "100 x 200 ซม.",
            "woven_date": "2025-12-15",
            "story": "ลายผ้าพระราชทานจากสมเด็จพระเจ้าลูกเธอ เจ้าฟ้าสิริวัณณวรีฯ ทอด้วยมือทั้งผืน ใช้เวลา 28 วัน",
            "price_thb": 12000,
            "is_handwoven": True,
            "ai_confidence": 0.94,
        },
        {
            "weaver_id": weaver_ids[1],
            "pattern_name": "ลายมัดหมี่ดอกแก้ว",
            "pattern_name_en": "Lai Mat-Mi Dok Kaew",
            "technique": "มัดหมี่ไหม",
            "material": "ไหมไทย 100%",
            "dimensions": "90 x 180 ซม.",
            "woven_date": "2025-11-02",
            "story": "ลายดอกแก้วเป็นลายโบราณของชาวล้านนา สื่อถึงความบริสุทธิ์และอ่อนหวาน ทอด้วยไหมไทยพันธุ์พื้นบ้าน",
            "price_thb": 18500,
            "is_handwoven": True,
            "ai_confidence": 0.91,
        },
        {
            "weaver_id": weaver_ids[2],
            "pattern_name": "ผ้าซิ่นตีนจกลายเชียงใหม่",
            "pattern_name_en": "Sin Tin Jok — Chiang Mai pattern",
            "technique": "ตีนจก",
            "material": "ฝ้าย-ไหม",
            "dimensions": "85 x 195 ซม.",
            "woven_date": "2025-10-20",
            "story": "ผ้าซิ่นตีนจกเป็นเอกลักษณ์ของจังหวัดเชียงใหม่ ลายตีนจกแสดงถึงฐานะและความสามารถของช่างทอ",
            "price_thb": 25000,
            "is_handwoven": True,
            "ai_confidence": 0.89,
        },
    ]

    for d in demos:
        fid = database.register_fabric(**d)
        qr_path = qr_generator.generate_qr(fid)
        database.update_fabric_qr(fid, qr_generator.get_relative_qr_path(fid))
        print(f"  🧵 Fabric: {d['pattern_name']} ({fid})")
        print(f"     Certificate: /cert/{fid}")
        print(f"     QR: {qr_path}")


if __name__ == "__main__":
    print("=" * 60)
    print("Thak Thai — Seed sample data")
    print("=" * 60)
    generate_synthetic(n_per_class=30)
    seed_database()
    print("\n✅ Done! Now you can:")
    print("   1) Train the model:    python -m model.train")
    print("   2) Run the app:        python app.py")
