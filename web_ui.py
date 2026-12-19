import os, json, time, urllib.parse, urllib.request, subprocess
from flask import Flask, request, redirect, url_for, send_from_directory, render_template_string

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE_DIR, "outputs")
UP_DIR = os.path.join(BASE_DIR, "uploads")
USERS_FILE = os.path.join(BASE_DIR, "users.json")
PAY_LOG = os.path.join(BASE_DIR, "payments_log.json")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(UP_DIR, exist_ok=True)

app = Flask(__name__)

AUDIO_OPTIONS = [
    ("calm", "هادئة"),
    ("energetic", "حماسية"),
    ("dramatic", "درامية"),
    ("none", "بدون صوت"),
]

def load_users():
    if not os.path.exists(USERS_FILE):
        return {"active": "adoumy214@gmail.com", "accounts": {"adoumy214@gmail.com": {"points": 100}}}
    with open(USERS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_users(data):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def generate_free_media(prompt, mode="image", aspect_ratio="9:16", count=1, duration=5, audio="calm"):
    prompt = (prompt or "cinematic scene").strip()
    w, h = (1080, 1920) if aspect_ratio == "9:16" else ((1920, 1080) if aspect_ratio == "16:9" else (1080, 1080))
    created = []
    for i in range(max(1, min(int(count or 1), 10))):
        seed = int(time.time()) + i
        q = urllib.parse.quote(f"{prompt}, high detail")
        url = f"https://image.pollinations.ai/prompt/{q}?width={w}&height={h}&seed={seed}&nologo=true"
        fname = f"ai_{seed}_{i+1}.jpg"
        fpath = os.path.join(OUT_DIR, fname)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=35) as resp:
                data = resp.read()
            if len(data) > 1000:
                with open(fpath, "wb") as out:
                    out.write(data)
                created.append(fname)
        except Exception:
            pass
    if mode == "video" and created:
        vid_name = f"video_{int(time.time())}.mp4"
        vid_path = os.path.join(OUT_DIR, vid_name)
        first_img = os.path.join(OUT_DIR, created[0])
        dur_val = max(1, int(duration or 5))
        cmd = [
            "ffmpeg", "-y", "-loop", "1", "-i", first_img,
            "-t", str(dur_val),
            "-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,format=yuv420p",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", vid_path
        ]
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return [vid_name]
        except Exception:
            return created
    return created

