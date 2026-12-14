import streamlit as st
import streamlit.components.v1 as components
import os
import time
import json
import re
import uuid
import datetime
import traceback
import google.generativeai as genai
from pypdf import PdfReader
from supabase import create_client, Client
import concurrent.futures

# ------------------------------------------
# SUPABASE DATABASE SETUP
# ------------------------------------------
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")

supabase = None
if SUPABASE_URL and SUPABASE_KEY:
    try:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception as e:
        st.error(f"خطا در اتصال به دیتابیس Supabase: {e}")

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
        print(f"History Save Error: {e}")

def get_history():
    if not supabase:
        return []
    try:
        res = supabase.table("history").select("id, mode, timestamp").order("timestamp", desc=True).limit(10).execute()
        return [(r["id"], r["mode"], r["timestamp"]) for r in res.data]
    except Exception as e:
        print(f"History Fetch Error: {e}")
        return []

def get_history_item(item_id):
    if not supabase:
        return None
    try:
        res = supabase.table("history").select("mode, content").eq("id", item_id).execute()
        if res.data and len(res.data) > 0:
            return res.data[0]["mode"], res.data[0]["content"]
    except Exception as e:
        print(f"History Item Error: {e}")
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
        print(f"Memory Save Error: {e}")

def get_memory_context():
    if not supabase:
        return ""
    try:
        rows = supabase.table("memory").select("summary").order("id", desc=True).limit(3).execute().data
        if rows:
            return "\n".join([f"- {r['summary']}" for r in rows])
    except Exception as e:
        print(f"Memory Fetch Error: {e}")
    return ""

# ------------------------------------------
# CHUNKING FUNCTION
# ------------------------------------------
def chunk_text(text, max_chars=15000):
    chunks = []
    current_chunk = ""
    for paragraph in text.split('\n'):
        if len(current_chunk) + len(paragraph) < max_chars:
            current_chunk += paragraph + '\n'
        else:
            if current_chunk:
                chunks.append(current_chunk)
            current_chunk = paragraph + '\n'
    if current_chunk:
        chunks.append(current_chunk)
    return chunks

# ------------------------------------------
# PROMPTS
# ------------------------------------------
STUDY_MODE_SYSTEM_PROMPT = (
    "You are a brilliant, no-nonsense Iranian Konkur tutor. Your job is to take "
    "heavy textbook text and simplify it into fluent, easy-to-understand Persian for a high school student. "
    "Break down complex concepts into bullet points. Highlight key definitions and likely exam questions. "
    "CRITICAL: You must also extract 3 'Konkur Traps' (تله‌های تستی) and explain why students fall for them. "
    "Provide one mnemonic (شگرد حفظی) for the most difficult concept. Do not use academic jargon. "
    "\n\n"
    "CRITICAL MATH RULES:\n"
    "1. DO NOT USE LATEX. NEVER use the backslash character '\'. Do not write \frac, \sin, or \theta.\n"
    "2. Write fractions as (numerator / denominator). Example: (V_0 * sin(x) / g).\n"
    "3. Use actual Unicode symbols: θ instead of theta, π for pi, √ for square root, ^ for power.\n"
    "\n"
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
    "<p>گزینه‌های نادرست: <span style=\"color: #F44336;\">گزینه‌های غلط</span></p></details>. "
    "\n\n"
    "At the very end of the study guide, add a section titled exactly "
    "'<h3>۵. آزمونک سریع (Quick Quiz)</h3>'. Generate exactly 3 multiple-choice questions based on the text. "
    "CRITICAL: Do NOT wrap your HTML output in Markdown code blocks (no ```html). Just output the raw HTML tags directly."
)

