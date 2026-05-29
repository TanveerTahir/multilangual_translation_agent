import streamlit as st
import os
from groq import Groq
from dotenv import load_dotenv
import asyncio
import sys
import re
import io
import pypdf  # Library for reading uploaded PDFs
import base64

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

load_dotenv()

# --- GLOBAL CONFIGURATIONS & FUNCTIONS ---

if "GROQ_API_KEY" in os.environ:
    client = Groq(api_key=os.environ["GROQ_API_KEY"])
else:
    client = None

FONT_NAME = "Helvetica"

def generate_pdf(user_input, ai_response):
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('TitleStyle', fontName=FONT_NAME, fontSize=18, spaceAfter=15, textColor='#1a365d')
    body_style = ParagraphStyle('BodyStyle', fontName=FONT_NAME, fontSize=11, leading=18, spaceAfter=10)
    
    story = [Paragraph("<b>AI Translation Agent Report</b>", title_style), Spacer(1, 10)]
    cleaned_ai = re.sub(r'[^\u0000-\uFFFF]', '', ai_response).replace("###", "").replace("**", "")
    
    lines = f"<b>Your Input Context:</b><br>{user_input}<br><br><b>Analysis & Translation:</b><br>{cleaned_ai}".split("\n")
    for line in lines:
        if line.strip():
            try:
                story.append(Paragraph(line, body_style))
            except Exception:
                story.append(Paragraph(line.replace("<", "&lt;").replace(">", "&gt;"), body_style))
                
    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()

def validate_user_input(text: str, mode: str) -> bool:
    has_chinese = any('\u4e00' <= char <= '\u9fff' for char in text)
    english_words = ["the", "hello", "good", "morning", "what", "is", "your", "name", "china", "translate", "how", "are", "you", "friend"]
    has_english = any(word in text.lower().split() for word in english_words)

    if mode == "Pinyin (e.g., ni hao)":
        if has_chinese or has_english: return False
    elif mode == "Chinese Characters (Simplified)":
        if not has_chinese: return False
    elif mode == "English":
        if has_chinese: return False
    return True

# --- FILE PARSING FUNCTIONS ---

def extract_text_from_pdf(file_bytes) -> str:
    pdf_file = io.BytesIO(file_bytes)
    reader = pypdf.PdfReader(pdf_file)
    extracted_text = ""
    for page in reader.pages:
        text = page.extract_text()
        if text:
            extracted_text += text + "\n"
    return extracted_text.strip()

def extract_text_from_image_via_vision(file_bytes, file_type) -> str:
    if not client: return "Error: GROQ_API_KEY setting sahi nahi hai."
    
    base64_image = base64.b64encode(file_bytes).decode('utf-8')
    mime_type = "image/jpeg" if "jpg" in file_type or "jpeg" in file_type else "image/png"
    data_url = f"data:{mime_type};base64,{base64_image}"
    
    vision_models = [
        "llama-3.2-11b-vision-instruct",
        "llama-3.2-90b-vision-instruct",
    ]
    
    for model_name in vision_models:
        try:
            response = client.chat.completions.create(
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "Extract all readable text from this image. If it is in Chinese, translate it to English. If it is in English, translate it to Chinese. Format your response clearly."},
                            {"type": "image_url", "image_url": {"url": data_url}}
                        ]
                    }
                ],
                model=model_name, 
                temperature=0.1,
            )
            return response.choices[0].message.content.strip()
        except Exception:
            continue
    return "Vision translation temporarily unavailable via Groq endpoints."

