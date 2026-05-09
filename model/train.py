"""
Thak Thai - Training Script
============================
Fine-tunes MobileNetV2 on a binary classification task:
  Class 0: machine_made
  Class 1: handwoven

Folder layout this script expects (auto-created by sample_data/seed_data.py):
  sample_data/
    handwoven/        <- put real handwoven fabric photos here
      img1.jpg
      img2.jpg
      ...
    machine_made/     <- put machine-made fabric photos here
      img1.jpg
      ...

Run:
  python -m model.train

Outputs:
  model/thakthai_classifier.keras   <- the trained model file

Tip for the pitch:
- Mention you used "transfer learning from ImageNet to specialise on
  Thai fabric thread patterns" — this is technically what's happening
  and it sounds great to non-technical judges.
"""

import os
import sys
from pathlib import Path

import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "sample_data"
MODEL_OUT = BASE_DIR / "model" / "thakthai_classifier.keras"

IMG_SIZE = (224, 224)
BATCH_SIZE = 16
EPOCHS_HEAD = 8       # train classification head only
EPOCHS_FINETUNE = 4   # then fine-tune top layers
LEARNING_RATE_HEAD = 1e-3
LEARNING_RATE_FT = 1e-5


def check_dataset():
    handwoven = list((DATA_DIR / "handwoven").glob("*.*"))
    machine = list((DATA_DIR / "machine_made").glob("*.*"))
    print(f"  handwoven images:    {len(handwoven)}")
    print(f"  machine_made images: {len(machine)}")
    if len(handwoven) < 5 or len(machine) < 5:
        print("\nERROR: Need at least 5 images per class.")
        print(f"Add images to {DATA_DIR}/handwoven/ and {DATA_DIR}/machine_made/")
        print("\nTip: Run `python sample_data/seed_data.py` to generate placeholder images")
        print("(synthetic textures — replace with REAL fabric photos before pitching).")
        sys.exit(1)
    return len(handwoven), len(machine)


def build_model():
    import tensorflow as tf
    from tensorflow.keras import layers, models

    base = tf.keras.applications.MobileNetV2(
        input_shape=(*IMG_SIZE, 3),
        include_top=False,
        weights="imagenet",
    )
    base.trainable = False  # freeze for head training

    inputs = layers.Input(shape=(*IMG_SIZE, 3))
    # Data augmentation only at training time
    x = layers.RandomFlip("horizontal")(inputs)
    x = layers.RandomRotation(0.1)(x)
    x = layers.RandomZoom(0.1)(x)
    x = layers.RandomBrightness(0.1)(x)
    x = tf.keras.applications.mobilenet_v2.preprocess_input(x)
    x = base(x, training=False)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dropout(0.3)(x)
    x = layers.Dense(64, activation="relu")(x)
    x = layers.Dropout(0.2)(x)
    outputs = layers.Dense(1, activation="sigmoid", name="is_handwoven")(x)

    model = models.Model(inputs, outputs, name="thakthai_classifier")
    return model, base


def main():
    print("=" * 60)
    print("Thak Thai — MobileNetV2 transfer learning")
    print("=" * 60)
    print(f"Data dir: {DATA_DIR}")
    n_hw, n_mc = check_dataset()
    print(f"\nTraining on {n_hw + n_mc} total images.")

    import tensorflow as tf

    # Build datasets from folders. class_names auto-derived alphabetically:
    #   ['handwoven', 'machine_made'] -> 0, 1
    # We want handwoven = 1 so we relabel below.
    train_ds = tf.keras.utils.image_dataset_from_directory(
        DATA_DIR,
        labels="inferred",
        label_mode="binary",
        class_names=["machine_made", "handwoven"],  # forces handwoven = 1
        image_size=IMG_SIZE,
        batch_size=BATCH_SIZE,
        validation_split=0.2,
        subset="training",
        seed=42,
        shuffle=True,
    )
    val_ds = tf.keras.utils.image_dataset_from_directory(
        DATA_DIR,
        labels="inferred",
        label_mode="binary",
        class_names=["machine_made", "handwoven"],
        image_size=IMG_SIZE,
        batch_size=BATCH_SIZE,
        validation_split=0.2,
        subset="validation",
        seed=42,
        shuffle=True,
    )

    AUTOTUNE = tf.data.AUTOTUNE
    train_ds = train_ds.cache().prefetch(AUTOTUNE)
    val_ds = val_ds.cache().prefetch(AUTOTUNE)

    print("\n[Phase 1] Training classification head (base frozen)...")
    model, base = build_model()
    model.compile(
        optimizer=tf.keras.optimizers.Adam(LEARNING_RATE_HEAD),
        loss="binary_crossentropy",
        metrics=["accuracy"],
    )
    model.fit(train_ds, validation_data=val_ds, epochs=EPOCHS_HEAD)

    print("\n[Phase 2] Fine-tuning top of base network...")
    base.trainable = True
    # Freeze all but the last 30 layers
    for layer in base.layers[:-30]:
        layer.trainable = False
    model.compile(
        optimizer=tf.keras.optimizers.Adam(LEARNING_RATE_FT),
        loss="binary_crossentropy",
        metrics=["accuracy"],
    )
    model.fit(train_ds, validation_data=val_ds, epochs=EPOCHS_FINETUNE)

    MODEL_OUT.parent.mkdir(exist_ok=True)
    model.save(str(MODEL_OUT))
    print(f"\n✅ Model saved to {MODEL_OUT}")
    print("   The Flask app will pick it up automatically next request.")


if __name__ == "__main__":
    main()
