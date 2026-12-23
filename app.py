import os, csv, io, json, secrets, base64, re
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, make_response
import qrcode
from werkzeug.security import generate_password_hash, check_password_hash
import firebase_admin
from firebase_admin import credentials, firestore

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deploy")

def init_firebase():
    if not firebase_admin._apps:
        raw = os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
        if raw:
            try:
                service_account = json.loads(raw)
                cred = credentials.Certificate(service_account)
            except Exception as exc:
                raise RuntimeError("FIREBASE_SERVICE_ACCOUNT_JSON is not valid JSON.") from exc
        else:
            # Locally, GOOGLE_APPLICATION_CREDENTIALS may point to a service-account JSON file.
            cred = credentials.ApplicationDefault()
        firebase_admin.initialize_app(cred)
    return firestore.client()

db = init_firebase()

LANGUAGES = [
    ("Assamese", "অসমীয়া"), ("Bengali", "বাংলা"), ("Bodo", "बड़ो"),
    ("Dogri", "डोगरी"), ("Gujarati", "ગુજરાતી"), ("Hindi", "हिन्दी"),
    ("Kannada", "ಕನ್ನಡ"), ("Kashmiri", "کٲشُر"), ("Konkani", "कोंकणी"),
    ("Maithili", "मैथिली"), ("Malayalam", "മലയാളം"), ("Manipuri", "মৈতৈলোন্"),
    ("Marathi", "मराठी"), ("Nepali", "नेपाली"), ("Odia", "ଓଡ଼ିଆ"),
    ("Punjabi", "ਪੰਜਾਬੀ"), ("Sanskrit", "संस्कृतम्"), ("Santali", "ᱥᱟᱱᱛᱟᱲᱤ"),
    ("Sindhi", "سنڌي"), ("Tamil", "தமிழ்"), ("Telugu", "తెలుగు"), ("Urdu", "اردو"),
    ("English", "English")
]

