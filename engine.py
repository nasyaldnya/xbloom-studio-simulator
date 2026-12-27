"""Bounded cold-start scenarios. No radio, outbound network or forced ready state."""
import math
import struct

SCENARIOS = ("grind", "water", "scale", "brew", "calibrate")
EVENTS = {8100, 8001, 8002, 8003, 8006, 8007, 3500, 3502, 4506, 8012, 8013,
          8014, 8023, 8102, 8104, 8500, 40506, 40507, 40510, 40511, 40512,
          40513, 40515, 40517, 40518, 40526, 65533, 65534}
PRESET = bytes.fromhex("20 245B0200E4005A1E 475A0202ED000023 475A0100ED000023 4658010000000023 309B")


def brew_outcome(seen, pours, water):
    """Classify the bundled four-pour scenario on the evidence it expects."""
    if 40512 in seen:
        if {40506, 40507, 40511} <= seen and pours == 4 and water == 248:
            return "done"
        return "incomplete"
    if 40513 in seen:
        return "unconfirmed end"
    return None


def run(image, scenario, emit):
    from machine.virtual_j15 import VirtualJ15
    vm = VirtualJ15(image)
    vm.separate_inlet = True
    vm.thermal_mass = 30
    vm.heater_w = 220**2 / 31.25
    vm.collect_filtrate = scenario == "brew"
    seen, events = set(), []
    water = 0
    scale = None
    pours = 0
    clock = lambda: vm.mcu.virtual_time_ms

    def rx(p):
        nonlocal water, scale, pours
        if p.direction != "RX" or not p.crc_valid:
            return
        if p.cmd_id in EVENTS:
            events.append([clock(), "RX", p.cmd_id, p.status, p.payload.hex()[:96]])
        if p.status != 193:
            return
        seen.add(p.cmd_id)
        if p.cmd_id == 40510:
            pours += 1
        if len(p.payload) == 4 and p.cmd_id in (40523, 20501, 10507):
            x = struct.unpack("<f", p.payload)[0]
            if math.isfinite(x):
                if p.cmd_id == 40523:
                    water = max(water, round(x / 1000, 2))
                else:
                    scale = round(x, 2)

    def sample():
        def reading(address):
            value = struct.unpack("<f", vm.mcu.read_sram_bytes(address, 4))[0] / 10
            return round(value, 1) if 0 < value <= 150 else None
        burr = vm.mcu.bus.burr
        point = [clock(), vm.get_active_screen(), round(burr.rpm), round(burr.ground_g, 2),
                 water, scale, reading(vm.mcu.manifest['sensor']), reading(0x2000363C)]
        emit((point, events.copy()))
        events.clear()

    def step(ms):
        while ms > 0:
            vm.step(min(ms, 250))
            ms -= 250
            sample()
            if seen & {40515, 40517, 40518, 65533, 65534}:
                raise RuntimeError("fault")

    def send(code, payload=b""):
        events.append([clock(), "TX", code, None, payload.hex()])
        seen.discard(code)
        vm.ble.send_command(code, payload)
        for _ in range(24):
            step(250)
            if code in seen:
                return
        raise RuntimeError("ack " + str(code))

    vm.ble.packet_callbacks.append(rx)
    vm.boot(1000)
    send(8100, struct.pack("<II", 185, 1))
    for _ in range(80):
        if vm.get_active_screen() == 1:
            break
        step(1000)
    else:
        raise RuntimeError("boot")
    seen.clear()
    if scenario == "grind":
        send(8006, struct.pack("<II", 48, 80))
        step(1500)
        vm.mcu.bus.burr.beans_g += 16
        send(3500, struct.pack("<III", 1000, 48, 80))
    elif scenario == "calibrate":
        send(3502, struct.pack("<I", 1000))
    elif scenario == "water":
        send(8007, struct.pack("<If", 0, 910))
        step(1000)
        send(4506, struct.pack("<fffII", 35, 500, 910, 0, 0))
    elif scenario == "scale":
        send(8003)
        step(4000)
        vm.set_scale_weight_grams(100)
        step(3500)
        send(8500)
        step(2500)
        vm.set_scale_weight_grams(150)
        step(3500)
        send(8014)
        if scale is None:
            raise RuntimeError("scale")
        return
    elif scenario == "brew":
        send(8102, struct.pack("<III", 0, 0, 16))
        send(8104, struct.pack("<ff", 110, 90))
        vm.mcu.bus.burr.beans_g += 16
        send(8001, PRESET)
        step(1000)
        send(8002)
    else:
        raise ValueError("scenario")
    for _ in range(600):
        step(500)
        if scenario == "grind" and {40506, 40507} <= seen:
            send(8012)
            return
        if scenario == "calibrate" and {40506, 40507, 40526} <= seen and vm.get_active_screen() == 1:
            return
        if scenario == "water" and 40511 in seen and water >= 50:
            send(8013)
            return
        if scenario == "brew":
            outcome = brew_outcome(seen, pours, water)
            if outcome == "done":
                return
            if outcome:
                raise RuntimeError(outcome)
    raise RuntimeError("timeout")


def worker(image, scenario, queue):
    try:
        run(image, scenario, queue.put)
        queue.put("done")
    except Exception as exc:
        queue.put(str(exc) if type(exc) is RuntimeError else "error")
