"""
Thak Thai - Flask backend
==========================
Run with:
    python app.py
Then visit http://localhost:5000
"""

import os
import io
import secrets
import logging
from pathlib import Path

from flask import (
    Flask, render_template, request, jsonify, redirect, url_for,
    send_from_directory, abort,
)
from flask_cors import CORS
from werkzeug.utils import secure_filename
from PIL import Image

# Load .env file if present (so PUBLIC_BASE_URL etc. work in dev)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from utils import database
from utils import qr_generator
from model import predict as ai_predict


BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "static" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "heic"}
MAX_UPLOAD_BYTES = 8 * 1024 * 1024  # 8 MB

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
CORS(app)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("thakthai")

# Ensure DB exists at startup
database.init_db()


# ---------- Helpers ----------
def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def save_uploaded_image(file_storage, prefix: str = "scan") -> Path:
    """Save an uploaded file with a safe filename, return its absolute path."""
    if not file_storage or not file_storage.filename:
        raise ValueError("No file provided")
    if not allowed_file(file_storage.filename):
        raise ValueError(f"File type not allowed: {file_storage.filename}")

    ext = file_storage.filename.rsplit(".", 1)[1].lower()
    name = f"{prefix}_{secrets.token_hex(8)}.{ext}"
    path = UPLOAD_DIR / secure_filename(name)
    file_storage.save(str(path))

    # Re-open + re-save through PIL to strip EXIF and validate it's an actual image
    try:
        img = Image.open(path).convert("RGB")
        img.thumbnail((1600, 1600))  # cap dimensions
        img.save(path)
    except Exception as e:
        path.unlink(missing_ok=True)
        raise ValueError(f"Invalid image file: {e}")
    return path


# ---------- Pages ----------
@app.route("/")
def home():
    """Landing page — shows the scan camera UI."""
    stats = database.get_stats()
    return render_template("index.html", stats=stats)


@app.route("/cert/<fabric_id>")
def certificate(fabric_id):
    """The Digital Product Passport (DPP) certificate page."""
    fabric = database.get_fabric(fabric_id)
    if not fabric:
        return render_template("not_found.html", fabric_id=fabric_id), 404

    integrity_ok = database.verify_integrity(fabric)
    qr_rel = qr_generator.get_relative_qr_path(fabric_id)

    # Log this view as a scan event (helps Trend Analytics revenue line)
    database.log_scan(
        fabric_id=fabric_id,
        location=request.headers.get("X-Forwarded-For", request.remote_addr),
        user_agent=request.headers.get("User-Agent"),
        ai_predicted_handwoven=None,
    )

    return render_template(
        "certificate.html",
        fabric=fabric,
        integrity_ok=integrity_ok,
        qr_path=qr_rel,
        public_url=f"{qr_generator.get_base_url()}/cert/{fabric_id}",
    )


@app.route("/admin")
def admin():
    """Admin panel for shop owners and weavers to register a new fabric."""
    weavers = database.list_weavers()
    fabrics = database.list_fabrics(limit=20)
    stats = database.get_stats()
    return render_template("admin.html", weavers=weavers, fabrics=fabrics, stats=stats)


# ---------- API endpoints ----------
@app.route("/api/scan", methods=["POST"])
def api_scan():
    """
    Buyer-side endpoint. Accepts a fabric photo (multipart 'image').
    Returns AI verdict + (if a fabric_id was supplied) the certificate.
    """
    if "image" not in request.files:
        return jsonify({"error": "No image uploaded"}), 400

    try:
        path = save_uploaded_image(request.files["image"], prefix="scan")
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    result = ai_predict.predict(path)

    # Optional fabric_id (e.g. user already scanned QR)
    fabric_id = request.form.get("fabric_id") or request.args.get("fabric_id")
    fabric = database.get_fabric(fabric_id) if fabric_id else None

    # Audit log
    database.log_scan(
        fabric_id=fabric_id,
        location=request.headers.get("X-Forwarded-For", request.remote_addr),
        user_agent=request.headers.get("User-Agent"),
        ai_predicted_handwoven=result["is_handwoven"],
        ai_confidence=result["confidence"],
    )

    response = {
        "ai": result,
        "image_url": f"/static/uploads/{path.name}",
        "verdict": _verdict_from_result(result, fabric),
    }
    if fabric:
        response["fabric"] = fabric
        response["integrity_ok"] = database.verify_integrity(fabric)
        response["certificate_url"] = f"/cert/{fabric_id}"

    return jsonify(response)


