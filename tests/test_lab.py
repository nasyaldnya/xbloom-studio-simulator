import json
from pathlib import Path
import unittest

from engine import PRESET, brew_outcome
from profiles import identify, load_verified_firmware
from wireless.ble_bridge import BleBridge, crc16_kermit


class LabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(Path("web/data/trials.json").read_text())

    def test_handshake(self):
        packet = BleBridge.build_frame(8100, bytes.fromhex("B900000001000000"), is_client=True)
        self.assertEqual(packet.hex(), "580101a41f1400000001b900000001000000bdd1")
        self.assertEqual(crc16_kermit(b"123456789"), 0x2189)

    def test_unrecognised_image_is_not_executable(self):
        blob = bytes(4096)
        self.assertIsNone(identify(blob)["version"])
        with self.assertRaises(ValueError):
            load_verified_firmware(blob)
        with self.assertRaises(ValueError):
            identify(b"bad")

    def test_recordings(self):
        for trace in self.data.values():
            self.assertEqual(trace["status"], "done")
            times = [row[0] for row in trace["points"]]
            self.assertEqual(times, sorted(times))
            self.assertTrue(all(len(row) == 8 for row in trace["points"]))
            self.assertFalse(any(e[2] == 40521 for e in trace["events"]))

    def test_cold_grind(self):
        for key, expected in (("A",19255), ("B",19265)):
            trace = self.data[key]
            arrivals = {e[2]: e[0] for e in trace["events"] if e[1]=="RX"}
            self.assertEqual(arrivals[40507]-arrivals[40506],expected)
            self.assertEqual(trace["points"][-1][3],16)
            self.assertEqual(trace["points"][-1][1],1)

    def test_four_pours(self):
        self.assertEqual(len(PRESET),35)
        self.assertEqual(list(PRESET[1:33:8]),[36,71,71,70])
        sequence = [8001,8002,40506,40507,40510,40510,40510,40510,40511,40512]
        for name in ("brew", "brew530"):
            with self.subTest(recording=name):
                trace = self.data[name]
                rx = [event for event in trace["events"] if event[1] == "RX" and event[3] == 193]
                codes = [event[2] for event in rx if event[2] in sequence]
                self.assertEqual(codes, sequence)
                stages = [int.from_bytes(bytes.fromhex(event[4]), "little")
                          for event in rx if event[2] == 40510]
                self.assertEqual(stages, [0, 1, 2, 3])
                self.assertEqual(brew_outcome(set(codes), len(stages), trace["points"][-1][4]), "done")

    def test_brew_requires_confirmed_completion(self):
        progress = {40506, 40507, 40511}
        self.assertIsNone(brew_outcome(progress, 4, 248))
        self.assertEqual(brew_outcome(progress | {40513}, 4, 248), "unconfirmed end")
        self.assertEqual(brew_outcome(progress | {40512}, 4, 247), "incomplete")
        self.assertEqual(brew_outcome(progress | {40512}, 4, 248), "done")