HTML = """<!doctype html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>AI Studio</title>
  <style>
    body{margin:0;background:#0b132b;color:#f1f5f9;font-family:system-ui,sans-serif;padding:16px 16px 96px}
    .top{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px}
    .pill{background:#1c2541;padding:8px 14px;border-radius:999px;font-weight:700}
    .card{background:#141d38;border:1px solid #28355c;border-radius:16px;padding:16px;margin-bottom:14px}
    label{display:block;margin:10px 0 6px;color:#cbd5e1;font-size:14px}
    select,input,textarea{width:100%;box-sizing:border-box;background:#0d152a;color:#fff;border:1px solid #334155;border-radius:10px;padding:11px;font-size:15px}
    button{width:100%;margin-top:14px;background:#3b82f6;color:#fff;border:0;border-radius:12px;padding:13px;font-size:16px;font-weight:700}
    .msg{background:#0f3d2e;border:1px solid #10b981;padding:10px 14px;border-radius:12px;margin-bottom:12px}
    .hidden{display:none !important}
    .nav{position:fixed;bottom:0;left:0;right:0;background:#0f172a;border-top:1px solid #1e293b;display:flex;justify-content:space-around;padding:8px 4px;z-index:999}
    .nav a{color:#cbd5e1;text-decoration:none;font-size:12px;padding:6px 8px;border-radius:10px;text-align:center}
    .nav a.active{background:#2563eb;color:#fff;font-weight:700}
  </style>
</head>
<body>
  <div class="top">
    <div class="pill">{{ points }} نقطة</div>
    <strong>AI Studio</strong>
  </div>

  {% if msg %}<div class="msg">{{ msg }}</div>{% endif %}

  {% if tab == 'create' %}
  <div class="card">
    <h2>صنع صور وفيديوهات</h2>
    <form method="post" action="/create">
      <label for="mode">النوع</label>
      <select id="mode" name="mode" onchange="toggleFields()">
        <option value="image" {% if mode=='image' %}selected{% endif %}>صورة عادية</option>
        <option value="scenes" {% if mode=='scenes' %}selected{% endif %}>صور بمشاهد</option>
        <option value="video" {% if mode=='video' %}selected{% endif %}>فيديو</option>
      </select>
      <label for="aspect_ratio">القالب / الأبعاد</label>
      <select id="aspect_ratio" name="aspect_ratio">
        <option value="9:16">9:16 (ريلز / عمودي)</option>
        <option value="16:9">16:9 (أفقي)</option>
        <option value="1:1">1:1 (مربع)</option>
      </select>
      <label for="count">العدد (1 إلى 10)</label>
      <input id="count" name="count" type="number" min="1" max="10" value="1">
      <div id="video_fields" class="hidden">
        <label for="duration">المدة (ثواني)</label>
        <input id="duration" name="duration" type="number" min="1" value="5">
        <label for="audio">الصوت</label>
        <select id="audio" name="audio">
          {% for val, label in audio_options %}
            <option value="{{ val }}">{{ label }}</option>
          {% endfor %}
        </select>
      </div>
      <label for="prompt">الوصف</label>
      <textarea id="prompt" name="prompt" rows="3" placeholder="اكتب وصف الصورة أو الفيديو..."></textarea>
      <button type="submit">إنشاء</button>
    </form>
  </div>
  {% elif tab == 'edit' %}
  <div class="card">
    <h2>تعديل (Edit)</h2>
    <form method="post" action="/edit_media" enctype="multipart/form-data">
      <label for="media_file">اختر صورة أو فيديو</label>
      <input id="media_file" name="media_file" type="file" accept="image/*,video/*" required>
      <label for="edit_action">نوع التعديل</label>
      <select id="edit_action" name="edit_action">
        <option value="enhance">تحسين الجودة والألوان</option>
        <option value="speed_1_5">تسريع الفيديو (1.5x)</option>
        <option value="speed_2">تسريع الفيديو (2x)</option>
        <option value="slow_0_5">إبطاء الفيديو (0.5x)</option>
        <option value="reverse">عكس اتجاه الفيديو</option>
        <option value="rotate_90">تدوير 90 درجة</option>
        <option value="crop_9_16">قص عمودي 9:16</option>
        <option value="trim_video">قص أول 10 ثوانٍ (فيديو)</option>
      </select>
      <button type="submit">تطبيق التعديل</button>
    </form>
    {% if edited_file %}
    <div style="margin-top:14px;text-align:center;">
      {% if edited_file.lower().endswith(('.mp4', '.mov', '.mkv', '.webm')) %}
        <video src="/outputs/{{ edited_file }}" controls style="max-width:100%;border-radius:12px;max-height:400px;"></video>
      {% else %}
        <img src="/outputs/{{ edited_file }}" alt="edited" style="max-width:100%;border-radius:12px;max-height:400px;">
      {% endif %}
      <div style="margin-top:10px;">
        <a href="/outputs/{{ edited_file }}" download style="display:inline-block;background:#2563eb;color:#fff;text-decoration:none;padding:10px 18px;border-radius:10px;font-weight:700;">تحميل الملف</a>
      </div>
    </div>
    {% endif %}
  </div>
  {% elif tab == 'ai' %}
  <div class="card">
    <h2>مساعد AI</h2>
    <form method="post" action="/ai_prompt">
      <label for="idea">فكرة المشروع أو المشهد</label>
      <textarea id="idea" name="idea" rows="3" placeholder="اكتب فكرتك لتحويلها إلى وصف احترافي..."></textarea>
      <button type="submit">توليد وصف</button>
    </form>
    {% if ai_reply %}<div class="msg" style="margin-top:12px">{{ ai_reply }}</div>{% endif %}
  </div>
  {% elif tab == 'charge' %}
  <div class="card">
    <h2>شحن النقاط</h2>
    <p>الرصيد الحالي: <strong>{{ points }}</strong> نقطة</p>
    <form method="post" action="/charge_demo">
      <label for="pack">اختر الباقة</label>
      <select id="pack" name="pack">
        <option value="50">50 نقطة — بانتظار تأكيد الدفع</option>
        <option value="100">100 نقطة — بانتظار تأكيد الدفع</option>
        <option value="300">300 نقطة — بانتظار تأكيد الدفع</option>
      </select>
      <label for="pay_method">وسيلة الدفع</label>
      <select id="pay_method" name="pay_method">
        <option value="paymob">Paymob</option>
        <option value="stripe">Stripe</option>
      </select>
      <button type="submit">إنشاء طلب دفع</button>
    </form>
  </div>
  {% elif tab == 'account' %}
  <div class="card">
    <h2>الحساب</h2>
    <p>الحساب النشط: <strong>{{ active }}</strong></p>
    <p>الرصيد: <strong>{{ points }}</strong> نقطة</p>
    <p>الملفات المحفوظة في outputs/: <strong>{{ out_count }}</strong></p>
  </div>
  {% endif %}

  <div class="nav">
    <a href="/?tab=create" class="{% if tab=='create' %}active{% endif %}">إنشاء</a>
    <a href="/?tab=edit" class="{% if tab=='edit' %}active{% endif %}">تعديل</a>
    <a href="/?tab=ai" class="{% if tab=='ai' %}active{% endif %}">AI</a>
    <a href="/?tab=charge" class="{% if tab=='charge' %}active{% endif %}">شحن</a>
    <a href="/?tab=account" class="{% if tab=='account' %}active{% endif %}">حساب</a>
  </div>

  <script>
    function toggleFields(){
      const m = document.getElementById("mode");
      const vf = document.getElementById("video_fields");
      if(!m || !vf) return;
      if(m.value === "video") vf.classList.remove("hidden");
      else vf.classList.add("hidden");
    }
    toggleFields();
  </script>
</body>
</html>
"""

