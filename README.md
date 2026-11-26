# Robot Assistant

Study robot with voice commands, vision monitoring, document questions, a study planner,
and a React dashboard. Reorganised from the local PFA project.

## Layout

```text
src/robot_assistant/   Python application package
  runtime/            Full robot, laptop, and Pi launchers
  api/                FastAPI, live state, SQLite, serial bridge
  voice/              Speech recognition, intent classification, speech synthesis
  vision/             Camera, recognition, fatigue and distraction detection
  rag/                PDF ingestion, retrieval, generation, standalone API
  planner/            Deterministic study scheduling
  session_manager.py  Pomodoro session state
dashboard/            React + TypeScript + Vite application
tests/                Automated checks that require no hardware or cloud calls
experiments/          Legacy demos, diagnostics and evaluation scripts
docs/                Setup, architecture, migration notes and historical references
models/              Local vision and Vosk models (ignored by Git)
data/                Runtime database, uploads, face images and vector store (ignored)
licenses/            Original component license notices
```

## Quick start

From this folder in PowerShell, using Python 3.10–3.12:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[api,dev]"
Copy-Item .env.example .env
robot-assistant api
```

In a second terminal:

```powershell
cd dashboard
npm ci
npm run dev
```

Open http://localhost:3000. The dashboard proxies `/api` and `/ws` to port 8000.
API mode provides database routes; voice, vision and session actions require a running
orchestrator. Configure keys and model files before using full robot/laptop mode.

```powershell
python -m pip install -e ".[api,voice,rag,vision,dev]"
robot-assistant robot
# Alternative laptop orchestrator (Pi microphone + laptop camera and speakers):
robot-assistant laptop
# On the Raspberry Pi, install only .[pi] and run:
robot-assistant pi
```

`robot-assistant rag` starts the standalone RAG service on port 8001.
`python -m robot_assistant <mode>` is equivalent to the console command.

## Verification

```powershell
python -m pytest
cd dashboard
npm run lint
npm run build
```

See [setup](docs/setup.md), [architecture](docs/architecture.md), and
[migration notes](docs/migration.md). The original PFA files remain unchanged.
No GitHub remote or nested Git repository has been created.
