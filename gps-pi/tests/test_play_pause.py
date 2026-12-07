import os
import pytest

# Use the below line (uncommented) at the top of each testing script to allow test requests to be made
#   while test runner is active:
os.environ['APP_STATE'] = 'TEST'

# change port number if needed
@pytest.fixture(scope="session")
def base_url():
    return "http://localhost:8084"

def reset_playback_state(api_client, base_url):
    """Ensure the simulator is left in a playing state after each test."""
    yield
    api_client.post(f"{base_url}/playback/play")


def test_pause_playback(api_client, base_url):
    """POST /playback/pause should return 200 OK."""
    response = api_client.post(f"{base_url}/playback/pause")
    assert response.status_code == 200


def test_play_playback(api_client, base_url):
    """POST /playback/play should return 200 OK."""
    response = api_client.post(f"{base_url}/playback/play")
    assert response.status_code == 200


def test_pause_then_play_toggle(api_client, base_url):
    """Toggling pause and play repeatedly should succeed without error."""
    for endpoint in ("/playback/pause", "/playback/play", "/playback/pause", "/playback/play"):
        response = api_client.post(f"{base_url}{endpoint}")
        assert response.status_code == 200


def test_idempotent_pause_and_play(api_client, base_url):
    """Calling pause twice or play twice in a row should remain 200 OK."""
    assert api_client.post(f"{base_url}/playback/pause").status_code == 200
    assert api_client.post(f"{base_url}/playback/pause").status_code == 200
    assert api_client.post(f"{base_url}/playback/play").status_code == 200
    assert api_client.post(f"{base_url}/playback/play").status_code == 200


def test_invalid_playback_command(api_client, base_url):
    """Unknown /playback/ routes should return 404 Not Found."""
    response = api_client.post(f"{base_url}/playback/not_a_command")
    assert response.status_code == 404