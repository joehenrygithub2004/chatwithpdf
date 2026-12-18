import streamlit as st
from pypdf import PdfReader
import chromadb
from groq import Groq
import uuid
import hashlib

# ---------------- CONFIG ----------------

st.set_page_config(
    page_title="SEEN AI - Chat with PDF",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ---------------- CSS DESIGN ----------------

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

.stApp {
    background: linear-gradient(135deg, #090d1b, #15152e, #101a30);
    color: white;
}

.block-container {
    max-width: 1050px;
    padding: 2rem 1rem 4rem;
}

.hero {
    background: linear-gradient(120deg, #713cff, #2767dc);
    padding: 30px;
    border-radius: 22px;
    margin-bottom: 25px;
    color: white;
    box-shadow: 0 10px 35px #0005;
}

.hero h1 {
    font-size: clamp(28px, 5vw, 42px);
    font-weight: 800;
    margin: 0;
}

.hero p {
    font-size: 15px;
    opacity: .9;
}

.panel {
    background: #1b2340;
    padding: 22px;
    border: 1px solid #384263;
    border-radius: 18px;
    margin-bottom: 18px;
}

.stTextInput input {
    background: #202945;
    color: white;
    border: 1px solid #53618c;
    border-radius: 12px;
}

.stButton button {
    background: linear-gradient(90deg, #7445ff, #3979ed);
    color: white;
    border: none;
    border-radius: 12px;
    font-weight: 700;
    min-height: 45px;
    width: 100%;
}

.stButton button:hover {
    border: 1px solid white;
    color: white;
}

.stChatMessage {
    background: #202945;
    border-radius: 15px;
    border: 1px solid #39466b;
}

section[data-testid="stFileUploader"] {
    background: #202945;
    border-radius: 15px;
    padding: 12px;
}

h2, h3 {
    color: #d8dfff;
}

footer {
    visibility: hidden;
}

@media(max-width: 600px) {
    .block-container {
        padding: 1rem .7rem 3rem;
    }
    .hero {
        padding: 22px 17px;
        border-radius: 16px;
    }
    .panel {
        padding: 15px;
    }
    [data-testid="stChatInput"] {
        padding-bottom: 10px;
    }
}
</style>
""", unsafe_allow_html=True)

# ---------------- HEADER ----------------

st.markdown("""
<div class="hero">
    <h1>📚 SEEN AI Assistant</h1>
    <p>Your personal AI assistant. Upload a PDF and ask anything!</p>
</div>
""", unsafe_allow_html=True)

# ---------------- CLIENTS ----------------

@st.cache_resource
def get_chroma():
    return chromadb.Client()

client = get_chroma()

@st.cache_resource
def get_groq():
    return Groq(api_key=st.secrets["GROQ_API_KEY"])

# ---------------- SESSION STATE ----------------

if "messages" not in st.session_state:
    st.session_state.messages = []

if "collection_name" not in st.session_state:
    st.session_state.collection_name = "pdf_" + uuid.uuid4().hex[:12]

if "pdf_ready" not in st.session_state:
    st.session_state.pdf_ready = False

if "pdf_hash" not in st.session_state:
    st.session_state.pdf_hash = None

# ---------------- SIDEBAR ----------------

with st.sidebar:
    st.title("⚙️ SEEN Settings")
    st.write("📚 Chat with your PDF")
    if st.button("🗑️ Clear Chat"):
        st.session_state.messages = []
        st.rerun()

    st.caption("SEEN AI Assistant")
    st.caption("Powered by Groq + ChromaDB")

# ---------------- PDF UPLOAD ----------------

st.markdown('<div class="panel">', unsafe_allow_html=True)
st.subheader("📂 Upload your PDF")

uploaded_file = st.file_uploader(
    "Choose your PDF file",
    type=["pdf"]
)

if uploaded_file:
    pdf_bytes = uploaded_file.getvalue()
    current_hash = hashlib.sha256(pdf_bytes).hexdigest()

    st.write("📄 File:", uploaded_file.name)

    if st.button("🚀 Process PDF", use_container_width=True):
        try:
            with st.spinner("Reading and processing your PDF..."):

                reader = PdfReader(uploaded_file)
                full_text = ""

                for page in reader.pages:
                    full_text += (page.extract_text() or "") + "\n"

                if not full_text.strip():
                    st.error("No readable text found in this PDF.")
                    st.stop()

                # Chunking with overlap
                chunk_size = 1000
                overlap = 200
                chunks = []

                start = 0
                while start < len(full_text):
                    chunk = full_text[start:start + chunk_size]

                    if chunk.strip():
                        chunks.append(chunk)

                    start += chunk_size - overlap

                # Create collection
                collection = client.get_or_create_collection(
                    name=st.session_state.collection_name
                )

                # Replace previous documents
                existing = collection.get()

                if existing["ids"]:
                    collection.delete(ids=existing["ids"])

                collection.upsert(
                    documents=chunks,
                    ids=[f"chunk_{i}" for i in range(len(chunks))]
                )

                st.session_state.pdf_ready = True
                st.session_state.pdf_hash = current_hash
                st.session_state.messages = []

                st.success("PDF processed successfully!")
                st.write("📄 Pages:", len(reader.pages))
                st.write("🧩 Chunks:", len(chunks))
                st.write("💾 Stored:", collection.count())

        except Exception as e:
            st.error(f"PDF Error: {str(e)}")

st.markdown('</div>', unsafe_allow_html=True)

# ---------------- CHAT SECTION ----------------

st.markdown('<div class="panel">', unsafe_allow_html=True)
st.subheader("💬 Ask Your PDF")

if st.session_state.pdf_ready:
    st.success("🟢 Your PDF is ready. Start asking questions!")

    # Display previous messages
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    question = st.chat_input("Ask anything about your PDF...")

    if question:
        st.session_state.messages.append({
            "role": "user",
            "content": question
        })

        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            with st.spinner("SEEN AI is thinking..."):
                try:
                    collection = client.get_collection(
                        st.session_state.collection_name
                    )

                    results = collection.query(
                        query_texts=[question],
                        n_results=3
                    )

                    picked = results["documents"][0]

                    notes = "\n\n".join(picked)

                    prompt = f"""
You are SEEN AI, a helpful PDF assistant.

Answer ONLY using the provided PDF notes.
If the answer is not available in the notes,
say: "Not found in your PDF."

Give clear and easy-to-understand answers.

PDF NOTES:
{notes}

USER QUESTION:
{question}
"""

                    ai = get_groq()

                    response = ai.chat.completions.create(
                        model="openai/gpt-oss-20b",
                        messages=[
                            {
                                "role": "user",
                                "content": prompt
                            }
                        ],
                        temperature=0.2
                    )

                    answer = response.choices[0].message.content

                    st.markdown(answer)

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": answer
                    })

                except Exception as e:
                    st.error(f"AI Error: {str(e)}")

else:
    st.info("👆 Upload a PDF and click Process PDF to start chatting.")

st.markdown('</div>', unsafe_allow_html=True)

# ---------------- FOOTER ----------------

st.markdown("""
<div style="text-align:center; padding:25px; color:#929bb8;">
    <b>SEEN AI Assistant</b><br>
    Smart PDF Reading Experience ✨<br>
    Powered by Groq & ChromaDB
</div>
""", unsafe_allow_html=True)
