"""
Nuvoton NuMicro M480 GPIO Peripheral Model (Ports A-H and Bit-band PIN_DATA).
Includes simulated HX711 load-cell interface on PA3/PA7 and IRQ notification.
"""

from typing import Dict, Optional, Callable


class GpioPort:
    def __init__(self, port_idx: int, name: str, irq_num: int, irq_callback: Optional[Callable[[int], None]] = None):
        self.port_idx = port_idx
        self.name = name
        self.irq_num = irq_num
        self.irq_callback = irq_callback
        self.reset()

    def reset(self):
        self.mode = 0x00000000
        self.dout = 0x0000FFFF
        self.datmsk = 0x00000000
        self.dbctl = 0x00000000
        self.inttype = 0x00000000
        self.inten = 0x00000000
        self.intsts = 0x00000000
        # External physical inputs (default 1s for pull-ups, e.g. switches open)
        self.pin_inputs = 0x0000FFFF

    @property
    def din(self) -> int:
        # Return physical input modified by mode/dout
        # For input pins (mode=0), returns pin_inputs
        # For output pins (mode=1), returns dout
        val = 0
        for i in range(16):
            m = (self.mode >> (i * 2)) & 3
            if m == 1: # Push-pull output
                bit = (self.dout >> i) & 1
            else:
                bit = (self.pin_inputs >> i) & 1
            val |= (bit << i)
        return val

    def set_pin_input(self, pin: int, high: bool):
        old_val = (self.pin_inputs >> pin) & 1
        new_val = 1 if high else 0
        if new_val:
            self.pin_inputs |= (1 << pin)
        else:
            self.pin_inputs &= ~(1 << pin)

        # Check interrupt triggers
        if old_val != new_val:
            r_en = (self.inten >> (pin + 16)) & 1
            f_en = (self.inten >> pin) & 1
            trigger = False
            if new_val == 1 and r_en:
                trigger = True
            elif new_val == 0 and f_en:
                trigger = True
            if trigger:
                self.intsts |= (1 << pin)
                if self.irq_callback:
                    self.irq_callback(self.irq_num)

    def read_reg(self, offset: int) -> int:
        if offset == 0x00:
            return self.mode
        elif offset == 0x04 or offset == 0x10:  # DIN or PIN
            return self.din
        elif offset == 0x08:
            return self.dout
        elif offset == 0x0C:
            return self.datmsk
        elif offset == 0x14:
            return self.dbctl
        elif offset == 0x18:
            return self.inttype
        elif offset == 0x1C:
            return self.inten
        elif offset == 0x20:
            return self.intsts
        return 0

    def write_reg(self, offset: int, value: int, on_dout_write: Optional[Callable[[int, int], None]] = None):
        value &= 0xFFFFFFFF
        if offset == 0x00:
            self.mode = value
        elif offset == 0x08:
            old_dout = self.dout
            self.dout = value & 0xFFFF
            if on_dout_write:
                on_dout_write(old_dout, self.dout)
        elif offset == 0x0C:
            self.datmsk = value & 0xFFFF
        elif offset == 0x14:
            self.dbctl = value
        elif offset == 0x18:
            self.inttype = value & 0xFFFF
        elif offset == 0x1C:
            self.inten = value
        elif offset == 0x20:
            # Write 1 to clear interrupt status flags
            self.intsts &= ~(value & 0xFFFF)


