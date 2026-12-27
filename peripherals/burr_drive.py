"""Approximate drive, current sensor and shaft capture for J15 V12.0D.500."""
class BurrDrive:
    def __init__(self):
        self.beans_g = 0.0
        self.ground_g = 0.0
        self.rpm = 0.0
        self.period_ticks = 0

    def step(self, bus, us):
        pwm = bus.epwm1
        enabled = ((bus.sys.regs.get(0x44, 0) >> 12) & 15 == 12 and bus.gpio.ports[5].dout & 256 and pwm.regs.get(32, 0) & pwm.output_enabled & 2)
        duty = 1 - pwm.get_duty_cycle(1) if enabled and pwm.period[1] else 0
        dt = us / 1e6
        loaded = self.beans_g > 0 and duty > 0
        target = duty * (165 if loaded else 200)
        self.rpm += (target - self.rpm) * min(1, dt / .12)
        current_ma = (160 + (890 if loaded else 0)) * duty + 2 * max(0, target-self.rpm)
        bus.eadc.motor_ma = current_ma
        if loaded:
            ground = min(self.beans_g, self.rpm / 60 * .8 * dt)
            self.beans_g -= ground
            self.ground_g += ground
        if self.rpm > 0.5:
            self.period_ticks = round(48000000 * 20 / (71 * self.rpm))
