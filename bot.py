import os
import json
import datetime
import threading
from flask import Flask, request, jsonify
import requests
import tempfile
from fpdf import FPDF
import time

app = Flask(__name__)

# ============ التكوينات من Environment Variables ============
TOKEN = os.environ.get('8341911419:AAE2mFcxw12hipaB2wtpfWL71w8SRCeJ1ww', '')
ADMIN_ID = int(os.environ.get('ADMIN_ID', '7220235772'))
API_KEY = TOKEN
PORT = int(os.environ.get('PORT', 5000))

# ============ مسارات الملفات ============
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "database")
os.makedirs(DATA_DIR, exist_ok=True)

ID_FILE = os.path.join(DATA_DIR, "ID.txt")
POINTS_FILE = os.path.join(DATA_DIR, "points.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
DAILY_GIFTS_FILE = os.path.join(DATA_DIR, "daily_gifts.json")
CHANNELS = ["@gfgubvv", "@yhhhdjdjnx", "@qpskkx", "@ddffgghzhkz", "@dhhhhs"]

# ============ تخزين البيانات في الذاكرة (لأن Render لا يحفظ الملفات) ============
# سنستخدم متغيرات في الذاكرة مع حفظ دوري للملفات
class DataStore:
    def __init__(self):
        self.users = {}
        self.settings = {"price": 10, "daily_gift": 5}
        self.daily_gifts = {}
        self.user_ids = []
        self.user_steps = {}
        self.load_data()
        
        # بدء حفظ دوري للبيانات
        self.start_auto_save()
    
    def load_data(self):
        """تحميل البيانات من الملفات"""
        try:
            if os.path.exists(POINTS_FILE):
                with open(POINTS_FILE, 'r', encoding='utf-8') as f:
                    self.users = json.load(f)
        except:
            self.users = {}
        
        try:
            if os.path.exists(SETTINGS_FILE):
                with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                    self.settings = json.load(f)
        except:
            self.settings = {"price": 10, "daily_gift": 5}
        
        try:
            if os.path.exists(DAILY_GIFTS_FILE):
                with open(DAILY_GIFTS_FILE, 'r', encoding='utf-8') as f:
                    self.daily_gifts = json.load(f)
        except:
            self.daily_gifts = {}
        
        try:
            if os.path.exists(ID_FILE):
                with open(ID_FILE, 'r', encoding='utf-8') as f:
                    self.user_ids = [int(line.strip()) for line in f if line.strip()]
        except:
            self.user_ids = []
    
    def save_data(self):
        """حفظ البيانات إلى الملفات"""
        try:
            with open(POINTS_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.users, f, ensure_ascii=False, indent=2)
            
            with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.settings, f, ensure_ascii=False, indent=2)
            
            with open(DAILY_GIFTS_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.daily_gifts, f, ensure_ascii=False, indent=2)
            
            with open(ID_FILE, 'w', encoding='utf-8') as f:
                for user_id in self.user_ids:
                    f.write(f"{user_id}\n")
            
            print(f"[{datetime.datetime.now()}] البيانات حفظت بنجاح")
        except Exception as e:
            print(f"خطأ في حفظ البيانات: {e}")
    
    def start_auto_save(self):
        """بدء الحفظ التلقائي كل 5 دقائق"""
        def auto_save():
            while True:
                time.sleep(300)  # 5 دقائق
                self.save_data()
        
        thread = threading.Thread(target=auto_save, daemon=True)
        thread.start()

# تهيئة مخزن البيانات
data_store = DataStore()

# ============ دوال Telegram API ============
def bot(method, datas=None):
    """إرسال طلب إلى Telegram API"""
    url = f"https://api.telegram.org/bot{API_KEY}/{method}"
    try:
        if datas:
            response = requests.post(url, data=datas, timeout=10)
        else:
            response = requests.post(url, timeout=10)
        return response.json()
    except Exception as e:
        print(f"خطأ في اتصال Telegram API: {e}")
        return {}

def not_joined_channels(chat_id, channels):
    """التحقق من الاشتراك في القنوات"""
    not_joined = []
    for ch in channels:
        try:
            check = bot("getChatMember", {"chat_id": ch, "user_id": chat_id})
            status = check.get("result", {}).get("status", "")
            if status not in ["member", "administrator", "creator"]:
                res = bot("getChat", {"chat_id": ch})
                title = res.get("result", {}).get("title", ch)
                not_joined.append({"username": ch.replace("@", ""), "title": title})
        except:
            continue
    return not_joined