class GpioPeripheral:
    """
    Complete M480 GPIO block covering:
    - 0x40004000..0x400047FF: Ports A..H registers
    - 0x40004800..0x400049FC: Bit-band pin data registers
    """
    def __init__(self, irq_callback: Optional[Callable[[int], None]] = None):
        self.base = 0x40004000
        self.size = 0xA00
        self.irq_callback = irq_callback
        # Port IRQ numbers: GPA=16, GPB=17, GPC=18, GPD=19, GPE=20, GPF=21, GPG=72, GPH=88
        self.ports = [
            GpioPort(0, 'GPA', 16, irq_callback),
            GpioPort(1, 'GPB', 17, irq_callback),
            GpioPort(2, 'GPC', 18, irq_callback),
            GpioPort(3, 'GPD', 19, irq_callback),
            GpioPort(4, 'GPE', 20, irq_callback),
            GpioPort(5, 'GPF', 21, irq_callback),
            GpioPort(6, 'GPG', 72, irq_callback),
            GpioPort(7, 'GPH', 88, irq_callback),
        ]
        # HX711 24-bit scale ADC state (PA3 = CLK, PA7 = DOUT)
        self.scale_weight_raw = 0x001000  # Default tare/zero count
        self.scale_shift_idx = 0
        self.scale_reading = 0
        from peripherals.barometer import Barometer
        self.barometer = Barometer()

    def reset(self):
        for p in self.ports:
            p.reset()
        # Default pin inputs:
        # PF9 (optical tank sensor): 1 = tank present & full
        self.set_water_tank_present(True)
        # PC4, PC7, PE13 (carriage limit switches): 1 = not at limit
        self.ports[2].set_pin_input(4, True)
        self.ports[2].set_pin_input(7, True)
        self.ports[4].set_pin_input(13, True)
        self.scale_shift_idx = 0

    def set_water_tank_present(self, present: bool):
        """PF9: 1 when tank present & filled, 0 when removed or empty."""
        self.ports[5].set_pin_input(9, present)

    def read_pfd(self) -> int:
        """Read PF9 pin input state (1 = present, 0 = missing/empty)."""
        return (self.ports[5].din >> 9) & 1

    def trigger_flowmeter_pulse(self):
        """PA6 falling edge increments the firmware flow counter (0x28360)."""
        self.ports[0].set_pin_input(6, False)
        self.ports[0].set_pin_input(6, True)

    def set_scale_raw(self, raw_value_24bit: int):
        """Set raw 24-bit 2's complement ADC value for HX711 on PA3/PA7."""
        self.scale_weight_raw = raw_value_24bit & 0xFFFFFF

    def _on_port_a_dout(self, old_dout: int, new_dout: int):
        if (old_dout ^ new_dout) & 48:
            self.barometer.sample(old_dout, new_dout)
        # HX711 PA3 is CLK
        old_clk = (old_dout >> 3) & 1
        new_clk = (new_dout >> 3) & 1
        if old_clk == 0 and new_clk == 1:
            # Rising edge on PA3 clocks next bit out on PA7
            if self.scale_shift_idx == 0:
                self.scale_reading = self.scale_weight_raw
            bit = (self.scale_reading >> (23 - (self.scale_shift_idx % 24))) & 1
            self.ports[0].set_pin_input(7, bool(bit))
            self.scale_shift_idx = (self.scale_shift_idx + 1) % 25
            if self.scale_shift_idx == 0:
                # Ready for next conversion, PA7 stays low until next
                self.ports[0].set_pin_input(7, False)

    def read(self, offset: int, size: int) -> int:
        if offset < 0x800:
            # Port registers
            port_idx = offset // 0x40
            reg_off = offset % 0x40
            if port_idx < len(self.ports):
                return self.ports[port_idx].read_reg(reg_off)
            return 0
        elif 0x800 <= offset < 0xA00:
            # Bit-band pin data registers: 0x40004800 + 0x40 * port + 4 * pin
            bb_off = offset - 0x800
            port_idx = bb_off // 0x40
            pin_idx = (bb_off % 0x40) // 4
            if port_idx < len(self.ports) and pin_idx < 16:
                if port_idx == 0 and pin_idx == 4:
                    return self.barometer.sda
                # Returns 0 or 1
                return (self.ports[port_idx].din >> pin_idx) & 1
            return 0
        return 0

    def write(self, offset: int, size: int, value: int):
        value &= 0xFFFFFFFF
        if offset < 0x800:
            port_idx = offset // 0x40
            reg_off = offset % 0x40
            if port_idx < len(self.ports):
                cb = self._on_port_a_dout if port_idx == 0 else None
                self.ports[port_idx].write_reg(reg_off, value, cb)
        elif 0x800 <= offset < 0xA00:
            bb_off = offset - 0x800
            port_idx = bb_off // 0x40
            pin_idx = (bb_off % 0x40) // 4
            if port_idx < len(self.ports) and pin_idx < 16:
                bit_val = value & 1
                curr_dout = self.ports[port_idx].dout
                if bit_val:
                    new_dout = curr_dout | (1 << pin_idx)
                else:
                    new_dout = curr_dout & ~(1 << pin_idx)
                cb = self._on_port_a_dout if port_idx == 0 else None
                self.ports[port_idx].write_reg(0x08, new_dout, cb)
