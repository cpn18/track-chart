#!/usr/bin/env -S python3 -u
"""
Simulator module.

This file is responsible for handling requests to the simulator along with the general logic of
actually running the simulator.
"""

from datetime import datetime, timedelta
from http.server import (
    BaseHTTPRequestHandler,
    HTTPServer
)
import math
from pathlib import Path
from socketserver import ThreadingMixIn
from typing import Any
from threading import Lock
from urllib.parse import (
    ParseResult,
    parse_qs,
    urlparse,
    unquote
)

import argparse
import http.client
import json
import logging
import os, sys
import re
import socket
import threading
import time
import util

logger = logging.getLogger(__name__)
CONFIG = {}
SIM_START: datetime | None = None
SIM_SEEK_GENERATION = 0
SIM_SEEK_EVENT = threading.Event()
SIM_RESTART_EVENT = threading.Event()
SIM_FILE_UPLOAD_EVENT = threading.Event()
SIM_PLAY_EVENT = threading.Event()
SIM_PLAY_EVENT.set()
lock = Lock()

def send_udp(sock, ip_addr, port, obj):
    """ Send Packet """

    # temp fix to weird data limit, original code is comment at bottom of function
    data = json.dumps(obj).encode()

    if len(data) > 65507:
        logging.warning("Skipping oversized %s packet: %d bytes",\
                obj.get('class', 'unknown'), len(data))
        return

    sock.sendto(data, (ip_addr, port))

    """sock.sendto(json.dumps(obj).encode(), (ip_addr, port))"""

# TODO: UNH 2027 Capstone
#
# Need to add handlers for new API endpoints

def get_time_bounds(path: str) -> tuple[str | None, str | None]:
    """ Return the 'time' field of the first and last packets in the data file. The pointer is 
    jumped to the end of the file and then rewinded 4KB to leave room for at least the last packet
    comfortably. to gather the very last packets data.

    Args:
        path: the path of the simulation file.
    """
    try:
        # Open as binary file to seek byte positions.
        with open(path, 'rb') as f:
            first = json.loads(f.readline())
            # Move to 4kb before the end of the file.
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 4096))
            lines = [line for line in f.read().splitlines() if line.strip()]
            # Retrieve the last packet
            last = json.loads(lines[-1])
        return first['time'], last['time']
    except (OSError, ValueError, KeyError, IndexError):
        return None, None

def validate_jsonl(contents: str) -> bool:
    try:
        lines = contents.splitlines()

        if not lines:
            return False

        for line in lines:
            if not line.strip():
                continue

            json.loads(line)

        return True

    except json.JSONDecodeError:
        return False

def handle_get(self, _groups, _qsdict) -> None:
    """ JSON-ify the Simulation configuration and send it in a response.
    Includes `first_time` and `last_time` (the data file's time range) for the seek slider.

    Args:
        _groups: Unused in this function.
        _qsdict: Unused in this function.
    """
    with lock:
        sim = dict(CONFIG['sim'])
    sim['first_time'], sim['last_time'] = get_time_bounds(sim['data'])
    output: bytes = json.dumps({"sim": sim}).encode()
    self.send_response(http.client.OK)
    self.send_header("Content-Type", "application/json")
    self.send_header("Content-Length", str(len(output)))
    self.end_headers()
    self.wfile.write(output)

def handle_put(self, _groups, _qsdict) -> None:
    """ Update Simulation configuration and accept timestamp to move simulator to.

    Args:
        _groups: Unused in this function.
        _qsdict: Unused in this function.
    """
    global SIM_START, SIM_SEEK_GENERATION

    data: Any = json.loads(self.rfile.read(int(self.headers['content-length'])))
    if not isinstance(data, dict) or not isinstance(data.get('sim'), dict):
        self.send_error(http.client.BAD_REQUEST, "Expected a JSON object with a 'sim' object.")
        return

    sim_settings = data['sim']
    with lock:
        start_time = SIM_START
    if 'start_time' in sim_settings:
        requested_start = sim_settings['start_time']
        if requested_start is None:
            start_time = None
        elif isinstance(requested_start, str):
            try:
                start_time = util.parse_time(requested_start)
            except ValueError:
                self.send_error(
                    http.client.BAD_REQUEST,
                    "Invalid start_time; expected an ISO 8601 timestamp.",
                )
                return
        else:
            self.send_error(
                http.client.BAD_REQUEST,
                "start_time must be an ISO 8601 timestamp string or null.",
            )
            return

    config_settings = {
        key: value for key, value in sim_settings.items() if key != 'start_time'
    }
    with lock:
        CONFIG['sim'].update(config_settings)
        if 'start_time' in sim_settings:
            SIM_START = start_time
            SIM_SEEK_GENERATION += 1
            SIM_SEEK_EVENT.set()

    self.send_response(http.client.OK)
    self.send_header("Content-Length", "0")
    self.end_headers()

