# دليل المطور · Developer guide · 开发指南

[简体中文开发指南](protocol.zh-CN.md)

قراءة التجارب في المختبر تبدأ من سجل JSON. تتبع TX من العميل وRX من المتحكم. الفرق بينهما يبيّن زمن الرد على ساعة المحاكي. تصل البيانات إلى UART2 في الشريحة الافتراضية. لا يبث هذا المشروع خدمة لاسلكية حقيقية. يمكن تجربة قارئ على iOS أو macOS أو Windows باستخدام ملف مُصدّر دون الاقتران بأي جهاز.

## كيف تقرأ سجل رسائل البلوتوث؟

| العمود | معناه |
|---|---|
| الوقت | الثواني من بدء التشغيل الافتراضي. في JSON يُخزّن بالملّي ثانية. |
| TX | طلب أرسله العميل. قد يأتي بعده إقرار ثم إشعارات حالة متعددة. |
| RX | رد أو إشعار من الفيرموير. بعض الإشعارات تأتي تلقائيًا أثناء التحضير. |
| الأمر | رقم الرسالة بالعشري، مثل 8001 لرفع وصفة. |
| الحالة | بايت معروض بالسداسي عشري. C1 في RX 8001 يعني أن الفيرموير أقرّ أمر الرفع في هذه التجربة. |
| الحمولة | البايتات بعد رأس الإطار وقبل CRC، معروضة بالسداسي عشري. الشرطة تعني غياب قيمة معروضة في الحقل. |

حرّك شريط الوقت لحصر الجدول في الرسائل اللي ظهرت حتى اللحظة المختارة. الواجهة تعرض آخر 60 رسالة من هذه المجموعة. زر **تصدير السجل** يحفظ مجموعة الأحداث المختارة للتسجيل الكامل مع عينات المخطط. سجل JSON ملخّص للتجربة وقد يستثني إشعارات القياس المتكررة ومعرّفات الجهاز.

```json
[94412, "RX", 40510, 193, "01000000"]
```

هذا حدث بداية الصبّة الثانية عند 94.412 ثانية. القيمة 193 تُعرض بصيغة C1. البايتات `01 00 00 00` تمثل الرقم 1 باستخدام Little Endian، ويبدأ عدّ الصبّات من صفر. عند بناء واجهة تطبيق، استخدم هذا الحدث لتغيير رقم الصبّة، واستخدم 40523 لتحديث الحجم التراكمي.

## ابدأ بتجربة 530 / Start with firmware 530 / 从 530 开始

