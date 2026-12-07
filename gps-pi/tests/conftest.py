import os, sys, shutil, signal
import pytest
import requests
from pathlib import Path

# TEST CONFIGURATION

# Use the below line (uncommented) at the top of each testing script to allow test requests to be made
#   while test runner is active:
# os.environ['APP_STATE'] = 'TEST'
#
# Ideally, destructive operations will not occur when that variable is set, 
#       however this requires the checks to actually be made at each module

# allow test files to use util (util.get_path(file), etc)
_d = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) # assumes this file is in gps-pi/tests
if _d not in sys.path:
    sys.path.insert(0, _d)
del _d

@pytest.fixture(scope="session")
def base_url():
    return "http://localhost:3001"

@pytest.fixture(scope="session")
def api_client():
    if os.environ.get('APP_STATE', "") != 'TEST':
        raise Exception("APP_STATE environment variable not set to TEST. \
                Make sure your test file sets it at the beginning of the script.")
    session = requests.Session()
    session.headers.update({
        "Accept": "application/json",
        "Content-Type": "application/json"
    })

    yield session
    session.close()

@pytest.fixture
def protect_file(tmp_path):
    protected = []

    def _protect(file_path):
        file_path = Path(file_path)
        backup = tmp_path / file_path.name

        existed = file_path.exists()

        if existed:
            shutil.copy2(file_path, backup)

        protected.append((file_path, backup, existed))
        return file_path

    yield _protect

    for original, backup, existed in reversed(protected):
        if existed:
            shutil.copy2(backup, original)
        elif original.exists():
            original.unlink()

# intercepts SIGTERM signal and calls SIGINT handler so finalizers are run
# added for protect_file() so that files are always put back on program exit (not SIGKILL)
# https://github.com/pytest-dev/pytest/issues/5243#issuecomment-491522595
@pytest.fixture(scope='session', autouse=True)
def term_handler():
    orig = signal.signal(signal.SIGTERM, signal.getsignal(signal.SIGINT))
    yield
    signal.signal(signal.SIGTERM, orig)