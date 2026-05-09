"""
Thak Thai - QR Code Generator
==============================
Generates QR codes that point to the certificate URL of each fabric.

The URL contains the fabric_id which is then verified server-side using
the integrity_hash. So even if someone copies the QR onto a fake fabric,
the certificate page will show the REAL fabric (and the AI scan won't
match the photo of the fake).
"""

import os
from pathlib import Path

import qrcode
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.moduledrawers import RoundedModuleDrawer
from qrcode.image.styles.colormasks import SolidFillColorMask

BASE_DIR = Path(__file__).resolve().parent.parent
QR_OUTPUT_DIR = BASE_DIR / "static" / "qrcodes"
QR_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def get_base_url() -> str:
    """The public URL where the certificate page lives."""
    return os.environ.get("PUBLIC_BASE_URL", "http://localhost:5000").rstrip("/")


def generate_qr(fabric_id: str, fancy: bool = True) -> str:
    """
    Generate a QR code for a fabric and return the file path.
    The QR encodes a URL like:  https://thakthai.example/cert/TT-AB12CD34EF
    """
    cert_url = f"{get_base_url()}/cert/{fabric_id}"

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,  # high redundancy
        box_size=10,
        border=2,
    )
    qr.add_data(cert_url)
    qr.make(fit=True)

    if fancy:
        # Branded gold-on-navy QR matching your pitch deck colors
        img = qr.make_image(
            image_factory=StyledPilImage,
            module_drawer=RoundedModuleDrawer(),
            color_mask=SolidFillColorMask(
                back_color=(248, 245, 235),     # cream
                front_color=(13, 27, 60),       # deep navy
            ),
        )
    else:
        img = qr.make_image(fill_color="black", back_color="white")

    out_path = QR_OUTPUT_DIR / f"{fabric_id}.png"
    img.save(str(out_path))
    return str(out_path)


def get_relative_qr_path(fabric_id: str) -> str:
    """Return the path relative to /static/ for use in templates."""
    return f"qrcodes/{fabric_id}.png"


if __name__ == "__main__":
    test_id = "TT-DEMO00000"
    path = generate_qr(test_id)
    print(f"QR code saved to {path}")
