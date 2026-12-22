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

## Part 2.3 · shared local ONNX expression classifier

The original trained `models/emotion_model.onnx` (not replaced or retrained)
and `models/labels.json` are the shared classifier. `emotion.py` loads it
lazily, validates the Step 2 metadata contract, and uses OpenCV DNN on CPU.
There is no cloud API, camera permission request or dataset requirement
for the classifier itself. The original `crop_face()` and
`predict_emotion()` interfaces are preserved; the webcam diagnostic and
existing Python mood engine check the model with a synthetic input before
opening a camera. Native Echo's separate MediaPipe wake sampling remains
unchanged; the live native integration is a later step.

Pipeline: clipped BGR face crop → 48×48 uint8 grayscale → float32
1×1×48×48, normalization from the original training notebook
`(pixel/255 - 0.5)/0.5` → seven finite logits → stable softmax. Invalid input,
missing/corrupt model, malformed logits and failed inference report explicit
errors. The original 0.40 threshold remains: `label` is `unsure` below it,
while `top`, `confidence` and `probs` retain the existing API. These scores
are neither calibrated confidence in a person's feelings nor identity,
health or psychological predictions.

From the repository root, in the existing Python venv:

```powershell
# Verify the actual bundled model with three synthetic non-face images:
python eyes/test_model.py --self-test

# Default developer evaluation: full dataset audit, then up to 40 test images/class:
python eyes/test_model.py
python eyes/test_model.py --sample-per-class 80
python eyes/test_model.py --full
python eyes/test_model.py --root "C:/path/to/fer2013" --json
```

Evaluation requires a full passing Step 2 audit before computing metrics;
do not edit the dataset while the audit/evaluation is running. A failed
audit outputs no accuracy numbers. Sampled evaluation explicitly reports
its limited scope. The CLI reports the seven-class confusion matrix,
per-class agreement, top-1 and macro-class accuracy, threshold acceptance
rate, unsure count, and accuracy among accepted predictions (null when
none accepted). Top-1 includes unsure guesses for comparison with the
original evaluator. These measurements compare predictions with dataset
labels and do not validate the inference of actual human feelings.
A model smoke pass only confirms valid execution, not accuracy. No
retraining, images, raw predictions, remote data, or reports are saved.
Exit codes: 0 completed, 1 audit failed, 2 unavailable or invalid input.

CI requires actual forward passes through the bundled ONNX model on
Windows and Ubuntu, in addition to deterministic fake-Net tests for
normalization, shape, threshold, concurrency, invalid inputs, and audit
gating. Real dataset accuracy and physical webcam testing still need the
owner's device/data.

## Part 2.4 · Native live expression

Only use the Live expression control in full native Echo. The standalone
live_mood.py developer window is still available separately. Close other
camera apps first. The expected checkout includes eyes/live_expression.py,
the cascade supplied by OpenCV, and the original model and labels.

Each consent creates a fresh worker pipe. The worker imports the detector
and runs ensure_ready() before writing ready. Only a still-visible, focused
native diagnostic may authorize acquisition with one G byte. The worker
uses open_camera and detect_faces from face_detect.py. For exactly one face
it calls emotion.crop_face and the shared classifier, preserving the original
48×48 normalization and 0.40 unsure cutoff. To avoid selecting a bystander,
multiple boxes suppress classification. No identity matching is performed.

Output is bounded to 120 estimates at most four per second, with fixed
labels or no-face, multiple, unsure and unavailable. Frames, crops and scores
stay transient in Python. No label enters chat, mood settings, account data
or the provider. The host rejects malformed output and stops on preflight
timeout (10 s), output stalls (4 s), or window deadline (30 s including startup).
Pipe closure signals cancellation. The camera is released in finally, with
watchdog termination for a blocked driver. A new session needs fresh consent.
The existing Eyes CI workflow runs test_eyes_live.py with real OpenCV and
the original ONNX model on synthetic inputs without opening a camera.

## 2.5 · Local mood adapter

The dedicated --smooth worker reuses MoodEngine settings and decision logic
without starting its camera thread. Only the Step 4 worker owns capture.
At the defaults it samples at most twice per second and averages the last
six seconds of grouped probabilities. At least four samples, a unique
leader at 0.5 or higher and a four-second hold are required. Happy and
surprise map to Playful, neutral to Chill, the other four labels to Caring.
Missing or multiple faces, unusable crops, unsure results or gaps over
three intervals reset the evidence. Weak or tied averages break the hold.
This intentionally tightens the original terminal behavior. Each new
worker starts empty and exits after the first stable cue or the existing
deadline. No scores leave Python. Native settings require the original
group mappings, 1–4 Hz, 1–12 second windows and holds, 2–48 samples and
a threshold of 0.5–1. Invalid limits fail before camera acquisition.
