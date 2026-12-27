"""J15 V12.0D.500. Mechanical scale and initial position are estimates."""
class AdjustmentAxis:
    phases = (1, 3, 2, 6, 4, 12, 8, 9)  # table at 0x39ed4

    def __init__(self, encoder, half_steps=40, initial=40):
        self.encoder = encoder
        self.ratio = half_steps
        self.position = initial * half_steps
        self.phase = None

    def sample(self, coils):
        previous = self.phase
        self.phase = self.phases.index(coils) if coils in self.phases else None
        if self.phase is None or previous is None:
            return
        delta = (self.phase - previous) % 8
        if delta not in (1, 7):
            return
        old = self.position
        self.position = max(0, old + (1 if delta == 1 else -1))
        self.encoder.step_encoder(self.position // self.ratio - old // self.ratio)
