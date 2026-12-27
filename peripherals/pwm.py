"""
Nuvoton NuMicro M480 EPWM and BPWM Peripheral Models.
Tracks heater PWM output, grinder motor drive, and front-panel LED duty cycles.
"""

from typing import Dict, Optional


class PwmPeripheral:
    def __init__(self, base_addr: int, name: str):
        self.base = base_addr
        self.size = 0x400
        self.name = name
        self.reset()

    def reset(self):
        self.regs: Dict[int, int] = {}
        # Periods and compare values for channels 0..5
        self.period = [0] * 6
        self.cmpdat = [0] * 6
        self.output_enabled = 0

    def output_fraction(self, channel):
        """Approximation for non-inverted PWM, gated by CNTEN and POEN."""
        if not (self.output_enabled & self.regs.get(0x20, 0) & (1 << channel)):
            return 0.0
        return self.get_duty_cycle(channel)

    def get_duty_cycle(self, channel: int) -> float:
        if 0 <= channel < 6 and self.period[channel] > 0:
            return min(1.0, max(0.0, self.cmpdat[channel] / float(self.period[channel])))
        return 0.0

    def read(self, offset: int, size: int) -> int:
        offset &= ~3
        return self.regs.get(offset, 0)

    def write(self, offset: int, size: int, value: int):
        offset &= ~3
        value &= 0xFFFFFFFF
        self.regs[offset] = value
        # Decode channel period and compare data
        if 0x30 <= offset <= 0x44:
            ch = (offset - 0x30) // 4
            if 0 <= ch < 6:
                self.period[ch] = value & 0xFFFF
        elif 0x50 <= offset <= 0x64:
            ch = (offset - 0x50) // 4
            if 0 <= ch < 6:
                self.cmpdat[ch] = value & 0xFFFF
        elif offset == 0xD8:
            self.output_enabled = value
