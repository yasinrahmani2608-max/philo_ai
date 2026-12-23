import streamlit as st
import streamlit.components.v1 as components
import os
import re
import uuid
import datetime
import time
import threading
import concurrent.futures
import markdown
import google.generativeai as genai
from pypdf import PdfReader
from supabase import create_client

# ------------------------------------------
# PAGE CONFIG
# ------------------------------------------
st.set_page_config(page_title="Philo-AI", page_icon="🏛️", layout="wide")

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
    sample = text[:5000]
    fa_count = len(re.findall(r'[\u0600-\u06FF]', sample))
    en_count = len(re.findall(r'[A-Za-z]', sample))
    if fa_count > en_count and fa_count > 15:
        return "fa"
    if en_count > fa_count and en_count > 15:
        return "en"
    if fa_count == 0 and en_count == 0:
        return globals().get("APP_LANG", "en")
    return "fa" if fa_count >= en_count else "en"

def lang_name(code):
    return "Persian (Farsi)" if code == "fa" else "English"

LANG_UI = {
    "en": {"en": "English", "fa": "Persian (Farsi)"},
    "fa": {"en": "انگلیسی", "fa": "فارسی"},
}

# ------------------------------------------
# UI TRANSLATIONS
# ------------------------------------------
UI = {
    "en": {
        "subtitle": "Intelligent Text Analyzer | Pro Edition",
        "sidebar_account": "### 💎 Account Status",
        "plan_free": "Free Plan",
        "remaining": "Analyses remaining: 2 of 3",
        "mode_label": "Processing Mode",
        "output_lang_label": "🌐 Output Language",
        "out_auto": "Auto (match input)",
        "out_en": "English",
        "out_fa": "فارسی",
        "history_title": "### 📜 Analysis History",
        "no_history": "No analyses yet.",
        "input_title": "### 📜 Input Text",
        "paste_label": "Paste your text:",
        "output_type_label": "Output Type:",
        "study_guide": "Study Guide",
        "quiz": "Quiz",
        "total_questions_label": "Total questions:",
        "upload_label": "Or upload a PDF (max 200 pages)",
        "analyze_btn": "Analyze Premium 🚀",
        "output_title": "### 🦉 Analysis & Output",
        "history_showing": "Showing history:",
        "close_history": "Close history & return",
        "download_html": "📥 Download HTML",
        "download_md": "📥 Download Markdown",
        "no_text_warn": "No valid text found. If the PDF is scanned (image-based), text cannot be extracted; paste the text manually.",
        "db_error": "Supabase error",
        "success_analysis": "✅ Analysis completed successfully! (⏱ {sec} s)",
        "chunk_info": "📄 Length: {chars} chars | Parts: {parts} (Parallel Pro)",
        "input_lang_info": "Input language: {inp} → Output: {out}",
        "models_used": "🤖 Models used: {models} | ⏱ Total time: {sec} s",
        "processing_single": "⏳ Analyzing part 1 of 1...",
        "processing_multi": "⏳ Processing {n} parts in parallel...",
        "part_done": "✅ {done} of {total} parts completed | ⏱ {sec} s",
        "view_output_header": "### 🦉 View Analysis & Study Guide",
        "title_study": "Philo-AI Study Guide",
        "title_quiz": "Philo-AI Quiz",
        "title_teacher": "Philo-AI Conceptual Exam ({n} Questions)",
        "title_phil": "Philo-AI Philosophical Analysis",
        "dl_study_html": "📥 Download Study Guide (HTML)",
        "dl_quiz_html": "📥 Download Quiz (HTML)",
        "dl_teacher_html": "📥 Download Exam (HTML)",
        "dl_teacher_md": "📥 Download Raw Markdown",
        "dl_phil_html": "📥 Download Analysis (HTML)",
        "memory_spinner": "Updating memory...",
    },
    "fa": {
        "subtitle": "دستیار هوشمند تحلیل متون | نسخه پریمیوم حرفه‌ای",
        "sidebar_account": "### 💎 وضعیت حساب کاربری",
        "plan_free": "پلن رایگان (Free Plan)",
        "remaining": "تحلیل‌های باقی‌مانده: ۲ از ۳",
        "mode_label": "حالت پردازش",
        "output_lang_label": "🌐 زبان خروجی",
        "out_auto": "خودکار (مطابق ورودی)",
        "out_en": "English",
        "out_fa": "فارسی",
        "history_title": "### 📜 تاریخچه تحلیل‌ها",
        "no_history": "هنوز تحلیلی انجام نشده است.",
        "input_title": "### 📜 ورودی متن",
        "paste_label": "متن خود را پیست کنید:",
        "output_type_label": "نوع خروجی (Output Type):",
        "study_guide": "جزوه درسی (Study Guide)",
        "quiz": "آزمون تستی (Quiz)",
        "total_questions_label": "تعداد کل سؤالات:",
        "upload_label": "یا فایل PDF را آپلود کنید (حداکثر ۲۰۰ صفحه)",
        "analyze_btn": "پردازش و تحلیل پریمیوم 🚀",
        "output_title": "### 🦉 تحلیل و خروجی",
        "history_showing": "در حال نمایش تاریخچه:",
        "close_history": "بستن تاریخچه و بازگشت",
        "download_html": "📥 دانلود فایل (HTML)",
        "download_md": "📥 دانلود فایل (Markdown)",
        "no_text_warn": "متن معتبری پیدا نشد. اگر PDF اسکن‌شده (عکس‌دار) است، متن آن قابل استخراج نیست؛ متن را پیست کن.",
        "db_error": "خطای Supabase",
        "success_analysis": "✅ تحلیل با موفقیت انجام شد! (⏱ {sec} ثانیه)",
        "chunk_info": "📄 طول متن: {chars} کاراکتر | تعداد بخش‌ها: {parts} (پردازش موازی پریمیوم)",
        "input_lang_info": "زبان ورودی: {inp} → خروجی: {out}",
        "models_used": "🤖 مدل(های) استفاده‌شده: {models} | ⏱ زمان کل: {sec} ثانیه",
        "processing_single": "⏳ در حال تحلیل بخش ۱ از ۱...",
        "processing_multi": "⏳ در حال پردازش موازی {n} بخش...",
        "part_done": "✅ {done} از {total} بخش تمام شد | ⏱ {sec} ثانیه",
        "view_output_header": "### 🦉 مشاهده تحلیل و جزوه",
        "title_study": "جزوه درسی Philo-AI",
        "title_quiz": "آزمون تستی Philo-AI",
        "title_teacher": "آزمون مفهومی {n} سؤالی",
        "title_phil": "تحلیل فلسفی Philo-AI",
        "dl_study_html": "📥 دانلود جزوه (HTML)",
        "dl_quiz_html": "📥 دانلود آزمون (HTML)",
        "dl_teacher_html": "📥 دانلود آزمون (HTML)",
        "dl_teacher_md": "📥 دانلود متن خام (Markdown)",
        "dl_phil_html": "📥 دانلود تحلیل (HTML)",
        "memory_spinner": "در حال به‌روزرسانی حافظه...",
    }
}

