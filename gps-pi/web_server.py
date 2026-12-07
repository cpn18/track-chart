#!/usr/bin/env -S python3 -u
"""
Web Server
"""
import os
import sys
import time
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn
from urllib.parse import urlparse, parse_qs
import http.client
import requests
import util
import socket
import threading
import datetime
import platform

PACKETS = {}
SHUTDOWN_DELAY = "now"

# Try to find ReactApp directory
if os.path.isdir("ReactApp"):
    REACT = "ReactApp"
else:
    REACT = os.path.join(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."), "ReactApp")

REACT_BUILD_DIR = os.path.join(REACT, "dist")
MAP_CACHE = os.path.join(REACT, "public")

MIME = {
    ".css": "text/css",
    ".js": "text/javascript",
    ".ico": "image/x-icon",
    ".png": "image/png",
    ".jpg": "image/jpg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".svg": "image/svg",
}

def udp_receiver(ip, port):
    sock = socket.socket(socket.AF_INET, # Internet
                     socket.SOCK_DGRAM) # UDP
    sock.bind((ip, port))

    while True:
        data, addr = sock.recvfrom(65535) # UDP buffer size
        payload = json.loads(data.decode())
        PACKETS[payload['class']] = payload

class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    """Threaded HTTP Server."""

class MyHandler(BaseHTTPRequestHandler):
    """Main HTTP Handler, serves React build plus SSE and special endpoints."""

    def mini_proxy(self, url, verbose=False):
        """ Mini Web Proxy """

        # Try to establish the connection
        stream = self.headers.get('Accept') == 'text/event-stream'

        try:
            with requests.get(
                url,
                headers=self.headers,
                stream=True,
                timeout=(5, 30) if not stream else (5, None)
            ) as response:

                response.raise_for_status()

                if verbose:
                    print(f"url: {url}, headers={response.headers}")

                # Read non-streaming responses before sending headers.
                if not stream:
                    output = response.content

                self.send_response(response.status_code)

                if 'Content-Type' in response.headers:
                    self.send_header(
                        'Content-Type',
                        response.headers['Content-Type']
                    )

                if not stream:
                    self.send_header(
                        'Content-Length',
                        str(len(output))
                    )

                self.end_headers()

                if not stream:
                    self.wfile.write(output)
                else:
                    for chunk in response.iter_content(chunk_size=None):
                        if chunk:
                            self.wfile.write(chunk)
                            self.wfile.flush()

        except requests.exceptions.RequestException as ex:
            if verbose:
                print(f"Proxy request failed: {url}: {ex}")

            # Only send an HTTP error if headers haven't already been sent.
            if not self.wfile.closed:
                self.close_connection = True

        if verbose:
            print("url: %s, exiting" % url)

    def send_file(self, filepath, content_type="text/html"):

        """Helper to serve file from disk."""
        if not os.path.exists(filepath):
            self.send_error(http.client.NOT_FOUND, "File Not Found")
            return
        with open(filepath, 'rb') as f:
            data = f.read()
        self.send_response(http.client.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self): 
        # TODO: surely we don't need a mini proxy for each command...
        def POSTmini_proxy(self, url):
            """ Mini Web Proxy """
            data = self.rfile.read(int(self.headers.get('content-length', 0)))

            # Try to establish the connection
            try:
                response = requests.post(
                    url,
                    data=data,
                    headers=self.headers,
                )
            except requests.exceptions.ConnectionError as ex:
                self.send_error(http.client.SERVICE_UNAVAILABLE, str(ex))
                return
            # Error response
            if response.status_code != http.client.OK:
                self.send_error(response.status_code, response.reason)
                return
            # Start the response
            self.send_response(http.client.OK)
            # Copy certain response headers
            for header in ['Content-Type']:
                if header in response.headers:  # prevent keyerror on omitted headers
                    self.send_header(header, response.headers[header])
            # Send the content-length
            output = response.content
            if not isinstance(output, bytes):
                 output = output.encode('utf-8')
            self.send_header("Content-Length", str(len(output)))
            # End of HTTP Headers
            self.end_headers()
            # Send the data
            self.wfile.write(output)
        parsedurl = urlparse(self.path)
        path = parsedurl.path
        """Handle POST requests (e.g. /setup, /playback/...)."""
        if path.startswith("/setup"):
            data = json.loads(self.rfile.read(int(self.headers['content-length'])))
            # Example: store or update config in util
            for field in ['gps','imu','lidar','hpslidar','lpcm','simulator']:
                if field in data:
                    CONFIG[field].update(data[field])
            util.DONE = True
            util.write_config(CONFIG)
            output_dict = {"message": "Stored. Rebooting..."}
            os.system(f"shutdown --reboot {SHUTDOWN_DELAY}")
            output = json.dumps(output_dict).encode('utf-8')
            self.send_response(http.client.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(output)))
            self.end_headers()
            self.wfile.write(output)
        elif path.startswith("/playback"):
            # check if rest of path valid
            dest = path.removeprefix("/playback")
            if dest in ['/play','/pause','/stop','/seek','/speed','/restart','/file']:
                # verify simulator is on
                enabled = CONFIG["sim"]["enable"]
                if enabled == False:
                    self.send_error(http.client.SERVICE_UNAVAILABLE, "Not Enabled")
                else:
                    # send to simulator
                    host = CONFIG["sim"]["tcp"]["host"]
                    port = CONFIG["sim"]["tcp"]["port"]
                    POSTmini_proxy(self, f"http://{host}:{port}{self.path}")
            else:
                self.send_error(http.client.NOT_FOUND, self.path)

        else:
            self.send_error(http.client.NOT_FOUND, self.path)

    # TODO: UNH 2027 Capstone
    #
    # Need to add a do_DELETE handler 
    #
    # Very similar to do_PUT, but can strip out the /config handling

    def do_DELETE(self):
        # TODO: actually route packet to the right module
        # for barebones pre-implementation just return HTTP error 503
        self.send_error(http.client.SERVICE_UNAVAILABLE, "Feature pending integration", "DELETE not currently implemented")

    def do_PUT(self):
        def mini_proxy(self, url):
            """ Mini Web Proxy """
            data = self.rfile.read(int(self.headers['content-length']))

            # Try to establish the connection
            try:
                response = requests.put(
                    url,
                    data=data,
                    headers=self.headers,
                )
            except requests.exceptions.ConnectionError as ex:
                self.send_error(http.client.SERVICE_UNAVAILABLE, str(ex))
                return
            # Error response
            if response.status_code != http.client.OK:
                self.send_error(response.status_code, response.reason)
                return
            # Start the response
            self.send_response(http.client.OK)
            # Copy certain response headers
            for header in ['Content-Type']:
                if header in response.headers:
                    self.send_header(header, response.headers[header])
            # Send the content-length
            output = response.content
            if not isinstance(output, bytes):
                 output = output.encode('utf-8')
            self.send_header("Content-Length", str(len(output)))
            # End of HTTP Headers
            self.end_headers()
            # Send the data
            self.wfile.write(output)

        url = urlparse(self.path)
        path = url.path
        module = path.split('/')[1]  # sim, gps, lidar, imu, etc...

        print(url,path,module)

        if module in CONFIG:
            enabled = check_enabled([CONFIG[module]])
            if enabled is False:
                self.send_error(http.client.SERVICE_UNAVAILABLE, "Not Enabled")
            else:
                mini_proxy(
                    self,
                    "http://%s:%d%s" % (enabled[0], enabled[1], self.path),
                )
        elif path.startswith("/config"):
            data = self.rfile.read(int(self.headers['content-length']))
            CONFIG.update(json.loads(data))
            util.write_config(CONFIG)
            output_dict = {"message": "Stored. Rebooting..."}
            os.system(f"shutdown --reboot {SHUTDOWN_DELAY}")
            output = json.dumps(output_dict).encode('utf-8')
            self.send_response(http.client.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(output)))
            self.end_headers()
            self.wfile.write(output)
        else:
            self.send_error(http.client.NOT_FOUND, "Not Found")
        return

    def do_GET(self):
        """Handle GET requests: serve /packets SSE, or fallback to React build."""
        url = urlparse(self.path)
        path = url.path

        if path.startswith("/packets"):
            qsdict = parse_qs(url.query)
            accept_type = self.headers.get('Accept', '')

            # Start building SSE or JSON response
            self.send_response(http.client.OK)
            if accept_type == "text/event-stream":
                # SSE mode
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()

                # Possibly read query params for 'class', 'delay', 'count' etc.
                # e.g. &class=TPV&class=SKY
                param_class = qsdict.get('class', [])
                param_delay = float(qsdict.get('delay', [1])[0])
                param_count = int(qsdict.get('count', [1])[0])

                try:
                    for _ in range(param_count):
                        PACKETS.update({"SYS": get_sys_data()})

                        # If user specified classes, filter. Otherwise, all PACKETS.
                        if param_class:
                            filtered = {cls: PACKETS[cls] for cls in param_class if cls in PACKETS}
                        else:
                            filtered = PACKETS

                        # Example: if 'TPV' or 'SKY' in filtered, send them
                        if 'TPV' in filtered:
                            msg = f"event: pirail_TPV\ndata: {json.dumps(filtered['TPV'])}\n\n"
                            self.wfile.write(msg.encode('utf-8'))
                        if 'SKY' in filtered:
                            msg = f"event: pirail_SKY\ndata: {json.dumps(filtered['SKY'])}\n\n"
                            self.wfile.write(msg.encode('utf-8'))
                        if 'ATT' in filtered:
                            msg = f"event: pirail_ATT\ndata: {json.dumps(filtered['ATT'])}\n\n"
                            self.wfile.write(msg.encode('utf-8'))
                        if 'LIDAR' in filtered:
                            msg = f"event: pirail_LIDAR\ndata: {json.dumps(filtered['LIDAR'])}\n\n"
                            self.wfile.write(msg.encode('utf-8'))
                        if 'LIDAR3D' in filtered:
                            msg = f"event: pirail_LIDAR\ndata: {json.dumps(filtered['LIDAR3D'])}\n\n"
                            self.wfile.write(msg.encode('utf-8'))
                        if 'LPCM' in filtered:
                            msg = f"event: pirail_LPCM\ndata: {json.dumps(filtered['LPCM'])}\n\n"
                            self.wfile.write(msg.encode('utf-8'))
                        if 'SYS' in filtered:
                            msg = f"event: pirail_SYS\ndata: {json.dumps(filtered['SYS'])}\n\n"
                            self.wfile.write(msg.encode('utf-8'))
                        if 'POI' in filtered:
                            msg = f"event: pirail_POI\ndata: {json.dumps(filtered['POI'])}\n\n"
                            self.wfile.write(msg.encode('utf-8'))
                        self.wfile.flush()
                        time.sleep(param_delay)
                except BrokenPipeError:
                    pass

            else:
                PACKETS.update({"SYS": get_sys_data()})
                # Return all packets in JSON
                self.send_header("Content-Type", "application/json")
                output = json.dumps(PACKETS).encode('utf-8')
                self.send_header("Content-Length", str(len(output)))
                self.end_headers()
                self.wfile.write(output)
            return

        elif path == "/config":
            config_json = json.dumps(CONFIG).encode('utf-8')
            self.send_response(http.client.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(config_json)))
            self.end_headers()
            self.wfile.write(config_json)
            return

        # Custom endpoints
        elif path == "/poweroff":
            util.DONE = True
            output = json.dumps({"message": "Shutting down..."}).encode('utf-8')
            self.send_response(http.client.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(output)))
            self.end_headers()
            self.wfile.write(output)
            os.system(f"shutdown --poweroff {SHUTDOWN_DELAY}")
            return

        elif path == "/reset":
            util.DONE = True
            output = json.dumps({"message": "Rebooting..."}).encode('utf-8')
            self.send_response(http.client.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(output)))
            self.end_headers()
            self.wfile.write(output)
            os.system(f"shutdown --reboot {SHUTDOWN_DELAY}")
            return

        elif self.path.startswith("/gps/"):
            enabled = check_enabled([CONFIG['gps'], CONFIG['gpsimu']])
            if enabled is False:
                self.send_error(http.client.SERVICE_UNAVAILABLE, "Not Enabled")
            else:
                self.mini_proxy(
                    "http://%s:%d%s" % (enabled[0], enabled[1], self.path),
                )
            return

        elif self.path.startswith("/imu/"):
            enabled = check_enabled([CONFIG['imu'], CONFIG['gpsimu']])
            if enabled is False:
                self.send_error(http.client.SERVICE_UNAVAILABLE, "Not Enabled")
            else:
                self.mini_proxy(
                    "http://%s:%d%s" % (enabled[0], enabled[1], self.path),
                )
            return

        elif self.path.startswith("/lidar/"):
            enabled = check_enabled([CONFIG['lidar'], CONFIG['hpslidar']])
            if enabled is False:
                self.send_error(http.client.SERVICE_UNAVAILABLE, "Not Enabled")
            else:
                self.mini_proxy(
                    "http://%s:%d%s" % (enabled[0], enabled[1], self.path),
                )
            return

        elif self.path.startswith("/lpcm/"):
            enabled = check_enabled([CONFIG['lpcm']])
            if enabled is False:
                self.send_error(http.client.SERVICE_UNAVAILABLE, "Not Enabled")
            else:
                self.mini_proxy(
                    "http://%s:%d%s" % (enabled[0], enabled[1], self.path),
                )
            return

        elif self.path.startswith("/sim/") or self.path.startswith("/playback/"):
            enabled = check_enabled([CONFIG['sim']])
            if enabled is False:
                self.send_error(http.client.SERVICE_UNAVAILABLE, "Not Enabled")
            else:
                self.mini_proxy(
                    "http://%s:%d%s" % (enabled[0], enabled[1], self.path),
                )
            return

        elif path.startswith("/sys/"):
            stream = (self.headers.get('Accept') == 'text/event-stream')
            self.send_response(http.client.OK)
            if not stream:
                self.send_header("Content-Type", "application/json")
                data = json.dumps(get_sys_data()).encode('utf-8')
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            else:
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                try:
                    while not util.DONE:
                        # Your logic to stream system data
                        data = "event: sys\ndata: " + json.dumps(get_sys_data()) + "\n\n"
                        self.wfile.write(data.encode('utf-8'))
                        self.wfile.flush()
                        time.sleep(util.STREAM_DELAY)
                except (BrokenPipeError, ConnectionResetError):
                    pass
            return

        elif path.startswith("/tiles/"):
            #print("Map Cache: " + MAP_CACHE)
            filepath = os.path.join(MAP_CACHE, path.lstrip('/'))
            if os.path.isfile(filepath):
                _, ext = os.path.splitext(filepath)
                mime = MIME.get(ext, 'text/html')
                self.send_file(filepath, content_type=mime)
                return

        # No endpoints match, serve index.html, let client side routing take care of the rest
        else:
            print("React Build Dir: " + REACT_BUILD_DIR)
            filepath = os.path.join(REACT_BUILD_DIR, path.lstrip('/'))
            if os.path.isfile(filepath):
                _, ext = os.path.splitext(filepath)
                mime = MIME.get(ext, 'text/html')
                self.send_file(filepath, content_type=mime)
            else:
                #TODO:  maybe need to serve a 404 instead of just defaulting to the index?
                #print("React Build Dir: " + REACT_BUILD_DIR)
                index_path = os.path.join(REACT_BUILD_DIR, "index.html")
                self.send_file(index_path, content_type="text/html")

