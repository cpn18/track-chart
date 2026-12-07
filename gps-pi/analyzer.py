#!/usr/bin/env python3
"""
UNH Capstone 2026 In-Line PiRail Packet Analzyer.
"""

from datetime import datetime
import json
import socket
from typing import Any
import util

ACC_Z_THRESHOLD: int = 68 # an estimation based on bump tests conducted in the fall of 2025
ERROR_THRESHOLD: int = 11
REPEATED_POI_PREVENTION_THRESHOLD: int = 100 # Seconds before another POI can be marked
ROLLING_RANGE: int = 25

ACC_X_OFFSET: float = -0.7152996666441955 # Used to account for apparent sensor offset. Is mean of measurement during fall 2025 test run.
ACC_Z_OFFSET: float = 9.8 # To account for gravity

MODEL_CONSTANT: float = 3.7115
MODEL_SPEED_COEF: float = 0.9729
MODEL_ACC_X_COEF: int = 0


class Analyzer:
    """Packet analyzer class for UDP.

    Analyzes packets in a statefule manner and sends data to a given destination based on the 
    recieved data.

    Attributes:
        entries_since_poi: Number of entries since the last POI (Point Of Interest).
        src_ip: Source IP address to send data from.
        src_port: Source Port to establish a connection.
        dst_ip: Destination IP addres to send data to.
        dst_port: Destination Port to establish a connection.
        rolling_acc_x: The accumulation of x-axis acceleration.
        rolling_acc_z: The accumulation of z-axis acceleration.
    """

    def __init__(self, config: dict[str, Any]) -> None:
        self.entries_since_poi: int = 0
        self.src_ip: str = str(config['analyzer']['udp']['host'])
        self.src_port: int = int(config['analyzer']['udp']['port'])
        self.dst_ip: str = str(config['web']['udp']['host'])
        self.dst_port: int = int(config['web']['udp']['port'])
        self.rolling_acc_x: list[float] = []
        self.rolling_acc_z: list[float] = []

    def start_udp_receiver(self) -> None:
        """ UDP Packet Receiver.

        Initializes and starts UDP Packet reciever. Packets are analyzed for their contents based
        on the class attribute found in an observed packet. `TPV` (time-position-velocity) packets
        are stored to keep state on previous position, time, and velocity of the last data point.
        An `ATT` (vehicle-attitude/IMU) packet is utilized to determine if a bump has occured and
        reported based on the stored `TPV` data. In the case of a `POI` (point-of-interest) packet,
        the payload is updated with the last read `TPV` values and forwarded.

        Args:
            src_ip: source ip address for this analyzer.
            src_port: source port for this analyzer.
            dest_ip: dest IP address for the web server.
            dest_port: destination port for the web server.
        """

        # Create the socket
        sock: socket.socket = socket.socket(socket.AF_INET, # Internet
                        socket.SOCK_DGRAM) # UDP
        sock.bind((self.src_ip, self.src_port))
        # Saved time-position-velocity entries
        saved_tpv = {}

        # Start receiving UDP packets
        while True:

            # Read Next UDP Packet
            data, addr = sock.recvfrom(65535) # UDP buffer size
            payload = json.loads(data.decode())

            # Avoid key error
            if 'class' not in payload:
                continue

            # A simulator seek can restart the stream with an ATT or POI packet
            # before the first TPV packet at the new position. Do not use the
            # previous playback position to enrich packets from the new stream.
            if saved_tpv and 'time' in payload:
                time_current = datetime.fromisoformat(payload['time'])
                time_previous = datetime.fromisoformat(saved_tpv['time'])
                # Playback has looped, reinitialize analyzer
                if time_current < time_previous:
                    saved_tpv.clear()
                    self.rolling_acc_x.clear()
                    self.rolling_acc_z.clear()
                    self.entries_since_poi = 0

            match payload['class']:
                case 'ATT': # imu_logger.py outputs ATT (vehicle-attitude) entries
                    if not saved_tpv:
                        continue
                    payload['speed'] = saved_tpv.get('speed', 0)

                    if self.is_point_of_interest_mlr(payload):
                        payload['class'] = 'POI'
                        payload['time'] = saved_tpv['time']
                        payload['lat'] = saved_tpv['lat']
                        payload['lon'] = saved_tpv['lon']
                        payload['alt'] = saved_tpv['alt']
                        payload['mileage'] = saved_tpv['mileage']

                case 'TPV': # gps_logger.py outputs TPV (time-position-velocity) entries
                    saved_tpv.update(payload)

                case 'POI':
                    if not saved_tpv:
                        continue
                    payload['time'] = saved_tpv['time']
                    payload['lat'] = saved_tpv['lat']
                    payload['lon'] = saved_tpv['lon']
                    payload['alt'] = saved_tpv['alt']
                    payload['mileage'] = saved_tpv['mileage']

            # Forward the Packet
            self.send_udp(sock, self.dst_ip, self.dst_port, payload)

    def is_point_of_interest_acc_z_threshold(self, imu_point: dict[str, str | float | int]) -> bool:
        """Determine whether the give IMU point is one of interest in respect to the z axis.

        Calculates whether the given IMU point is above the acceleration threshold.

        Args: 
            imu_point: The IMU point to asses.

        Returns:
            Whether the given IMU point normalized z axis acceleration is beyond set threshold.
        """
        # 9.81 is acceleration due to gravity
        normalized_acc_z = abs(float(imu_point['acc_z']) - 9.81)
        return normalized_acc_z > ACC_Z_THRESHOLD

    def is_point_of_interest_mlr(self, imu_point: dict[str, str | float | int]) -> bool:
        """Determine whether the given IMU point is one of interest. 

        Calculates whether the given IMU point is above a given error threshold based on acceleration 
        data. An IMU point can only be a point of interest if there has been at least 
        `REPEATED_POI_PREVENTION_THRESHOLD` number of entries since the last point of interest was found.

        Args:
            imu_point: The IMU point to asses.

        Returns:
            Whether the given IMU point error is above the error threshold within a bounds of entries.
        """
        global entries_since_poi

        self.rolling_acc_x.append(abs(imu_point['acc_x'] - ACC_X_OFFSET))
        self.rolling_acc_z.append(abs(imu_point['acc_z'] - ACC_Z_OFFSET))

        # Maintain length of acceleration lists after insertion
        if (len(self.rolling_acc_x) > ROLLING_RANGE):
            del self.rolling_acc_x[0]
        if len(self.rolling_acc_z) > ROLLING_RANGE:
            del self.rolling_acc_z[0]

        # Calculate absolute error of current IMU
        acc_z_normalized_rolling_magnitude: float = sum(self.rolling_acc_z) / len(self.rolling_acc_z)
        acc_x_normalized_rolling_magnitude: float = sum(self.rolling_acc_x) / len(self.rolling_acc_x)
        acc_z_predicted: float = (
            MODEL_CONSTANT 
            + (acc_x_normalized_rolling_magnitude * MODEL_ACC_X_COEF) 
            + (float(imu_point.get('speed', 0)) * MODEL_SPEED_COEF)
        )
        absolute_error: float = abs(acc_z_normalized_rolling_magnitude - acc_z_predicted)

        # Determine if this IMU point is a point of interest
        is_potential_POI: bool = absolute_error > ERROR_THRESHOLD
        self.entries_since_poi = 0 if is_potential_POI else self.entries_since_poi + 1

        return is_potential_POI and self.entries_since_poi < REPEATED_POI_PREVENTION_THRESHOLD

    def send_udp(self, sock: socket.socket, ip_addr: str, port: int, payload: object) -> None:
        """ Send UDP Packet.

        Sends the given payload to the destination IP address and port with UDP.

        Args:
            sock: Socket to send UDP over.
            ip_addr: Destination IP address for UDP.
            port: Destination port for UDP.
            payload: Data object to send to the destination. 
        """
        sock.sendto(json.dumps(payload).encode(), (ip_addr, port))

if __name__ == "__main__":
    """ Entry point for Analyzer. """
    # Start UDP reciever with configuration data.
    analyzer = Analyzer(util.read_config())
    analyzer.start_udp_receiver()

