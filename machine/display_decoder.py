"""
Front-Panel Display Decoder for xBloom J15.
Decodes 37-byte segment/matrix frames transmitted to I2C2 slave 0x68.

Physical Hardware Architecture:
- I2C Slave Address: 0x68
- Frame Format: Command 0x80 followed by 36 data bytes
- Display Topology: 36 columns × 8 rows dot-matrix LED array (288 LEDs total)
- Column Mapping:
  * Columns 0..1: Margin / status indicators
  * Columns 2..12: Knob 1 Zone (Grind size / icon)
  * Columns 13..15: Spacer
  * Columns 16..24: Knob 2 Zone (Temperature / unit / heating indicator)
  * Columns 25..27: Spacer
  * Columns 28..35: Knob 3 Zone (Pour volume / confirmation prompt / flow)
  * Row 0: Top icon indicators (tank present, BLE connected, lock, etc.)
  * Rows 1..7: Main 7-row alphanumeric dot-matrix character rendering
"""

from typing import Dict, List, Optional, Tuple, Any
import time


class DisplayDecoder:
    """
    Decodes the 37-byte frame written to I2C2 slave 0x68 by LcdFlush.
    Provides 2D bit-matrix extraction, ASCII rendering, glyph recognition,
    and structured zone decoding.
    """
    def __init__(self):
        self.last_raw_frame: Optional[bytes] = None
        self.frame_count: int = 0
        self.temp_unit_celsius: bool = False
        self.temp_unit_fahrenheit: bool = False
        self.temp_display_val: Optional[int] = None
        self.is_blinking: bool = False
        self.detected_text: str = ""
        self.detected_unit: Optional[str] = None
        self.prompt_arrow_active: bool = False
        self.top_icons: Dict[str, bool] = {}
        self.history: List[Dict[str, Any]] = []

    def reset(self):
        self.last_raw_frame = None
        self.frame_count = 0
        self.temp_unit_celsius = False
        self.temp_unit_fahrenheit = False
        self.temp_display_val = None
        self.is_blinking = False
        self.detected_text = ""
        self.detected_unit = None
        self.prompt_arrow_active = False
        self.top_icons = {}
        self.history.clear()

    def update_frame(self, frame_bytes: bytes, virtual_time_ms: int = 0):
        """Update display state from a new 37-byte I2C frame."""
        if len(frame_bytes) < 37:
            return
        self.last_raw_frame = frame_bytes[:37]
        self.frame_count += 1
        self._decode(virtual_time_ms)

    def get_bitmap_2d(self) -> List[List[int]]:
        """
        Return an 8-row by 36-column integer grid (0 or 1).
        grid[row][col] where row is 0..7 and col is 0..35.
        """
        if not self.last_raw_frame:
            return [[0] * 36 for _ in range(8)]
        cols = self.last_raw_frame[1:37]
        grid = []
        for row in range(8):
            row_bits = [(cols[c] >> row) & 1 for c in range(36)]
            grid.append(row_bits)
        return grid

    def get_ascii_render(self) -> str:
        """Render the 36x8 display grid as ASCII art."""
        grid = self.get_bitmap_2d()
        lines = []
        for r, row in enumerate(grid):
            line_str = "".join("#" if bit else "." for bit in row)
            lines.append(f"[{r}] |{line_str}|")
        return "\n".join(lines)

    def _decode(self, virtual_time_ms: int = 0):
        if not self.last_raw_frame:
            return

        cols = self.last_raw_frame[1:37]

        # 1. Top row icons (Row 0)
        self.top_icons = {
            "ble_status": bool(cols[3] & 1 or cols[4] & 1),
            "system_status": bool(cols[34] & 1 or cols[35] & 1),
        }

        # 2. Check for Confirmation Prompt Arrow (columns 30..34)
        # Arrow patterns across row-shift phases:
        # Phase A: col 32=0x2A, col 33=0x1C
        # Phase B: col 31=0x54, col 32=0x38
        self.prompt_arrow_active = bool(
            any(c in (0x2A, 0x54, 0x1C, 0x38) for c in cols[30:35])
        )

        # 3. Glyph Recognition in Knob 2 Zone (columns 16..20)
        # In Screen 21, character appears in rows 1..5 (spine 0x3E) or rows 2..6 (spine 0x7C)
        col16, col17, col18 = cols[16], cols[17], cols[18]

        is_c = (col17 in (0x3E, 0x7C)) and (col18 in (0x22, 0x44))
        is_f = (col17 in (0x3E, 0x7C)) and (col18 in (0x28, 0x50))

        if is_c:
            self.temp_unit_celsius = True
            self.temp_unit_fahrenheit = False
            self.detected_unit = "°C"
            self.detected_text = "C"
            self.is_blinking = False
        elif is_f:
            self.temp_unit_celsius = False
            self.temp_unit_fahrenheit = True
            self.detected_unit = "°F"
            self.detected_text = "F"
            self.is_blinking = False
        elif col17 == 0x00 and self.prompt_arrow_active:
            # 1 Hz blink OFF phase on Screen 21: retain previous active selection
            self.is_blinking = True
        else:
            self.is_blinking = False
            self.detected_unit = None
            self.detected_text = ""
            # Fallback heuristic for backwards compatibility
            b12 = self.last_raw_frame[12] if len(self.last_raw_frame) > 12 else 0
            b13 = self.last_raw_frame[13] if len(self.last_raw_frame) > 13 else 0
            if b12 & 0x0F:
                self.temp_unit_celsius = True
                self.temp_unit_fahrenheit = False
            elif b13 & 0x0F:
                self.temp_unit_celsius = False
                self.temp_unit_fahrenheit = True

        # Store in rolling history (up to 50 frames)
        snapshot = {
            "index": self.frame_count,
            "virtual_time_ms": virtual_time_ms,
            "raw_hex": self.last_raw_frame.hex(),
            "detected_unit": self.detected_unit,
            "has_arrow": self.prompt_arrow_active,
            "celsius": self.temp_unit_celsius,
            "fahrenheit": self.temp_unit_fahrenheit,
        }
        self.history.append(snapshot)
        if len(self.history) > 50:
            self.history.pop(0)

    def get_knob_display(self, knob_num: int) -> str:
        """Return human-readable display string for a given knob zone."""
        if not self.last_raw_frame:
            return "--"
        if knob_num == 1:
            # Knob 1 (Grind)
            return f"Grind: {self.last_raw_frame[4]:02d}" if len(self.last_raw_frame) > 4 else "--"
        elif knob_num == 2:
            # Knob 2 (Temp / Brew)
            unit = "°C" if self.temp_unit_celsius else ("°F" if self.temp_unit_fahrenheit else "")
            val = self.detected_text if self.detected_text else f"{self.last_raw_frame[10]:02d}"
            return f"{val} {unit}".strip()
        elif knob_num == 3:
            # Knob 3 (Pour / Confirm)
            prompt = " > [Confirm]" if self.prompt_arrow_active else ""
            return f"Pour: {self.last_raw_frame[20]:02d}{prompt}" if len(self.last_raw_frame) > 20 else f"--{prompt}"
        return "--"

    def get_summary(self) -> Dict[str, Any]:
        """Return serializable summary for UI and tests."""
        return {
            "frame_count": self.frame_count,
            "has_frame": self.last_raw_frame is not None,
            "temp_unit_celsius": self.temp_unit_celsius,
            "temp_unit_fahrenheit": self.temp_unit_fahrenheit,
            "detected_unit": self.detected_unit,
            "detected_text": self.detected_text,
            "prompt_arrow_active": self.prompt_arrow_active,
            "top_icons": self.top_icons,
            "raw_hex": self.last_raw_frame.hex() if self.last_raw_frame else "",
            "bitmap_2d": self.get_bitmap_2d(),
        }
