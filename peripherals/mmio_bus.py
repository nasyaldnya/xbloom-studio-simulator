"""
Central MMIO Bus Router for Nuvoton NuMicro M480 SoC.
Routes all peripheral memory-mapped I/O accesses to specialized peripheral models
and maintains an access trace log.
"""

import struct
from typing import Dict, List, Tuple, Optional, Any
from peripherals.sys_clk import SysPeripheral, ClkPeripheral, FmcPeripheral, SpimPeripheral
from peripherals.gpio import GpioPeripheral
from peripherals.eadc import EadcPeripheral
from peripherals.timers_wdt import TimerPeripheral, WdtPeripheral
from peripherals.pwm import PwmPeripheral
from peripherals.burr_drive import BurrDrive
from peripherals.adjustment import AdjustmentAxis
from peripherals.qei import QeiPeripheral
from peripherals.i2c2_bus import I2c2Peripheral
from peripherals.spi_bus import SpiPeripheral, SpiNorFlash
from peripherals.uart2 import Uart2Peripheral
from peripherals.scb_nvic import ScbNvic


class MmioBus:
    def __init__(self,
                 flash_memory: Optional[bytearray] = None,
                 spi_flash_image: Optional[bytes] = None,
                 irq_callback: Optional[Any] = None,
                 on_tx_byte: Optional[Any] = None,
                 on_display_frame: Optional[Any] = None,
                 on_soft_reset: Optional[Any] = None):

        self.irq_callback = irq_callback
        self.access_log: List[Tuple[str, int, int, int]] = [] # (type, addr, size, value)
        self.unmapped_accesses: Dict[int, int] = {}

        # Peripherals
        self.sys = SysPeripheral()
        self.clk = ClkPeripheral()
        self.fmc = FmcPeripheral(flash_memory)
        self.spim = SpimPeripheral()
        self.gpio = GpioPeripheral(irq_callback)
        self.eadc = EadcPeripheral(irq_callback)
        self.tmr01 = TimerPeripheral(0x40050000, 0, irq_callback)
        self.tmr23 = TimerPeripheral(0x40051000, 2, irq_callback)
        self.wdt = WdtPeripheral(irq_callback)
        self.epwm0 = PwmPeripheral(0x40058000, "EPWM0")
        self.epwm1 = PwmPeripheral(0x40059000, "EPWM1")
        self.bpwm0 = PwmPeripheral(0x4005A000, "BPWM0")
        self.qei0 = QeiPeripheral(irq_callback)
        self.axis = AdjustmentAxis(self.qei0)
        self.burr = BurrDrive()
        self.travel = 1200  # estimated motor steps between switches
        self.carriage = self.travel / 2

        self.nor_flash = SpiNorFlash(initial_image=spi_flash_image)
        self.spi1 = SpiPeripheral(0x40062000, "SPI1")
        self.spi2 = SpiPeripheral(0x40063000, "SPI2", self.nor_flash)

        self.uart2 = Uart2Peripheral(irq_callback, on_tx_byte)
        self.i2c2 = I2c2Peripheral(on_display_frame)
        self.scb_nvic = ScbNvic(on_soft_reset)

        # Base address map
        self.map: List[Tuple[int, int, Any]] = [
            (0x40000000, 0x200, self.sys),
            (0x40000200, 0x200, self.clk),
            (0x40004000, 0xA00, self.gpio),
            (0x40007000, 0x200, self.spim),
            (0x4000C000, 0x200, self.fmc),
            (0x40040000, 0x200, self.wdt),
            (0x40043000, 0x200, self.eadc),
            (0x40050000, 0x200, self.tmr01),
            (0x40051000, 0x200, self.tmr23),
            (0x40058000, 0x400, self.epwm0),
            (0x40059000, 0x400, self.epwm1),
            (0x4005A000, 0x400, self.bpwm0),
            (0x40062000, 0x200, self.spi1),
            (0x40063000, 0x200, self.spi2),
            (0x40072000, 0x200, self.uart2),
            (0x40082000, 0x200, self.i2c2),
            (0x400B0000, 0x200, self.qei0),
            (0xE000E000, 0x1000, self.scb_nvic),
        ]

    def reset(self):
        for _, _, dev in self.map:
            dev.reset()
        self.axis.phase = None
        self.access_log.clear()
        self.unmapped_accesses.clear()

    def step(self, us_elapsed: int):
        self.tmr01.step(us_elapsed)
        self.tmr23.step(us_elapsed)
        self.burr.step(self, us_elapsed)
        self.eadc.step(us_elapsed)
        pwm = self.bpwm0
        pa = self.gpio.ports[0].dout
        if (pwm.regs.get(0x20, 0) & 1 and pwm.output_enabled & 4 and
                pwm.period[0] and pwm.cmpdat[2] and not pa & (1 << 11)):
            # Shared BPWM0 counter and CH2 step output, PA10 selects direction.
            divisor = (pwm.regs.get(0x14, 0) + 1) * (pwm.period[0] + 1)
            steps = 96 * us_elapsed / divisor
            self.carriage = min(self.travel, max(0, self.carriage + (-steps if pa & 1024 else steps)))
            self.gpio.ports[2].set_pin_input(7, self.carriage > 0)
            self.gpio.ports[4].set_pin_input(13, self.carriage < self.travel)

    def read(self, addr: int, size: int) -> int:
        if addr == 0x400B5004:
            return self.burr.period_ticks
        for base, dev_size, dev in self.map:
            if base <= addr < base + dev_size:
                val = dev.read(addr - base, size)
                # Align sub-word reads if 32-bit register was read
                byte_offset = addr & 3
                if size == 1:
                    val = (val >> (byte_offset * 8)) & 0xFF
                elif size == 2:
                    val = (val >> (byte_offset * 8)) & 0xFFFF
                else:
                    val &= 0xFFFFFFFF
                return val

        # Unmapped MMIO read
        self.unmapped_accesses[addr] = self.unmapped_accesses.get(addr, 0) + 1
        return 0

    def write(self, addr: int, size: int, value: int):
        for base, dev_size, dev in self.map:
            if base <= addr < base + dev_size:
                dev.write(addr - base, size, value)
                if addr == 0x400049DC:
                    self.axis.sample((self.gpio.ports[7].dout >> 4) & 15)
                return

        # Unmapped MMIO write
        self.unmapped_accesses[addr] = self.unmapped_accesses.get(addr, 0) + 1
