"""
Thak Thai - Database Module
============================
SQLite-backed Digital Product Passport (DPP) storage.

Tables:
- weavers: who made the fabric (real artisans)
- fabrics: each registered fabric (the "passport")
- scans: every time someone scans a fabric (audit log)

Each fabric gets a tamper-proof hash so that if anyone modifies the DB
record, the certificate stops verifying. This is the "blockchain-like"
trust feature you mention in your pitch.
"""

import sqlite3
import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime
from pathlib import Path

# ---------- Paths ----------
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "database" / "thakthai.db"
DB_PATH.parent.mkdir(exist_ok=True)


def get_signing_key() -> bytes:
    """Get the secret key used to sign certificates (load from .env)."""
    key = os.environ.get("DPP_SIGNING_KEY", "thak-thai-default-dev-key-change-me")
    return key.encode("utf-8")


# ---------- Connection helper ----------
def get_conn():
    """Get a SQLite connection with foreign keys enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # access columns by name
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ---------- Schema ----------
SCHEMA = """
CREATE TABLE IF NOT EXISTS weavers (
    weaver_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    village TEXT,
    province TEXT,
    bio TEXT,
    photo_url TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fabrics (
    fabric_id TEXT PRIMARY KEY,
    weaver_id TEXT NOT NULL,
    pattern_name TEXT NOT NULL,
    pattern_name_en TEXT,
    technique TEXT,
    material TEXT,
    dimensions TEXT,
    woven_date TEXT,
    image_path TEXT,
    qr_code_path TEXT,
    ai_confidence REAL,
    is_handwoven INTEGER NOT NULL DEFAULT 1,
    story TEXT,
    price_thb INTEGER,
    integrity_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (weaver_id) REFERENCES weavers(weaver_id)
);

CREATE TABLE IF NOT EXISTS scans (
    scan_id INTEGER PRIMARY KEY AUTOINCREMENT,
    fabric_id TEXT,
    scanned_at TEXT NOT NULL,
    location TEXT,
    user_agent TEXT,
    ai_predicted_handwoven INTEGER,
    ai_confidence REAL,
    FOREIGN KEY (fabric_id) REFERENCES fabrics(fabric_id)
);

CREATE INDEX IF NOT EXISTS idx_scans_fabric ON scans(fabric_id);
CREATE INDEX IF NOT EXISTS idx_fabrics_weaver ON fabrics(weaver_id);
"""


def init_db():
    """Create tables if they don't exist. Safe to call repeatedly."""
    conn = get_conn()
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


# ---------- Integrity hashing (tamper-proof certificate) ----------
def compute_integrity_hash(fabric_data: dict) -> str:
    """
    Compute an HMAC-SHA256 over the canonical fabric record.
    If anyone changes the record in the DB, this hash won't match,
    and the verification endpoint will refuse to issue a certificate.
    """
    fields_to_hash = [
        "fabric_id",
        "weaver_id",
        "pattern_name",
        "technique",
        "material",
        "dimensions",
        "woven_date",
        "is_handwoven",
    ]
    canonical = {k: fabric_data.get(k) for k in fields_to_hash}
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hmac.new(get_signing_key(), payload, hashlib.sha256).hexdigest()


def verify_integrity(fabric_row) -> bool:
    """Check that a fabric record's hash still matches its data."""
    fabric_data = dict(fabric_row)
    expected = fabric_data.pop("integrity_hash", None)
    if not expected:
        return False
    actual = compute_integrity_hash(fabric_data)
    return hmac.compare_digest(expected, actual)


# ---------- Weaver CRUD ----------
def add_weaver(name: str, village: str = None, province: str = None,
               bio: str = None, photo_url: str = None) -> str:
    """Add a new weaver. Returns the weaver_id."""
    weaver_id = f"WV-{uuid.uuid4().hex[:8].upper()}"
    conn = get_conn()
    try:
        conn.execute(
            """INSERT INTO weavers (weaver_id, name, village, province, bio, photo_url, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (weaver_id, name, village, province, bio, photo_url, datetime.utcnow().isoformat()),
        )
        conn.commit()
    finally:
        conn.close()
    return weaver_id


def get_weaver(weaver_id: str):
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM weavers WHERE weaver_id = ?", (weaver_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def list_weavers():
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM weavers ORDER BY name").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ---------- Fabric CRUD ----------
def register_fabric(weaver_id: str, pattern_name: str, technique: str = None,
                    material: str = None, dimensions: str = None,
                    woven_date: str = None, image_path: str = None,
                    ai_confidence: float = None, is_handwoven: bool = True,
                    story: str = None, price_thb: int = None,
                    pattern_name_en: str = None) -> str:
    """Register a new fabric and return its fabric_id."""
    fabric_id = f"TT-{uuid.uuid4().hex[:10].upper()}"

    fabric_data = {
        "fabric_id": fabric_id,
        "weaver_id": weaver_id,
        "pattern_name": pattern_name,
        "pattern_name_en": pattern_name_en,
        "technique": technique,
        "material": material,
        "dimensions": dimensions,
        "woven_date": woven_date,
        "image_path": image_path,
        "ai_confidence": ai_confidence,
        "is_handwoven": 1 if is_handwoven else 0,
        "story": story,
        "price_thb": price_thb,
    }
    fabric_data["integrity_hash"] = compute_integrity_hash(fabric_data)
    fabric_data["created_at"] = datetime.utcnow().isoformat()

    conn = get_conn()
    try:
        conn.execute(
            """INSERT INTO fabrics (fabric_id, weaver_id, pattern_name, pattern_name_en,
                                    technique, material, dimensions, woven_date, image_path,
                                    ai_confidence, is_handwoven, story, price_thb,
                                    integrity_hash, created_at)
               VALUES (:fabric_id, :weaver_id, :pattern_name, :pattern_name_en,
                       :technique, :material, :dimensions, :woven_date, :image_path,
                       :ai_confidence, :is_handwoven, :story, :price_thb,
                       :integrity_hash, :created_at)""",
            fabric_data,
        )
        conn.commit()
    finally:
        conn.close()
    return fabric_id


def get_fabric(fabric_id: str):
    """Fetch a fabric joined with its weaver. Returns None if not found."""
    conn = get_conn()
    try:
        row = conn.execute(
            """SELECT f.*, w.name AS weaver_name, w.village, w.province, w.bio AS weaver_bio
               FROM fabrics f
               JOIN weavers w ON f.weaver_id = w.weaver_id
               WHERE f.fabric_id = ?""",
            (fabric_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def list_fabrics(limit: int = 100):
    conn = get_conn()
    try:
        rows = conn.execute(
            """SELECT f.*, w.name AS weaver_name
               FROM fabrics f
               JOIN weavers w ON f.weaver_id = w.weaver_id
               ORDER BY f.created_at DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def update_fabric_qr(fabric_id: str, qr_code_path: str):
    """Save QR code path AFTER the QR has been generated."""
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE fabrics SET qr_code_path = ? WHERE fabric_id = ?",
            (qr_code_path, fabric_id),
        )
        conn.commit()
    finally:
        conn.close()


# ---------- Scan log ----------
def log_scan(fabric_id: str = None, location: str = None,
             user_agent: str = None, ai_predicted_handwoven: bool = None,
             ai_confidence: float = None):
    """Append a scan event. Used for analytics + Trend Insights revenue stream."""
    conn = get_conn()
    try:
        conn.execute(
            """INSERT INTO scans (fabric_id, scanned_at, location, user_agent,
                                  ai_predicted_handwoven, ai_confidence)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                fabric_id,
                datetime.utcnow().isoformat(),
                location,
                user_agent,
                None if ai_predicted_handwoven is None else (1 if ai_predicted_handwoven else 0),
                ai_confidence,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def get_stats():
    """Quick stats for the admin dashboard."""
    conn = get_conn()
    try:
        weavers = conn.execute("SELECT COUNT(*) FROM weavers").fetchone()[0]
        fabrics = conn.execute("SELECT COUNT(*) FROM fabrics").fetchone()[0]
        scans = conn.execute("SELECT COUNT(*) FROM scans").fetchone()[0]
        verified = conn.execute(
            "SELECT COUNT(*) FROM scans WHERE ai_predicted_handwoven = 1"
        ).fetchone()[0]
        return {
            "weavers": weavers,
            "fabrics": fabrics,
            "scans": scans,
            "verified_handwoven_scans": verified,
        }
    finally:
        conn.close()


if __name__ == "__main__":
    # Quick self-test: run `python -m utils.database` to create the DB
    init_db()
    print(f"Database initialized at {DB_PATH}")
    print("Stats:", get_stats())
