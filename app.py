import streamlit as st
import streamlit.components.v1 as components
import os
import re
import uuid
import json
import datetime
import time
import threading
import concurrent.futures
import hashlib
import secrets
import markdown
import google.generativeai as genai
from pypdf import PdfReader
from supabase import create_client

st.set_page_config(page_title="Philo-AI | Pro", page_icon="🏛️", layout="wide")

# ------------------------------------------
# LANGUAGE HELPERS
# ------------------------------------------
def detect_browser_ui_lang():
    try:
        headers = st.context.headers
        if headers:
            al = headers.get("Accept-Language") or headers.get("accept-language") or ""
            if al:
                first = al.split(",")[0].strip().lower()
                if first.startswith("fa"):
                    return "fa"
                return "en"
    except Exception:
        pass
    return "en"

def detect_text_language(text):
    sample = text[:20000]
    fa_count = len(re.findall(r'[\u0600-\u06FF]', sample))
    en_count = len(re.findall(r'[A-Za-z]', sample))
    total = fa_count + en_count
    if total == 0:
        return globals().get("APP_LANG", "en")
    ratio_fa = fa_count / total
    if fa_count >= 20 and ratio_fa >= 0.10:
        return "fa"
    if en_count >= 20 and ratio_fa < 0.10:
        return "en"
    if fa_count > en_count:
        return "fa"
    if en_count > fa_count:
        return "en"
    return globals().get("APP_LANG", "en")

def lang_name(code):
    return "Persian (Farsi)" if code == "fa" else "English"

LANG_UI = {"en": {"en": "English", "fa": "Persian"}, "fa": {"en": "انگلیسی", "fa": "فارسی"}}

MODE_DISPLAY = {
    "en": {
        "General Mode": "General Text Mode",
        "Study Mode": "Student / Study Mode",
        "Teacher Mode": "Teacher Pro Mode",
    },
    "fa": {
        "General Mode": "حالت متن عمومی",
        "Study Mode": "حالت دانش‌آموز / مطالعه",
        "Teacher Mode": "حالت معلم تخصصی",
    }
}

OUT_DISPLAY = {
    "en": {
        "study_guide": "Study Guide",
        "quiz": "Interactive Quiz (Auto-Graded)",
        "flashcards": "Flashcards (Leitner)",
        "worked": "Step-by-Step Solved Examples",
        "plan7": "7-Day Study Plan",
    },
    "fa": {
        "study_guide": "جزوه درسی",
        "quiz": "آزمون تعاملی (تصحیح خودکار)",
        "flashcards": "فلش‌کارت لایتنر",
        "worked": "حل گام‌به‌گام و مثال",
        "plan7": "برنامه مرور ۷ روزه",
    }
}

LEVEL_DISPLAY = {
    "en": {
        "auto": "Auto (detect from text)",
        "highschool": "High School / Konkur",
        "university": "University / General Academic",
        "tech": "Technical / Programming",
        "philosophy": "Philosophy / Humanities",
    },
    "fa": {
        "auto": "خودکار (تشخیص از متن)",
        "highschool": "دبیرستان / کنکور",
        "university": "دانشگاه / آکادمیک عمومی",
        "tech": "فنی / برنامه‌نویسی",
        "philosophy": "فلسفه / علوم انسانی",
    }
}

UI = {
    "en": {
        "subtitle": "Intelligent Study & Exam Engine | Pro Edition",
        "nav_workbench": "🛠️ Workbench",
        "nav_dashboard": "📊 Progress & Streak",
        "nav_plans": "💎 Plans & Upgrade",
        "nav_admin": "👑 Admin Panel",
        "sidebar_account": "### 💎 Account",
        "plan_free": "Free",
        "plan_student": "Student Premium",
        "plan_teacher": "Teacher Pro",
        "plan_admin": "Admin (Unlimited)",
        "logout_btn": "Logout",
        "mode_label": "Processing Mode",
        "level_label": "🎓 Academic Level / Context",
        "output_lang_label": "🌐 Output Language",
        "out_auto": "Auto (match input)",
        "out_en": "English",
        "out_fa": "فارسی",
        "history_title": "### 📜 Analysis History",
        "no_history": "No analyses yet.",
        "input_title": "### 📜 Input Text & Settings",
        "paste_label": "Paste text:",
        "subject_label": "Subject / Chapter (for progress tracking):",
        "subject_placeholder": "e.g. Molecular Biology - Ch3 / Operating Systems",
        "output_type_label": "Student Output Type:",
        "total_questions_label": "Total questions:",
        "quiz_questions_count_label": "Interactive quiz questions:",
        "difficulty_label": "Exam difficulty:",
        "diff_balanced": "Balanced",
        "diff_exam": "Hard / Exam",
        "diff_conceptual": "Deep Conceptual",
        "teacher_extras_label": "Teacher Pro Add-ons:",
        "t_lesson_plan": "Include 45-min Lesson Plan",
        "t_rubric": "Include Grading Rubric & Time Plan",
        "t_print_header": "Printable Exam Header",
        "upload_label": "Or upload PDF (max 200 pages)",
        "analyze_btn": "Run Pro Engine 🚀",
        "output_title": "### 🦉 Analysis & Output",
        "history_showing": "Showing history:",
        "close_history": "⬅️ Back to Main Workbench",
        "side_back_btn": "⬅️ Back to Main Page",
        "download_html": "📥 Download HTML",
        "download_md": "📥 Download Markdown",
        "no_text_warn": "No valid text found. If scanned PDF, paste text manually.",
        "db_error": "Supabase error",
        "success_analysis": "✅ Completed! (⏱ {sec} s)",
        "chunk_info": "📄 Length: {chars} chars | Parts: {parts} | +XP gained",
        "input_lang_info": "Input: {inp} → Output: {out}",
        "models_used": "🤖 Models: {models} | ⏱ {sec} s",
        "processing_single": "⏳ Analyzing part 1 of 1...",
        "processing_multi": "⏳ Processing {n} parts in parallel...",
        "part_done": "✅ {done}/{total} parts | ⏱ {sec} s",
        "view_output_header": "### 🦉 View Analysis",
        "title_study": "Philo-AI Study Guide",
        "title_quiz": "Philo-AI Interactive Quiz",
        "title_teacher": "Philo-AI Pro Exam ({n} Questions)",
        "title_general": "Philo-AI Text Analysis",
        "title_cards": "Philo-AI Flashcards",
        "dl_study_html": "📥 Download Study Guide (HTML)",
        "dl_quiz_html": "📥 Download Quiz (HTML)",
        "dl_teacher_html": "📥 Download Exam (HTML)",
        "dl_teacher_md": "📥 Download Raw Markdown",
        "dl_general_html": "📥 Download Analysis (HTML)",
        "memory_spinner": "Updating memory...",
        "dash_title": "📊 Progress, Streak & Mastery Dashboard",
        "dash_streak": "🔥 Current Streak",
        "dash_days": "days",
        "dash_xp": "⚡ Total XP",
        "dash_level": "🏆 Level",
        "dash_analyses": "📚 Analyses",
        "dash_quizzes": "🧪 Quizzes Logged",
        "dash_avg_score": "📈 Avg Score",
        "dash_daily_goal": "🎯 Daily Goal Progress",
        "dash_xp_today": "XP today",
        "dash_last7": "📅 Last 7 Days Activity",
        "dash_badges": "🎖️ Badges",
        "dash_subjects": "🧠 Subject Mastery & Weak Spots",
        "dash_no_subjects": "Complete analyses with a subject name to see mastery.",
        "dash_recent": "🕘 Recent Activity Log",
        "dash_no_log": "No activity logged yet.",
        "dash_hint_refresh": "Refresh after completing a task to update streak.",
        "badge_1": "🌱 First Step",
        "badge_2": "🔥 3-Day Streak",
        "badge_3": "⚡ 500 XP",
        "badge_4": "🧪 Quiz Master",
        "badge_5": "🏆 Level 5",
        "quiz_progress": "Answered {done} of {total} questions",
        "quiz_score_card": "🎯 Your Score: {pct}% ({correct} of {total} correct)",
        "quiz_xp_awarded": "+{xp} XP automatically added to your dashboard!",
        "quiz_new_btn": "🔄 New Quiz",
        "quiz_explanation": "Explanation",
        "quiz_correct_icon": "✅ Correct",
        "quiz_wrong_icon": "❌ Your answer (Wrong)",
        "quiz_q_prefix": "Question",
        "topup_info": "🔧 Recovering missing questions to reach exactly {n}...",
        "auth_login": "Login",
        "auth_signup": "Sign Up",
        "auth_email": "Email",
        "auth_password": "Password",
        "auth_password2": "Confirm Password",
        "auth_login_btn": "Login",
        "auth_signup_btn": "Create Account",
        "auth_wrong": "Wrong email or password.",
        "auth_exists": "Email already registered.",
        "auth_min_pw": "Password must be at least 4 characters.",
        "auth_pw_mismatch": "Passwords do not match.",
        "auth_fill": "Please fill all fields.",
        "auth_welcome": "Welcome to Philo-AI. Login or create an account to use the Pro engine.",
        "plans_title": "💎 Plans & Upgrade",
        "plans_current": "Your current plan: {plan}",
        "plans_upgrade_title": "Request Upgrade",
        "plans_select_plan": "Choose target plan:",
        "plans_request_btn": "Send Upgrade Request",
        "plans_request_sent": "Request sent! Pay the amount to the card and send the receipt to the admin contact. Your plan will be upgraded manually.",
        "plans_card_info": "💳 Payment Info: Card {card} | Contact: {contact}",
        "plans_single": "Single-file analysis: {price}",
        "plan_feat_free": "Free: 2 analyses/day, max 15,000 chars (~5 pages), Study Guide + Quiz (max 5 Q).",
        "plan_feat_student": "Student Premium: 30 analyses/day, up to 150,000 chars (~50 pages), all Study outputs + Teacher Mode (max 20 Q).",
        "plan_feat_teacher": "Teacher Pro: 100 analyses/day, up to 300,000 chars (~120 pages), Teacher Mode 30 Q + lesson plan + rubric + print header.",
        "admin_title": "👑 Admin Panel",
        "admin_req_tab": "Upgrade Requests",
        "admin_users_tab": "Users",
        "admin_settings_tab": "Plan Settings",
        "admin_approve": "Approve & Upgrade",
        "admin_user_select": "Select user:",
        "admin_new_plan": "New plan:",
        "admin_apply": "Apply Plan",
        "admin_saved": "Settings saved.",
        "admin_denied": "Access denied.",
        "limit_daily_msg": "⛔ Daily limit reached for your plan ({used}/{limit}). Upgrade to continue or come back tomorrow.",
        "limit_chars_msg": "⛔ Text length {cur} chars exceeds your plan limit ({limit} chars). Upgrade for longer documents.",
        "usage_today": "Today usage: {used}/{limit}",
        "no_requests": "No upgrade requests.",
        "no_users": "No users.",
        "settings_error": "Settings table error; using defaults.",
    },
    "fa": {
        "subtitle": "موتور هوشمند مطالعه و آزمون | نسخه تخصصی",
        "nav_workbench": "🛠️ کارگاه تحلیل",
        "nav_dashboard": "📊 داشبورد پیشرفت و استریک",
        "nav_plans": "💎 پلن‌ها و ارتقا",
        "nav_admin": "👑 پنل ادمین",
        "sidebar_account": "### 💎 حساب کاربری",
        "plan_free": "رایگان",
        "plan_student": "پریمیوم دانش‌آموز",
        "plan_teacher": "پرو معلم",
        "plan_admin": "ادمین (نامحدود)",
        "logout_btn": "خروج",
        "mode_label": "حالت پردازش",
        "level_label": "🎓 سطح تحصیلی / زمینه",
        "output_lang_label": "🌐 زبان خروجی",
        "out_auto": "خودکار (مطابق ورودی)",
        "out_en": "English",
        "out_fa": "فارسی",
        "history_title": "### 📜 تاریخچه تحلیل‌ها",
        "no_history": "هنوز تحلیلی انجام نشده است.",
        "input_title": "### 📜 ورودی متن و تنظیمات",
        "paste_label": "متن خود را پیست کنید:",
        "subject_label": "درس / مبحث (برای داشبورد پیشرفت):",
        "subject_placeholder": "مثلاً زیست مولکولی - فصل ۳ / سیستم عامل",
        "output_type_label": "نوع خروجی دانش‌آموز:",
        "total_questions_label": "تعداد کل سؤالات:",
        "quiz_questions_count_label": "تعداد سؤال آزمون تعاملی:",
        "difficulty_label": "سطح دشواری آزمون:",
        "diff_balanced": "متعادل",
        "diff_exam": "دشوار / امتحانی",
        "diff_conceptual": "مفهومی عمیق",
        "teacher_extras_label": "افزونه‌های معلم تخصصی:",
        "t_lesson_plan": "افزودن طرح درس ۴۵ دقیقه‌ای",
        "t_rubric": "افزودن بارم‌بندی و زمان‌بندی",
        "t_print_header": "سربرگ آزمون قابل پرینت",
        "upload_label": "یا فایل PDF را آپلود کنید (حداکثر ۲۰۰ صفحه)",
        "analyze_btn": "اجرای موتور تخصصی 🚀",
        "output_title": "### 🦉 تحلیل و خروجی",
        "history_showing": "در حال نمایش تاریخچه:",
        "close_history": "⬅️ بازگشت به کارگاه اصلی",
        "side_back_btn": "⬅️ بازگشت به صفحه اصلی",
        "download_html": "📥 دانلود فایل (HTML)",
        "download_md": "📥 دانلود متن خام (Markdown)",
        "no_text_warn": "متن معتبری پیدا نشد. اگر PDF اسکن‌شده است، متن را پیست کن.",
        "db_error": "خطای Supabase",
        "success_analysis": "✅ تحلیل کامل شد! (⏱ {sec} ثانیه)",
        "chunk_info": "📄 طول متن: {chars} کاراکتر | بخش‌ها: {parts} | +XP ثبت شد",
        "input_lang_info": "ورودی: {inp} → خروجی: {out}",
        "models_used": "🤖 مدل‌ها: {models} | ⏱ {sec} ثانیه",
        "processing_single": "⏳ در حال تحلیل بخش ۱ از ۱...",
        "processing_multi": "⏳ پردازش موازی {n} بخش...",
        "part_done": "✅ {done} از {total} بخش | ⏱ {sec} ثانیه",
        "view_output_header": "### 🦉 مشاهده تحلیل",
        "title_study": "جزوه درسی Philo-AI",
        "title_quiz": "آزمون تعاملی Philo-AI",
        "title_teacher": "آزمون تخصصی {n} سؤالی Philo-AI",
        "title_general": "تحلیل متن Philo-AI",
        "title_cards": "فلش‌کارت‌های مرور Philo-AI",
        "dl_study_html": "📥 دانلود جزوه (HTML)",
        "dl_quiz_html": "📥 دانلود آزمون (HTML)",
        "dl_teacher_html": "📥 دانلود آزمون (HTML)",
        "dl_teacher_md": "📥 دانلود متن خام (Markdown)",
        "dl_general_html": "📥 دانلود تحلیل (HTML)",
        "memory_spinner": "به‌روزرسانی حافظه...",
        "dash_title": "📊 داشبورد پیشرفت، استریک و تسلط",
        "dash_streak": "🔥 استریک فعلی",
        "dash_days": "روز",
        "dash_xp": "⚡ کل XP",
        "dash_level": "🏆 سطح",
        "dash_analyses": "📚 تحلیل‌ها",
        "dash_quizzes": "🧪 آزمون‌های ثبت‌شده",
        "dash_avg_score": "📈 میانگین نمره",
        "dash_daily_goal": "🎯 پیشرفت هدف روزانه",
        "dash_xp_today": "XP امروز",
        "dash_last7": "📅 فعالیت ۷ روز اخیر",
        "dash_badges": "🎖️ نشان‌ها",
        "dash_subjects": "🧠 تسلط بر مباحث و نقاط ضعف",
        "dash_no_subjects": "برای دیدن میزان تسلط، تحلیل‌ها را با نام درس ثبت کن.",
        "dash_recent": "🕘 آخرین فعالیت‌ها",
        "dash_no_log": "هنوز فعالیتی ثبت نشده.",
        "dash_hint_refresh": "برای دیدن آخرین تغییرات استریک، صفحه را رفرش کن.",
        "badge_1": "🌱 اولین قدم",
        "badge_2": "🔥 استریک ۳ روزه",
        "badge_3": "⚡ ۵۰۰ XP",
        "badge_4": "🧪 استاد آزمون",
        "badge_5": "🏆 سطح ۵",
        "quiz_progress": "به {done} سؤال از {total} سؤال جواب دادی",
        "quiz_score_card": "🎯 نمره خودکار تو: {pct}٪ ({correct} از {total} درست)",
        "quiz_xp_awarded": "+{xp} XP به صورت خودکار به داشبورد اضافه شد!",
        "quiz_new_btn": "🔄 آزمون جدید",
        "quiz_explanation": "توضیح پاسخ",
        "quiz_correct_icon": "✅ پاسخ صحیح",
        "quiz_wrong_icon": "❌ پاسخ تو (غلط)",
        "quiz_q_prefix": "سؤال",
        "topup_info": "🔧 در حال تکمیل سؤالات باقی‌مانده تا رسیدن به {n} سؤال...",
        "auth_login": "ورود",
        "auth_signup": "ثبت‌نام",
        "auth_email": "ایمیل",
        "auth_password": "رمز عبور",
        "auth_password2": "تکرار رمز عبور",
        "auth_login_btn": "ورود",
        "auth_signup_btn": "ساخت حساب",
        "auth_wrong": "ایمیل یا رمز اشتباه است.",
        "auth_exists": "این ایمیل قبلاً ثبت شده است.",
        "auth_min_pw": "رمز عبور باید حداقل ۴ کاراکتر باشد.",
        "auth_pw_mismatch": "رمزها یکی نیستند.",
        "auth_fill": "لطفاً همه فیلدها را پر کن.",
        "auth_welcome": "به Philo-AI خوش آمدی. برای استفاده از موتور تخصصی وارد شو یا حساب بساز.",
        "plans_title": "💎 پلن‌ها و ارتقا",
        "plans_current": "پلن فعلی تو: {plan}",
        "plans_upgrade_title": "درخواست ارتقا",
        "plans_select_plan": "پلن مورد نظر:",
        "plans_request_btn": "ارسال درخواست ارتقا",
        "plans_request_sent": "درخواست ثبت شد! مبلغ را به کارت واریز کن و رسید را به آیدی ادمین بفرست تا پلنت دستی فعال شود.",
        "plans_card_info": "💳 پرداخت: کارت {card} | ارتباط: {contact}",
        "plans_single": "تحلیل تک‌فایل: {price}",
        "plan_feat_free": "رایگان: ۲ تحلیل در روز، حداکثر ۱۵٬۰۰۰ کاراکتر (~۵ صفحه)، جزوه + آزمون (حداکثر ۵ سؤال).",
        "plan_feat_student": "پریمیوم دانش‌آموز: ۳۰ تحلیل در روز، تا ۱۵۰٬۰۰۰ کاراکتر (~۵۰ صفحه)، همه خروجی‌های مطالعه + حالت معلم (حداکثر ۲۰ سؤال).",
        "plan_feat_teacher": "پرو معلم: ۱۰۰ تحلیل در روز، تا ۳۰۰٬۰۰۰ کاراکتر (~۱۲۰ صفحه)، حالت معلم ۳۰ سؤالی + طرح درس + بارم‌بندی + سربرگ پرینت.",
        "admin_title": "👑 پنل ادمین",
        "admin_req_tab": "درخواست‌های ارتقا",
        "admin_users_tab": "کاربران",
        "admin_settings_tab": "تنظیمات پلن‌ها",
        "admin_approve": "تایید و ارتقا",
        "admin_user_select": "انتخاب کاربر:",
        "admin_new_plan": "پلن جدید:",
        "admin_apply": "اعمال پلن",
        "admin_saved": "تنظیمات ذخیره شد.",
        "admin_denied": "دسترسی ندارید.",
        "limit_daily_msg": "⛔ سقف روزانه پلن تو پر شده ({used}/{limit}). ارتقا بده یا فردا برگرد.",
        "limit_chars_msg": "⛔ حجم متن {cur} کاراکتر از سقف پلن تو ({limit} کاراکتر) بیشتر است. برای متن‌های بزرگ‌تر ارتقا بده.",
        "usage_today": "مصرف امروز: {used}/{limit}",
        "no_requests": "درخواست ارتقایی نیست.",
        "no_users": "کاربری نیست.",
        "settings_error": "خطا در جدول تنظیمات؛ مقادیر پیش‌فرض استفاده شد.",
    }
}