def _verdict_from_result(ai_result, fabric):
    """Human-readable verdict for the UI."""
    if ai_result["needs_human_review"]:
        return {
            "code": "REVIEW",
            "label_th": "ต้องการการตรวจสอบจากผู้เชี่ยวชาญ",
            "label_en": "Needs expert review",
            "color": "amber",
        }
    if ai_result["is_handwoven"]:
        if fabric and not database.verify_integrity(fabric):
            return {
                "code": "TAMPERED",
                "label_th": "ใบรับรองถูกแก้ไข — ไม่น่าเชื่อถือ",
                "label_en": "Certificate tampered",
                "color": "red",
            }
        return {
            "code": "AUTHENTIC",
            "label_th": "ผ้าทอมือแท้",
            "label_en": "Authentic handwoven",
            "color": "green",
        }
    return {
        "code": "MACHINE",
        "label_th": "ผ้าทอเครื่อง",
        "label_en": "Machine-made fabric",
        "color": "red",
    }


@app.route("/api/register", methods=["POST"])
def api_register():
    """
    Producer-side endpoint. Registers a new fabric and returns the
    fabric_id + QR code URL.
    """
    # Read fields
    fields = {
        "weaver_id": request.form.get("weaver_id"),
        "pattern_name": request.form.get("pattern_name"),
        "pattern_name_en": request.form.get("pattern_name_en"),
        "technique": request.form.get("technique"),
        "material": request.form.get("material"),
        "dimensions": request.form.get("dimensions"),
        "woven_date": request.form.get("woven_date"),
        "story": request.form.get("story"),
        "price_thb": request.form.get("price_thb"),
    }
    if not fields["weaver_id"] or not fields["pattern_name"]:
        return jsonify({"error": "weaver_id and pattern_name are required"}), 400

    if fields["price_thb"]:
        try:
            fields["price_thb"] = int(fields["price_thb"])
        except ValueError:
            fields["price_thb"] = None

    image_path = None
    ai_confidence = None
    is_handwoven = True
    if "image" in request.files and request.files["image"].filename:
        try:
            saved = save_uploaded_image(request.files["image"], prefix="fabric")
            image_path = f"/static/uploads/{saved.name}"
            ai = ai_predict.predict(saved)
            ai_confidence = ai["confidence"]
            is_handwoven = ai["is_handwoven"]
        except ValueError as e:
            return jsonify({"error": str(e)}), 400

    fabric_id = database.register_fabric(
        weaver_id=fields["weaver_id"],
        pattern_name=fields["pattern_name"],
        pattern_name_en=fields["pattern_name_en"],
        technique=fields["technique"],
        material=fields["material"],
        dimensions=fields["dimensions"],
        woven_date=fields["woven_date"],
        story=fields["story"],
        price_thb=fields["price_thb"],
        image_path=image_path,
        ai_confidence=ai_confidence,
        is_handwoven=is_handwoven,
    )
    qr_path = qr_generator.generate_qr(fabric_id)
    database.update_fabric_qr(fabric_id, qr_generator.get_relative_qr_path(fabric_id))

    return jsonify({
        "fabric_id": fabric_id,
        "qr_url": f"/static/{qr_generator.get_relative_qr_path(fabric_id)}",
        "certificate_url": f"/cert/{fabric_id}",
        "ai_confidence": ai_confidence,
        "is_handwoven": is_handwoven,
    })


@app.route("/api/weaver", methods=["POST"])
def api_create_weaver():
    name = request.form.get("name")
    if not name:
        return jsonify({"error": "name is required"}), 400
    weaver_id = database.add_weaver(
        name=name,
        village=request.form.get("village"),
        province=request.form.get("province"),
        bio=request.form.get("bio"),
        photo_url=request.form.get("photo_url"),
    )
    return jsonify({"weaver_id": weaver_id})


@app.route("/api/stats")
def api_stats():
    return jsonify(database.get_stats())


@app.route("/api/health")
def health():
    return jsonify({"ok": True, "service": "thak-thai", "version": "0.1.0"})


# ---------- Error handlers ----------
@app.errorhandler(413)
def too_large(_):
    return jsonify({"error": "Image too large (max 8 MB)"}), 413


@app.errorhandler(404)
def not_found(_):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Not found"}), 404
    return render_template("not_found.html"), 404


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "True").lower() in ("1", "true", "yes")
    print(f"\n🌿 Thak Thai is running on http://localhost:{port}")
    print(f"   Admin panel:  http://localhost:{port}/admin")
    print(f"   Health check: http://localhost:{port}/api/health\n")
    app.run(host="0.0.0.0", port=port, debug=debug)
