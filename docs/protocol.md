# xBloom Studio J15 developer guide

[العربية](protocol.ar.md) · [简体中文](protocol.zh-CN.md) · [Community protocol comparison](interop.md)

This is the primary reference for the simulator's J15 protocol. Start with the public recording and a parser test, then use the local simulator for cold boots and firmware comparisons. Each result in this guide refers to a recording, a simulated run, or explicitly identified external hardware evidence.

## 1. Start with the 530 replay

Open the [online 530 replay](https://nasyaldnya.github.io/xbloom-studio-simulator/). Press **Play replay** or drag the timeline. The charts and BLE log follow the same virtual clock. Export JSON to use the recording as a fixture in your application. The [local lab](../README.md#english) is the entry point for executing a firmware image.

| Column | Interpretation |
|---|---|
| Time | Virtual milliseconds in JSON and virtual seconds in the browser. |
| TX | Client request sent to the simulated firmware. |
| RX | Firmware reply or asynchronous notification. Several notifications can arrive after one request. |
| Command | Decimal encoding of the little-endian word in bytes 3–4. Keep direction and function byte in mind when comparing full frames. |
| Status | Shown as hexadecimal in the UI. RX 8001 with C1 acknowledged upload in this trace. |
| Payload | Hex bytes following the status field. The UI omits the framing bytes and CRC. |

The log shows the last 60 selected events at the playhead. Export includes the full recorded selection and telemetry points. Periodic samples and some device-identifying messages are omitted from the event list.

## 2. Follow the recipe events

| Virtual time | Evidence in `brew530` | Application state |
|---:|---|---|
| 26.500 s | TX 8001 | Upload requested |
| 26.860 s | RX 8001 · C1 | Upload acknowledged |
| 28.000 s | TX 8002 | Start requested |
| 29.451 / 46.926 s | RX 40506 / 40507 | Grind started / stopped |
| 48.402 / 94.412 / 139.425 / 177.425 s | RX 40510 | Pours 1–4 started |
| 196.925 s | RX 40511 | Pump stopped |
| 201.002 s | RX 40512 | Firmware confirmed the end. The cumulative volume was 248 ml. |

Event `[94412, "RX", 40510, 193, "01000000"]` means pour index 1 (the second pour). The status 193 is C1 in hex and `01 00 00 00` is LE32 value 1.

For the bundled recipe, the lab requires 40512 in addition to the expected grinder events, four pours, pump stop and final volume. It reports 40513 alone as an unconfirmed end. The interval from pump stop to end depends on the model, the firmware and the brew. See the [evidence comparison](interop.md) before taking a finish notification or timeout from another implementation as a general hardware guarantee.

## 3. GATT and frame parsing

| Role | UUID |
|---|---|
| J15 service | `0000e0ff-3c17-d293-8e48-14fe2e4da212` |
| FFE1 client writes | `0000ffe1-0000-1000-8000-00805f9b34fb` |
| FFE2 client notifications | `0000ffe2-0000-1000-8000-00805f9b34fb` |

Subscribe to FFE2 before writing. On physical firmware 500, the external [xbloom-ble hardware report](https://github.com/Janczykkkko/xbloom-ble#reverse-engineered-protocol) documents Write Without Response on FFE1. The application confirms command receipt through FFE2 notifications. The simulator models bytes at the UART boundary. It does not measure real BLE timing.

| Byte offset | Meaning in the simulator |
|---|---|
| 0 | Start byte `0x58` |
| 1–2 | Device and function fields |
| 3–4 | Command word, LE16. A source may split these into two named bytes. |
| 5–8 | Total length including CRC, read as LE32 by the simulator |
| 9 | Status/request byte |
| 10…N−3 | Payload |
| N−2…N−1 | CRC-16/KERMIT of all preceding bytes, little-endian |

Buffer fragmented notifications and parse each complete frame independently. The local parser accepts 12–1024 bytes and checks the declared length and CRC. See the [BLE bridge](../wireless/ble_bridge.py) and its [test vectors](../tests/test_lab.py).

| Command | Verified meaning or evidence boundary |
|---|---|
| 8100 | Session handshake with the two LE32 parameters 185 and 1 |
| 40521 | Machine-info message. Version at payload bytes 19–28. Identifiers omitted in public fixtures. |
| 8023 | Screen/state identifier, LE32. Home 1, scale 5, grinding 34 and pouring 35 are examples from our runs. |
| 8006 / 3500 / 8018 / 8020 / 3505 / 8012 | Enter grinder mode, start, pause, resume, stop and exit |
| 8003 / 8500 / 8014 | Enter scale, tare and exit through the tested client path |
| 8007 / 4506 / 8019 / 8021 / 4507 / 8013 | Enter water mode, dispense, pause, resume, stop and exit |
| 8102 / 8104 | Recipe setup. 8102 carries dose in the fixture. 8104 carries the observed pair `110.0`, `90.0`. The physical interpretation of the pair is unresolved here. |
| 8001 / 8002 | Upload and execute in the simulator's recorded path |
| 40510 / 40511 / 40512 | Pour start, pump stop and confirmed brew end in the 530 fixture |
| 40513 | Terminal event with ambiguous semantics across sources. The local lab keeps the result unconfirmed when it arrives without 40512. |
| 20501 / 10507 | Float32 LE weight in grams |
| 40523 | Float32 LE cumulative volume in microlitres. Divide by 1000 for ml. |

## 4. Test an app against a fixture

Use the [recordings](../web/data/trials.json) under `brew530`, `brew`, `A` and `B`. Keep your platform GATT client separate from the byte decoder and brew states. On timeout or reconnect, recover the observed state before sending another start request.

- Point `[ms, screen, rpm, ground_g, water_ml, weight_g, controller_C, target_C]`.
- Event `[ms, direction, command, status_or_null, payload_hex]`.
- Run `{status, points, events}`. A comparison contains A and B in its `tests` array.
- Weight and volume for 530 come from virtual BLE notifications. The two temperature lines come from internal simulator state and have no verified BLE measurement field here.

### Python fixture check

```python
import json
from pathlib import Path

run = json.loads(Path("web/data/trials.json").read_text(encoding="utf-8"))["brew530"]
rx = [row for row in run["events"] if row[1] == "RX"]
pours = [int.from_bytes(bytes.fromhex(row[4]), "little") for row in rx if row[2] == 40510]
assert pours == [0, 1, 2, 3]
assert any(row[2] == 40512 for row in rx)
assert run["points"][-1][4] == 248
```

### Swift measurement decoder

```swift
func measurement(_ bytes: [UInt8], command: Int) -> Float? {
    guard bytes.count == 4, [40523, 20501, 10507].contains(command) else { return nil }
    let bits = bytes.enumerated().reduce(UInt32(0)) { result, item in
        result | (UInt32(item.element) << (8 * item.offset))
    }
    let value = Float(bitPattern: bits)
    guard value.isFinite else { return nil }
    return command == 40523 ? value / 1000 : value
}
```

## 5. Share links, NFC and Wi-Fi

The local lab previews public share recipes, including incomplete responses. A source with a pour count and an empty pour list cannot provide the original stages from that response alone. Exact playback requires the original J15 payload and setup, or a validated recipe encoder; a public share link is not necessarily a firmware payload.

A standard NFC URL and the Studio's on-device card workflow are separate inputs. The local model does not emulate reading Studio cards. Wi-Fi device messages are not verified. The loopback port serves the lab interface only.