def handle_post_playback(self, _groups, _qsdict):
    """ TODO: Update simulator with given data file to playback.
 
    Args:
        _groups: Unused in this function.
        _qsdict: Unused in this function.
    """
    parsedurl = urlparse(self.path)
    path = parsedurl.path.removeprefix("/playback/")
    match path:
        case "play":
            print("received command /playback/play")
            SIM_PLAY_EVENT.set()
        case "pause":
            print("received command /playback/pause")
            SIM_PLAY_EVENT.clear()
        case "stop":
            print("received command /playback/stop")
        case "speed":
            content_length = int(self.headers.get("Content-Length", 0))
            try:
                data: Any | dict = json.loads(self.rfile.read(content_length)) if content_length else {}
                assert isinstance(data, dict), "expected data to be dictionary, invalid JSON read."
                playback_speed = data.get("speed")
                if (isinstance(playback_speed, bool) or
                    not isinstance(playback_speed, (int, float)) or
                    playback_speed <= 0):
                    raise ValueError
            except (json.JSONDecodeError, AttributeError, ValueError):
                self.send_error(http.client.BAD_REQUEST, "Expected a positive numeric speed value.")
                return
            with lock:
                CONFIG["sim"]["playback_speed"] = float(playback_speed)
            logging.info(f"received command /playback/speed: {playback_speed}x")
        case "seek":
            print("received command /playback/seek")
        case "restart":
            print('received command /playback/restart')
            SIM_RESTART_EVENT.set()
        case "file":
            print("received command /playback/file")
            handle_upload(self, _groups, _qsdict)
            return
        case _:
            self.send_error(http.client.NOT_FOUND, f"Not found: {self.path}")
            return
    self.send_response(http.client.OK)
    self.send_header("Content-Length", "0")     # important to change if any of these endpoints send content!
    self.end_headers()

def handle_delete(self, _groups, _qsdict) -> None:
    """ TODO: Delete the target data file.
 
    Args:
        _groups: Unused in this function.
        _qsdict: Unused in this function.
    """
    # likely use case: DELETE existing json data file (i.e. "delete/forget this file")
    self.send_error(http.client.NOT_IMPLEMENTED, "Feature pending integration.") #TODO

def handle_upload(self, _groups, _qsdict):
    # TODO: this endpoint currently overwrites the sim's data file with whatever is sent here...
    # TODO: since the file name remains the same, filename meta is stored in CONFIG variable
    #       so it does not save on sim module restart

    meta_filename = unquote(self.headers.get("X-Filename", "No Filename"))
    filepath = CONFIG['sim']['data']    # runtime makes this an absolute path
    try:
        content_length = int(self.headers["Content-Length"])
    except ValueError:
        self.send_error(400, "Invalid content length")
        return

    MAX_FILE_UPLOAD_SIZE = 512 * 1024 * 1024    # 512 MB
    if content_length > MAX_FILE_UPLOAD_SIZE:
        self.send_error(http.client.REQUEST_ENTITY_TOO_LARGE,\
            f"File too big! Configured max file size: {MAX_FILE_UPLOAD_SIZE}, \
                sent file size: {content_length}")
        return
    if content_length <= 0:
        self.send_error(400, f"Invalid content length")
        return
    
    temp_filepath = filepath + ".uploading"

    try:
        with open(temp_filepath, "wb") as file:
            remaining = content_length

            while remaining > 0:
                # read 64kB chunk
                chunk = self.rfile.read(min(65536, remaining))
                if not chunk:
                    raise ConnectionError("Incomplete Upload")
                
                file.write(chunk)
                remaining -= len(chunk)

        with open(temp_filepath, "r") as file:
            content = file.read()
            if not validate_jsonl(content):
                self.send_error(400, "Invalid JSONL contents")
                return

        SIM_RESTART_EVENT.set()                     # prevent further lines from being read
        SIM_FILE_UPLOAD_EVENT.set()
        with lock:
            try:
                os.replace(temp_filepath, filepath)
                CONFIG['sim']['filename'] = meta_filename
            except Exception as err:
                logger.error("OS failed to replace data file with temporary file.")
                self.send_error(http.client.INTERNAL_SERVER_ERROR)
                return
        logger.info(f"Saved file as {os.path.basename(filepath)}")

        # simulator will unset SIM_RESTART_EVENT when it is ready to restart
        if not SIM_RESTART_EVENT.is_set():
            SIM_RESTART_EVENT.set()                 # quick patch fix for if sim starts before file read
        
        
        response = json.dumps({
                "success": True,
                "filename": os.path.basename(filepath)
            }).encode("utf-8")
        self.send_response(http.client.CREATED)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    except (json.JSONDecodeError, KeyError, TypeError):
        self.send_error(400, "Invalid upload data")