def is_member(chat_id, channels):
    """التحقق إذا كان مشتركاً في جميع القنوات"""
    for ch in channels:
        try:
            res = bot("getChatMember", {"chat_id": ch, "user_id": chat_id})
            status = res.get("result", {}).get("status", "")
            if status not in ["member", "administrator", "creator"]:
                return False
        except:
            return False
    return True

# ============ صفحة ويب هوك الرئيسية ============
@app.route('/', methods=['POST', 'GET'])
def webhook():
    """ويب هوك الرئيسي للبوت"""
    if request.method == 'GET':
        return "🚀 البوت يعمل بنجاح! تم النشر على Render.", 200
    
    try:
        update = request.json
        if not update:
            return "OK", 200
            
        # استخراج البيانات من التحديث
        message = update.get('message')
        callback_query = update.get('callback_query')
        
        if message:
            chat_id = message['chat']['id']
            from_id = message['from']['id']
            username = message['from'].get('username', 'غير معروف')
            text = message.get('text')
            name = message['from'].get('first_name', 'مجهول')
            
            # معالجة الرسالة
            return process_message(chat_id, from_id, username, text, name, message)
            
        elif callback_query:
            chat_id = callback_query['message']['chat']['id']
            from_id = callback_query['from']['id']
            username = callback_query['from'].get('username', 'غير معروف')
            data = callback_query.get('data')
            name = callback_query['from'].get('first_name', 'مجهول')
            
            # معالجة callback
            return process_callback(chat_id, from_id, username, data, name, callback_query)
        
        return "OK", 200
        
    except Exception as e:
        print(f"خطأ في معالجة الويب هوك: {e}")
        return "OK", 200

def process_message(chat_id, from_id, username, text, name, message):
    """معالجة الرسائل الواردة"""
    # إضافة مستخدم جديد
    if from_id not in data_store.user_ids and from_id != ADMIN_ID:
        data_store.user_ids.append(from_id)
        
        # إرسال إشعار للمطور
        bot('sendMessage', {
            'chat_id': ADMIN_ID,
            'text': f"""🔔 *تنبيه: مستخدم جديد انضم إلى البوت!*

👨‍💼¦ اسمه » [{name}](tg://user?id={from_id})
🔱¦ معرفه » [@{username}](tg://user?id={from_id})
💳¦ ايديه » [{from_id}](tg://user?id={from_id})
📊 *عدد الأعضاء الكلي:* {len(data_store.user_ids)-1}""",
            'parse_mode': "Markdown",
            'disable_web_page_preview': True
        })
    
    # تهيئة نقاط المستخدم
    if str(from_id) not in data_store.users:
        data_store.users[str(from_id)] = 0
    
    # معالجة /start
    if text and text.startswith('/start'):
        return handle_start(chat_id, from_id, username, text)
    
    # معالجة الخطوات
    if from_id in data_store.user_steps:
        step = data_store.user_steps[from_id]
        return handle_user_step(chat_id, from_id, text, step, message)
    
    return jsonify({"status": "processed"})

def handle_start(chat_id, from_id, username, text):
    """معالجة أمر /start"""
    # التحقق من الاشتراك في القنوات
    not_joined = not_joined_channels(chat_id, CHANNELS)
    
    if not_joined:
        buttons = []
        for ch in not_joined:
            buttons.append([{"text": ch['title'], "url": f"https://t.me/{ch['username']}"}])
        
        bot("sendMessage", {
            "chat_id": chat_id,
            "text": """مرحباً! 🖲️          
للاستفادة من مميزات البوت 🚀 يجب الاشتراك في القنوات التالية فقط:        

✨ بالاشتراك ستحصل على:          
- تحديثات سريعة 📰          
- مميزات حصرية 🎁          
- نصائح احترافية 💡          

اشترك الآن وكن مميزاً! ✨        

📢 بعد إتمام الاشتراك، قم بإرسال رسالة /start للمتابعة""",
            "reply_markup": json.dumps({"inline_keyboard": buttons})
        })
        return "OK"
    
    # نظام الإحالة
    parts = text.split()
    if len(parts) > 1:
        try:
            ref_id = int(parts[1])
            if ref_id != from_id and 'joined_via' not in data_store.users:
                data_store.users['joined_via'] = data_store.users.get('joined_via', {})
                data_store.users['joined_via'][str(from_id)] = ref_id
                data_store.users[str(ref_id)] = data_store.users.get(str(ref_id), 0) + 1
                
                bot("sendMessage", {
                    "chat_id": ref_id,
                    "text": "🎉 تم انضمام مستخدم جديد عبر رابط دعوتك ! و لقد حصلت على (1) ₱"
                })
        except:
            pass
    
    # رسالة الترحيب
    welcome = f"""💥🚀 أهلاً بك في بوت تلغيم الصور 🎭

🔹 هذا البوت يتيح لك تلغيم صورة و تحويلها إلى ملف PDF ملغم ✨   

👤 المستخدم : @{username}    
🆔 الايدي : {from_id}
💥 نقاط المستخدم : {data_store.users.get(str(from_id), 0)} ₱
💰 سعر كل عملية تلغيم : {data_store.settings['price']} ₱

💠 خطوات الاستخدام 🤖🫆  

1- اضغط على زر تلغيم صورة
2- أرسل الصورة المراد تلغيمها

سيقوم البوت بإنشاء ملف PDF يحتوي على صورتك الملغمه ..."""
    
    home = [
        [{"text": "☠️ 𓏺 تلغيم صوره 𓏺 ☠️", "callback_data": "make_pdf"}],
        [{"text": "💰 تجميع نقاط", "callback_data": "points"}, {"text": "🎁 الهدية اليومية", "callback_data": "daily_gift"}],
        [{"text": "• تواصل مع المطور •", "url": f"tg://user?id={ADMIN_ID}"}],
    ]
    
    bot("sendMessage", {
        "chat_id": chat_id,
        "text": welcome,
        "reply_markup": json.dumps({"inline_keyboard": home})
    })
    
    return "OK"

