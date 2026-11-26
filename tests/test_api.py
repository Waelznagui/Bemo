"""Check the relocated API against a disposable SQLite database."""
import pytest
from fastapi.testclient import TestClient
from robot_assistant.api import database, state_bridge, server


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'study.db')
    monkeypatch.setattr(server, 'UPLOAD_DIR', tmp_path / 'uploads')
    database.init_db()
    with TestClient(server.app) as client:
        yield client


def test_api_shares_the_package_state_bridge():
    assert server.state_bridge is state_bridge


def test_subject_create_and_list(client):
    response = client.post('/api/subjects', json={'name': 'Math', 'color': '#123456'})
    assert response.status_code == 201
    subjects = client.get('/api/subjects').json()
    assert any(s['name'] == 'Math' and s['color'] == '#123456' for s in subjects)


def test_schedule_create_list_and_update(client):
    response = client.post('/api/schedule', json={
        'title': 'Revision', 'subject_name': 'Math',
        'start_time': '2026-11-20T10:00:00', 'end_time': '2026-11-20T11:00:00',
    })
    assert response.status_code == 201
    event_id = response.json()['id']
    updated = client.put(f'/api/schedule/{event_id}', json={'title': 'Exam practice'})
    assert updated.status_code == 200
    events = client.get('/api/schedule', params={'week_start': '2026-11-16'}).json()
    assert any(event['id'] == event_id and event['title'] == 'Exam practice' for event in events)