def T(key, **kwargs):
    lang = globals().get("ui_lang", "en")
    s = UI.get(lang, UI["en"]).get(key, UI["en"].get(key, key))
    if kwargs:
        try:
            return s.format(**kwargs)
        except Exception:
            return s
    return s

ui_override = st.sidebar.selectbox(
    "🌐 Language / زبان",
    options=["auto", "en", "fa"],
    format_func=lambda x: {"auto": "Auto / خودکار", "en": "English", "fa": "فارسی"}[x],
    key="ui_lang_override",
    index=0,
)
ui_lang = detect_browser_ui_lang() if ui_override == "auto" else ui_override
APP_LANG = ui_lang

dir_ = "rtl" if ui_lang == "fa" else "ltr"
align = "right" if ui_lang == "fa" else "left"

def dark_box(text, border_color="#c6a87c", bg="#1a1a1a", text_color="#ffffff", lang=None):
    if lang is None:
        lang = globals().get("APP_LANG", "en")
    d = "rtl" if lang == "fa" else "ltr"
    a = "right" if lang == "fa" else "left"
    html = (
        f'<div style="background-color:{bg}; color:{text_color}; '
        f'border:1px solid {border_color}; border-radius:10px; '
        f'padding:12px 15px; margin:8px 0; direction:{d}; text-align:{a}; '
        f'font-family:Tahoma,sans-serif; font-size:15px; line-height:1.7;">'
        f'{text}</div>'
    )
    st.markdown(html, unsafe_allow_html=True)

BASE_CSS = """
<style>
    .stApp, header[data-testid="stHeader"] { background-color: #0a0b10 !important; }
    .stApp p, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6 {
        color: #ffffff !important;
        font-family: 'Vazirmatn', Tahoma, sans-serif !important;
    }
    .stApp span:not([data-testid="stIconMaterial"]) {
        font-family: 'Vazirmatn', Tahoma, sans-serif !important;
    }
    .stApp h1, .stApp h2, .stApp h3 { color: #c6a87c !important; border-bottom: 1px solid #333; }
    .stTextArea textarea, .stTextInput input {
        background-color: #121212 !important; color: #ffffff !important;
        border: 1px solid #333 !important; border-radius: 8px !important;
    }
    div[data-testid="stSidebarCollapsedControl"],
    div[data-testid="collapsedControl"],
    button[data-testid="stExpandSidebarButton"],
    [data-testid="stSidebarCollapsedControl"] button {
        background-color: transparent !important; border: none !important; border-radius: 0 !important;
        width: 42px !important; height: 42px !important; min-width: 42px !important; min-height: 42px !important;
        max-width: 42px !important; max-height: 42px !important; padding: 0 !important; margin: 6px !important;
        display: inline-flex !important; align-items: center !important; justify-content: center !important;
        box-shadow: none !important; cursor: pointer !important; transition: 0.2s !important;
    }
    div[data-testid="stSidebarCollapsedControl"] span[data-testid="stIconMaterial"],
    div[data-testid="collapsedControl"] span[data-testid="stIconMaterial"],
    button[data-testid="stExpandSidebarButton"] span[data-testid="stIconMaterial"],
    [data-testid="stSidebarCollapsedControl"] button span[data-testid="stIconMaterial"],
    div[data-testid="stSidebarCollapsedControl"] svg,
    div[data-testid="collapsedControl"] svg,
    button[data-testid="stExpandSidebarButton"] svg,
    [data-testid="stSidebarCollapsedControl"] button svg { display: none !important; }
    div[data-testid="stSidebarCollapsedControl"] button::after,
    div[data-testid="collapsedControl"] button::after,
    button[data-testid="stExpandSidebarButton"]::after,
    div[data-testid="stSidebarCollapsedControl"]::after,
    div[data-testid="collapsedControl"]::after {
        content: "☰" !important; color: #c6a87c !important; font-family: Tahoma, sans-serif !important;
        font-size: 28px !important; line-height: 1 !important; font-weight: 900 !important;
        display: block !important; background: transparent !important;
    }
    div[data-testid="stSidebarCollapsedControl"]:hover::after,
    div[data-testid="collapsedControl"]:hover::after,
    button[data-testid="stExpandSidebarButton"]:hover::after,
    [data-testid="stSidebarCollapsedControl"] button:hover::after,
    div[data-testid="stSidebarCollapsedControl"] button:hover::after,
    div[data-testid="collapsedControl"] button:hover::after { color: #ffd700 !important; }
    [data-testid="stFileUploaderDropzone"] {
        background-color: #121212 !important; border: 1px dashed #c6a87c !important; border-radius: 8px;
    }
    [data-testid="stFileUploaderDropzone"] * { color: #ffffff !important; }
    [data-testid="stFileUploaderDropzone"] button {
        background-color: #c6a87c !important; color: #000 !important; font-weight: bold !important;
    }
    [data-testid="stFileUploaderFile"] {
        background-color: #1a1a1a !important; border: 1px solid #444 !important; border-radius: 6px !important;
    }
    [data-testid="stFileUploaderFile"] * { color: #ffffff !important; }
    .stButton>button {
        background-color: #14151b !important; color: #ffffff !important;
        border: 1px solid #c6a87c !important; font-weight: bold !important; border-radius: 8px !important;
        transition: 0.25s !important; width: 100% !important;
        white-space: normal !important; overflow: visible !important; text-overflow: clip !important;
        height: auto !important; min-height: 44px !important; padding: 10px 14px !important; line-height: 1.7 !important;
    }
    .stButton>button p, .stButton>button div, .stButton>button span {
        white-space: normal !important; overflow: visible !important; text-overflow: clip !important; line-height: 1.7 !important;
    }
    .stButton>button:hover { background-color: #c6a87c !important; color: #000000 !important; }
    .stButton>button:hover p, .stButton>button:hover div, .stButton>button:hover span { color: #000000 !important; }
    button[kind="primary"], [data-testid="stBaseButton-primary"] {
        background-color: #c6a87c !important; color: #000000 !important; border: none !important;
        font-weight: bold !important; border-radius: 8px !important; width: 100%;
        white-space: normal !important; overflow: visible !important; text-overflow: clip !important;
        height: auto !important; line-height: 1.7 !important;
    }
    button[kind="primary"]:hover, [data-testid="stBaseButton-primary"]:hover { background-color: #ffd700 !important; }
    .stDownloadButton>button {
        background-color: #1a1a1a !important; color: #ffffff !important;
        border: 1px solid #c6a87c !important; border-radius: 8px !important; width: 100%;
    }
    [data-testid="stSidebar"] { background-color: #0e0e0e !important; border-left: 1px solid #222; }
    [data-testid="stSidebar"] * { color: #ffffff !important; }
</style>
"""