# One starter passage per language. Admins can add more passages at any level.
STARTER_PASSAGES = {
    "Assamese": ("মোৰ বিদ্যালয়", "মই প্ৰতিদিনে বিদ্যালয়লৈ যাওঁ। মই নতুন কথা শিকিবলৈ ভাল পাওঁ। নিয়মিত অনুশীলনে জ্ঞান আৰু আত্মবিশ্বাস বৃদ্ধি কৰে।"),
    "Bengali": ("আমার বিদ্যালয়", "আমি প্রতিদিন বিদ্যালয়ে যাই। আমি নতুন বিষয় শিখতে ভালোবাসি। নিয়মিত অনুশীলন জ্ঞান ও আত্মবিশ্বাস বাড়ায়।"),
    "Bodo": ("आंनि फोरोंसालि", "आं सानफ्रोमबो फोरोंसालियाव थांयो। आं गोदान बाथ्रा सोलोंनो मोजां मोनो। सरासनस्रा आनजादआ गोनांथि आरो रोंगौथि बारायो।"),
    "Dogri": ("मेरी पाठशाला", "में रोज पाठशाला जांदा हां। में नमीं गल्लां सिक्खना पसंद करदा हां। रोज अभ्यास करने कन्नै ज्ञान ते आत्मविश्वास बददा ऐ।"),
    "Gujarati": ("મારી શાળા", "હું દરરોજ શાળાએ જાઉં છું. મને નવી બાબતો શીખવી ગમે છે. નિયમિત અભ્યાસથી જ્ઞાન અને આત્મવિશ્વાસ વધે છે."),
    "Hindi": ("मेरा विद्यालय", "मैं प्रतिदिन विद्यालय जाता हूँ। मुझे नई बातें सीखना अच्छा लगता है। नियमित अभ्यास से ज्ञान और आत्मविश्वास बढ़ता है।"),
    "Kannada": ("ನನ್ನ ಶಾಲೆ", "ನಾನು ಪ್ರತಿದಿನ ಶಾಲೆಗೆ ಹೋಗುತ್ತೇನೆ. ನನಗೆ ಹೊಸ ವಿಷಯಗಳನ್ನು ಕಲಿಯುವುದು ಇಷ್ಟ. ನಿಯಮಿತ ಅಭ್ಯಾಸದಿಂದ ಜ್ಞಾನ ಮತ್ತು ಆತ್ಮವಿಶ್ವಾಸ ಹೆಚ್ಚುತ್ತದೆ."),
    "Kashmiri": ("مےٚن سکول", "بہٕ روز سکول گژھان چھُس۔ بہٕ نوٚوۍ چیز چھِکھنہٕ پسند کران۔ روزانہٕ مشقہٕ سۭتۍ علم تہٕ اعتماد بڑان چھُ۔"),
    "Konkani": ("म्हजी शाळा", "हांव दर दिसा शाळेंत वता. म्हाका नवी गजाली शिकप आवडटा. नियमित सरावान ज्ञान आनी आत्मविश्वास वाडटा."),
    "Maithili": ("हमर विद्यालय", "हम प्रतिदिन विद्यालय जाइत छी। हमरा नव बात सीखय नीक लगैत अछि। नियमित अभ्याससँ ज्ञान आ आत्मविश्वास बढ़ैत अछि।"),
    "Malayalam": ("എന്റെ വിദ്യാലയം", "ഞാൻ ദിവസവും വിദ്യാലയത്തിൽ പോകുന്നു. പുതിയ കാര്യങ്ങൾ പഠിക്കാൻ എനിക്ക് ഇഷ്ടമാണ്. സ്ഥിരമായ പരിശീലനം അറിവും ആത്മവിശ്വാസവും വർധിപ്പിക്കുന്നു."),
    "Manipuri": ("ঐখোয়গী স্কুল", "ঐ প্রতিদিন স্কুলদা চৎলি। ঐ অনৌবা ৱারোল শিখবা পাম্মি। নিত্যম অনুশীলননা খঙজবা অমসুং শকখংবা হেনগৎহল্লি।"),
    "Marathi": ("माझी शाळा", "मी दररोज शाळेत जातो. मला नवीन गोष्टी शिकायला आवडतात. नियमित सरावामुळे ज्ञान आणि आत्मविश्वास वाढतो."),
    "Nepali": ("मेरो विद्यालय", "म हरेक दिन विद्यालय जान्छु। मलाई नयाँ कुरा सिक्न मन पर्छ। नियमित अभ्यासले ज्ञान र आत्मविश्वास बढाउँछ।"),
    "Odia": ("ମୋ ବିଦ୍ୟାଳୟ", "ମୁଁ ପ୍ରତିଦିନ ବିଦ୍ୟାଳୟକୁ ଯାଏ। ମୋତେ ନୂଆ କଥା ଶିଖିବାକୁ ଭଲ ଲାଗେ। ନିୟମିତ ଅଭ୍ୟାସ ଜ୍ଞାନ ଓ ଆତ୍ମବିଶ୍ୱାସ ବଢ଼ାଏ।"),
    "Punjabi": ("ਮੇਰਾ ਸਕੂਲ", "ਮੈਂ ਹਰ ਰੋਜ਼ ਸਕੂਲ ਜਾਂਦਾ ਹਾਂ। ਮੈਨੂੰ ਨਵੀਆਂ ਗੱਲਾਂ ਸਿੱਖਣਾ ਚੰਗਾ ਲੱਗਦਾ ਹੈ। ਨਿਯਮਿਤ ਅਭਿਆਸ ਨਾਲ ਗਿਆਨ ਅਤੇ ਆਤਮਵਿਸ਼ਵਾਸ ਵਧਦਾ ਹੈ।"),
    "Sanskrit": ("मम विद्यालयः", "अहं प्रतिदिनं विद्यालयं गच्छामि। नवीनविषयाणां अध्ययनं मह्यं रोचते। नियमितेन अभ्यासेन ज्ञानं आत्मविश्वासश्च वर्धेते।"),
    "Santali": ("ᱤᱧᱟᱜ ᱤᱥᱠᱩᱞ", "ᱤᱧ ᱫᱤᱱ ᱜᱮ ᱤᱥᱠᱩᱞ ᱥᱮᱱᱚᱜᱼᱟ। ᱤᱧ ᱱᱟᱶᱟ ᱠᱟᱹᱦᱱᱤ ᱥᱮᱪᱮᱫ ᱠᱚ ᱠᱷᱩᱥᱤ ᱜᱮᱭᱟ।"),
    "Sindhi": ("منهنجو اسڪول", "مان هر روز اسڪول وڃان ٿو. مون کي نيون ڳالهيون سکڻ پسند آهي. باقاعده مشق سان علم ۽ اعتماد وڌي ٿو."),
    "Tamil": ("என் பள்ளி", "நான் தினமும் பள்ளிக்குச் செல்கிறேன். புதிய விஷயங்களைக் கற்றுக்கொள்வது எனக்கு பிடிக்கும். தொடர்ந்து பயிற்சி செய்வதால் அறிவும் தன்னம்பிக்கையும் வளரும்."),
    "Telugu": ("నా పాఠశాల", "నేను ప్రతిరోజూ పాఠశాలకు వెళ్తాను. కొత్త విషయాలు నేర్చుకోవడం నాకు ఇష్టం. క్రమమైన సాధనతో జ్ఞానం మరియు ఆత్మవిశ్వాసం పెరుగుతాయి."),
    "Urdu": ("میرا اسکول", "میں ہر روز اسکول جاتا ہوں۔ مجھے نئی باتیں سیکھنا پسند ہے۔ باقاعدہ مشق سے علم اور خود اعتمادی میں اضافہ ہوتا ہے۔"),
    "English": ("Daily Practice", "Daily practice helps learners improve their typing speed and accuracy. Stay focused, use the correct fingers, and keep learning a little every day.")
}

