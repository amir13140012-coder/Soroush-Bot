
import asyncio
import ast
import json
import time
import os
import tempfile
import requests
import re
from datetime import datetime

import spluspy
from spluspy.tl import functions, types
import spluspy.client.soroushclient as soroushclient_module
import spluspy.methods.uploads.send_file as upload_module
import spluspy.methods.uploads.upload_file as upload_file_module

# رفع خطای داخلی کتابخانه هنگام ارسال فایل
upload_module.functions = functions
upload_file_module.functions = functions
spluspy.Client.upload_file.__globals__["functions"] = functions
spluspy.Client.send_file.__globals__["functions"] = functions
spluspy.Client.send_file.__globals__["types"] = types
upload_module.SendFile.send_file.__globals__["functions"] = functions
soroushclient_module.functions = functions
soroushclient_module.types = types

client = spluspy.Client("sokhango_session")

BASE_NAME = "‌‌‌Losiy"
CLOCK_INTERVAL = 10
SETTINGS_FILE = "losiyy_settings.json"

def load_losiyy_settings():
    import json
    from pathlib import Path

    defaults = {
        "base_name": "‌‌‌Losiy",
        "clock_enabled": True,
        "bold_enabled": True,
        "message_clock_enabled": True,
        "shaytooni_enabled": False,
        "message_font_style": 0,
        "profile_clock_style": 0,
        "owner_id": 70367562
    }
    try:
        data = json.loads(
            Path(SETTINGS_FILE).read_text(encoding="utf-8")
        )
        if isinstance(data, dict):
            defaults.update(data)
    except (OSError, ValueError):
        pass
    return defaults

API_URL = "https://farsihoosh.ir/api/tts"

processed = set()
voice_requests = set()


def create_voice(text, output_path):
    api_key = os.getenv("FARSIHOOSH_API_KEY")

    if not api_key:
        raise RuntimeError("کلید فارسی‌هوش تنظیم نشده است.")

    response = requests.post(
        API_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "text": text,
            "model": "omnivoice",
            "instruct": "male",
        },
        timeout=120,
    )

    if not response.ok:
        raise RuntimeError(
            f"خطای فارسی‌هوش: HTTP {response.status_code} - "
            f"{response.text[:300]}"
        )

    content_type = response.headers.get("Content-Type", "").lower()

    if "audio" not in content_type and "octet-stream" not in content_type:
        raise RuntimeError(
            f"پاسخ سرویس فایل صوتی نیست: {content_type}"
        )

    with open(output_path, "wb") as file:
        file.write(response.content)



# =========================


# =========================
# DELETE MY MESSAGES IN ALL UNPINNED CHATS
# =========================
# DELETE MY MESSAGES / USER MESSAGES
# =========================

delete_locks = {}

def is_delete_command(text):
    text = (text or "").strip()
    return (
        text == "حذف همه"
        or re.fullmatch(r"حذف\s+\d+", text)
        or re.fullmatch(r"حذفش\s+\d+", text)
        or re.fullmatch(r"ربات سلف حذف پیام هاش آیدی\s+\d+ تعداد\s+\d+", text)
    )


@client.on_message()
async def delete_my_messages_handler(client, event):
    text = (getattr(event, "raw_text", "") or "").strip()

    if not is_delete_command(text) or not getattr(event, "out", False):
        return

    chat_id = getattr(event, "chat_id", None)
    if chat_id is None:
        return

    target_id = None

    if text == "حذف همه":
        count = 1000
    else:
        own_match = re.fullmatch(r"حذف\s+(\d+)", text)
        reply_match = re.fullmatch(r"حذفش\s+(\d+)", text)
        id_match = re.fullmatch(
            r"ربات سلف حذف پیام هاش آیدی\s+(\d+) تعداد\s+(\d+)", text
        )

        if own_match:
            count = int(own_match.group(1))
        elif reply_match:
            count = int(reply_match.group(1))
            try:
                replied = await event.get_reply_message()
                if replied is None:
                    await client.send_message(chat_id, "❌ اول روی پیام شخص ریپلای کن.")
                    return
                target_id = getattr(replied, "sender_id", None)
            except Exception:
                target_id = None

            if target_id is None:
                await client.send_message(chat_id, "❌ فرستنده پیدا نشد.")
                return
        elif id_match:
            target_id = int(id_match.group(1))
            count = int(id_match.group(2))
        else:
            return

    if count < 1 or count > 1000:
        await client.send_message(chat_id, "تعداد باید بین ۱ تا ۱۰۰۰ باشد.")
        return

    lock = delete_locks.setdefault(chat_id, asyncio.Lock())
    if lock.locked():
        return

    async with lock:
        try:
            command_id = getattr(event, "id", None)
            message_ids = []

            async for msg in client.iter_messages(chat_id, limit=3000):
                msg_id = getattr(msg, "id", None)
                if msg_id is None or msg_id == command_id:
                    continue

                if target_id is None:
                    matches = getattr(msg, "out", False) is True
                else:
                    matches = getattr(msg, "sender_id", None) == target_id

                if matches:
                    message_ids.append(msg_id)
                    if len(message_ids) >= count:
                        break

            if not message_ids:
                await client.send_message(chat_id, "پیامی پیدا نشد.")
                return

            await client.delete_messages(chat_id, message_ids, revoke=True)
            await client.send_message(chat_id, f"🗑️ {len(message_ids)} پیام حذف شد.")

        except Exception as e:
            print("خطا در حذف پیام‌ها:", repr(e))
            try:
                await client.send_message(chat_id, "❌ حذف پیام‌ها ناموفق بود.")
            except Exception:
                pass


