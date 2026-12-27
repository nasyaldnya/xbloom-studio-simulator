# xBloom Studio Simulator

[Developer guide (English)](docs/protocol.md) · [دليل المطور بالعربية](docs/protocol.ar.md) · [简体中文开发指南](docs/protocol.zh-CN.md) · [Compatibility notes](docs/interop.md) · [Experiments](docs/experiments.md)

Unofficial local simulator for the **xBloom Studio J15 coffee machine**. Replay a four-pour brew, inspect Bluetooth LE events, or compare two firmware images against the same virtual grinder, water and scale models.



[**جرّب وصفة 530 مباشرة · Play the 530 demo · 在线体验 530**](https://nasyaldnya.github.io/xbloom-studio-simulator/)

## العربية

[دليل المطور بالعربية](docs/protocol.ar.md)

![وصفة 530 ومخططات الحرارة والميزان والماء](docs/brew-530-ar.png)

هذا مختبر مستقل لفهم ما يحدث بين أمر التحضير واستجابة ماكينة القهوة. افتح تسجيل التحضير وحرّك شريط الزمن إلى الثانية 52. راقب تغيّر الشاشة وأمر بداية الصبّة، ثم بدّل الرسم بين حجم الماء والوزن والحرارة. الأوقات تخص المعالج الافتراضي. تسجيل التحضير متاح دون ملف ماكينة.

**التشغيل المحلي للفيرموير** يتطلب Python 3.11 أو 3.12. افتح الطرفية داخل مجلد المشروع ونفّذ الأوامر التالية. استخدم python3 بدل python إذا احتجت.

```sh
python -m venv .venv
```

| النظام / OS / 系统 | التثبيت / Install / 安装 | التشغيل / Run / 启动 |
|---|---|---|
| Windows | `.venv\Scripts\python.exe -m pip install -r requirements.txt` | `.venv\Scripts\python.exe lab.py` |
| macOS / Linux | `.venv/bin/python -m pip install -r requirements.txt` | `.venv/bin/python lab.py` |

تفتح الواجهة على [127.0.0.1:8765](http://127.0.0.1:8765). اختر اللغة أعلى الصفحة. أوقف الخادم باستخدام Ctrl+C. لتجربة التسجيلات وحدها يكفي Python وتشغيل `python lab.py` دون تثبيت Unicorn.

1. **محاكي الماكينة** يعرض تسجيل تحضير 248 مل على 530 و500 وتسجيلَي طحن 16 غ على 500 و530. يمكن تغيير السرعة وتصدير JSON. الشرطة تعني أن القياس غير متاح.
2. **البرامج الثابتة** تتيح اختيار ملف BIN محلي لكل خانة. يُفحص الحجم وبصمة SHA-256 ومتجه الإقلاع وجدول الحساس. يوجد تعريف جاهز لكل من 12.0D.500 و12.0D.530. راجع [إضافة تعريف محلي](docs/profiles.md) للإصدارات الأخرى.
3. **مقارنة إصدارين** اختر المحاكاة المحلية بعد تحميل الصورتين ثم اختر السيناريو وشغّله. كل إصدار يقلع من البارد في عملية مستقلة. قارن الإشارات على الرسم وتوقيت أحداث البلوتوث. قد تستغرق المحاكاة عدة دقائق.
4. **دليل المطور** يشرح GATT وUART2 وشكل الإطار. راجع [دليل البروتوكول والأمثلة](docs/protocol.ar.md) لبناء قارئ على iPhone أو سطح المكتب. لا تتوفر قراءات Wi-Fi مؤكدة حتى الآن.

صور xBloom Studio باللونين الأسود والأبيض مرفقة في المشروع وتظهر تلقائيًا.

## English

[Primary developer guide](docs/protocol.md) · [Community protocol comparison](docs/interop.md)

![530 brew with controller temperature, scale and water charts](docs/brew-530-en.png)

Use the installation table above, then open [the local lab](http://127.0.0.1:8765) and choose English. Run `python lab.py` for replay only. No firmware is required for recorded trials. To execute firmware, install Unicorn, select two trusted local BIN files under **Firmware**, then choose **Compare versions → Local simulation**. Run grinding, scale and tare, water, calibration or the four-pour scenario. Each run boots a separate Cortex-M4 virtual MCU. Inspect messages, switch chart signals and export JSON.

The simulator includes the official black and white xBloom Studio photos. The simulator displays them automatically.

## 简体中文

[阅读简体中文开发指南](docs/protocol.zh-CN.md)

![530 固件的温度、称重与注水曲线](docs/brew-530-zh.png)

这是非官方的 xBloom Studio J15 咖啡机仿真实验室。按上表安装并启动，打开[本地页面](http://127.0.0.1:8765)，选择简体中文。只看回放可直接运行 `python lab.py`，无需固件或 Unicorn。要实际运行固件，请安装依赖，在“固件”中分别载入两份可信的本地 BIN 文件，再进入“版本对比”选择“本地仿真”。两个版本分别冷启动，可对比研磨、称重去皮、出水、研磨校准和四段冲煮。图表使用虚拟时间，空值表示没有读数。

仓库已内置黑色和白色的官方产品照片，打开后即可查看。

![Recorded firmware comparison](docs/compare.png)

## Project boundaries

No license has been granted for redistribution or reuse at this time. Independent research project, not affiliated with xBloom. The black and white product photos are from the official xBloom app. xBloom product imagery and branding belong to their respective owners. Bklit UI attribution is in [frontend/BKLIT-LICENSE.txt](frontend/BKLIT-LICENSE.txt). Firmware, APKs, accounts and device identifiers are excluded. Use only trusted inputs. A separate process is not a security sandbox.

Tests run with `python -m unittest discover -s tests`. See [test evidence](docs/experiments.md), [firmware profiles](docs/profiles.md) and [developer reference](docs/protocol.md).

Rebuild the bundled [Bklit UI](https://bklit.com/docs/npm-package) charts from `frontend/brew-charts.jsx` using `npm ci` and `npm run build`. Python users can run the checked-in bundle directly.
