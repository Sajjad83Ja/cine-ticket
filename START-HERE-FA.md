# راه‌اندازی از اول — نسخه اصلاح‌شده

این نسخه همه اصلاحات را یکجا دارد: تحقیق با مرورگر واقعی Playwright، سقف
تحقیق، ذخیره مرحله‌ای، watchdog پنج‌دقیقه‌ای، credit guard، دستورهای Git
جدا جدا، ریپوی دستی، و ابزار Blender برای ایجنت سه‌بعدی.

## قدم ۱: ریپوی خالی بساز
در GitHub یک ریپوی Public به اسم `cine-ticket` بساز. README، `.gitignore`
و License را اضافه نکن؛ ریپو باید کاملاً خالی باشد.

## قدم ۲: پوشه تازه بساز
زیپ را در یک پوشه تازه مثل `Documents\web-agent-system-v2` استخراج کن.
پوشه قبلی را پاک نکن؛ برای مقایسه و برگشت نگهش دار.

## قدم ۳: Git را دستی وصل کن
PowerShell را باز کن و دستورها را یکی‌یکی بزن:

```powershell
cd "$HOME\Documents\web-agent-system-v2"
git init
git remote add origin https://github.com/Sajjad83Ja/cine-ticket.git
git switch -c build/cinema-ticket
```

اگر `git init` گفت ریپو از قبل هست، مشکلی نیست و ادامه بده.

## قدم ۴: Blender را روشن کن
Blender و افزونه MCP از قبل نصب‌اند؛ نصب دوباره لازم نیست.

1. Blender را باز کن.
2. کلید `N` را بزن.
3. تب `MCP for Blender` را باز کن.
4. اگر سرور روشن نیست، `Start MCP Server` را بزن.
5. باید `Connected on localhost:9876` یا وضعیت روشن سرور را ببینی.
6. Blender را باز نگه دار.

فایل `.mcp.json` آماده داخل زیپ هست و Blender در آن فعال است؛ لازم نیست
دستی ویرایشش کنی. این فایل در `.gitignore` هست و commit نمی‌شود.

## قدم ۵: Claude را باز کن
پوشه `web-agent-system-v2` را در Claude باز کن، یک New session بساز و مدل
همان DeepSeek 1M باشد. اگر برای MCPها اجازه خواست، تأیید کن.

برای تست سریع Blender، این جمله را بفرست:

```text
Use the Blender MCP tools to list the objects in the current Blender scene. Do not change anything.
```

اگر Cube و Light و Camera را آورد، اتصال درست است. اگر پنجره
`Contribute session data` آمد، تیک را نزن و Decline بزن.

## قدم ۶: پرامپت شروع
در یک New session تازه این را بفرست:

```text
/build-site Build a Persian RTL cinema ticket booking website with a cinematic dark UI and a Blender-made 3D hero. Repository already created: https://github.com/Sajjad83Ja/cine-ticket.git. Use these approved choices without asking intake questions again: public repository, FastAPI + React/Vite, guest booking with mock payment, seeded catalog with no admin UI. Stop at the requirements approval gate.
```

## قانون توقف
اگر هر مرحله بیش از ۵ دقیقه بدون ساخت یا تغییر فایل ماند، Stop بزن و
اسکرین‌شات بفرست. منتظر نمان تا کردیت بسوزد.