DIRECTION_TEMPLATE = """
<style>
    .stApp p, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6,
    .stApp div[data-testid="stMarkdownContainer"] p,
    [data-testid="stSidebar"] p, [data-testid="stSidebar"] label, [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3, [data-testid="stSidebar"] .stMarkdown p,
    [data-testid="stSidebar"] div[data-testid="stCaptionContainer"],
    .stApp label { direction: __DIR__ !important; text-align: __ALIGN__ !important; }
    .stTextArea textarea, .stTextInput input { unicode-bidi: plaintext !important; text-align: start !important; }
</style>
"""
st.markdown(BASE_CSS, unsafe_allow_html=True)
st.markdown(DIRECTION_TEMPLATE.replace("__DIR__", dir_).replace("__ALIGN__", align), unsafe_allow_html=True)

# ------------------------------------------
# SUPABASE
# ------------------------------------------
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
supabase = None
supabase_error = ""
if not SUPABASE_URL or not SUPABASE_KEY:
    supabase_error = "SUPABASE_URL or SUPABASE_KEY missing."
else:
    try:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception as e:
        supabase_error = f"{e}"

def hash_pw(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000).hex()

def get_user_by_email(email):
    if not supabase:
        return None
    try:
        res = supabase.table("app_users").select("*").eq("email", email.lower().strip()).limit(1).execute()
        return res.data[0] if res.data else None
    except Exception as e:
        st.session_state["db_last_error"] = f"Users fetch error: {e}"
        return None

def get_user_by_id(uid):
    if not supabase:
        return None
    try:
        res = supabase.table("app_users").select("*").eq("id", uid).limit(1).execute()
        return res.data[0] if res.data else None
    except Exception as e:
        st.session_state["db_last_error"] = f"User fetch error: {e}"
        return None

def create_user(email, password):
    email = email.lower().strip()
    existing = get_user_by_email(email)
    if existing:
        return None, "exists"
    salt = secrets.token_hex(16)
    ph = hash_pw(password, salt)
    uid = uuid.uuid4().hex[:12]
    admin_email = (os.environ.get("ADMIN_EMAIL") or "").strip().lower()
    is_admin = bool(admin_email and email == admin_email)
    plan = "admin" if is_admin else "free"
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        supabase.table("app_users").insert({
            "id": uid,
            "email": email,
            "password_hash": ph,
            "salt": salt,
            "plan": plan,
            "is_admin": is_admin,
            "created_at": now,
        }).execute()
        return get_user_by_id(uid), None
    except Exception as e:
        return None, f"db:{e}"

def login_user(email, password):
    user = get_user_by_email(email)
    if not user:
        return None
    ph = hash_pw(password, user.get("salt") or "")
    if ph != (user.get("password_hash") or ""):
        return None
    admin_email = (os.environ.get("ADMIN_EMAIL") or "").strip().lower()
    if admin_email and user.get("email") == admin_email and not user.get("is_admin"):
        try:
            supabase.table("app_users").update({"is_admin": True, "plan": "admin"}).eq("id", user["id"]).execute()
            user = get_user_by_id(user["id"])
        except Exception:
            pass
    return user

# ------------------------------------------
# PLAN CONFIG & LIMITS
# ------------------------------------------
DEFAULT_PLAN_CONFIG = {
    "price_single": "۸۰,۰۰۰ تومان",
    "price_student": "۱۴۹,۰۰۰ تومان / ماه",
    "price_teacher": "۳۴۹,۰۰۰ تومان / ماه",
    "card_number": "6037-XXXX-XXXX-XXXX",
    "admin_contact": "@your_admin_id",
    "free_daily": 2,
    "student_daily": 30,
    "teacher_daily": 100,
    "free_max_chars": 15000,
    "student_max_chars": 150000,
    "teacher_max_chars": 300000,
    "free_quiz_max": 5,
    "student_quiz_max": 30,
    "teacher_quiz_max": 30,
    "student_teacher_max": 20,
    "teacher_teacher_max": 30,
}

def get_plan_config():
    if "plan_config_cache" in st.session_state:
        return st.session_state["plan_config_cache"]
    cfg = dict(DEFAULT_PLAN_CONFIG)
    if supabase:
        try:
            res = supabase.table("app_settings").select("value").eq("key", "plan_config").limit(1).execute()
            if res.data and res.data[0].get("value"):
                stored = json.loads(res.data[0]["value"])
                if isinstance(stored, dict):
                    cfg.update(stored)
        except Exception as e:
            st.session_state["settings_error"] = str(e)
    st.session_state["plan_config_cache"] = cfg
    return cfg

def save_plan_config(cfg):
    if not supabase:
        return False
    try:
        supabase.table("app_settings").upsert({
            "key": "plan_config",
            "value": json.dumps(cfg, ensure_ascii=False)
        }).execute()
        st.session_state.pop("plan_config_cache", None)
        return True
    except Exception as e:
        st.session_state["db_last_error"] = f"Settings save error: {e}"
        return False

def build_limits(plan, is_admin, cfg):
    all_outputs = ["study_guide", "quiz", "flashcards", "worked", "plan7"]
    all_modes = ["Study Mode", "Teacher Mode", "General Mode"]
    if is_admin or plan == "admin":
        return {
            "daily": 10**9, "max_chars": 10**9, "quiz_max": 30,
            "allowed_outputs": all_outputs, "allowed_modes": all_modes,
            "teacher_mode": True, "teacher_max": 30, "is_admin": True,
        }
    if plan == "teacher":
        return {
            "daily": int(cfg.get("teacher_daily", 100)),
            "max_chars": int(cfg.get("teacher_max_chars", 300000)),
            "quiz_max": int(cfg.get("teacher_quiz_max", 30)),
            "allowed_outputs": all_outputs,
            "allowed_modes": all_modes,
            "teacher_mode": True,
            "teacher_max": int(cfg.get("teacher_teacher_max", 30)),
            "is_admin": False,
        }
    if plan == "student":
        return {
            "daily": int(cfg.get("student_daily", 30)),
            "max_chars": int(cfg.get("student_max_chars", 150000)),
            "quiz_max": int(cfg.get("student_quiz_max", 30)),
            "allowed_outputs": all_outputs,
            "allowed_modes": all_modes,
            "teacher_mode": True,
            "teacher_max": int(cfg.get("student_teacher_max", 20)),
            "is_admin": False,
        }
    return {
        "daily": int(cfg.get("free_daily", 2)),
        "max_chars": int(cfg.get("free_max_chars", 15000)),
        "quiz_max": int(cfg.get("free_quiz_max", 5)),
        "allowed_outputs": ["study_guide", "quiz"],
        "allowed_modes": ["Study Mode", "General Mode"],
        "teacher_mode": False,
        "teacher_max": 0,
        "is_admin": False,
    }

def plan_label(plan):
    return {
        "free": T("plan_free"),
        "student": T("plan_student"),
        "teacher": T("plan_teacher"),
        "admin": T("plan_admin"),
    }.get(plan, plan)

def allowed_q_options(max_q):
    base = (5, 10, 15, 20, 30)
    opts = [q for q in base if q <= max_q]
    if not opts:
        opts = [max(1, max_q)]
    return tuple(opts)

# ------------------------------------------
# USAGE LIMITS
# ------------------------------------------
def today_str():
    return datetime.date.today().strftime("%Y-%m-%d")