# تبدیل ساعت معمولی به اعداد بالانویس
def small_clock():
    clock = datetime.now().strftime("%H:%M")
    return clock.translate(
        str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
    )



MESSAGE_FONT_STYLES = [
    ("♡ ", " ♡"),
    ("『", "』"),
    ("୨୧ ", " ୨୧"),
    ("♛ ", " ♛"),
    ("🎀 ", " 🎀"),
    ("— ", " —"),
    ("✧ ", " ✧"),
    ("༺ ", " ༻"),
    ("♥ ", " ♥"),
    ("꧁ ", " ꧂"),
    ("𓆩 ", " 𓆪"),
    ("☾ ", " ☽"),
    ("❀ ", " ❀"),
    ("⌁ ", " ⌁"),
    ("✨ ", " ✨"),
    ("❥ ", " ❥"),
    ("⋆ ", " ⋆"),
    ("⟡ ", " ⟡"),
    ("࿐ ", " ࿐"),
    ("⊹ ", " ⊹"),
]

PROFILE_CLOCK_STYLES = [
    ("🕒 ", ""),
    ("♡ 🕒 ", " ♡"),
    ("『🕒 ", "』"),
    ("୨୧ 🕒 ", " ୨୧"),
    ("♛ 🕒 ", " ♛"),
    ("🎀 🕒 ", " 🎀"),
    ("✧ 🕒 ", " ✧"),
    ("༺ 🕒 ", " ༻"),
    ("♥ 🕒 ", " ♥"),
    ("꧁ 🕒 ", " ꧂"),
    ("𓆩 🕒 ", " 𓆪"),
    ("☾ 🕒 ", " ☽"),
    ("❀ 🕒 ", " ❀"),
    ("⌁ 🕒 ", " ⌁"),
    ("✨ 🕒 ", " ✨"),
    ("❥ 🕒 ", " ❥"),
    ("⋆ 🕒 ", " ⋆"),
    ("⟡ 🕒 ", " ⟡"),
    ("࿐ 🕒 ", " ࿐"),
    ("⊹ 🕒 ", " ⊹"),
]

def apply_visual_style(value, styles, number):
    try:
        number = int(number)
    except (TypeError, ValueError):
        return value
    if 1 <= number <= len(styles):
        before, after = styles[number - 1]
        return before + value + after
    return value


async def handle_bold_message(event):
    text = (getattr(event, "raw_text", "") or "").strip()

    if not getattr(event, "out", False) or not text:
        return

    settings = load_losiyy_settings()
    bold_enabled = settings.get("bold_enabled", True)
    clock_enabled = settings.get("message_clock_enabled", True)
    font_style = settings.get("message_font_style", 0)

    if not bold_enabled and not clock_enabled and not font_style:
        return

    if text == "ترجمه":
        return

    message_key = (getattr(event, "chat_id", None), getattr(event, "id", None))
    if message_key in TRANSLATION_MESSAGE_IDS:
        return

    setting_commands = (
        "ساعت پروفایل روشن", "ساعت پروفایل خاموش",
        "ساعت پیام روشن", "ساعت پیام خاموش",
        "بولد روشن", "بولد خاموش"
    )

    if text in setting_commands:
        return

    if (
        text.startswith("/")
        or text == "پینگ"
        or text.startswith("تکرار ")
        or text.startswith(("حساب ", "ماشین حساب ", "پاسخگو ", "حذف پاسخگو "))
        or text in ("پاسخگو روشن", "پاسخگو خاموش", "لیست پاسخگو")
        or text in ("راهنما", "نصب", "خاموش", "تگ همه", "توقف تگ")
        or text.startswith("📣 اعضای گروه:")
        or text.startswith("فونت ") or text == "فونت‌ها"
        or is_delete_command(text)
    ):
        return

    if (
        text in ("سکوت", "رفع سکوت", "بن", "رفع بن")
        or text.startswith(("سکوت ", "رفع سکوت ", "بن ", "رفع بن "))
    ):
        return

    clock_pattern = r"[⁰¹²³⁴⁵⁶⁷⁸⁹]{2}:[⁰¹²³⁴⁵⁶⁷⁸⁹]{2}$"
    if re.search(clock_pattern, text):
        return

    result = apply_visual_style(text, MESSAGE_FONT_STYLES, font_style)
    if clock_enabled:
        result += " " + small_clock()

    if bold_enabled:
        result = f"**{result}**"

    try:
        await event.edit(result, parse_mode="md" if bold_enabled else None)
    except Exception as e:
        print("خطا در قالب‌بندی پیام:", repr(e))


