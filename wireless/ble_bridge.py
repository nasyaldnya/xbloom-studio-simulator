"""
Virtual BLE Controller and UART2 Bridge for xBloom J15.
Exposes GATT Service 0000e0ff-3c17-d293-8e48-14fe2e4da212 (FFE1 Write, FFE2 Notify)
and provides deterministic frame serialization/parsing with Kermit CRC-16.
"""

import struct
import json
import time
from typing import List, Tuple, Optional, Callable, Dict, Any


def crc16_kermit(data: bytes) -> int:
    """CRC-16 Kermit (reflected, poly 0x8408)."""
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0x8408
            else:
                crc >>= 1
    return crc


OPCODE_MAP = {
    0x1FA4: ("CMD_HANDSHAKE_8100", "Handshake / Protocol Version Query"),
    0x1F4A: ("CMD_SET_TEMP_UNIT_8010", "Set Temperature Unit (0=F, 1=C)"),
    0x119C: ("CMD_SET_WATER_SRC_4508", "Set Water Source (0=Tank, 1=Plumbed)"),
    0x1F4B: ("NOTIFY_MACHINE_AWAKE_8011", "Machine Awake / Not Sleeping Broadcast"),
    0x1F49: ("NOTIFY_MACHINE_SLEEP_8009", "Machine Standby / Sleeping Broadcast"),
    0x1F56: ("CMD_RETURN_HOME_8022", "Confirm / Return to Home Screen"),
    0x1F57: ("NOTIFY_SCREEN_STATE_8023", "Asynchronous Screen State Broadcast"),
    0x9E49: ("NOTIFY_MACHINE_INFO_40521", "Machine Status & Telemetry Broadcast"),
}


class BlePacket:
    """Represents a validated or raw BLE Wire Protocol packet."""
    def __init__(
        self,
        dev_type: int,
        func_type: int,
        cmd_id: int,
        status: int,
        payload: bytes,
        raw: bytes,
        direction: str = "RX",
        timestamp_ms: int = 0,
        crc_valid: bool = True
    ):
        self.dev_type = dev_type
        self.func_type = func_type
        self.cmd_id = cmd_id
        self.status = status
        self.payload = payload
        self.raw = raw
        self.direction = direction
        self.timestamp_ms = timestamp_ms
        self.crc_valid = crc_valid

        opcode_info = OPCODE_MAP.get(cmd_id, (f"CMD_UNKNOWN_0x{cmd_id:04X}", f"Opcode 0x{cmd_id:04X}"))
        self.opcode_name = opcode_info[0]
        self.opcode_desc = opcode_info[1]
        self.decoded_details = self._decode_payload()

    def _decode_payload(self) -> Dict[str, Any]:
        details: Dict[str, Any] = {}
        if self.cmd_id == 0x1F4A:  # 8010
            if len(self.payload) >= 4:
                val = struct.unpack_from('<I', self.payload, 0)[0]
                details["unit"] = "CELSIUS" if val == 1 else "FAHRENHEIT"
                details["unit_raw"] = val
        elif self.cmd_id == 0x119C:  # 4508
            if len(self.payload) >= 4:
                val = struct.unpack_from('<I', self.payload, 0)[0]
                details["source"] = "PLUMBED" if val == 1 else "TANK"
                details["source_raw"] = val
        elif self.cmd_id == 0x1F57:  # 8023
            if len(self.payload) >= 4:
                scr = struct.unpack_from('<I', self.payload, 0)[0]
                details["active_screen"] = scr
        elif self.cmd_id == 0x9E49:  # 40521
            details["telemetry_len"] = len(self.payload)
            if len(self.payload) >= 8:
                details["header_data"] = self.payload[:8].hex()
        return details

    def to_dict(self) -> Dict[str, Any]:
        return {
            "direction": self.direction,
            "timestamp_ms": self.timestamp_ms,
            "dev_type": hex(self.dev_type),
            "func_type": hex(self.func_type),
            "cmd_id": hex(self.cmd_id),
            "cmd_name": self.opcode_name,
            "description": self.opcode_desc,
            "status": hex(self.status),
            "payload_hex": self.payload.hex(),
            "raw_hex": self.raw.hex(),
            "crc_valid": self.crc_valid,
            "decoded": self.decoded_details,
        }

    def __repr__(self):
        return (
            f"<{self.direction} t={self.timestamp_ms}ms {self.opcode_name} "
            f"status=0x{self.status:02X} payload={self.payload.hex()}>"
        )


