"""
Nuvoton NuMicro M480 UART2 Controller Peripheral Model.
Connects the M480 MCU to the virtual BLE controller bridge.
Triggers UART2 IRQ 48 on incoming BLE bytes and collects transmitted frames.
"""

from typing import List, Optional, Callable


class Uart2Peripheral:
    """M480 UART2 at 0x40072000."""
    def __init__(self, irq_callback: Optional[Callable[[int], None]] = None, on_tx_byte: Optional[Callable[[int], None]] = None):
        self.base = 0x40072000
        self.size = 0x200
        self.irq_callback = irq_callback
        self.on_tx_byte = on_tx_byte
        self.rx_fifo: List[int] = []
        self.tx_buffer = bytearray()
        self.reset()

    def reset(self):
        self.rx_fifo.clear()
        self.tx_buffer.clear()
        self.inten = 0
        self.fifo = 0
        self.line = 0
        self.baud = 0
        self.fifosts = (1 << 28) | (1 << 14) # TXEMPTY=1 (bit 28), RXEMPTY=1 (bit 14)
        self.intsts = (1 << 9) | (1 << 1)    # THREINT=1 (bit 9), THREIF=1 (bit 1)

    def inject_rx_bytes(self, data: bytes):
        """Called by BLE bridge when incoming packet bytes arrive from virtual BLE."""
        for b in data:
            self.rx_fifo.append(b & 0xFF)
        self._update_status()
        if (self.inten & 1) and self.rx_fifo and self.irq_callback: # RDAIEN
            self.irq_callback(48) # IRQ 48 = UART2_IRQHandler

    def _update_status(self):
        if self.rx_fifo:
            self.fifosts &= ~(1 << 14)             # RX not empty (clear RXEMPTY bit 14)
            self.fifosts |= 1                      # RDAIF bit 0
            self.intsts |= (1 << 12) | (1 << 8) | 1 # RXTOINT (bit 12), RDAINT (bit 8), RDAIF (bit 0)
        else:
            self.fifosts |= (1 << 14)              # RXEMPTY bit 14
            self.fifosts &= ~1
            self.intsts &= ~((1 << 12) | (1 << 8) | 1)

    def read(self, offset: int, size: int) -> int:
        offset &= ~3
        if offset == 0x00:
            # DAT (RBR): read received byte from RX FIFO
            if self.rx_fifo:
                val = self.rx_fifo.pop(0)
                self._update_status()
                return val
            return 0
        elif offset == 0x04:
            return self.inten
        elif offset == 0x08:
            return self.fifo
        elif offset == 0x0C:
            return self.line
        elif offset == 0x18:
            return self.fifosts
        elif offset == 0x1C:
            return self.intsts
        elif offset == 0x24:
            return self.baud
        return 0

    def write(self, offset: int, size: int, value: int):
        offset &= ~3
        value &= 0xFFFFFFFF
        if offset == 0x00:
            # DAT (THR): transmit byte
            byte_val = value & 0xFF
            self.tx_buffer.append(byte_val)
            if self.on_tx_byte:
                self.on_tx_byte(byte_val)
        elif offset == 0x04:
            self.inten = value
            if (self.inten & 1) and self.rx_fifo and self.irq_callback:
                self.irq_callback(48)
        elif offset == 0x08:
            self.fifo = value
            if value & 2: # RXRST
                self.rx_fifo.clear()
                self._update_status()
        elif offset == 0x0C:
            self.line = value
        elif offset == 0x24:
            self.baud = value
