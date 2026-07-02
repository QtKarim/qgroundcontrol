#!/usr/bin/env python3
"""MAVLink vehicle simulator for QGroundControl testing.

Feeds QGroundControl a simulated vehicle over UDP so tests can run without real
hardware and without a debug build (QGC's built-in MockLink is compiled out of
release builds). QGC's "Auto Connect: UDP" (on by default, port 14550) picks up
the stream automatically -- just start this before or after launching QGC.

Capabilities:
  * HEARTBEAT + telemetry (position, attitude, GPS, SYS_STATUS) so a "Ready"
    vehicle appears on the map (frames MAVLink v2, which QGC requires).
  * Answers parameter / mission / capability requests on connect.
  * ACKs commands (arm/disarm, mode changes, mission start).
  * Full mission upload/download handshake, and -- with --auto-fly -- actually
    flies an uploaded mission: it moves the reported position through the nav
    waypoints, emitting MISSION_CURRENT / MISSION_ITEM_REACHED and a final
    "Mission complete" STATUSTEXT, and (optionally) writes a JSON results file.

Requires: pip install pymavlink

Examples:
    python3 fake_vehicle.py                              # generic quad, Ready
    python3 fake_vehicle.py --auto-fly                   # fly whatever mission QGC uploads
    python3 fake_vehicle.py --auto-fly --results-file /tmp/mission_result.json
    python3 fake_vehicle.py --connection udpout:192.168.1.10:14550
"""

import argparse
import json
import math
import os
import time

# QGroundControl only accepts MAVLink v2. pymavlink picks the wire protocol
# version from this env var when mavutil is imported, so set it first.
os.environ.setdefault("MAVLINK20", "1")

from pymavlink import mavutil
from pymavlink.dialects.v20 import common as mavlink

_AUTOPILOTS = {
    "px4": mavlink.MAV_AUTOPILOT_PX4,
    "apm": mavlink.MAV_AUTOPILOT_ARDUPILOTMEGA,
    "generic": mavlink.MAV_AUTOPILOT_GENERIC,
}
_TYPES = {
    "quad": mavlink.MAV_TYPE_QUADROTOR,
    "plane": mavlink.MAV_TYPE_FIXED_WING,
    "rover": mavlink.MAV_TYPE_GROUND_ROVER,
    "sub": mavlink.MAV_TYPE_SUBMARINE,
}

# A small parameter set. QGC streams these on PARAM_REQUEST_LIST; a consistent
# param_count / param_index lets it finish the "getting parameters" phase.
_PARAMS = {
    "SYS_AUTOSTART": 4001.0,
    "MAV_SYS_ID": 1.0,
    "BAT_N_CELLS": 4.0,
    "COM_RC_IN_MODE": 1.0,
    "NAV_DLL_ACT": 0.0,
}

# Navigation commands whose x/y are lat/lon the vehicle should fly to.
_NAV_COMMANDS = {
    mavlink.MAV_CMD_NAV_WAYPOINT,
    mavlink.MAV_CMD_NAV_TAKEOFF,
    mavlink.MAV_CMD_NAV_LAND,
    mavlink.MAV_CMD_NAV_LOITER_UNLIM,
    mavlink.MAV_CMD_NAV_LOITER_TURNS,
    mavlink.MAV_CMD_NAV_LOITER_TIME,
    mavlink.MAV_CMD_NAV_SPLINE_WAYPOINT,
}

_EARTH_RADIUS_M = 6371000.0


def _distance_m(lat1, lon1, lat2, lon2):
    x = math.radians(lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2.0))
    y = math.radians(lat2 - lat1)
    return math.hypot(x, y) * _EARTH_RADIUS_M