[افتح تسجيل 530 في المتصفح](https://nasyaldnya.github.io/xbloom-studio-simulator/)

افتح المحاكي واختر تسجيل 530. عند تشغيله من البداية يتغير سجل الرسائل والحرارة والوزن والماء مع شريط الزمن. صدّر JSON لتستخدم نفس التجربة عند كتابة التطبيق أو اختبار قارئ القياسات.

| الزمن الافتراضي | الرسالة | ماذا يفعل التطبيق |
|---:|---|---|
| 26.500 s | TX 8001 | يرسل الوصفة |
| 26.860 s | RX 8001 · C1 | يستقبل قبول الرفع |
| 28.000 s | TX 8002 | يطلب بدء التحضير |
| 29.451–46.926 s | RX 40506 ثم 40507 | يعرض بدء الطحن وتوقفه |
| 48.402 / 94.412 / 139.425 / 177.425 s | RX 40510 | يحدّث رقم الصبّة |
| 196.925 s | RX 40511 | يسجّل توقف الصب |
| 201.002 s | RX 40512 | يسجّل اكتمال الوصفة عند 248 مل |

Use `web/data/trials.json` → `brew530` as an integration fixture. Start with the TX/RX sequence, then implement the measurement decoder below. Test progression using events and/or the state stream. Weight is read from the virtual scale notifications, water is cumulative, and chart temperatures come from the simulated controller and its target. Those temperatures are not documented as a BLE telemetry field.

使用 `brew530` 回放和导出的 JSON 测试应用。依次检查上传、研磨、四次注水和结束事件。称重和水量来自模拟蓝牙消息。两条温度曲线来自仿真控制器内部读数与目标。

## Transport / الاتصال / 通信

| Role | UUID |
|---|---|
| Service | `0000e0ff-3c17-d293-8e48-14fe2e4da212` |
| FFE1 · client writes | `0000ffe1-0000-1000-8000-00805f9b34fb` |
| FFE2 · client notifications | `0000ffe2-0000-1000-8000-00805f9b34fb` |

All multi-byte integers use little endian. One notification may be a fragment. Buffer bytes until the declared total length is available. Reject frames outside 12–1024 bytes, reject bad CRC and keep the remainder for the next frame. The simulator's parser lives in [ble_bridge.py](../wireless/ble_bridge.py).

| Byte | Meaning |
|---|---|
| 0 | 0x58 |
| 1, 2 | device and function bytes |
| 3…4 | unsigned command ID |
| 5…8 | total frame length, including CRC |
| 9 | status. 0xC1 is common in replies. Some settings use 0xC2 |
| 10…N−3 | payload |
| N−2…N−1 | CRC-16/KERMIT of preceding bytes, init 0, reflected 0x8408 |

## ترتيب الاتصال واختبار التطبيق / Client checklist / 客户端流程

1. جهّز قارئًا لسجل JSON أولًا، وشغّل ملف التسجيل `brew530` محليًا في اختبارات تطبيقك.
2. عند إضافة BLE، اكتشف خدمة J15 والخصائص الفعلية. فعّل إشعارات FFE2 قبل الكتابة إلى FFE1 كي تستقبل إقرار المصافحة. 8100 يرسل كلمتين LE32 بالقيمتين 185 و1.
3. افصل انتظار إقرار الأمر عن انتظار حالة الماكينة. بعد 8001 راقب إقرار الرفع. بعد 8002 انتظر أحداث الطحن والصب. في حال مهلة أو انقطاع الاتصال، اقرأ الحالة مجددًا قبل إرسال أمر تشغيل آخر.
4. اجمع أجزاء الإطار حسب طوله ثم تحقّق من CRC وفك الحمولة. إشعارات القياس قد تصل بين إقرارات الأوامر.
5. تحقّق من النهاية مع الكمية المتوقعة. في عيّنة 530، 40511 يوقف الصب، و40512 ينهي الدورة. يحوي ملف العيّنة أربع بدايات صب وإجمالي 248 مل.
6. افصل في واجهة تطبيقك بين قياس وصل من BLE وقيمة مأخوذة من المحاكي. المخطط يعرض حرارة المتحكم وهدفه من المحاكاة. هذه القيم ليست إشارة BLE موثّقة في دورات الاختبار الحالية.

On iOS, map discovery and notifications to Core Bluetooth. On desktop, use the platform BLE APIs or a GATT client and keep frame decoding independent of the transport. A pending write completes at the transport layer before the firmware acknowledgement can be interpreted. Test completion with the sample event sequence.

建议先用 JSON 验证状态机，再接入平台 BLE。写入前订阅 FFE2，按长度组帧并校验 CRC。把命令确认、研磨、注水及结束事件分开处理。

## Event guide / قراءة الأحداث / 消息

| Code | Observation |
|---|---|
| 8100 | Handshake with two LE32 fields 185 and 1 |
| 40521 | Machine info. Version occupies payload bytes 19…28. Raw identifiers excluded from exports |
| 8023 | Screen ID, LE32. 1 home, 5 scale, 34 grinder, 35 pour, 39 calibration |
| 8006 / 3500 / 8018 / 8020 / 3505 / 8012 | Grinder mode, start, pause, resume, stop, leave |
| 40506 / 40507 | Motor start and stop. A pause can also emit a stop event |
| 3502 | Grinder calibration request. An acknowledgement does not establish completion |
| 8003 / 8500 / 8014 | Scale, tare, leave |
| 20501 / 10507 | Float32 LE grams |
| 8007 / 4506 / 8019 / 8021 / 4507 / 8013 | Water mode, start, pause, resume, stop, leave |
| 40523 | Cumulative Float32 LE microlitres, divide by 1000 for ml |
| 8102 / 8104 / 8001 / 8002 | Recipe preparation, cup bounds, upload and execute |
| 40510 / 40511 / 40512 or 40513 | Pour start, stop and end signals |
| 8010 / 4508 / 8103 / 8022 | Temperature display unit, water source, display level, return home |
| 11511 | Auto/Pro selection observed with function 02. Auto payload depends on the preset |

## JSON / التصدير / 导出

Single runs contain `points`, `events` and `status`. Comparison exports put two runs in `tests`, A then B. Use the included `web/data/trials.json` as fixtures under A, B and brew. Time is virtual milliseconds. No packet timing is inferred from chart index.

- Point = `[ms, screen, rpm, ground_g, water_ml, weight_g, controller_C, target_C]`.
- Event = `[ms, TX_or_RX, command, status_or_null, payload_hex]`. Only selected events are logged. Frequent water and weight readings are sampled into points. The brew replay includes selected responses only. The 500 brew replay uses the virtual load model for weight. The 530 brew replay uses decoded virtual scale notifications. Missing measurements are null.
- `done` means the scenario's checks ended. It does not certify the sensor model.

### iOS / macOS · Swift

Decode a four-byte measurement after validating frame length, command and CRC. Do not use the same scale factor for weight and water.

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

### Desktop · Python

```python
import json
from pathlib import Path
data = json.loads(Path("web/data/trials.json").read_text())
for slot in ("A", "B"):
    rx = {row[2]: row[0] for row in data[slot]["events"] if row[1] == "RX"}
    print(slot, (rx[40507] - rx[40506]) / 1000, "s")
```

### Wi-Fi

لا توجد عيّنات موثقة لرسائل الماكينة عبر Wi-Fi. المنفذ المحلي 8765 للواجهة فقط. لا نستنتج عنوان ماكينة أو بروتوكول Wi-Fi من عنوان الخادم المحلي أو من واجهات الشركة السحابية.

Wi-Fi traffic has not been validated. Port 8765 belongs to the local web UI only. 当前未验证 Wi-Fi 数据，8765 仅用于本地网页。


### xBloom share links and NFC

The simulator can preview public share links. The local server requests the recipe from xBloom and displays the returned parameters. A link can reference a recipe whose public response has a pour count but no pour data. Preview does not generate a firmware payload for 8001. Exact execution requires the corresponding J15 payload and setup commands, or a validated compiler for those fields.

An NFC tag carrying a standard URL can be opened as a link on the device that reads it. This differs from a Studio card recognized by the machine. The current SPI model does not emulate the Studio NFC reader or its card dialogue.