def seed_data():
    # Do not create a second admin if this email already exists under another
    # Firestore document ID. This preserves an admin's changed password.
    existing_admins = list(
        db.collection("users").where("email", "==", "admin@keystroker.app").limit(1).stream()
    )
    if not existing_admins:
        admin_ref = db.collection("users").document("admin")
        if not admin_ref.get().exists:
            admin_ref.set({
                "name": "Administrator",
                "email": "admin@keystroker.app",
                "password": generate_password_hash("Admin@123"),
                "role": "admin",
                "batch": "",
                "created_at": datetime.now().isoformat()
            })

    # Keep existing passages and add a beginner starter passage for any missing language.
    existing = list(db.collection("passages").stream())
    existing_languages = {snap.to_dict().get("language") for snap in existing}
    batch = db.batch()
    added = 0
    for language, _native_name in LANGUAGES:
        if language not in existing_languages:
            title, body = STARTER_PASSAGES[language]
            ref = db.collection("passages").document()
            batch.set(ref, {"title": title, "language": language, "level": "Beginner", "body": body})
            added += 1
    if added:
        batch.commit()

seed_data()

def docs(collection):
    return [{"id": snap.id, **snap.to_dict()} for snap in db.collection(collection).stream()]

def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return fn(*a, **kw)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if not session.get("user_id") or session.get("role") != "admin":
            flash("Admin access required.", "error")
            return redirect(url_for("login"))
        return fn(*a, **kw)
    return wrapper