def run_translation_agent(source_text: str, input_mode: str, selected_features: list):
    if not client: return "Error: GROQ_API_KEY properly configured nahi hai."
        
    prompt = f"The user has provided an input explicitly labeled as: '{input_mode}'.\n"
    prompt += f"Input Text to process: '{source_text}'.\n\n"
    prompt += "CRITICAL OUTPUT RULE:\n"
    prompt += "Regardless of the input mode, you MUST explicitly provide the following three core rows wrapped clearly:\n"
    prompt += "1. **Chinese Characters**: Output the text in Simplified Chinese characters.\n"
    prompt += "2. **Pinyin**: Output the flawless Pinyin representation with standard, clear tone markers.\n"
    prompt += "3. **English Meaning**: Output the natural, grammatically correct English translation context.\n\n"
    
    if "Language Points" in selected_features:
        prompt += "- **Language Points & Breakdown**: Break down the grammar particles, individual characters, or specific structural mechanics.\n"
    if "Include Fun Facts" in selected_features:
        prompt += "- **Fun Facts & Cultural Trivia**: Share interesting historical or cultural backgrounds of this specific vocabulary phrase.\n"
    if "Native Slangs" in selected_features:
        prompt += "- **Native Alternatives**: Provide 2-3 alternative casual methods native speakers communicate this exact thought.\n"

    response = client.chat.completions.create(
        messages=[
            {
                "role": "system", 
                "content": "You are an expert Google-Translate-style multilingual Chinese translator. Output beautifully aligned plain markdown without filler conversational text."
            },
            {"role": "user", "content": prompt}
        ],
        model="llama-3.3-70b-versatile", 
        temperature=0.1, 
    )
    return response.choices[0].message.content.strip()