async def save_losiyy_settings(settings):
    import json
    from pathlib import Path
    Path(SETTINGS_FILE).write_text(
        json.dumps(settings, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


@client.on_message()
async def visual_settings_handler(client, event):
    if not getattr(event, "out", False):
        return

    text = (getattr(event, "raw_text", "") or "").strip()

    commands = {
        "ساعت پروفایل روشن": ("clock_enabled", True),
        "ساعت پروفایل خاموش": ("clock_enabled", False),
        "ساعت پیام روشن": ("message_clock_enabled", True),
        "ساعت پیام خاموش": ("message_clock_enabled", False),
        "بولد روشن": ("bold_enabled", True),
        "بولد خاموش": ("bold_enabled", False),
    }

    if text not in commands:
        return

    key, value = commands[text]
    settings = load_losiyy_settings()
    settings[key] = value

    try:
        await save_losiyy_settings(settings)
        state = "روشن شد" if value else "خاموش شد"
        await event.edit(f"تنظیم موردنظر با موفقیت {state} ✅")
        print(f"تنظیم {key} = {value}")
    except Exception as e:
        print("خطا در ذخیره تنظیمات:", repr(e))
        try:
            await event.edit("ذخیره تنظیمات ناموفق بود ❌")
        except Exception:
            pass


@client.on_message()
async def calculator_handler(client, event):
    text = (getattr(event, "raw_text", "") or "").strip()

    if not getattr(event, "out", False):
        return

    if text in ("حساب", "ماشین حساب"):
        await event.edit("🧮 مثال: حساب (20+10)*5")
        return

    if not text.startswith(("حساب ", "ماشین حساب ")):
        return

    expression = text.split(" ", 1)[1].strip()

    if not expression or len(expression) > 100:
        await event.edit("❌ عبارت محاسبه معتبر نیست.")
        return

    operators = {
        ast.Add: lambda a, b: a + b,
        ast.Sub: lambda a, b: a - b,
        ast.Mult: lambda a, b: a * b,
        ast.Div: lambda a, b: a / b,
        ast.FloorDiv: lambda a, b: a // b,
        ast.Mod: lambda a, b: a % b,
        ast.Pow: lambda a, b: a ** b,
    }

    unary = {
        ast.UAdd: lambda a: a,
        ast.USub: lambda a: -a,
    }

    def calculate(node):
        if isinstance(node, ast.Expression):
            return calculate(node.body)

        if isinstance(node, ast.Constant):
            if type(node.value) not in (int, float):
                raise ValueError()
            return node.value

        if isinstance(node, ast.BinOp) and type(node.op) in operators:
            a = calculate(node.left)
            b = calculate(node.right)

            if isinstance(node.op, ast.Pow) and abs(b) > 10:
                raise ValueError()

            result = operators[type(node.op)](a, b)

            if abs(result) > 10**100:
                raise ValueError()

            return result

        if isinstance(node, ast.UnaryOp) and type(node.op) in unary:
            return unary[type(node.op)](calculate(node.operand))

        raise ValueError()

    try:
        tree = ast.parse(expression, mode="eval")
        result = calculate(tree)

        if isinstance(result, float):
            result = f"{result:.10f}".rstrip("0").rstrip(".")

        await event.edit(f"🧮 **نتیجه:** `{result}`", parse_mode="md")

    except ZeroDivisionError:
        await event.edit("❌ تقسیم بر صفر امکان‌پذیر نیست.")
    except Exception:
        await event.edit("❌ عبارت ریاضی نامعتبر است.")



@client.on_message()
async def repeat_message_handler(client, event):
    text = (getattr(event, "raw_text", "") or "").strip()

    if not getattr(event, "out", False):
        return

    if not text.startswith("تکرار "):
        return

    parts = text.split(maxsplit=2)

    if len(parts) != 3:
        await event.edit("❌ قالب دستور: تکرار ۳ متن")
        return

    try:
        count = int(parts[1].translate(
            str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
        ))
    except ValueError:
        await event.edit("❌ تعداد باید عدد باشد.")
        return

    message = parts[2].strip()

    if not 1 <= count <= 10:
        await event.edit("❌ تعداد تکرار باید بین ۱ تا ۱۰ باشد.")
        return

    if not message or len(message) > 1000:
        await event.edit("❌ متن پیام معتبر نیست یا بیش از حد طولانی است.")
        return

    chat_id = getattr(event, "chat_id", None)
    if chat_id is None:
        await event.edit("❌ شناسه گفتگو پیدا نشد.")
        return

    try:
        await event.edit(f"🔁 در حال ارسال {count} بار پیام...")
        for i in range(count):
            await client.send_message(chat_id, message)
            if i < count - 1:
                await asyncio.sleep(0.5)
    except Exception as e:
        print("خطا در تکرار پیام:", repr(e))
        try:
            await event.edit("❌ ارسال پیام‌ها کامل نشد.")
        except Exception:
            pass




@client.on_message()
async def font_settings_handler(client, event):
    if not getattr(event, "out", False):
        return

    text = (getattr(event, "raw_text", "") or "").strip()

    if not (
        text == "فونت‌ها"
        or text in ("فونت پیام خاموش", "فونت ساعت خاموش")
        or text.startswith("فونت پیام ")
        or text.startswith("فونت ساعت ")
    ):
        return

    settings = load_losiyy_settings()

    if text == "فونت‌ها":
        lines = [
            "🎀 **فهرست استایل‌های پیام**",
            "━━━━━━━━━━━━━━━━━━"
        ]
        for i, (a, b) in enumerate(MESSAGE_FONT_STYLES, 1):
            lines.append(f"{i:02}. {a}نمونه پیام{b}")

        lines += [
            "",
            "🕒 **فهرست استایل‌های ساعت پروفایل**",
            "━━━━━━━━━━━━━━━━━━"
        ]
        for i, (a, b) in enumerate(PROFILE_CLOCK_STYLES, 1):
            lines.append(f"{i:02}. {a}12:30{b}")

        lines += [
            "",
            "━━━━━━━━━━━━━━━━━━",
            "انتخاب استایل پیام: فونت پیام ۱ تا ۲۰",
            "انتخاب استایل ساعت: فونت ساعت ۱ تا ۲۰",
            "خاموش‌کردن: فونت پیام خاموش | فونت ساعت خاموش"
        ]

        try:
            await event.edit("\n".join(lines), parse_mode="md")
        except Exception as e:
            print("[FONT DISPLAY ERROR]", repr(e), flush=True)
        return

    if text == "فونت پیام خاموش":
        settings["message_font_style"] = 0
        await save_losiyy_settings(settings)
        await event.edit("استایل پیام خاموش شد. ✅")
        return

    if text == "فونت ساعت خاموش":
        settings["profile_clock_style"] = 0
        await save_losiyy_settings(settings)
        await event.edit("استایل ساعت خاموش شد. ✅")
        return

    import re
    match = re.fullmatch(r"فونت (پیام|ساعت) ([0-9۰-۹]{1,2})", text)
    if not match:
        return

    number = int(match.group(2).translate(str.maketrans(
        "۰۱۲۳۴۵۶۷۸۹", "0123456789"
    )))
    if not 1 <= number <= 20:
        await event.edit("شماره استایل باید بین ۱ تا ۲۰ باشد.")
        return

    key = "message_font_style" if match.group(1) == "پیام" else "profile_clock_style"
    settings[key] = number
    await save_losiyy_settings(settings)
    await event.edit(f"استایل شماره {number} ذخیره شد. ✅")


@client.on_message()
async def help_handler(client, event):
    text = (getattr(event, "raw_text", "") or "").strip()

    if not getattr(event, "out", False) or text != "راهنما":
        return

    message = """✨ **LOSΙY BOT** ✨
━━━━━━━━━━━━━━━━━━
📚 **راهنمای کامل ربات**

👤 **۱. پروفایل و ظاهر پیام**
• `ساعت پروفایل روشن`
• `ساعت پروفایل خاموش`
• `ساعت پیام روشن`
• `ساعت پیام خاموش`
• `بولد روشن`
• `بولد خاموش`

🎀 **۲. فونت پیام (۲۰ استایل)**"""

    message += "\n" + "\n".join(
        f"• {i:02} | {a}نمونه پیام{b} | فونت پیام {i}"
        for i, (a, b) in enumerate(MESSAGE_FONT_STYLES, 1)
    )

    message += """

🕒 **۳. فونت ساعت پروفایل (۲۰ استایل)**"""

    message += "\n" + "\n".join(
        f"• {i:02} | {a}12:30{b} | فونت ساعت {i}"
        for i, (a, b) in enumerate(PROFILE_CLOCK_STYLES, 1)
    )

    message += """

• `فونت پیام خاموش`
• `فونت ساعت خاموش`

━━━━━━━━━━━━━━━━━━
🏓 **۴. پینگ و اتصال**
• `پینگ` — بررسی اتصال

🗑️ **۵. حذف پیام‌ها**
• `حذف همه`
• `حذف ۲۰`
• `حذفش ۲۰` — با ریپلای
• `ربات سلف حذف پیام هاش آیدی 12345 تعداد ۲۰`
محدوده تعداد: ۱ تا ۱۰۰۰

🔁 **۶. تکرار پیام**
• `تکرار ۳ سلام`
حداکثر تعداد: ۱۰

🧮 **۷. ماشین حساب**
• `حساب 25+35`
• `ماشین حساب (20+10)*5`
• `حساب 2**8`

🤖 **۸. پاسخگوی خودکار**
• `پاسخگو سلام | سلام خوبی؟`
• `پاسخگو روشن`
• `پاسخگو خاموش`
• `لیست پاسخگو`
• `حذف پاسخگو سلام`

🌐 **۹. مترجم**
• روی پیام ریپلای کن و `ترجمه` بفرست.
• تشخیص خودکار زبان و ترجمه به فارسی

🔇 **۱۰. مدیریت گروه**
• `سکوت` — با ریپلای
• `سکوت @username`
• `رفع سکوت` — با ریپلای یا نام کاربری
• `بن` — با ریپلای یا نام کاربری
• `رفع بن` — لغو مسدودیت
نیازمند دسترسی مدیریتی مناسب

🚫 **۱۱. بلاک و آنبلاک**
• `بلاک` — در گفت‌وگوی خصوصی
• `انبلاک` — رفع بلاک

👥 **۱۲. تگ گروه**
• `تگ همه`
• `توقف تگ`

😈 **۱۳. شیطونی**
• `شیطونی روشن`
• `شیطونی خاموش`

🧩 **۱۴. افزونه‌ها**
• `نصب افزونه`
• `حذف افزونه`

━━━━━━━━━━━━━━━━━━
💎 **LOSΙY BOT**
👑 سازنده سلف: @Losiy"""

    try:
        await event.edit(message, parse_mode="md")
    except Exception as e:
        print("[HELP ERROR]", repr(e), flush=True)
AUTO_REPLY_FILE = "losiyy_auto_replies.json"

def load_auto_replies():
    import json
    from pathlib import Path
    try:
        data = json.loads(Path(AUTO_REPLY_FILE).read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {"enabled": False, "items": {}}


def save_auto_replies(data):
    import json
    from pathlib import Path
    Path(AUTO_REPLY_FILE).write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )



@client.on_message()
async def auto_reply_handler(client, event):
    try:
        text = (getattr(event, "raw_text", "") or "").strip()
        outgoing = getattr(event, "out", False)
        chat_id = str(getattr(event, "chat_id", "") or "")

        def normalize(value):
            return (
                (value or "")
                .replace("ي", "ی")
                .replace("ك", "ک")
                .replace("\u200c", "")
                .strip()
                .casefold()
            )

        data = load_auto_replies()
        data.setdefault("items", {})
        data.setdefault("enabled_chats", [])

        if outgoing:
            if text == "پاسخگو روشن":
                if not chat_id:
                    await event.edit("❌ شناسه این چت دریافت نشد.")
                    return

                enabled = [str(x) for x in data["enabled_chats"]]
                if chat_id not in enabled:
                    enabled.append(chat_id)

                data["enabled_chats"] = enabled
                save_auto_replies(data)
                await event.edit("✅ پاسخ‌گو فقط در همین چت روشن شد.")
                return

            if text == "پاسخگو خاموش":
                data["enabled_chats"] = [
                    str(x) for x in data["enabled_chats"]
                    if str(x) != chat_id
                ]
                save_auto_replies(data)
                await event.edit("🔕 پاسخ‌گو در همین چت خاموش شد.")
                return

            if text.startswith("پاسخگو ") and text not in (
                "پاسخگو روشن", "پاسخگو خاموش"
            ):
                parts = text[len("پاسخگو "):].split("|", 1)
                if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
                    await event.edit("❌ قالب دستور درست نیست.\nنمونه: پاسخگو سلام | سلام، خوبی؟")
                    return

                question = parts[0].strip()
                answer = parts[1].strip()
                data["items"][question] = {
                    "question": question,
                    "answer": answer
                }
                save_auto_replies(data)
                await event.edit("✅ پاسخ ثبت شد.")
                return

            if text == "لیست پاسخگو":
                items = data["items"]
                if not items:
                    await event.edit("📭 هنوز پاسخی ثبت نشده.")
                else:
                    lines = ["📋 فهرست پاسخ‌ها:"]
                    for item in items.values():
                        lines.append("• " + str(item.get("question", "")))
                    await event.edit("\n".join(lines))
                return

            if text.startswith("حذف پاسخگو "):
                question = text[len("حذف پاسخگو "):].strip()
                found = None
                for key, item in data["items"].items():
                    if normalize(item.get("question", key)) == normalize(question):
                        found = key
                        break

                if found is not None:
                    del data["items"][found]
                    save_auto_replies(data)
                    await event.edit("✅ پاسخ حذف شد.")
                else:
                    await event.edit("❌ این پاسخ پیدا نشد.")
                return

            return

        # در چت‌های غیرفعال هیچ پاسخی بررسی نمی‌شود.
        if not chat_id or chat_id not in [
            str(x) for x in data.get("enabled_chats", [])
        ]:
            return

        if not text:
            return

        incoming = normalize(text)
        for item in data["items"].values():
            question = normalize(item.get("question", ""))
            if question and incoming == question:
                answer = item.get("answer", "")
                if answer:
                    await client.send_message(event.chat_id, answer)
                return

    except Exception as e:
        print("[AUTO REPLY ERROR]", repr(e))

TRANSLATION_MESSAGE_IDS = set()

@client.on_message()
async def translate_reply_handler(client, event):
    text = (getattr(event, "raw_text", "") or "").strip()

    if text != "ترجمه" or not getattr(event, "out", False):
        return

    try:
        replied = await event.get_reply_message()
        if replied is None:
            await event.edit("❌ اول روی پیام موردنظر ریپلای کن.")
            return

        source_text = (
            getattr(replied, "raw_text", None)
            or getattr(replied, "message", None)
            or ""
        ).strip()

        if not source_text:
            await event.edit("❌ این پیام متن قابل ترجمه ندارد.")
            return

        if len(source_text) > 4500:
            await event.edit("❌ متن بیش از حد طولانی است.")
            return

        message_id = getattr(event, "id", None)
        chat_id = getattr(event, "chat_id", None)
        if message_id is not None:
            TRANSLATION_MESSAGE_IDS.add((chat_id, message_id))

        await event.edit("🌐 در حال ترجمه...")

        import asyncio
        import requests
        import html
        from langdetect import detect
        from deep_translator import GoogleTranslator

        def do_translate(value):
            errors = []

            try:
                source = detect(value)
                aliases = {
                    "zh-cn": "zh-CN",
                    "zh-tw": "zh-TW",
                    "iw": "he",
                    "jw": "jv"
                }
                source = aliases.get(source.lower(), source)

                response = requests.get(
                    "https://api.mymemory.translated.net/get",
                    params={
                        "q": value,
                        "langpair": f"{source}|fa"
                    },
                    headers={"User-Agent": "Mozilla/5.0"},
                    timeout=20
                )
                response.raise_for_status()
                data = response.json()

                translated = data.get("responseData", {}).get(
                    "translatedText", ""
                )

                if data.get("responseStatus") == 200 and translated:
                    translated = html.unescape(translated).strip()
                    if translated:
                        return translated

                errors.append("MyMemory: " + str(data.get("responseStatus")))

            except Exception as e:
                errors.append("MyMemory: " + repr(e))

            try:
                return GoogleTranslator(
                    source="auto", target="fa"
                ).translate(value)
            except Exception as e:
                errors.append("Google: " + repr(e))

            raise RuntimeError(" | ".join(errors))

        result = await asyncio.to_thread(do_translate, source_text)

        if result:
            await event.edit(result)
        else:
            await event.edit("❌ ترجمه‌ای دریافت نشد.")

    except Exception as e:
        print("[TRANSLATOR ERROR]", repr(e), flush=True)
        try:
            await event.edit(
                "❌ خطای ترجمه:\n" + str(e)[:1200]
            )
        except Exception:
            pass




@client.on_message()
async def moderation_commands_handler(client, event):
    text = (getattr(event, "raw_text", "") or "").strip()

    commands = ("رفع سکوت", "رفع بن", "سکوت", "بن")
    command = next(
        (cmd for cmd in commands if text == cmd or text.startswith(cmd + " ")),
        None
    )
    if command is None:
        return

    if not getattr(event, "out", False):
        return

    settings = load_losiyy_settings()
    owner_id = int(settings.get("owner_id", 70367562))
    if getattr(event, "sender_id", None) != owner_id:
        return

    peer = getattr(event, "peer_id", None)
    if not (
        getattr(event, "is_group", False)
        or getattr(event, "is_channel", False)
        or type(peer).__name__ in ("PeerChat", "PeerChannel")
    ):
        await event.edit("❌ این دستور فقط در گروه قابل استفاده است.")
        return

    try:
        remainder = text[len(command):].strip()
        target_id = None

        if remainder:
            username = remainder.split()[0]
            if not username.startswith("@"):
                username = "@" + username
            entity = await client.get_entity(username)
            if isinstance(entity, list):
                entity = entity[0] if entity else None
            target_id = getattr(entity, "id", None)
        else:
            replied = await event.get_reply_message()
            if replied is not None:
                target_id = getattr(replied, "sender_id", None)

        if not target_id:
            await event.edit(
                "❌ روی پیام شخص ریپلای کن یا نام کاربری او را بنویس.\n"
                "مثال: سکوت @username"
            )
            return

        if int(target_id) == owner_id:
            await event.edit("❌ نمی‌تونی این دستور رو روی حساب خودت اجرا کنی.")
            return

        chat_id = event.chat_id

        if command == "سکوت":
            rights = types.ChatBannedRights(
                until_date=None,
                send_messages=True
            )
            await client.restrict_chat_member(
                chat_id, target_id, permissions=rights
            )
            await event.edit("🔇 کاربر سکوت شد.")

        elif command == "رفع سکوت":
            rights = types.ChatBannedRights(until_date=None)
            await client.restrict_chat_member(
                chat_id, target_id, permissions=rights
            )
            await event.edit("🔊 محدودیت ارسال پیام برداشته شد.")

        elif command == "بن":
            await client.ban_chat_member(chat_id, target_id)
            await event.edit("⛔ کاربر بن شد.")

        elif command == "رفع بن":
            await client.unban_chat_member(chat_id, target_id)
            await event.edit("✅ بن کاربر برداشته شد.")

    except Exception as e:
        print("[MODERATION ERROR]", repr(e))
        try:
            await event.edit(
                "❌ اجرای دستور ناموفق بود. دسترسی مدیریت و هدف دستور رو بررسی کن."
            )
        except Exception:
            pass


@client.on_message()
async def block_commands_handler(client, event):
    text = (getattr(event, "raw_text", "") or "").strip()

    if not getattr(event, "out", False):
        return

    if text not in ("بلاک", "انبلاک"):
        return

    # فقط پیوی؛ گروه و کانال نادیده گرفته می‌شوند
    if getattr(event, "is_group", False) or getattr(event, "is_channel", False):
        return

    try:
        chat = await event.get_chat()
        user_id = getattr(chat, "id", None)

        if not user_id:
            return

        if text == "بلاک":
            await client(functions.contacts.BlockRequest(id=user_id))
            await event.edit("🚫 این شخص بلاک شد.")
        else:
            await client(functions.contacts.UnblockRequest(id=user_id))
            await event.edit("✅ این شخص از بلاک خارج شد.")

    except Exception as e:
        print("خطا در دستور بلاک:", repr(e))


@client.on_message()
async def ping_handler(client, event):
    text = (getattr(event, "raw_text", "") or "").strip()

    if not getattr(event, "out", False) or text != "پینگ":
        return

    try:
        start = time.perf_counter()
        await client.get_me()
        elapsed = round((time.perf_counter() - start) * 1000)

        await event.edit(
            f"**🏓 𝐋𝐎𝐒𝐈𝐘 𝐏𝐈𝐍𝐆**\n\n"
            f"⚡ پونگ! اتصال برقرار است\n\n"
            f"⏱ زمان پاسخ‌گویی: {elapsed}ms\n"
            f"📡 وضعیت: آنلاین\n\n"
            f"━━━━━━━━━━━━━━\n"
            f"⚡ 𝐋𝐎𝐒𝐈𝐘 𝐁𝐎𝐓",
            parse_mode="md"
        )
    except Exception as e:
        print("خطا در پینگ:", repr(e))
        try:
            await event.edit("❌ اندازه‌گیری پینگ ناموفق بود.")
        except Exception as edit_error:
            print("خطای ویرایش پینگ:", repr(edit_error))


@client.on_message()
async def bold_my_messages(client, event):
    await handle_bold_message(event)


@client.on_edited_message()
async def bold_edited_messages(client, event):
    await handle_bold_message(event)


async def update_clock():
    while True:
        try:
            settings = load_losiyy_settings()
            me = await client.get_me()

            if me is not None:
                current_name = (
                    getattr(me, "first_name", None) or ""
                ).strip()

                base_name = re.sub(
                    r"\s*(?:♡|『|୨୧|♛|🎀|—|✧|༺|♥|꧁|𓆩|☾|❀|⌁|✨|❥|⋆|⟡|࿐|⊹)*\s*🕒.*$",
                    "",
                    current_name
                ).strip()

                if settings.get("clock_enabled", True):
                    clock = datetime.now().strftime("%H:%M")
                    clock_style = settings.get("profile_clock_style", 0)
                    clock = apply_visual_style(
                        clock, PROFILE_CLOCK_STYLES, clock_style
                    )
                    if clock_style:
                        before, after = PROFILE_CLOCK_STYLES[int(clock_style) - 1]
                        profile_name = f"{base_name} {before}{datetime.now().strftime('%H:%M')}{after}".strip()
                    else:
                        profile_name = f"{base_name} 🕒 {clock}".strip()
                else:
                    profile_name = base_name

                if current_name != profile_name:
                    await client.update_profile(first_name=profile_name)
                    print("نام پروفایل:", profile_name)

        except Exception as e:
            print("خطا در بروزرسانی ساعت:", repr(e))

        await asyncio.sleep(CLOCK_INTERVAL)


# === GROUP TAG SYSTEM ===

tag_locks = {}


@client.on_message()
async def group_tag_handler(client, event):
    text = (getattr(event, "raw_text", "") or "").strip()

    if text != "تگ همه":
        return

    settings = load_losiyy_settings()
    owner_id = int(settings.get("owner_id", 70367562))

    if not getattr(event, "out", False):
        return

    if getattr(event, "sender_id", None) != owner_id:
        return

    chat_id = getattr(event, "chat_id", None)
    if chat_id is None:
        return

    is_group = getattr(event, "is_group", None)
    peer = getattr(event, "peer_id", None)

    if is_group is False:
        return

    if is_group is None:
        peer_type = type(peer).__name__
        if peer_type not in ("PeerChat", "PeerChannel"):
            return

    lock = tag_locks.setdefault(chat_id, asyncio.Lock())

    if lock.locked():
        return

    async with lock:
        try:
            members = await client.get_chat_members(
                chat_id,
                limit=100
            )

            unique_members = {}
            for user in members:
                uid = getattr(user, "id", None)

                if uid is None:
                    continue

                if getattr(user, "deleted", False):
                    continue

                if getattr(user, "bot", False):
                    continue

                unique_members[uid] = user

            if not unique_members:
                await client.send_message(
                    chat_id,
                    "عضوی برای تگ کردن پیدا نشد."
                )
                return

            prefix = "📣 اعضای گروه:\n"
            message = prefix
            entities = []

            for user in unique_members.values():
                first = getattr(user, "first_name", None) or ""
                last = getattr(user, "last_name", None) or ""
                name = (first + " " + last).strip()

                if not name:
                    name = getattr(user, "username", None) or str(user.id)

                name = name.replace("\n", " ").replace("\r", " ")

                offset = len(message.encode("utf-16-le")) // 2
                length = len(name.encode("utf-16-le")) // 2

                entities.append(
                    types.MessageEntityMentionName(
                        offset=offset,
                        length=length,
                        user_id=user.id
                    )
                )

                message += name + "\n"

            await client.send_message(
                chat_id,
                message.strip(),
                parse_mode=None,
                formatting_entities=entities
            )

            print(
                f"تگ موفق: گروه {chat_id}، "
                f"{len(unique_members)} عضو"
            )

        except Exception as e:
            print("خطای سیستم تگ:", repr(e))
            try:
                await client.send_message(
                    chat_id,
                    "خطا در دریافت اعضا یا ارسال منشن."
                )
            except Exception as send_error:
                print("خطای ارسال پیام خطا:", repr(send_error))





@client.on_message()
async def shaytooni_handler(client, event):
    import random

    if not getattr(event, "out", False):
        return

    text = (getattr(event, "raw_text", "") or "").strip()
    if not text:
        return

    settings = load_losiyy_settings()

    if text == "شیطونی روشن":
        settings["shaytooni_enabled"] = True
        await save_losiyy_settings(settings)
        await event.edit("😈 شیطونی روشن شد! حالا حواست به زبونم باشه 💅")
        return

    if text == "شیطونی خاموش":
        settings["shaytooni_enabled"] = False
        await save_losiyy_settings(settings)
        await event.edit("😇 باشه، فعلاً آدم شدم!")
        return

    if not settings.get("shaytooni_enabled", False):
        return

    if text.startswith(("😈", "😇", "/", "فونت ")) or text == "فونت‌ها":
        return

    ignored = (
        "راهنما", "پینگ", "حساب ", "ماشین حساب",
        "تکرار ", "ترجمه", "حذف", "سکوت",
        "رفع سکوت", "بن", "رفع بن", "بلاک",
        "انبلاک", "تگ ", "پاسخگو", "بولد ",
        "ساعت ", "نصب افزونه", "حذف افزونه",
        "افزونه", "شیطونی"
    )
    if text.startswith(ignored):
        return

    replies = [
        "باز تو شروع کردی؟ 😂",
        "عه! چه خبرته امروز؟ 🙄",
        "یکم آروم‌تر، دنیا که به آخر نرسیده 💅",
        "برو بابا، چه پررویی‌ای! 😂",
        "مغزت امروز رفته مرخصی؟ 😏",
        "اِی بابا، باز چه نقشه‌ای داری؟",
        "این همه حرف می‌زنی خسته نمی‌شی؟ 🤨",
        "زرنگ‌بازی درنیار، حواسم هست 😈",
        "باشه رئیس، هرچی تو بگی! البته شاید 😂",
        "خل‌بازی بسه، اصل حرفتو بزن 😜",
        "باز اومدی اعصاب منو امتحان کنی؟ 🙄"
    ]

    try:
        await client.send_message(
            event.chat_id,
            "😈 " + random.choice(replies)
        )
    except Exception as e:
        print("خطای پاسخ شیطونی:", repr(e))



async def main():
    try:
        await client.start()
        asyncio.create_task(update_clock())

        print("سخنگو اجرا شد 💗")
        await client.run_until_disconnected()

    except KeyboardInterrupt:
        print("سخنگو متوقف شد.")

    except Exception as e:
        print("خطای اجرای ربات:", repr(e))

    finally:
        disconnect = getattr(client, "disconnect", None)

        if disconnect:
            try:
                result = disconnect()

                if asyncio.iscoroutine(result):
                    await result

            except Exception:
                pass


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

