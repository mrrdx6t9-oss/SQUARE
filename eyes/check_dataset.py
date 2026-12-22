"""Local-only FER2013 audit. No training, uploads, image changes or camera use."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import random
import sys
import os
import tempfile

HERE = Path(__file__).resolve().parent
DATA_ROOT = HERE / "data" / "fer2013"
LABELS = HERE / "models" / "labels.json"
CLASSES = ("angry", "disgust", "fear", "happy", "neutral", "sad", "surprise")
SPLITS = ("train", "test")
SIZE = 48
EXTS = {".jpg", ".jpeg", ".png"}
# ImageFolder can read these too, but this audit intentionally accepts only
# the original FER2013 formats so unsupported images cannot pass unnoticed.
OTHER_IMAGE_EXTS = {".bmp", ".ppm", ".pgm", ".tif", ".tiff", ".webp", ".gif"}
MAX_IMAGE_BYTES = 4 * 1024 * 1024
TILE, PER_ROW = 96, 8


class DatasetError(Exception):
    pass


@dataclass(frozen=True)
class Decoded:
    shape: tuple[int, ...]
    pixels: bytes


def linked(path: Path) -> bool:
    """Do not follow dataset symlinks or Windows junctions."""
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def children(path: Path):
    return sorted(path.iterdir(), key=lambda p: (p.name.casefold(), p.name))


def find_root(base: Path) -> Path | None:
    """Accept a split root or one unambiguous wrapper directory."""
    base = Path(base)
    if linked(base) or not base.is_dir():
        return None
    has_split = lambda p: any((p / split).is_dir() or linked(p / split) for split in SPLITS)
    if has_split(base):
        return base
    candidates = [p for p in children(base) if not linked(p) and p.is_dir() and has_split(p)]
    if len(candidates) > 1:
        raise DatasetError("Multiple dataset roots found. Specify one exact --root.")
    return candidates[0] if candidates else None


def verify_contract(labels: Path = LABELS):
    """The exported model and Colab ImageFolder order must agree."""
    try:
        meta = json.loads(labels.read_text(encoding="utf-8"))
        if (not isinstance(meta, dict) or meta.get("classes") != list(CLASSES)
                or meta.get("input_size") != SIZE
                or meta.get("mean") != 0.5 or meta.get("std") != 0.5):
            raise DatasetError("Model labels or preprocessing do not match the FER2013 contract.")
    except (OSError, ValueError, TypeError) as exc:
        raise DatasetError("Could not read model label metadata.") from exc
    return meta


def collect_images(folder: Path):
    """Mirror ImageFolder's recursive layout, without following links."""
    supported, links, unsupported = [], [], []
    stack = [folder]
    while stack:
        for p in children(stack.pop()):
            if linked(p):
                links.append(p)
            elif p.is_dir():
                stack.append(p)
            elif p.suffix.lower() in EXTS and p.is_file():
                supported.append(p)
            elif p.suffix.lower() in OTHER_IMAGE_EXTS and p.is_file():
                unsupported.append(p)
    return sorted(supported), links, unsupported


def opencv_decoder():
    """Import the original project dependencies only when needed."""
    # Limit decoded pixel count well above 48x48 but below huge images.
    # OpenCV reads the setting when its library initializes.
    os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", "1048576")
    try:
        import cv2
        import numpy as np
    except ImportError as exc:
        raise DatasetError("OpenCV and NumPy are required. Install the root requirements.txt in your venv.") from exc

    def decode(raw: bytes):
        image = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        return None if image is None else Decoded(tuple(image.shape), image.tobytes())
    return decode


