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
# HELPER: CUSTOM DARK BOXES
# ------------------------------------------
def dark_box(text, border_color="#c6a87c", bg="#1a1a1a", text_color="#ffffff"):
    html = (
        f'<div style="background-color:{bg}; color:{text_color}; '
        f'border:1px solid {border_color}; border-radius:10px; '
        f'padding:12px 15px; margin:8px 0; direction:rtl; text-align:right; '
        f'font-family:Tahoma,sans-serif; font-size:15px; line-height:1.7;">'
        f'{text}</div>'
    )
    st.markdown(html, unsafe_allow_html=True)

# ------------------------------------------
# SUPABASE DATABASE SETUP
# ------------------------------------------
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")

supabase = None
supabase_error = ""

if not SUPABASE_URL or not SUPABASE_KEY:
    supabase_error = "SUPABASE_URL یا SUPABASE_KEY در Secrets وجود ندارد."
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
# CHUNKING FUNCTION WITH OVERLAP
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
# HELPER: DARK HTML WRAPPER FOR OUTPUTS
# ------------------------------------------
def wrap_dark_html(body_content, title="Philo-AI"):
    return f"""
    <!DOCTYPE html>
    <html lang="fa" dir="rtl">
    <head>
        <meta charset="UTF-8">
        <title>{title}</title>
        <style>
            body {{
                background-color: #0a0b10;
                color: #ffffff !important;
                font-family: Tahoma, sans-serif;
                padding: 22px;
                line-height: 1.9;
                direction: rtl;
                text-align: right;
                margin: 0;
            }}
            p, span, li, td, th, blockquote, div {{ color: #ffffff !important; }}
            h1, h2, h3, h4 {{
                color: #c6a87c !important;
                border-bottom: 1px solid #333;
                padding-bottom: 6px;
                margin-top: 22px;
            }}
            strong, b {{ color: #ffd700 !important; }}
            ul, ol {{ padding-right: 25px; }}
            li {{ margin-bottom: 8px; }}
            details {{
                margin-bottom: 15px;
                background: #1a1a1a;
                padding: 12px;
                border-radius: 8px;
                border: 1px solid #333;
            }}
            summary {{ color: gold; cursor: pointer; font-weight: bold; }}
            code {{
                background-color: #1a1a1a;
                color: #ffd700;
                padding: 2px 6px;
                border-radius: 4px;
            }}
        </style>
    </head>
    <body>
        <h1 style="text-align:center; color:#c6a87c;">🏛️ {title}</h1>
        {body_content}
    </body>
    </html>
    """

def md_to_dark_html(md_text, title="Philo-AI"):
    html_body = markdown.markdown(md_text, extensions=['extra', 'nl2br', 'sane_lists'])
    return wrap_dark_html(html_body, title=title)

# ------------------------------------------
# PROMPTS
# ------------------------------------------
STUDY_MODE_SYSTEM_PROMPT = (
    "You are a brilliant, no-nonsense Iranian Konkur tutor. Simplify the textbook text into fluent Persian for a high school student. "
    "CRITICAL: This text may be part {part_index} of {part_total}. Analyze ONLY this part without repeating previous parts. "
    "Structure the output in valid HTML with these exact sections:\n"
    "<h3>۱. خلاصه مفهومی و ساده‌شده</h3>\n"
    "<h3>۲. تعاریف کلیدی و نکات امتحانی/کنکوری</h3>\n"
    "<h3>۳. سه تله تستی مهم (Konkur Traps)</h3>\n"
    "<h3>۴. شگرد حفظی (Mnemonic)</h3>\n"
    "<h3>۵. آزمونک سریع (Quick Quiz)</h3> (Generate exactly {quiz_count} multiple-choice questions with 4 options each)\n\n"
    "CRITICAL MATH RULES:\n"
    "1. DO NOT USE LATEX. NEVER use the backslash character '\\'. Do not write \\frac, \\sin, or \\theta.\n"
    "2. Write fractions as (numerator / denominator). Example: (V_0 * sin(x) / g).\n"
    "3. Use actual Unicode symbols: θ instead of theta, π for pi, √ for square root, ^ for power.\n\n"
    "CRITICAL FORMATTING RULES:\n"
    "1. DO NOT USE MARKDOWN TABLES. Use HTML <ul> and <li> for bullet points.\n"
    "2. Write the ENTIRE output in valid HTML format. Use <h3> for headers, <p> for paragraphs, <ul><li> for lists, and <strong> for bold text. Do NOT use markdown ** or ###.\n"
    "3. DO NOT GENERATE ANY JSON DATA OR GRAPH DATA.\n"
    "4. For the quick quiz options, use this HTML flexbox grid format: "
    '<div style="display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 15px;">'
    '<div style="border: 2px solid #555; padding: 10px 15px; border-radius: 8px; flex: 1; min-width: 120px; text-align: center;">گزینه ۱: [متن]</div>'
    '<div style="border: 2px solid #555; padding: 10px 15px; border-radius: 8px; flex: 1; min-width: 120px; text-align: center;">گزینه ۲: [متن]</div>'
    '<div style="border: 2px solid #555; padding: 10px 15px; border-radius: 8px; flex: 1; min-width: 120px; text-align: center;">گزینه ۳: [متن]</div>'
    '<div style="border: 2px solid #555; padding: 10px 15px; border-radius: 8px; flex: 1; min-width: 120px; text-align: center;">گزینه ۴: [متن]</div>'
    '</div>. '
    "Inside a details element, show the correct option in green and the wrong options in red: "
    '<details><summary style="cursor: pointer; color: gold;">مشاهده پاسخ صحیح</summary>'
    "<p>پاسخ صحیح: <span style=\"color: #4CAF50; font-weight: bold;\">(متن گزینه درست)</span></p>"
    "<p>گزینه‌های نادرست: <span style=\"color: #F44336;\">گزینه‌های غلط</span></p></details>.\n"
    "CRITICAL: Do NOT wrap your HTML output in Markdown code blocks (no ```html). Just output the raw HTML tags directly."
)

