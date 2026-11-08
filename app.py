import streamlit as st
import streamlit.components.v1 as components
import os
import time
import json
import re
from groq import Groq
from pypdf import PdfReader

STUDY_MODE_SYSTEM_PROMPT = (
    "You are a brilliant, no-nonsense Iranian tutor. Your job is to take heavy "
    "textbook text and simplify it into fluent, easy-to-understand Persian for a "
    "high school student. Break down complex concepts into bullet points. "
    "Highlight key definitions and likely exam questions. Do not use academic "
    "jargon. Be direct and extremely clear. Write all formulas using plain Unicode "
    "math symbols, such as ΔU = Q - W. Never use LaTeX syntax, math delimiters, or "
    "display-math blocks. Never create Markdown tables; show comparisons as clear, "
    "mobile-friendly bullet points instead."
)


def call_groq(client, system_prompt, user_prompt, max_tokens):
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": user_prompt})
    return client.chat.completions.create(
        messages=messages,
        model="openai/gpt-oss-20b",
        max_tokens=max_tokens,
    )


# ==========================================
# تنظیمات صفحه و تم کلاسیک فلسفی (Dark Academia)
# ==========================================
st.set_page_config(page_title="Philo-AI | کلاسیک", page_icon="🏛️", layout="wide")

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Vazirmatn:wght@300;400;700;900&display=swap');

    .stApp {
        background: radial-gradient(circle at 50% 0%, #1a1c23 0%, #0a0b10 100%);
        font-family: 'Vazirmatn', sans-serif;
        color: #e2e4e9;
    }

    div[data-testid="stVerticalBlock"] > div {
        background-color: #12141a;
        border-radius: 8px;
        padding: 25px;
        border: 1px solid #2a2d35;
        box-shadow: 0 10px 30px rgba(0, 0, 0, 0.6);
        margin-bottom: 20px;
    }

    .stTextArea textarea {
        background-color: #0d0f14 !important;
        color: #f0f2f5 !important;
        border: 1px solid #3a3e4a !important;
        border-radius: 6px !important;
        font-family: 'Vazirmatn', sans-serif !important;
        font-size: 16px !important;
        line-height: 1.8 !important;
        transition: border 0.3s ease !important;
    }

    .stTextArea textarea:focus {
        border-color: #c6a87c !important;
        box-shadow: 0 0 0 1px #c6a87c !important;
    }

    .stFileUploader {
        background-color: #0d0f14 !important;
        border-radius: 6px !important;
        border: 1px dashed #3a3e4a !important;
    }

    .stButton > button {
        background-color: #1a1c23 !important;
        color: #c6a87c !important;
        border-radius: 6px !important;
        padding: 14px 24px !important;
        font-weight: 700 !important;
        font-size: 16px !important;
        border: 1px solid #c6a87c !important;
        transition: all 0.3s ease !important;
        width: 100%;
    }

    .stButton > button:hover {
        background-color: #c6a87c !important;
        color: #0a0b10 !important;
        box-shadow: 0 0 15px rgba(198, 168, 124, 0.3) !important;
    }

    div[data-testid="stMarkdownContainer"] p, div[data-testid="stMarkdownContainer"] li, div[data-testid="stMarkdownContainer"] h1, div[data-testid="stMarkdownContainer"] h2, div[data-testid="stMarkdownContainer"] h3 {
        text-align: right;
        direction: rtl;
        line-height: 2;
        color: #d1d5db;
    }

    ::-webkit-scrollbar { width: 6px; }
    ::-webkit-scrollbar-track { background: #0a0b10; }
    ::-webkit-scrollbar-thumb { background: #3a3e4a; border-radius: 10px; }

    h1, h2, h3 { color: #c6a87c !important; }
</style>
""", unsafe_allow_html=True)

# ==========================================
# رابط کاربری (UI)
# ==========================================
st.title("🏛️ فیلسوف‌یار (Philo-AI)")
st.markdown("<h4 style='color: #8a8d96; font-weight: 300;'>دستیار هوشمند تحلیل متون پیچیده فلسفی و جامعه‌شناسی</h4>", unsafe_allow_html=True)
mode = st.sidebar.radio(
    "حالت پردازش",
    ("Philosophy Mode", "Study Mode"),
)

api_key = os.environ.get("GROQ_API_KEY")

if not api_key:
    st.error("کلید API پیدا نشد! لطفاً در Secrets ریپلیت، GROQ_API_KEY را تنظیم کنید.")
else:
    client = Groq(api_key=api_key)

    col1, col2 = st.columns([1, 1])

    with col1:
        st.markdown("### 📜 ورودی متن")
        source_text = st.text_area("متن خود را اینجا پیست کنید:", height=250)
        uploaded_pdf = st.file_uploader("یا فایل PDF را آپلود کنید (حداکثر ۱۰ صفحه)", type="pdf")

        analyze_btn = st.button("پردازش و تحلیل")

    with col2:
        st.markdown("### 🦉 تحلیل و خروجی")

        if analyze_btn:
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
                if len(final_text) > 15000:
                    st.error("⚠️ متن بیش از حد طولانی است. حداکثر ۱۰ صفحه مجاز است.")
                else:
                    chunk_size = 3000
                    chunks = [final_text[i:i+chunk_size] for i in range(0, len(final_text), chunk_size)]

                    progress_bar = st.progress(0)
                    status_text = st.empty()
                    all_notes = []

                    for idx, chunk in enumerate(chunks):
                        status_text.text(f"⏳ در حال پردازش بخش {idx + 1} از {len(chunks)}...")

                        if mode == "Study Mode":
                            chunk_system_prompt = STUDY_MODE_SYSTEM_PROMPT
                            prompt = f"""
                            این بخش {idx + 1} از {len(chunks)} متن درسی را به فارسی
                            روان و ساده، مرحله‌به‌مرحله برای دانش‌آموز دبیرستانی توضیح بده.
                            نکات مهم را به شکل بولت‌پوینت بنویس، تعریف واژه‌های کلیدی را
                            مشخص کن و چند سؤال احتمالی امتحان پیشنهاد بده. این فقط یک
                            بخش از متن کامل است؛ درباره کل متن نتیجه‌گیری نکن.

                            متن:
                            {chunk}
                            """
                        else:
                            chunk_system_prompt = None
                            prompt = f"""
                            You are an expert philosophy tutor. Read this segment of a text and extract the main claims, complex concepts, and a short critique.
                            Use plenty of emojis. Write entirely in the primary language of the text.
                            Text segment: {chunk}
                            """

                        try:
                            response = call_groq(
                                client,
                                chunk_system_prompt,
                                prompt,
                                max_tokens=1500,
                            )
                            all_notes.append(response.choices[0].message.content)
                        except Exception as e:
                            st.error(f"خطا در ارتباط با هوش مصنوعی: {e}")
                            break

                        progress_bar.progress((idx + 1) / (len(chunks) + 1))
                        if idx < len(chunks) - 1:
                            time.sleep(0.5)

                    if mode == "Study Mode":
                        status_text.text("🧠 در حال آماده‌سازی جزوه نهایی...")
                        final_system_prompt = STUDY_MODE_SYSTEM_PROMPT
                        final_prompt = f"""
                        یادداشت‌های بخش‌های مختلف یک متن درسی در ادامه آمده است.
                        آن‌ها را به یک جزوه فارسیِ یکپارچه، روان و ساده تبدیل کن:
                        - نکته‌های تکراری را ادغام کن.
                        - مفاهیم را با بولت‌پوینت‌های روشن توضیح بده.
                        - تعریف‌های مهم را مشخص کن.
                        - چند سؤال احتمالی امتحان اضافه کن.
                        فقط پاسخ نهایی را با قالب Markdown بنویس؛ JSON یا گراف نساز.

                        یادداشت‌ها:
                        {' '.join(all_notes)}
                        """
                    else:
                        status_text.text("🧠 در حال ترکیب نتایج و رسم گراف...")
                        final_system_prompt = None
                        final_prompt = f"""
                        You are a world-class philosophy tutor. Combine these notes into ONE cohesive, EXTREMELY DETAILED analysis with emojis (📚, 🧠, 💡, ⚠️).
                        LANGUAGE RULE: Respond ENTIRELY in Persian (Farsi) if the original text was Persian.

                        Structure:
                        1. ادعای اصلی (Main Claim): Detailed explanation.
                        2. مفاهیم کلیدی (Key Concepts): At least 5 concepts.
                        3. نقد کوتاه (Short Critique): Critical analysis.

                        Finally, create a graph representation of the core concepts.
                        You MUST output a valid JSON object with 'nodes' and 'edges' at the very end of your response.
                        DO NOT wrap the JSON in markdown block. Just output the raw JSON starting with {{ and ending with }}.
                        Use this exact format:
                        {{
                          "nodes": [
                            {{"id": "1", "label": "مفهوم اصلی", "group": 1}},
                            {{"id": "2", "label": "مفهوم اول", "group": 2}},
                            {{"id": "3", "label": "مفهوم دوم", "group": 3}},
                            {{"id": "4", "label": "زیرشاخه اول", "group": 4}},
                            {{"id": "5", "label": "زیرشاخه دوم", "group": 5}}
                          ],
                          "edges": [
                            {{"from": "1", "to": "2"}},
                            {{"from": "1", "to": "3"}},
                            {{"from": "2", "to": "4"}},
                            {{"from": "3", "to": "5"}}
                          ]
                        }}
                        Use ACTUAL concepts from the text as 'label's. Use numbers as 'id's. Assign 'group' numbers from 1 to 5 randomly.

                        Here are the notes:
                        {' '.join(all_notes)}
                        """

                    try:
                        final_response = call_groq(
                            client,
                            final_system_prompt,
                            final_prompt,
                            max_tokens=2500,
                        )
                        progress_bar.progress(1.0)
                        status_text.text("✅ تحلیل با موفقیت انجام شد!")

                        raw_content = final_response.choices[0].message.content
                        response_text = str(raw_content) if raw_content else ""

                        # استخراج مقاوم JSON
                        start_idx = (
                            response_text.find('{')
                            if mode == "Philosophy Mode"
                            else -1
                        )
                        end_idx = (
                            response_text.rfind('}')
                            if mode == "Philosophy Mode"
                            else -1
                        )

                        if mode == "Study Mode":
                            st.markdown("---")
                            st.markdown(response_text)
                        elif start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                            json_str = response_text[start_idx:end_idx+1]
                            text_content = response_text[:start_idx] + response_text[end_idx+1:]

                            try:
                                json_data = json.loads(json_str)

                                st.markdown("---")
                                st.markdown(text_content)

                                st.markdown("---")
                                st.markdown("### 🌌 نقشه ذهنی تعاملی (روی گره‌ها کلیک کنید)")

                                json_string_js = json.dumps(json_data)

                                # استفاده از vis-network (بسیار پایدار در موبایل)
                                graph_html = f"""
                                <div id="network" style="width: 100%; height: 600px; background-color: #0a0b10; border-radius: 8px; border: 1px solid #2a2d35;"></div>
                                <script type="text/javascript" src="https://cdnjs.cloudflare.com/ajax/libs/vis-network/9.1.2/standalone/umd/vis-network.min.js"></script>
                                <script type="text/javascript">
                                    var nodes = new vis.DataSet({json_string_js}.nodes);
                                    var edges = new vis.DataSet({json_string_js}.edges);

                                    // تعریف رنگ‌های نئونی
                                    var colors = ['#00ffff', '#ff00ff', '#39ff14', '#ffd700', '#8a2be2'];

                                    nodes.forEach(function(node) {{
                                        var c = colors[(node.group - 1) % colors.length];
                                        node.color = {{
                                            background: c,
                                            border: '#ffffff',
                                            highlight: {{ background: c, border: '#ffffff' }}
                                        }};
                                        node.font = {{ color: '#ffffff', face: 'Tahoma', size: 16 }};
                                        node.shadow = {{ enabled: true, color: c, size: 15, x: 0, y: 0 }};
                                    }});

                                    var container = document.getElementById('network');
                                    var data = {{ nodes: nodes, edges: edges }};
                                    var options = {{
                                        nodes: {{
                                            shape: 'dot',
                                            size: 15,
                                            borderWidth: 2
                                        }},
                                        edges: {{
                                            color: {{ color: 'rgba(255,255,255,0.3)', highlight: '#00ffff' }},
                                            width: 1.5,
                                            smooth: {{ type: 'continuous' }}
                                        }},
                                        physics: {{
                                            enabled: true,
                                            barnesHut: {{
                                                gravitationalConstant: -3000,
                                                centralGravity: 0.3,
                                                springLength: 150,
                                                springConstant: 0.04
                                            }}
                                        }},
                                        interaction: {{
                                            hover: true,
                                            tooltipDelay: 200
                                        }}
                                    }};
                                    var network = new vis.Network(container, data, options);
                                </script>
                                """
                                components.html(graph_html, height=620)
                            except json.JSONDecodeError:
                                st.warning("هوش مصنوعی نتوانست داده‌های گراف را به درستی بسازد. (متن تحلیل در پایین آمده است)")
                                st.markdown("---")
                                st.markdown(response_text)
                        else:
                            st.warning("ساختار گراف در پاسخ هوش مصنوعی یافت نشد.")
                            st.markdown("---")
                            st.markdown(response_text)

                    except Exception as e:
                        st.error(f"خطا در تولید پاسخ نهایی: {e}")
            else:
                st.warning("لطفاً متنی وارد کنید یا فایل PDF آپلود کنید.")
        else:
            st.info("منتظر ورودی شما هستم...")