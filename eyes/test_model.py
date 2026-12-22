"""Local expression model self-test and audited FER2013 holdout evaluation."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import random
import sys

if __package__:
    from . import check_dataset as dataset
    from . import emotion
else:
    import check_dataset as dataset
    import emotion

HERE = Path(__file__).resolve().parent
MODEL = emotion.MODEL_PATH
LABELS = emotion.LABELS_PATH
TEST_DIR = dataset.DATA_ROOT / "test"
CLASSES = dataset.CLASSES


def self_test(classifier):
    """Non-face synthetic inputs verify tensor, network shape and finite output."""
    np = emotion.numpy_module()
    patterns = (
        np.zeros((dataset.SIZE, dataset.SIZE), dtype=np.uint8),
        np.full((dataset.SIZE, dataset.SIZE), 255, dtype=np.uint8),
        ((np.indices((dataset.SIZE, dataset.SIZE)).sum(axis=0) % 2) * 255).astype(np.uint8),
    )
    for gray in patterns:
        classifier.predict(gray)
    return {"status": "pass", "scope": "synthetic_model_smoke_test",
            "inputs": len(patterns), "classes": list(CLASSES),
            "input_shape": [1, 1, dataset.SIZE, dataset.SIZE],
            "output_shape": [1, len(CLASSES)],
            "note": "Model execution only; no real dataset or accuracy measurement."}


def evaluate(root, classifier, decode, sample_per_class=40, seed=1):
    """No accuracy numbers unless the full dataset passes Step 2."""
    if sample_per_class is not None and sample_per_class <= 0:
        raise dataset.DatasetError("--sample-per-class must be positive.")
    root = dataset.find_root(root)
    if root is None:
        raise dataset.DatasetError("Dataset not found. Use --self-test to verify just the model.")
    audit, _ = dataset.audit(root, decode, seed=seed)
    if audit["status"] != "pass":
        return {"status": "audit_failed", "scope": "none", "audit": audit,
                "note": "Review the dataset audit first. No model accuracy was computed."}
    rng = random.Random(seed)
    np = emotion.numpy_module()
    matrix = [[0 for _ in CLASSES] for _ in CLASSES]
    rows = {}
    for i, label in enumerate(CLASSES):
        files, links, unsupported = dataset.collect_images(root / "test" / label)
        if links or unsupported or len(files) != audit["splits"]["test"]["classes"][label]["found"]:
            raise dataset.DatasetError("Test data changed after the audit. Run again.")
        rng.shuffle(files)
        picks = files if sample_per_class is None else files[:sample_per_class]
        accepted = accepted_correct = correct = 0
        for path in picks:
            status, decoded = dataset.read_image(path, decode)
            if status != "valid":
                raise dataset.DatasetError("Test image changed or could not be decoded after audit. Run again.")
            gray = np.frombuffer(decoded.pixels, dtype=np.uint8).reshape(dataset.SIZE, dataset.SIZE)
            result = classifier.predict(gray)
            j = CLASSES.index(result["top"])
            matrix[i][j] += 1
            right = j == i
            correct += int(right)
            if result["label"] != "unsure":
                accepted += 1
                accepted_correct += int(right)
        count = len(picks)
        if not count:
            raise dataset.DatasetError("No test image was available after audit.")
        rows[label] = {"available": len(files), "evaluated": count, "correct": correct,
                       "top1_accuracy": correct / count, "accepted": accepted,
                       "accepted_correct": accepted_correct, "unsure": count - accepted}
    total = sum(row["evaluated"] for row in rows.values())
    right = sum(row["correct"] for row in rows.values())
    accepted = sum(row["accepted"] for row in rows.values())
    accepted_correct = sum(row["accepted_correct"] for row in rows.values())
    return {"status": "pass", "scope": "full_test" if sample_per_class is None else "sampled_test",
            "audit": {"status": audit["status"], "scope": audit["scope"], "warnings": audit["warnings"]},
            "seed": seed, "sample_per_class": sample_per_class, "classes": list(CLASSES),
            "per_class": rows, "confusion_matrix": matrix,
            "evaluated": total, "correct": right, "top1_accuracy": right / total,
            "macro_class_accuracy": sum(row["top1_accuracy"] for row in rows.values()) / len(CLASSES),
            "accepted": accepted, "unsure": total - accepted,
            "accepted_fraction": accepted / total,
            "accepted_top1_accuracy": accepted_correct / accepted if accepted else None,
            "confidence_threshold": emotion.UNSURE_BELOW,
            "note": "Agreement with dataset labels, not real human mood or calibrated confidence."}


def show(report):
    print("Expression model:", report["status"], "|", report.get("scope", "none"))
    if report["status"] == "audit_failed":
        dataset.print_report(report["audit"])
    elif report.get("scope") == "synthetic_model_smoke_test":
        print("Synthetic forward passes:", report["inputs"], "| output:", report["output_shape"])
    elif "per_class" in report:
        for name, row in report["per_class"].items():
            print(f"  {name:<10} {row['correct']}/{row['evaluated']} "
                  f"({row['top1_accuracy']:.1%}) | unsure: {row['unsure']}")
        print(f"Top-1: {report['correct']}/{report['evaluated']} = {report['top1_accuracy']:.1%}")
        print(f"Macro class accuracy: {report['macro_class_accuracy']:.1%}")
        print(f"Accepted fraction: {report['accepted_fraction']:.1%} | unsure: {report['unsure']}")
        accepted = report["accepted_top1_accuracy"]
        print("Top-1 among accepted:", "n/a" if accepted is None else f"{accepted:.1%}")
        print("Confusion matrix (actual rows, predicted columns):", " ".join(CLASSES))
        for name, row in zip(CLASSES, report["confusion_matrix"]):
            print(f"  {name:<10}", " ".join(str(n) for n in row))
    print(report.get("note", ""))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=dataset.DATA_ROOT)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--self-test", action="store_true", help="No dataset or camera required")
    mode.add_argument("--full", action="store_true", help="Evaluate all test images after a full audit")
    mode.add_argument("--sample-per-class", type=int, default=None, metavar="N",
                      help="Deterministic partial test sample, default 40 per class")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.sample_per_class is not None and args.sample_per_class <= 0:
            raise dataset.DatasetError("--sample-per-class must be positive.")
        if not args.self_test and dataset.find_root(args.root) is None:
            raise dataset.DatasetError("Dataset not found. Use --self-test to verify just the model.")
        decode = None if args.self_test else dataset.opencv_decoder()
        classifier = emotion.get_classifier()
        report = (self_test(classifier) if args.self_test else evaluate(
            args.root, classifier, decode,
            sample_per_class=None if args.full else args.sample_per_class or 40, seed=args.seed))
    except (emotion.ModelError, dataset.DatasetError, OSError) as exc:
        message = str(exc) if not isinstance(exc, OSError) else "Local model or dataset I/O error."
        report = {"status": "unavailable", "error": message}
        print(json.dumps(report) if args.json else message)
        return 2
    print(json.dumps(report, indent=2)) if args.json else show(report)
    return 1 if report["status"] != "pass" else 0


if __name__ == "__main__":
    sys.exit(main())