def read_image(path: Path, decode):
    try:
        # A bounded read also handles a file that grows after enumeration.
        if linked(path) or not path.is_file():
            return "unreadable", None
        with path.open("rb") as file:
            raw = file.read(MAX_IMAGE_BYTES + 1)
        if len(raw) > MAX_IMAGE_BYTES:
            return "oversized", None
        if not raw:
            return "unreadable", None
        image = decode(raw)
        if image is None:
            return "unreadable", None
        if image.shape != (SIZE, SIZE):
            return "wrong_size", image.shape
        if len(image.pixels) != SIZE * SIZE:
            return "unreadable", None
        return "valid", image
    except Exception:
        # Invalid image or file access error; never print full local paths.
        return "unreadable", None


def audit(base: Path, decode, *, sample_per_class: int | None = None,
          seed: int = 0, grid: bool = False, details: bool = False):
    """Return aggregate diagnostics and optional small local preview tiles."""
    if sample_per_class is not None and sample_per_class <= 0:
        raise DatasetError("--sample-per-class must be positive.")
    root = find_root(base)
    if root is None:
        raise DatasetError("Dataset not found. Expected train/ and test/ under eyes/data/fer2013 or --root.")
    verify_contract()

    report = {"status": "pass", "scope": "full" if sample_per_class is None else "sampled",
              "sample_per_class": sample_per_class, "seed": seed,
              "expected_classes": list(CLASSES), "expected_shape": [SIZE, SIZE],
              "splits": {}, "duplicates": {}, "errors": [], "warnings": []}
    if details:
        report["examples"] = {}
    errors, warnings = report["errors"], report["warnings"]
    hashes = defaultdict(Counter)
    representatives = defaultdict(lambda: defaultdict(list)) if details else None
    tiles = {name: [] for name in CLASSES}
    rng = random.Random(seed)

    def example(kind, path):
        if details:
            bucket = report["examples"].setdefault(kind, [])
            if len(bucket) < 10:
                bucket.append(path.relative_to(root).as_posix())

    for split in SPLITS:
        split_dir = root / split
        counts = {name: {"found": 0, "checked": 0, "valid": 0, "unreadable": 0,
                         "wrong_size": 0, "oversized": 0, "links": 0, "unsupported": 0,
                         "observed_shapes": {}}
                  for name in CLASSES}
        info = report["splits"][split] = {"classes": counts, "missing_classes": [],
                                          "unexpected_classes": [], "present": False}
        if linked(split_dir) or not split_dir.is_dir():
            errors.append(f"{split}: missing or linked split directory.")
            info["missing_classes"] = list(CLASSES)
        else:
            info["present"] = True
            folders = {}
            for p in children(split_dir):
                if linked(p):
                    errors.append(f"{split}: linked entry skipped.")
                    example("link", p)
                elif p.is_dir():
                    if p.name in CLASSES:
                        folders[p.name] = p
                    else:
                        info["unexpected_classes"].append(p.name if details else "(unexpected folder)")
                        example("unexpected_class", p)
                elif p.suffix.lower() in EXTS | OTHER_IMAGE_EXTS:
                    errors.append(f"{split}: image outside a class folder.")
                    example("unlabelled", p)
            info["missing_classes"] = [name for name in CLASSES if name not in folders]
            if info["missing_classes"]:
                errors.append(f"{split}: missing class folder(s).")
            if info["unexpected_classes"]:
                errors.append(f"{split}: unexpected class folder(s).")
            for name, folder in folders.items():
                c = counts[name]
                files, links, unsupported = collect_images(folder)
                c["found"], c["links"], c["unsupported"] = len(files), len(links), len(unsupported)
                if not files:
                    errors.append(f"{split}/{name}: empty class.")
                if links or unsupported:
                    errors.append(f"{split}/{name}: linked or unsupported entries.")
                for p in links:
                    example("link", p)
                for p in unsupported:
                    example("unsupported", p)

                # All counts are measured; only decoding and duplicate detection
                # are restricted by the optional per-class sample.
                picked = files.copy()
                rng.shuffle(picked)
                if sample_per_class is not None:
                    picked = picked[:sample_per_class]
                c["checked"] = len(picked)
                shapes = Counter()
                for path in picked:
                    status, value = read_image(path, decode)
                    c[status] += 1
                    if status == "valid":
                        shapes[f"{SIZE}x{SIZE}"] += 1
                        digest = hashlib.sha256(value.pixels).digest()
                        hashes[digest][(split, name)] += 1
                        if representatives is not None:
                            reps = representatives[digest][(split, name)]
                            if len(reps) < 2:
                                reps.append(path)
                        if grid and split == "train" and len(tiles[name]) < PER_ROW:
                            tiles[name].append(value.pixels)
                    else:
                        if status == "wrong_size":
                            shapes["x".join(map(str, value))] += 1
                        example(status, path)
                c["observed_shapes"] = dict(sorted(shapes.items()))
                if c["unreadable"] or c["wrong_size"] or c["oversized"]:
                    errors.append(f"{split}/{name}: invalid image(s).")
        info["total"] = {key: sum(c[key] for c in counts.values())
                         for key in ("found", "checked", "valid", "unreadable", "wrong_size", "oversized", "links", "unsupported")}
        sizes = [c["found"] for c in counts.values()]
        info["largest_to_smallest_class_ratio"] = round(max(sizes) / min(sizes), 3) if min(sizes) else None

    # Compare exact 48x48 decoded grayscale bytes, never identities or filenames.
    cross = conflict = within = 0
    duplicate_examples = {"cross_split": [], "conflicting_label": [], "within_split": []}

    def pair(kind, paths):
        if details and len(duplicate_examples[kind]) < 5:
            duplicate_examples[kind].append([p.relative_to(root).as_posix() for p in paths])

    for digest, group in hashes.items():
        by_split = Counter()
        labels = set()
        for (split, label), count in group.items():
            by_split[split] += count
            labels.add(label)
        cross += int(len(by_split) > 1)
        conflict += int(len(labels) > 1)
        within += sum(count > 1 for count in by_split.values())
        if representatives is not None and (len(by_split) > 1 or len(labels) > 1 or any(n > 1 for n in by_split.values())):
            reps = representatives[digest]
            if len(by_split) > 1:
                pair("cross_split", [next(paths[0] for (s, _), paths in reps.items() if s == split)
                                     for split in SPLITS])
            if len(labels) > 1:
                pair("conflicting_label", [next(paths[0] for (_, label), paths in reps.items() if label == name)
                                            for name in sorted(labels)[:2]])
            for split, count in by_split.items():
                if count > 1:
                    pair("within_split", [p for (s, _), paths in reps.items() if s == split for p in paths][:2])
    if details:
        report["duplicate_examples"] = duplicate_examples
    report["duplicates"] = {"cross_split_groups": cross, "conflicting_label_groups": conflict,
                            "within_split_groups": within}
    if cross:
        errors.append("Exact decoded images appear in both train and test.")
    if conflict:
        errors.append("Exact decoded images have conflicting class labels.")
    if within:
        warnings.append("Exact duplicate image groups occur inside a split; review before training.")
    if sample_per_class is not None:
        warnings.append("Sample only: image validity and duplicate checks cannot certify the entire dataset.")
    report["status"] = "fail" if errors else "sampled_pass" if sample_per_class is not None else "pass"
    return report, tiles


