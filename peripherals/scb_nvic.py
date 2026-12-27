"""
ARM Cortex-M4F System Control Block (SCB), SysTick, and NVIC Model.
Handles interrupt enablement, pending state, priorities, SysTick 1 ms timer,
and PendSV scheduling for RT-Thread Nano.
"""

from typing import Dict, List, Optional, Callable


class ScbNvic:
    """ARM Cortex-M4 SCB/NVIC at 0xE000E000..0xE000EDFF."""
    def __init__(self, on_soft_reset: Optional[Callable[[], None]] = None):
        self.base = 0xE000E000
        self.size = 0x1000
        self.on_soft_reset = on_soft_reset
        self.reset()

    def reset(self):
        # SysTick
        self.systick_ctrl = 0
        self.systick_load = 95999
        self.systick_val = 0

        # NVIC (up to 128 external interrupts, 4 words)
        self.nvic_iser = [0] * 4
        self.nvic_ispr = [0] * 4
        self.nvic_ipr = [0] * 128  # Priority per IRQ

        # SCB
        self.cpuid = 0x410FC241  # Cortex-M4 r0p1
        self.icsr = 0            # Bit 28: PENDSVSET, Bit 26: PENDSTSET
        self.vtor = 0x00020000   # Application Vector Table Offset
        self.aircr = 0xFA050000
        self.scr = 0
        self.ccr = 0x00000200
        self.shpr = [0] * 3
        self.shcsr = 0
        self.cpacr = 0x00F00000  # CP10/CP11 full access enabled

    def set_irq_pending(self, irq_num: int):
        word_idx = irq_num // 32
        bit_idx = irq_num % 32
        if word_idx < len(self.nvic_ispr):
            self.nvic_ispr[word_idx] |= (1 << bit_idx)

    def clear_irq_pending(self, irq_num: int):
        word_idx = irq_num // 32
        bit_idx = irq_num % 32
        if word_idx < len(self.nvic_ispr):
            self.nvic_ispr[word_idx] &= ~(1 << bit_idx)

    def is_irq_pending_and_enabled(self, irq_num: int) -> bool:
        word_idx = irq_num // 32
        bit_idx = irq_num % 32
        if word_idx < len(self.nvic_ispr):
            return bool((self.nvic_ispr[word_idx] & (1 << bit_idx)) and (self.nvic_iser[word_idx] & (1 << bit_idx)))
        return False

    def is_pendsv_pending(self) -> bool:
        return bool(self.icsr & (1 << 28))

    def clear_pendsv_pending(self):
        self.icsr &= ~(1 << 28)

    def set_pendsv_pending(self):
        self.icsr |= (1 << 28)

    def is_systick_pending(self) -> bool:
        return bool(self.icsr & (1 << 26))

    def clear_systick_pending(self):
        self.icsr &= ~(1 << 26)

    def step_systick(self):
        """Simulate 1 ms virtual time tick."""
        if self.systick_ctrl & 1:  # ENABLE bit 0
            self.systick_ctrl |= (1 << 16)  # COUNTFLAG
            if self.systick_ctrl & 2:       # TICKINT bit 1
                self.icsr |= (1 << 26)      # Pend SysTick

    def read(self, offset: int, size: int) -> int:
        offset &= ~3
        # SysTick
        if offset == 0x010:
            val = self.systick_ctrl
            self.systick_ctrl &= ~(1 << 16)  # Clear COUNTFLAG on read
            return val
        elif offset == 0x014:
            return self.systick_load
        elif offset == 0x018:
            return self.systick_val

        # NVIC ISER (0x100..0x10C)
        elif 0x100 <= offset <= 0x10C:
            idx = (offset - 0x100) // 4
            return self.nvic_iser[idx]
        # NVIC ICER (0x180..0x18C)
        elif 0x180 <= offset <= 0x18C:
            idx = (offset - 0x180) // 4
            return self.nvic_iser[idx]
        # NVIC ISPR (0x200..0x20C)
        elif 0x200 <= offset <= 0x20C:
            idx = (offset - 0x200) // 4
            return self.nvic_ispr[idx]
        # NVIC ICPR (0x280..0x28C)
        elif 0x280 <= offset <= 0x28C:
            idx = (offset - 0x280) // 4
            return self.nvic_ispr[idx]

        # SCB
        elif offset == 0xD00:
            return self.cpuid
        elif offset == 0xD04:
            return self.icsr
        elif offset == 0xD08:
            return self.vtor
        elif offset == 0xD0C:
            return self.aircr
        elif offset == 0xD10:
            return self.scr
        elif offset == 0xD14:
            return self.ccr
        elif offset == 0xD18:
            return self.shpr[0]
        elif offset == 0xD1C:
            return self.shpr[1]
        elif offset == 0xD20:
            return self.shpr[2]
        elif offset == 0xD24:
            return self.shcsr
        elif offset == 0xD88:
            return self.cpacr
        return 0

    def write(self, offset: int, size: int, value: int):
        offset &= ~3
        value &= 0xFFFFFFFF
        # SysTick
        if offset == 0x010:
            self.systick_ctrl = value & 0x00010007
        elif offset == 0x014:
            self.systick_load = value & 0x00FFFFFF
        elif offset == 0x018:
            self.systick_val = 0  # Clear on write

        # NVIC ISER
        elif 0x100 <= offset <= 0x10C:
            idx = (offset - 0x100) // 4
            self.nvic_iser[idx] |= value
        # NVIC ICER
        elif 0x180 <= offset <= 0x18C:
            idx = (offset - 0x180) // 4
            self.nvic_iser[idx] &= ~value
        # NVIC ISPR
        elif 0x200 <= offset <= 0x20C:
            idx = (offset - 0x200) // 4
            self.nvic_ispr[idx] |= value
        # NVIC ICPR
        elif 0x280 <= offset <= 0x28C:
            idx = (offset - 0x280) // 4
            self.nvic_ispr[idx] &= ~value

        # SCB
        elif offset == 0xD04:
            # ICSR
            if value & (1 << 28):  # PENDSVSET
                self.icsr |= (1 << 28)
            if value & (1 << 27):  # PENDSVCLR
                self.icsr &= ~(1 << 28)
            if value & (1 << 26):  # PENDSTSET
                self.icsr |= (1 << 26)
            if value & (1 << 25):  # PENDSTCLR
                self.icsr &= ~(1 << 26)
        elif offset == 0xD08:
            self.vtor = value
        elif offset == 0xD0C:
            # AIRCR: requires VECTKEY 0x5FA
            if (value >> 16) == 0x05FA:
                self.aircr = value
                if value & 4:  # SYSRESETREQ
                    if self.on_soft_reset:
                        self.on_soft_reset()
        elif offset == 0xD10:
            self.scr = value
        elif offset == 0xD14:
            self.ccr = value
        elif offset == 0xD18:
            self.shpr[0] = value
        elif offset == 0xD1C:
            self.shpr[1] = value
        elif offset == 0xD20:
            self.shpr[2] = value
        elif offset == 0xD24:
            self.shcsr = value
        elif offset == 0xD88:
            self.cpacr = value