@app.context_processor
def inject_user():
    return {"current_user": session.get("name"), "role": session.get("role")}

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = re.sub(r"\D", "", request.form.get("phone", ""))
        pw = request.form.get("password", "")
        if not name or not email or len(pw) < 6:
            flash("Please enter all details. Password must be at least 6 characters.", "error")
        else:
            existing = list(db.collection("users").where("email", "==", email).limit(1).stream())
            if existing:
                flash("This email is already registered.", "error")
            else:
                ref = db.collection("users").document()
                ref.set({"name": name, "email": email, "phone": phone, "password": generate_password_hash(pw),
                         "role": "student", "batch": "", "created_at": datetime.now().isoformat()})
                flash("Account created. Please log in.", "success")
                return redirect(url_for("login"))
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        pw = request.form.get("password", "")
        # Check every matching email record. Older deployments may contain
        # duplicate admin documents; choose the record whose password matches.
        matches = list(db.collection("users").where("email", "==", email).stream())
        u = None
        for snap in matches:
            candidate = {**(snap.to_dict() or {}), "id": snap.id}
            if check_password_hash(candidate.get("password", ""), pw):
                u = candidate
                break
        if u:
            session.update(user_id=u["id"], name=u.get("name", "User"), role=u.get("role", "student"))
            return redirect(url_for("admin" if u.get("role") == "admin" else "dashboard"))
        flash("Incorrect email or password.", "error")
    return render_template("auth.html", mode="login")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard():
    results = [r for r in docs("results") if r.get("user_id") == session["user_id"]]
    results.sort(key=lambda r: r.get("created_at", ""), reverse=True)
    recent = results[:8]
    stats = {"tests": len(results), "best": max([float(r.get("wpm", 0)) for r in results] or [0]),
             "accuracy": sum(float(r.get("accuracy", 0)) for r in results) / len(results) if results else 0,
             "avg": sum(float(r.get("wpm", 0)) for r in results) / len(results) if results else 0}
    from datetime import date, timedelta
    days = sorted({r.get("created_at", "")[:10] for r in results if r.get("created_at")})[-7:]
    chart_labels = days or [(date.today()-timedelta(days=i)).isoformat() for i in range(6,-1,-1)]
    chart_values = [round(sum(float(r.get("wpm",0)) for r in results if r.get("created_at","")[:10] == day) / max(1, sum(1 for r in results if r.get("created_at","")[:10] == day)),1) for day in chart_labels]
    active_days = sorted({r.get("created_at","")[:10] for r in results if r.get("created_at")}, reverse=True)
    streak = 0
    cursor = date.today()
    if active_days and active_days[0] < cursor.isoformat(): cursor -= timedelta(days=1)
    for day in active_days:
        if day == cursor.isoformat(): streak += 1; cursor -= timedelta(days=1)
        elif day < cursor.isoformat(): break
    passages = docs("passages")
    passages.sort(key=lambda p: p.get("title", ""))
    return render_template("dashboard.html", results=recent, stats=stats, passages=passages, languages=LANGUAGES, chart_labels=chart_labels, chart_values=chart_values, streak=streak)

@app.route("/history")
@login_required
def history():
    results = [r for r in docs("results") if r.get("user_id") == session["user_id"]]
    results.sort(key=lambda r: r.get("created_at", ""), reverse=True)
    return render_template("history.html", results=results)

@app.route("/test")
@login_required
def test():
    lang = request.args.get("language", "English")
    level = request.args.get("level", "Beginner")
    passages = [p for p in docs("passages") if p.get("language") == lang and p.get("level") == level]
    if not passages:
        passages = [p for p in docs("passages") if p.get("language") == lang]
    if not passages:
        flash("No passage available. Ask admin to add one.", "error")
        return redirect(url_for("dashboard"))
    import random
    passage = random.choice(passages)
    custom_text = request.args.get("text", "").strip()[:5000]
    mode = request.args.get("mode", "paragraph")
    if custom_text:
        passage = {"id": "custom", "title": "Custom Practice", "language": lang, "level": level, "body": custom_text}
    elif mode == "words":
        words = " ".join((passage.get("body", "").split() * 8)[:160])
        passage = {**passage, "body": words, "title": "Word Practice"}
    elif mode == "sentences":
        passage = {**passage, "body": " ".join(passage.get("body", "").split(".")[:5]).strip(), "title": "Sentence Practice"}
    return render_template("test.html", passage=passage, durations=[15, 30, 60, 120, 300, 600])

