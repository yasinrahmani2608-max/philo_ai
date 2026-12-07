import streamlit as st
import streamlit.components.v1 as components
import os
import time
import json
import re
import sqlite3
import uuid
from groq import Groq
from pypdf import PdfReader

# ------------------------------------------
# DATABASE SETUP (SQLite for History)
# ------------------------------------------
DB_FILE = 'philo_history.db'

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS history
                 (id TEXT PRIMARY KEY, mode TEXT, content TEXT, timestamp TEXT)''')
    conn.commit()
    conn.close()

def save_to_history(mode, content):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    item_id = str(uuid.uuid4())[:8]
    c.execute("INSERT INTO history VALUES (?, ?, ?, datetime('now', 'localtime'))", (item_id, mode, content))
    conn.commit()
    conn.close()
    return item_id

def get_history():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT id, mode, timestamp FROM history ORDER BY timestamp DESC LIMIT 10")
    rows = c.fetchall()
    conn.close()
    return rows

def get_history_item(item_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT mode, content FROM history WHERE id=?", (item_id,))
    row = c.fetchone()
    conn.close()
    return row

init_db()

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
    "generate exactly 10 high-quality, conceptual multiple-choice questions (4 options each). "
    "The questions must be deep and analytical, not just rote memorization. "
    "Include common student misconceptions as wrong options (distractors). "
    "At the very end, provide a detailed Answer Key (پاسخنامه تشریحی) explaining why the correct answer is right and why the distractors are wrong. "
    "Write the entire output in standard Markdown format. NEVER use Markdown tables."
)

# ------------------------------------------
# CORE FUNCTIONS
# ------------------------------------------
def call_groq(client, system_prompt, user_prompt, max_tokens, model_name="llama-3.3-70b-versatile"):
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": user_prompt})
    
    return client.chat.completions.create(
        messages=messages,
        model=model_name, 
        max_tokens=max_tokens,
    )

def extract_chunk_key_points(client, chunk):
    prompt = f"Extract the core concepts and key points from this text in 3 sentences max.\n\nText:\n{chunk}"
    
    max_retries = 5
    for attempt in range(max_retries):
        try:
            response = call_groq(client, None, prompt, max_tokens=300, model_name="llama-3.1-8b-instant")
            content = response.choices[0].message.content
            if content and content.strip():
                return content.strip()
            else:
                time.sleep(10) 
        except Exception as e:
            if "429" in str(e) or "rate limit" in str(e).lower():
                time.sleep(60)
            else:
                time.sleep(10) 
            
    raise Exception("API_LIMIT_REACHED")

# ------------------------------------------
# PAGE CONFIG & CSS
# ------------------------------------------
st.set_page_config(page_title="Philo-AI | کلاسیک", page_icon="🏛️", layout="wide")

st.markdown("""
<style>
    .stApp { background-color: #0a0b10; }
    .stMarkdown p, .stMarkdown span, .stMarkdown li, .stMarkdown h1, .stMarkdown h2, .stMarkdown h3 {
        color: #ffffff !important; text-align: right !important; direction: rtl !important; font-family: 'Vazirmatn', Tahoma, sans-serif !important;
    }
    .stMarkdown h1, .stMarkdown h2, .stMarkdown h3 { color: #c6a87c !important; border-bottom: 1px solid #333; }
    .stTextArea textarea { background-color: #1a1a1a !important; color: #ffffff !important; direction: rtl !important; }
    [data-testid="stSidebar"] { background-color: #121212 !important; }
    [data-testid="stSidebar"] * { color: #ffffff !important; }
</style>
""", unsafe_allow_html=True)

# ------------------------------------------
# UI
# ------------------------------------------
st.title("🏛️ فیلسوف‌یار (Philo-AI)")
st.markdown("<h4 style='color: #8a8d96; font-weight: 300; text-align: center;'>دستیار هوشمند تحلیل متون</h4>", unsafe_allow_html=True)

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

api_key = os.environ.get("GROQ_API_KEY")

if not api_key:
    st.error("کلید API پیدا نشد! لطفاً در Secrets، GROQ_API_KEY را تنظیم کنید.")
else:
    client = Groq(api_key=api_key)
    col1, col2 = st.columns([1, 1])

    with col1:
        st.markdown("### 📜 ورودی متن")
        source_text = st.text_area("متن خود را اینجا پیست کنید:", height=250)
        
        study_output_type = "جزوه درسی (Study Guide)"
        if mode == "Study Mode":
            study_output_type = st.radio("نوع خروجی (Output Type):", ("جزوه درسی (Study Guide)", "آزمون تستی (Quiz)"))
        
        uploaded_pdf = st.file_uploader("یا فایل PDF را آپلود کنید (حداکثر ۵۰ صفحه)", type="pdf")
        
        if uploaded_pdf:
            if uploaded_pdf.size > 10 * 1024 * 1024:
                st.warning("فایل شما بزرگتر از ۱۰ مگابایت است. لطفاً فایل‌های کوچکتر آپلود کنید.")

        analyze_btn = st.button("پردازش و تحلیل")

    with col2:
        st.markdown("### 🦉 تحلیل و خروجی")

        if "selected_history_id" in st.session_state:
            item_id = st.session_state.selected_history_id
            db_item = get_history_item(item_id)
            
            if db_item:
                db_mode, db_content = db_item
                st.info(f"در حال نمایش تاریخچه: {db_mode}")
                
                if db_mode == "Study Mode" or db_mode == "Teacher Mode":
                    components.html(db_content, height=800, scrolling=True)
                    st.download_button("دانلود فایل", data=db_content, file_name="history_output.html", mime="text/html")
                else:
                    st.markdown(db_content)
            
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
                status_text = st.empty()
                progress_bar = st.progress(0)
                all_notes = []
                
                is_chunked = len(final_text) > 2000 

                if is_chunked:
                    chunk_size = 2000
                    chunks = [final_text[i:i + chunk_size] for i in range(0, len(final_text), chunk_size)]
                    status_text.text(f"⏳ در حال پردازش {len(chunks)} بخش (ممکن است به دلیل محدودیت سرور کمی طول بکشد)...")
                    
                    chunk_failed = False
                    for idx, chunk in enumerate(chunks):
                        try:
                            note = extract_chunk_key_points(client, chunk)
                            all_notes.append(note)
                        except Exception as e:
                            chunk_failed = True
                            st.error("⚠️ سرور هوش مصنوعی به شدت محدود شده است. لطفاً ۲ دقیقه صبر کنید و دوباره تلاش کنید.")
                            break

                        progress_bar.progress((idx + 1) / (len(chunks) + 1))
                        status_text.text(f"⏳ پردازش بخش‌ها: {idx + 1} از {len(chunks)}")
                        time.sleep(5) 

                    if chunk_failed:
                        st.stop()
                
                else:
                    all_notes = [final_text]
                    status_text.text("⏳ در حال ارسال متن کامل برای تحلیل...")

                analysis_context = "\n\n".join(all_notes)

                if mode == "Study Mode":
                    if study_output_type == "آزمون تستی (Quiz)":
                        final_system_prompt = QUIZ_MODE_SYSTEM_PROMPT
                        final_prompt = f"متن کامل درس:\n{analysis_context}\n\nبر اساس این متن، دقیقاً ۵ سؤال تستی با ۴ گزینه بساز."
                    else:
                        final_system_prompt = STUDY_MODE_SYSTEM_PROMPT
                        final_prompt = f"یادداشت‌ها:\n{analysis_context}\n\nاین یادداشت‌ها را به یک جزوه HTML یکپارچه تبدیل کن."
                
                elif mode == "Teacher Mode":
                    status_text.text("🧠 در حال آماده‌سازی ۱۰ سوال عمیق و استاندارد...")
                    final_system_prompt = TEACHER_MODE_SYSTEM_PROMPT
                    final_prompt = f"متن کامل درس:\n{analysis_context}\n\nبر اساس این متن، ۱۰ سوال تستی مفهومی با پاسخنامه تشریحی بساز."
                
                else: # Philosophy Mode
                    status_text.text("🧠 در حال ترکیب نتایج و رسم گراف...")
                    final_system_prompt = None
                    final_prompt = f"""
                    You are a world-class philosophy tutor. Combine these notes into ONE cohesive analysis.
                    LANGUAGE RULE: Respond ENTIRELY in Persian.
                    Finally, create a graph representation of the core concepts.
                    You MUST output a valid JSON object with 'nodes' and 'edges' at the very end.
                    DO NOT wrap the JSON in markdown block. Just output the raw JSON starting with {{ and ending with }}.
                    Format: {{"nodes": [{{"id": "1", "label": "مفهوم اصلی", "group": 1}}], "edges": [{{"from": "1", "to": "2"}}]}}
                    
                    Notes:
                    {analysis_context}
                    """

                try:
                    with st.spinner("در حال دریافت پاسخ نهایی..."):
                        final_response = call_groq(client, final_system_prompt, final_prompt, max_tokens=8000)
                    
                    progress_bar.progress(1.0)
                    status_text.text("✅ تحلیل با موفقیت انجام شد!")

                    raw_content = final_response.choices[0].message.content
                    response_text = str(raw_content) if raw_content else ""

                    response_text = response_text.replace(r'\times', '×').replace(r'\mu', 'μ').replace(r'\sin', 'sin').replace(r'\cos', 'cos').replace(r'\theta', 'θ').replace(r'\frac', '').replace(r'\rightleftharpoons', '⇌').replace(r'\leftrightharpoons', '⇌').replace(r'\Delta', 'Δ').replace('\\', '')

                    if mode == "Study Mode":
                        st.markdown("---")
                        clean_text = re.sub(r'```html\n?', '', response_text)
                        clean_text = re.sub(r'```\n?', '', clean_text)
                        
                        full_dark_html = f"""
                        <!DOCTYPE html>
                        <html lang="fa" dir="rtl">
                        <head>
                            <meta charset="UTF-8">
                            <style>
                                body {{ background-color: #0a0b10; color: #ffffff !important; font-family: Tahoma, sans-serif; padding: 20px; line-height: 1.8; }}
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
                        components.html(full_dark_html, height=800, scrolling=True)
                        st.download_button("دانلود فایل (HTML)", data=full_dark_html, file_name="study_guide.html", mime="text/html")
                        
                        save_to_history("Study Mode", full_dark_html)

                    elif mode == "Teacher Mode":
                        st.markdown("---")
                        clean_response = re.sub(r'```markdown\n?', '', response_text)
                        clean_response = re.sub(r'```\n?', '', clean_response)
                        st.markdown(clean_response, unsafe_allow_html=True)
                        st.download_button("دانلود فایل (Markdown)", data=clean_response, file_name="teacher_exam.md", mime="text/markdown")
                        
                        save_to_history("Teacher Mode", clean_response)

                    else: # Philosophy Mode
                        start_idx = response_text.find('{')
                        end_idx = response_text.rfind('}')
                        if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                            json_str = response_text[start_idx:end_idx+1]
                            text_content = response_text[:start_idx] + response_text[end_idx+1:]

                            try:
                                json_data = json.loads(json_str)
                                st.markdown("---")
                                st.markdown(text_content)
                                st.markdown("---")
                                st.markdown("### 🌌 نقشه ذهنی تعاملی")
                                
                                json_string_js = json.dumps(json_data)
                                graph_html = f"""
                                <div id="network" style="width: 100%; height: 600px; background-color: #0a0b10; border-radius: 8px; border: 1px solid #2a2d35;"></div>
                                <script type="text/javascript" src="https://cdnjs.cloudflare.com/ajax/libs/vis-network/9.1.2/standalone/umd/vis-network.min.js"></script>
                                <script type="text/javascript">
                                    var nodes = new vis.DataSet({json_string_js}.nodes);
                                    var edges = new vis.DataSet({json_string_js}.edges);
                                    var colors = ['#00ffff', '#ff00ff', '#39ff14', '#ffd700', '#8a2be2'];
                                    nodes.forEach(function(node) {{
                                        var c = colors[(node.group - 1) % colors.length] || '#ffffff';
                                        node.color = {{ background: c, border: '#ffffff', highlight: {{ background: c, border: '#ffffff' }} }};
                                        node.font = {{ color: '#ffffff', face: 'Tahoma', size: 16 }};
                                        node.shadow = {{ enabled: true, color: c, size: 15, x: 0, y: 0 }};
                                    }});
                                    var container = document.getElementById('network');
                                    var data = {{ nodes: nodes, edges: edges }};
                                    var options = {{
                                        nodes: {{ shape: 'dot', size: 15, borderWidth: 2 }},
                                        edges: {{ color: {{ color: 'rgba(255,255,255,0.3)', highlight: '#00ffff' }}, width: 1.5, smooth: {{ type: 'continuous' }} }},
                                        physics: {{ enabled: true, barnesHut: {{ gravitationalConstant: -3000, centralGravity: 0.3, springLength: 150, springConstant: 0.04 }} }}
                                    }};
                                    var network = new vis.Network(container, data, options);
                                </script>
                                """
                                components.html(graph_html, height=620)
                                
                                save_to_history("Philosophy Mode", text_content)

                            except json.JSONDecodeError:
                                st.warning("گراف ساخته نشد. متن تحلیل:")
                                st.markdown(text_content)
                        else:
                            st.markdown(response_text)

                except Exception as e:
                    st.error(f"خطا در تولید پاسخ نهایی: {e}")
            else:
                st.warning("لطفاً متنی وارد کنید یا فایل PDF آپلود کنید.")

    
