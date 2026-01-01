import asyncio
import os
from telethon import TelegramClient, events
from telethon.errors import SessionPasswordNeededError

# ==================== 🔑 إعداداتك 🔑 ====================
API_ID = 32315282
API_HASH = "acdfe0167bd1ca0a8460f08829bc636d"
BOT_TOKEN = "8498812432:AAGh7AOmkr7zZs-yS8BoqDI7GeZx4DqGOL4"
# =======================================================

bot = TelegramClient('bot_stream', API_ID, API_HASH).start(bot_token=BOT_TOKEN)
user_sessions = {}
user_steps = {}

# للتحكم في عدد التحميلات المتزامنة (استغلال 400 ميجا)
upload_semaphore = asyncio.Semaphore(10)

async def hyper_transfer(u_client, bot_client, message, chat_id):
    """تحميل الملف ورفعه فوراً مع معالجة الأخطاء"""
    async with upload_semaphore:
        try:
            # فحص صارم للميديا
            if not message or not message.media:
                return

            print(f"📥 جاري معالجة الرسالة رقم {message.id}...")

            # التحميل إلى ملف مؤقت (أكثر استقراراً من الرام لتجنب خطأ bytes)
            path = await u_client.download_media(message)
            
            if not path:
                print(f"❌ فشل تحميل ميديا الرسالة {message.id}")
                return

            # الرفع للبوت
            print(f"📤 جاري الرفع...")
            await bot_client.send_file(
                chat_id,
                path,
                caption=message.text or "",
                supports_streaming=True
            )

            # حذف الملف فوراً بعد الرفع
            if os.path.exists(path):
                os.remove(path)
            
            print(f"✅ تم نقل الرسالة {message.id} بنجاح.")

        except Exception as e:
            print(f"⚠️ خطأ في الرسالة {message.id}: {str(e)}")

@bot.on(events.NewMessage(pattern='/start'))
async def start_handler(event):
    uid = event.sender_id
    if uid in user_sessions:
        await event.respond("🚀 متصل وجاهز! أرسل رابط القناة.")
    else:
        await event.respond("👋 سجل دخولك أولاً.\nأرسل رقمك الآن:")
        user_steps[uid] = "phone"

@bot.on(events.NewMessage)
async def main_handler(event):
    uid = event.sender_id
    text = event.raw_text

    # --- تسجيل الدخول ---
    if user_steps.get(uid) == "phone":
        u_client = TelegramClient(f"user_{uid}", API_ID, API_HASH)
        await u_client.connect()
        try:
            hash_code = await u_client.send_code_request(text)
            user_sessions[uid] = {"client": u_client, "phone": text, "hash": hash_code.phone_code_hash}
            user_steps[uid] = "code"
            await event.respond("📩 أرسل الكود:")
        except Exception as e: await event.respond(f"❌ {e}")
        return

    elif user_steps.get(uid) == "code":
        data = user_sessions[uid]
        try:
            await data["client"].sign_in(data["phone"], text, phone_code_hash=data["hash"])
            user_steps[uid] = "ready"
            await event.respond("✅ تم! أرسل الرابط.")
        except SessionPasswordNeededError:
            user_steps[uid] = "2fa"
            await event.respond("🔐 أرسل كلمة السر:")
        except Exception as e: await event.respond(f"❌ {e}")
        return

    elif user_steps.get(uid) == "2fa":
        data = user_sessions[uid]
        await data["client"].sign_in(password=text)
        user_steps[uid] = "ready"
        await event.respond("✅ تم! أرسل الرابط.")

    # --- محرك السحب ---
    if (text.startswith('https://t.me/') or text.startswith('@')) and uid in user_sessions:
        u_client = user_sessions[uid]["client"]
        await event.respond("🌪️ بدأ السحب الصاروخي..")
        
        async for msg in u_client.iter_messages(text, limit=100):
            if msg.media:
                # تشغيل المهمة فوراً دون انتظار
                asyncio.create_task(hyper_transfer(u_client, bot, msg, uid))
            elif msg.text:
                await bot.send_message(uid, msg.text)
            
            await asyncio.sleep(0.05)

if __name__ == '__main__':
    print("🚀 المحرك النووي يعمل.. تم حل مشكلة NoneType نهائياً.")
    bot.run_until_disconnected()