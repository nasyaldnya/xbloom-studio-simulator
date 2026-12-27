"""M480 QEI0 subset. Input is decoded signed pulses, not motor physics."""
class QeiPeripheral:
    def __init__(self, irq_callback=None):
        self.base, self.size = 0x400B0000, 0x200
        self.irq_callback = irq_callback
        self.reset()

    def reset(self):
        self.cnt = self.ctl = self.status = self.cmpcnt = 0
        self.maximum = 0xffffffff
        self.hold = self.latch = 0

    def step_encoder(self, delta_pulses):
        if not (self.ctl & (1 << 29)) or not delta_pulses:
            return
        period = self.maximum + 1
        old = self.cnt
        self.cnt = (old + delta_pulses) % period
        if not (self.ctl & (1 << 28)) or self.cmpcnt > self.maximum:
            return
        distance = (self.cmpcnt - old) if delta_pulses > 0 else (old - self.cmpcnt)
        if (distance % period or period) <= abs(delta_pulses):
            pending = self.status & 2
            self.status |= 2
            if not pending and self.ctl & (1 << 18) and self.irq_callback:
                self.irq_callback(84)

    registers = {0: "cnt", 4: "hold", 8: "latch", 12: "cmpcnt",
                 20: "maximum", 24: "ctl", 44: "status"}

    def read(self, offset, size):
        value = getattr(self, self.registers.get(offset & ~3, ""), 0)
        return value  # MmioBus extracts byte and halfword reads

    def write(self, offset, size, value):
        name = self.registers.get(offset & ~3)
        if not name:
            return
        shift = 8 * (offset & 3)
        mask = ((1 << (8 * size)) - 1) << shift
        bits = (value << shift) & mask
        if name == "status":
            self.status &= ~(bits & 2)
        else:
            setattr(self, name, (getattr(self, name) & ~mask) | bits)
