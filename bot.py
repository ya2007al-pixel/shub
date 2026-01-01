import asyncio
import os
from telethon import TelegramClient, events
from telethon.errors import SessionPasswordNeededError, PhoneCodeExpiredError, PhoneCodeInvalidError
from flask import Flask
from threading import Thread

# ==================== 🌐 نظام البقاء حياً (Render) ====================
app = Flask('')

@app.route('/')
def home():
    return "Bot is running!"

def run():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.start()

# ==================== 🔑 إعداداتك 🔑 ====================
API_ID = 33296024
API_HASH = "2ca6c382c66fa301a67997270836e933"
BOT_TOKEN = "8498812432:AAGh7AOmkr7zZs-yS8BoqDI7GeZx4DqGOL4"

# ==================== 🤖 إعداد البوت 🤖 ====================
bot = TelegramClient('bot_session', API_ID, API_HASH).start(bot_token=BOT_TOKEN)

# مخزن الجلسات (لحفظ الكليانت والهاش أثناء التسجيل)
user_data = {}

async def hyper_transfer(u_client, bot_client, message, chat_id):
    """محرك النقل المستقر (تحميل ثم رفع فوري)"""
    try:
        if not message or not message.media:
            return

        # فحص إذا كانت ميديا حقيقية وليست رابط ويب
        if hasattr(message.media, 'webpage'):
            return

        path = await u_client.download_media(message)
        if path:
            await bot_client.send_file(
                chat_id,
                path,
                caption=message.text or "",
                supports_streaming=True
            )
            if os.path.exists(path):
                os.remove(path)
    except Exception as e:
        print(f"⚠️ خطأ في نقل الرسالة {message.id}: {e}")

@bot.on(events.NewMessage(pattern='/start'))
async def start(event):
    uid = event.sender_id
    user_data[uid] = {'step': 'idle'}
    await event.respond("👋 أهلاً بك في بوت السحب التوربيني!\n\nأرسل رقم هاتفك الآن مع مفتاح الدولة (مثال: +9627XXXXXXXX):")
    user_data[uid]['step'] = 'phone'

@bot.on(events.NewMessage)
async def handler(event):
    uid = event.sender_id
    text = event.raw_text
    
    if uid not in user_data:
        return

    # --- الخطوة 1: استلام الرقم وإرسال الكود ---
    if user_data[uid]['step'] == 'phone' and text.startswith('+'):
        # إنشاء الكليانت وحفظه في الذاكرة (لضمان عدم تغير الجلسة)
        u_client = TelegramClient(f"session_{uid}", API_ID, API_HASH)
        await u_client.connect()
        try:
            sent_code = await u_client.send_code_request(text)
            user_data[uid].update({
                'client': u_client,
                'phone': text,
                'hash': sent_code.phone_code_hash,
                'step': 'code'
            })
            await event.respond("📩 وصلك كود من تليجرام، أرسله الآن:")
        except Exception as e:
            await event.respond(f"❌ خطأ في إرسال الكود: {e}")

    # --- الخطوة 2: استلام الكود وتسجيل الدخول ---
    elif user_data[uid]['step'] == 'code':
        u_client = user_data[uid]['client']
        phone = user_data[uid]['phone']
        phone_hash = user_data[uid]['hash']
        
        try:
            # تنظيف الكود من أي مسافات
            clean_code = text.replace(" ", "")
            await u_client.sign_in(phone, clean_code, phone_code_hash=phone_hash)
            user_data[uid]['step'] = 'ready'
            await event.respond("✅ تم تسجيل الدخول بنجاح!\nالآن أرسل رابط القناة المقيدة لبدء السحب.")
        except SessionPasswordNeededError:
            user_data[uid]['step'] = '2fa'
            await event.respond("🔐 الحساب محمي بكلمة سر (التحقق بخطوتين)، أرسلها الآن:")
        except PhoneCodeExpiredError:
            await event.respond("❌ الكود انتهت صلاحيته. أرسل /start وابدأ من جديد.")
        except PhoneCodeInvalidError:
            await event.respond("❌ الكود خاطئ. تأكد من الكود وأرسله مرة أخرى:")
        except Exception as e:
            await event.respond(f"❌ حدث خطأ: {e}")

    # --- الخطوة 3: التحقق بخطوتين (إن وجد) ---
    elif user_data[uid]['step'] == '2fa':
        u_client = user_data[uid]['client']
        try:
            await u_client.sign_in(password=text)
            user_data[uid]['step'] = 'ready'
            await event.respond("✅ تم التحقق بنجاح! أرسل رابط القناة الآن.")
        except Exception as e:
            await event.respond(f"❌ كلمة السر خاطئة. حاول مرة أخرى:")

    # --- الخطوة 4: السحب ---
    elif (text.startswith('https://t.me/') or text.startswith('@')) and user_data[uid]['step'] == 'ready':
        u_client = user_data[uid]['client']
        await event.respond("🌪️ جاري بدء السحب الصاروخي... انتظر الفيديوهات.")
        
        # جلب آخر 50 رسالة (يمكنك تعديل الرقم)
        async for msg in u_client.iter_messages(text, limit=50):
            if msg.media:
                asyncio.create_task(hyper_transfer(u_client, bot, msg, uid))
            elif msg.text:
                await bot.send_message(uid, msg.text)
            await asyncio.sleep(0.1)

if __name__ == '__main__':
    keep_alive() # تشغيل سيرفر الويب لمنع Render من إغلاق البوت
    print("🚀 البوت يعمل الآن بكامل طاقته...")
    bot.run_until_disconnected()
