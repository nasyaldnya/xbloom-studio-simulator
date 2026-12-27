"""
Nuvoton NuMicro M480 System (SYS), Clock (CLK), FMC (Flash Memory Controller),
and SPIM Peripheral Models.
"""

from typing import Dict, Optional, Callable


class SysPeripheral:
    """M480 System Manager at 0x40000000."""
    def __init__(self):
        self.base = 0x40000000
        self.size = 0x200
        self.reset()

    def reset(self):
        # M480 Part Device ID (e.g. M487 series)
        self.regs: Dict[int, int] = {
            0x00: 0x00D48700,  # PDID
            0x04: 0x00000001,  # RSTSTS: Power-on Reset
            0x08: 0x00000000,  # IPRST0
            0x0C: 0x00000000,  # IPRST1
            0x10: 0x00000000,  # IPRST2
            0x18: 0x00000000,  # BODCTL
            0x30: 0x00000000,  # PORCTL
            0x40: 0x00000000,  # GPA_MFPL
            0x44: 0x00000000,  # GPA_MFPH
            0x48: 0x00000000,  # GPB_MFPL
            0x4C: 0x00000000,  # GPB_MFPH
            0x50: 0x00000000,  # GPC_MFPL
            0x54: 0x00000000,  # GPC_MFPH
            0x58: 0x00000000,  # GPD_MFPL
            0x5C: 0x00000000,  # GPD_MFPH
            0x60: 0x00000000,  # GPE_MFPL
            0x64: 0x00000000,  # GPE_MFPH
            0x68: 0x00000000,  # GPF_MFPL
            0x6C: 0x00000000,  # GPF_MFPH
            0x70: 0x00000000,  # GPG_MFPL
            0x74: 0x00000000,  # GPG_MFPH
            0x78: 0x00000000,  # GPH_MFPL
            0x7C: 0x00000000,  # GPH_MFPH
            0x100: 0x00000000, # REGLCTL: lock register
        }
        self.unlock_state = 0
        self.unlocked = False

    def read(self, offset: int, size: int) -> int:
        offset &= ~3
        if offset == 0x100:
            return 1 if self.unlocked else 0
        return self.regs.get(offset, 0)

    def write(self, offset: int, size: int, value: int):
        offset &= ~3
        value &= 0xFFFFFFFF
        if offset == 0x100:
            # Unlock sequence: 0x59, 0x16, 0x88
            val8 = value & 0xFF
            if self.unlock_state == 0 and val8 == 0x59:
                self.unlock_state = 1
            elif self.unlock_state == 1 and val8 == 0x16:
                self.unlock_state = 2
            elif self.unlock_state == 2 and val8 == 0x88:
                self.unlock_state = 0
                self.unlocked = True
            else:
                self.unlock_state = 0
                self.unlocked = False
            return
        self.regs[offset] = value


class ClkPeripheral:
    """M480 Clock Controller at 0x40000200."""
    def __init__(self):
        self.base = 0x40000200
        self.size = 0x200
        self.reset()

    def reset(self):
        self.regs: Dict[int, int] = {
            0x00: 0x0000001D,  # PWRCTL: HIRCEN, LIRCEN, HXTEN enabled
            0x04: 0x00000004,  # AHBCLK
            0x08: 0x00000000,  # APBCLK0
            0x0C: 0x00000000,  # APBCLK1
            0x10: 0x00000000,  # CLKSEL0
            0x14: 0x00000000,  # CLKSEL1
            0x18: 0x00000000,  # CLKSEL2
            0x1C: 0x00000000,  # CLKSEL3
            0x20: 0x00000000,  # CLKDIV0
            0x24: 0x00000000,  # CLKDIV1
            0x28: 0x00000000,  # CLKDIV2
            0x2C: 0x00000000,  # CLKDIV3
            0x30: 0x00000000,  # CLKDIV4
            0x34: 0x00000011,  # PCLKDIV: APB0/APB1 div 2 (48 MHz)
            0x40: 0x00050200,  # PLLCTL
            0x50: 0x000000FF,  # STATUS: All clocks ready (HXTSTB, LXTSTB, HIRCSTB, LIRCSTB, PLLSTB)
        }

    def read(self, offset: int, size: int) -> int:
        offset &= ~3
        if offset == 0x50:
            # Always ready
            return 0x000000FF
        return self.regs.get(offset, 0)

    def write(self, offset: int, size: int, value: int):
        offset &= ~3
        self.regs[offset] = value & 0xFFFFFFFF


