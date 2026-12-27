"""
Nuvoton NuMicro M480 I2C2 Controller Peripheral Model.
Accurately implements M480 I2C master state machine for:
1. Slave 0x58: Awinic AW9523B 16-channel GPIO Expander (Knobs & Buttons)
2. Slave 0x68: Front-Panel 37-byte Display Controller
"""

from typing import Dict, List, Optional, Callable


class Aw9523bExpander:
    """
    Awinic AW9523B 16-channel GPIO Expander (I2C address 0x58).
    Firmware expects:
    - Reg 0x10 (Chip ID): returns 0x23 (checked at 0x20AE8)
    - Reg 0x01 (Port 1 input) & Reg 0x00 (Port 0 input):
      Packed into 16-bit word (P0 << 8) | P1 at 0x20003220.
      Idle value = 0x01FF (9 active-low inputs):
      Bit 0: Enc1 A, Bit 1: Enc1 B
      Bit 2: Enc2 A, Bit 3: Enc2 B
      Bit 4: Enc3 A, Bit 5: Enc3 B
      Bit 6: Knob 1 Push (0 = pressed)
      Bit 7: Knob 2 Push (0 = pressed)
      Bit 8: Knob 3 Push (0 = pressed)
    """
    def __init__(self):
        self.regs = {
            0x00: 0x01,  # Port 0 (bit 8 = 1: Knob 3 unpressed)
            0x01: 0xFF,  # Port 1 (bits 0..7 = 1: Enc1/2/3 & Knob 1/2 unpressed)
            0x02: 0x00,
            0x03: 0x00,
            0x04: 0xFF,
            0x05: 0xFF,
            0x10: 0x23,  # CHIP ID = 0x23
            0x11: 0x00,
            0x12: 0xFF,
            0x13: 0xFF,
        }
        self.reg_ptr = 0

    def reset(self):
        self.regs[0x00] = 0x01
        self.regs[0x01] = 0xFF
        self.regs[0x10] = 0x23
        self.reg_ptr = 0

    def set_inputs(self, word16: int):
        self.regs[0x00] = (word16 >> 8) & 0xFF
        self.regs[0x01] = word16 & 0xFF

    def set_button(self, knob_num: int, pressed: bool):
        if knob_num == 1:
            if pressed:
                self.regs[0x01] &= ~(1 << 6)
            else:
                self.regs[0x01] |= (1 << 6)
        elif knob_num == 2:
            if pressed:
                self.regs[0x01] &= ~(1 << 7)
            else:
                self.regs[0x01] |= (1 << 7)
        elif knob_num == 3:
            if pressed:
                self.regs[0x00] &= ~(1 << 0)
            else:
                self.regs[0x00] |= (1 << 0)

    def pulse_knob(self, knob_num: int, direction: int = 1) -> List[int]:
        """
        Generate 2-bit Gray code quadrature sequence for knob rotation.
        Knob 1: bits 0, 1 of Port 1
        Knob 2: bits 2, 3 of Port 1
        Knob 3: bits 4, 5 of Port 1
        """
        shift = (knob_num - 1) * 2
        # Standard Gray code transitions: 00 -> 01 -> 11 -> 10 (CW) or reverse (CCW)
        if direction > 0:
            seq = [0b01, 0b11, 0b10, 0b00]
        else:
            seq = [0b10, 0b11, 0b01, 0b00]
        return [(step << shift) for step in seq]


class DisplayController:
    """Front-Panel 37-byte Segment Display Controller (I2C address 0x68)."""
    def __init__(self, on_frame_callback: Optional[Callable[[bytes], None]] = None):
        self.on_frame_callback = on_frame_callback
        self.rx_buffer = bytearray()
        self.last_frame: Optional[bytes] = None

    def reset(self):
        self.rx_buffer.clear()
        self.last_frame = None

    def write_byte(self, byte_val: int):
        self.rx_buffer.append(byte_val & 0xFF)

    def stop_transaction(self):
        if len(self.rx_buffer) >= 37:
            self.last_frame = bytes(self.rx_buffer[:37])
            if self.on_frame_callback:
                self.on_frame_callback(self.last_frame)
        self.rx_buffer.clear()