def handle_get_playback(self, _groups, _qsdict):
    """ TODO: Get information from playback simulator.
 
    Args:
        _groups: Unused in this function.
        _qsdict: Unused in this function.
    """
    parsedurl = urlparse(self.path)
    path = parsedurl.path.removeprefix("/playback/")
    match path:
        case "file":
            with lock:
                filename = CONFIG['sim'].get("filename", "None")
            response = json.dumps({
                "filename": filename
            }).encode('utf-8')
            self.send_response(http.client.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)


PLAYBACK_CONTROLS = {"POST" : ["play","pause","stop","speed","seek","restart","file"]}

# Matches route to CRUD operation using the registry pattern.
MATCHES: list[dict[str, Any]] = [
    {
        "pattern": re.compile(r"GET /sim/config$"),
        "handler": handle_get,
    },
    {
        "pattern": re.compile(r"PUT /sim/config$"),
        "handler": handle_put,
    },
    {
        "pattern": re.compile(r"GET /playback/.*$"),
        "handler": handle_get_playback
    },
    {
        # playback controls
        "pattern": re.compile(r"POST /playback/.*$"),
        "handler": handle_post_playback,
    },
    {
        # TODO: may update pattern to better fit usecase
        "pattern": re.compile(r"DELETE /sim/config$"),
        "handler": handle_delete
    }
]

class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    """ Threaded HTTP Server """

class MyHandler(BaseHTTPRequestHandler):
    """ Web Request Handler 
 
    Receives requests on a port given on initialization to delegate tasks to functions based on the 
    given pattern of the request.
    """

    def handle_web_request(self) -> None:
        """Respond to a request if the route is recognized."""
        url: ParseResult = urlparse(self.path)
        qsdict: dict[str, list[str]] = parse_qs(url.query)

        for match in MATCHES:
            groups = match['pattern'].match(self.command + " " + url.path)
            if groups is not None:
                if 'accept' in match and match['accept'] != self.headers['Accept']:
                    continue
                try:
                    match['handler'](self, groups, qsdict)
                except BrokenPipeError:
                    pass
                return

        self.send_error(http.client.NOT_FOUND, self.path)

    def do_GET(self) -> None:
        """ Handles request generically. """
        self.handle_web_request()

    def do_PUT(self) -> None:
        """ Handles request generically. """
        self.handle_web_request()

    def do_POST(self) -> None:
        """ Handles request generically. """
        self.handle_web_request()

    def do_DELETE(self) -> None:
        """ Handles request generically. """
        self.handle_web_request()