@app.route("/api/submit", methods=["POST"])
@login_required
def submit():
    d = request.get_json(force=True)
    try:
        duration = max(15, min(600, int(d.get("duration", 60))))
        typed = str(d.get("typed", ""))
        original = str(d.get("original", ""))
        elapsed = max(1, float(d.get("elapsed", duration * 60)))
        total = len(typed)
        correct = sum(1 for i, ch in enumerate(typed) if i < len(original) and ch == original[i])
        errors = max(0, total - correct)
        errors_by_key = {}
        for i, ch in enumerate(typed):
            if i >= len(original) or ch != original[i]:
                key = original[i] if i < len(original) else ch
                errors_by_key[key] = errors_by_key.get(key, 0) + 1
        accuracy = (correct / total * 100) if total else 0
        minutes = elapsed / 60
        wpm = (correct / 5) / minutes if minutes else 0
        cpm = correct / minutes if minutes else 0
        record = {
            "user_id": session["user_id"], "passage_id": d.get("passage_id"),
            "duration": round(duration / 60, 2), "duration_seconds": duration,
            "wpm": round(wpm, 2), "gross_wpm": round((total / 5) / minutes, 2) if minutes else 0,
            "net_wpm": round(wpm, 2), "cpm": round(cpm, 2),
            "accuracy": round(accuracy, 2), "errors": errors, "correct_chars": correct,
            "total_chars": total, "correct_words": sum(1 for a,b in zip(typed.split(), original.split()) if a == b),
            "incorrect_words": max(0, len(typed.split()) - sum(1 for a,b in zip(typed.split(), original.split()) if a == b)),
            "errors_by_key": errors_by_key,
            "language": str(d.get("language", "English")),
            "created_at": datetime.now().isoformat()
        }
        ref = db.collection("results").document()
        ref.set(record)
        return jsonify(ok=True, id=ref.id, wpm=record["wpm"], cpm=record["cpm"],
                       accuracy=record["accuracy"], errors=errors, correct=correct, total=total)
    except Exception:
        return jsonify(ok=False, error="Could not save result. Check Firebase connection and Firestore rules."), 400

@app.route("/result/<rid>")
@login_required
def result(rid):
    snap = db.collection("results").document(rid).get()
    if not snap.exists:
        return redirect(url_for("dashboard"))
    r = snap.to_dict()
    if r.get("user_id") != session["user_id"]:
        return redirect(url_for("dashboard"))
    r["id"] = rid
    user = db.collection("users").document(r["user_id"]).get()
    r["name"] = user.to_dict().get("name", "") if user.exists else ""
    return render_template("result.html", r=r)

@app.route("/leaderboard")
@login_required
def leaderboard():
    all_results = docs("results")
    best_by_user = {}
    for r in all_results:
        uid = r.get("user_id")
        best_by_user[uid] = max(float(r.get("wpm", 0)), best_by_user.get(uid, 0))
    rows = []
    for uid, best in best_by_user.items():
        user_snap = db.collection("users").document(uid).get()
        if not user_snap.exists:
            continue
        user = user_snap.to_dict()
        user_results = [r for r in all_results if r.get("user_id") == uid]
        avg = sum(float(r.get("accuracy", 0)) for r in user_results) / len(user_results)
        rows.append({"name": user.get("name", "Student"), "best": round(best, 2),
                     "accuracy": round(avg, 1), "tests": len(user_results)})
    rows.sort(key=lambda x: x["best"], reverse=True)
    return render_template("leaderboard.html", rows=rows[:30])

@app.route("/admin/change-password", methods=["GET", "POST"])
@admin_required
def change_admin_password():
    if request.method == "POST":
        current_pw = request.form.get("current_password", "")
        new_pw = request.form.get("new_password", "")
        confirm_pw = request.form.get("confirm_password", "")
        user_ref = db.collection("users").document(str(session["user_id"]))
        user_snap = user_ref.get()
        user_data = user_snap.to_dict() if user_snap.exists else {}
        if not check_password_hash(user_data.get("password", ""), current_pw):
            flash("Current password is incorrect.", "error")
        elif len(new_pw) < 8:
            flash("New password must be at least 8 characters.", "error")
        elif new_pw != confirm_pw:
            flash("New password and confirmation do not match.", "error")
        elif current_pw == new_pw:
            flash("New password must be different from the current password.", "error")
        else:
            user_ref.update({"password": generate_password_hash(new_pw),
                             "password_changed_at": datetime.now().isoformat()})
            # Once the admin has authenticated and changed the password,
            # remove duplicate admin records for this same email so the old
            # default-password record cannot remain as an alternate login.
            admin_email = user_data.get("email", "admin@keystroker.app")
            duplicate_admins = db.collection("users").where("email", "==", admin_email).stream()
            for duplicate in duplicate_admins:
                duplicate_data = duplicate.to_dict() or {}
                if duplicate.id != str(session["user_id"]) and duplicate_data.get("role") == "admin":
                    duplicate.reference.delete()
            session.clear()
            flash("Password changed successfully. Please log in with your new password.", "success")
            return redirect(url_for("login"))
    return render_template("change_password.html")