MODE_DISPLAY = {
    "en": {"Philosophy Mode": "Philosophy Mode", "Study Mode": "Study Mode", "Teacher Mode": "Teacher Mode"},
    "fa": {"Philosophy Mode": "حالت فلسفه", "Study Mode": "حالت مطالعه", "Teacher Mode": "حالت معلم"},
}

OUT_DISPLAY = {
    "en": {"study_guide": "Study Guide", "quiz": "Quiz"},
    "fa": {"study_guide": "جزوه درسی (Study Guide)", "quiz": "آزمون تستی (Quiz)"},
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

# ------------------------------------------
# SIDEBAR LANGUAGE SELECTOR (neutral labels)
# ------------------------------------------
ui_override = st.sidebar.selectbox(
    "🌐 Language / زبان",
    options=["auto", "en", "fa"],
    format_func=lambda x: {"auto": "Auto / خودکار", "en": "English", "fa": "فارسی"}[x],
    key="ui_lang_override",
    index=0,
)

ui_lang = detect_browser_ui_lang() if ui_override == "auto" else ui_override
APP_LANG = ui_lang

# ------------------------------------------
# DARK BOX HELPER
# ------------------------------------------
def dark_box(text, border_color="#c6a87c", bg="#1a1a1a", text_color="#ffffff", lang=None):
    if lang is None:
        lang = globals().get("APP_LANG", "en")
    dir_ = "rtl" if lang == "fa" else "ltr"
    align = "right" if lang == "fa" else "left"
    html = (
        f'<div style="background-color:{bg}; color:{text_color}; '
        f'border:1px solid {border_color}; border-radius:10px; '
        f'padding:12px 15px; margin:8px 0; direction:{dir_}; text-align:{align}; '
        f'font-family:Tahoma,sans-serif; font-size:15px; line-height:1.7;">'
        f'{text}</div>'
    )
    st.markdown(html, unsafe_allow_html=True)

# ------------------------------------------
# BASE CSS (colors, buttons, ☰ menu)
# ------------------------------------------
BASE_CSS = """
<style>
    .stApp, header[data-testid="stHeader"] {
        background-color: #0a0b10 !important;
    }
    .stApp p, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6 {
        color: #ffffff !important;
        font-family: 'Vazirmatn', Tahoma, sans-serif !important;
    }
    .stApp span:not([data-testid="stIconMaterial"]) {
        font-family: 'Vazirmatn', Tahoma, sans-serif !important;
    }
    .stApp h1, .stApp h2, .stApp h3 {
        color: #c6a87c !important;
        border-bottom: 1px solid #333;
    }
    .stTextArea textarea, .stTextInput input {
        background-color: #121212 !important;
        color: #ffffff !important;
        border: 1px solid #333 !important;
        border-radius: 8px !important;
    }

    /* دکمه ☰ بدون مربع و حاشیه */
    div[data-testid="stSidebarCollapsedControl"],
    div[data-testid="collapsedControl"],
    button[data-testid="stExpandSidebarButton"],
    [data-testid="stSidebarCollapsedControl"] button {
        background-color: transparent !important;
        border: none !important;
        border-radius: 0 !important;
        width: 42px !important;
        height: 42px !important;
        min-width: 42px !important;
        min-height: 42px !important;
        max-width: 42px !important;
        max-height: 42px !important;
        padding: 0 !important;
        margin: 6px !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        box-shadow: none !important;
        cursor: pointer !important;
        transition: 0.2s !important;
    }
    div[data-testid="stSidebarCollapsedControl"] span[data-testid="stIconMaterial"],
    div[data-testid="collapsedControl"] span[data-testid="stIconMaterial"],
    button[data-testid="stExpandSidebarButton"] span[data-testid="stIconMaterial"],
    [data-testid="stSidebarCollapsedControl"] button span[data-testid="stIconMaterial"],
    div[data-testid="stSidebarCollapsedControl"] svg,
    div[data-testid="collapsedControl"] svg,
    button[data-testid="stExpandSidebarButton"] svg,
    [data-testid="stSidebarCollapsedControl"] button svg {
        display: none !important;
    }
    div[data-testid="stSidebarCollapsedControl"] button::after,
    div[data-testid="collapsedControl"] button::after,
    button[data-testid="stExpandSidebarButton"]::after,
    div[data-testid="stSidebarCollapsedControl"]::after,
    div[data-testid="collapsedControl"]::after {
        content: "☰" !important;
        color: #c6a87c !important;
        font-family: Tahoma, sans-serif !important;
        font-size: 28px !important;
        line-height: 1 !important;
        font-weight: 900 !important;
        display: block !important;
        background: transparent !important;
    }
    div[data-testid="stSidebarCollapsedControl"]:hover::after,
    div[data-testid="collapsedControl"]:hover::after,
    button[data-testid="stExpandSidebarButton"]:hover::after,
    [data-testid="stSidebarCollapsedControl"] button:hover::after,
    div[data-testid="stSidebarCollapsedControl"] button:hover::after,
    div[data-testid="collapsedControl"] button:hover::after {
        color: #ffd700 !important;
    }

    [data-testid="stFileUploaderDropzone"] {
        background-color: #121212 !important;
        border: 1px dashed #c6a87c !important;
        border-radius: 8px;
    }
    [data-testid="stFileUploaderDropzone"] * { color: #ffffff !important; }
    [data-testid="stFileUploaderDropzone"] button {
        background-color: #c6a87c !important;
        color: #000 !important;
        font-weight: bold !important;
    }
    [data-testid="stFileUploaderFile"] {
        background-color: #1a1a1a !important;
        border: 1px solid #444 !important;
        border-radius: 6px !important;
    }
    [data-testid="stFileUploaderFile"] * { color: #ffffff !important; }

    .stButton>button {
        background-color: #c6a87c !important;
        color: #000 !important;
        font-weight: bold !important;
        border-radius: 8px !important;
        border: none !important;
        transition: 0.3s;
        width: 100%;
    }
    .stButton>button:hover { background-color: #ffd700 !important; }

    .stDownloadButton>button {
        background-color: #1a1a1a !important;
        color: #ffffff !important;
        border: 1px solid #c6a87c !important;
        border-radius: 8px !important;
        width: 100%;
    }

    [data-testid="stSidebar"] {
        background-color: #0e0e0e !important;
        border-left: 1px solid #222;
    }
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
    .stApp label {
        direction: __DIR__ !important;
        text-align: __ALIGN__ !important;
    }
    .stTextArea textarea, .stTextInput input {
        unicode-bidi: plaintext !important;
        text-align: start !important;
    }
</style>
"""

dir_ = "rtl" if ui_lang == "fa" else "ltr"
align = "right" if ui_lang == "fa" else "left"
st.markdown(BASE_CSS, unsafe_allow_html=True)
st.markdown(DIRECTION_TEMPLATE.replace("__DIR__", dir_).replace("__ALIGN__", align), unsafe_allow_html=True)

# ------------------------------------------
# SUPABASE DATABASE SETUP
# ------------------------------------------
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")

supabase = None
supabase_error = ""

if not SUPABASE_URL or not SUPABASE_KEY:
    supabase_error = "SUPABASE_URL or SUPABASE_KEY missing in Secrets."
else:
    try:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception as e:
        supabase_error = f"{e}"

def save_to_history(mode, content):
    if not supabase:
        return
    try:
        item_id = str(uuid.uuid4())[:8]
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        supabase.table("history").insert({
            "id": item_id,
            "mode": mode,
            "content": content,
            "timestamp": now
        }).execute()
    except Exception as e:
        st.session_state["db_last_error"] = f"History Save Error: {e}"

def get_history():
    if not supabase:
        return []
    try:
        res = supabase.table("history").select("id, mode, timestamp").order("timestamp", desc=True).limit(10).execute()
        return [(r["id"], r["mode"], r["timestamp"]) for r in res.data]
    except Exception as e:
        st.session_state["db_last_error"] = f"History Fetch Error: {e}"
        return []

def get_history_item(item_id):
    if not supabase:
        return None
    try:
        res = supabase.table("history").select("mode, content").eq("id", item_id).execute()
        if res.data and len(res.data) > 0:
            return res.data[0]["mode"], res.data[0]["content"]
    except Exception as e:
        st.session_state["db_last_error"] = f"History Item Error: {e}"
    return None

def save_memory(summary_text):
    if not summary_text or not supabase:
        return
    try:
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        supabase.table("memory").insert({
            "summary": summary_text,
            "timestamp": now
        }).execute()
        rows = supabase.table("memory").select("id").order("id", desc=True).execute().data
        if len(rows) > 3:
            old_ids = [r["id"] for r in rows[3:]]
            supabase.table("memory").delete().in_("id", old_ids).execute()
    except Exception as e:
        st.session_state["db_last_error"] = f"Memory Save Error: {e}"

def get_memory_context():
    if not supabase:
        return ""
    try:
        rows = supabase.table("memory").select("summary").order("id", desc=True).limit(3).execute().data
        if rows:
            return "\n".join([f"- {r['summary']}" for r in rows])
    except Exception as e:
        st.session_state["db_last_error"] = f"Memory Fetch Error: {e}"
    return ""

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

# ------------------------------------------
# DARK HTML WRAPPERS
# ------------------------------------------
WRAP_TEMPLATE = """<!DOCTYPE html>
<html lang="__LANG__" dir="__DIR__">
<head>
<meta charset="UTF-8">
<title>__TITLE__</title>
<style>
    body {
        background-color: #0a0b10;
        color: #ffffff !important;
        font-family: Tahoma, sans-serif;
        padding: 22px;
        line-height: 1.9;
        direction: __DIR__;
        text-align: __ALIGN__;
        margin: 0;
    }
    p, span, li, td, th, blockquote, div { color: #ffffff !important; }
    h1, h2, h3, h4 {
        color: #c6a87c !important;
        border-bottom: 1px solid #333;
        padding-bottom: 6px;
        margin-top: 22px;
    }
    strong, b { color: #ffd700 !important; }
    ul, ol { padding-inline-start: 25px; }
    li { margin-bottom: 8px; }
    details {
        margin-bottom: 15px;
        background: #1a1a1a;
        padding: 12px;
        border-radius: 8px;
        border: 1px solid #333;
    }
    summary { color: gold; cursor: pointer; font-weight: bold; }
    code {
        background-color: #1a1a1a;
        color: #ffd700;
        padding: 2px 6px;
        border-radius: 4px;
    }
</style>
</head>
<body>
    <h1 style="text-align:center; color:#c6a87c;">🏛️ __TITLE__</h1>
    __BODY__
</body>
</html>"""

def wrap_dark_html(body_content, title, lang="fa"):
    dir_ = "rtl" if lang == "fa" else "ltr"
    align = "right" if lang == "fa" else "left"
    return (WRAP_TEMPLATE
        .replace("__LANG__", lang)
        .replace("__DIR__", dir_)
        .replace("__ALIGN__", align)
        .replace("__TITLE__", title)
        .replace("__BODY__", body_content))

def md_to_dark_html(md_text, title="Philo-AI", lang="fa"):
    html_body = markdown.markdown(md_text, extensions=['extra', 'nl2br', 'sane_lists'])
    return wrap_dark_html(html_body, title=title, lang=lang)

# ------------------------------------------
# PROMPT BUILDERS (LANGUAGE-AWARE)
# ------------------------------------------
def _headings(out_lang):
    if out_lang == "fa":
        return {
            "summary": "۱. خلاصه مفهومی و ساده‌شده",
            "defs": "۲. تعاریف کلیدی و نکات امتحانی/کنکوری",
            "traps": "۳. سه تله تستی مهم (Konkur Traps)",
            "mnemonic": "۴. شگرد حفظی (Mnemonic)",
            "quiz": "۵. آزمونک سریع (Quick Quiz)",
            "option": "گزینه",
            "show_answer": "مشاهده پاسخ صحیح",
            "correct_answer": "پاسخ صحیح",
            "wrong_options": "گزینه‌های نادرست",
        }
    return {
        "summary": "1. Simplified Concept Summary",
        "defs": "2. Key Definitions & Exam Points",
        "traps": "3. Three Common Exam Traps",
        "mnemonic": "4. Memory Trick (Mnemonic)",
        "quiz": "5. Quick Quiz",
        "option": "Option",
        "show_answer": "Show Correct Answer",
        "correct_answer": "Correct Answer",
        "wrong_options": "Wrong Options",
    }

STUDY_TEMPLATE = """You are a brilliant, no-nonsense __ROLE__. Simplify the textbook text into fluent __LN__ for a high school/college student. CRITICAL: This text may be part __PI__ of __PT__. Analyze ONLY this part without repeating previous parts. Write ALL output text in __LN__. Use these exact section headings (in __LN__):
<h3>__H_SUMMARY__</h3>
<h3>__H_DEFS__</h3>
<h3>__H_TRAPS__</h3>
<h3>__H_MNEMONIC__</h3>
<h3>__H_QUIZ__</h3> (Generate exactly __QC__ multiple-choice questions with 4 options each)

CRITICAL MATH RULES:
1. DO NOT USE LATEX. NEVER use the backslash character '\\'. Do not write \\frac, \\sin, or \\theta.
2. Write fractions as (numerator / denominator). Example: (V_0 * sin(x) / g).
3. Use actual Unicode symbols: θ instead of theta, π for pi, √ for square root, ^ for power.

CRITICAL FORMATTING RULES:
1. DO NOT USE MARKDOWN TABLES. Use HTML <ul> and <li> for bullet points.
2. Write the ENTIRE output in valid HTML format. Use <h3> for headers, <p> for paragraphs, <ul><li> for lists, and <strong> for bold text. Do NOT use markdown ** or ###.
3. DO NOT GENERATE ANY JSON DATA OR GRAPH DATA.
4. For the quick quiz options, use this HTML flexbox grid format: __EXAMPLE_OPTIONS__ Inside a details element, show the correct option in green and the wrong options in red: __EXAMPLE_DETAILS__
CRITICAL: Do NOT wrap your HTML output in Markdown code blocks (no ```html). Just output the raw HTML tags directly."""

def build_study_prompt(out_lang, part_index, part_total, quiz_count):
    h = _headings(out_lang)
    ln = lang_name(out_lang)
    role = "Iranian Konkur tutor" if out_lang == "fa" else "academic tutor"
    option_word = h["option"]
    example_options = (
        '<div style="display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 15px;">'
        f'<div style="border: 2px solid #555; padding: 10px 15px; border-radius: 8px; flex: 1; min-width: 120px; text-align: center;">{option_word} 1: [text]</div>'
        f'<div style="border: 2px solid #555; padding: 10px 15px; border-radius: 8px; flex: 1; min-width: 120px; text-align: center;">{option_word} 2: [text]</div>'
        f'<div style="border: 2px solid #555; padding: 10px 15px; border-radius: 8px; flex: 1; min-width: 120px; text-align: center;">{option_word} 3: [text]</div>'
        f'<div style="border: 2px solid #555; padding: 10px 15px; border-radius: 8px; flex: 1; min-width: 120px; text-align: center;">{option_word} 4: [text]</div>'
        '</div>.'
    )
    example_details = (
        f'<details><summary style="cursor: pointer; color: gold;">{h["show_answer"]}</summary>'
        f'<p>{h["correct_answer"]}: <span style="color: #4CAF50; font-weight: bold;">(correct option text)</span></p>'
        f'<p>{h["wrong_options"]}: <span style="color: #F44336;">(wrong options)</span></p></details>.'
    )
    return (STUDY_TEMPLATE
        .replace("__ROLE__", role)
        .replace("__LN__", ln)
        .replace("__PI__", str(part_index))
        .replace("__PT__", str(part_total))
        .replace("__H_SUMMARY__", h["summary"])
        .replace("__H_DEFS__", h["defs"])
        .replace("__H_TRAPS__", h["traps"])
        .replace("__H_MNEMONIC__", h["mnemonic"])
        .replace("__H_QUIZ__", h["quiz"])
        .replace("__QC__", str(quiz_count))
        .replace("__EXAMPLE_OPTIONS__", example_options)
        .replace("__EXAMPLE_DETAILS__", example_details))

QUIZ_TEMPLATE = r"""You are a strict teacher. Based only on the provided text (part __PI__ of __PT__), create exactly __QC__ multiple-choice questions with 4 options each. Write all question text and options in fluent __LN__.

Return ONLY a complete, valid, self-contained HTML snippet. Do not wrap it in Markdown or ```html code fences. Wrap the entire generated output—including the style element, all question and general text, buttons, and script—inside exactly one outer div with this exact inline style: <div style="color: #ffffff; font-family: Tahoma, sans-serif; direction: __DIR__; text-align: __ALIGN__;"> ... </div>. Do not leave any text outside this wrapper. Include a <style> element, the questions and buttons, then a <script> element at the very end inside the wrapper.

For each question, write the question first, then show its 4 options as buttons stacked vertically. Every button MUST have class="q-btn", a matching data-group attribute, and data-correct="true" only on the correct option. Use onclick="checkAnswer(this, false, 'q1')" for wrong options and onclick="checkAnswer(this, true, 'q1')" for the correct option. The visible option text MUST be inside a span. Example:
<button class="q-btn" data-group="q1" data-correct="false" onclick="checkAnswer(this, false, 'q1')"><span>__OPTION__ 1</span></button>

Include this exact CSS rule in the generated <style> element:
button { color: white; background-color: transparent; border: 1px solid #ccc; }
At the very end, include a <script> containing this exact function:
function checkAnswer(btn, isCorrect, groupId) {
    var buttons = document.querySelectorAll('button[data-group="' + groupId + '"]');
    buttons.forEach(function(b) {
        b.disabled = true;
        if (b.getAttribute('data-correct') === 'true') {
            b.style.backgroundColor = '#4CAF50';
            b.style.color = 'white';
        }
    });
    if (!isCorrect) {
        btn.style.backgroundColor = '#F44336';
        btn.style.color = 'white';
    }
}
Output no JavaScript other than the exact function above and no HTML outside the self-contained quiz snippet."""

def build_quiz_prompt(out_lang, part_index, part_total, quiz_count):
    h = _headings(out_lang)
    ln = lang_name(out_lang)
    dir_ = "rtl" if out_lang == "fa" else "ltr"
    align = "right" if out_lang == "fa" else "left"
    return (QUIZ_TEMPLATE
        .replace("__PI__", str(part_index))
        .replace("__PT__", str(part_total))
        .replace("__QC__", str(quiz_count))
        .replace("__LN__", ln)
        .replace("__DIR__", dir_)
        .replace("__ALIGN__", align)
        .replace("__OPTION__", h["option"]))

TEACHER_TEMPLATE = """You are an expert exam designer and teacher. Based on the provided textbook text (part __PI__ of __PT__), generate exactly __QC__ high-quality, conceptual multiple-choice questions (4 options each). The questions must be deep and analytical, not just rote memorization. Include common student misconceptions as wrong options (distractors). Write ALL output text in __LN__. At the very end, provide a detailed Answer Key (in __LN__) explaining why the correct answer is right and why the distractors are wrong. Write the entire output in standard Markdown format. NEVER use Markdown tables. Keep it clear and structured."""

def build_teacher_prompt(out_lang, part_index, part_total, q_count):
    return (TEACHER_TEMPLATE
        .replace("__PI__", str(part_index))
        .replace("__PT__", str(part_total))
        .replace("__QC__", str(q_count))
        .replace("__LN__", lang_name(out_lang)))

PHIL_TEMPLATE = """You are a world-class philosophy tutor. Respond ENTIRELY in __LN__. Based on the provided text (part __PI__ of __PT__), write a deep, structured philosophical analysis in standard Markdown. Use 5 sections with headings translated into __LN__: Main Thesis & Core Problem; Key Concepts & Terms; Arguments, Critiques & Internal Contradictions; Relation to Other Philosophers (Hegel, Kant, Nietzsche, Deleuze, Foucault when relevant); Three Reflective Questions. Keep it dense, sharp, and non-generic."""

def build_philosophy_prompt(out_lang, part_index, part_total):
    return (PHIL_TEMPLATE
        .replace("__PI__", str(part_index))
        .replace("__PT__", str(part_total))
        .replace("__LN__", lang_name(out_lang)))

# ------------------------------------------
# UI
# ------------------------------------------
st.title("🏛️ Philo-AI")
subtitle_dir = "rtl" if ui_lang == "fa" else "ltr"
st.markdown(
    f"<h4 style='color: #8a8d96; font-weight: 300; text-align: center !important; direction: {subtitle_dir};'>{T('subtitle')}</h4>",
    unsafe_allow_html=True
)

if supabase_error:
    dark_box(f"⚠️ {T('db_error')}: {supabase_error}", border_color="#F44336")
if "db_last_error" in st.session_state:
    dark_box(f"⚠️ {st.session_state['db_last_error']}", border_color="#ffd700")

# Sidebar account
st.sidebar.markdown(T("sidebar_account"))
plan_align = "center"
st.sidebar.markdown(
    f"<div style='background:#1a1a1a; color:#4CAF50; border:1px solid #c6a87c; border-radius:8px; padding:8px; text-align:{plan_align}; font-weight:bold; direction:{dir_};'>{T('plan_free')}</div>",
    unsafe_allow_html=True
)
st.sidebar.progress(0.3)
st.sidebar.caption(T("remaining"))
st.sidebar.markdown("<hr>", unsafe_allow_html=True)

mode = st.sidebar.radio(
    T("mode_label"),
    ("Philosophy Mode", "Study Mode", "Teacher Mode"),
    format_func=lambda x: MODE_DISPLAY[ui_lang][x]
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
history_items = get_history()
if not history_items:
    side_align = "right" if ui_lang == "fa" else "left"
    st.sidebar.markdown(
        f"<div style='background:#1a1a1a; color:#cccccc; border:1px solid #333; border-radius:8px; padding:8px; text-align:{side_align}; direction:{dir_};'>{T('no_history')}</div>",
        unsafe_allow_html=True
    )
else:
    for item in history_items:
        item_id, item_mode, item_time = item
        mode_disp = MODE_DISPLAY[ui_lang].get(item_mode, item_mode)
        if st.sidebar.button(f"🔹 {mode_disp} - {item_time}", key=item_id):
            st.session_state.selected_history_id = item_id

api_key = os.environ.get("GEMINI_API_KEY")

if not api_key:
    dark_box("❌ GEMINI_API_KEY not found in Secrets.", border_color="#F44336")
else:
    genai.configure(api_key=api_key)

    MODEL_CHAIN = [
        ("gemini-3.5-flash-lite", 45),
        ("gemini-2.0-flash", 45),
        ("gemini-1.5-flash", 45),
        ("gemini-3.8-flash", 25),
    ]

    def is_skip_model_error(err_str):
        e = err_str.lower()
        return (
            "429" in e or "quota" in e or "resource_exhausted" in e or "rate limit" in e or
            "404" in e or "not found" in e or "504" in e or "deadline expired" in e or
            "503" in e or "unavailable" in e or "timeout" in e
        )

    col1, col2 = st.columns([1, 1])

    with col1:
        st.markdown(T("input_title"))
        source_text = st.text_area(T("paste_label"), height=250)

        study_output_type = "study_guide"
        if mode == "Study Mode":
            study_output_type = st.radio(
                T("output_type_label"),
                ("study_guide", "quiz"),
                format_func=lambda x: OUT_DISPLAY[ui_lang][x]
            )

        total_q_select = 20
        if mode == "Teacher Mode":
            total_q_select = st.selectbox(T("total_questions_label"), (10, 20, 30), index=1)

        uploaded_pdf = st.file_uploader(T("upload_label"), type="pdf")
        analyze_btn = st.button(T("analyze_btn"))

    with col2:
        st.markdown(T("output_title"))

        if "selected_history_id" in st.session_state:
            item_id = st.session_state.selected_history_id
            db_item = get_history_item(item_id)

            if db_item:
                db_mode, db_content = db_item
                db_mode_disp = MODE_DISPLAY[ui_lang].get(db_mode, db_mode)
                dark_box(f"📜 {T('history_showing')} <strong>{db_mode_disp}</strong>")

                content_is_html = db_content.strip().startswith(("<!DOCTYPE", "<html", "<div"))
                if content_is_html:
                    components.html(db_content, height=800, scrolling=True)
                    dl_label = T("download_html")
                    dl_name = "history_output.html"
                    dl_mime = "text/html"
                else:
                    hist_lang = detect_text_language(db_content)
                    components.html(md_to_dark_html(db_content, title=db_mode_disp, lang=hist_lang), height=800, scrolling=True)
                    dl_label = T("download_md")
                    dl_name = "history_output.md"
                    dl_mime = "text/markdown"

                st.download_button(dl_label, data=db_content, file_name=dl_name, mime=dl_mime)

            if st.button(T("close_history")):
                del st.session_state.selected_history_id
                st.rerun()

        elif analyze_btn:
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
                detected_lang = detect_text_language(final_text)
                out_lang = detected_lang if out_lang_choice == "auto" else out_lang_choice

                past_memory = get_memory_context()

                chunks = chunk_text(final_text, max_chars=11000, overlap_chars=400)
                total_chunks = len(chunks)

                if mode == "Teacher Mode":
                    per_chunk_q = max(2, round(total_q_select / total_chunks))
                elif mode == "Study Mode" and study_output_type == "quiz":
                    per_chunk_q = max(2, round(5 / total_chunks))
                elif mode == "Study Mode":
                    per_chunk_q = max(1, round(3 / total_chunks))
                else:
                    per_chunk_q = 3

                inp_disp = LANG_UI[ui_lang][detected_lang]
                out_disp = LANG_UI[ui_lang][out_lang]
                dark_box(
                    T("chunk_info", chars=len(final_text), parts=total_chunks)
                    + " | "
                    + T("input_lang_info", inp=inp_disp, out=out_disp)
                )

                exhausted_models = set()
                exhausted_lock = threading.Lock()

                def generate_with_fallback(prompt):
                    last_err = None
                    for model_name, timeout_sec in MODEL_CHAIN:
                        with exhausted_lock:
                            if model_name in exhausted_models:
                                continue

                        try:
                            m = genai.GenerativeModel(model_name)
                            resp = m.generate_content(
                                prompt,
                                generation_config={"max_output_tokens": 4096},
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

                    raise Exception(f"All models exhausted/failed. Last error: {last_err}")

                def process_chunk(chunk_data):
                    i, chunk = chunk_data
                    part_index = i + 1
                    part_total = total_chunks
                    try:
                        if mode == "Study Mode":
                            if study_output_type == "quiz":
                                base_prompt = build_quiz_prompt(out_lang, part_index, part_total, per_chunk_q)
                            else:
                                base_prompt = build_study_prompt(out_lang, part_index, part_total, per_chunk_q)
                        elif mode == "Teacher Mode":
                            base_prompt = build_teacher_prompt(out_lang, part_index, part_total, per_chunk_q)
                        else:
                            base_prompt = build_philosophy_prompt(out_lang, part_index, part_total)

                        if past_memory:
                            base_prompt += f"\n\n[System memory - keep in mind]:\n{past_memory}"

                        full_prompt = f"{base_prompt}\n\nText (part {part_index} of {part_total}):\n{chunk}"
                        text_out, used_model = generate_with_fallback(full_prompt)
                        return i, text_out, used_model, None
                    except Exception as e:
                        return i, None, None, f"Part {part_index} error: {str(e)}"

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
                        used_models.add(used_model)
                    progress_bar.progress(1.0)
                else:
                    status_text.markdown(T("processing_multi", n=total_chunks))
                    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                        futures = {executor.submit(process_chunk, task): task for task in tasks}
                        for future in concurrent.futures.as_completed(futures):
                            i, text_out, used_model, err = future.result()
                            if err:
                                errors.append(err)
                            else:
                                results[i] = text_out
                                used_models.add(used_model)
                            completed += 1
                            elapsed = int(time.time() - start_all)
                            progress_bar.progress(completed / total_chunks)
                            status_text.markdown(T("part_done", done=completed, total=total_chunks, sec=elapsed))

                status_text.empty()
                progress_bar.empty()
                total_elapsed = int(time.time() - start_all)

                if used_models:
                    dark_box(T("models_used", models=", ".join(used_models), sec=total_elapsed))

                if errors:
                    dark_box("❌ " + "<br>".join(errors), border_color="#F44336")

                combined_response_text = "\n".join([r for r in results if r])

                if not combined_response_text.strip():
                    dark_box("❌ No response received from AI.", border_color="#F44336")
                else:
                    response_text = (
                        combined_response_text
                        .replace(r'\times', '×')
                        .replace(r'\mu', 'μ')
                        .replace(r'\sin', 'sin')
                        .replace(r'\cos', 'cos')
                        .replace(r'\theta', 'θ')
                        .replace(r'\frac', '')
                        .replace(r'\rightleftharpoons', '⇌')
                        .replace(r'\leftrightharpoons', '⇌')
                        .replace(r'\Delta', 'Δ')
                        .replace('\\', '')
                    )

                    dark_box(T("success_analysis", sec=total_elapsed), border_color="#4CAF50")
                    st.markdown(T("view_output_header"))

                    if mode == "Study Mode" and study_output_type == "study_guide":
                        clean_text = re.sub(r'```html\n?', '', response_text)
                        clean_text = re.sub(r'```\n?', '', clean_text)
                        final_html = wrap_dark_html(clean_text, title=T("title_study"), lang=out_lang)
                        components.html(final_html, height=650, scrolling=True)
                        st.download_button(T("dl_study_html"), data=final_html, file_name="study_guide.html", mime="text/html")
                        save_to_history("Study Mode", final_html)

                    elif mode == "Study Mode" and study_output_type == "quiz":
                        quiz_parts = []
                        for r in results:
                            if r:
                                c = re.sub(r'```html\n?', '', r)
                                c = re.sub(r'```\n?', '', c)
                                quiz_parts.append(c)
                        final_html = wrap_dark_html("\n<hr>\n".join(quiz_parts), title=T("title_quiz"), lang=out_lang)
                        components.html(final_html, height=650, scrolling=True)
                        st.download_button(T("dl_quiz_html"), data=final_html, file_name="quiz.html", mime="text/html")
                        save_to_history("Study Mode", final_html)

                    elif mode == "Teacher Mode":
                        clean_response = re.sub(r'```markdown\n?', '', response_text)
                        clean_response = re.sub(r'```\n?', '', clean_response)
                        final_html = md_to_dark_html(clean_response, title=T("title_teacher", n=total_q_select), lang=out_lang)
                        components.html(final_html, height=650, scrolling=True)
                        st.download_button(T("dl_teacher_html"), data=final_html, file_name="teacher_exam.html", mime="text/html")
                        st.download_button(T("dl_teacher_md"), data=clean_response, file_name="teacher_exam.md", mime="text/markdown")
                        save_to_history("Teacher Mode", final_html)

                    else:
                        clean_response = re.sub(r'```markdown\n?', '', response_text)
                        clean_response = re.sub(r'```\n?', '', clean_response)
                        final_html = md_to_dark_html(clean_response, title=T("title_phil"), lang=out_lang)
                        components.html(final_html, height=650, scrolling=True)
                        st.download_button(T("dl_phil_html"), data=final_html, file_name="philosophy_analysis.html", mime="text/html")
                        save_to_history("Philosophy Mode", final_html)

                    with st.spinner(T("memory_spinner")):
                        try:
                            mem_prompt = f"Write a 2-line summary of the following analysis for system memory:\n{combined_response_text[:3000]}"
                            mem_text, _ = generate_with_fallback(mem_prompt)
                            save_memory(mem_text.strip())
                        except Exception:
                            pass
