# Eyes · developer tools

Eyes' original OpenCV webcam diagnostic, training notebook, ONNX model and
label mapping remain available. The end-user native companion needs no
training dataset. The Echo Camera Check diagnostic uses the locally bundled
MediaPipe model instead; see `echo/README.md`.

## Part 2.2 · audit a local FER2013 dataset

Use the original root Python virtual environment and installed
`requirements.txt` (OpenCV and NumPy are required). This is a development
command, not a browser or Echo runtime feature. Supply only data you are
allowed to process. The checker does not obtain or redistribute a dataset.

Expected layout (one wrapper directory is also accepted):

```text
eyes/data/fer2013/
  train/
    angry/ disgust/ fear/ happy/ neutral/ sad/ surprise/
  test/
    angry/ disgust/ fear/ happy/ neutral/ sad/ surprise/
```

From the repository root:

```powershell
python eyes/check_dataset.py
python eyes/check_dataset.py --root "C:/path/to/fer2013"
python eyes/check_dataset.py --sample-per-class 40 --seed 42
python eyes/check_dataset.py --json
python eyes/check_dataset.py --details
python eyes/check_dataset.py --grid
```

The default audit decodes every supported JPEG/PNG image in each known
class, including nested subfolders, in deterministic order. It checks the
exact seven alphabetical classes in `models/labels.json` against the
training notebook/export contract: grayscale 48×48, mean/std 0.5 after
pixel/255. Image files over 4 MiB are rejected before decoding; a normal
new CLI process also sets a default OpenCV decoded-pixel limit. This is
intended for trusted local datasets, not as a sandbox for untrusted
malformed-file attacks. Links and Windows junctions inside the dataset
are skipped and flagged.

The report includes per-class counts, checked/valid totals, observed
dimensions, unreadable and oversized files, missing/extra/empty classes,
unsupported formats, and largest-to-smallest class ratio. It detects
exact 48×48 decoded grayscale duplicates across train/test, conflicting
labels, and duplicate groups inside each split. Cross-split duplicates
and conflicting labels fail the audit; within-split duplicates alone
produce a warning. It does not detect perceptual near-duplicates, subject
identity overlap, label correctness, demographic fairness, or model
accuracy. An imbalance ratio is descriptive, not an automatic quality
verdict.

Sampling counts all files but only decodes the selected number per class;
a sampled pass never certifies the whole dataset. Full audit is the default
before model validation. A failure is diagnostic: review the underlying
data; the checker does not move, delete, relabel, resize or retrain anything.

- Exit 0: full pass or explicitly labelled sampled pass.
- Exit 1: audit found structural, image, or duplicate issues.
- Exit 2: dataset missing, ambiguous layout, invalid arguments/metadata,
  dependency unavailable or an I/O error.

No files are written by default. JSON is streamed to stdout and contains
aggregate counts, not image data, absolute paths, or hashes. Use
`--details` only locally if relative path examples and duplicate pairs are needed.
`--grid` explicitly creates/replaces `eyes/data/sample_grid.png` from
valid sampled training images. It does not open the picture automatically.
The entire `eyes/data/` directory (including the sample grid) is ignored by
Git. Do not commit datasets, grids, private paths or example face images.
No network, camera or provider access is used.

## Verify without a real dataset

```powershell
python -m unittest discover -s tests -p test_eyes_dataset.py -v
```

The tests generate tiny synthetic file fixtures. The actual OpenCV test
decodes non-face synthetic PNGs and writes a temporary grid; it is
skipped when OpenCV is not installed. The Eyes GitHub Actions workflow
installs the original pinned OpenCV/NumPy dependencies and requires the
actual import on Windows and Ubuntu. The real owner's FER2013 folder
must still be checked locally; synthetic tests do not prove the real
dataset is clean or that the trained model is accurate.
