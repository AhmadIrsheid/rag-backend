import streamlit as st
import tempfile
import pathlib
import os
import config
from ingestion import parse_and_chunk
from vector_store import get_embeddings_model, build_or_load_vector_store
from retriever import retrieve_and_rerank
from generator import generate_answer

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

# ==========================================
# 1. إعدادات الصفحة الأساسية
# ==========================================
st.set_page_config(
    page_title="Enterprise RAG Assistant", 
    page_icon="🛡️", 
    layout="wide"
)

# ==========================================
# 2. الدوال المساعدة (Helper Functions)
# ==========================================
@st.cache_resource(show_spinner="Starting Database & Models...")
def init_rag_pipeline():
    """تحميل قاعدة البيانات والنماذج في البداية"""
    chunks, _ = parse_and_chunk()
    embeddings = get_embeddings_model()
    v_store = build_or_load_vector_store(chunks, embeddings)
    return v_store, embeddings

# تهيئة المتغيرات
if "vectorstore" not in st.session_state:
    st.session_state.vectorstore, st.session_state.embeddings = init_rag_pipeline()
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "Welcome! I am your Enterprise AI Assistant. I have loaded the **CIS Controls v8** database. You can ask me questions, or upload a new PDF document from the sidebar to expand my knowledge! 🛡️"}
    ]
if "latest_sources" not in st.session_state:
    st.session_state.latest_sources = []

def process_uploaded_file(uploaded_file):
    """معالجة الملف المرفوع وإضافته لقاعدة البيانات"""
    # 1. حفظ الملف مؤقتاً في مجلد data
    temp_path = config.DATA_DIR / uploaded_file.name
    with open(temp_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    
    # 2. تغيير مسار الـ PDF في الإعدادات ليقرأ الملف الجديد
    config.PDF_PATH = temp_path
    
    # 3. تشغيل الـ Pipeline (التقطيع والدمج)
    with st.spinner(f"Ingesting {uploaded_file.name} into knowledge base..."):
        new_chunks, _ = parse_and_chunk()
        # إضافة النصوص الجديدة لقاعدة البيانات الموجودة
        st.session_state.vectorstore = build_or_load_vector_store(new_chunks, st.session_state.embeddings)
    
    st.success(f"✅ Successfully ingested {len(new_chunks)} chunks from {uploaded_file.name}!")

# ==========================================
# 3. تصميم الشريط الجانبي (Sidebar)
# ==========================================
with st.sidebar:
    st.write("### 🏢 Enterprise Knowledge Base")
    st.caption("100% Offline & Privacy-Preserving")
    st.divider()
    
    # --- ميزة رفع الملفات الجديدة ---
    st.write("#### 📂 Add New Source")
    uploaded_file = st.file_uploader("Upload a PDF to teach the AI new information:", type=["pdf"])
    if uploaded_file is not None:
        # زر لتأكيد المعالجة
        if st.button("Process Document"):
            process_uploaded_file(uploaded_file)
    
    st.divider()
    
    # --- عرض المصادر للإجابة الأخيرة ---
    st.write("#### 🔍 Citations (Latest Answer)")
    if st.session_state.latest_sources:
        for i, doc in enumerate(st.session_state.latest_sources):
            page = doc.metadata.get('page_number', 'N/A')
            file_name = doc.metadata.get('filename', 'Document')
            with st.expander(f"📌 Source {i+1} | Page: {page}"):
                st.caption(f"From: `{file_name}`")
                st.write(doc.page_content)
    else:
        st.info("Ask a question to see the retrieved sources here.")

# ==========================================
# 4. تصميم واجهة المحادثة الرئيسية
# ==========================================
st.title("🛡️ Enterprise RAG Assistant")
st.markdown("---")

# طباعة الرسائل السابقة
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# ==========================================
# 5. معالجة سؤال المستخدم
# ==========================================
if prompt := st.chat_input("Ask a question about the loaded documents..."):
    
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Searching database and analyzing..."):
            
            # البحث باستخدام Reranker
            top_context = retrieve_and_rerank(prompt, st.session_state.vectorstore)
            st.session_state.latest_sources = top_context
            
            # التوليد
            answer = generate_answer(prompt, top_context)
            st.markdown(answer)
            
    st.session_state.messages.append({"role": "assistant", "content": answer})
    st.rerun()