@app.route("/")
def index():
    users = load_users()
    active = users.get("active", "adoumy214@gmail.com")
    points = users.get("accounts", {}).get(active, {}).get("points", 100)
    tab = request.args.get("tab", "create")
    if tab not in ("create", "edit", "ai", "charge", "account"):
        tab = "create"
    mode = request.args.get("mode", "image")
    if mode not in ("image", "scenes", "video"):
        mode = "image"
    msg = request.args.get("msg", "")
    ai_reply = request.args.get("ai_reply", "")
    edited_file = request.args.get("edited_file", "")
    out_count = len([f for f in os.listdir(OUT_DIR) if os.path.isfile(os.path.join(OUT_DIR, f))])
    return render_template_string(
        HTML, tab=tab, active=active, points=points, msg=msg,
        mode=mode, audio_options=AUDIO_OPTIONS, ai_reply=ai_reply,
        edited_file=edited_file, out_count=out_count
    )

@app.route("/create", methods=["POST"])
def create():
    users = load_users()
    active = users.get("active", "adoumy214@gmail.com")
    acc = users["accounts"].setdefault(active, {"points": 100})
    mode = request.form.get("mode", "image")
    ratio = request.form.get("aspect_ratio", "9:16")
    count = int(request.form.get("count", "1") or "1")
    duration = int(request.form.get("duration", "5") or "5")
    audio = request.form.get("audio", "calm")
    prompt = request.form.get("prompt", "")
    cost = count * (1 if mode in ("image", "scenes") else 3)
    if acc.get("points", 0) < cost:
        return redirect(url_for("index", tab="create", msg="رصيدك غير كافٍ", mode=mode))
    files = generate_free_media(prompt, mode=mode, aspect_ratio=ratio, count=count, duration=duration, audio=audio)
    if files:
        acc["points"] = max(0, acc.get("points", 100) - cost)
        save_users(users)
        return redirect(url_for("index", tab="create", msg=f"تم التوليد وحفظ {len(files)} ملف", mode=mode))
    return redirect(url_for("index", tab="create", msg="تعذر التوليد الآن", mode=mode))