class Simulator:
    """ Simulator class.

    Handles file management for simulation input and output data, along with sending simulated data
    to the analyzer to be further processed.

    Attributes:
        dst_ip: The host IP of the analyzer to send packets to.
        dst_port: The UDP port of the analyzer to send packets to.
        logging: Wether the simulator should log output.
        outfile: The output file responsible for holding simulation logs.
        sim_restart_timer: Time to wait in seconds before restarting a simulation after reaching 
            the end.
        udp_socket: The socket used to send UDP packets to the analyzer.
    """

    sim_restart_timer: int = 1

    def __init__(self, output_directory: Path) -> None:
        """ Initialize simulator class. """
        with lock:
            self.logging: bool = bool(CONFIG['sim'].get('logging', False))
            self.dst_port: int = int(CONFIG['analyzer']['udp']['port'])
            self.dst_ip: str = str(CONFIG['analyzer']['udp']['host'])

        self.playback_data: tuple[Any] = []
        self.udp_socket: socket.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.outfile: Path = Path(os.path.join(
            output_directory,
            f"{datetime.now().strftime("%Y%m%d%H%M")}_sim.csv"
        ))

        # Create the output directory
        if not os.path.isdir(output_directory):
            os.mkdir(output_directory)

    def initialize_sim(self):
        """ Initialize simulation state and resources. """
        self.infile = None                  # initialize infile, reset it upon new initialization
        # Check for the simulator input
        with lock:
            self.infile: Path = Path(CONFIG['sim']['data'])
            # Avoid division by zero.
            if CONFIG['sim']['speedup'] == 0:
                CONFIG['sim']['speedup'] = 1
            if SIM_FILE_UPLOAD_EVENT.is_set():
                self.playback_data = []
                SIM_FILE_UPLOAD_EVENT.clear()
        if not os.path.isfile(self.infile):
            raise FileNotFoundError
        if not os.access(self.infile, os.R_OK):
            raise PermissionError

        #store playback data in simulator for quick access.
        if self.playback_data == []:
            with open(self.infile, "r") as sim_input:
                logger.info(f"Reading from {self.infile}")
                line = sim_input.readline()
                for line in sim_input:
                    self.playback_data.append(json.loads(line))

    
    def wait(self, sleep_time: float) -> str:
        """Wait for the next packet, allowing playback controls to interrupt."""

        deadline = time.monotonic() + sleep_time

        while True:
            if util.DONE:
                return "stop"

            if SIM_RESTART_EVENT.is_set():
                return "restart"

            if SIM_SEEK_EVENT.is_set():
                return "seek"

            remaining = deadline - time.monotonic()

            if remaining <= 0:
                return "continue"

            time.sleep(min(remaining, 0.05))

    def find_index(self, timestamp: datetime) -> int:
        size = len(self.playback_data)
        logger.info(f"Seeking timestamp {timestamp} from {size} elements")
        iterations = 0

        if size < 1:
                    return -1
        
        low = 0
        high = size - 1
        

        while low < high:
            mid = (low + high) // 2
            packet_time = util.parse_time(self.playback_data[mid]['time'])

            if packet_time < timestamp:
                low = mid + 1
            else:
                high = mid

        logger.info(f"Index not found in {iterations} iterations, returning {min(low, size - 1)}, v : {packet_time}")
        return min(low, size - 1)

    def simulate_cycle(self) -> None:
        """
        Run one playback cycle of the simulator.
        A playback cycle consists of an input file being read all the way through.
        A playback cycle may be ended early if util.DONE or a sim restart is triggered.
        """
        global SIM_START
        def restart_requested() -> bool:
            """Helper function that returns whether restart event is set."""
            return SIM_RESTART_EVENT.is_set()

        active_seek_generation = -1

        # True while a paused seek is waiting for the first TPV packet
        seek_wait_for_tpv = False

        def seek_requested() -> bool:
            """Helper function that indicates whether the seek generation has changed."""
            # implies SIM_SEEK_EVENT.is_set()?
            return active_seek_generation != SIM_SEEK_GENERATION

        with open(self.outfile, "w") as sim_output:
            with lock:
                util.write_header(sim_output, CONFIG)
            playback_index: int = 0


        initial_time: datetime | None = None
        active_seek_generation = -1

        while not util.DONE and not restart_requested():
            # Wait while paused, UNLESS a new seek or restart was requested
            while not SIM_PLAY_EVENT.is_set() and not seek_wait_for_tpv:
                logger.info("playback is dormant.")
                with lock:
                    seek_pending = (
                        seek_requested() or SIM_START is not None
                    )
                if seek_pending or restart_requested() or util.DONE:
                    break
                # wait() wakes up instantly if Play is pressed, otherwise checks for seeks every 50ms
                SIM_PLAY_EVENT.wait(0.05)

            if util.DONE or restart_requested():
                break

            with lock:
                if seek_requested():
                    active_seek_generation = SIM_SEEK_GENERATION

                    if SIM_START is not None:
                        playback_index = self.find_index(SIM_START)
                        initial_time = None

                        # If paused, wait for first TPV packet
                        if not SIM_PLAY_EVENT.is_set():
                            seek_wait_for_tpv = True

                    SIM_SEEK_EVENT.clear()

            # begin readline

            obj = self.playback_data[playback_index]
            if not obj:
                break

            if seek_wait_for_tpv:
                if (
                    obj.get('class') != 'TPV'
                    or obj.get('lat') is None
                    or obj.get('lon') is None
                ):
                    playback_index += 1
                    continue

                seek_wait_for_tpv = False

            packet_time: datetime = util.parse_time(obj['time'])

            with lock:
                if seek_requested() or restart_requested():
                    playback_index += 1
                    continue
                start_time = SIM_START
                if start_time is not None:
                    SIM_START = None
                    # Reset initial_time to the seeked packet
                    initial_time = packet_time

            # Line is the first line, set initial_time
            if initial_time is None:
                initial_time: datetime = packet_time

            # time multiplier should be used here to adjust how fast or slow the simulator sends packets
            with lock:
                sleep_time = (
                    (packet_time - initial_time).total_seconds()
                    / CONFIG['sim']['speedup']
                    / CONFIG['sim'].get('playback_speed', 1)
                )

            wait_result = self.wait(sleep_time)

            if wait_result in ['restart', 'stop']:
                break

            if wait_result == 'seek':
                continue

            initial_time = packet_time

            # Recheck while holding the lock so a seek cannot be
            # accepted between the generation check and the send.
            with lock:
                if seek_requested() or restart_requested():
                    continue
                obj['simulated'] = True
                send_udp(self.udp_socket, self.dst_ip, self.dst_port, obj)

                if self.logging:
                    with open(self.outfile, "w") as sim_output:
                        sim_output.write(f"{obj['time']} {obj['class']} {json.dumps(obj)} *\n")
                        sim_output.flush()

            playback_index += 1
            # reached EOF, restart playback
            if playback_index >= len(self.playback_data):
                logger.info("End of playback reached, restarting")
                playback_index = 0
            #: util.DONE or restart_requested()
            # Pause, then restart data file

        return

    def reset(self):
        """
        Reset simulation state and prepare for another run.
        """
        global SIM_START
        # pause before restarting data file
        time.sleep(self.sim_restart_timer)
        with lock:
            SIM_START = None                # clear seek
            SIM_RESTART_EVENT.clear()       # <- indicates simulator is ready to begin again

    def simulate_and_log(self) -> None:
        """ Read JSON data line by line and stream packets to the analyzer. Sent packets are logged
        in `output_directory`. The path to the simulation data file must exist, and will repeat the
        transmission when the EOF is reached. There is a one minute timer in between restarting files.
        If a timestamp is requested, the simulator will stop sleeping and jump to that timestamp.
        """
        """
        Main simulation lifecycle.
        """

        while not util.DONE:
            self.initialize_sim()
            if not self.infile and not self.playback_data:
                # infile not set; initialize failed
                raise Exception("Simulator infile not set.")

            self.simulate_cycle()

            if util.DONE:
                break

            if SIM_RESTART_EVENT.is_set():
                self.reset()
                continue


