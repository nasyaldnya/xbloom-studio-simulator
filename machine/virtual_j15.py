"""
Full-System Virtual xBloom J15 Machine (Firmware-in-the-Loop Digital Twin).
Integrates:
- M480Mcu (ARM Cortex-M4F executing unmodified J15 firmware)
- BleBridge (GATT FFE1/FFE2 + UART2 co-processor interface)
- DisplayDecoder (Front-panel 36x8 dot-matrix display)
- Physics models (Boiler temperature, flowmeter pump pulses, grinder QEI0, scale HX711)
- Front-panel physical controls (Knobs 1-3 rotation and push buttons via AW9523B)
- Per-run SPI flash model
- Thread-safe execution lock
"""

import struct
import threading
import time
from typing import Optional, Dict, Any, List
from unicorn import arm_const as ac

from mcu.m480_mcu import M480Mcu
from wireless.ble_bridge import BleBridge, BlePacket
from machine.display_decoder import DisplayDecoder


SCREEN_NAMES = {
    0: "BOOT_INIT",
    1: "HOME_IDLE",
    2: "GRIND_ADJUST",
    3: "BREW_SETTINGS",
    4: "POUR_SETTINGS",
    5: "SCALE",
    10: "MENU_OPTIONS",
    21: "TEMP_UNIT_SELECT",
    22: "SCREEN_22",
    23: "WEIGHT_UNIT_SELECT",
    25: "WATER_SRC_SELECT",
    34: "GRINDING",
    35: "POURING",
    36: "SCREEN_36",  # Also observed between 40512 and idle after a brew.
    37: "SPLASH_TRANS",
    38: "SPLASH_XBLOOM",
    39: "ADJUSTMENT_CALIBRATION",
    40: "FAULT_ERROR",
    41: "STANDBY_SLEEP",
}


