# Migration from local PFA

This is a new copy. The source directory was not modified. Python modules now live
under `src/robot_assistant`, and `dashbord` has been renamed to `dashboard`.
Imports were updated to the package namespace and runtime entry points moved into
`runtime/`. Shared file paths now resolve independently of the terminal directory.
No secrets, uploaded documents, enrolled faces, database, vector-store data, caches,
node_modules, dist bundles or original Git history were copied.

The two model binaries were copied locally and are ignored by Git. Dependencies
are divided into optional capability groups. The missing ChromaDB, edge-tts,
pygame, websockets and pyserial declarations were added. Existing pinned ML
constraints were retained. Historical documents and experimental scripts are kept
separately, with their limitations documented.

The standalone RAG app now uses package imports, a corrected log format and port
8001. The serial port and laptop Pi address are environment settings. Gemini keys
are no longer injected into the frontend configuration. No GitHub remote, Git
initialisation or application deployment was performed.

The planner package exported names from an older implementation. Its exports now
match the current `run_algorithm` and `build_stats` functions.

## Existing limitations retained

This migration does not redesign the application algorithms or validate hardware
and paid cloud services. The legacy voice module still includes old standalone
functions that call interfaces superseded by the orchestrator; use the supported
CLI runtime modes. Legacy llama.cpp tests are kept under experiments.

## File mapping