# MAIN START

def parse_args() -> argparse.Namespace:
    """ Parse user command line arguments.

    Returns: The user provided command line arguments.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument("port", type=int, nargs="?", default=8084)
    parser.add_argument("output", nargs="?", default="/root/gps-data")
    return parser.parse_args()

def main() -> None:
    """ Entry point to start the Simulator. """
    # Command Line Configuration
    CONFIG.update(util.read_config())
    # Convert [sim][data] to an absolute path if it isn't already
    if CONFIG['sim']['data'][0] != "/":
        CONFIG['sim']['data'] = util.get_path(CONFIG['sim']['data'])
    # set "filename" metadata if none is read from config file
    # TODO write filename to config when file is (successfully) uploaded
    if CONFIG['sim'].get("filename", "") == "":
        CONFIG['sim']['filename'] = "sim_data.json"
    args = parse_args()
    HOST_NAME = ''

    # configure logging
    if CONFIG['sim']['logging']:
        logging.basicConfig(level=logging.DEBUG, stream=sys.stdout)
    else:
        logging.basicConfig(level=logging.INFO, stream=sys.stdout)

    simulator = Simulator(output_directory=args.output)
    # Web Server
    Twww: threading.Thread = threading.Thread(
        name="W",
        target=util.web_server,
        args=(HOST_NAME, args.port, ThreadedHTTPServer, MyHandler)
    )

    Twww.start()
    try:
        simulator.simulate_and_log()
    except Exception as ex:
        print(f"Simulator Exception: {repr(ex)}")
        print("Simulator done")
        util.DONE = True
    Twww.join()

if __name__ == "__main__":
    main()