@app.route("/admin")
@admin_required
def admin():
    students = [u for u in docs("users") if u.get("role") == "student"]
    students.sort(key=lambda u: u.get("created_at", ""), reverse=True)
    passages = docs("passages")
    passages.sort(key=lambda p: p.get("title", ""), reverse=True)
    all_results = docs("results")
    all_users = {u["id"]: u for u in docs("users")}
    results = []
    for r in all_results:
        u = all_users.get(r.get("user_id"), {})
        results.append({**r, "name": u.get("name", ""), "email": u.get("email", "")})
    results.sort(key=lambda r: r.get("created_at", ""), reverse=True)
    return render_template("admin.html", students=students, passages=passages,
                           results=results[:50], count=len(all_results), languages=LANGUAGES)

@app.route("/admin/student/<uid>/delete", methods=["POST"])
@admin_required
def delete_student(uid):
    user_ref = db.collection("users").document(uid)
    user_snap = user_ref.get()
    if user_snap.exists and user_snap.to_dict().get("role") == "student":
        for snap in db.collection("results").where("user_id", "==", uid).stream():
            snap.reference.delete()
        user_ref.delete()
    flash("Student removed.", "success")
    return redirect(url_for("admin"))

@app.route("/admin/passage", methods=["POST"])
@admin_required
def add_passage():
    title = request.form.get("title", "").strip()
    body = request.form.get("body", "").strip()
    if title and body:
        db.collection("passages").document().set({
            "title": title, "language": request.form.get("language", "English"),
            "level": request.form.get("level", "Beginner"), "body": body
        })
        flash("Passage added.", "success")
    else:
        flash("Title and passage are required.", "error")
    return redirect(url_for("admin"))

@app.route("/admin/passage/<pid>/edit", methods=["GET", "POST"])
@admin_required
def edit_passage(pid):
    passage_ref = db.collection("passages").document(pid)
    passage_snap = passage_ref.get()
    if not passage_snap.exists:
        flash("Selected passage was not found.", "error")
        return redirect(url_for("admin"))

    passage = {"id": pid, **(passage_snap.to_dict() or {})}
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        language = request.form.get("language", "English").strip()
        level = request.form.get("level", "Beginner").strip()
        allowed_languages = {code for code, _native in LANGUAGES}
        if not title or not body:
            flash("Passage title and text are required.", "error")
        elif language not in allowed_languages or level not in {"Beginner", "Intermediate", "Advanced"}:
            flash("Choose a valid language and level.", "error")
        else:
            passage_ref.update({"title": title, "body": body, "language": language, "level": level})
            flash("Passage updated successfully.", "success")
            return redirect(url_for("admin"))
        passage.update({"title": title, "body": body, "language": language, "level": level})

    return render_template("edit_passage.html", passage=passage, languages=LANGUAGES)


@app.route("/admin/passage/<pid>/delete", methods=["POST"])
@admin_required
def delete_passage(pid):
    passage_ref = db.collection("passages").document(pid)
    if passage_ref.get().exists:
        passage_ref.delete()
        flash("Passage deleted.", "success")
    else:
        flash("Passage was already deleted or does not exist.", "error")
    return redirect(url_for("admin"))

