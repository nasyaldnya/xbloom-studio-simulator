"""
Nuvoton NuMicro M480 SPI Peripheral Models (SPI1 RFID & SPI2 NOR Flash).
SPI2 hosts a virtual W25Qxx SPI NOR Flash with persistent non-volatile memory
(persisting across warm/cold resets, storing user settings at 0x0B000/0x0B100).
"""

from typing import Dict, List, Optional, Callable


class SpiNorFlash:
    """
    Virtual Winbond W25Qxx SPI NOR Flash (e.g. 4 MB = 0x400000 bytes).
    Implements standard SPI NOR Flash command set:
    - 0x06: Write Enable (WREN)
    - 0x04: Write Disable (WRDI)
    - 0x05: Read Status Register (RDSR)
    - 0x03: Read Data (READ)
    - 0x02: Page Program (PP)
    - 0x20: Sector Erase 4KB (SE)
    - 0x52 / 0xD8: Block Erase 32KB/64KB
    - 0x9F: Read JEDEC ID (0xEF, 0x40, 0x17)
    """
    def __init__(self, size: int = 4 * 1024 * 1024, initial_image: Optional[bytes] = None):
        self.size = size
        if initial_image is not None and len(initial_image) <= size:
            self.memory = bytearray(initial_image) + bytearray(b'\xFF' * (size - len(initial_image)))
        else:
            self.memory = bytearray(b'\xFF' * size)
        self.reset()

    def reset(self):
        self.cs_active = False
        self.write_enable = False
        self.cmd_buf = bytearray()
        self.cmd = 0
        self.addr = 0
        self.addr_bytes_needed = 0
        self.state = 'IDLE' # 'IDLE', 'ADDR', 'READ', 'WRITE'
        self.tx_fifo: List[int] = []

    def set_cs(self, active: bool):
        if not active and self.cs_active:
            # CS rising edge: finish transaction
            self.state = 'IDLE'
            self.cmd = 0
            self.cmd_buf.clear()
            self.tx_fifo.clear()
        self.cs_active = active

    def transfer_byte(self, byte_in: int) -> int:
        byte_in &= 0xFF

        if self.state == 'IDLE':
            self.cmd = byte_in
            if self.cmd == 0x06:  # WREN
                self.write_enable = True
                return 0xFF
            elif self.cmd == 0x04: # WRDI
                self.write_enable = False
                return 0xFF
            elif self.cmd == 0x05: # RDSR (Read Status Register 1)
                self.state = 'RDSR'
                return 0xFF
            elif self.cmd == 0x35: # RDSR2 (Read Status Register 2)
                self.state = 'RDSR2'
                return 0xFF
            elif self.cmd == 0x15: # RDSR3 (Read Status Register 3)
                self.state = 'RDSR3'
                return 0xFF
            elif self.cmd == 0x9F: # JEDEC ID
                self.state = 'JEDEC'
                self.tx_fifo = [0xEF, 0x40, 0x17] # Winbond W25Q64
                return 0xFF
            elif self.cmd in (0x03, 0x02, 0x20, 0x52, 0xD8):
                self.state = 'ADDR'
                self.cmd_buf.clear()
                self.addr_bytes_needed = 3
                return 0xFF
            return 0xFF

        elif self.state == 'RDSR':
            # bit 1: WEL (Write Enable Latch), bit 0: WIP (Write In Progress, 0 = ready)
            return 0x02 if self.write_enable else 0x00

        elif self.state == 'RDSR2':
            return 0x00

        elif self.state == 'RDSR3':
            return 0x00

        elif self.state == 'JEDEC':
            if self.tx_fifo:
                return self.tx_fifo.pop(0)
            return 0xFF

        elif self.state == 'ADDR':
            self.cmd_buf.append(byte_in)
            if len(self.cmd_buf) == self.addr_bytes_needed:
                self.addr = (self.cmd_buf[0] << 16) | (self.cmd_buf[1] << 8) | self.cmd_buf[2]
                if self.cmd == 0x03:  # READ
                    self.state = 'READ'
                elif self.cmd == 0x02: # Page Program
                    self.state = 'WRITE'
                elif self.cmd in (0x20, 0x52, 0xD8): # Erase
                    if self.write_enable:
                        erase_size = 4096 if self.cmd == 0x20 else (32768 if self.cmd == 0x52 else 65536)
                        start = self.addr & ~(erase_size - 1)
                        end = min(self.size, start + erase_size)
                        for i in range(start, end):
                            self.memory[i] = 0xFF
                        self.write_enable = False
                    self.state = 'IDLE'
            return 0xFF

        elif self.state == 'READ':
            out_byte = 0xFF
            if 0 <= self.addr < self.size:
                out_byte = self.memory[self.addr]
                self.addr = (self.addr + 1) % self.size
            return out_byte

        elif self.state == 'WRITE':
            if self.write_enable and 0 <= self.addr < self.size:
                # Flash programming can only pull bits from 1 to 0
                self.memory[self.addr] &= byte_in
                # Page program wraps within 256-byte page
                self.addr = (self.addr & ~0xFF) | ((self.addr + 1) & 0xFF)
            return 0xFF

        return 0xFF


class SpiPeripheral:
    """Nuvoton M480 SPI Controller at 0x40062000 (SPI1) or 0x40063000 (SPI2)."""
    def __init__(self, base_addr: int, name: str, flash_device: Optional[SpiNorFlash] = None):
        self.base = base_addr
        self.size = 0x200
        self.name = name
        self.flash = flash_device
        self.reset()

    def reset(self):
        self.ctl = 0x00000004
        self.clkdiv = 0
        self.ssctl = 0x00000000
        self.pdmactl = 0
        self.fifoctl = 0
        self.status = 0x00010000 # TXEMPTY=1, BUSY=0
        self.rx_data = 0
        if self.flash:
            self.flash.reset()

    def read(self, offset: int, size: int) -> int:
        offset &= ~3
        if offset == 0x00:
            return self.ctl
        elif offset == 0x04:
            return self.clkdiv
        elif offset == 0x08:
            return self.ssctl
        elif offset == 0x10:
            return self.fifoctl
        elif offset == 0x14:
            # STATUS: bit 16 is TXEMPTY (1), bit 15 is BUSY (0), bit 8 is RXEMPTY (0 when rx available)
            return self.status
        elif offset == 0x30:
            # RX register: reading returns received byte and marks RX empty
            val = self.rx_data
            self.status |= (1 << 8) # RXEMPTY
            return val
        return 0

    def write(self, offset: int, size: int, value: int):
        offset &= ~3
        value &= 0xFFFFFFFF
        if offset == 0x00:
            self.ctl = value
        elif offset == 0x04:
            self.clkdiv = value
        elif offset == 0x08:
            self.ssctl = value
            # Bit 0 is SS0 pin drive
            if self.flash:
                # Active low: SS0=1 means selected/low, SS0=5 means deselected
                cs_active = bool(value & 1) and not bool(value & 4)
                self.flash.set_cs(cs_active)
        elif offset == 0x20:
            # TX register: transmit byte
            tx_byte = value & 0xFF
            rx_byte = 0x00
            if self.flash:
                rx_byte = self.flash.transfer_byte(tx_byte)
            self.rx_data = rx_byte
            self.status &= ~(1 << 8) # RX data available
            self.status |= (1 << 16) # TXEMPTY
            self.status &= ~(1 << 15) # BUSY=0
