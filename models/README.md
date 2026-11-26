# Local model assets

For this local copy, the existing `blaze_face_short_range.tflite` and
`face_landmarker.task` binaries were copied here. Git ignores these binaries.
For a fresh checkout, obtain these assets through the MediaPipe model documentation
and place them here using the same filenames.

Place a Vosk model's contents in `vosk/`, or set `VOSK_MODEL_PATH` to an absolute
model path. Runtime libraries may download further inference models on first use.