class BleBridge:
    """
    Virtual Wireless Controller Bridge.
    Connects between companion software and the emulated M480 MCU UART2 interface.
    Adheres strictly to the 10-byte header xBloom BLE Wire Protocol Specification.
    """
    SERVICE_UUID = "0000e0ff-3c17-d293-8e48-14fe2e4da212"
    CHAR_WRITE_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"
    CHAR_NOTIFY_UUID = "0000ffe2-0000-1000-8000-00805f9b34fb"

    def __init__(self, uart2_peripheral: Any):
        self.uart2 = uart2_peripheral
        self.rx_stream = bytearray()
        self.received_packets: List[BlePacket] = []
        self.packet_log: List[BlePacket] = []
        self.packet_callbacks: List[Callable[[BlePacket], None]] = []
        self.get_virtual_time_ms: Callable[[], int] = lambda: 0

        # Connect UART2 TX output to bridge
        self.uart2.on_tx_byte = self._on_uart_tx_byte

    def reset(self):
        self.rx_stream.clear()
        self.received_packets.clear()
        self.packet_log.clear()

    @staticmethod
    def build_frame(cmd_id: int, payload: bytes = b'', is_client: bool = True) -> bytes:
        """
        Build a complete 0x58 frame adhering to the 10-byte header specification:
        Byte 0: 0x58 (Header magic)
        Byte 1: 0x01 (Client) / 0x02 (Machine)
        Byte 2: 0x01 (Std command) / 0x07 (Telemetry)
        Bytes 3..4: cmd_id (uint16_t LE)
        Bytes 5..8: total_length (uint32_t LE, 12 + payload_len)
        Byte 9: 0x01 (Status request) / 0xC1 (Status success)
        Bytes 10..N-3: payload
        Bytes N-2..N-1: CRC-16 Kermit LE
        """
        dev_type = 0x01 if is_client else 0x02
        func_type = 0x01 if is_client else 0x07
        status_code = 0x01 if is_client else 0xC1
        total_len = 12 + len(payload)
        header = struct.pack('<BBBHIB', 0x58, dev_type, func_type, cmd_id, total_len, status_code) + payload
        crc = crc16_kermit(header)
        return header + struct.pack('<H', crc)

    def write_ffe1(self, data: bytes):
        """Companion app writes to FFE1 characteristic -> forwarded to MCU UART2."""
        # Log outgoing packet if it forms a frame
        if len(data) >= 12 and data[0] == 0x58:
            cmd_id = struct.unpack_from('<H', data, 3)[0]
            status = data[9]
            total_len = struct.unpack_from('<I', data, 5)[0]
            payload = data[10:-2] if len(data) >= total_len else b''
            pkt = BlePacket(
                dev_type=data[1],
                func_type=data[2],
                cmd_id=cmd_id,
                status=status,
                payload=payload,
                raw=data,
                direction="TX",
                timestamp_ms=self.get_virtual_time_ms(),
                crc_valid=(len(data) == total_len and crc16_kermit(data[:-2]) == int.from_bytes(data[-2:], "little"))
            )
            self.packet_log.append(pkt)
            if len(self.packet_log) > 200:
                self.packet_log.pop(0)

        self.uart2.inject_rx_bytes(data)

    def send_command(self, cmd_id: int, payload: bytes = b''):
        """Build and send a command packet to the virtual MCU."""
        frame = self.build_frame(cmd_id, payload, is_client=True)
        self.write_ffe1(frame)

    def send_handshake(self):
        """Send Handshake 8100 (Opcode 0x1FA4)."""
        self.send_command(8100, struct.pack("<II",185,1))

    def send_temp_unit_change(self, celsius: bool):
        """
        Send Temperature Unit Change command:
        Command ID: 0x1F4A (Vendor BLE opcode 8010)
        Payload: 01 00 00 00 for Celsius, 00 00 00 00 for Fahrenheit
        """
        payload = struct.pack('<I', 1 if celsius else 0)
        self.send_command(0x1F4A, payload)

    def send_back_to_home(self):
        """
        Send Return-to-Home / Confirm command:
        Command ID: 0x1F56 (Vendor BLE opcode 8022)
        """
        self.send_command(0x1F56, b'')

    def send_water_source_change(self, plumbed: bool):
        """
        Send Water Source Change command:
        Command ID: 0x119C (Vendor BLE opcode 4508)
        Payload: 01 00 00 00 for Plumbed, 00 00 00 00 for Tank
        """
        payload = struct.pack('<I', 1 if plumbed else 0)
        self.send_command(0x119C, payload)

    def _on_uart_tx_byte(self, byte_val: int):
        self.rx_stream.append(byte_val & 0xFF)
        self._parse_rx_stream()

    def _parse_rx_stream(self):
        while len(self.rx_stream) >= 12:
            # Look for sync byte 0x58
            if self.rx_stream[0] != 0x58:
                self.rx_stream.pop(0)
                continue

            # Check total frame length from bytes 5..8 (uint32_t LE)
            total_frame_len = struct.unpack_from('<I', self.rx_stream, 5)[0]
            if total_frame_len < 12 or total_frame_len > 1024:
                # Invalid length, discard 0x58 byte
                self.rx_stream.pop(0)
                continue

            if len(self.rx_stream) < total_frame_len:
                # Frame incomplete, wait for more bytes
                break

            frame_bytes = bytes(self.rx_stream[:total_frame_len])
            header_and_payload = frame_bytes[:-2]
            expected_crc = struct.unpack_from('<H', frame_bytes, total_frame_len - 2)[0]
            actual_crc = crc16_kermit(header_and_payload)

            if expected_crc == actual_crc:
                dev_type = frame_bytes[1]
                func_type = frame_bytes[2]
                cmd_id = struct.unpack_from('<H', frame_bytes, 3)[0]
                status = frame_bytes[9]
                payload = frame_bytes[10:total_frame_len - 2]
                pkt = BlePacket(
                    dev_type=dev_type,
                    func_type=func_type,
                    cmd_id=cmd_id,
                    status=status,
                    payload=payload,
                    raw=frame_bytes,
                    direction="RX",
                    timestamp_ms=self.get_virtual_time_ms(),
                    crc_valid=True
                )
                self.received_packets.append(pkt)
                self.packet_log.append(pkt)
                if len(self.packet_log) > 200:
                    self.packet_log.pop(0)
                for cb in self.packet_callbacks:
                    cb(pkt)
                del self.rx_stream[:total_frame_len]
            else:
                # CRC mismatch, discard sync byte and search next
                self.rx_stream.pop(0)

    def export_session_json(self) -> str:
        """Export all logged packets to a JSON formatted string."""
        data = [pkt.to_dict() for pkt in self.packet_log]
        return json.dumps(data, indent=2)