class FakeVehicle:
    def __init__(self, args):
        self.args = args
        self.master = mavutil.mavlink_connection(
            args.connection, source_system=args.sysid, source_component=1,
            dialect="common", input=False)
        self.mav = self.master.mav
        self.autopilot = _AUTOPILOTS[args.autopilot]
        self.vehicle_type = _TYPES[args.type]
        self.params = dict(_PARAMS)
        self.param_ids = list(self.params.keys())
        self.armed = False
        # A named flight mode so QGC shows e.g. "Position"/"Stabilize" instead of
        # "Custom:0x0". PX4 encodes main_mode in bits 16-23 (3 = POSCTL); ArduPilot
        # and generic use the mode number directly (0 = first mode).
        self.custom_mode = (3 << 16) if args.autopilot == "px4" else 0
        self.start = time.time()
        self.lat = args.lat
        self.lon = args.lon
        self.alt = args.alt

        # The GCS we reply to (updated from incoming messages).
        self.gcs_sys = 255
        self.gcs_comp = 0

        # Mission state.
        self.mission = []            # stored MISSION_ITEM_INT dicts
        self._upload_count = 0       # items expected during an upload
        self._upload_items = {}      # seq -> item during an upload
        self.flying = False
        self.mission_complete = False
        self._nav_seqs = []          # seq numbers of nav items to fly, in order
        self._nav_idx = 0            # index into _nav_seqs
        self.reached = []            # seqs reached during the flight

    def _ms(self):
        return int((time.time() - self.start) * 1000)

    def _base_mode(self):
        base = (mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED
                | mavlink.MAV_MODE_FLAG_MANUAL_INPUT_ENABLED)
        if self.armed:
            base |= mavlink.MAV_MODE_FLAG_SAFETY_ARMED
        if self.flying:
            base |= mavlink.MAV_MODE_FLAG_AUTO_ENABLED
        return base

    # --- outbound telemetry ------------------------------------------------
    def send_heartbeat(self):
        self.mav.heartbeat_send(
            self.vehicle_type, self.autopilot, self._base_mode(),
            self.custom_mode,
            mavlink.MAV_STATE_ACTIVE if self.armed else mavlink.MAV_STATE_STANDBY)

    def send_telemetry(self):
        ms = self._ms()
        t = time.time() - self.start

        sensors = (mavlink.MAV_SYS_STATUS_SENSOR_3D_GYRO
                   | mavlink.MAV_SYS_STATUS_SENSOR_3D_ACCEL
                   | mavlink.MAV_SYS_STATUS_SENSOR_3D_MAG
                   | mavlink.MAV_SYS_STATUS_SENSOR_ABSOLUTE_PRESSURE
                   | mavlink.MAV_SYS_STATUS_SENSOR_GPS
                   | mavlink.MAV_SYS_STATUS_AHRS
                   | mavlink.MAV_SYS_STATUS_PREARM_CHECK)
        self.mav.sys_status_send(
            sensors, sensors, sensors, 250, 12600, -1, 87, 0, 0, 0, 0, 0, 0)

        self.mav.gps_raw_int_send(
            ms * 1000, 3, int(self.lat * 1e7), int(self.lon * 1e7),
            int(self.alt * 1000), 120, 120, 0, 0, 14)

        # BATTERY_STATUS drives QGC's battery indicator (SYS_STATUS alone does
        # not create a battery group). Positional args only: keyword names and
        # trailing optional args vary between pymavlink versions.
        try:
            voltages = [12600] + [65535] * 9
            self.mav.battery_status_send(
                0, mavlink.MAV_BATTERY_FUNCTION_ALL, mavlink.MAV_BATTERY_TYPE_LIPO,
                2500, voltages, 250, 1500, 15, 87)
        except Exception:
            pass  # battery indicator simply stays hidden on incompatible pymavlink

        rel_alt = int((self.alt - self.args.alt + (5000 if self.flying else 0)))
        self.mav.global_position_int_send(
            ms, int(self.lat * 1e7), int(self.lon * 1e7),
            int(self.alt * 1000), rel_alt,
            0, 0, 0, int((math.degrees(t) % 360) * 100))

        self.mav.attitude_send(
            ms, 0.02 * math.sin(t), 0.02 * math.cos(t), (t * 0.1) % (2 * math.pi),
            0.0, 0.0, 0.0)

        speed = self.args.speed if self.flying else 0.0
        self.mav.vfr_hud_send(speed, speed, int((math.degrees(t) % 360)), 50 if self.flying else 0,
                              self.alt, 0.0)

        if self.flying:
            self.mav.mission_current_send(self._current_seq())

    def send_home(self):
        # QGC's Plan view will not let you insert takeoff/waypoints until a home
        # position is known (MissionController::homePositionSet), so publish it.
        self.mav.home_position_send(
            int(self.args.lat * 1e7), int(self.args.lon * 1e7), int(self.args.alt * 1000),
            0.0, 0.0, 0.0, [1.0, 0.0, 0.0, 0.0], 0.0, 0.0, 0.0)

    # --- mission upload / download ----------------------------------------
    def _current_seq(self):
        if 0 <= self._nav_idx < len(self._nav_seqs):
            return self._nav_seqs[self._nav_idx]
        return 0

    def _store_mission(self, items):
        self.mission = items
        self._nav_seqs = [it["seq"] for it in items
                          if it["command"] in _NAV_COMMANDS
                          and not (it["x"] == 0 and it["y"] == 0)]
        self._nav_idx = 0
        self.reached = []
        self.mission_complete = False
        self.flying = False
        print("mission stored: %d items, %d nav waypoints" % (len(items), len(self._nav_seqs)))

    def handle_mission(self, msg):
        mtype = msg.get_type()

        if mtype == "MISSION_REQUEST_LIST":
            self.mav.mission_count_send(self.gcs_sys, self.gcs_comp, len(self.mission))

        elif mtype in ("MISSION_REQUEST_INT", "MISSION_REQUEST"):
            # Download: GCS is asking us for item <seq>.
            seq = msg.seq
            if seq < len(self.mission):
                it = self.mission[seq]
                self.mav.mission_item_int_send(
                    self.gcs_sys, self.gcs_comp, it["seq"], it["frame"], it["command"],
                    it["current"], it["autocontinue"], it["param1"], it["param2"],
                    it["param3"], it["param4"], it["x"], it["y"], it["z"])

        elif mtype == "MISSION_COUNT":
            # Upload: GCS will send <count> items.
            self._upload_count = msg.count
            self._upload_items = {}
            if msg.count == 0:
                self._store_mission([])
                self.mav.mission_ack_send(self.gcs_sys, self.gcs_comp, mavlink.MAV_MISSION_ACCEPTED)
            else:
                self.mav.mission_request_int_send(self.gcs_sys, self.gcs_comp, 0)

        elif mtype in ("MISSION_ITEM_INT", "MISSION_ITEM"):
            item = {
                "seq": msg.seq, "frame": msg.frame, "command": msg.command,
                "current": msg.current, "autocontinue": msg.autocontinue,
                "param1": msg.param1, "param2": msg.param2, "param3": msg.param3,
                "param4": msg.param4, "x": msg.x, "y": msg.y, "z": msg.z,
            }
            self._upload_items[msg.seq] = item
            if msg.seq + 1 < self._upload_count:
                self.mav.mission_request_int_send(self.gcs_sys, self.gcs_comp, msg.seq + 1)
            else:
                ordered = [self._upload_items[s] for s in sorted(self._upload_items)]
                self._store_mission(ordered)
                self.mav.mission_ack_send(self.gcs_sys, self.gcs_comp, mavlink.MAV_MISSION_ACCEPTED)

        elif mtype == "MISSION_CLEAR_ALL":
            self._store_mission([])
            self.mav.mission_ack_send(self.gcs_sys, self.gcs_comp, mavlink.MAV_MISSION_ACCEPTED)

        elif mtype == "MISSION_SET_CURRENT":
            self._nav_idx = next((i for i, s in enumerate(self._nav_seqs) if s == msg.seq), self._nav_idx)
            self.mav.mission_current_send(self._current_seq())

    # --- mission execution -------------------------------------------------
    def start_mission(self):
        if not self._nav_seqs:
            print("start requested but no nav waypoints")
            return
        self.armed = True
        self.flying = True
        self.mission_complete = False
        self._nav_idx = 0
        self.reached = []
        print("MISSION START: flying %d waypoints" % len(self._nav_seqs))

    def _target_item(self):
        return self.mission[self._nav_seqs[self._nav_idx]]

    def update_flight(self, dt):
        if not self.flying or self._nav_idx >= len(self._nav_seqs):
            return
        it = self._target_item()
        tlat, tlon, talt = it["x"] / 1e7, it["y"] / 1e7, it["z"]
        dist = _distance_m(self.lat, self.lon, tlat, tlon)
        step = max(self.args.speed * dt, dist * 0.3, 5.0)
        if dist <= step:
            self.lat, self.lon, self.alt = tlat, tlon, (talt if talt > 0 else self.alt)
            seq = self._nav_seqs[self._nav_idx]
            self.reached.append(seq)
            self.mav.mission_item_reached_send(seq)
            print("REACHED waypoint seq=%d (%d/%d)" % (seq, self._nav_idx + 1, len(self._nav_seqs)))
            self._nav_idx += 1
            if self._nav_idx >= len(self._nav_seqs):
                self._complete_mission()
            else:
                self.mav.mission_current_send(self._current_seq())
        else:
            f = step / dist
            self.lat += (tlat - self.lat) * f
            self.lon += (tlon - self.lon) * f
            self.alt += ((talt if talt > 0 else self.alt) - self.alt) * f

    def _complete_mission(self):
        self.flying = False
        self.mission_complete = True
        self.mav.statustext_send(mavlink.MAV_SEVERITY_INFO, b"Mission complete")
        print("MISSION COMPLETE: %d/%d waypoints reached" % (len(self.reached), len(self._nav_seqs)))
        if self.args.results_file:
            summary = {
                "completed": True,
                "waypoints_total": len(self._nav_seqs),
                "waypoints_reached": self.reached,
                "duration_s": round(time.time() - self.start, 1),
                "final_lat": self.lat,
                "final_lon": self.lon,
            }
            try:
                with open(self.args.results_file, "w") as fh:
                    json.dump(summary, fh, indent=2)
                print("results written to %s" % self.args.results_file)
            except OSError as exc:
                print("could not write results: %s" % exc)

    # --- generic inbound request handling ---------------------------------
    def handle(self, msg):
        self.gcs_sys = msg.get_srcSystem()
        self.gcs_comp = msg.get_srcComponent()
        mtype = msg.get_type()

        if mtype.startswith("MISSION_"):
            self.handle_mission(msg)

        elif mtype == "PARAM_REQUEST_LIST":
            for i, name in enumerate(self.param_ids):
                self.mav.param_value_send(
                    name.encode(), float(self.params[name]),
                    mavlink.MAV_PARAM_TYPE_REAL32, len(self.param_ids), i)

        elif mtype == "PARAM_REQUEST_READ":
            name = msg.param_id
            idx = msg.param_index
            if 0 <= idx < len(self.param_ids):
                name = self.param_ids[idx]
            else:
                idx = self.param_ids.index(name) if name in self.param_ids else -1
            if idx >= 0:
                self.mav.param_value_send(
                    name.encode(), float(self.params[name]),
                    mavlink.MAV_PARAM_TYPE_REAL32, len(self.param_ids), idx)

        elif mtype == "PARAM_SET":
            name = msg.param_id
            if name in self.params:
                self.params[name] = msg.param_value
                idx = self.param_ids.index(name)
                self.mav.param_value_send(
                    name.encode(), float(self.params[name]),
                    mavlink.MAV_PARAM_TYPE_REAL32, len(self.param_ids), idx)

        elif mtype in ("COMMAND_LONG", "COMMAND_INT"):
            cmd = msg.command
            if cmd == mavlink.MAV_CMD_COMPONENT_ARM_DISARM:
                self.armed = msg.param1 >= 0.5
                print("ARMED" if self.armed else "DISARMED")
            elif cmd == mavlink.MAV_CMD_DO_SET_MODE:
                self.custom_mode = int(msg.param2)
            elif cmd == mavlink.MAV_CMD_MISSION_START:
                self.start_mission()
            elif cmd == mavlink.MAV_CMD_GET_HOME_POSITION:
                self.send_home()
            self.mav.command_ack_send(cmd, mavlink.MAV_RESULT_ACCEPTED)
            if cmd == mavlink.MAV_CMD_REQUEST_MESSAGE and int(msg.param1) == mavlink.MAVLINK_MSG_ID_AUTOPILOT_VERSION:
                self.send_autopilot_version()

    def send_autopilot_version(self):
        caps = (mavlink.MAV_PROTOCOL_CAPABILITY_MISSION_INT
                | mavlink.MAV_PROTOCOL_CAPABILITY_PARAM_FLOAT
                | mavlink.MAV_PROTOCOL_CAPABILITY_MAVLINK2)
        self.mav.autopilot_version_send(
            caps, 0, 0, 0, 0, [0] * 8, [0] * 8, [0] * 8, 0, 0, 0, [0] * 18)

    # --- main loop ---------------------------------------------------------
    def run(self):
        print("Simulating %s %s (sysid %d) -> %s%s"
              % (self.args.autopilot, self.args.type, self.args.sysid,
                 self.args.connection, " [auto-fly]" if self.args.auto_fly else ""))
        print("Ensure QGC 'Auto Connect: UDP' is enabled (default). Ctrl-C to stop.")
        last_hb = last_tlm = last_home = 0.0
        last_flight = time.time()
        hb_interval = 1.0
        tlm_interval = 1.0 / self.args.rate
        while True:
            now = time.time()
            if now - last_hb >= hb_interval:
                self.send_heartbeat()
                last_hb = now
            if now - last_home >= 2.0:
                try:
                    self.send_home()
                except Exception as exc:
                    print("home send error: %s" % exc)
                last_home = now
            if now - last_tlm >= tlm_interval:
                try:
                    self.send_telemetry()
                except Exception as exc:  # keep heartbeats going across pymavlink quirks
                    print("telemetry send error: %s" % exc)
                last_tlm = now

            self.update_flight(now - last_flight)
            last_flight = now

            # Auto-fly: begin as soon as a fresh mission has been uploaded.
            if (self.args.auto_fly and self._nav_seqs and not self.flying
                    and not self.mission_complete):
                self.start_mission()

            msg = self.master.recv_match(blocking=False)
            while msg is not None:
                if msg.get_type() != "BAD_DATA":
                    self.handle(msg)
                msg = self.master.recv_match(blocking=False)
            time.sleep(0.01)


