"""Integration tests for simulator timestamp seeking (fast-forward and rewind)."""

import os
from datetime import datetime

os.environ["APP_STATE"] = "TEST"


def _parse_timestamp(value):
    """Parse an ISO 8601 timestamp returned by the simulator."""
    # Python's fromisoformat accepts offsets and fractional seconds. Convert a
    # trailing Z to an explicit UTC offset for compatibility across versions.
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    return datetime.fromisoformat(value)


def _get_sim_config(api_client, base_url):
    """Fetch and validate the simulator configuration response."""
    response = api_client.get(f"{base_url}/sim/config")

    assert response.status_code == 200
    assert "application/json" in response.headers.get("Content-Type", "")

    data = response.json()
    assert isinstance(data, dict)
    assert "sim" in data
    assert isinstance(data["sim"], dict)

    sim = data["sim"]
    assert isinstance(sim.get("data"), str) and sim["data"]
    assert isinstance(sim.get("first_time"), str) and sim["first_time"]
    assert isinstance(sim.get("last_time"), str) and sim["last_time"]

    first_time = _parse_timestamp(sim["first_time"])
    last_time = _parse_timestamp(sim["last_time"])
    assert first_time < last_time, "Simulator data must contain an increasing time range."

    return data, first_time, last_time


def _timestamp_at_fraction(first_time, last_time, fraction):
    """Return a timestamp at a fraction of the available data time range."""
    requested = first_time + (last_time - first_time) * fraction
    return requested.isoformat().replace("+00:00", "Z")


def test_fast_forward(api_client, base_url):
    # The configured data bounds provide the actual time range available to seek.
    config_data, first_time, last_time = _get_sim_config(api_client, base_url)
    requested_time = _timestamp_at_fraction(first_time, last_time, 0.75)
    requested_datetime = _parse_timestamp(requested_time)

    # Fast-forward requests a timestamp later than the beginning of the data.
    assert first_time < requested_datetime < last_time

    response = api_client.put(
        f"{base_url}/sim/config",
        json={"sim": {"start_time": requested_time}},
    )

    # The simulator's PUT handler intentionally responds with an empty body.
    assert response.status_code == 200
    assert response.content == b""

    # Confirm the simulator still reports a valid data range after the seek.
    after_data, after_first, after_last = _get_sim_config(api_client, base_url)
    assert after_first == first_time
    assert after_last == last_time
    assert after_data["sim"]["data"] == config_data["sim"]["data"]


def test_rewind(api_client, base_url):
    config_data, first_time, last_time = _get_sim_config(api_client, base_url)
    requested_time = _timestamp_at_fraction(first_time, last_time, 0.25)
    requested_datetime = _parse_timestamp(requested_time)

    # Rewind requests a timestamp earlier than the end of the data.
    assert first_time < requested_datetime < last_time

    response = api_client.put(
        f"{base_url}/sim/config",
        json={"sim": {"start_time": requested_time}},
    )

    assert response.status_code == 200
    assert response.content == b""

    # Check the actual JSON returned by the simulator after the request.
    after_data, after_first, after_last = _get_sim_config(api_client, base_url)
    assert after_first == first_time
    assert after_last == last_time
    assert after_data["sim"]["data"] == config_data["sim"]["data"]


def test_invalid_seek_timestamp(api_client, base_url):
    response = api_client.put(
        f"{base_url}/sim/config",
        json={"sim": {"start_time": "not-a-valid-timestamp"}},
    )

    assert response.status_code == 400
    assert "Invalid start_time" in response.text


def test_non_string_seek_timestamp(api_client, base_url):
    response = api_client.put(
        f"{base_url}/sim/config",
        json={"sim": {"start_time": 12345}},
    )

    assert response.status_code == 400
    assert "start_time must be an ISO 8601 timestamp string or null" in response.text
