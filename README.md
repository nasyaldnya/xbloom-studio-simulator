# xBloom Studio Simulator

[العربية](#العربية) · [English](#english) · [简体中文](#简体中文) · [BLE & JSON](docs/protocol.md) · [Experiments](docs/experiments.md)

Unofficial local simulator for the **xBloom Studio J15 coffee machine**. Replay a four-pour brew, inspect Bluetooth LE events, or compare two firmware images against the same virtual grinder, water and scale models.

![Arabic simulator showing the four-pour brew recording and timestamped Bluetooth events](docs/preview.png)

## العربية

هذا مختبر مستقل لفهم ما يحدث بين أمر التحضير واستجابة ماكينة القهوة. افتح تسجيل التحضير وحرّك شريط الزمن إلى الثانية 52. راقب تغيّر الشاشة وأمر بداية الصبّة، ثم بدّل الرسم بين حجم الماء والوزن والحرارة. الأوقات تخص المعالج الافتراضي. تسجيل التحضير متاح دون ملف ماكينة.

**التشغيل** يتطلب Python 3.11 أو 3.12. افتح الطرفية داخل مجلد المشروع ونفّذ الأوامر التالية. استخدم python3 بدل python إذا احتجت.

```sh
python -m venv .venv
```

| النظام / OS / 系统 | التثبيت / Install / 安装 | التشغيل / Run / 启动 |
|---|---|---|
| Windows | `.venv\Scripts\python.exe -m pip install -r requirements.txt` | `.venv\Scripts\python.exe lab.py` |
| macOS / Linux | `.venv/bin/python -m pip install -r requirements.txt` | `.venv/bin/python lab.py` |

تفتح الواجهة على [127.0.0.1:8765](http://127.0.0.1:8765). اختر اللغة أعلى الصفحة. أوقف الخادم باستخدام Ctrl+C. لتجربة التسجيلات وحدها يكفي Python وتشغيل `python lab.py` دون تثبيت Unicorn.

1. **محاكي الماكينة** يعرض تسجيل تحضير 248 مل على 500 وتسجيلَي طحن 16 غ على 500 و530. يمكن تغيير السرعة وتصدير JSON. الشرطة تعني أن القياس غير متاح.
2. **البرامج الثابتة** تتيح اختيار ملف BIN محلي لكل خانة. يُفحص الحجم وبصمة SHA-256 ومتجه الإقلاع وجدول الحساس. يوجد تعريف جاهز لكل من 12.0D.500 و12.0D.530. راجع [إضافة تعريف محلي](docs/profiles.md) للإصدارات الأخرى.
3. **مقارنة إصدارين** اختر المحاكاة المحلية بعد تحميل الصورتين ثم اختر السيناريو وشغّله. كل إصدار يقلع من البارد في عملية مستقلة. قارن الإشارات على الرسم وتوقيت أحداث البلوتوث. قد تستغرق المحاكاة عدة دقائق.
4. **دليل المطور** يشرح GATT وUART2 وشكل الإطار. راجع [دليل البروتوكول والأمثلة](docs/protocol.md) لبناء قارئ على iPhone أو سطح المكتب. لا تتوفر قراءات Wi-Fi مؤكدة حتى الآن.

الصورة الافتراضية رسم توضيحي. إذا كان لديك ملف تطبيق رسمي يضم الصور المسمّاة، تستطيع استيراد صور الماكينة محليًا عبر `python tools/import_photos.py PATH_TO_APK` ثم تحديث الصفحة. الصور لا تدخل المستودع. لا نوزّع التطبيق أو الفيرموير. هذا المشروع لا يشغّل ماكينة حقيقية ولا يحدّثها.

## English

Use the installation table above, then open [the local lab](http://127.0.0.1:8765) and choose English. Run `python lab.py` for replay only. No firmware is required for recorded trials. To execute firmware, install Unicorn, select two trusted local BIN files under **Firmware**, then choose **Compare versions → Local simulation**. Run grinding, scale and tare, water, calibration or the four-pour scenario. Each run boots a separate Cortex-M4 virtual MCU. Inspect messages, switch chart signals and export JSON.

Use `python tools/import_photos.py PATH_TO_APK` for optional local photos from a compatible package you may use. Refresh the page afterwards. Product photos, apps, account data and firmware are excluded. The engine models BLE payloads at the UART boundary. No real radio or verified Wi-Fi transport is provided. A test result is evidence about a model, not a hardware safety or quality certification.

## 简体中文

这是非官方的 xBloom Studio J15 咖啡机仿真实验室。按上表安装并启动，打开[本地页面](http://127.0.0.1:8765)，选择简体中文。只看回放可直接运行 `python lab.py`，无需固件或 Unicorn。要实际运行固件，请安装依赖，在“固件”中分别载入两份可信的本地 BIN 文件，再进入“版本对比”选择“本地仿真”。两个版本分别冷启动，可对比研磨、称重去皮、出水、研磨校准和四段冲煮。图表使用虚拟时间，空值表示没有读数。

可使用 `python tools/import_photos.py PATH_TO_APK` 从有权使用的兼容安装包中导入本地产品图片，然后刷新页面。本仓库不提供厂商固件、应用、照片或个人账号数据。蓝牙模拟位于 UART 字节层，不连接真实设备。Wi-Fi 协议尚未验证。请勿将模型结果视为实际机器的性能或安全保证。

![Recorded firmware comparison](docs/compare.png)

## Project boundaries

No license has been granted for redistribution or reuse at this time. Independent research project, not affiliated with xBloom. Keep proprietary images, credentials and identifying logs out of Git. Use only trusted inputs. A separate process is not a security sandbox.

Tests run with `python -m unittest discover -s tests`. See [test evidence](docs/experiments.md), [firmware profiles](docs/profiles.md) and [developer reference](docs/protocol.md).