def yesterday_str():
    return (datetime.date.today() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")

def get_usage_today(user_id):
    if not supabase:
        return 0
    try:
        res = supabase.table("user_usage").select("analysis_count").eq("user_id", user_id).eq("date", today_str()).limit(1).execute()
        if res.data:
            return int(res.data[0].get("analysis_count") or 0)
    except Exception as e:
        st.session_state["db_last_error"] = f"Usage fetch error: {e}"
    return 0

def increment_usage(user_id, pages=0):
    if not supabase:
        return
    try:
        date = today_str()
        res = supabase.table("user_usage").select("id, analysis_count, pages_used").eq("user_id", user_id).eq("date", date).limit(1).execute()
        if res.data:
            row = res.data[0]
            supabase.table("user_usage").update({
                "analysis_count": int(row.get("analysis_count") or 0) + 1,
                "pages_used": int(row.get("pages_used") or 0) + int(pages),
            }).eq("id", row["id"]).execute()
        else:
            supabase.table("user_usage").insert({
                "user_id": user_id,
                "date": date,
                "analysis_count": 1,
                "pages_used": int(pages),
            }).execute()
    except Exception as e:
        st.session_state["db_last_error"] = f"Usage update error: {e}"

# ------------------------------------------
# HISTORY / MEMORY PER USER
# ------------------------------------------
def save_to_history(user_id, mode, content):
    if not supabase:
        return
    try:
        item_id = str(uuid.uuid4())[:8]
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        supabase.table("history").insert({
            "id": item_id, "mode": mode, "content": content, "timestamp": now, "user_id": user_id
        }).execute()
    except Exception as e:
        st.session_state["db_last_error"] = f"History Save Error: {e}"

def get_history(user_id):
    if not supabase:
        return []
    try:
        res = supabase.table("history").select("id, mode, timestamp").eq("user_id", user_id).order("timestamp", desc=True).limit(10).execute()
        return [(r["id"], r["mode"], r["timestamp"]) for r in res.data]
    except Exception as e:
        st.session_state["db_last_error"] = f"History Fetch Error: {e}"
        return []

def get_history_item(user_id, item_id):
    if not supabase:
        return None
    try:
        res = supabase.table("history").select("mode, content").eq("id", item_id).eq("user_id", user_id).execute()
        if res.data and len(res.data) > 0:
            return res.data[0]["mode"], res.data[0]["content"]
    except Exception as e:
        st.session_state["db_last_error"] = f"History Item Error: {e}"
    return None

def save_memory(user_id, summary_text):
    if not summary_text or not supabase:
        return
    try:
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        supabase.table("memory").insert({"summary": summary_text, "timestamp": now, "user_id": user_id}).execute()
        rows = supabase.table("memory").select("id").eq("user_id", user_id).order("id", desc=True).execute().data
        if len(rows) > 3:
            old_ids = [r["id"] for r in rows[3:]]
            supabase.table("memory").delete().in_("id", old_ids).execute()
    except Exception as e:
        st.session_state["db_last_error"] = f"Memory Save Error: {e}"

def get_memory_context(user_id):
    if not supabase:
        return ""
    try:
        rows = supabase.table("memory").select("summary").eq("user_id", user_id).order("id", desc=True).limit(3).execute().data
        if rows:
            return "\n".join([f"- {r['summary']}" for r in rows])
    except Exception as e:
        st.session_state["db_last_error"] = f"Memory Fetch Error: {e}"
    return ""

# ------------------------------------------
# PROGRESS PER USER
# ------------------------------------------
def ensure_local_progress(user_id):
    key = f"local_progress_{user_id}"
    if key not in st.session_state:
        st.session_state[key] = []
    return st.session_state[key]

def log_progress_event(user_id, event_type, xp, subject="", score=None, details=""):
    today = today_str()
    entry = {
        "date": today, "event_type": event_type, "xp": int(xp),
        "subject": subject or "General",
        "score": int(score) if score is not None else None,
        "details": details[:300],
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    if supabase:
        try:
            last_rows = supabase.table("user_progress").select("last_active, streak").eq("user_id", user_id).order("id", desc=True).limit(1).execute().data
            streak = 1
            if last_rows:
                last_active = last_rows[0].get("last_active")
                prev_streak = int(last_rows[0].get("streak") or 1)
                if last_active == today:
                    streak = prev_streak
                elif last_active == yesterday_str():
                    streak = prev_streak + 1
                else:
                    streak = 1
            supabase.table("user_progress").insert({
                "user_id": user_id, "date": today, "xp": int(xp),
                "analyses": 1 if event_type in ("analysis", "teacher_analysis") else 0,
                "quizzes": 1 if event_type == "quiz_score" else 0,
                "score_sum": int(score) if score is not None else 0,
                "streak": streak, "last_active": today,
                "subject": entry["subject"], "event_type": event_type, "details": entry["details"],
            }).execute()
            return True
        except Exception as e:
            st.session_state["db_last_error"] = f"Progress table error: {e}"
    ensure_local_progress(user_id).append(entry)
    return False

def get_dashboard_data(user_id):
    events = []
    if supabase:
        try:
            rows = supabase.table("user_progress").select("*").eq("user_id", user_id).order("id", desc=True).limit(200).execute().data
            if rows:
                for r in rows:
                    events.append({
                        "date": r.get("date") or "", "event_type": r.get("event_type") or "",
                        "xp": int(r.get("xp") or 0), "subject": r.get("subject") or "General",
                        "score": r.get("score_sum"), "details": r.get("details") or "",
                        "streak": int(r.get("streak") or 0),
                        "is_quiz": int(r.get("quizzes") or 0) > 0,
                        "is_analysis": int(r.get("analyses") or 0) > 0,
                    })
                dates = sorted(set(e["date"] for e in events if e["date"]), reverse=True)
                streak = 0
                if dates:
                    cur = datetime.date.today()
                    dset = set(dates)
                    if today_str() in dset or yesterday_str() in dset:
                        if yesterday_str() in dset and today_str() not in dset:
                            cur = datetime.date.today() - datetime.timedelta(days=1)
                        while cur.strftime("%Y-%m-%d") in dset:
                            streak += 1
                            cur -= datetime.timedelta(days=1)
                return {
                    "events": events, "streak": streak,
                    "total_xp": sum(e["xp"] for e in events),
                    "analyses": sum(1 for e in events if e["is_analysis"]),
                    "quizzes": sum(1 for e in events if e["is_quiz"]),
                    "scores": [e["score"] for e in events if e["is_quiz"] and e["score"] is not None],
                }
        except Exception as e:
            st.session_state["db_last_error"] = f"Progress fetch error: {e}"
    events = list(ensure_local_progress(user_id))
    hist = get_history(user_id)
    hist_count = len(hist)
    dates = sorted(set(e["date"] for e in events), reverse=True)
    streak = 0
    if dates:
        cur = datetime.date.today()
        dset = set(dates)
        while cur.strftime("%Y-%m-%d") in dset:
            streak += 1
            cur -= datetime.timedelta(days=1)
    return {
        "events": events, "streak": streak,
        "total_xp": sum(e["xp"] for e in events) + hist_count * 50,
        "analyses": len(events) + hist_count,
        "quizzes": sum(1 for e in events if e["event_type"] == "quiz_score"),
        "scores": [e["score"] for e in events if e["score"] is not None],
    }

# ------------------------------------------
# CHUNKING
# ------------------------------------------
def chunk_text(text, max_chars=11000, overlap_chars=400):
    paragraphs = [p.strip() for p in text.split('\n') if p.strip()]
    chunks = []
    current = ""
    for p in paragraphs:
        if len(current) + len(p) + 1 <= max_chars:
            current = (current + "\n" + p).strip()
        else:
            if current:
                chunks.append(current)
            if len(p) > max_chars:
                for j in range(0, len(p), max_chars - overlap_chars):
                    part = p[j:j + max_chars].strip()
                    if part:
                        chunks.append(part)
                current = ""
            else:
                tail = current[-overlap_chars:] if len(current) > overlap_chars else ""
                current = (tail + "\n" + p).strip() if tail else p
    if current:
        chunks.append(current)
    return chunks

def pick_even_chunks(chunks, count):
    if count >= len(chunks):
        return chunks
    if count <= 1:
        return [chunks[0]]
    idxs = [round(i * (len(chunks) - 1) / (count - 1)) for i in range(count)]
    seen = set()
    out = []
    for idx in idxs:
        if idx not in seen:
            seen.add(idx)
            out.append(chunks[idx])
    return out

# ------------------------------------------
# DARK HTML WRAPPER
# ------------------------------------------
WRAP_TEMPLATE = """<!DOCTYPE html>
<html lang="__LANG__" dir="__DIR__">
<head>
<meta charset="UTF-8">
<title>__TITLE__</title>
<style>
    body {
        background-color: #0a0b10; color: #ffffff !important; font-family: Tahoma, sans-serif;
        padding: 22px; line-height: 1.9; direction: __DIR__; text-align: __ALIGN__; margin: 0;
    }
    p, span, li, td, th, blockquote, div { color: #ffffff !important; }
    h1, h2, h3, h4 { color: #c6a87c !important; border-bottom: 1px solid #333; padding-bottom: 6px; margin-top: 22px; }
    strong, b { color: #ffd700 !important; }
    ul, ol { padding-inline-start: 25px; }
    li { margin-bottom: 8px; }
    details { margin-bottom: 15px; background: #1a1a1a; padding: 12px; border-radius: 8px; border: 1px solid #333; }
    summary { color: gold; cursor: pointer; font-weight: bold; }
    code { background-color: #1a1a1a; color: #ffd700; padding: 2px 6px; border-radius: 4px; }
    .exam-header { border: 2px solid #c6a87c; border-radius: 10px; padding: 15px; margin-bottom: 20px; background: #121212; }
    .flash-card { background: #15161c; border: 1px solid #c6a87c; border-radius: 12px; padding: 16px; margin-bottom: 14px; }
    @media print {
        body { background: #ffffff !important; color: #000000 !important; }
        p, span, li, h1, h2, h3, strong { color: #000000 !important; }
        .exam-header { border-color: #000; }
    }
</style>
</head>
<body>
    <h1 style="text-align:center; color:#c6a87c;">🏛️ __TITLE__</h1>
    __BODY__
</body>
</html>"""

def wrap_dark_html(body_content, title, lang="fa"):
    d = "rtl" if lang == "fa" else "ltr"
    a = "right" if lang == "fa" else "left"
    return (WRAP_TEMPLATE
        .replace("__LANG__", lang).replace("__DIR__", d).replace("__ALIGN__", a)
        .replace("__TITLE__", title).replace("__BODY__", body_content))

def md_to_dark_html(md_text, title="Philo-AI", lang="fa"):
    html_body = markdown.markdown(md_text, extensions=['extra', 'nl2br', 'sane_lists'])
    return wrap_dark_html(html_body, title=title, lang=lang)

# ------------------------------------------
# PROMPTS
# ------------------------------------------
def resolve_level(level_choice, detected_lang):
    if level_choice and level_choice != "auto":
        return level_choice
    return "highschool" if detected_lang == "fa" else "university"

def level_labels(out_lang, level):
    if out_lang == "fa":
        if level == "highschool":
            return {"role": "مدرس کنکور و دبیرستان", "summary": "۱. خلاصه مفهومی و ساده‌شده", "defs": "۲. تعاریف کلیدی و نکات امتحانی/کنکوری", "traps": "۳. سه تله تستی مهم (Konkur Traps)", "mnemonic": "۴. شگرد حفظی (Mnemonic)", "quiz": "۵. آزمونک سریع (Quick Quiz)", "option": "گزینه"}
        if level == "university":
            return {"role": "استاد دانشگاه و مدرس آکادمیک", "summary": "۱. خلاصه علمی و ساختارمند", "defs": "۲. مفاهیم، تعاریف و نکات کلیدی امتحانی", "traps": "۳. اشتباهات رایج مفهومی و تله‌های امتحانی", "mnemonic": "۴. جمع‌بندی سریع برای مرور", "quiz": "۵. سؤالات مروری سریع (Quick Quiz)", "option": "گزینه"}
        if level == "tech":
            return {"role": "مهندس ارشد و مدرس فنی", "summary": "۱. خلاصه فنی و کاربردی", "defs": "۲. مفاهیم، APIها و نکات کلیدی", "traps": "۳. خطاهای رایج، باگ‌ها و Pitfalls", "mnemonic": "۴. قاعده سرانگشتی (Rule of Thumb)", "quiz": "۵. سؤالات سریع فنی (Quick Quiz)", "option": "گزینه"}
        return {"role": "مدرس فلسفه و علوم انسانی", "summary": "۱. خلاصه و تز اصلی", "defs": "۲. مفاهیم و اصطلاحات کلیدی", "traps": "۳. سوءبرداشت‌ها و تناقض‌های رایج", "mnemonic": "۴. چارچوب ذهنی برای یادسپاری", "quiz": "۵. پرسش‌های مروری سریع", "option": "گزینه"}
    else:
        if level == "highschool":
            return {"role": "high-school / Konkur tutor", "summary": "1. Simplified Concept Summary", "defs": "2. Key Definitions & Exam Points", "traps": "3. Three Common Exam Traps", "mnemonic": "4. Memory Trick (Mnemonic)", "quiz": "5. Quick Quiz", "option": "Option"}
        if level == "university":
            return {"role": "university professor and academic tutor", "summary": "1. Structured Academic Summary", "defs": "2. Key Concepts, Definitions & Exam Points", "traps": "3. Common Misconceptions & Exam Traps", "mnemonic": "4. Quick Review Takeaway", "quiz": "5. Quick Review Quiz", "option": "Option"}
        if level == "tech":
            return {"role": "senior engineer and technical mentor", "summary": "1. Technical Summary", "defs": "2. Key Concepts, APIs & Core Rules", "traps": "3. Common Pitfalls & Debugging Traps", "mnemonic": "4. Rule of Thumb", "quiz": "5. Quick Technical Quiz", "option": "Option"}
        return {"role": "philosophy & humanities professor", "summary": "1. Core Thesis & Summary", "defs": "2. Key Concepts & Terms", "traps": "3. Common Misreadings & Contradictions", "mnemonic": "4. Mental Framework", "quiz": "5. Quick Review Questions", "option": "Option"}

def build_study_prompt(out_lang, part_index, part_total, quiz_count, level):
    h = level_labels(out_lang, level)
    ln = lang_name(out_lang)
    role = h["role"]
    opt = h["option"]
    ex_opts = (
        '<div style="display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 15px;">'
        f'<div style="border: 2px solid #555; padding: 10px 15px; border-radius: 8px; flex: 1; min-width: 120px; text-align: center;">{opt} 1: [text]</div>'
        f'<div style="border: 2px solid #555; padding: 10px 15px; border-radius: 8px; flex: 1; min-width: 120px; text-align: center;">{opt} 2: [text]</div>'
        f'<div style="border: 2px solid #555; padding: 10px 15px; border-radius: 8px; flex: 1; min-width: 120px; text-align: center;">{opt} 3: [text]</div>'
        f'<div style="border: 2px solid #555; padding: 10px 15px; border-radius: 8px; flex: 1; min-width: 120px; text-align: center;">{opt} 4: [text]</div>'
        '</div>.'
    )
    ex_det = (
        '<details><summary style="cursor: pointer; color: gold;">Show Correct Answer</summary>'
        '<p>Correct Answer: <span style="color: #4CAF50; font-weight: bold;">(correct option text)</span></p>'
        '<p>Wrong Options: <span style="color: #F44336;">(wrong options)</span></p></details>.'
    )
    strict_note = (
        "CRITICAL LANGUAGE RULE: Write ALL output text, headings, bullets, and explanations strictly in fluent Persian (فارسی روان). Even if the source text contains English scientific terms/acronyms (like DNA, RNA, mRNA, introns, exons), translate and explain everything in Persian."
        if out_lang == "fa" else
        "CRITICAL LANGUAGE RULE: Write ALL output strictly in fluent English."
    )
    return (
        f"You are a brilliant, no-nonsense {role}. Simplify the text into fluent {ln} for the target level. "
        f"CRITICAL: This is part {part_index} of {part_total}. Analyze ONLY this part. {strict_note}\n"
        f"Use HTML with sections: <h3>{h['summary']}</h3>, <h3>{h['defs']}</h3>, <h3>{h['traps']}</h3>, "
        f"<h3>{h['mnemonic']}</h3>, <h3>{h['quiz']}</h3> (exactly {quiz_count} MCQs, 4 options).\n"
        "NO LATEX. NO MARKDOWN TABLES. NO JSON. Raw valid HTML tags only, no ```html fences.\n"
        f"Options grid example: {ex_opts} Details example: {ex_det}"
    )

def build_quiz_json_prompt(out_lang, part_index, part_total, quiz_count, level, avoid_stems=None):
    ln = lang_name(out_lang)
    lvl_desc = {
        "highschool": "high-school/Konkur conceptual level",
        "university": "university/college conceptual level",
        "tech": "technical/engineering practical and conceptual level",
        "philosophy": "philosophy/humanities analytical level",
    }.get(level, "academic conceptual level")
    avoid_str = ""
    if avoid_stems:
        avoid_list = "\n".join([f"- {s}" for s in avoid_stems[:30]])
        avoid_str = f"\nDO NOT repeat or paraphrase any of these already-generated question stems:\n{avoid_list}\n"
    strict_note = (
        "Write ALL question text, options, and explanation strictly in fluent Persian (فارسی روان). Do not switch to English even if source has English acronyms."
        if out_lang == "fa" else
        "Write ALL question text, options, and explanation strictly in fluent English."
    )
    return f"""You are a strict exam generator. Based ONLY on the provided text (part {part_index} of {part_total}), create exactly {quiz_count} high-quality multiple-choice questions at {lvl_desc} in fluent {ln}.
{strict_note}
Return ONLY a valid JSON object (no markdown fences, no commentary, no HTML) with this exact schema:
{{
  "questions": [
    {{
      "question": "Question text in {ln} without numbering",
      "options": ["Option A text", "Option B text", "Option C text", "Option D text"],
      "correct": 0,
      "explanation": "Short explanation in {ln} why the correct option is right and others wrong"
    }}
  ]
}}
CRITICAL RULES:
- "options" MUST have exactly 4 clean strings (do NOT prefix with "Option 1:" or "گزینه ۱:").
- "correct" MUST be an integer 0, 1, 2, or 3 (0-based index of the correct option).
- Make questions conceptual, distinct, and non-repetitive.
- Output ONLY the raw JSON object.{avoid_str}"""

def build_flashcards_prompt(out_lang, part_index, part_total):
    if out_lang == "fa":
        return f"""از بخش {part_index} از {part_total}، دقیقاً ۸ فلش‌کارت کلیدی و امتحانی بساز.
CRITICAL: کل خروجی، سؤال‌ها، پاسخ‌ها و عنوان‌ها MUST کاملاً به زبان فارسی روان باشد؛ حتی اگر متن مبدأ اصطلاحات انگلیسی مثل DNA/RNA دارد، توضیح‌ها را فارسی بنویس.
فقط HTML خالص تولید کن (بدون ```html). هر کارت دقیقاً به این شکل:
<div class="flash-card"><h4>پرسش: ...</h4><details><summary>نمایش پاسخ</summary><p>پاسخ: ...</p></details></div>
شامل تعاریف کلیدی، فرمول‌ها (بدون LaTeX؛ از θ، π، √، ^ استفاده کن) و تله‌های رایج. پاسخ‌ها کوتاه و دقیق باشند."""
    return f"""Create 8 high-yield flashcards from part {part_index} of {part_total} in fluent English.
Output raw HTML only (no ```html fences). Each card as:
<div class="flash-card"><h4>Q: ...</h4><details><summary>Show Answer</summary><p>A: ...</p></details></div>
Include key definitions, formulas (no LaTeX, use Unicode θ, π, √, ^), and common traps. Keep answers concise."""

def build_worked_prompt(out_lang, part_index, part_total):
    if out_lang == "fa":
        return f"""تو یک مدرس نخبه حل مسئله هستی. برای بخش {part_index} از {part_total}، خروجی را کاملاً به زبان فارسی روان بنویس (حتی اگر متن منبع اصطلاح انگلیسی دارد):
<h3>۱. مفاهیم اصلی استفاده‌شده</h3>
<h3>۲. سه مثال حل‌شده گام‌به‌گام</h3> (صورت مسئله، استدلال مرحله‌به‌مرحله، پاسخ نهایی)
<h3>۳. اشتباهات رایج و اصلاح آن‌ها</h3>
<h3>۴. دو تمرین برای حل با پاسخ مخفی</h3> (با استفاده از <details><summary>نمایش راه‌حل</summary>...</details>)
بدون LaTeX، بدون جدول مارک‌داون، فقط تگ‌های HTML خالص (بدون ```html)."""
    return f"""You are an elite problem-solving tutor. For part {part_index} of {part_total}, write in fluent English:
<h3>1. Core Concepts Used</h3>
<h3>2. 3 Worked Step-by-Step Examples</h3> (problem statement, step-by-step reasoning, final answer)
<h3>3. Common Mistakes & Fixes</h3>
<h3>4. 2 Practice Problems with Hidden Solutions</h3> (use <details><summary>Show Solution</summary>...</details>)
NO LATEX, no markdown tables, raw HTML tags only (no ```html)."""

def build_plan7_prompt(out_lang, part_index, part_total):
    if out_lang == "fa":
        return f"""یک برنامه مطالعه فشرده و دقیق ۷ روزه بر اساس بخش {part_index} از {part_total} بنویس.
CRITICAL: تمام خروجی، تیترها، روزها و توضیحات MUST کاملاً به زبان فارسی روان باشد؛ حتی اگر متن منبع اصطلاحات انگلیسی مثل DNA، RNA، introns یا exons دارد، توضیحات و برنامه را کامل فارسی بنویس و نام روزها را «روز ۱» تا «روز ۷» بگذار.
ساختار: HTML خالص (بدون ```html). برای هر روز با <ul><li> تقسیم ۴۵ دقیقه‌ای (مرور، یادآوری فعال، آزمونک، نقاط ضعف) را بیاور. جدول و LaTeX ممنوع."""
    return f"""Create a tight 7-day study plan based on part {part_index} of {part_total} in fluent English.
Output raw HTML only (no ```html fences). Use <ul><li> per day (Day 1..Day 7), daily 45-min breakdown: review, active recall, quiz, weak points. No tables, no LaTeX."""

def build_teacher_prompt(out_lang, part_index, part_total, q_count, difficulty, lesson_plan, rubric, print_header, level):
    ln = lang_name(out_lang)
    role = "university professor and exam designer" if level == "university" else "expert Iranian exam designer"
    extras = []
    if print_header:
        extras.append("Start with an HTML <div class='exam-header'> block containing student name, class, date, duration, and total score fields.")
    if lesson_plan:
        extras.append("At the end add '<h2>Lesson Plan (45 min)</h2>' with minute-by-minute breakdown using <ul><li>.")
    if rubric:
        extras.append("At the end add '<h2>Grading Rubric & Time Allocation</h2>' with points per question and difficulty tag.")
    extras_str = " ".join(extras)
    strict_note = (
        "Write ALL questions, options, answer key, lesson plan, and rubric strictly in fluent Persian (فارسی روان)."
        if out_lang == "fa" else
        "Write ALL content strictly in fluent English."
    )
    return f"""You are an {role}. Based on part {part_index} of {part_total}, generate exactly {q_count} high-level {difficulty} multiple-choice questions (4 options) in fluent {ln}.
{strict_note}
Include misconceptions as distractors. End with a detailed Answer Key explaining why correct is right and distractors wrong.
Format in Markdown (NEVER Markdown tables). {extras_str}"""

def build_general_text_prompt(out_lang, part_index, part_total):
    strict_note = (
        "Respond ENTIRELY in fluent Persian (فارسی روان). Even if the text has English terms, explain in Persian."
        if out_lang == "fa" else
        "Respond ENTIRELY in fluent English."
    )
    return f"""You are a world-class text analyst. {strict_note}
Based on part {part_index} of {part_total} (which can be an article, essay, book chapter, academic paper, philosophy text, or any non-textbook text), write a deep structured Markdown analysis with 5 sections:
1. Main Thesis & Core Problem
2. Key Concepts & Terms
3. Arguments, Claims & Structure
4. Critical Analysis, Contradictions & Context
5. Three Reflective Questions
Keep it dense, sharp, and non-generic."""

# ------------------------------------------
# QUIZ JSON PARSER
# ------------------------------------------
def clean_option_text(s):
    s = str(s).strip()
    s = re.sub(r'^(گزینه|Option|Choice|گزینهٔ)\s*\d+\s*[:：.\-–]\s*', '', s, flags=re.I).strip()
    return s

def _parse_correct_index(corr, opts_clean):
    if isinstance(corr, bool):
        return 0
    if isinstance(corr, int):
        return corr if 0 <= corr <= 3 else (corr - 1 if 1 <= corr <= 4 else 0)
    if isinstance(corr, str):
        c = corr.strip().lower()
        if c in ("a", "option a", "choice a"):
            return 0
        if c in ("b", "option b", "choice b"):
            return 1
        if c in ("c", "option c", "choice c"):
            return 2
        if c in ("d", "option d", "choice d"):
            return 3
        if c in ("1", "گزینه 1", "گزینه ۱", "option 1"):
            return 0
        if c in ("2", "گزینه 2", "گزینه ۲", "option 2"):
            return 1
        if c in ("3", "گزینه 3", "گزینه ۳", "option 3"):
            return 2
        if c in ("4", "گزینه 4", "گزینه ۴", "option 4"):
            return 3
        for idx, o in enumerate(opts_clean):
            if c == o.lower():
                return idx
        digits = re.sub(r'[^0-9]', '', c)
        if digits:
            num = int(digits)
            if 0 <= num <= 3:
                return num
            if 1 <= num <= 4:
                return num - 1
    return 0

def parse_questions_json(raw_text):
    if not raw_text:
        return []
    txt = re.sub(r'```json\s*', '', raw_text, flags=re.I)
    txt = re.sub(r'```', '', txt).strip()
    data = None
    start_obj = txt.find('{')
    start_arr = txt.find('[')
    candidates = []
    if start_obj != -1:
        end_obj = txt.rfind('}')
        if end_obj > start_obj:
            candidates.append(txt[start_obj:end_obj+1])
    if start_arr != -1:
        end_arr = txt.rfind(']')
        if end_arr > start_arr:
            candidates.append(txt[start_arr:end_arr+1])
    for cand in candidates:
        for attempt in (cand, re.sub(r',\s*([}\]])', r'\1', cand)):
            try:
                data = json.loads(attempt)
                if data:
                    break
            except Exception:
                continue
        if data:
            break
    if not data:
        blocks = re.findall(r'\{[^{}]*"question"[^{}]*"options"[\s\S]*?\}', txt)
        qlist_raw = []
        for b in blocks:
            try:
                qlist_raw.append(json.loads(re.sub(r',\s*([}\]])', r'\1', b)))
            except Exception:
                continue
        data = {"questions": qlist_raw}
    if isinstance(data, list):
        qlist = data
    elif isinstance(data, dict):
        qlist = data.get("questions") or data.get("items") or data.get("mcqs") or []
    else:
        qlist = []
    if not isinstance(qlist, list):
        return []
    cleaned = []
    for item in qlist:
        if not isinstance(item, dict):
            continue
        q_text = str(item.get("question") or item.get("q") or "").strip()
        opts = item.get("options") or item.get("choices") or item.get("answers") or []
        if isinstance(opts, dict):
            opts = [opts[k] for k in sorted(opts.keys())]
        if not q_text or not isinstance(opts, list) or len(opts) < 4:
            continue
        opts_clean = [clean_option_text(o) for o in opts[:4]]
        if any(not o for o in opts_clean):
            continue
        corr_raw = item.get("correct", item.get("answer", item.get("correct_index", 0)))
        corr_idx = _parse_correct_index(corr_raw, opts_clean)
        expl = str(item.get("explanation") or item.get("why") or "").strip()
        cleaned.append({
            "question": q_text,
            "options": opts_clean,
            "correct": corr_idx,
            "explanation": expl,
        })
    return cleaned

def dedupe_questions(qlist):
    seen = set()
    out = []
    for q in qlist:
        key = re.sub(r'\s+', ' ', q["question"].strip().lower())[:120]
        if key in seen:
            continue
        seen.add(key)
        out.append(q)
    return out

# ------------------------------------------
# AUTH UI
# ------------------------------------------
if supabase_error:
    st.title("🏛️ Philo-AI")
    dark_box(f"⚠️ {T('db_error')}: {supabase_error}", border_color="#F44336")
    st.stop()

if "user" not in st.session_state:
    st.title("🏛️ Philo-AI")
    st.markdown(f"<h4 style='text-align:center; color:#8a8d96;'>{T('auth_welcome')}</h4>", unsafe_allow_html=True)
    auth_mode = st.radio("", ["login", "signup"], format_func=lambda x: T("auth_login") if x == "login" else T("auth_signup"), horizontal=True)
    email_in = st.text_input(T("auth_email"), key="auth_email_in")
    pw_in = st.text_input(T("auth_password"), type="password", key="auth_pw_in")
    pw2_in = ""
    if auth_mode == "signup":
        pw2_in = st.text_input(T("auth_password2"), type="password", key="auth_pw2_in")
    if auth_mode == "login":
        if st.button(T("auth_login_btn"), type="primary"):
            if not email_in.strip() or not pw_in:
                dark_box(T("auth_fill"), border_color="#ffd700")
            else:
                u = login_user(email_in, pw_in)
                if u:
                    st.session_state["user"] = u
                    st.rerun()
                else:
                    dark_box(T("auth_wrong"), border_color="#F44336")
    else:
        if st.button(T("auth_signup_btn"), type="primary"):
            if not email_in.strip() or not pw_in or not pw2_in:
                dark_box(T("auth_fill"), border_color="#ffd700")
            elif len(pw_in) < 4:
                dark_box(T("auth_min_pw"), border_color="#ffd700")
            elif pw_in != pw2_in:
                dark_box(T("auth_pw_mismatch"), border_color="#ffd700")
            else:
                u, err = create_user(email_in, pw_in)
                if u:
                    st.session_state["user"] = u
                    st.rerun()
                elif err == "exists":
                    dark_box(T("auth_exists"), border_color="#F44336")
                else:
                    dark_box(f"❌ {err}", border_color="#F44336")
    st.stop()

# refresh user from DB
fresh_user = get_user_by_id(st.session_state["user"]["id"])
if not fresh_user:
    del st.session_state["user"]
    st.rerun()
st.session_state["user"] = fresh_user
user = fresh_user
user_id = user["id"]
plan = user.get("plan") or "free"
is_admin = bool(user.get("is_admin"))

cfg = get_plan_config()
limits = build_limits(plan, is_admin, cfg)

# ------------------------------------------
# SIDEBAR
# ------------------------------------------
st.sidebar.markdown(T("sidebar_account"))
plan_name = plan_label("admin" if is_admin else plan)
st.sidebar.markdown(
    f"<div style='background:#1a1a1a; color:#c6a87c; border:1px solid #c6a87c; border-radius:8px; padding:8px; text-align:center; font-weight:bold; direction:{dir_};'>{user.get('email','')}<br>{plan_name}</div>",
    unsafe_allow_html=True
)
if st.sidebar.button(T("logout_btn"), key="logout_btn"):
    del st.session_state["user"]
    st.rerun()

nav_options = ["workbench", "dashboard", "plans"]
if is_admin:
    nav_options.append("admin")
page_view = st.sidebar.radio(
    "🧭",
    nav_options,
    format_func=lambda x: {
        "workbench": T("nav_workbench"),
        "dashboard": T("nav_dashboard"),
        "plans": T("nav_plans"),
        "admin": T("nav_admin"),
    }.get(x, x)
)

mode = "Study Mode"
level_choice = "auto"
out_lang_choice = "auto"

if page_view == "workbench":
    mode_options = limits["allowed_modes"]
    mode = st.sidebar.radio(
        T("mode_label"),
        mode_options,
        format_func=lambda x: MODE_DISPLAY[ui_lang].get(x, x)
    )
    level_choice = st.sidebar.selectbox(
        T("level_label"),
        options=["auto", "highschool", "university", "tech", "philosophy"],
        format_func=lambda x: LEVEL_DISPLAY[ui_lang][x],
        index=0,
        key="level_choice"
    )
    out_lang_choice = st.sidebar.selectbox(
        T("output_lang_label"),
        options=["auto", "en", "fa"],
        format_func=lambda x: {"auto": T("out_auto"), "en": T("out_en"), "fa": T("out_fa")}[x],
        index=0,
        key="out_lang_choice"
    )
    st.sidebar.markdown("---")
    st.sidebar.markdown(T("history_title"))
    if "selected_history_id" in st.session_state:
        if st.sidebar.button(T("side_back_btn"), type="primary", key="side_back_btn"):
            del st.session_state.selected_history_id
            st.rerun()
    history_items = get_history(user_id)
    if not history_items:
        st.sidebar.markdown(
            f"<div style='background:#1a1a1a; color:#cccccc; border:1px solid #333; border-radius:8px; padding:8px; text-align:{align}; direction:{dir_};'>{T('no_history')}</div>",
            unsafe_allow_html=True
        )
    else:
        for item in history_items:
            item_id, item_mode, item_time = item
            mode_disp = MODE_DISPLAY[ui_lang].get(item_mode, item_mode)
            is_selected = st.session_state.get("selected_history_id") == item_id
            prefix = "✅ " if is_selected else "🔹 "
            if st.sidebar.button(f"{prefix}{mode_disp} - {item_time}", key=item_id):
                if is_selected:
                    del st.session_state.selected_history_id
                else:
                    st.session_state.selected_history_id = item_id
                st.rerun()

# ------------------------------------------
# DASHBOARD
# ------------------------------------------
if page_view == "dashboard":
    st.title("🏛️ Philo-AI | " + T("dash_title"))
    data = get_dashboard_data(user_id)
    total_xp = data["total_xp"]
    level = 1 + total_xp // 200
    streak = data["streak"]
    scores = data["scores"]
    avg_score = round(sum(scores) / len(scores), 1) if scores else 0

    today = today_str()
    xp_today = sum(e["xp"] for e in data["events"] if e.get("date") == today)
    daily_goal = 150
    goal_pct = min(1.0, xp_today / daily_goal) if daily_goal else 0

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric(T("dash_streak"), f"{streak} {T('dash_days')}")
    c2.metric(T("dash_xp"), total_xp)
    c3.metric(T("dash_level"), level)
    c4.metric(T("dash_analyses"), data["analyses"])
    c5.metric(T("dash_avg_score"), f"{avg_score}%")

    st.markdown("---")
    st.markdown(f"#### {T('dash_daily_goal')} ({xp_today}/{daily_goal} XP)")
    st.progress(goal_pct)

    st.markdown(f"#### {T('dash_last7')}")
    days = [datetime.date.today() - datetime.timedelta(days=i) for i in range(6, -1, -1)]
    day_xp = {}
    for d in days:
        ds = d.strftime("%Y-%m-%d")
        day_xp[ds] = sum(e["xp"] for e in data["events"] if e.get("date") == ds)
    max_xp = max(day_xp.values()) or 1
    bars_html = "<div style='display:flex; gap:10px; align-items:flex-end; height:140px; direction:ltr; padding:10px; background:#121212; border:1px solid #333; border-radius:10px;'>"
    for d in days:
        ds = d.strftime("%Y-%m-%d")
        val = day_xp[ds]
        h = int((val / max_xp) * 100)
        label = d.strftime("%m/%d")
        bars_html += (
            f"<div style='flex:1; text-align:center; color:#fff; font-family:Tahoma;'>"
            f"<div style='font-size:11px; color:#c6a87c; margin-bottom:4px;'>{val}</div>"
            f"<div style='height:{max(6,h)}px; background:linear-gradient(180deg,#ffd700,#c6a87c); border-radius:6px 6px 0 0;'></div>"
            f"<div style='font-size:11px; margin-top:4px;'>{label}</div></div>"
        )
    bars_html += "</div>"
    st.markdown(bars_html, unsafe_allow_html=True)

    st.markdown(f"#### {T('dash_badges')}")
    badges = []
    if total_xp >= 50 or data["analyses"] >= 1:
        badges.append(T("badge_1"))
    if streak >= 3:
        badges.append(T("badge_2"))
    if total_xp >= 500:
        badges.append(T("badge_3"))
    if data["quizzes"] >= 3:
        badges.append(T("badge_4"))
    if level >= 5:
        badges.append(T("badge_5"))
    if not badges:
        badges = ["—"]
    dark_box(" &nbsp; ".join([f"<span style='border:1px solid #c6a87c; padding:6px 12px; border-radius:20px; margin:4px; display:inline-block;'>{b}</span>" for b in badges]))

    st.markdown(f"#### {T('dash_subjects')}")
    subj_xp = {}
    for e in data["events"]:
        s = e.get("subject") or "General"
        subj_xp[s] = subj_xp.get(s, 0) + int(e.get("xp") or 0)
    if not subj_xp:
        dark_box(T("dash_no_subjects"))
    else:
        max_s = max(subj_xp.values()) or 1
        for s, xp_val in sorted(subj_xp.items(), key=lambda x: -x[1])[:8]:
            pct = min(1.0, xp_val / max_s)
            st.markdown(f"<div style='color:#c6a87c; font-weight:bold; direction:{dir_};'>{s} — {xp_val} XP</div>", unsafe_allow_html=True)
            st.progress(pct)

    st.markdown(f"#### {T('dash_recent')}")
    events = sorted(data["events"], key=lambda x: x.get("timestamp", x.get("date", "")), reverse=True)[:12]
    if not events:
        dark_box(T("dash_no_log"))
    else:
        rows_html = ""
        for e in events:
            rows_html += (
                f"<div style='border-bottom:1px solid #222; padding:8px 0; direction:{dir_}; text-align:{align};'>"
                f"<strong>{e.get('event_type','')}</strong> | {e.get('subject','')} | +{e.get('xp',0)} XP | {e.get('date','')}"
                f"</div>"
            )
        dark_box(rows_html)
    st.caption(T("dash_hint_refresh"))
    st.stop()

# ------------------------------------------
# PLANS PAGE
# ------------------------------------------
if page_view == "plans":
    st.title("🏛️ " + T("plans_title"))
    dark_box(T("plans_current", plan=plan_label("admin" if is_admin else plan)))
    c1, c2, c3 = st.columns(3)
    with c1:
        dark_box(T("plan_feat_free"), border_color="#555")
    with c2:
        dark_box(T("plan_feat_student") + f"<br><strong>{cfg.get('price_student','')}</strong>", border_color="#c6a87c")
    with c3:
        dark_box(T("plan_feat_teacher") + f"<br><strong>{cfg.get('price_teacher','')}</strong>", border_color="#ffd700")
    dark_box(T("plans_single", price=cfg.get("price_single", "")))
    dark_box(T("plans_card_info", card=cfg.get("card_number", ""), contact=cfg.get("admin_contact", "")))
    st.markdown("### " + T("plans_upgrade_title"))
    target_plan = st.selectbox(T("plans_select_plan"), ["student", "teacher"], format_func=lambda x: plan_label(x))
    if st.button(T("plans_request_btn"), type="primary"):
        try:
            supabase.table("upgrade_requests").insert({
                "user_id": user_id,
                "email": user.get("email", ""),
                "plan": target_plan,
                "status": "pending",
                "created_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }).execute()
            dark_box(T("plans_request_sent"), border_color="#4CAF50")
        except Exception as e:
            dark_box(f"❌ {e}", border_color="#F44336")
    st.stop()

# ------------------------------------------
# ADMIN PAGE
# ------------------------------------------
if page_view == "admin":
    if not is_admin:
        dark_box(T("admin_denied"), border_color="#F44336")
        st.stop()
    st.title("🏛️ " + T("admin_title"))
    tab1, tab2, tab3 = st.tabs([T("admin_req_tab"), T("admin_users_tab"), T("admin_settings_tab")])

    with tab1:
        try:
            reqs = supabase.table("upgrade_requests").select("*").order("id", desc=True).limit(50).execute().data
        except Exception as e:
            reqs = []
            dark_box(f"❌ {e}", border_color="#F44336")
        if not reqs:
            dark_box(T("no_requests"))
        else:
            for r in reqs:
                rid = r.get("id")
                status = r.get("status", "pending")
                dark_box(
                    f"<strong>{r.get('email','')}</strong> → {plan_label(r.get('plan',''))} | {r.get('created_at','')} | <strong>{status}</strong>"
                )
                if status == "pending":
                    if st.button(T("admin_approve"), key=f"approve_req_{rid}"):
                        try:
                            supabase.table("app_users").update({"plan": r.get("plan")}).eq("id", r.get("user_id")).execute()
                            supabase.table("upgrade_requests").update({"status": "approved"}).eq("id", rid).execute()
                            st.success("Approved")
                            st.rerun()
                        except Exception as e:
                            dark_box(f"❌ {e}", border_color="#F44336")

    with tab2:
        try:
            users_rows = supabase.table("app_users").select("id, email, plan, is_admin, created_at").order("created_at", desc=True).limit(200).execute().data
        except Exception as e:
            users_rows = []
            dark_box(f"❌ {e}", border_color="#F44336")
        if not users_rows:
            dark_box(T("no_users"))
        else:
            emails = [u["email"] for u in users_rows]
            selected_email = st.selectbox(T("admin_user_select"), emails, key="admin_user_select")
            selected_user = next((u for u in users_rows if u["email"] == selected_email), None)
            if selected_user:
                dark_box(f"<strong>{selected_user['email']}</strong> | {plan_label(selected_user.get('plan','free'))} | admin={selected_user.get('is_admin')}")
                new_plan = st.selectbox(T("admin_new_plan"), ["free", "student", "teacher", "admin"], format_func=lambda x: plan_label(x), key="admin_new_plan")
                if st.button(T("admin_apply"), key="admin_apply_btn"):
                    try:
                        supabase.table("app_users").update({"plan": new_plan, "is_admin": new_plan == "admin"}).eq("id", selected_user["id"]).execute()
                        st.success("Plan updated")
                        st.rerun()
                    except Exception as e:
                        dark_box(f"❌ {e}", border_color="#F44336")

    with tab3:
        with st.form("settings_form"):
            price_single = st.text_input("price_single", cfg.get("price_single", ""))
            price_student = st.text_input("price_student", cfg.get("price_student", ""))
            price_teacher = st.text_input("price_teacher", cfg.get("price_teacher", ""))
            card_number = st.text_input("card_number", cfg.get("card_number", ""))
            admin_contact = st.text_input("admin_contact", cfg.get("admin_contact", ""))
            free_daily = st.number_input("free_daily", min_value=0, value=int(cfg.get("free_daily", 2)))
            student_daily = st.number_input("student_daily", min_value=0, value=int(cfg.get("student_daily", 30)))
            teacher_daily = st.number_input("teacher_daily", min_value=0, value=int(cfg.get("teacher_daily", 100)))
            free_max_chars = st.number_input("free_max_chars", min_value=1000, value=int(cfg.get("free_max_chars", 15000)))
            student_max_chars = st.number_input("student_max_chars", min_value=1000, value=int(cfg.get("student_max_chars", 150000)))
            teacher_max_chars = st.number_input("teacher_max_chars", min_value=1000, value=int(cfg.get("teacher_max_chars", 300000)))
            free_quiz_max = st.number_input("free_quiz_max", min_value=1, value=int(cfg.get("free_quiz_max", 5)))
            student_quiz_max = st.number_input("student_quiz_max", min_value=1, value=int(cfg.get("student_quiz_max", 30)))
            teacher_quiz_max = st.number_input("teacher_quiz_max", min_value=1, value=int(cfg.get("teacher_quiz_max", 30)))
            student_teacher_max = st.number_input("student_teacher_max", min_value=1, value=int(cfg.get("student_teacher_max", 20)))
            teacher_teacher_max = st.number_input("teacher_teacher_max", min_value=1, value=int(cfg.get("teacher_teacher_max", 30)))
            submitted = st.form_submit_button(T("admin_apply"))
        if submitted:
            new_cfg = {
                "price_single": price_single,
                "price_student": price_student,
                "price_teacher": price_teacher,
                "card_number": card_number,
                "admin_contact": admin_contact,
                "free_daily": int(free_daily),
                "student_daily": int(student_daily),
                "teacher_daily": int(teacher_daily),
                "free_max_chars": int(free_max_chars),
                "student_max_chars": int(student_max_chars),
                "teacher_max_chars": int(teacher_max_chars),
                "free_quiz_max": int(free_quiz_max),
                "student_quiz_max": int(student_quiz_max),
                "teacher_quiz_max": int(teacher_quiz_max),
                "student_teacher_max": int(student_teacher_max),
                "teacher_teacher_max": int(teacher_teacher_max),
            }
            if save_plan_config(new_cfg):
                dark_box(T("admin_saved"), border_color="#4CAF50")
                st.rerun()
    st.stop()

# ------------------------------------------
# WORKBENCH
# ------------------------------------------
st.title("🏛️ Philo-AI")
subtitle_dir = "rtl" if ui_lang == "fa" else "ltr"
st.markdown(
    f"<h4 style='color: #8a8d96; font-weight: 300; text-align: center !important; direction: {subtitle_dir};'>{T('subtitle')}</h4>",
    unsafe_allow_html=True
)
if "db_last_error" in st.session_state:
    dark_box(f"⚠️ {st.session_state['db_last_error']}", border_color="#ffd700")
if st.session_state.get("settings_error"):
    dark_box(f"⚠️ {T('settings_error')}: {st.session_state['settings_error']}", border_color="#ffd700")

api_key = os.environ.get("GEMINI_API_KEY")
if not api_key:
    dark_box("❌ GEMINI_API_KEY not found in Secrets.", border_color="#F44336")
    st.stop()

genai.configure(api_key=api_key)
MODEL_CHAIN = [
    ("gemini-3.5-flash-lite", 60),
    ("gemini-2.0-flash", 60),
    ("gemini-1.5-flash", 60),
    ("gemini-3.8-flash", 30),
]

def is_skip_model_error(err_str):
    e = err_str.lower()
    return (
        "429" in e or "quota" in e or "resource_exhausted" in e or "rate limit" in e or
        "404" in e or "not found" in e or "504" in e or "deadline expired" in e or
        "503" in e or "unavailable" in e or "timeout" in e
    )

exhausted_models = set()
exhausted_lock = threading.Lock()

def generate_with_fallback(prompt, max_tokens=8192):
    last_err = None
    for model_name, timeout_sec in MODEL_CHAIN:
        with exhausted_lock:
            if model_name in exhausted_models:
                continue
        try:
            m = genai.GenerativeModel(model_name)
            resp = m.generate_content(
                prompt,
                generation_config={"max_output_tokens": max_tokens},
                request_options={"timeout": timeout_sec}
            )
            return resp.text, model_name
        except Exception as e:
            err_str = str(e)
            last_err = err_str
            if is_skip_model_error(err_str):
                with exhausted_lock:
                    exhausted_models.add(model_name)
                continue
            raise e
    raise Exception(f"All models failed. Last error: {last_err}")

col1, col2 = st.columns([1, 1])

with col1:
    st.markdown(T("input_title"))
    subject_input = st.text_input(T("subject_label"), placeholder=T("subject_placeholder"))
    source_text = st.text_area(T("paste_label"), height=220)

    study_output_type = "study_guide"
    if mode == "Study Mode":
        output_options = [o for o in ["study_guide", "quiz", "flashcards", "worked", "plan7"] if o in limits["allowed_outputs"]]
        study_output_type = st.radio(
            T("output_type_label"),
            output_options,
            format_func=lambda x: OUT_DISPLAY[ui_lang][x]
        )

    total_q_select = 20
    quiz_q_select = min(10, limits["quiz_max"])
    difficulty = "balanced"
    lesson_plan_on = False
    rubric_on = False
    print_header_on = False

    if mode == "Study Mode" and study_output_type == "quiz":
        q_opts = allowed_q_options(limits["quiz_max"])
        quiz_q_select = st.selectbox(T("quiz_questions_count_label"), q_opts, index=0)

    if mode == "Teacher Mode":
        t_opts = allowed_q_options(limits["teacher_max"])
        total_q_select = st.selectbox(T("total_questions_label"), t_opts, index=min(1, len(t_opts)-1))
        difficulty = st.selectbox(
            T("difficulty_label"),
            ("balanced", "exam", "conceptual"),
            format_func=lambda x: {
                "balanced": T("diff_balanced"),
                "exam": T("diff_exam"),
                "conceptual": T("diff_conceptual"),
            }[x]
        )
        st.markdown(f"**{T('teacher_extras_label')}**")
        lesson_plan_on = st.checkbox(T("t_lesson_plan"), value=True)
        rubric_on = st.checkbox(T("t_rubric"), value=True)
        print_header_on = st.checkbox(T("t_print_header"), value=True)

    uploaded_pdf = st.file_uploader(T("upload_label"), type="pdf")
    analyze_btn = st.button(T("analyze_btn"), type="primary")

with col2:
    st.markdown(T("output_title"))
    used_today = get_usage_today(user_id)
    daily_limit = limits["daily"]
    if daily_limit < 10**8:
        st.caption(T("usage_today", used=used_today, limit=daily_limit))

    if "selected_history_id" in st.session_state:
        if st.button(T("close_history"), type="primary", key="top_back_btn"):
            del st.session_state.selected_history_id
            st.rerun()
        item_id = st.session_state.selected_history_id
        db_item = get_history_item(user_id, item_id)
        if db_item:
            db_mode, db_content = db_item
            db_mode_disp = MODE_DISPLAY[ui_lang].get(db_mode, db_mode)
            dark_box(f"📜 {T('history_showing')} <strong>{db_mode_disp}</strong>")
            content_is_html = db_content.strip().startswith(("<!DOCTYPE", "<html", "<div"))
            if content_is_html:
                components.html(db_content, height=600, scrolling=True)
                st.download_button(T("download_html"), data=db_content, file_name="history_output.html", mime="text/html")
            else:
                hist_lang = detect_text_language(db_content)
                components.html(md_to_dark_html(db_content, title=db_mode_disp, lang=hist_lang), height=600, scrolling=True)
                st.download_button(T("download_md"), data=db_content, file_name="history_output.md", mime="text/markdown")
        if st.button(T("close_history"), key="bottom_back_btn"):
            del st.session_state.selected_history_id
            st.rerun()

    elif analyze_btn:
        if not is_admin and used_today >= daily_limit:
            dark_box(T("limit_daily_msg", used=used_today, limit=daily_limit), border_color="#F44336")
            st.stop()

        final_text = ""
        if uploaded_pdf is not None:
            try:
                reader = PdfReader(uploaded_pdf)
                for page in reader.pages:
                    extracted = page.extract_text()
                    if extracted:
                        final_text += extracted + "\n"
            except Exception as e:
                dark_box(f"❌ {e}", border_color="#F44336")
        elif source_text:
            final_text = source_text

        if not final_text.strip() or len(final_text.strip()) < 40:
            dark_box(f"⚠️ {T('no_text_warn')}", border_color="#ffd700")
        else:
            if not is_admin and len(final_text) > limits["max_chars"]:
                dark_box(T("limit_chars_msg", cur=len(final_text), limit=limits["max_chars"]), border_color="#F44336")
                st.stop()

            detected_lang = detect_text_language(final_text)
            out_lang = detected_lang if out_lang_choice == "auto" else out_lang_choice
            resolved_level = resolve_level(level_choice, detected_lang)
            past_memory = get_memory_context(user_id)
            subj_clean = subject_input.strip() or (mode + " / General")

            is_interactive_quiz = (mode == "Study Mode" and study_output_type == "quiz")

            raw_chunks = chunk_text(final_text, max_chars=11000, overlap_chars=400)
            if is_interactive_quiz:
                if len(raw_chunks) > quiz_q_select:
                    chunks = pick_even_chunks(raw_chunks, quiz_q_select)
                else:
                    chunks = raw_chunks
            else:
                chunks = raw_chunks

            total_chunks = len(chunks)
            if is_interactive_quiz:
                base_q = quiz_q_select // total_chunks
                rem_q = quiz_q_select % total_chunks
                per_chunk_counts = [base_q + (1 if i < rem_q else 0) for i in range(total_chunks)]
                per_chunk_counts = [max(1, c) for c in per_chunk_counts]
            elif mode == "Teacher Mode":
                base_q = total_q_select // total_chunks
                rem_q = total_q_select % total_chunks
                per_chunk_counts = [base_q + (1 if i < rem_q else 0) for i in range(total_chunks)]
                per_chunk_counts = [max(1, c) for c in per_chunk_counts]
            else:
                per_chunk_counts = [3] * total_chunks

            dark_box(
                T("chunk_info", chars=len(final_text), parts=total_chunks)
                + " | "
                + T("input_lang_info", inp=LANG_UI[ui_lang][detected_lang], out=LANG_UI[ui_lang][out_lang])
            )

            def process_chunk(chunk_data):
                i, chunk = chunk_data
                pi, pt = i + 1, total_chunks
                q_here = per_chunk_counts[i]
                try:
                    if mode == "Study Mode":
                        if study_output_type == "quiz":
                            base_prompt = build_quiz_json_prompt(out_lang, pi, pt, q_here, resolved_level)
                        elif study_output_type == "flashcards":
                            base_prompt = build_flashcards_prompt(out_lang, pi, pt)
                        elif study_output_type == "worked":
                            base_prompt = build_worked_prompt(out_lang, pi, pt)
                        elif study_output_type == "plan7":
                            base_prompt = build_plan7_prompt(out_lang, pi, pt)
                        else:
                            base_prompt = build_study_prompt(out_lang, pi, pt, q_here, resolved_level)
                    elif mode == "Teacher Mode":
                        base_prompt = build_teacher_prompt(
                            out_lang, pi, pt, q_here, difficulty,
                            lesson_plan_on, rubric_on, print_header_on, resolved_level
                        )
                    else:
                        base_prompt = build_general_text_prompt(out_lang, pi, pt)

                    if past_memory:
                        base_prompt += f"\n\n[System memory]:\n{past_memory}"

                    full_prompt = f"{base_prompt}\n\nText (part {pi} of {pt}):\n{chunk}"
                    text_out, used_model = generate_with_fallback(full_prompt, max_tokens=8192)
                    return i, text_out, used_model, None
                except Exception as e:
                    return i, None, None, f"Part {pi} error: {str(e)}"

            progress_bar = st.progress(0)
            status_text = st.empty()
            start_all = time.time()
            results = [None] * total_chunks
            errors = []
            used_models = set()
            completed = 0
            tasks = [(i, chunk) for i, chunk in enumerate(chunks)]

            if total_chunks == 1:
                status_text.markdown(T("processing_single"))
                i, text_out, used_model, err = process_chunk(tasks[0])
                if err:
                    errors.append(err)
                else:
                    results[i] = text_out
                    if used_model:
                        used_models.add(used_model)
                progress_bar.progress(1.0)
            else:
                status_text.markdown(T("processing_multi", n=total_chunks))
                max_w = 3 if is_interactive_quiz else 5
                with concurrent.futures.ThreadPoolExecutor(max_workers=max_w) as executor:
                    futures = {executor.submit(process_chunk, task): task for task in tasks}
                    for future in concurrent.futures.as_completed(futures):
                        i, text_out, used_model, err = future.result()
                        if err:
                            errors.append(err)
                        else:
                            results[i] = text_out
                            if used_model:
                                used_models.add(used_model)
                        completed += 1
                        elapsed = int(time.time() - start_all)
                        progress_bar.progress(completed / total_chunks)
                        status_text.markdown(T("part_done", done=completed, total=total_chunks, sec=elapsed))

            status_text.empty()
            progress_bar.empty()
            total_elapsed = int(time.time() - start_all)
            pages_approx = max(1, round(len(final_text) / 3000))

            if used_models:
                dark_box(T("models_used", models=", ".join(used_models), sec=total_elapsed))
            if errors:
                dark_box("❌ " + "<br>".join(errors), border_color="#F44336")

            combined_response_text = "\n".join([r for r in results if r])
            if not combined_response_text.strip():
                dark_box("❌ No response received.", border_color="#F44336")
            else:
                response_text = (
                    combined_response_text
                    .replace(r'\times', '×').replace(r'\mu', 'μ').replace(r'\sin', 'sin')
                    .replace(r'\cos', 'cos').replace(r'\theta', 'θ').replace(r'\frac', '')
                    .replace(r'\rightleftharpoons', '⇌').replace(r'\leftrightharpoons', '⇌')
                    .replace(r'\Delta', 'Δ').replace('\\', '')
                )

                if is_interactive_quiz:
                    all_questions = []
                    for r in results:
                        if r:
                            all_questions.extend(parse_questions_json(r))
                    all_questions = dedupe_questions(all_questions)

                    topup_attempt = 0
                    while len(all_questions) < quiz_q_select and topup_attempt < 3:
                        missing = quiz_q_select - len(all_questions)
                        topup_attempt += 1
                        dark_box(T("topup_info", n=quiz_q_select), border_color="#ffd700")
                        avoid = [q["question"] for q in all_questions]
                        sample_text = final_text[:15000]
                        topup_prompt = build_quiz_json_prompt(
                            out_lang, 1, 1, missing, resolved_level, avoid_stems=avoid
                        ) + f"\n\nSource text excerpt:\n{sample_text}"
                        try:
                            t_text, t_model = generate_with_fallback(topup_prompt, max_tokens=4096)
                            if t_model:
                                used_models.add(t_model)
                            new_qs = parse_questions_json(t_text)
                            all_questions = dedupe_questions(all_questions + new_qs)
                        except Exception as e:
                            errors.append(f"Top-up error: {e}")
                            break

                    all_questions = all_questions[:quiz_q_select]
                    if not all_questions:
                        dark_box("❌ نتوانستم سؤالات معتبر از خروجی JSON استخراج کنم. دوباره تلاش کن.", border_color="#F44336")
                    else:
                        xp_award = 40 + min(80, total_chunks * 15)
                        log_progress_event(user_id, "analysis", xp_award, subject=subj_clean, details=f"Generated quiz ({len(all_questions)} Qs)")
                        increment_usage(user_id, pages=pages_approx)
                        quiz_id = str(uuid.uuid4())[:8]
                        st.session_state["active_quiz"] = {
                            "id": quiz_id,
                            "questions": all_questions,
                            "answers": {},
                            "graded": False,
                            "score": None,
                            "correct_count": 0,
                            "subject": subj_clean,
                            "lang": out_lang,
                            "xp_awarded": xp_award,
                        }
                        dark_box(T("success_analysis", sec=total_elapsed) + f" (+{xp_award} XP) — {len(all_questions)} Qs", border_color="#4CAF50")
                        summary_html = "<ol>" + "".join([
                            f"<li><strong>{q['question']}</strong><ul>"
                            + "".join([f"<li>{o}</li>" for o in q['options']])
                            + "</ul></li>" for q in all_questions
                        ]) + "</ol>"
                        save_to_history(user_id, "Study Mode", wrap_dark_html(summary_html, title=T("title_quiz"), lang=out_lang))
                else:
                    xp_award = 50 + min(100, total_chunks * 15)
                    if mode == "Teacher Mode":
                        xp_award += 30
                    log_progress_event(user_id, "teacher_analysis" if mode == "Teacher Mode" else "analysis", xp_award, subject=subj_clean, details=f"{mode} - {total_chunks} parts - {len(final_text)} chars")
                    increment_usage(user_id, pages=pages_approx)
                    dark_box(T("success_analysis", sec=total_elapsed) + f" (+{xp_award} XP)", border_color="#4CAF50")
                    st.markdown(T("view_output_header"))

                    if mode == "Study Mode" and study_output_type == "study_guide":
                        clean_text = re.sub(r'```html\n?', '', response_text)
                        clean_text = re.sub(r'```\n?', '', clean_text)
                        final_html = wrap_dark_html(clean_text, title=T("title_study"), lang=out_lang)
                        components.html(final_html, height=650, scrolling=True)
                        st.download_button(T("dl_study_html"), data=final_html, file_name="study_guide.html", mime="text/html")
                        save_to_history(user_id, "Study Mode", final_html)

                    elif mode == "Study Mode" and study_output_type == "flashcards":
                        clean_text = re.sub(r'```html\n?', '', response_text)
                        clean_text = re.sub(r'```\n?', '', clean_text)
                        final_html = wrap_dark_html(clean_text, title=T("title_cards"), lang=out_lang)
                        components.html(final_html, height=650, scrolling=True)
                        st.download_button(T("dl_study_html"), data=final_html, file_name="flashcards.html", mime="text/html")
                        save_to_history(user_id, "Study Mode", final_html)

                    elif mode == "Study Mode" and study_output_type in ("worked", "plan7"):
                        clean_text = re.sub(r'```html\n?', '', response_text)
                        clean_text = re.sub(r'```\n?', '', clean_text)
                        title = T("title_study") if study_output_type == "worked" else ("برنامه مرور ۷ روزه" if out_lang == "fa" else "7-Day Plan")
                        final_html = wrap_dark_html(clean_text, title=title, lang=out_lang)
                        components.html(final_html, height=650, scrolling=True)
                        st.download_button(T("dl_study_html"), data=final_html, file_name=f"{study_output_type}.html", mime="text/html")
                        save_to_history(user_id, "Study Mode", final_html)

                    elif mode == "Teacher Mode":
                        clean_response = re.sub(r'```markdown\n?', '', response_text)
                        clean_response = re.sub(r'```\n?', '', clean_response)
                        if print_header_on:
                            hdr_lbl = "نام دانش‌آموز" if out_lang == "fa" else "Student Name"
                            cls_lbl = "کلاس" if out_lang == "fa" else "Class"
                            dt_lbl = "تاریخ" if out_lang == "fa" else "Date"
                            dur_lbl = "مدت آزمون: ۶۰ دقیقه" if out_lang == "fa" else "Duration: 60 min"
                            score_lbl = "نمره" if out_lang == "fa" else "Score"
                            header_html = (
                                f"<div class='exam-header'>"
                                f"<strong>{hdr_lbl}:</strong> ________________ &nbsp;&nbsp; "
                                f"<strong>{cls_lbl}:</strong> ________ &nbsp;&nbsp; "
                                f"<strong>{dt_lbl}:</strong> ________<br>"
                                f"<strong>{dur_lbl}</strong> &nbsp;|&nbsp; <strong>{score_lbl}:</strong> ____ / {total_q_select}"
                                f"</div><br>"
                            )
                            body_html = header_html + markdown.markdown(clean_response, extensions=['extra', 'nl2br', 'sane_lists'])
                            final_html = wrap_dark_html(body_html, title=T("title_teacher", n=total_q_select), lang=out_lang)
                        else:
                            final_html = md_to_dark_html(clean_response, title=T("title_teacher", n=total_q_select), lang=out_lang)
                        components.html(final_html, height=650, scrolling=True)
                        st.download_button(T("dl_teacher_html"), data=final_html, file_name="teacher_exam.html", mime="text/html")
                        st.download_button(T("dl_teacher_md"), data=clean_response, file_name="teacher_exam.md", mime="text/markdown")
                        save_to_history(user_id, "Teacher Mode", final_html)

                    else:
                        clean_response = re.sub(r'```markdown\n?', '', response_text)
                        clean_response = re.sub(r'```\n?', '', clean_response)
                        final_html = md_to_dark_html(clean_response, title=T("title_general"), lang=out_lang)
                        components.html(final_html, height=650, scrolling=True)
                        st.download_button(T("dl_general_html"), data=final_html, file_name="text_analysis.html", mime="text/html")
                        save_to_history(user_id, "General Mode", final_html)

                    with st.spinner(T("memory_spinner")):
                        try:
                            mem_prompt = f"Write a 2-line summary for system memory:\n{combined_response_text[:3000]}"
                            mem_text, _ = generate_with_fallback(mem_prompt, max_tokens=256)
                            save_memory(user_id, mem_text.strip())
                        except Exception:
                            pass

    if "active_quiz" in st.session_state and st.session_state["active_quiz"]:
        quiz = st.session_state["active_quiz"]
        quiz_lang = quiz.get("lang", "fa")
        q_dir = "rtl" if quiz_lang == "fa" else "ltr"
        q_align = "right" if quiz_lang == "fa" else "left"

        st.markdown(
            f"""<style>
            div[data-testid="stButton"] button {{
                direction: {q_dir} !important;
                text-align: {q_align} !important;
                justify-content: flex-start !important;
            }}
            div[data-testid="stButton"] button p,
            div[data-testid="stButton"] button div,
            div[data-testid="stButton"] button span {{
                direction: {q_dir} !important;
                text-align: {q_align} !important;
                white-space: normal !important;
                overflow: visible !important;
                text-overflow: clip !important;
            }}
            </style>""",
            unsafe_allow_html=True
        )

        questions = quiz["questions"]
        answers = quiz["answers"]
        total_q = len(questions)

        def submit_quiz_answer(qi, oi):
            quiz["answers"][qi] = oi
            if len(quiz["answers"]) == total_q and not quiz["graded"]:
                correct_cnt = sum(
                    1 for idx, qobj in enumerate(questions)
                    if quiz["answers"].get(idx) == qobj["correct"]
                )
                pct = round((correct_cnt / total_q) * 100)
                xp_q = 30 + int(pct * 1.2)
                quiz["graded"] = True
                quiz["score"] = pct
                quiz["correct_count"] = correct_cnt
                quiz["xp_awarded"] = quiz.get("xp_awarded", 0) + xp_q
                log_progress_event(
                    user_id, "quiz_score", xp_q,
                    subject=quiz.get("subject", "General"),
                    score=pct,
                    details=f"Auto-graded interactive quiz: {correct_cnt}/{total_q} ({pct}%)"
                )

        if not quiz["graded"]:
            dark_box(
                f"🧪 <strong>{T('title_quiz')}</strong> | " + T("quiz_progress", done=len(answers), total=total_q),
                border_color="#c6a87c"
            )
            for qi, qobj in enumerate(questions):
                q_num = qi + 1
                dark_box(f"<strong>{T('quiz_q_prefix')} {q_num}:</strong> {qobj['question']}", bg="#121212", border_color="#333")
                if qi in answers:
                    user_choice = answers[qi]
                    correct_idx = qobj["correct"]
                    for oi, opt_text in enumerate(qobj["options"]):
                        if oi == correct_idx:
                            style = "background:#1b5e20; border:1px solid #4CAF50; color:#ffffff;"
                            badge = f" <span style='color:#a5d6a7;'>({T('quiz_correct_icon')})</span>"
                        elif oi == user_choice and user_choice != correct_idx:
                            style = "background:#b71c1c; border:1px solid #F44336; color:#ffffff;"
                            badge = f" <span style='color:#ffcdd2;'>({T('quiz_wrong_icon')})</span>"
                        else:
                            style = "background:#181920; border:1px solid #333; color:#bbbbbb;"
                            badge = ""
                        st.markdown(
                            f"<div style='{style} border-radius:8px; padding:10px 14px; margin:6px 0; direction:{q_dir}; text-align:{q_align}; font-family:Tahoma; font-size:14px; line-height:1.7; white-space:normal; word-wrap:break-word;'>{opt_text}{badge}</div>",
                            unsafe_allow_html=True
                        )
                    if qobj.get("explanation"):
                        st.markdown(
                            f"<div style='background:#14151b; border:1px dashed #555; border-radius:8px; padding:8px 12px; margin-bottom:12px; direction:{q_dir}; text-align:{q_align}; color:#d0d0d0; font-size:13px; line-height:1.7; white-space:normal;'><strong>{T('quiz_explanation')}:</strong> {qobj['explanation']}</div>",
                            unsafe_allow_html=True
                        )
                else:
                    for oi, opt_text in enumerate(qobj["options"]):
                        st.button(
                            opt_text,
                            key=f"quiz_{quiz['id']}_{qi}_{oi}",
                            use_container_width=True,
                            on_click=submit_quiz_answer,
                            args=(qi, oi)
                        )
        else:
            pct = quiz["score"]
            correct_cnt = quiz["correct_count"]
            xp_added = quiz.get("xp_awarded", 0)
            border_col = "#4CAF50" if pct >= 50 else "#F44336"
            dark_box(
                T("quiz_score_card", pct=pct, correct=correct_cnt, total=total_q)
                + f"<br><span style='color:#ffd700; font-weight:bold;'>{T('quiz_xp_awarded', xp=xp_added)}</span>",
                border_color=border_col, bg="#15161c"
            )
            for qi, qobj in enumerate(questions):
                q_num = qi + 1
                dark_box(f"<strong>{T('quiz_q_prefix')} {q_num}:</strong> {qobj['question']}", bg="#121212", border_color="#333")
                user_choice = answers.get(qi, -1)
                correct_idx = qobj["correct"]
                for oi, opt_text in enumerate(qobj["options"]):
                    if oi == correct_idx:
                        style = "background:#1b5e20; border:1px solid #4CAF50; color:#ffffff;"
                        badge = f" <span style='color:#a5d6a7;'>({T('quiz_correct_icon')})</span>"
                    elif oi == user_choice and user_choice != correct_idx:
                        style = "background:#b71c1c; border:1px solid #F44336; color:#ffffff;"
                        badge = f" <span style='color:#ffcdd2;'>({T('quiz_wrong_icon')})</span>"
                    else:
                        style = "background:#181920; border:1px solid #333; color:#bbbbbb;"
                        badge = ""
                    st.markdown(
                        f"<div style='{style} border-radius:8px; padding:10px 14px; margin:6px 0; direction:{q_dir}; text-align:{q_align}; font-family:Tahoma; font-size:14px; line-height:1.7; white-space:normal; word-wrap:break-word;'>{opt_text}{badge}</div>",
                        unsafe_allow_html=True
                    )
                if qobj.get("explanation"):
                    st.markdown(
                        f"<div style='background:#14151b; border:1px dashed #555; border-radius:8px; padding:8px 12px; margin-bottom:12px; direction:{q_dir}; text-align:{q_align}; color:#d0d0d0; font-size:13px; line-height:1.7; white-space:normal;'><strong>{T('quiz_explanation')}:</strong> {qobj['explanation']}</div>",
                        unsafe_allow_html=True
                    )
            if st.button(T("quiz_new_btn"), type="primary", key="new_quiz_btn"):
                st.session_state["active_quiz"] = None
                st.rerun()