QUIZ_MODE_SYSTEM_PROMPT = r"""You are a strict Iranian teacher. Based only on the provided text (part {part_index} of {part_total}), create exactly {quiz_count} multiple-choice questions with 4 options each. Write all question text and options in fluent Persian.

Return ONLY a complete, valid, self-contained HTML snippet. Do not wrap it in Markdown or ```html code fences. Wrap the entire generated output—including the style element, all question and general text, buttons, and script—inside exactly one outer div with this exact inline style: <div style="color: #ffffff; font-family: Tahoma, sans-serif; direction: rtl; text-align: right;"> ... </div>. Do not leave any text outside this wrapper. Include a <style> element, the questions and buttons, then a <script> element at the very end inside the wrapper.

For each question, write the question first, then show its 4 options as buttons stacked vertically. Every button MUST have class="q-btn", a matching data-group attribute, and data-correct="true" only on the correct option. Use onclick="checkAnswer(this, false, 'q1')" for wrong options and onclick="checkAnswer(this, true, 'q1')" for the correct option. The visible option text MUST be inside a span. Example:
<button class="q-btn" data-group="q1" data-correct="false" onclick="checkAnswer(this, false, 'q1')"><span>گزینه ۱</span></button>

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

TEACHER_MODE_SYSTEM_PROMPT = (
    "You are an expert Iranian exam designer and teacher. Based on the provided textbook text (part {part_index} of {part_total}), "
    "generate exactly {q_count} high-quality, conceptual multiple-choice questions (4 options each). "
    "The questions must be deep and analytical, not just rote memorization. "
    "Include common student misconceptions as wrong options (distractors). "
    "At the very end, provide a detailed Answer Key (پاسخنامه تشریحی) explaining why the correct answer is right and why the distractors are wrong. "
    "Write the output in standard Markdown format. NEVER use Markdown tables. Keep it clear and structured."
)

PHILOSOPHY_MODE_SYSTEM_PROMPT = (
    "You are a world-class philosophy tutor. Respond ENTIRELY in Persian. "
    "Based on the provided text (part {part_index} of {part_total}), write a deep, structured philosophical analysis in standard Markdown with these sections:\n"
    "## ۱. تز اصلی و مسئله محوری\n"
    "## ۲. مفاهیم و اصطلاحات کلیدی\n"
    "## ۳. استدلال‌ها، نقدها و تناقض‌های درونی\n"
    "## ۴. نسبت با فیلسوفان دیگر (هگل، کانت، نیچه، دلوز، فوکو در صورت ربط)\n"
    "## ۵. سه پرسش تأملی برای تعمیق\n"
    "Keep it dense, sharp, and non-generic."
)

# ------------------------------------------
# PAGE CONFIG & UI STYLING
# ------------------------------------------
st.set_page_config(page_title="Philo-AI | پریمیوم", page_icon="🏛️", layout="wide")

st.markdown("""
<style>
    .stApp, header[data-testid="stHeader"] {
        background-color: #0a0b10 !important;
    }

    .stApp p, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6 {
        color: #ffffff !important;
        text-align: right !important;
        direction: rtl !important;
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
        direction: rtl !important;
        text-align: right !important;
        border: 1px solid #333 !important;
        border-radius: 8px !important;
    }

    /* =========================================================
       دکمه منو: مربع کوچک، تیره با حاشیه طلایی و آیکون ☰
       ========================================================= */
    div[data-testid="stSidebarCollapsedControl"],
    div[data-testid="collapsedControl"],
    button[data-testid="stExpandSidebarButton"],
    [data-testid="stSidebarCollapsedControl"] button {
        background-color: #14151b !important;
        border: 1.5px solid #c6a87c !important;
        border-radius: 10px !important;
        width: 42px !important;
        height: 42px !important;
        min-width: 42px !important;
        min-height: 42px !important;
        max-width: 42px !important;
        max-height: 42px !important;
        padding: 0 !important;
        margin: 8px !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        box-shadow: 0 0 10px rgba(198, 168, 124, 0.35) !important;
        cursor: pointer !important;
        transition: 0.25s !important;
    }

    div[data-testid="stSidebarCollapsedControl"]:hover,
    div[data-testid="collapsedControl"]:hover,
    button[data-testid="stExpandSidebarButton"]:hover,
    [data-testid="stSidebarCollapsedControl"] button:hover {
        background-color: #c6a87c !important;
        border-color: #ffd700 !important;
        box-shadow: 0 0 14px rgba(255, 215, 0, 0.55) !important;
    }
    div[data-testid="stSidebarCollapsedControl"]:hover::after,
    div[data-testid="collapsedControl"]:hover::after,
    button[data-testid="stExpandSidebarButton"]:hover::after,
    [data-testid="stSidebarCollapsedControl"] button:hover::after {
        color: #000000 !important;
    }

    /* مخفی کردن آیکون خراب متریال */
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

    /* آیکون سه‌خطی تمیز */
    div[data-testid="stSidebarCollapsedControl"] button::after,
    div[data-testid="collapsedControl"] button::after,
    button[data-testid="stExpandSidebarButton"]::after,
    div[data-testid="stSidebarCollapsedControl"]::after,
    div[data-testid="collapsedControl"]::after {
        content: "☰" !important;
        color: #c6a87c !important;
        font-family: Tahoma, sans-serif !important;
        font-size: 22px !important;
        line-height: 1 !important;
        font-weight: 900 !important;
        display: block !important;
    }
    /* ========================================================= */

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
""", unsafe_allow_html=True)

# ------------------------------------------
# UI
# ------------------------------------------
st.title("🏛️ فیلسوف‌یار (Philo-AI)")
st.markdown("<h4 style='color: #8a8d96; font-weight: 300; text-align: center;'>دستیار هوشمند تحلیل متون | نسخه پریمیوم حرفه‌ای</h4>", unsafe_allow_html=True)

if supabase_error:
    dark_box(f"⚠️ خطای Supabase: {supabase_error}", border_color="#F44336")
if "db_last_error" in st.session_state:
    dark_box(f"⚠️ {st.session_state['db_last_error']}", border_color="#ffd700")

st.sidebar.markdown("### 💎 وضعیت حساب کاربری")
st.sidebar.markdown(
    "<div style='background:#1a1a1a; color:#4CAF50; border:1px solid #c6a87c; border-radius:8px; padding:8px; text-align:center; font-weight:bold;'>پلن رایگان (Free Plan)</div>",
    unsafe_allow_html=True
)
st.sidebar.progress(0.3)
st.sidebar.caption("تحلیل‌های باقی‌مانده: ۲ از ۳")
st.sidebar.markdown("<hr>", unsafe_allow_html=True)

mode = st.sidebar.radio("حالت پردازش", ("Philosophy Mode", "Study Mode", "Teacher Mode"))

st.sidebar.markdown("---")
st.sidebar.markdown("### 📜 تاریخچه تحلیل‌ها")
history_items = get_history()
if not history_items:
    st.sidebar.markdown(
        "<div style='background:#1a1a1a; color:#cccccc; border:1px solid #333; border-radius:8px; padding:8px; text-align:right;'>هنوز تحلیلی انجام نشده است.</div>",
        unsafe_allow_html=True
    )
else:
    for item in history_items:
        item_id, item_mode, item_time = item
        if st.sidebar.button(f"🔹 {item_mode} - {item_time}", key=item_id):
            st.session_state.selected_history_id = item_id

api_key = os.environ.get("GEMINI_API_KEY")

if not api_key:
    dark_box("❌ کلید API پیدا نشد! GEMINI_API_KEY را در Secrets چک کن.", border_color="#F44336")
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
            "429" in e or
            "quota" in e or
            "resource_exhausted" in e or
            "rate limit" in e or
            "404" in e or
            "not found" in e or
            "504" in e or
            "deadline expired" in e or
            "503" in e or
            "unavailable" in e or
            "timeout" in e
        )

    col1, col2 = st.columns([1, 1])

    with col1:
        st.markdown("### 📜 ورودی متن")
        source_text = st.text_area("متن خود را پیست کنید:", height=250)

        study_output_type = "جزوه درسی (Study Guide)"
        if mode == "Study Mode":
            study_output_type = st.radio("نوع خروجی (Output Type):", ("جزوه درسی (Study Guide)", "آزمون تستی (Quiz)"))

        total_q_select = 20
        if mode == "Teacher Mode":
            total_q_select = st.selectbox("تعداد کل سؤالات:", (10, 20, 30), index=1)

        uploaded_pdf = st.file_uploader("یا فایل PDF را آپلود کنید (حداکثر ۲۰۰ صفحه)", type="pdf")
        analyze_btn = st.button("پردازش و تحلیل پریمیوم 🚀")

    with col2:
        st.markdown("### 🦉 تحلیل و خروجی")

        if "selected_history_id" in st.session_state:
            item_id = st.session_state.selected_history_id
            db_item = get_history_item(item_id)

            if db_item:
                db_mode, db_content = db_item
                dark_box(f"📜 در حال نمایش تاریخچه: <strong>{db_mode}</strong>")

                if db_content.strip().startswith("<!DOCTYPE") or db_content.strip().startswith("<html") or db_content.strip().startswith("<div"):
                    components.html(db_content, height=800, scrolling=True)
                else:
                    components.html(md_to_dark_html(db_content, title=db_mode), height=800, scrolling=True)

                st.download_button("📥 دانلود فایل (HTML)", data=db_content, file_name="history_output.html", mime="text/html")

            if st.button("بستن تاریخچه و بازگشت"):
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
                    dark_box(f"❌ خطا در خواندن PDF: {e}", border_color="#F44336")
            elif source_text:
                final_text = source_text

            if not final_text.strip() or len(final_text.strip()) < 40:
                dark_box("⚠️ متن معتبری پیدا نشد. اگر PDF اسکن‌شده (عکس‌دار) است، متن آن قابل استخراج نیست؛ متن را پیست کن.", border_color="#ffd700")
            else:
                past_memory = get_memory_context()

                chunks = chunk_text(final_text, max_chars=11000, overlap_chars=400)
                total_chunks = len(chunks)

                if mode == "Teacher Mode":
                    per_chunk_q = max(2, round(total_q_select / total_chunks))
                elif mode == "Study Mode" and study_output_type == "آزمون تستی (Quiz)":
                    per_chunk_q = max(2, round(5 / total_chunks))
                else:
                    per_chunk_q = 3

                dark_box(
                    f"📄 طول متن: <strong>{len(final_text)}</strong> کاراکتر | "
                    f"تعداد بخش‌ها: <strong>{total_chunks}</strong> (پردازش موازی پریمیوم)"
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

                    raise Exception(f"همه مدل‌ها قفل/خطا دادند. آخرین خطا: {last_err}")

                def process_chunk(chunk_data):
                    i, chunk = chunk_data
                    part_index = i + 1
                    part_total = total_chunks
                    try:
                        if mode == "Study Mode":
                            if study_output_type == "آزمون تستی (Quiz)":
                                base_prompt = QUIZ_MODE_SYSTEM_PROMPT.format(
                                    part_index=part_index,
                                    part_total=part_total,
                                    quiz_count=per_chunk_q
                                )
                            else:
                                base_prompt = STUDY_MODE_SYSTEM_PROMPT.format(
                                    part_index=part_index,
                                    part_total=part_total,
                                    quiz_count=per_chunk_q
                                )
                        elif mode == "Teacher Mode":
                            base_prompt = TEACHER_MODE_SYSTEM_PROMPT.format(
                                part_index=part_index,
                                part_total=part_total,
                                q_count=per_chunk_q
                            )
                        else:
                            base_prompt = PHILOSOPHY_MODE_SYSTEM_PROMPT.format(
                                part_index=part_index,
                                part_total=part_total
                            )

                        if past_memory:
                            base_prompt += f"\n\n[حافظه سیستم - به این موارد توجه کن]:\n{past_memory}"

                        full_prompt = f"{base_prompt}\n\nمتن بخش {part_index} از {part_total}:\n{chunk}"
                        text_out, used_model = generate_with_fallback(full_prompt)
                        return i, text_out, used_model, None
                    except Exception as e:
                        return i, None, None, f"خطای بخش {part_index}: {str(e)}"

                progress_bar = st.progress(0)
                status_text = st.empty()
                start_all = time.time()

                results = [None] * total_chunks
                errors = []
                used_models = set()
                completed = 0

                tasks = [(i, chunk) for i, chunk in enumerate(chunks)]

                if total_chunks == 1:
                    status_text.markdown("⏳ **در حال تحلیل بخش ۱ از ۱...**")
                    i, text_out, used_model, err = process_chunk(tasks[0])
                    if err:
                        errors.append(err)
                    else:
                        results[i] = text_out
                        used_models.add(used_model)
                    progress_bar.progress(1.0)
                else:
                    status_text.markdown(f"⏳ **در حال پردازش موازی {total_chunks} بخش...**")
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
                            status_text.markdown(
                                f"✅ **{completed} از {total_chunks} بخش تمام شد** | ⏱ {elapsed} ثانیه"
                            )

                status_text.empty()
                progress_bar.empty()

                total_elapsed = int(time.time() - start_all)

                if used_models:
                    dark_box(
                        f"🤖 مدل(های) استفاده‌شده: <strong>{', '.join(used_models)}</strong> | "
                        f"⏱ زمان کل: <strong>{total_elapsed} ثانیه</strong>"
                    )

                if errors:
                    dark_box("❌ " + "<br>".join(errors), border_color="#F44336")

                combined_response_text = "\n".join([r for r in results if r])

                if not combined_response_text.strip():
                    dark_box("❌ پاسخی از هوش مصنوعی دریافت نشد.", border_color="#F44336")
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

                    dark_box(f"✅ تحلیل با موفقیت انجام شد! (⏱ {total_elapsed} ثانیه)", border_color="#4CAF50")
                    st.markdown("<h4 style='color:#c6a87c; text-align:right; margin-top:10px;'>🦉 مشاهده تحلیل و جزوه</h4>", unsafe_allow_html=True)

                    if mode == "Study Mode" and study_output_type == "جزوه درسی (Study Guide)":
                        clean_text = re.sub(r'```html\n?', '', response_text)
                        clean_text = re.sub(r'```\n?', '', clean_text)
                        final_html = wrap_dark_html(clean_text, title="جزوه درسی Philo-AI")
                        components.html(final_html, height=650, scrolling=True)
                        st.download_button("📥 دانلود جزوه (HTML)", data=final_html, file_name="study_guide.html", mime="text/html")
                        save_to_history("Study Mode", final_html)

                    elif mode == "Study Mode" and study_output_type == "آزمون تستی (Quiz)":
                        quiz_parts = []
                        for idx, r in enumerate(results):
                            if r:
                                c = re.sub(r'```html\n?', '', r)
                                c = re.sub(r'```\n?', '', c)
                                quiz_parts.append(c)
                        final_html = wrap_dark_html("\n<hr>\n".join(quiz_parts), title="آزمون تستی Philo-AI")
                        components.html(final_html, height=650, scrolling=True)
                        st.download_button("📥 دانلود آزمون (HTML)", data=final_html, file_name="quiz.html", mime="text/html")
                        save_to_history("Study Mode (Quiz)", final_html)

                    elif mode == "Teacher Mode":
                        clean_response = re.sub(r'```markdown\n?', '', response_text)
                        clean_response = re.sub(r'```\n?', '', clean_response)
                        final_html = md_to_dark_html(clean_response, title=f"آزمون مفهومی {total_q_select} سؤالی")
                        components.html(final_html, height=650, scrolling=True)
                        st.download_button("📥 دانلود آزمون (HTML)", data=final_html, file_name="teacher_exam.html", mime="text/html")
                        st.download_button("📥 دانلود متن خام (Markdown)", data=clean_response, file_name="teacher_exam.md", mime="text/markdown")
                        save_to_history("Teacher Mode", final_html)

                    else:
                        clean_response = re.sub(r'```markdown\n?', '', response_text)
                        clean_response = re.sub(r'```\n?', '', clean_response)
                        final_html = md_to_dark_html(clean_response, title="تحلیل فلسفی Philo-AI")
                        components.html(final_html, height=650, scrolling=True)
                        st.download_button("📥 دانلود تحلیل (HTML)", data=final_html, file_name="philosophy_analysis.html", mime="text/html")
                        save_to_history("Philosophy Mode", final_html)

                    with st.spinner("در حال به‌روزرسانی حافظه..."):
                        try:
                            mem_prompt = f"خلاصه‌ای در حد ۲ خط از تحلیل زیر بنویس:\n{combined_response_text[:3000]}"
                            mem_text, _ = generate_with_fallback(mem_prompt)
                            save_memory(mem_text.strip())
                        except:
                            pass
