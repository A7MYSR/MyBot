import json
import os
import logging
from telegram import Update, Bot, InlineKeyboardButton, InlineKeyboardMarkup, error
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    CallbackQueryHandler,
    filters,
)

# === إعدادات البوت الأساسية ===
# (يجب استبدال هذا التوكن بتوكن البوت الفعلي)
TOKEN = "6297684246:AAEl4BEtOI10B4XyilPfNHt-3M2pg9E4fX0"
# (يجب استبدال هذا المعرف بمعرف المشرف الفعلي)
ADMIN_ID = 6054062563

# === إعداد السجلات ===
# يتم استخدام تنسيق HTML في الردود لتحسين المظهر الجمالي
logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    encoding='utf-8'
)

# === ملفات البيانات (للتخزين الدائم) ===
BANNED_USERS_FILE = 'banned_users.json'
MESSAGE_MAP_FILE = 'message_map.json'

# === المتغيرات العالمية ===
banned_users = set()
# رسائل المستخدمين المعاد توجيهها إلى المشرف: {Admin_Message_ID: User_ID}
message_map = {}

# === تحميل وحفظ البيانات ===
def load_json_file(filename, default):
    """تحميل البيانات من ملف JSON أو إعادة القيمة الافتراضية."""
    if os.path.exists(filename):
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError:
            logging.error(f"⚠️ خطأ في قراءة ملف JSON: {filename}. سيتم استخدام القيمة الافتراضية.")
            return default
    return default

def save_json_file(filename, data):
    """حفظ البيانات إلى ملف JSON."""
    with open(filename, 'w', encoding='utf-8') as f:
        # استخدام ensure_ascii=False لحفظ الأحرف العربية بشكل صحيح
        json.dump(data, f, ensure_ascii=False, indent=4)

def load_data():
    """تحميل جميع البيانات عند بدء تشغيل البوت."""
    global banned_users, message_map
    # تحميل المستخدمين المحظورين
    banned_users.update(load_json_file(BANNED_USERS_FILE, []))
    # تحميل خريطة الرسائل
    message_map.update(load_json_file(MESSAGE_MAP_FILE, {}))
    logging.info(f"🔄 تم تحميل {len(banned_users)} محظور و {len(message_map)} رسائل محادثات جارية.")

def save_banned_users():
    """حفظ قائمة المستخدمين المحظورين."""
    save_json_file(BANNED_USERS_FILE, list(banned_users))

def save_message_map():
    """حفظ خريطة الرسائل."""
    save_json_file(MESSAGE_MAP_FILE, message_map)

