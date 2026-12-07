import configparser
import io, os
import json
import time
import urllib
import util
import pytest

os.environ['APP_STATE'] = 'TEST'
cwd = os.getcwd()
cfg = configparser.ConfigParser()
cfg.read("config.test.cfg")

datafile = os.path.join(cwd, cfg.get("FILE_UPLOAD", "datafile").strip())
to_protect = [cfg.get("FILE_UPLOAD", "to_protect").strip()]

# TODO: tests for current behavior, but not good to have a hardcoded default name
def test_get_file_name(api_client, base_url):
    response = api_client.get(f"{base_url}/playback/file")

    assert response.status_code == 200
    data = response.json()
    assert "filename" in data
    assert data.get("filename", "") == "sim_data.json"

def test_post_file_upload_file(api_client, base_url, protect_file):
    assert os.path.exists(datafile) and "Needs the absolute path of a .json file to upload to the simulator."
    
    for f in to_protect:
        protect_file(f)

    FNAME = "test_post_upload_file.json"
    headers = {
        "Content-Type": "application/octet-stream",
        "X-Filename": urllib.parse.quote(FNAME)
    }
    with open(datafile, "rb") as f:
        response = api_client.post(url=f"{base_url}/playback/file", data=f, headers=headers)
    
    assert response.status_code in [200, 201]
    # test that file name matches
    response = api_client.get(f"{base_url}/playback/file")

    assert response.status_code == 200
    data = response.json()
    assert data.get("filename", "") == FNAME

def test_post_missing_filename(api_client, base_url, protect_file):
    assert os.path.exists(datafile) and "Needs the absolute path of a .json file to upload to the simulator."
    
    for f in to_protect:
        protect_file(f)

    headers = {
        "Content-Type": "application/octet-stream"
    }
    with open(datafile, "rb") as f:
        response = api_client.post(url=f"{base_url}/playback/file", data=f, headers=headers)
  
    # TODO: fail on missing filename
    assert response.status_code in [200, 201]
    # test that file name matches
    response = api_client.get(f"{base_url}/playback/file")

    assert response.status_code == 200
    data = response.json()
    assert data.get("filename", "") == "No Filename"

def test_post_invalid_json(api_client, base_url, protect_file):
    datafile = io.BytesIO(os.urandom(1024).hex().encode('utf-8')) # 1024 random bytes

    for f in to_protect:
        protect_file(f)

    FNAME = "test_post_invalid_json.json"
    headers = {
        "Content-Type": "application/octet-stream",
        "X-Filename": urllib.parse.quote(FNAME)
    }
    response = api_client.post(url=f"{base_url}/playback/file", data=datafile, headers=headers)
    
    try:
        assert response.status_code in [400]
    except AssertionError:
        print(f"{response.text=}")
    assert response.reason == "Invalid JSONL contents"

def test_post_empty_file(api_client, base_url, protect_file):    
    datafile = io.StringIO()    # empty text file
    
    for f in to_protect:
        protect_file(f)

    FNAME = "test_post_empty_file.json"
    headers = {
        "Content-Type": "application/octet-stream",
        "X-Filename": urllib.parse.quote(FNAME)
    }
    response = api_client.post(url=f"{base_url}/playback/file", data=datafile, headers=headers)
    
    assert response.status_code in [400]
    assert response.reason == "Invalid content length"

# def test_delete_stored_file(api_client, base_url):
#     #response = api_client.delete(f"{base_url}/file")

#     #assert response.status_code == 200
#     # TODO: verify data file no longer exists?
#     # what should be the state of the simulator with no data file?
#     # would require front-end to display "no file loaded" or something
#     pass