def get_sys_data():
    """ Get System Data """

    # Set to False to force offline testing
    online = True

    if online:
        try:
            response = requests.head("https://openstreetmap.org")
            online = True
        except:
            online = False

    if online:
        try:
            response = requests.head("https://basemaps.cartocdn.com")
            online = True
        except:
            online = False

    if online:
        try:
            response = requests.head("https://openrailwaymap.org")
            online = True
        except:
            online = False

    stat = os.statvfs(OUTPUT)

    os_version = ""
    if platform.system() == 'Linux':
        with open("/etc/os-release") as infile:
            for line in infile:
                line = line.strip().split('=')
                if line[0] == "PRETTY_NAME":
                    os_version = line[1].replace('"', '')
                    break
    else:
        os_info = platform.system_alias(
            platform.system(),
            platform.release(),
            platform.version()
        )
        os_version = os_info[0] + " " + os_info[1] + " " + os_info[2]

    firmware_name = "/sys/firmware/devicetree/base/model"
    if os.path.exists(firmware_name):
        with open(firmware_name) as infile:
            hwname = infile.read()[0:-1]
    else:
        hwname = "unknown"

    sys_data = {
        "output": OUTPUT,
        "used_percent": 100 - int(100 * stat.f_bavail / stat.f_blocks),
        "sw_version": CONFIG.get('sw_version', 'unknown'),
        "hwname": hwname,
        "os_version": os_version,
        "online": online,
    }
    return sys_data

def check_enabled(configs):
    """Check if any of these config items are enabled."""
    for config in configs:
        tcp = config.get('tcp', {})
        host = config.get('host', tcp.get('host'))
        port = config.get('port', tcp.get('port'))
        if config['enable'] or host not in ['localhost', '127.0.0.1']:
            return (host, port)
    return False

if __name__ == "__main__":
    # MAIN
    try:
        HOST_NAME = ''
        PORT_NUMBER = int(sys.argv[1])
        OUTPUT = sys.argv[2]
    except IndexError:
        PORT_NUMBER = 80
        OUTPUT = "/root/gps-data"

    # read your config
    CONFIG = util.read_config()

    # Start the UDP Listener
    ip = CONFIG['web']['udp']['host']
    port = CONFIG['web']['udp']['port']
    Tudp = threading.Thread(target=udp_receiver, args=(ip,port), daemon=True)
    Tudp.start()

    # Launch HTTP server
    server = ThreadedHTTPServer((HOST_NAME, PORT_NUMBER), MyHandler)
    print(f"Serving on port {PORT_NUMBER}, build dir={REACT_BUILD_DIR}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    server.server_close()
    print("Server stopped.")