# === أوامر البوت للمستخدمين ===
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """الترحيب بالمستخدمين مع لوحة مفاتيح مضمنة جذابة."""
    user = update.message.from_user

    # رسالة ترحيبية احترافية
    welcome_text = (
        f"🌟 **أهلاً بك يا {user.first_name}!**\n\n"
        "أنا بوت التواصل الخاص بالقناة. مهمتي هي إيصال رسالتك إلى المشرف بأسرع وقت ممكن.\n\n"
        "✅ **ما يمكنك فعله:**\n"
        "   - إرسال النصوص والصور والفيديوهات.\n"
        "   - إرسال الملفات والمستندات.\n\n"
        "👋 **ابدأ الآن!** اكتب رسالتك مباشرة، وسأقوم بتوجيهها على الفور."
    )

    # لوحة مفاتيح مضمنة
    keyboard = [
        [InlineKeyboardButton("📌 المزيد عنا (/about)", callback_data='about_info')],
        [InlineKeyboardButton("رابط القناة", url="https://t.me/allahyolu")], # يمكنك تغيير الرابط
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        welcome_text,
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

async def handle_callback_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة استجابات لوحات المفاتيح المضمنة."""
    query = update.callback_query
    await query.answer()  # يجب الإجابة على الاستعلام دائمًا

    if query.data == 'about_info':
        about_text = "🤖 هذا البوت مخصص للتواصل السريع والموثوق مع مشرف القناة.\n🚀 **تطوير:** أحمد ياسر (الإصدار الاحترافي)."
        await query.edit_message_text(
            text=about_text,
            reply_markup=query.message.reply_markup,
            parse_mode='Markdown'
        )

async def about(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """عرض معلومات عن البوت."""
    await update.message.reply_text("🤖 هذا البوت مخصص للتواصل مع مشرف القناة.\n🚀 **تطوير:** أحمد ياسر", parse_mode='Markdown')

# === إعادة توجيه الرسائل (دعم الوسائط) ===
async def forward_to_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """يرسل تفاصيل المستخدم ثم يعيد توجيه رسالته إلى المشرف."""
    user_id = update.message.from_user.id
    user_name = update.message.from_user.full_name
    username = update.message.from_user.username

    # التحقق من الحظر
    if user_id in banned_users:
        logging.warning(f"🚫 مستخدم محظور حاول الإرسال: {user_name} ({user_id})")
        # رسالة حظر لطيفة للمستخدم
        return await update.message.reply_text("⛔️ تم تقييد إرسال الرسائل لك من قبل المشرف.")

    # 1. إرسال بطاقة تعريف المستخدم للمشرف (رسالة منفصلة)
    mention = f"<a href='tg://user?id={user_id}'>{user_name}</a>"
    user_details = (
        f"🔔 **رسالة جديدة من مستخدم**\n\n"
        f"👤 **الاسم:** {mention}\n"
        f"🆔 **المعرف (ID):** <code>{user_id}</code>\n"
        f"🔗 **المحادثة:** tg://openmessage?user_id={user_id}\n\n"
        f"📝 **الرد:** قم بالرد على الرسالة التالية مباشرةً."
    )

    # إرسال التفاصيل
    try:
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=user_details,
            parse_mode='HTML'
        )
    except error.TelegramError as e:
        logging.error(f"خطأ في إرسال تفاصيل المستخدم للمشرف: {e}")
        # إذا لم يتمكن من إرسال التفاصيل، لن يرسل الرسالة الأصلية
        await update.message.reply_text("⚠️ عذراً، حدث خطأ داخلي. يرجى المحاولة لاحقاً.")
        return

    # 2. إعادة توجيه رسالة المستخدم الأصلية (سواء كانت نص أو وسائط)
    try:
        sent = await context.bot.forward_message(
            chat_id=ADMIN_ID,
            from_chat_id=user_id,
            message_id=update.message.message_id
        )

        # حفظ تعيين الرسالة المعادة توجيهها بمعرف المستخدم
        message_map[str(sent.message_id)] = user_id
        save_message_map()

        logging.info(f"➡️ تم توجيه رسالة من {user_name} ({user_id}) إلى المشرف (رسالة المشرف ID: {sent.message_id}).")
        await update.message.reply_text("📩 تم استلام رسالتك وإعادة توجيهها بنجاح! سيتم الرد عليك قريباً.")

    except error.TelegramError as e:
        logging.error(f"خطأ في إعادة توجيه الرسالة: {e}")
        await update.message.reply_text("⚠️ عذراً، لم نتمكن من إيصال رسالتك. تأكد من أن البوت لديه صلاحية الوصول.")


# === ردود المشرف (دعم الوسائط) ===
async def reply_from_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """يرسل رد المشرف (نص أو وسائط) إلى المستخدم الأصلي دون إظهار اسم المشرف."""
    # تأكد أن الرسالة من المشرف فقط
    if update.message.from_user.id != ADMIN_ID:
        return

    # التحقق اليدوي من أن الرسالة هي رد على رسالة أخرى
    reply_msg = update.message.reply_to_message

    if reply_msg and str(reply_msg.message_id) in message_map:
        target_id = message_map[str(reply_msg.message_id)]

        # ****** التعديل يبدأ هنا ******
        # لضمان عدم ظهور وسم "Forwarded from (Admin Name)"، سنستخدم copy_message
        try:
            # يمكن للمشرف إرسال النص، الصورة، الفيديو، الخ...
            # سنقوم بنسخ الرسالة بالكامل وإرسالها للمستخدم

            # بادئة الرسالة المطلوبة
            prefix_text = "📩 **محولة من المشرف:**\n\n"

            if update.message.text:
                full_text = prefix_text + update.message.text
                await context.bot.send_message(
                    chat_id=target_id,
                    text=full_text,
                    parse_mode='Markdown' 
                )
            elif update.message.effective_attachment:

                caption_text = prefix_text + (update.message.caption or "")

                await context.bot.copy_message(
                    chat_id=target_id,
                    from_chat_id=ADMIN_ID,
                    message_id=update.message.message_id,
                    caption=caption_text,
                    parse_mode='Markdown'
                )
            else:
                await context.bot.copy_message(
                    chat_id=target_id,
                    from_chat_id=ADMIN_ID,
                    message_id=update.message.message_id
                )

            logging.info(f"↩️ تم إرسال رد المشرف (ID: {update.message.message_id}) إلى المستخدم {target_id} دون توجيه.")


        except error.TelegramError as e:
            logging.error(f"خطأ عند إرسال الرد إلى {target_id}: {e}")
            await update.message.reply_text(
                f"❌ فشل إرسال الرد إلى المستخدم {target_id}. (قد يكون قام بحظر البوت)",
                reply_to_message_id=update.message.message_id
            )
    else:
        pass


async def ban_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """حظر المستخدم الذي تم الرد على رسالته."""
    if update.message.from_user.id != ADMIN_ID:
        return await update.message.reply_text("❌ هذا الأمر للمشرف فقط.")

    user_to_ban = None

    reply = update.message.reply_to_message
    if reply and str(reply.message_id) in message_map:
        user_to_ban = message_map[str(reply.message_id)]

    if user_to_ban == ADMIN_ID:
        return await update.message.reply_text("❌ لا يمكنك حظر نفسك!")

    if user_to_ban:
        if user_to_ban in banned_users:
            return await update.message.reply_text(f"🔎 المستخدم <code>{user_to_ban}</code> محظور بالفعل.", parse_mode='HTML')

        banned_users.add(user_to_ban)
        save_banned_users()

        await update.message.reply_text(f"✅ تم حظر المستخدم <code>{user_to_ban}</code> بنجاح.", parse_mode='HTML')
        try:
            await context.bot.send_message(chat_id=user_to_ban, text="❌ تم حظرك من قبل المشرف.")
        except Exception as e:
            logging.error(f"خطأ عند إرسال رسالة الحظر: {e}")
    else:
        await update.message.reply_text("❗️يرجى الرد على رسالة معاد توجيهها من المستخدم لحظره.")


async def unban_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """إلغاء حظر المستخدم بالرد أو بالـ ID في الحجج."""
    if update.message.from_user.id != ADMIN_ID:
        return await update.message.reply_text("❌ هذا الأمر للمشرف فقط.")

    user_to_unban = None

    if context.args:
        try:
            user_to_unban = int(context.args[0])
        except ValueError:
            await update.message.reply_text("⚠️ يرجى إدخال معرف رقمي صحيح للمستخدم بعد الأمر. مثال: `/unban 123456789`")
            return

    # 2. محاولة الحصول على ID من الرد على رسالة
    elif update.message.reply_to_message and str(update.message.reply_to_message.message_id) in message_map:
        user_to_unban = message_map[str(update.message.reply_to_message.message_id)]

    if user_to_unban is None:
        return await update.message.reply_text("❗️يرجى الرد على رسالة معاد توجيهها أو إدخال معرف المستخدم للحظر.")

    if user_to_unban in banned_users:
        banned_users.remove(user_to_unban)
        save_banned_users()
        await update.message.reply_text(f"✅ تم إلغاء حظر المستخدم <code>{user_to_unban}</code>.", parse_mode='HTML')
        try:
            await context.bot.send_message(chat_id=user_to_unban, text="🔓 تم إلغاء حظرك ويمكنك الآن إرسال الرسائل.")
        except Exception as e:
            logging.error(f"خطأ عند إرسال رسالة فك الحظر: {e}")
    else:
        await update.message.reply_text(f"🔎 المستخدم <code>{user_to_unban}</code> غير محظور ليتم إلغاء حظره.", parse_mode='HTML')


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """عرض إحصائيات سريعة للمشرف."""
    if update.message.from_user.id != ADMIN_ID:
        return

    stats_text = (
        "📊 **إحصائيات البوت الحالية**\n\n"
        f"🚫 عدد المستخدمين المحظورين: **{len(banned_users)}** مستخدم.\n"
        f"💬 عدد المحادثات النشطة (الرسائل الموجهة): **{len(message_map)}** رسالة.\n"
        "\n_تُحفظ هذه البيانات محلياً_."
    )
    await update.message.reply_text(stats_text, parse_mode='Markdown')

def main():
    """الدالة الرئيسية لتشغيل البوت."""

    load_data()

    application = ApplicationBuilder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("about", about))
    application.add_handler(CallbackQueryHandler(handle_callback_query))
    application.add_handler(CommandHandler("ban", ban_user))
    application.add_handler(CommandHandler("unban", unban_user))
    application.add_handler(CommandHandler("stats", stats))

    application.add_handler(
        MessageHandler(
            filters.ALL & filters.ChatType.PRIVATE & ~filters.User(ADMIN_ID),
            forward_to_admin
        )
    )

  
    application.add_handler(
        MessageHandler(
            filters.ALL & filters.Chat(ADMIN_ID) & ~filters.COMMAND,
            reply_from_admin
        )
    )

    # 4. تشغيل البوت
    logging.info("✅ البوت يعمل الآن باستخدام polling...")
    application.run_polling(poll_interval=1.0)

if __name__ == '__main__':
    main()