def save_grid(tiles, directory: Path = DATA_ROOT.parent):
    """Explicit opt-in visualization, only in the ignored Eyes data folder."""
    import cv2
    import numpy as np
    if not any(tiles.values()):
        return False
    if linked(directory):
        raise DatasetError("Preview directory is linked; refusing to write.")
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "sample_grid.png"
    if linked(target):
        raise DatasetError("Preview target is linked; refusing to write.")
    rows = []
    for name in CLASSES:
        cells = [cv2.resize(np.frombuffer(pixels, np.uint8).reshape(SIZE, SIZE), (TILE, TILE))
                 for pixels in tiles[name]]
        cells += [np.zeros((TILE, TILE), np.uint8) for _ in range(PER_ROW - len(cells))]
        label = np.zeros((TILE, 150), np.uint8)
        cv2.putText(label, name, (8, TILE // 2 + 6), cv2.FONT_HERSHEY_SIMPLEX, .6, 255, 1)
        rows.append(np.hstack([label] + cells))
    ok, data = cv2.imencode(".png", np.vstack(rows))
    if not ok:
        raise DatasetError("Could not encode the local preview.")
    # Replace rather than truncate, so an existing hard-linked file cannot
    # cause writes to another file. Never alter a source image.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=directory, prefix=".sample-grid-", suffix=".png", delete=False) as file:
            temporary = Path(file.name)
            file.write(data.tobytes())
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return True


def print_report(report):
    print(f"FER2013 audit: {report['status'].upper()} ({report['scope']})")
    print("Contract: 7 ordered classes, grayscale 48x48.")
    for split, info in report["splits"].items():
        print(f"\n{split.upper()}")
        for name, c in info["classes"].items():
            print(f"  {name:<10} found={c['found']:>6} checked={c['checked']:>6} "
                  f"valid={c['valid']:>6} unreadable={c['unreadable']} "
                  f"wrong_size={c['wrong_size']} oversized={c['oversized']} "
                  f"links={c['links']} unsupported={c['unsupported']}")
        if info["missing_classes"]:
            print("  Missing classes:", ", ".join(info["missing_classes"]))
        if info["unexpected_classes"]:
            print("  Unexpected class folders:", len(info["unexpected_classes"]))
        print("  Total:", info["total"])
        print("  Largest/smallest class ratio:", info["largest_to_smallest_class_ratio"])
        shapes = Counter()
        for c in info["classes"].values():
            shapes.update(c["observed_shapes"])
        print("  Observed grayscale sizes:", dict(sorted(shapes.items())))
    print("\nExact decoded duplicate groups:", report["duplicates"])
    for error in report["errors"]:
        print("ERROR:", error)
    for warning in report["warnings"]:
        print("NOTE:", warning)
    for issue, paths in report.get("examples", {}).items():
        print(f"  {issue} examples (max 10):", json.dumps(paths))
    for issue, pairs in report.get("duplicate_examples", {}).items():
        if pairs:
            print(f"  {issue} pairs (max 5):", json.dumps(pairs))
    if "grid_saved" in report:
        print("Local sample grid:", "eyes/data/sample_grid.png" if report["grid_saved"] else "not generated")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DATA_ROOT, help="FER2013 split root or one wrapper folder")
    parser.add_argument("--sample-per-class", type=int, default=None, metavar="N", help="deterministic partial audit; default checks all")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--json", action="store_true", help="aggregate machine-readable output to stdout")
    parser.add_argument("--details", action="store_true", help="include bounded relative path examples (keep private)")
    parser.add_argument("--grid", action="store_true", help="save local sample images in ignored eyes/data/sample_grid.png")
    args = parser.parse_args(argv)
    try:
        if args.sample_per_class is not None and args.sample_per_class <= 0:
            raise DatasetError("--sample-per-class must be positive.")
        if find_root(args.root) is None:
            raise DatasetError("Dataset not found. Expected train/ and test/ under eyes/data/fer2013 or --root.")
        verify_contract()
        report, tiles = audit(args.root, opencv_decoder(), sample_per_class=args.sample_per_class,
                              seed=args.seed, grid=args.grid, details=args.details)
        if args.grid:
            report["grid_saved"] = save_grid(tiles)
    except DatasetError as exc:
        print(json.dumps({"status": "unavailable", "error": str(exc)}) if args.json else str(exc))
        return 2
    except OSError:
        message = "Could not read the dataset or write the requested local preview. Check folder permissions."
        print(json.dumps({"status": "unavailable", "error": message}) if args.json else message)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print_report(report)
    return 1 if report["status"] == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