class VirtualJ15:
    """
    Virtual xBloom J15 Control System.
    Strictly isolated: does not communicate with or touch any physical hardware.
    """
    def __init__(self, image: bytes, initial_spi_flash: Optional[bytes] = None):
        self.lock = threading.RLock()
        self.display_decoder = DisplayDecoder()
        self.mcu = M480Mcu(image,
            spi_flash_image=initial_spi_flash,
            on_display_frame=self._on_display_frame
        )
        self.mcu.bus.eadc.ntc_table = struct.unpack_from("<110I", self.mcu.firmware_data, self.mcu.manifest["ntc"])
        self.ble = BleBridge(self.mcu.bus.uart2)
        self.ble.get_virtual_time_ms = lambda: self.mcu.virtual_time_ms

        # Thermal Physics
        self.boiler_temp_c = 25.0
        self.ambient_temp_c = 25.0
        self.mains_hz = 50
        self.heater_w = 1400.0
        self.separate_inlet = False
        self.ntc_tau_s = 0.0
        self.sensor_c = self.ambient_temp_c
        self.thermal_mass = 120.0  # J/K
        self.cooling_coeff = 0.05  # W/K

        # Water & Flowmeter Physics
        self.tank_present = True
        self.plumbed_source = False
        self.dispensed_water_ml = 0.0
        self.flow_residual = 0.0
        self.tank_ml = 800.0
        self.pump_ml_s = 0.0

        # Scale Weight (grams)
        self.scale_weight_g = 0.0
        self.collect_filtrate = False
        self.filter_input_ml = 0.0
        self.priming = True

        # Boot & Run state
        self.is_booted = False
        self.is_running = False
        self.is_paused = False
        self._bg_thread: Optional[threading.Thread] = None
        self._stop_bg = threading.Event()

    def _on_display_frame(self, frame_bytes: bytes):
        self.display_decoder.update_frame(frame_bytes, self.mcu.virtual_time_ms)

    def boot(self, initial_ms: int = 1500):
        """
        Run startup boot sequence.
        Executes C-runtime initialization, RT-Thread startup, launches the application
        threads, and steps virtual time to reach the operating state.
        """
        with self.lock:
            # Execute ARM C-runtime scatterload and kernel initialization burst
            curr_pc = self.mcu.mu.reg_read(ac.UC_ARM_REG_PC)
            self.mcu.mu.emu_start(curr_pc | 1, 0xFFFFFFFF, count=2000000)

            # Step virtual time to allow threads to complete initial hardware checks
            self.step(initial_ms)
            self.is_booted = True

    def heater_gate(self):
        pc = self.mcu.bus.gpio.ports[2]
        return float((pc.mode >> 24) & 3 == 1 and bool(pc.dout & 0x1000))

    def step(self, ms: int = 1):
        """
        Step simulation virtual time by ms milliseconds.
        Updates thermal and hydraulic physics, drives virtual MCU execution slices.
        """
        with self.lock:
            for _ in range(ms):
                # Thermal physics step (1 ms)
                # PB2 zero crossing, 50 Hz mains. Firmware controls PC12.
                self.mcu.bus.gpio.ports[1].set_pin_input(2, (self.mcu.virtual_time_ms * self.mains_hz * 2) % 1000 < 500)
                heater_duty = self.heater_gate()
                heater_power_watts = heater_duty * self.heater_w  # 1400W heater
                heat_loss_watts = (self.boiler_temp_c - self.ambient_temp_c) * self.cooling_coeff
                bus = self.mcu.bus
                pump_mux = (bus.sys.regs.get(0x54, 0) >> 16) & 15
                drive = bus.epwm0.output_fraction(4) if pump_mux == 10 else 0
                self.pump_ml_s = 8.0 * drive if self.tank_present else 0.0
                water = min(self.tank_ml, self.pump_ml_s / 1000)
                self.tank_ml -= water
                if not self.tank_ml and self.tank_present:
                    self.set_water_tank(False)
                self.dispensed_water_ml += water
                if self.collect_filtrate and water:
                    # Initial full-speed line fill bypasses the server in this rig.
                    if drive < 0.99:
                        self.priming = False
                    if not self.priming:
                        self.filter_input_ml += water
                        retained = 2.0 * bus.burr.ground_g
                        self.set_scale_weight_grams(max(0.0, self.filter_input_ml - retained))
                self.flow_residual += water
                if self.flow_residual >= 0.3875:
                    self.flow_residual -= 0.3875
                    bus.gpio.trigger_flowmeter_pulse()
                water_loss = 4184 * water * (self.boiler_temp_c - self.ambient_temp_c)
                net_power = heater_power_watts - heat_loss_watts - water_loss
                dt_sec = 0.001
                self.boiler_temp_c += (net_power * dt_sec) / self.thermal_mass
                self.sensor_c += (self.boiler_temp_c - self.sensor_c) * dt_sec / (self.ntc_tau_s + dt_sec)
                # V12.0D.530: 0x237a0 uses inlet for feed-forward, 0x29932 outlet for error.
                inlet = self.ambient_temp_c if self.separate_inlet else self.sensor_c
                self.mcu.bus.eadc.set_temperatures(inlet, self.sensor_c)

                # Step MCU virtual time slice
                self.mcu.step_virtual_time_ms(1)

    def click_knob(self, knob_num: int, hold_ms: int = 60, release_ms: int = 60):
        """
        Simulate pressing and releasing a knob push button:
        knob_num:
        1: Grind Knob (Enc 1)
        2: Temp / Brew Knob (Enc 2)
        3: Pour / Accept Knob (Enc 3)
        """
        with self.lock:
            self.mcu.bus.i2c2.aw9523b.set_button(knob_num, pressed=True)
            self.step(hold_ms)
            self.mcu.bus.i2c2.aw9523b.set_button(knob_num, pressed=False)
            self.step(release_ms)

    def double_click_knob(self, knob_num: int):
        """Perform 2 clicks on a knob button."""
        with self.lock:
            for _ in range(2):
                self.click_knob(knob_num, hold_ms=50, release_ms=50)
            self.step(50)

    def triple_click_knob(self, knob_num: int):
        """Perform 3 rapid clicks on a knob button."""
        with self.lock:
            for _ in range(3):
                self.click_knob(knob_num, hold_ms=40, release_ms=40)
            self.step(100)

    def long_press_knob(self, knob_num: int, duration_ms: int = 1200):
        """Hold a knob button for long-press detection (>1000 ms)."""
        with self.lock:
            self.mcu.bus.i2c2.aw9523b.set_button(knob_num, pressed=True)
            self.step(duration_ms)
            self.mcu.bus.i2c2.aw9523b.set_button(knob_num, pressed=False)
            self.step(100)

    def rotate_knob(self, knob_num: int, steps: int):
        """
        Rotate a knob by 'steps' clicks.
        steps > 0: Clockwise
        steps < 0: Counter-clockwise
        """
        with self.lock:
            direction = 1 if steps > 0 else -1
            for _ in range(abs(steps)):
                pulse_patterns = self.mcu.bus.i2c2.aw9523b.pulse_knob(knob_num, direction)
                for pattern in pulse_patterns:
                    self.mcu.bus.i2c2.aw9523b.regs[0x01] = (self.mcu.bus.i2c2.aw9523b.regs[0x01] & ~0x3F) | (pattern & 0x3F)
                    self.step(5)
                self.mcu.bus.i2c2.aw9523b.regs[0x01] |= 0x3F
                self.step(20)

    # -------------------------------------------------------------------------
    # Water & Physical Sensor Simulation
    # -------------------------------------------------------------------------
    def set_water_tank(self, present: bool):
        """Set water tank sensor on PF9 (1=present, 0=removed)."""
        with self.lock:
            self.tank_present = present
            self.mcu.bus.gpio.set_water_tank_present(present)

    def inject_flowmeter_pulses(self, pulses: int):
        """Inject pulses on PA6 water flowmeter pin."""
        with self.lock:
            for _ in range(pulses):
                self.mcu.bus.gpio.trigger_flowmeter_pulse()
                self.step(2)

    def set_scale_weight_grams(self, grams: float):
        """Update scale weight via HX711 24-bit ADC on PA3/PA7."""
        with self.lock:
            self.scale_weight_g = grams
            # Approximate gain measured with stepped raw input on V12.0D.530.
            raw = int(grams * 1470.0) + 0x001000
            self.mcu.bus.gpio.set_scale_raw(raw)

    def get_active_screen(self) -> int:
        """Read active screen ID from SRAM 0x200024F4."""
        return self.mcu.read_sram_word(0x200024F4)

    def get_screen_name(self) -> str:
        scr = self.get_active_screen()
        return SCREEN_NAMES.get(scr, f"SCREEN_{scr}")