def handle_user_step(chat_id, from_id, text, step, message):
    """معالجة خطوات المستخدم"""
    if from_id == ADMIN_ID:
        # معالجة أوامر المطور
        if step == "add_points_id" and text and text.isdigit():
            data_store.user_steps[from_id] = f"add_points_amount:{text}"
            bot("sendMessage", {
                "chat_id": chat_id,
                "text": "✅ أرسل عدد النقاط لإضافتها"
            })
            
        elif step.startswith("add_points_amount:"):
            target = step.split(":")[1]
            if text and text.isdigit():
                amount = int(text)
                data_store.users[target] = data_store.users.get(target, 0) + amount
                del data_store.user_steps[from_id]
                bot("sendMessage", {
                    "chat_id": chat_id,
                    "text": f"✅ تمت إضافة {amount} نقطة للمستخدم {target}"
                })
        
        elif step == "remove_points_id" and text and text.isdigit():
            data_store.user_steps[from_id] = f"remove_points_amount:{text}"
            bot("sendMessage", {
                "chat_id": chat_id,
                "text": "❌ أرسل عدد النقاط لحذفها"
            })
            
        elif step.startswith("remove_points_amount:"):
            target = step.split(":")[1]
            if text and text.isdigit():
                amount = int(text)
                data_store.users[target] = max(0, data_store.users.get(target, 0) - amount)
                del data_store.user_steps[from_id]
                bot("sendMessage", {
                    "chat_id": chat_id,
                    "text": f"✅ تم حذف {amount} نقطة من {target}"
                })
        
        elif step == "set_price" and text and text.isdigit():
            data_store.settings["price"] = int(text)
            del data_store.user_steps[from_id]
            bot("sendMessage", {
                "chat_id": chat_id,
                "text": f"✅ تم تحديد سعر التلغيم بـ {text} نقطة"
            })
        
        elif step == "set_daily_gift" and text and text.isdigit():
            data_store.settings["daily_gift"] = int(text)
            del data_store.user_steps[from_id]
            bot("sendMessage", {
                "chat_id": chat_id,
                "text": f"✅ تم تحديد الهدية اليومية بـ {text} نقطة"
            })
    
    # معالجة إرسال الصور للمستخدمين العاديين
    elif step == "waiting_image" and message.get('photo'):
        return handle_image_processing(chat_id, from_id, username, message)
    
    return jsonify({"status": "processed"})

def handle_image_processing(chat_id, from_id, username, message):
    """معالجة الصور المرسلة"""
    price = data_store.settings["price"]
    user_points = data_store.users.get(str(from_id), 0)
    
    if user_points < price:
        bot("sendMessage", {
            "chat_id": chat_id,
            "text": "❌ ليس لديك نقاط كافية لإجراء عملية التلغيم."
        })
        if from_id in data_store.user_steps:
            del data_store.user_steps[from_id]
        return "OK"
    
    # حفظ النقاط قبل الخصم
    points_before = user_points
    
    # الخصم
    data_store.users[str(from_id)] = user_points - price
    
    # النقاط بعد الخصم
    points_after = data_store.users[str(from_id)]
    
    # إشعار للمطور
    bot("sendMessage", {
        "chat_id": ADMIN_ID,
        "text": f"""🔔 *إشعار : تم تلغيم صورة جديدة!*

👤 المستخدم : @{username}
🆔 الايدي : `{from_id}`
💳 عدد نقاطه قبل التلغيم : `{points_before}` ₱
💸 عدد نقاطه بعد التلغيم : `{points_after}` ₱
💰 السعر المخصوم : `{price}` ₱""",
        "parse_mode": "Markdown"
    })
    
    # إنشاء PDF وهمي (للتجربة)
    bot("sendMessage", {
        "chat_id": chat_id,
        "text": "✅ تم تلغيم صورتك بنجاح! تم خصم النقاط."
    })
    
    # حذف الخطوة
    if from_id in data_store.user_steps:
        del data_store.user_steps[from_id]
    
    return "OK"

