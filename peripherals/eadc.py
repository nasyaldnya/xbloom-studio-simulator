"""
Nuvoton NuMicro M480 EADC (Enhanced 12-bit ADC) Peripheral Model.
Converts physical temperature and voltage into 12-bit ADC counts and triggers EADC00 IRQ 42.
"""

from typing import Dict, Optional, Callable


class EadcPeripheral:
    """M480 EADC at 0x40043000."""
    def __init__(self, irq_callback: Optional[Callable[[int], None]] = None):
        self.base = 0x40043000
        self.size = 0x200
        self.irq_callback = irq_callback
        # Thermistor model parameters:
        # Default ~25 °C ambient -> ~3100 ADC counts
        # At 90 °C -> ~820 ADC counts (NTC negative temp coefficient)
        self.boiler_temp_c = 25.0
        self.thermoblock_temp_c = 25.0
        self.motor_ma = 0.0
        self.line_voltage = 220.0
        self.ntc_table = None
        self.vbus_voltage_v = 24.0  # Main DC bus voltage (24V)
        self.reset()

    def reset(self):
        self.dat = [0] * 19
        self.ctl = 0
        self.sctl = list(range(19))
        self.intsrc = 0
        self.swtrg = 0
        self.status0 = 0
        self.status2 = 0
        self.pending_irq = False
        self._update_adc_data()

    def step(self, us_elapsed: int):
        if self.pending_irq:
            # ADINT0 end of conversion can start another scan, once per tick.
            self.pending_irq = bool(self.ctl & 4) and any(
                (cfg >> 16) & 31 == 2 and self.intsrc & (1 << index)
                for index, cfg in enumerate(self.sctl))
            self.status2 |= 1 # ADIF0
            if self.irq_callback:
                self.irq_callback(42)

    def _temp_to_adc(self, temp_c: float) -> int:
        """Approximate NTC 100K 12-bit ADC value on 3.3V reference."""
        # Simple monotonic model: 0°C -> 3600, 25°C -> 3000, 95°C -> 800, 100°C -> 700
        adc = int(3000.0 - (temp_c - 25.0) * 31.4)
        return max(100, min(4095, adc))

    def _update_adc_data(self):
        # Channel 0: Boiler thermistor
        # Channel 1: Thermoblock output thermistor
        # Channel 2: 24V supply voltage sense (~2048 counts for nominal 24V)
        # Channel 3: Motor current sense (0 counts when idle)
        # Bit 17 (0x20000) is the VALID flag in Nuvoton EADC DATx registers
        adc_boiler = self._temp_to_adc(self.boiler_temp_c)
        adc_thermo = self._temp_to_adc(self.thermoblock_temp_c)
        adc_vbus = int((self.vbus_voltage_v / 30.0) * 4095) & 0xFFF

        inputs = [adc_boiler, adc_thermo, adc_vbus] + [2048] * 9
        inputs[6] = min(4095, round((700 + self.motor_ma * .45) * 4096 / 5000))
        inputs[7] = round(self.line_voltage * 4096 / 540)
        if self.ntc_table:
            for ch, temp, divider in ((10, self.boiler_temp_c, 100000),
                                      (11, self.thermoblock_temp_c, 10000)):
                t = min(109, max(0, temp))
                i = int(t)
                r = self.ntc_table[i] + (t-i)*(self.ntc_table[min(109,i+1)]-self.ntc_table[i])
                inputs[ch] = min(4095, round(4505.6*r/(r+divider)))
        for i, config in enumerate(self.sctl):
            channel = config & 31
            self.dat[i] = 0x20000 | (inputs[channel] if channel < len(inputs) else 2048)

    def set_temperatures(self, boiler_c: float, thermo_c: float):
        self.boiler_temp_c = boiler_c
        self.thermoblock_temp_c = thermo_c
        self._update_adc_data()

    def read(self, offset: int, size: int) -> int:
        offset &= ~3
        if 0x00 <= offset < 0x4C:
            # DAT0..DAT18
            idx = offset // 4
            return self.dat[idx]
        elif offset == 0x50:
            return self.ctl
        elif 0x80 <= offset <= 0xC8:
            return self.sctl[(offset - 0x80) // 4]
        elif offset == 0xD0:
            return self.intsrc
        elif offset == 0xF0:
            return self.status0
        elif offset == 0xF8:
            return self.status2
        elif offset == 0x110:
            return 0x00000001  # PWRM: PWUPRDY=1 (ADC Power Up Ready)
        return 0

    def write(self, offset: int, size: int, value: int):
        offset &= ~3
        value &= 0xFFFFFFFF
        if offset == 0x50:
            self.ctl = value
        elif 0x80 <= offset <= 0xC8:
            self.sctl[(offset - 0x80) // 4] = value
        elif offset == 0xD0:
            self.intsrc = value
        elif offset == 0x54:
            self.swtrg = value
            if value & 0x7FFFF: # Software trigger bit set
                self._update_adc_data()
                self.swtrg = 0
                if value & self.intsrc and self.ctl & 4:
                    self.pending_irq = True
        elif offset == 0xF8:
            self.status2 &= ~value
