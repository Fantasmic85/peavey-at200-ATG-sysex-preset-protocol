#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ATGMaster Controller — Transport Module (transport.py)
Handles native MIDI (Mido) and raw Serial (PySerial) communication
with the guitar and the Arduino StrapBox hardware.
All comments, docstrings, and symbols are strictly in English.
"""

import re
import time
from typing import List, Dict, Any, Tuple, Optional

import serial
from serial.tools import list_ports

try:
    import mido
    MIDO_AVAILABLE = True
except ImportError:
    MIDO_AVAILABLE = False

from core import (
    CONN_STANDALONE,
    CONN_ARDUINO,
    CONN_MIDI_IFACE
)

# Hardware SysEx control commands
CMD_FLASH_PRESET_UNLOCK = bytes([0xF0, 0x00, 0x01, 0x26, 0x00, 0x0E, 0xF7])
CMD_FLASH_PRESET_COMMIT = bytes([0xF0, 0x00, 0x01, 0x26, 0x00, 0x16, 0xF7])

# StrapBox handshake constants (bit 7 = 1 avoids collision with MIDI 7-bit data)
STRAPBOX_PING_BYTE = b"\xEC"
STRAPBOX_ACK_PACKET = b"\xF0\x7D\x53\x42\xF7"

# Virtual / OS synth MIDI ports to ignore during auto-detection
IGNORED_MIDI_KEYWORDS = (
    "through", "timidity", "loop", "rtp",
    "wavetable", "microsoft gs"
)

# Common USB-to-Serial / Arduino Vendor IDs (Uno, Nano, Pro Mini, CH340, FTDI, CP210x, Prolific)
KNOWN_ARDUINO_VIDS = {
    0x2341,  # Arduino SA
    0x2A03,  # Arduino.org
    0x1A86,  # WCH / QinHeng (CH340 / CH341 / CH343)
    0x0403,  # FTDI (FT232RL)
    0x10C4,  # Silicon Labs (CP2102 / CP2104)
    0x067B,  # Prolific (PL2303)
    0x1B4F,  # SparkFun
    0x239A,  # Adafruit
}


class HardwareTransport:
    """Manages active hardware communication channels (MIDI or Serial)."""

    def __init__(self) -> None:
        self.conn_type: str = CONN_STANDALONE
        self.status_message: str = "Standalone Mode"
        self.status_color: str = "#bdc3c7"
        self.serial_conn: Optional[serial.Serial] = None
        self.midi_out = None
        self.midi_in = None
        self.guitar_online: bool = False

        self.available_midi_outs: List[str] = []
        self.available_midi_ins: List[str] = []
        self.selected_midi_out: Optional[str] = None
        self.selected_midi_in: Optional[str] = None

    def close(self) -> None:
        """Closes all active serial and MIDI connections."""
        if self.serial_conn and self.serial_conn.is_open:
            try:
                self.serial_conn.close()
            except Exception as err:
                print(f"[Transport] Error closing serial port: {err}")
        self.serial_conn = None

        if self.midi_out:
            try:
                self.midi_out.close()
            except Exception as err:
                print(f"[Transport] Error closing MIDI output: {err}")
        self.midi_out = None

        if self.midi_in:
            try:
                self.midi_in.close()
            except Exception as err:
                print(f"[Transport] Error closing MIDI input: {err}")
        self.midi_in = None

        self.conn_type = CONN_STANDALONE
        self.guitar_online = False
        self.selected_midi_out = None
        self.selected_midi_in = None
        self.status_message = "Standalone Mode"
        self.status_color = "#bdc3c7"

    # --------------------------------------------------------------------------
    # MIDI ENUMERATION & PAIRING
    # --------------------------------------------------------------------------
    def get_midi_ports(self) -> Tuple[List[str], List[str]]:
        """Returns filtered lists of real MIDI output and input port names."""
        if not MIDO_AVAILABLE:
            return [], []

        try:
            out_ports = [
                p for p in mido.get_output_names()
                if not any(k in p.lower() for k in IGNORED_MIDI_KEYWORDS)
            ]
            in_ports = [
                p for p in mido.get_input_names()
                if not any(k in p.lower() for k in IGNORED_MIDI_KEYWORDS)
            ]
            return out_ports, in_ports
        except Exception as err:
            print(f"[Transport] MIDI enumeration warning: {err}")
            return [], []

    @staticmethod
    def _normalize_midi_name(name: str) -> str:
        """Normalizes Windows/Linux/macOS MIDI port names for IN/OUT matching."""
        cleaned = name.lower()
        cleaned = re.sub(r"\bmidi(in|out)\d*\b", "", cleaned)
        cleaned = re.sub(r"[^a-z0-9]+", " ", cleaned).strip()
        cleaned = re.sub(r"\s+\d+$", "", cleaned).strip()
        return cleaned

    def match_input_port(self, out_port: str, in_ports: List[str]) -> Optional[str]:
        """Finds the MIDI input port belonging to the same device as out_port."""
        if not in_ports:
            return None

        if out_port in in_ports:
            return out_port

        norm_out = self._normalize_midi_name(out_port)
        for p_in in in_ports:
            if self._normalize_midi_name(p_in) == norm_out:
                return p_in

        generic = {"midi", "in", "out", "port", "usb", "interface", "device", "audio"}
        out_tokens = set(norm_out.split()) - generic
        best_port = None
        best_score = 0
        for p_in in in_ports:
            in_tokens = set(self._normalize_midi_name(p_in).split()) - generic
            score = len(out_tokens & in_tokens)
            if score > best_score:
                best_score = score
                best_port = p_in

        if best_score > 0:
            return best_port

        if len(in_ports) == 1:
            return in_ports[0]

        return None

    # --------------------------------------------------------------------------
    # EXPLICIT & AUTOMATIC CONNECTION ENGINE
    # --------------------------------------------------------------------------
    def connect_midi(
        self,
        out_port: str,
        in_port: Optional[str] = None,
        send_only: bool = False
    ) -> Tuple[str, str, str]:
        """Explicitly connects to a chosen MIDI interface (bidirectional or send-only)."""
        self.close()
        self.available_midi_outs, self.available_midi_ins = self.get_midi_ports()

        if not MIDO_AVAILABLE or not out_port:
            return self.conn_type, self.status_message, self.status_color

        try:
            self.midi_out = mido.open_output(out_port)
            self.selected_midi_out = out_port

            if not send_only:
                chosen_in = in_port if in_port else self.match_input_port(out_port, self.available_midi_ins)
                if chosen_in:
                    self.midi_in = mido.open_input(chosen_in)
                    self.selected_midi_in = chosen_in

            self.conn_type = CONN_MIDI_IFACE

            if send_only:
                self.guitar_online = False
                self.status_message = f"MIDI Controller (Send Only)"
                self.status_color = "#f39c12"
            elif self.ping_guitar(timeout=0.3, close_on_success=False):
                self.guitar_online = True
                self.status_message = "AT-200 Connected"
                self.status_color = "#2ecc71"
            else:
                self.guitar_online = False
                self.status_message = "MIDI Ready (Guitar Offline)"
                self.status_color = "#f39c12"

            return self.conn_type, self.status_message, self.status_color

        except Exception as err:
            print(f"[Transport] Failed to open MIDI port {out_port}: {err}")
            self.close()
            return self.conn_type, self.status_message, self.status_color

    def connect_strapbox(self) -> bool:
        """Scans serial ports and connects to an Arduino StrapBox via 0xEC handshake."""
        ignored_serial_desc = ("bluetooth", "debug", "modem", "incoming")
        desc_keywords = (
            "arduino", "ch34", "ftdi", "cp210", "prolific",
            "usb-serial", "usb serial", "usb-to-serial",
            "dispositivo série usb", "dispositivo serial usb"
        )

        ports = sorted(
            list_ports.comports(),
            key=lambda p: 0 if getattr(p, "vid", None) in KNOWN_ARDUINO_VIDS else 1
        )

        for port in ports:
            dev = port.device.lower()
            desc = (port.description or "").lower()
            vid = getattr(port, "vid", None)

            if any(bad in dev or bad in desc for bad in ignored_serial_desc):
                continue

            is_known_vid = vid in KNOWN_ARDUINO_VIDS
            is_known_desc = any(k in desc for k in desc_keywords)
            is_nix_usb = any(k in dev for k in ("ttyusb", "ttyacm", "usbserial", "usbmodem"))

            if not (is_known_vid or is_known_desc or is_nix_usb):
                continue

            ser = None
            try:
                dev_path = port.device.replace("/dev/tty.", "/dev/cu.")
                ser = serial.Serial(dev_path, baudrate=31250, timeout=0.2)

                # Wait briefly for bootloader, then poll up to 5.0s (covers Uno, Nano Old Bootloader, Pro Mini)
                time.sleep(0.8)
                ser.reset_input_buffer()

                t_start = time.time()
                strapbox_ok = False
                rx_buffer = bytearray()
                while time.time() - t_start < 5.0:
                    ser.write(STRAPBOX_PING_BYTE)
                    ser.flush()
                    time.sleep(0.15)
                    chunk = ser.read(ser.in_waiting or 5)
                    if chunk:
                        rx_buffer.extend(chunk)
                    if STRAPBOX_ACK_PACKET in rx_buffer:
                        strapbox_ok = True
                        break

                if strapbox_ok:
                    self.serial_conn = ser
                    self.conn_type = CONN_ARDUINO
                    self.guitar_online = False
                    self.status_message = f"StrapBox"
                    self.status_color = "#3498db"
                    return True

                ser.close()
            except Exception as serial_err:
                print(f"[Transport] Serial port warning on {port.device}: {serial_err}")
                if ser and ser.is_open:
                    ser.close()

        return False

    def detect_hardware(
        self,
        preferred_out: str = "",
        preferred_in: str = ""
    ) -> Tuple[str, str, str]:
        """
        Detects hardware in priority order:
        1. Bidirectional MIDI interface responding to AT-200 ping.
        2. Arduino StrapBox via Serial 0xEC handshake.
        3. Otherwise stays Standalone (preserving available_midi_outs for UI prompt).
        """
        self.close()
        self.available_midi_outs, self.available_midi_ins = self.get_midi_ports()

        # 1. Try MIDI interfaces (preferred port first, then all others)
        if MIDO_AVAILABLE and self.available_midi_outs:
            ordered_outs = list(self.available_midi_outs)
            if preferred_out in ordered_outs:
                ordered_outs.remove(preferred_out)
                ordered_outs.insert(0, preferred_out)

            for p_out in ordered_outs:
                try:
                    if p_out == preferred_out and preferred_in in self.available_midi_ins:
                        p_in = preferred_in
                    else:
                        p_in = self.match_input_port(p_out, self.available_midi_ins)

                    if not p_in:
                        continue

                    self.midi_out = mido.open_output(p_out)
                    self.midi_in = mido.open_input(p_in)
                    self.conn_type = CONN_MIDI_IFACE

                    if self.ping_guitar(timeout=0.25, close_on_success=False):
                        self.guitar_online = True
                        self.selected_midi_out = p_out
                        self.selected_midi_in = p_in
                        self.status_message = "AT-200 Connected"
                        self.status_color = "#2ecc71"
                        return self.conn_type, self.status_message, self.status_color

                    # No response on this port — close before trying next
                    self.close()
                except Exception as midi_err:
                    print(f"[Transport] Failed to probe MIDI port {p_out}: {midi_err}")
                    self.close()

        # 2. Attempt Arduino / StrapBox Serial connection
        if self.connect_strapbox():
            return self.conn_type, self.status_message, self.status_color

        # 3. Fallback to Standalone (UI can check available_midi_outs to prompt user)
        self.conn_type = CONN_STANDALONE
        self.guitar_online = False
        self.status_message = "Standalone Mode"
        self.status_color = "#bdc3c7"
        return self.conn_type, self.status_message, self.status_color

    # --------------------------------------------------------------------------
    # MIDI & SERIAL TRANSMISSION
    # --------------------------------------------------------------------------
    def send_cc(self, control: int, value: int) -> bool:
        """Sends a standard MIDI Control Change message."""
        if self.conn_type == CONN_STANDALONE:
            return False

        ctrl = control & 0x7F
        val = value & 0x7F

        if self.conn_type == CONN_MIDI_IFACE and self.midi_out:
            try:
                msg = mido.Message("control_change", channel=0, control=ctrl, value=val)
                self.midi_out.send(msg)
                return True
            except Exception as err:
                print(f"[Transport] MIDI CC error: {err}")
                return False

        if self.conn_type == CONN_ARDUINO and self.serial_conn and self.serial_conn.is_open:
            try:
                self.serial_conn.write(bytes([0xB0, ctrl, val]))
                return True
            except Exception as err:
                print(f"[Transport] Serial CC error: {err}")
                return False

        return False

    def send_pc(self, program: int) -> bool:
        """Sends a standard MIDI Program Change message."""
        if self.conn_type == CONN_STANDALONE:
            return False

        prog = program & 0x7F

        if self.conn_type == CONN_MIDI_IFACE and self.midi_out:
            try:
                msg = mido.Message("program_change", channel=0, program=prog)
                self.midi_out.send(msg)
                return True
            except Exception as err:
                print(f"[Transport] MIDI PC error: {err}")
                return False

        if self.conn_type == CONN_ARDUINO and self.serial_conn and self.serial_conn.is_open:
            try:
                self.serial_conn.write(bytes([0xC0, prog]))
                return True
            except Exception as err:
                print(f"[Transport] Serial PC error: {err}")
                return False

        return False

    def send_sysex(self, data_bytes: bytes) -> bool:
        """Transmits a SysEx stream to the target hardware."""
        if self.conn_type == CONN_STANDALONE or not data_bytes:
            return False

        if self.conn_type == CONN_MIDI_IFACE and self.midi_out:
            try:
                payload = list(data_bytes[1:-1])
                msg = mido.Message("sysex", data=payload)
                self.midi_out.send(msg)
                return True
            except Exception as err:
                print(f"[Transport] MIDI SysEx error: {err}")
                return False

        if self.conn_type == CONN_ARDUINO and self.serial_conn and self.serial_conn.is_open:
            try:
                self.serial_conn.write(data_bytes)
                self.serial_conn.flush()
                return True
            except Exception as err:
                print(f"[Transport] Serial SysEx error: {err}")
                return False

        return False

    def flash_preset_to_guitar(self, sysex_payload: bytes) -> bool:
        """
        Executes the three-phase hardware preset flash sequence:
        1. Flash Unlock Command (0x0E)
        2. Preset SysEx Payload (169 bytes)
        3. Flash Commit Command (0x16)
        """
        if self.conn_type == CONN_STANDALONE:
            return False

        try:
            self.send_sysex(CMD_FLASH_PRESET_UNLOCK)
            time.sleep(0.1)

            self.send_sysex(sysex_payload)
            time.sleep(0.1)

            self.send_sysex(CMD_FLASH_PRESET_COMMIT)
            time.sleep(0.5)
            return True
        except Exception as err:
            print(f"[Transport] Preset flash failed: {err}")
            return False

    def sync_strapbox_eeprom(
        self,
        patches_data: List[Dict[str, Any]],
        groups_data: List[Dict[str, Any]],
        index_map: Dict[str, int]
    ) -> bool:
        """
        Synchronizes preset names and performance group configurations
        into the Arduino StrapBox internal EEPROM storage.
        """
        if self.conn_type != CONN_ARDUINO or not self.serial_conn or not self.serial_conn.is_open:
            return False

        try:
            self.serial_conn.write(b"\xEE")
            time.sleep(0.05)

            payload_names = bytearray()
            for i in range(64):
                raw_name = patches_data[i].get("name", "EMPTY")[:10]
                payload_names.extend(raw_name.encode("ascii", errors="ignore").ljust(10, b" "))

            payload_groups = bytearray()
            for g in groups_data:
                g_name = g.get("name", "GROUP")[:10].encode("ascii", errors="ignore").ljust(10, b" ")
                slots_idx = []
                for s in g.get("slots", ["EMPTY"] * 4):
                    if isinstance(s, int):
                        slots_idx.append(s if 0 <= s < 64 else 0)
                    else:
                        slots_idx.append(index_map.get(str(s).lower(), 0))
                payload_groups.extend(g_name + bytes(slots_idx[:4]))

            def_val = groups_data[0].get("default_patch", "EMPTY")
            if isinstance(def_val, int) and 0 <= def_val < 64:
                def_byte = def_val
            else:
                def_byte = index_map.get(str(def_val).lower(), 0)

            full_payload = payload_names + payload_groups + bytes([def_byte])

            for byte_val in full_payload:
                self.serial_conn.write(bytes([byte_val]))
                time.sleep(0.004)

            self.serial_conn.flush()
            return True

        except Exception as err:
            print(f"[Transport] StrapBox EEPROM sync failed: {err}")
            return False

    def recall_all_presets_from_guitar(self, progress_callback=None) -> List[Dict[str, Any]]:
        """
        Executes the handshake sequence and downloads all 64 presets from the Peavey AT-200.
        Returns an empty list if cancelled or unavailable.
        """
        from core import unpack_sysex_preset_packet, create_empty_patch

        if self.conn_type != CONN_MIDI_IFACE or not self.midi_out or not self.midi_in:
            return []

        self.send_sysex(CMD_FLASH_PRESET_UNLOCK)
        time.sleep(0.08)

        handshake = [
            "F0 00 01 26 00 12 00 00 00 00 00 00 1C 00 00 03 40 F7",
            "F0 00 01 26 00 12 00 10 00 00 00 00 0C 00 20 01 40 F7",
            "F0 00 01 26 00 12 00 10 00 00 00 01 40 00 20 18 00 F7"
        ]
        for pkt in handshake:
            self.send_sysex(bytes.fromhex(pkt.replace(" ", "")))
            time.sleep(0.05)

        time.sleep(0.25)
        for _ in self.midi_in.iter_pending():
            pass

        recalled_patches = []
        cancelled = False

        for slot in range(64):
            for _ in self.midi_in.iter_pending():
                pass

            addr = (slot + 5) << 4
            msb = (addr >> 7) & 0x7F
            lsb = addr & 0x7F

            req = bytes([0xF0, 0x00, 0x01, 0x26, 0x00, 0x1D, 0x00, 0x00, msb, lsb, 0xF7])
            self.send_sysex(req)

            resp_packet = None
            t0 = time.time()
            while time.time() - t0 < 0.35:
                msg = self.midi_in.poll()
                if msg and msg.type == "sysex":
                    full = bytes([0xF0] + list(msg.data) + [0xF7])
                    if len(full) == 114 and len(full) > 5 and full[5] == 0x1F:
                        resp_packet = full
                        break
                time.sleep(0.003)

            if resp_packet:
                patch = unpack_sysex_preset_packet(resp_packet)
            else:
                patch = create_empty_patch(f"EMPTY {slot:02d}")

            recalled_patches.append(patch)

            if progress_callback and progress_callback(slot + 1, 64) is False:
                cancelled = True
                break

        self.send_sysex(CMD_FLASH_PRESET_COMMIT)
        time.sleep(0.05)

        return [] if cancelled else recalled_patches

    def upload_all_presets_to_guitar(self, patches: List[Dict[str, Any]], progress_callback=None) -> bool:
        """
        Writes all 64 presets to the Peavey AT-200 flash memory.
        Works via native MIDI interface and Arduino StrapBox.
        """
        from core import build_sysex_preset_packet

        if self.conn_type == CONN_STANDALONE:
            return False

        try:
            self.send_sysex(CMD_FLASH_PRESET_UNLOCK)
            time.sleep(0.12)

            cancelled = False
            for slot in range(64):
                patch_data = patches[slot] if slot < len(patches) else {}
                sysex_payload = build_sysex_preset_packet(slot, patch_data)

                self.send_sysex(sysex_payload)
                time.sleep(0.08)

                if progress_callback and progress_callback(slot + 1, 64) is False:
                    cancelled = True
                    break

            time.sleep(0.1)
            self.send_sysex(CMD_FLASH_PRESET_COMMIT)
            time.sleep(0.3)
            return not cancelled

        except Exception as err:
            print(f"[Transport] Bulk upload failed: {err}")
            return False

    def update_strapbox_single_name(self, slot_idx: int, name: str) -> bool:
        """
        Updates a single preset name in the StrapBox EEPROM (command 0xED).
        Transmits 12 bytes: [0xED, slot_id, 10 ASCII chars].
        """
        if self.conn_type != CONN_ARDUINO or not self.serial_conn or not self.serial_conn.is_open:
            return False

        try:
            clean_name = name[:10].encode("ascii", errors="ignore").ljust(10, b" ")
            slot_byte = slot_idx & 0x3F

            packet = bytes([0xED, slot_byte]) + clean_name

            self.serial_conn.write(packet)
            self.serial_conn.flush()
            return True
        except Exception as err:
            print(f"[Transport] Error updating name on StrapBox: {err}")
            return False

    def ping_guitar(self, timeout: float = 0.25, close_on_success: bool = True) -> bool:
        """
        Sends an Unlock probe (0x0E) to check if the guitar is powered and responding.
        Always sends Close Session (0x16) on timeout so a 1-way MIDI guitar never stays muted.
        """
        if self.conn_type != CONN_MIDI_IFACE or not self.midi_out or not self.midi_in:
            return False

        for _ in self.midi_in.iter_pending():
            pass

        self.send_sysex(CMD_FLASH_PRESET_UNLOCK)

        responded = False
        t0 = time.time()
        try:
            while time.time() - t0 < timeout:
                msg = self.midi_in.poll()
                if msg and msg.type == "sysex":
                    full = bytes([0xF0] + list(msg.data) + [0xF7])
                    if len(full) == 7 and full[5] == 0x0F:
                        responded = True
                        return True
                time.sleep(0.005)
            return False
        finally:
            if not responded or close_on_success:
                self.send_sysex(CMD_FLASH_PRESET_COMMIT)
                time.sleep(0.5 if responded else 0.05)