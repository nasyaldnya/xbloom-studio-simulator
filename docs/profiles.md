# Firmware profiles · تعريف الإصدارات · 固件配置

| Version | Bytes | SHA-256 |
|---|---:|---|
| 12.0D.500 | 109396 | `ae0afd2bf883279a0556f1a30d04a81abd32376d669416652ee7bed528c34eb1` |
| 12.0D.530 | 107284 | `f78eb8b6c6fccf123e2409f295d77c3104912afb9f140cd6834240aa0db11f7d` |

Select local, uncompressed images under Firmware. The browser sends bytes only to the loopback server. Each slot holds one image in memory. Remove the slot or stop the server to release it. Only run trusted vendor files. Identity checks are not signature verification.

## Local extensions

لصورة متوافقة مع نفس المعالج، اقرأ البصمة في الواجهة. أنشئ ملفًا باسم `local/<sha256>.json` بالرموز الصغيرة، ثم أعد اختيار الصورة. المثال أدناه يصف الإصدار 530 المدمج. لا تنسخ عناوينه لإصدار آخر دون تحقق.

For a new build, independently verify each field below. Built-in profiles take precedence. The example describes 530 and serves as a schema, not an override.

```json
{
  "version": "12.0D.530",
  "size": 107284,
  "msp": 536914312,
  "ntc": 104408,
  "sensor": 536884968
}
```

- msp is the initial stack pointer as a decimal integer. Reset must still be 0x20209. Images are mapped at 0x20000 with a vector mirror.
- ntc is the file offset of the unchanged 110-entry sensor table. Its fingerprint is checked.
- sensor is an absolute SRAM address of the candidate controller measurement in tenths of a degree. Other assumptions include screen ID at 0x200024F4 and target at 0x2000363C. Check scheduler hook locations, peripheral layout and telemetry independently before trusting outputs.
- New layouts may require a port. The loader does not accept arbitrary binaries or patch firmware. All custom profiles are experimental.
- 本地扩展文件为 `local/<sha256>.json`。请先独立核实向量表、传感器数据表、调度与地址。未知版本不会自动执行。