@app.route("/edit_media", methods=["POST"])
def edit_media():
    f = request.files.get("media_file")
    action = request.form.get("edit_action", "enhance")
    if not f or not f.filename:
        return redirect(url_for("index", tab="edit", msg="اختر ملفاً أولاً"))
    safe_name = f"{int(time.time())}_{os.path.basename(f.filename)}"
    in_path = os.path.join(UP_DIR, safe_name)
    f.save(in_path)
    out_name = f"edit_{action}_{safe_name}"
    out_path = os.path.join(OUT_DIR, out_name)
    is_vid = safe_name.lower().endswith((".mp4", ".mov", ".mkv", ".webm"))
    try:
        if is_vid:
            filters = {
                "speed_1_5": ["-filter_complex", "[0:v]setpts=PTS/1.5[v];[0:a]atempo=1.5[a]", "-map", "[v]", "-map", "[a]"],
                "speed_2":   ["-filter_complex", "[0:v]setpts=PTS/2.0[v];[0:a]atempo=2.0[a]", "-map", "[v]", "-map", "[a]"],
                "slow_0_5":  ["-filter_complex", "[0:v]setpts=PTS*2.0[v];[0:a]atempo=0.5[a]", "-map", "[v]", "-map", "[a]"],
                "reverse":   ["-vf", "reverse", "-af", "areverse"],
                "rotate_90": ["-vf", "transpose=1"],
                "crop_9_16": ["-vf", "crop=ih*9/16:ih,scale=1080:1920"],
                "trim_video":["-t", "10"],
            }
            extra = filters.get(action, ["-vf", "eq=contrast=1.12:saturation=1.15"])
            cmd = ["ffmpeg", "-y", "-i", in_path] + extra + ["-c:v", "libx264", "-pix_fmt", "yuv420p", out_path]
        else:
            vf = "eq=contrast=1.12:saturation=1.15"
            if action == "crop_9_16":
                vf = "crop=ih*9/16:ih,scale=1080:1920"
            elif action == "rotate_90":
                vf = "transpose=1"
            cmd = ["ffmpeg", "-y", "-i", in_path, "-vf", vf, out_path]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return redirect(url_for("index", tab="edit", msg=f"تم التعديل وحفظه: {out_name}", edited_file=out_name))
    except Exception:
        os.replace(in_path, out_path)
        return redirect(url_for("index", tab="edit", msg=f"تم حفظ النسخة: {out_name}", edited_file=out_name))

@app.route("/ai_prompt", methods=["POST"])
def ai_prompt():
    idea = (request.form.get("idea") or "").strip()
    reply = f"Cinematic 9:16 shot of {idea or 'modern studio scene'}, dramatic lighting, crisp details, 8k"
    return redirect(url_for("index", tab="ai", ai_reply=reply))

@app.route("/charge_demo", methods=["POST"])
def charge_demo():
    pack = int(request.form.get("pack", "50") or "50")
    method = request.form.get("pay_method", "paymob")
    users = load_users()
    active = users.get("active", "adoumy214@gmail.com")
    try:
        logs = json.load(open(PAY_LOG, encoding="utf-8")) if os.path.exists(PAY_LOG) else []
    except Exception:
        logs = []
    order_id = f"ord_{int(time.time())}"
    logs.append({"order_id": order_id, "user": active, "points": pack, "method": method, "status": "pending"})
    with open(PAY_LOG, "w", encoding="utf-8") as f:
        json.dump(logs, f, ensure_ascii=False, indent=2)
    return redirect(url_for("index", tab="charge", msg=f"تم تسجيل الطلب {order_id} ({pack} نقطة عبر {method})"))

@app.route("/outputs/<path:filename>")
def outputs(filename):
    return send_from_directory(OUT_DIR, filename)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