| Original path | New path |
| --- | --- |
| `api/__init__.py` | `src/robot_assistant/api/__init__.py` |
| `api/database.py` | `src/robot_assistant/api/database.py` |
| `api/serial_bridge.py` | `src/robot_assistant/api/serial_bridge.py` |
| `api/server.py` | `src/robot_assistant/api/server.py` |
| `api/state_bridge.py` | `src/robot_assistant/api/state_bridge.py` |
| `planner/__init__.py` | `src/robot_assistant/planner/__init__.py` |
| `planner/planner.py` | `src/robot_assistant/planner/planner.py` |
| `voice/__init__.py` | `src/robot_assistant/voice/__init__.py` |
| `voice/main.py` | `src/robot_assistant/voice/main.py` |
| `voice/action/__init__.py` | `src/robot_assistant/voice/action/__init__.py` |
| `voice/action/dispatcher.py` | `src/robot_assistant/voice/action/dispatcher.py` |
| `voice/entity/__init__.py` | `src/robot_assistant/voice/entity/__init__.py` |
| `voice/entity/entity_extractor.py` | `src/robot_assistant/voice/entity/entity_extractor.py` |
| `voice/intent/__init__.py` | `src/robot_assistant/voice/intent/__init__.py` |
| `voice/intent/intent_classifier.py` | `src/robot_assistant/voice/intent/intent_classifier.py` |
| `voice/intent/llm_classifier.py` | `src/robot_assistant/voice/intent/llm_classifier.py` |
| `voice/stt/__init__.py` | `src/robot_assistant/voice/stt/__init__.py` |
| `voice/stt/vosk_stt.py` | `src/robot_assistant/voice/stt/vosk_stt.py` |
| `voice/tts/engine.py` | `src/robot_assistant/voice/tts/engine.py` |
| `vision/camera_capture.py` | `src/robot_assistant/vision/camera_capture.py` |
| `vision/face_detector.py` | `src/robot_assistant/vision/face_detector.py` |
| `vision/face_recognizer.py` | `src/robot_assistant/vision/face_recognizer.py` |
| `vision/fatigue_detector.py` | `src/robot_assistant/vision/fatigue_detector.py` |
| `vision/distraction_detector.py` | `src/robot_assistant/vision/distraction_detector.py` |
| `vision/event_emitter.py` | `src/robot_assistant/vision/event_emitter.py` |
| `vision/vision_state_manager.py` | `src/robot_assistant/vision/vision_state_manager.py` |
| `vision/vision_loop.py` | `src/robot_assistant/vision/vision_loop.py` |
| `vision/add_to_db.py` | `src/robot_assistant/vision/add_to_db.py` |
| `rag/config.py` | `src/robot_assistant/rag/config.py` |
| `rag/utils.py` | `src/robot_assistant/rag/utils.py` |
| `rag/rag.py` | `src/robot_assistant/rag/rag.py` |
| `rag/main.py` | `src/robot_assistant/rag/main.py` |
| `rag/routes/__init__.py` | `src/robot_assistant/rag/routes/__init__.py` |
| `rag/routes/upload.py` | `src/robot_assistant/rag/routes/upload.py` |
| `session_manager.py` | `src/robot_assistant/session_manager.py` |
| `main.py` | `src/robot_assistant/runtime/robot.py` |
| `laptop_main.py` | `src/robot_assistant/runtime/laptop.py` |
| `pi_main.py` | `src/robot_assistant/runtime/pi.py` |
| `dashbord/index.html` | `dashboard/index.html` |
| `dashbord/LICENSE` | `dashboard/LICENSE` |
| `dashbord/package-lock.json` | `dashboard/package-lock.json` |
| `dashbord/package.json` | `dashboard/package.json` |
| `dashbord/src/App.tsx` | `dashboard/src/App.tsx` |
| `dashbord/src/components/layout/Shell.tsx` | `dashboard/src/components/layout/Shell.tsx` |
| `dashbord/src/hooks/useLiveState.ts` | `dashboard/src/hooks/useLiveState.ts` |
| `dashbord/src/index.css` | `dashboard/src/index.css` |
| `dashbord/src/lib/utils.ts` | `dashboard/src/lib/utils.ts` |
| `dashbord/src/main.tsx` | `dashboard/src/main.tsx` |
| `dashbord/src/pages/Dashboard.tsx` | `dashboard/src/pages/Dashboard.tsx` |
| `dashbord/src/pages/FileManager.tsx` | `dashboard/src/pages/FileManager.tsx` |
| `dashbord/src/pages/Planner.tsx` | `dashboard/src/pages/Planner.tsx` |
| `dashbord/src/pages/PlannerPage.tsx` | `dashboard/src/pages/PlannerPage.tsx` |
| `dashbord/src/pages/RAGPage.tsx` | `dashboard/src/pages/RAGPage.tsx` |
| `dashbord/src/pages/SchedulePage.tsx` | `dashboard/src/pages/SchedulePage.tsx` |
| `dashbord/src/pages/StatsPage.tsx` | `dashboard/src/pages/StatsPage.tsx` |
| `dashbord/src/services/api.ts` | `dashboard/src/services/api.ts` |
| `dashbord/src/types.ts` | `dashboard/src/types.ts` |
| `dashbord/tsconfig.json` | `dashboard/tsconfig.json` |
| `dashbord/vite.config.ts` | `dashboard/vite.config.ts` |
| `PROJECT_OVERVIEW.md` | `docs/reference/project-overview.md` |
| `technical_report.md` | `docs/reference/technical-report.md` |
| `implementation_plan.md` | `docs/history/implementation-plan.md` |
| `walkthrough.md` | `docs/history/walkthrough.md` |
| `vision/VISION_ARCHITECTURE.md` | `docs/reference/vision-architecture.md` |
| `vision/README.md` | `docs/reference/vision-original.md` |
| `rag/README.md` | `docs/reference/rag-original.md` |
| `voice/README.md` | `docs/history/voice-original.md` |
| `voice/spec_v2.md` | `docs/history/voice-spec-v2.md` |
| `voice/specs_v1.md` | `docs/history/voice-spec-v1.md` |
| `voice/patch_v2.md` | `docs/history/voice-patch-v2.md` |
| `voice/LICENSE` | `licenses/voice-MIT.txt` |
| `vision/face_recognition.py` | `experiments/vision/face_recognition.py` |
| `vision/fatigue_detection.py` | `experiments/vision/fatigue_detection.py` |
| `vision/debug_deepface.py` | `experiments/vision/debug_deepface.py` |
| `vision/test.py` | `experiments/vision/test.py` |
| `vision/testin.py` | `experiments/vision/testin.py` |
| `vision/test_deepface_crash.py` | `experiments/vision/test_deepface_crash.py` |
| `rag/tmp_rag.py` | `experiments/rag/tmp_rag.py` |
| `rag/test.py` | `experiments/rag/test.py` |
| `rag/test_rag.py` | `experiments/rag/test_rag.py` |
| `rag/evaluate.py` | `experiments/rag/evaluate.py` |
| `voice/test_llm_classifier.py` | `experiments/voice/test_llm_classifier.py` |
| `test_imports.py` | `experiments/smoke/test_imports.py` |
| `test_planner.py` | `experiments/smoke/test_planner.py` |
| `blaze_face_short_range.tflite` | `models/blaze_face_short_range.tflite` |
| `face_landmarker.task` | `models/face_landmarker.task` |