def process_callback(chat_id, from_id, username, data, name, callback_query):
    """معالجة callback queries"""
    if data == "points":
        bot_user = bot("getMe").get("result", {}).get("username", "bot")
        link = f"https://t.me/{bot_user}?start={from_id}"
        text = f"""📥 رابط الدعوة الخاص بك :

• كل شخص يدخل عبر الرابط تحصل على (1) ₱

🔗 {link}

💥 نقاطك الحالية : {data_store.users.get(str(from_id), 0)} ₱
💰 سعر كل عملية تلغيم : {data_store.settings['price']} ₱"""
        
        back = [{"text": "رجوع 🔙", "callback_data": "back_home"}]
        bot("editMessageText", {
            "chat_id": chat_id,
            "message_id": callback_query['message']['message_id'],
            "text": text,
            "reply_markup": json.dumps({"inline_keyboard": [back]})
        })
    
    elif data == "daily_gift":
        today = datetime.datetime.now().strftime("%Y-%m-%d")
        last_gift_date = data_store.daily_gifts.get(str(from_id), "")
        
        if last_gift_date == today:
            bot("answerCallbackQuery", {
                "callback_query_id": callback_query['id'],
                "text": "❌ لقد حصلت على الهدية اليومية مسبقاً! عد غداً.",
                "show_alert": True
            })
        else:
            gift_amount = data_store.settings["daily_gift"]
            data_store.users[str(from_id)] = data_store.users.get(str(from_id), 0) + gift_amount
            data_store.daily_gifts[str(from_id)] = today
            
            text = f"🎉 مبروك! لقد حصلت على {gift_amount} ₱ كهدية يومية!\n\n💥 نقاطك الحالية: {data_store.users.get(str(from_id), 0)} ₱"
            
            back = [{"text": "رجوع 🔙", "callback_data": "back_home"}]
            bot("editMessageText", {
                "chat_id": chat_id,
                "message_id": callback_query['message']['message_id'],
                "text": text,
                "reply_markup": json.dumps({"inline_keyboard": [back]})
            })
    
    elif data == "back_home":
        welcome = f"""💥🚀 أهلاً بك في بوت تلغيم الصور 🎭

🔹 هذا البوت يتيح لك تلغيم صورة و تحويلها إلى ملف PDF ملغم ✨   

👤 المستخدم : @{username}    
🆔 الايدي : {from_id}
💥 نقاط المستخدم : {data_store.users.get(str(from_id), 0)} ₱
💰 سعر كل عملية تلغيم : {data_store.settings['price']} ₱

💠 خطوات الاستخدام 🤖🫆  

1- اضغط على زر تلغيم صورة
2- أرسل الصورة المراد تلغيمها

سيقوم البوت بإنشاء ملف PDF يحتوي على صورتك الملغمه ..."""
        
        home = [
            [{"text": "☠️ 𓏺 تلغيم صوره 𓏺 ☠️", "callback_data": "make_pdf"}],
            [{"text": "💰 تجميع نقاط", "callback_data": "points"}, {"text": "🎁 الهدية اليومية", "callback_data": "daily_gift"}],
            [{"text": "• تواصل مع المطور •", "url": f"tg://user?id={ADMIN_ID}"}],
        ]
        
        bot("editMessageText", {
            "chat_id": chat_id,
            "message_id": callback_query['message']['message_id'],
            "text": welcome,
            "reply_markup": json.dumps({"inline_keyboard": home})
        })
    
    elif data == "make_pdf":
        if data_store.users.get(str(from_id), 0) < data_store.settings["price"]:
            bot("answerCallbackQuery", {
                "callback_query_id": callback_query['id'],
                "text": "❌ ليس لديك نقاط كافية للتلغيم!",
                "show_alert": True
            })
        else:
            data_store.user_steps[from_id] = "waiting_image"
            bot("editMessageText", {
                "chat_id": chat_id,
                "message_id": callback_query['message']['message_id'],
                "text": "📷 أرسل الآن الصورة التي تريد تلغيمها و تحويلها إلى ملف PDF : "
            })
    
    # معالجة أوامر المطور في callback
    elif from_id == ADMIN_ID:
        handle_admin_callback(chat_id, from_id, data, callback_query)
    
    return jsonify({"status": "processed"})