class I2c2Peripheral:
    """Nuvoton M480 I2C2 Controller at 0x40082000."""
    def __init__(self, on_display_frame: Optional[Callable[[bytes], None]] = None):
        self.base = 0x40082000
        self.size = 0x200
        self.aw9523b = Aw9523bExpander()
        self.display = DisplayController(on_display_frame)
        self.reset()

    def reset(self):
        self.ctl0 = 0x08  # SI=1 idle
        self.status0 = 0xF8  # Bus released
        self.dat = 0
        self.clkdiv = 0
        self.toctl = 0
        self.ctl1 = 0
        self.status1 = 0

        self.active_slave = 0
        self.is_read = False
        self.reg_phase = True
        self.aw9523b.reset()
        self.display.reset()

    def read(self, offset: int, size: int) -> int:
        offset &= ~3
        if offset == 0x00:
            return self.ctl0
        elif offset == 0x08:
            return self.dat
        elif offset == 0x0C:
            return self.status0
        elif offset == 0x10:
            return self.clkdiv
        elif offset == 0x14:
            return self.toctl
        elif offset == 0x24:
            return self.ctl1
        elif offset == 0x28:
            return self.status1
        return 0

    def write(self, offset: int, size: int, value: int):
        offset &= ~3
        value &= 0xFFFFFFFF
        if offset == 0x00:
            self._handle_ctl0_write(value)
        elif offset == 0x08:
            self.dat = value & 0xFF
        elif offset == 0x10:
            self.clkdiv = value
        elif offset == 0x14:
            self.toctl = value
        elif offset == 0x24:
            self.ctl1 = value

    def _handle_ctl0_write(self, value: int):
        sta = (value >> 5) & 1
        sto = (value >> 4) & 1
        si = (value >> 3) & 1
        aa = (value >> 2) & 1

        if sta:
            # START condition transmitted
            if self.status0 == 0xF8 or self.status0 == 0x00:
                self.status0 = 0x08  # START
            else:
                self.status0 = 0x10  # REPEAT START
            self.ctl0 = (value & ~0x3C) | 0x08  # Clear STA/STO, set SI=1
            self.reg_phase = True
            return

        if sto:
            if self.active_slave == 0x68:
                self.display.stop_transaction()
            self.status0 = 0xF8
            self.active_slave = 0
            self.ctl0 = (value & ~0x3C)  # Clear SI on stop
            return

        # Software writes with SI=1 to process current step
        if si:
            if self.status0 == 0x08 or self.status0 == 0x10:
                # Transmitted SLA+W or SLA+R
                self.active_slave = (self.dat >> 1) & 0x7F
                self.is_read = bool(self.dat & 1)
                if self.is_read:
                    self.status0 = 0x40  # SLA+R ACK
                    # Load first byte if reading
                    if self.active_slave == 0x58:
                        self.dat = self.aw9523b.regs.get(self.aw9523b.reg_ptr, 0)
                        self.aw9523b.reg_ptr += 1
                else:
                    self.status0 = 0x18  # SLA+W ACK
                self.ctl0 = (value & ~0x3C) | 0x08
                return

            if self.status0 == 0x18 or self.status0 == 0x28:
                # Transmitted data byte
                if self.active_slave == 0x58:
                    if self.reg_phase:
                        self.aw9523b.reg_ptr = self.dat
                        self.reg_phase = False
                    else:
                        self.aw9523b.regs[self.aw9523b.reg_ptr] = self.dat
                        self.aw9523b.reg_ptr += 1
                elif self.active_slave == 0x68:
                    self.display.write_byte(self.dat)
                self.status0 = 0x28  # Data ACK
                self.ctl0 = (value & ~0x3C) | 0x08
                return

            if self.status0 == 0x40 or self.status0 == 0x50:
                # Received data byte
                if self.active_slave == 0x58:
                    self.dat = self.aw9523b.regs.get(self.aw9523b.reg_ptr, 0)
                    self.aw9523b.reg_ptr += 1
                self.status0 = 0x50 if aa else 0x58
                self.ctl0 = (value & ~0x3C) | 0x08
                return

        # Default store
        self.ctl0 = value | 0x08
