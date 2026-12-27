# Community compatibility notes

[Primary developer guide](protocol.md) · [العربية](protocol.ar.md) · [简体中文](protocol.zh-CN.md)

The projects cover different layers of the Studio workflow. Treat a real-device report as hardware evidence for the firmware named by its author. Treat a fixture as a reproducible record of that particular run.

| Project | Focus and evidence |
|---|---|
| [xbloom-ble](https://github.com/Janczykkkko/xbloom-ble) | Python API and CLI for real-machine BLE. Documents YAML validation, local recipe encoding, load versus start and dial preset writes. The README identifies one tested machine on V12.0D.500. |
| [xbloom-studio-recipe-skill](https://github.com/ryunana/xbloom-studio-recipe-skill) | Recipe assistance from bean and brewing inputs, plus JSON validation and local BLE tooling. Its [skill reference](https://github.com/ryunana/xbloom-studio-recipe-skill/blob/main/SKILL.md) documents a V12.0D.400 brew and scale drawdown observations. |
| [skills.sh listing](https://www.skills.sh/ryunana/xbloom-studio-recipe-skill/xbloom-studio-recipe) | Distribution listing for the ryunana skill. Use the GitHub skill source for protocol claims. |
| This simulator | Interactive public replay, local cold-boot execution, 500/530 profiles, and time-aligned event and sensor data. Hardware compatibility is tracked separately. |

## Matching representations and findings

| Topic | What the sources say | What we record |
|---|---|---|
| Command width | xbloom-ble sometimes labels the lower byte separately. | In our decimal notation, 8001 is `0x1F41`, encoded as `41 1F`. Its recipe opcode `0x41` with upper byte `0x1f` is the same wire pair. A lower byte alone is not a unique identifier. |
| Frame length | xbloom-ble describes a 16-bit Tx length followed by two zeros. Its notification layout shows a 32-bit length. | Our parser reads all four length bytes as LE32. The short frames we replay have zero high bytes, so these readings agree for those frames. This does not test larger lengths or alternate layouts on hardware. |
| Load and start | Both external projects separate sending a recipe from physically starting it. xbloom-ble documents extra transitions in its remote-start path on physical 500. | Our fixture records TX 8001, the corresponding RX, then TX 8002 and the brew events. A path that works at the virtual UART boundary is not proof of an interchangeable real-device workflow. |
| 8104 | xbloom-ble calls the two floats stage temperatures. The recipe skill calls the setup frame a cup range. | TX 8104 in 530 carries `0000dc420000b442`, which decodes to 110.0 and 90.0. The values and the acknowledgement are verified in our recording. Their physical interpretation is unresolved in this project. |
| Pump stop / brew end | The recipe skill describes 40511 as pump stop and 40512 as end after drawdown on physical 400. | Our 530 run has 40511 at 196.925 s and 40512 at 201.002 s, a 4.077 s virtual interval. This time is specific to the simulation and is not a recommended hardware timeout. |
| 40513 | The recipe skill reports an abort interpretation while awaiting a brew. | Our 530 completion fixture uses 40512. The simulator flags an isolated 40513 as unconfirmed and the UI labels it accordingly. We do not generalize its meaning across firmware states. |

Evidence for our side is in [trials.json](../web/data/trials.json), the [experiment notes](experiments.md), and the [completion regression test](../tests/test_lab.py). External reports are from the [xbloom-ble protocol section](https://github.com/Janczykkkko/xbloom-ble#reverse-engineered-protocol) and the [recipe skill's behavior notes](https://github.com/ryunana/xbloom-studio-recipe-skill/blob/main/SKILL.md).

## Where the simulator and client libraries can help each other

- Replay from the same cold start across firmware builds, and compare command direction, full frame fields, virtual time, acknowledgement, and final outcome.
- Use [brew530 as a regression fixture](protocol.md#4-test-an-app-against-a-fixture). Test pump stop, confirmed end, short volume, and ambiguous terminal events separately.
- Treat local recipe encoding, custom dripper behavior, large pours, pre-ground recipes and persistent dial slots as separate areas for compatibility testing. They are documented by community clients, and the lab has not validated them as generally supported.
- Use a sanitized hardware capture to resolve ambiguous fields such as 8104. Record firmware, transport, setup, and the expected outcome. Our public fixtures exclude identifiers and do not prove BLE timing on hardware.
- Keep generated recipe files, cloud share metadata and executable firmware payloads separate. An incomplete public share response cannot supply the original stages. Do not infer NFC or on-device card compatibility from the presence of a share link.

This review compares public documentation and our recordings. It does not install the agent skill, run third-party clients, write dial slots or test a physical machine.
