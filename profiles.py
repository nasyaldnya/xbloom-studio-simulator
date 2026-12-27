"""Image identification only. Firmware stays on the user's computer."""
import hashlib
import json
import re
import struct
from pathlib import Path

KNOWN = {
    "ae0afd2bf883279a0556f1a30d04a81abd32376d669416652ee7bed528c34eb1":
        ("12.0D.500", 109396, 0x2000B9C8, 0x1A018, 0x200036F0),
    "f78eb8b6c6fccf123e2409f295d77c3104912afb9f140cd6834240aa0db11f7d":
        ("12.0D.530", 107284, 0x2000A988, 0x197D8, 0x200036E8),
}
LIMIT = 131072


def identify(data):
    if not 1024 <= len(data) <= LIMIT:
        raise ValueError("size")
    digest = hashlib.sha256(data).hexdigest()
    msp, reset = struct.unpack_from("<II", data)
    result = dict(sha=digest, size=len(data), msp=hex(msp), reset=hex(reset),
                  version=None, experimental=False)
    profile = KNOWN.get(digest)
    if not profile:
        path = Path(__file__).parent / "local" / (digest + ".json")
        if not path.is_file():
            return result
        custom = json.loads(path.read_text(encoding="utf-8-sig"))
        profile = tuple(custom[k] for k in ("version", "size", "msp", "ntc", "sensor"))
        result["experimental"] = True
    version, size, stack, ntc, sensor = profile
    if not (re.fullmatch(r"[0-9A-Z.]{1,16}", version) and len(data) == size
            and 0x20000000 < msp == stack <= 0x20020000 and reset == 0x20209
            and 0 <= ntc <= size - 440 and 0x20000000 <= sensor <= 0x2001FFFC):
        raise ValueError("profile")
    if hashlib.sha256(data[ntc:ntc+440]).hexdigest() != (
            "5eb776a6f5b0f9b7b0f57eef7d62a3b10bd70374042fabbbf4b888dcbc435346"):
        raise ValueError("sensor table")
    return dict(result, version=version, ntc=ntc, sensor=sensor)


def load_verified_firmware(data):
    meta = identify(data)
    if not meta["version"]:
        raise ValueError("unknown image")
    return data, meta