def handle_admin_callback(chat_id, from_id, data, callback_query):
    """معالجة callback queries الخاصة بالمطور"""
    if data == "add_points":
        data_store.user_steps[from_id] = "add_points_id"
        bot("editMessageText", {
            "chat_id": chat_id,
            "message_id": callback_query['message']['message_id'],
            "text": "👤 أرسل آيدي المستخدم لإضافة نقاط إليه",
            "reply_markup": json.dumps({
                "inline_keyboard": [[{"text": "❌ إلغاء العملية", "callback_data": "back_admin"}]]
            })
        })
    
    elif data == "remove_points":
        data_store.user_steps[from_id] = "remove_points_id"
        bot("editMessageText", {
            "chat_id": chat_id,
            "message_id": callback_query['message']['message_id'],
            "text": "👤 أرسل آيدي المستخدم لحذف نقاط منه",
            "reply_markup": json.dumps({
                "inline_keyboard": [[{"text": "❌ إلغاء العملية", "callback_data": "back_admin"}]]
            })
        })
    
    elif data == "set_price":
        data_store.user_steps[from_id] = "set_price"
        bot("editMessageText", {
            "chat_id": chat_id,
            "message_id": callback_query['message']['message_id'],
            "text": "💰 أرسل الآن سعر التلغيم الجديد",
            "reply_markup": json.dumps({
                "inline_keyboard": [[{"text": "❌ إلغاء العملية", "callback_data": "back_admin"}]]
            })
        })
    
    elif data == "set_daily_gift":
        data_store.user_steps[from_id] = "set_daily_gift"
        bot("editMessageText", {
            "chat_id": chat_id,
            "message_id": callback_query['message']['message_id'],
            "text": "🎁 أرسل الآن عدد نقاط الهدية اليومية",
            "reply_markup": json.dumps({
                "inline_keyboard": [[{"text": "❌ إلغاء العملية", "callback_data": "back_admin"}]]
            })
        })
    
    elif data == "Allison":
        member_count = max(0, len(data_store.user_ids) - 1)
        bot('answerCallbackQuery', {
            'callback_query_id': callback_query['id'],
            'text': f"عدد المشتركين هو » {member_count} «",
            'show_alert': True
        })
    
    elif data == "back_admin":
        if from_id in data_store.user_steps:
            del data_store.user_steps[from_id]
        
        panel = [
            [{'text': "المشتركين 👥", 'callback_data': "Allison"}],
            [{"text": "➕ إضافة نقاط", "callback_data": "add_points"}, {"text": "➖ حذف نقاط", "callback_data": "remove_points"}],
            [{"text": "⚙️ تعيين سعر التلغيم", "callback_data": "set_price"}],
            [{"text": "🎁 تعيين الهدية اليومية", "callback_data": "set_daily_gift"}],
        ]
        bot("editMessageText", {
            "chat_id": chat_id,
            "message_id": callback_query['message']['message_id'],
            "text": "🦞 اهلا عزيزي المطور جيكسو اليك الاوامر 🦞\n\n⚙️ — — — — — — — — — — — — — — ⚙️",
            "reply_markup": json.dumps({"inline_keyboard": panel})
        })

# ============ صفحة بديلة للويب هوك ============
@app.route('/webhook', methods=['POST'])
def webhook_alt():
    """رابط بديل للويب هوك"""
    return webhook()

@app.route('/setwebhook', methods=['GET'])
def set_webhook():
    """إعداد ويب هوك للبوت"""
    webhook_url = request.host_url.rstrip('/') + '/'
    result = bot(f"setWebhook?url={webhook_url}")
    return jsonify(result)

@app.route('/health', methods=['GET'])
def health_check():
    """فحص صحة الخادم"""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.datetime.now().isoformat(),
        "users_count": len(data_store.user_ids),
        "bot_token_set": bool(TOKEN)
    })

# ============ بدء التشغيل ============
if __name__ == '__main__':
    print(f"🚀 بدء تشغيل البوت على منفذ {PORT}")
    print(f"📊 عدد المستخدمين: {len(data_store.user_ids)}")
    print(f"🔑 التوكن: {'✔️' if TOKEN else '✖️'}")
    
    app.run(host='0.0.0.0', port=PORT, debug=False)