QUIZ_MODE_SYSTEM_PROMPT = r"""You are a strict Iranian teacher. Based only on the provided text, create exactly 5 multiple-choice questions with 4 options each. Write all question text and options in fluent Persian.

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
    "You are an expert Iranian exam designer and teacher. Based on the provided textbook text, "
    "generate exactly 20 high-quality, conceptual multiple-choice questions (4 options each). "
    "The questions must be deep and analytical, not just rote memorization. "
    "Include common student misconceptions as wrong options (distractors). "
    "At the very end, provide a detailed Answer Key (پاسخنامه تشریحی) explaining why the correct answer is right and why the distractors are wrong. "
    "Write the entire output in standard Markdown format. NEVER use Markdown tables."
)

# ------------------------------------------
# PAGE CONFIG & UI STYLING
# ------------------------------------------
st.set_page_config(page_title="Philo-AI | پریمیوم", page_icon="🏛️", layout="wide")

st.markdown("""
<style>
    .stApp { background-color: #0a0b10 !important; }
    header[data-testid="stHeader"] { background-color: #0a0b10 !important; }
    .stApp p, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6 {
        color: #ffffff !important; 
        text-align: right !important; 
        direction: rtl !important; 
        font-family: 'Vazirmatn', Tahoma, sans-serif !important;
    }
    .stApp h1, .stApp h2, .stApp h3 { color: #c6a87c !important; border-bottom: 1px solid #333; }
    .stTextArea textarea, .stTextInput input { 
        background-color: #121212 !important; 
        color: #ffffff !important; 
        direction: rtl !important; 
        text-align: right !important;
        border: 1px solid #333 !important; 
        border-radius: 8px !important; 
    }
    button[data-testid="stSidebarCollapsedControl"] { font-size: 0 !important; }
    button[data-testid="stSidebarCollapsedControl"] svg { display: none !important; }
    button[data-testid="stSidebarCollapsedControl"]::after {
        content: "☰" !important;
        font-size: 26px !important;
        color: #000000 !important;
        font-family: sans-serif !important;
        font-weight: bold !important;
    }
    button[data-testid="stSidebarCollapsedControl"] {
        background-color: #c6a87c !important;
        border-radius: 8px !important;
        width: 45px !important;
        height: 45px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        border: none !important;
        margin: 10px !important;
        box-shadow: 0 4px 6px rgba(0,0,0,0.3) !important;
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
    /* درست کردن باکس سفید فایل آپلود شده و اسم سفید روی سفید */
    [data-testid="stFileUploaderFile"] {
        background-color: #1a1a1a !important;
        border: 1px solid #444 !important;
        border-radius: 6px !important;
    }
    [data-testid="stFileUploaderFile"] * {
        color: #ffffff !important;
    }
    [data-testid="stFileUploaderFile"] small {
        color: #aaaaaa !important;
    }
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
    .stDownloadButton>button:hover { background-color: #333 !important; }
    [data-testid="stSidebar"] { background-color: #0e0e0e !important; border-left: 1px solid #222; }
    [data-testid="stSidebar"] * { color: #ffffff !important; }
    div[data-testid="stAlert"] { 
        background-color: #1a1a1a !important; 
        border: 1px solid #c6a87c !important; 
        border-radius: 8px;
    }
    div[data-testid="stAlert"] * { color: #ffffff !important; }
    .streamlit-expanderHeader { background-color: #1a1a1a !important; border-radius: 8px; color: #c6a87c !important; }
    .streamlit-expanderContent { background-color: #121212 !important; border: 1px solid #333; border-radius: 0 0 8px 8px; }
</style>
""", unsafe_allow_html=True)

# ------------------------------------------
# UI
# ------------------------------------------
st.title("🏛️ فیلسوف‌یار (Philo-AI)")
st.markdown("<h4 style='color: #8a8d96; font-weight: 300; text-align: center;'>دستیار هوشمند تحلیل متون | نسخه پریمیوم</h4>", unsafe_allow_html=True)

if not supabase:
    st.sidebar.error("⚠️ دیتابیس Supabase وصل نیست! کلیدها را در Secrets چک کن.")

st.sidebar.markdown("### 💎 وضعیت حساب کاربری")
st.sidebar.success("پلن رایگان (Free Plan)")
st.sidebar.progress(0.3)
st.sidebar.caption("تحلیل‌های باقی‌مانده: ۲ از ۳")
st.sidebar.markdown("<hr>", unsafe_allow_html=True)

mode = st.sidebar.radio("حالت پردازش", ("Philosophy Mode", "Study Mode", "Teacher Mode"))

st.sidebar.markdown("---")
st.sidebar.markdown("### 📜 تاریخچه تحلیل‌ها")
history_items = get_history()
if not history_items:
    st.sidebar.info("هنوز تحلیلی انجام نشده است.")
else:
    for item in history_items:
        item_id, item_mode, item_time = item
        if st.sidebar.button(f"🔹 {item_mode} - {item_time}", key=item_id):
            st.session_state.selected_history_id = item_id

api_key = os.environ.get("GEMINI_API_KEY")

if not api_key:
    st.error("کلید API پیدا نشد! لطفاً در Secrets، GEMINI_API_KEY را تنظیم کنید.")
else:
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('gemini-3.8-flash')
    
    col1, col2 = st.columns([1, 1])

    with col1:
        st.markdown("### 📜 ورودی متن")
        source_text = st.text_area("متن خود را پیست کنید:", height=250)
        
        study_output_type = "جزوه درسی (Study Guide)"
        if mode == "Study Mode":
            study_output_type = st.radio("نوع خروجی (Output Type):", ("جزوه درسی (Study Guide)", "آزمون تستی (Quiz)"))
        
        uploaded_pdf = st.file_uploader("یا فایل PDF را آپلود کنید (حداکثر ۲۰۰ صفحه)", type="pdf")
        analyze_btn = st.button("پردازش و تحلیل پریمیوم 🚀")

    with col2:
        st.markdown("### 🦉 تحلیل و خروجی")

        if "selected_history_id" in st.session_state:
            item_id = st.session_state.selected_history_id
            db_item = get_history_item(item_id)
            
            if db_item:
                db_mode, db_content = db_item
                st.info(f"در حال نمایش تاریخچه: {db_mode}")
                
                if db_mode in ["Study Mode", "Teacher Mode"]:
                    if db_mode == "Teacher Mode":
                        html_history = f"""
                        <div style="background-color: #0a0b10; color: #ffffff; font-family: Tahoma; direction: rtl; text-align: right; padding: 20px; line-height: 1.8;">
                            {db_content.replace(chr(10), '<br>')}
                        </div>
                        """
                        components.html(html_history, height=800, scrolling=True)
                        st.download_button("📥 دانلود فایل (Markdown)", data=db_content, file_name="history_output.md", mime="text/markdown")
                    else:
                        components.html(db_content, height=800, scrolling=True)
                        st.download_button("📥 دانلود فایل (HTML)", data=db_content, file_name="history_output.html", mime="text/html")
                else:
                    html_history = f"""
                    <div style="background-color: #0a0b10; color: #ffffff; font-family: Tahoma; direction: rtl; text-align: right; padding: 20px; line-height: 1.8;">
                        {db_content.replace(chr(10), '<br>')}
                    </div>
                    """
                    components.html(html_history, height=800, scrolling=True)
            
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
                    st.error(f"خطا در خواندن PDF: {e}")
            elif source_text:
                final_text = source_text

            if final_text:
                past_memory = get_memory_context()
                
                chunks = chunk_text(final_text, max_chars=15000)
                total_chunks = len(chunks)
                
                progress_bar = st.progress(0)
                status_text = st.empty()
                status_text.markdown(f"⏳ **در حال پردازش {total_chunks} بخش... لطفاً صبر کنید.**")

                if mode == "Study Mode":
                    sys_prompt = QUIZ_MODE_SYSTEM_PROMPT if study_output_type == "آزمون تستی (Quiz)" else STUDY_MODE_SYSTEM_PROMPT
                elif mode == "Teacher Mode":
                    sys_prompt = TEACHER_MODE_SYSTEM_PROMPT
                else:
                    sys_prompt = "You are a world-class philosophy tutor. Respond ENTIRELY in Persian."

                if past_memory:
                    sys_prompt += f"\n\n[حافظه سیستم - به این موارد توجه کن]:\n{past_memory}"

                def process_chunk(chunk_data):
                    i, chunk, total = chunk_data
                    try:
                        full_prompt = f"{sys_prompt}\n\nمتن اصلی (بخش {i+1} از {total}):\n{chunk}"
                        response = model.generate_content(
                            full_prompt,
                            request_options={"timeout": 60}
                        )
                        return i, response.text, None
                    except Exception as e:
                        return i, None, f"خطا در بخش {i+1}: {str(e)} | {traceback.format_exc()[-300:]}"

                results = [None] * total_chunks
                errors = []
                completed = 0

                # برای یک بخش، مستقیم و بدون ترد اجرا کن تا گیر نکنه
                if total_chunks == 1:
                    i, text, err = process_chunk((0, chunks[0], 1))
                    if err:
                        errors.append(err)
                    else:
                        results[0] = text
                    progress_bar.progress(1.0)
                else:
                    tasks = [(i, chunk, total_chunks) for i, chunk in enumerate(chunks)]
                    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
                        futures = {executor.submit(process_chunk, task): task for task in tasks}
                        for future in concurrent.futures.as_completed(futures):
                            i, text, err = future.result()
                            if err:
                                errors.append(err)
                            else:
                                results[i] = text
                            completed += 1
                            progress_bar.progress(completed / total_chunks)
                            status_text.markdown(f"✅ **{completed} از {total_chunks} بخش پردازش شد.**")

                status_text.empty()
                progress_bar.empty()

                if errors:
                    st.error("در پردازش خطا رخ داد:\n" + "\n".join(errors))

                combined_response_text = "\n".join([r for r in results if r])

                if not combined_response_text.strip():
                    st.error("پاسخی از هوش مصنوعی دریافت نشد.")
                else:
                    response_text = combined_response_text.replace(r'\times', '×').replace(r'\mu', 'μ').replace(r'\sin', 'sin').replace(r'\cos', 'cos').replace(r'\theta', 'θ').replace(r'\frac', '').replace(r'\rightleftharpoons', '⇌').replace(r'\leftrightharpoons', '⇌').replace(r'\Delta', 'Δ').replace('\\', '')

                    st.success("✅ تحلیل با موفقیت انجام شد!")

                    with st.expander("🦉 مشاهده تحلیل و جزوه (کلیک کنید)", expanded=True):
                        if mode == "Study Mode":
                            clean_text = re.sub(r'```html\n?', '', response_text)
                            clean_text = re.sub(r'```\n?', '', clean_text)
                            
                            full_dark_html = f"""
                            <!DOCTYPE html>
                            <html lang="fa" dir="rtl">
                            <head>
                                <meta charset="UTF-8">
                                <style>
                                    body {{ background-color: #121212; color: #ffffff !important; font-family: Tahoma, sans-serif; padding: 20px; line-height: 1.8; }}
                                    p, span, li, div {{ color: #ffffff !important; }}
                                    h1, h2, h3 {{ color: #c6a87c !important; border-bottom: 1px solid #333; padding-bottom: 5px; }}
                                    strong {{ color: #ffd700 !important; }}
                                    details {{ margin-bottom: 15px; background: #1a1a1a; padding: 10px; border-radius: 8px; }}
                                    summary {{ color: gold; cursor: pointer; font-weight: bold; }}
                                </style>
                            </head>
                            <body>
                                {clean_text}
                            </body>
                            </html>
                            """
                            components.html(full_dark_html, height=600, scrolling=True)
                            st.download_button("📥 دانلود فایل (HTML)", data=full_dark_html, file_name="study_guide.html", mime="text/html")
                            save_to_history("Study Mode", full_dark_html)

                        elif mode == "Teacher Mode":
                            clean_response = re.sub(r'```markdown\n?', '', response_text)
                            clean_response = re.sub(r'```\n?', '', clean_response)
                            st.markdown(f"<div style='color: #ffffff !important; direction: rtl; text-align: right;'>{clean_response}</div>", unsafe_allow_html=True)
                            st.download_button("📥 دانلود فایل (Markdown)", data=clean_response, file_name="teacher_exam.md", mime="text/markdown")
                            save_to_history("Teacher Mode", clean_response)

                        else:
                            st.markdown(f"<div style='color: #ffffff !important;'>{response_text}</div>", unsafe_allow_html=True)
                            save_to_history("Philosophy Mode", response_text)

                    with st.spinner("در حال به‌روزرسانی حافظه..."):
                        try:
                            mem_prompt = f"خلاصه‌ای در حد ۲ خط از تحلیل زیر بنویس تا در حافظه سیستم ذخیره شود:\n{combined_response_text[:5000]}"
                            mem_resp = model.generate_content(
                                mem_prompt,
                                request_options={"timeout": 30}
                            )
                            save_memory(mem_resp.text.strip())
                        except:
                            pass 

            else:
                st.warning("لطفاً متنی وارد کنید یا فایل PDF آپلود کنید.")
