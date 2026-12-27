"""
Nuvoton NuMicro M480 (ARM Cortex-M4F) Virtual MCU Platform.
Executes immutable J15 firmware with full NVIC exception entry/exit,
deterministic SysTick virtual time progression, and complete MMIO integration.
"""

import os
import struct
from typing import Dict, List, Optional, Tuple, Callable, Any
import unicorn as uc
import unicorn.arm_const as ac

from profiles import load_verified_firmware
from peripherals.mmio_bus import MmioBus


class M480Mcu:
    """
    Firmware-in-the-Loop M480 Virtual MCU Platform.
    Enforces read-only immutable execution of J15 firmware.
    """
    def __init__(self, image: bytes,
                 spi_flash_image: Optional[bytes] = None,
                 on_tx_byte: Optional[Callable[[int], None]] = None,
                 on_display_frame: Optional[Callable[[bytes], None]] = None):

        self.on_tx_byte = on_tx_byte
        self.on_display_frame = on_display_frame
        self.firmware_data, self.manifest = load_verified_firmware(image)

        # Initialize Unicorn ARM Cortex-M4F engine (Thumb + M-Class)
        self.mu = uc.Uc(uc.UC_ARCH_ARM, uc.UC_MODE_THUMB | uc.UC_MODE_MCLASS)
        self.mu.ctl_set_cpu_model(ac.UC_CPU_ARM_CORTEX_M4)

        # 512 KB APROM Flash: 0x00000000..0x00080000
        # Application image mapped at 0x00020000 and mirrored at 0x00000000 for vector table
        self.flash_mem = bytearray(b'\xFF' * 0x80000)
        self.flash_mem[0x20000:0x20000 + len(self.firmware_data)] = self.firmware_data
        self.flash_mem[0:len(self.firmware_data)] = self.firmware_data
        self.mu.mem_map(0x00000000, 0x80000, uc.UC_PROT_ALL)
        self.mu.mem_write(0x00000000, bytes(self.flash_mem))

        # 128 KB SRAM: 0x20000000..0x20020000
        self.sram_size = 0x20000
        self.mu.mem_map(0x20000000, self.sram_size, uc.UC_PROT_ALL)

        # Peripheral & System MMIO Pages
        self.mu.mem_map(0x40000000, 0x100000, uc.UC_PROT_ALL) # Peripherals (4KB/64KB blocks)
        self.mu.mem_map(0x50080000, 0x10000, uc.UC_PROT_ALL)  # CRPT
        self.mu.mem_map(0xE000E000, 0x2000, uc.UC_PROT_ALL)   # SCB / NVIC / SysTick

        # Instantiate MMIO Bus
        self.bus = MmioBus(
            flash_memory=self.flash_mem,
            spi_flash_image=spi_flash_image,
            irq_callback=self._on_peripheral_irq,
            on_tx_byte=self.on_tx_byte,
            on_display_frame=self.on_display_frame,
            on_soft_reset=self.reset
        )

        # Execution metrics and state
        self.virtual_time_ms = 0
        self.total_cycles = 0
        self.active_irqs: List[int] = []
        self.in_exception = False

        self._setup_hooks()
        self.reset()

    def reset(self):
        """Perform MCU cold/warm power-on reset."""
        # Clear SRAM
        self.mu.mem_write(0x20000000, bytes(b'\x00' * self.sram_size))

        # Reset MMIO Bus and peripherals
        self.bus.reset()

        # Re-populate initial hardware registers
        self.mu.mem_write(0x40000000, struct.pack('<I', 0x00D48700)) # PDID
        self.mu.mem_write(0x40000004, struct.pack('<I', 0x00000001)) # RSTSTS
        self.mu.mem_write(0x40000250, struct.pack('<I', 0x000000FF)) # CLK STATUS
        self.mu.mem_write(0xE000ED00, struct.pack('<I', 0x410FC241)) # CPUID
        self.mu.mem_write(0xE000ED88, struct.pack('<I', 0x00F00000)) # CPACR (FPU full access)

        # Vector table vectors
        init_msp = struct.unpack_from('<I', self.firmware_data, 0)[0]
        reset_vec = struct.unpack_from('<I', self.firmware_data, 4)[0]

        self.mu.reg_write(ac.UC_ARM_REG_MSP, init_msp)
        self.mu.reg_write(ac.UC_ARM_REG_PSP, 0)
        self.mu.reg_write(ac.UC_ARM_REG_SP, init_msp)
        self.mu.reg_write(ac.UC_ARM_REG_CONTROL, 0)
        self.mu.reg_write(ac.UC_ARM_REG_PRIMASK, 0)
        self.mu.reg_write(ac.UC_ARM_REG_FPEXC, 0x40000000)
        self.mu.reg_write(ac.UC_ARM_REG_PC, reset_vec)

        self.active_irqs.clear()
        self.in_exception = False

    def _setup_hooks(self):
        # MMIO read/write hooks
        def hook_mem_read(u, access, addr, size, value, user_data):
            val = self.bus.read(addr, size)
            if size == 1:
                u.mem_write(addr, bytes([val & 0xFF]))
            elif size == 2:
                u.mem_write(addr, struct.pack('<H', val & 0xFFFF))
            elif size == 4:
                u.mem_write(addr, struct.pack('<I', val & 0xFFFFFFFF))

        def hook_mem_write(u, access, addr, size, value, user_data):
            self.bus.write(addr, size, value)

        self.mu.hook_add(uc.UC_HOOK_MEM_READ, hook_mem_read, begin=0x40000000, end=0x40100000)
        self.mu.hook_add(uc.UC_HOOK_MEM_WRITE, hook_mem_write, begin=0x40000000, end=0x40100000)
        self.mu.hook_add(uc.UC_HOOK_MEM_READ, hook_mem_read, begin=0xE000E000, end=0xE0010000)
        self.mu.hook_add(uc.UC_HOOK_MEM_WRITE, hook_mem_write, begin=0xE000E000, end=0xE0010000)

        # Exception Return hook
        def on_intr(u, intno, user_data):
            pc = u.reg_read(ac.UC_ARM_REG_PC)
            if pc >= 0xF0000000:
                self._handle_exception_return()
                hook_step(u, 0, 0, None)

        self.mu.hook_add(uc.UC_HOOK_INTR, on_intr)

        # Synchronous PendSV delivery hook on code execution
        def hook_step(u, address, size, user_data):
            if self.bus.scb_nvic.is_pendsv_pending():
                primask = u.reg_read(ac.UC_ARM_REG_PRIMASK)
                if primask == 0 and not self.in_exception:
                    self.bus.scb_nvic.clear_pendsv_pending()
                    self._enter_exception(0x0002029E, 14)

        # V12.0D.530: after restoring PRIMASK, pending PendSV, or enabling interrupts.
        for pc in (0x2027C, 0x2029C, 0x20304, 0x2034E):
            self.mu.hook_add(uc.UC_HOOK_CODE, hook_step, begin=pc, end=pc)

    def _enter_exception(self, vec_addr: int, exc_num: int):
        ctrl = self.mu.reg_read(ac.UC_ARM_REG_CONTROL)
        use_psp = bool(ctrl & 2) and not self.in_exception
        sp_reg = ac.UC_ARM_REG_PSP if use_psp else ac.UC_ARM_REG_MSP
        curr_sp = self.mu.reg_read(sp_reg)

        r0 = self.mu.reg_read(ac.UC_ARM_REG_R0)
        r1 = self.mu.reg_read(ac.UC_ARM_REG_R1)
        r2 = self.mu.reg_read(ac.UC_ARM_REG_R2)
        r3 = self.mu.reg_read(ac.UC_ARM_REG_R3)
        r12 = self.mu.reg_read(ac.UC_ARM_REG_R12)
        lr = self.mu.reg_read(ac.UC_ARM_REG_LR)
        ret_pc = self.mu.reg_read(ac.UC_ARM_REG_PC)
        xpsr = self.mu.reg_read(ac.UC_ARM_REG_XPSR)

        # Cortex-M CCR.STKALIGN rule: 8-byte align stack frame
        if curr_sp & 4:
            xpsr |= (1 << 9)
            new_sp = curr_sp - 36
        else:
            xpsr &= ~(1 << 9)
            new_sp = curr_sp - 32

        # Push 8-word Cortex-M stack frame
        frame = struct.pack('<8I', r0, r1, r2, r3, r12, lr, ret_pc, xpsr)
        self.mu.mem_write(new_sp, frame)
        self.mu.reg_write(sp_reg, new_sp)

        # Switch to privileged MSP in handler mode
        self.mu.reg_write(ac.UC_ARM_REG_CONTROL, 0)

        # EXC_RETURN
        exc_return = 0xFFFFFFFD if use_psp else 0xFFFFFFF9
        self.mu.reg_write(ac.UC_ARM_REG_LR, exc_return)
        self.mu.reg_write(ac.UC_ARM_REG_PC, vec_addr | 1)
        self.active_irqs.append(exc_num)
        self.in_exception = True

    def _handle_exception_return(self):
        exc_ret = self.mu.reg_read(ac.UC_ARM_REG_PC)
        if exc_ret < 0xF0000000:
            exc_ret = self.mu.reg_read(ac.UC_ARM_REG_LR)
        use_psp = bool(exc_ret & 4)
        sp_reg = ac.UC_ARM_REG_PSP if use_psp else ac.UC_ARM_REG_MSP
        sp = self.mu.reg_read(sp_reg)

        frame = self.mu.mem_read(sp, 32)
        r0, r1, r2, r3, r12, prev_lr, ret_pc, xpsr = struct.unpack('<8I', frame)

        self.mu.reg_write(ac.UC_ARM_REG_R0, r0)
        self.mu.reg_write(ac.UC_ARM_REG_R1, r1)
        self.mu.reg_write(ac.UC_ARM_REG_R2, r2)
        self.mu.reg_write(ac.UC_ARM_REG_R3, r3)
        self.mu.reg_write(ac.UC_ARM_REG_R12, r12)
        self.mu.reg_write(ac.UC_ARM_REG_LR, prev_lr)

        # Unstack 36 bytes if bit 9 of xPSR was set, otherwise 32 bytes
        frame_size = 36 if (xpsr & (1 << 9)) else 32
        self.mu.reg_write(sp_reg, sp + frame_size)
        self.mu.reg_write(ac.UC_ARM_REG_CONTROL, 2 if use_psp else 0)
        self.mu.reg_write(ac.UC_ARM_REG_PC, ret_pc | 1)

        if self.active_irqs:
            self.active_irqs.pop()
        self.in_exception = bool(self.active_irqs)

    def _on_peripheral_irq(self, irq_num: int):
        self.bus.scb_nvic.set_irq_pending(irq_num)

    def _get_vector_address(self, vec_idx: int) -> int:
        vtor = self.bus.scb_nvic.vtor
        val_bytes = self.mu.mem_read(vtor + vec_idx * 4, 4)
        return struct.unpack('<I', val_bytes)[0] & ~1

    def step_virtual_time_ms(self, ms: int = 1):
        """
        Advance virtual simulation time by ms milliseconds.
        Drives SysTick, timers, interrupt checks, and CPU thread scheduling.
        """
        for _ in range(ms):
            self.virtual_time_ms += 1
            self.bus.step(1000) # 1000 us
            self.bus.scb_nvic.step_systick()

            # Step until PRIMASK is 0 (drain short critical sections)
            retries = 0
            while self.mu.reg_read(ac.UC_ARM_REG_PRIMASK) == 1 and not self.in_exception and retries < 10:
                curr_pc = self.mu.reg_read(ac.UC_ARM_REG_PC)
                self.mu.emu_start(curr_pc | 1, 0xFFFFFFFF, count=20)
                retries += 1

            # Deliver SysTick first
            if self.bus.scb_nvic.is_systick_pending() and not self.in_exception:
                if self.mu.reg_read(ac.UC_ARM_REG_PRIMASK) == 0:
                    self.bus.scb_nvic.clear_systick_pending()
                    systick_vec = self._get_vector_address(15)
                    self._enter_exception(systick_vec, 15)

            # Execute SysTick slice
            curr_pc = self.mu.reg_read(ac.UC_ARM_REG_PC)
            self.mu.emu_start(curr_pc | 1, 0xFFFFFFFF, count=4000)

            # Drain any short critical section left by SysTick
            retries = 0
            while self.mu.reg_read(ac.UC_ARM_REG_PRIMASK) == 1 and not self.in_exception and retries < 20:
                curr_pc = self.mu.reg_read(ac.UC_ARM_REG_PC)
                self.mu.emu_start(curr_pc | 1, 0xFFFFFFFF, count=50)
                retries += 1

            # Deliver peripheral IRQs
            if self.mu.reg_read(ac.UC_ARM_REG_PRIMASK) == 0 and not self.in_exception:
                for irq in (48, 16, 17, 18, 19, 20, 21, 72, 88, 84, 32, 33, 34, 35, 42):
                    if self.bus.scb_nvic.is_irq_pending_and_enabled(irq):
                        self.bus.scb_nvic.clear_irq_pending(irq)
                        vec_addr = self._get_vector_address(16 + irq)
                        self._enter_exception(vec_addr, 16 + irq)
                        curr_pc = self.mu.reg_read(ac.UC_ARM_REG_PC)
                        self.mu.emu_start(curr_pc | 1, 0xFFFFFFFF, count=3000)
                        if self.in_exception or self.mu.reg_read(ac.UC_ARM_REG_PRIMASK):
                            break

            # Main thread execution slice
            curr_pc = self.mu.reg_read(ac.UC_ARM_REG_PC)
            self.mu.emu_start(curr_pc | 1, 0xFFFFFFFF, count=6000)

    def read_sram_word(self, addr: int) -> int:
        return struct.unpack('<I', self.mu.mem_read(addr, 4))[0]

    def read_sram_bytes(self, addr: int, size: int) -> bytes:
        return bytes(self.mu.mem_read(addr, size))

    def write_sram_word(self, addr: int, value: int):
        self.mu.mem_write(addr, struct.pack('<I', value & 0xFFFFFFFF))