@app.route("/admin/export")
@admin_required
def export():
    all_users = {u["id"]: u for u in docs("users")}
    rows = []
    for r in docs("results"):
        u = all_users.get(r.get("user_id"), {})
        rows.append([u.get("name", ""), u.get("email", ""), r.get("duration"), r.get("wpm"),
                     r.get("cpm"), r.get("accuracy"), r.get("errors"), r.get("language"), r.get("created_at")])
    rows.sort(key=lambda r: r[-1] or "", reverse=True)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Student", "Email", "Duration(min)", "WPM", "CPM", "Accuracy", "Errors", "Language", "Date"])
    w.writerows(rows)
    resp = make_response("\ufeff" + out.getvalue())
    resp.headers["Content-Type"] = "text/csv; charset=utf-8"
    resp.headers["Content-Disposition"] = "attachment; filename=keystroker-results.csv"
    return resp

@app.route("/offline-practice")
def offline_practice():
    return render_template("offline.html")

def make_qr_data_uri(value):
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=7, border=3)
    qr.add_data(value)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#21152f", back_color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


@app.route("/certificate", methods=["GET", "POST"])
@login_required
def certificate():
    user_ref = db.collection("users").document(str(session["user_id"]))
    user_snap = user_ref.get()
    user = user_snap.to_dict() if user_snap.exists else {}
    results = [r for r in docs("results") if r.get("user_id") == session["user_id"]]
    best = round(max([float(r.get("wpm", 0)) for r in results] or [0]), 1)
    if best <= 0:
        flash("Complete at least one typing test before generating a certificate.", "error")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        phone = re.sub(r"\D", "", request.form.get("phone", ""))
        if len(phone) < 10 or len(phone) > 15:
            flash("Enter a valid mobile number with country code if needed.", "error")
            return render_template("certificate.html", best=best, cert=None, qr_data=None, phone_value=request.form.get("phone", ""))
        user_ref.update({"phone": phone})
        user["phone"] = phone

    phone = re.sub(r"\D", "", str(user.get("phone", "")))
    if len(phone) < 10:
        return render_template("certificate.html", best=best, cert=None, qr_data=None, phone_value="")

    existing = [c for c in docs("certificates") if c.get("user_id") == session["user_id"] and c.get("status") == "valid" and float(c.get("wpm", 0)) == best]
    if existing:
        cert = sorted(existing, key=lambda c: c.get("issued_at", ""), reverse=True)[0]
    else:
        cert_number = "KS-" + datetime.now().strftime("%Y") + "-" + secrets.token_hex(4).upper()
        cert = {"cert_number": cert_number, "user_id": session["user_id"], "name": user.get("name", session.get("name", "Learner")),
                "phone": phone, "wpm": best, "status": "valid", "issued_at": datetime.now().isoformat(),
                "issuer": "KEYSTROKER"}
        db.collection("certificates").document(cert_number).set(cert)
        cert["id"] = cert_number
    forwarded_proto = request.headers.get("X-Forwarded-Proto", "").split(",")[0].strip()
    scheme = "https" if forwarded_proto == "https" or request.is_secure else request.scheme
    verify_url = f"{scheme}://{request.host}" + url_for("verify_certificate", cert_number=cert["cert_number"])
    return render_template("certificate.html", best=best, cert=cert, qr_data=make_qr_data_uri(verify_url), phone_value=phone)


@app.route("/verify", methods=["GET", "POST"])
def verify_search():
    query = (request.values.get("q") or request.values.get("certificate_number") or request.values.get("mobile") or "").strip()
    matches = []
    if query:
        digits = re.sub(r"\D", "", query)
        if query.upper().startswith("KS-"):
            snap = db.collection("certificates").document(query.upper()).get()
            if snap.exists:
                matches = [{"id": snap.id, **(snap.to_dict() or {})}]
        elif len(digits) >= 10:
            matches = [{"id": snap.id, **(snap.to_dict() or {})} for snap in db.collection("certificates").where("phone", "==", digits).stream()]
            matches.sort(key=lambda c: c.get("issued_at", ""), reverse=True)
    return render_template("verify.html", query=query, matches=matches, searched=bool(query))


@app.route("/verify/<cert_number>")
def verify_certificate(cert_number):
    cert_number = cert_number.upper()
    snap = db.collection("certificates").document(cert_number).get()
    cert = {"id": snap.id, **(snap.to_dict() or {})} if snap.exists else None
    return render_template("verify.html", query=cert_number, matches=[cert] if cert else [], searched=True, direct=True)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