def parse_args():
    p = argparse.ArgumentParser(description="MAVLink vehicle simulator for QGroundControl.")
    p.add_argument("--connection", default="udpout:127.0.0.1:14550",
                   help="MAVLink connection string (default: udpout:127.0.0.1:14550)")
    p.add_argument("--autopilot", choices=_AUTOPILOTS.keys(), default="generic")
    p.add_argument("--type", choices=_TYPES.keys(), default="quad")
    p.add_argument("--sysid", type=int, default=1)
    p.add_argument("--rate", type=float, default=5.0, help="Telemetry rate in Hz (default: 5)")
    p.add_argument("--speed", type=float, default=25.0, help="Cruise speed in m/s while flying")
    p.add_argument("--lat", type=float, default=48.8566, help="Start latitude (default: Paris)")
    p.add_argument("--lon", type=float, default=2.3522, help="Start longitude (default: Paris)")
    p.add_argument("--alt", type=float, default=35.0, help="Start altitude (m MSL)")
    p.add_argument("--auto-fly", action="store_true",
                   help="Automatically fly a mission once QGC uploads one")
    p.add_argument("--results-file", default="",
                   help="Write a JSON mission summary here on completion")
    p.add_argument("--no-move", action="store_true", help="(reserved) keep vehicle stationary")
    return p.parse_args()


def main():
    args = parse_args()
    vehicle = FakeVehicle(args)
    try:
        vehicle.run()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
