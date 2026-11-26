# Setup and runtime modes

Use an editable Python install from the repository root (`pip install -e ...`).
Base installs include requests and python-dotenv; choose extras by capability:

| Extra | Purpose |
| --- | --- |
| api | Dashboard backend, SQLite, serial bridge and Groq client |
| voice | Microphone/STT, network audio and speech playback |
| rag | PDF, embedding, vector search and cloud response providers |
| vision | OpenCV, MediaPipe, DeepFace, TensorFlow and distraction inference |
| pi | Lightweight Pi microphone streaming service |
| dev | pytest and HTTP client for API checks |

The original TensorFlow/OpenCV/NumPy constraints are retained; a full dependency
installation has not been validated on every platform. Install Pi dependencies on the
Pi itself rather than copying a Windows environment.

## Configuration

Copy `.env.example` to `.env` at the repository root. Provide the Hugging Face,
Groq, Gemini and Roboflow (`api_key`) keys for the capabilities you use. Keys stay
on the Python backend; the dashboard does not need provider keys.

Set `PI_IP` for laptop mode and `SERIAL_PORT` for the ESP serial bridge.
The original laptop runtime explicitly selects the local webcam and speaks on the
laptop. Pi mode serves raw microphone audio at `/ws/audio` on port 5000.

## Models and runtime data

The two existing MediaPipe model binaries were copied into `models/` for local use.
They are excluded from Git. Put a Vosk model's contents (`am/`, `conf/`, `graph/`)
in `models/vosk/`, or set `VOSK_MODEL_PATH` to its absolute directory.
Machine learning libraries may download additional models on first use.

The new project begins with an empty database and vector store. Its default SQLite
database is `data/study.db`; document uploads, Chroma collections and enrolled faces
live in `data/uploads`, `data/chroma` and `data/faces` respectively.
`ROBOT_ASSISTANT_HOME` can override the project root before starting the process.
Never point it at the original PFA folder unless you intend to reuse its data.

## Running

Run `robot-assistant --help` for modes. `api` starts only the dashboard backend on
8000. `robot` and `laptop` start their own API alongside their orchestration loops;
run just one of these modes at a time. `rag` is a separate optional service on 8001.

From `dashboard/`, use `npm ci`, `npm run dev`, `npm run lint` and `npm run build`.
The development proxy connects the dashboard on 3000 to the backend on 8000.
For deployment, configure a reverse proxy for `/api` and `/ws`; Vite preview alone
does not provide the backend proxy. Deployment and authentication are outside this
folder reorganisation.
