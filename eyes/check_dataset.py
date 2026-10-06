import os
import random
from pathlib import Path

import cv2
import numpy as np

DATA_ROOT = Path(__file__).resolve().parent / "data" / "fer2013"
EXTS = {".jpg", ".jpeg", ".png"}
TILE, PER_ROW = 96, 8


def find_root(base):
    """Find the folder that contains 'train' (allows one extra folder level)."""
    if (base / "train").is_dir():
        return base
    if base.is_dir():
        for sub in base.iterdir():
            if sub.is_dir() and (sub / "train").is_dir():
                return sub
    return None


def list_images(folder):
    return [p for p in folder.iterdir() if p.suffix.lower() in EXTS]


def class_folders(split_dir):
    return sorted(d for d in split_dir.iterdir() if d.is_dir())


def main():
    root = find_root(DATA_ROOT)
    if root is None:
        print("Could not find the dataset.")
        print("Expected: eyes\\data\\fer2013\\train and eyes\\data\\fer2013\\test")
        return
    print("Dataset found at:", root, "\n")

    random.seed(0)
    for split in ("train", "test"):
        split_dir = root / split
        if not split_dir.is_dir():
            print(f"Missing folder: {split}\n")
            continue
        classes = class_folders(split_dir)
        print(split.upper())
        all_files, total = [], 0
        for c in classes:
            files = list_images(c)
            all_files += files
            total += len(files)
            print(f"  {c.name:<10} {len(files)}")
        print(f"  {'TOTAL':<10} {total}")

        # health check on a random sample
        sample = random.sample(all_files, min(300, len(all_files)))
        bad, shapes = 0, set()
        for p in sample:
            img = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
            if img is None:
                bad += 1
            else:
                shapes.add(img.shape)
        print(f"  Checked {len(sample)} images: unreadable = {bad}, sizes = {sorted(shapes)}\n")

    # sample picture grid from the train set
    train_dir = root / "train"
    rows = []
    if train_dir.is_dir():
        for c in class_folders(train_dir):
            files = list_images(c)
            picks = random.sample(files, min(PER_ROW, len(files)))
            tiles = []
            for p in picks:
                img = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
                if img is None:
                    img = np.zeros((TILE, TILE), np.uint8)
                tiles.append(cv2.resize(img, (TILE, TILE)))
            while len(tiles) < PER_ROW:
                tiles.append(np.zeros((TILE, TILE), np.uint8))
            label = np.zeros((TILE, 150), np.uint8)
            cv2.putText(label, c.name, (8, TILE // 2 + 6),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, 255, 1)
            rows.append(np.hstack([label] + tiles))
    if rows:
        out = DATA_ROOT.parent / "sample_grid.png"
        cv2.imwrite(str(out), np.vstack(rows))
        print("Saved sample picture grid:", out)
        try:
            os.startfile(out)  # opens the picture on Windows
        except Exception:
            pass


if __name__ == "__main__":
    main()