class FmcPeripheral:
    """
    M480 Flash Memory Controller at 0x4000C000.
    Handles ISP commands (APROM, LDROM, Data Flash at 0x3E000).
    """
    def __init__(self, flash_memory: Optional[bytearray] = None):
        self.base = 0x4000C000
        self.size = 0x200
        self.flash_memory = flash_memory
        self.reset()

    def reset(self):
        self.ispctl = 0
        self.ispaddr = 0
        self.ispdat = 0
        self.ispcmd = 0
        self.isptrg = 0
        self.ispsts = 0

    def read(self, offset: int, size: int) -> int:
        offset &= ~3
        if offset == 0x00:
            return self.ispctl
        elif offset == 0x04:
            return self.ispaddr
        elif offset == 0x08:
            return self.ispdat
        elif offset == 0x0C:
            return self.ispcmd
        elif offset == 0x10:
            return self.isptrg
        elif offset == 0x40:
            return self.ispsts
        return 0

    def write(self, offset: int, size: int, value: int):
        offset &= ~3
        value &= 0xFFFFFFFF
        if offset == 0x00:
            self.ispctl = value
        elif offset == 0x04:
            self.ispaddr = value
        elif offset == 0x08:
            self.ispdat = value
        elif offset == 0x0C:
            self.ispcmd = value
        elif offset == 0x10:
            self.isptrg = value & 1
            if self.isptrg:
                self._execute_isp()
                self.isptrg = 0
        elif offset == 0x40:
            # Clear flags
            self.ispsts &= ~value

    def _execute_isp(self):
        # ISPCMD:
        # 0x00: Read Flash
        # 0x04: Read UID
        # 0x0B: Read Company ID
        # 0x0C: Read Device ID
        # 0x21: Program Flash (32-bit word)
        # 0x22: Page Erase (2048 bytes)
        cmd = self.ispcmd & 0x7F
        addr = self.ispaddr
        if cmd == 0x00:  # Read
            if self.flash_memory is not None and 0 <= addr < len(self.flash_memory) - 3:
                import struct
                self.ispdat = struct.unpack_from("<I", self.flash_memory, addr)[0]
            else:
                self.ispdat = 0xFFFFFFFF
        elif cmd == 0x0B: # CID
            self.ispdat = 0xDA  # Nuvoton CID
        elif cmd == 0x0C: # DID
            self.ispdat = 0x00D48700
        elif cmd == 0x21: # Word Program
            if self.flash_memory is not None and 0 <= addr < len(self.flash_memory) - 3:
                import struct
                struct.pack_into("<I", self.flash_memory, addr, self.ispdat)
        elif cmd == 0x22: # Page Erase (2 KB on M480)
            if self.flash_memory is not None:
                page_start = addr & ~0x7FF
                page_end = min(page_start + 0x800, len(self.flash_memory))
                for i in range(page_start, page_end):
                    self.flash_memory[i] = 0xFF


class SpimPeripheral:
    """M480 SPIM Controller at 0x40007000."""
    def __init__(self):
        self.base = 0x40007000
        self.size = 0x200
        self.reset()

    def reset(self):
        self.ctl1 = 0

    def read(self, offset: int, size: int) -> int:
        offset &= ~3
        if offset == 0x04:
            return self.ctl1
        return 0

    def write(self, offset: int, size: int, value: int):
        offset &= ~3
        if offset == 0x04:
            self.ctl1 = value & 0xFFFFFFFF
