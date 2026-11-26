"""Exercise retained algorithms and package relocation without hardware."""
from unittest.mock import patch

from robot_assistant.session_manager import SessionManager
from robot_assistant.planner.planner import run_algorithm
from robot_assistant.voice.intent.llm_classifier import LLMIntentClassifier


def test_session_pause_resume_and_completion():
    with patch('robot_assistant.session_manager.time.time', return_value=1000) as clock:
        session = SessionManager()
        session.start_pomodoro(1, subject='Math', break_min=1)
        clock.return_value = 1020
        session.pause()
        assert session.get_stats()['total_study_seconds'] == 20
        clock.return_value = 1050
        assert session.get_stats()['total_study_seconds'] == 20
        session.resume()
        clock.return_value = 1060
        session.update_tick()
        assert session.get_stats()['total_study_seconds'] == 30


def test_planner_preserves_daily_budget_and_exam_cutoff():
    scored, schedule = run_algorithm(
        '2026-11-20', '2026-11-22', 6,
        [
            {'name': 'Math', 'volume': 10, 'td': 4, 'niveau': 5, 'exam_date': '2026-11-20'},
            {'name': 'Physics', 'volume': 8, 'td': 2, 'niveau': 4, 'exam_date': None},
        ],
    )
    assert len(scored) == 2
    assert not any(s['subject'] == 'Math' and s['date'] > '2026-11-20' for s in schedule)
    for day in ['2026-11-20', '2026-11-21', '2026-11-22']:
        assert abs(sum(s['hours'] for s in schedule if s['date'] == day) - 6) < 0.02


def test_classifier_maps_parameters_without_network():
    with patch('robot_assistant.voice.intent.llm_classifier.requests.post') as post:
        post.return_value.json.return_value = {
            'choices': [{'message': {'content': '{"intent":"NAVIGATE","confidence":0.95,"parameters":{"distance":3}}'}}]
        }
        result = LLMIntentClassifier().classify('move forward 3 meters')
    assert result.intent == 'NAVIGATE'
    assert result.parameters == {'distance': 3}


def test_classifier_network_failure_returns_unknown():
    import requests
    with patch('robot_assistant.voice.intent.llm_classifier.requests.post', side_effect=requests.ConnectionError('offline')):
        result = LLMIntentClassifier().classify('start session')
    assert result.intent == 'UNKNOWN'
    assert result.confidence == 0


def test_cli_help_does_not_import_hardware():
    import os
    from pathlib import Path
    import subprocess
    import sys

    source = str(Path(__file__).resolve().parents[1] / 'src')
    result = subprocess.run(
        [sys.executable, '-m', 'robot_assistant', '--help'],
        env={**os.environ, 'PYTHONPATH': source},
        capture_output=True, text=True,
    )
    assert result.returncode == 0
    assert '{robot,laptop,pi,api,rag}' in result.stdout


def test_paths_do_not_depend_on_current_directory(tmp_path, monkeypatch):
    import importlib
    from robot_assistant import paths

    monkeypatch.chdir(tmp_path)
    paths = importlib.reload(paths)
    assert paths.DB_PATH == paths.PROJECT_ROOT / 'data' / 'study.db'
    assert paths.MODELS_DIR.is_absolute()
    assert paths.PROJECT_ROOT != tmp_path
