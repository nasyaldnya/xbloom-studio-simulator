"""J15 bit-banged barometer. PA4 SDA, PA5 SCL, slave 0x76."""
class Barometer:
    def __init__(self, pascals=101325):
        self.pascals = pascals
        self.pointer = 0
        self.active = False
        self.sda = 1

    def sample(self, old, new):
        if (old ^ new) & 16 and new & 32:
            self.active = not bool(new & 16)
            self.address = True
            self.selected = self.reading = False
            self.bit = self.byte = 0
            self.sda = 1
        if not self.active or not (new & 32) or old & 32:
            return
        data = (new >> 4) & 1
        self.sda = 1
        if self.bit < 8:
            if self.reading:
                index = self.pointer - 0x30
                value = self.pascals >> (8*(2-index)) if 0 <= index < 3 else 0xff
                self.sda = (value >> (7-self.bit)) & 1
            else:
                self.byte = self.byte*2 + data
            self.bit += 1
            return
        if self.reading:
            self.pointer += 1
            if data:
                self.active = False
        else:
            if self.address:
                self.selected = self.byte >> 1 == 0x76
                self.address = False
                self.reading = self.selected and bool(self.byte & 1)
            elif self.selected:
                self.pointer = self.byte
            self.sda = int(not self.selected)
        self.bit = self.byte = 0