# --- STREAMLIT UI ---
def main():
    # 🎨 Stripping the outer card styles and setting layout strictly down
    st.markdown("""
        <style>
        .main .block-container {
            max-width: 850px !important;
            padding-top: 15px !important;
            padding-bottom: 140px !important; /* Space so history doesn't hide behind bar */
        }
        
        /* Modern Minimal Chat History Bubbles */
        .user-box { 
            background-color: #f8f9fa; 
            padding: 14px; 
            border-radius: 14px; 
            margin-bottom: 14px; 
            border-left: 4px solid #1a73e8;
        }
        
        /* 💎 COMPLETELY REMOVE THE BIG CARD/DIV LOOK FROM THE FORM */
        div[data-testid="stForm"] {
            position: fixed !important;
            bottom: 12px !important;
            left: 50% !important;
            transform: translateX(-50%) !important;
            width: 100% !important;
            max-width: 800px ;
            height: auto !important;
            z-index: 999999 !important;
            
            /* Remove Streamlit default form background card container */
            background-color: transparent !important;
            border: none !important;
            box-shadow: none !important;
            padding: 0px !important;
        }

        /* 🤖 CREATE A TRUE FLOATING COMPACT CAPSULE BAR FOR JUST THE INPUT ELEMENTS */
        div[data-testid="stForm"] > div {
            background-color: #ffffff !important;
            border: 1px solid #e2e8f0 !important;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.06) !important;
            border-radius: 28px !important;
            padding: 8px 16px !important;
        }

        /* Tightly style the inner fields */
        textarea { 
            border: none !important; 
            background: transparent !important;
            resize: none !important;
            padding: 5px 0px !important;
        }
        
        /* Round the micro buttons to look natural inside Gemini capsule */
        button[data-testid="baseButton-secondaryFormSubmit"] {
            border-radius: 20px !important;
        }
        
        #MainMenu, footer, header { visibility: hidden; }
        
        @media (max-width: 768px) {
            div[data-testid="stForm"] {
                width: 94% !important;
            }
            .main .block-container { padding-bottom: 180px !important; }
        }
        </style>
        """, unsafe_allow_html=True)

    if "GROQ_API_KEY" not in os.environ:
        st.error("Error: GROQ_API_KEY environment variable nahi mila!")

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = [] 

    st.title("🌐 AI Multilingual Translation Agent")
    st.caption("English ↔ Chinese (Characters / Pinyin) | Fully Cleaned Floating Interface")
    st.write("---")

    # --- 🛠️ SIDEBAR CONFIGURATION ---
    with st.sidebar:
        st.markdown("### ⚙️ Workspace Configuration")
        user_mode = st.selectbox(
            "Select Input Type:", 
            ["English", "Pinyin (e.g., ni hao)", "Chinese Characters (Simplified)"]
        )
        st.write("---")
        features_list = st.multiselect(
            "Select Optional Parameters:", 
            ["Direct Translation", "Language Points", "Include Fun Facts", "Native Slangs"], 
            default=["Direct Translation"]
        )

    # --- 1. CHAT SCROLL STREAM (Background Scroll Context Area) ---
    chat_placeholder = st.container()
    with chat_placeholder:
        if st.session_state.chat_history:
            for index, chat in enumerate(st.session_state.chat_history):
                st.markdown(f"<div class='user-box'><b>You:</b><br>{chat['user']}</div>", unsafe_allow_html=True)
                st.markdown(chat['ai'])
                pdf_bytes = generate_pdf(chat['user'], chat['ai'])
                if pdf_bytes:
                    st.download_button(label="Download PDF 📄", data=pdf_bytes, file_name=f"translation_report_{index+1}.pdf", mime="application/pdf", key=f"dl_pdf_{index}")
                st.write("---")
        else:
            st.info("Write a message or upload assets down below to interact with the translation pipeline.")

    # --- 2. FLOATING ATTACHMENT MANAGER DRAWER ---
    if "attachment_drawer" not in st.session_state:
        st.session_state.attachment_drawer = None

    if st.session_state.attachment_drawer == "image":
        st.markdown("##### 📷 Select Image Asset Target:")
        img_file = st.file_uploader("Upload Image:", type=["png", "jpg", "jpeg"], label_visibility="collapsed")
        if img_file:
            with st.spinner("Processing image via vision..."):
                file_bytes = img_file.read()
                ai_output = extract_text_from_image_via_vision(file_bytes, img_file.name.split(".")[-1])
                st.session_state.chat_history.append({"user": f"[Image Upload: {img_file.name}]", "ai": ai_output})
                st.session_state.attachment_drawer = None
                st.rerun()

    elif st.session_state.attachment_drawer == "document":
        st.markdown("##### 📄 Select PDF Target:")
        doc_file = st.file_uploader("Upload PDF:", type=["pdf"], label_visibility="collapsed")
        if doc_file:
            with st.spinner("Parsing text from PDF file..."):
                file_bytes = doc_file.read()
                extracted_text = extract_text_from_pdf(file_bytes)
                if extracted_text:
                    ai_output = run_translation_agent(extracted_text, user_mode, features_list)
                    st.session_state.chat_history.append({"user": f"[PDF File: {doc_file.name}] {extracted_text[:90]}...", "ai": ai_output})
                st.session_state.attachment_drawer = None
                st.rerun()

    # --- 3. SLEEK ULTRA-COMPACT MINIMALIST CHAT BAR ---
    with st.form(key="gemini_capsule_clean_bar", clear_on_submit=False):
        act_col_img, act_col_doc, act_col_text, act_col_send = st.columns([1, 1, 8, 2])
        
        with act_col_img:
            if st.form_submit_button("📷", help="Attach Image"):
                st.session_state.attachment_drawer = "image"
                st.rerun()
                
        with act_col_doc:
            if st.form_submit_button("📄", help="Attach PDF"):
                st.session_state.attachment_drawer = "document"
                st.rerun()
                
        with act_col_text:
            user_input = st.text_area("Write message text details here...", height=35, placeholder="Ask anything or translate context...", label_visibility="collapsed")
            
        with act_col_send:
            submit_button = st.form_submit_button(label="Send 🚀", use_container_width=True)

    # Submission logic execution handler
    if submit_button and user_input.strip() != "":
        is_valid = validate_user_input(user_input, user_mode)
        if not is_valid:
            st.sidebar.error("⚠️ Character validation mismatch input type. Change in configuration layout.")
        else:
            with st.spinner("Running linguistic workflows..."):
                try:
                    ai_output = run_translation_agent(user_input, user_mode, features_list)
                    st.session_state.chat_history.append({"user": f"[{user_mode}] {user_input}", "ai": ai_output})
                    st.rerun()
                except Exception as e:
                    st.error(f"Execution Error: {e}")

if __name__ == "__main__":
    main()