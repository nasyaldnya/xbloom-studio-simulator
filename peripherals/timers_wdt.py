"""
Nuvoton NuMicro M480 Timers (TIMER0-TIMER3) and Watchdog Timer (WDT) Peripheral Models.
"""

from typing import Dict, Optional, Callable


class TimerModule:
    def __init__(self, timer_idx: int, irq_num: int, irq_callback: Optional[Callable[[int], None]] = None):
        self.timer_idx = timer_idx
        self.irq_num = irq_num
        self.irq_callback = irq_callback
        self.reset()

    def reset(self):
        self.ctl = 0
        self.cmp = 0xFFFFFF
        self.intsts = 0
        self.cnt = 0

    def step(self, us_elapsed: int):
        if not (self.ctl & (1 << 30)):  # CNTEN bit 30
            return
        prescale = (self.ctl & 0xFF) + 1
        # Prescaled clock increments counter
        # J15 timer clock selection 0, 12 MHz (table at 0x39EB4).
        ticks = us_elapsed * 12 // prescale
        if ticks > 0:
            self.cnt += ticks
            if self.cnt >= self.cmp:
                mode = (self.ctl >> 27) & 3
                if mode == 1:  # Periodic
                    self.cnt %= max(1, self.cmp)
                elif mode == 0: # One-shot
                    self.ctl &= ~(1 << 30) # Stop
                self.intsts |= 1 # TIF
                if (self.ctl & (1 << 29)) and self.irq_callback:  # INTEN bit 29
                    self.irq_callback(self.irq_num)

    def read_reg(self, offset: int) -> int:
        if offset == 0x00:
            return self.ctl
        elif offset == 0x04:
            return self.cmp
        elif offset == 0x08:
            return self.intsts
        elif offset == 0x0C:
            return self.cnt
        return 0

    def write_reg(self, offset: int, value: int):
        value &= 0xFFFFFFFF
        if offset == 0x00:
            self.ctl = value
        elif offset == 0x04:
            self.cmp = value & 0xFFFFFF
        elif offset == 0x08:
            self.intsts &= ~(value & 1)
        elif offset == 0x0C:
            self.cnt = value & 0xFFFFFF


class TimerPeripheral:
    """M480 Timers (0x40050000 for TMR0/1 and 0x40051000 for TMR2/3)."""
    def __init__(self, base_addr: int, start_idx: int, irq_callback: Optional[Callable[[int], None]] = None):
        self.base = base_addr
        self.size = 0x200
        self.start_idx = start_idx
        # IRQ numbers: TMR0=32, TMR1=33, TMR2=34, TMR3=35
        self.timers = [
            TimerModule(start_idx, 32 + start_idx, irq_callback),
            TimerModule(start_idx + 1, 32 + start_idx + 1, irq_callback),
        ]

    def reset(self):
        for t in self.timers:
            t.reset()

    def step(self, us_elapsed: int):
        for t in self.timers:
            t.step(us_elapsed)

    def read(self, offset: int, size: int) -> int:
        offset &= ~3
        idx = (offset >> 8) & 1
        reg_off = offset & 0xFF
        return self.timers[idx].read_reg(reg_off)

    def write(self, offset: int, size: int, value: int):
        offset &= ~3
        idx = (offset >> 8) & 1
        reg_off = offset & 0xFF
        self.timers[idx].write_reg(reg_off, value)


class WdtPeripheral:
    """M480 Watchdog Timer at 0x40040000."""
    def __init__(self, irq_callback: Optional[Callable[[int], None]] = None):
        self.base = 0x40040000
        self.size = 0x200
        self.irq_callback = irq_callback
        self.reset()

    def reset(self):
        self.ctl = 0
        self.altctl = 0
        self.rstcnt = 0
        self.feed_count = 0
        self.last_feed_time_ms = 0
        self.timeout_triggered = False

    def read(self, offset: int, size: int) -> int:
        offset &= ~3
        if offset == 0x00:
            return self.ctl
        elif offset == 0x04:
            return self.altctl
        elif offset == 0x08:
            return self.rstcnt
        return 0

    def write(self, offset: int, size: int, value: int):
        offset &= ~3
        value &= 0xFFFFFFFF
        if offset == 0x00:
            self.ctl = value
        elif offset == 0x04:
            self.altctl = value
        elif offset == 0x08:
            # Firmware feeds watchdog with 0x5AA5
            if (value & 0xFFFF) == 0x5AA5:
                self.feed_count += 1
                self.rstcnt = 0x5AA5
