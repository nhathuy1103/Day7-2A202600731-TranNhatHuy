from __future__ import annotations

import hashlib
import os
import pickle
import re
from pathlib import Path
from typing import Any

import streamlit as st
from dotenv import load_dotenv
from openai import OpenAI

from main import SAMPLE_FILES, create_embedder, load_documents_from_files
from src import EmbeddingStore


load_dotenv(override=False)

st.set_page_config(
    page_title="Chuyện Bếp Miền Tây",
    page_icon="🌾",
    layout="wide",
)

st.markdown(
    """
    <style>
    .stApp {
        background:
            radial-gradient(circle at 12% 10%, rgba(255, 225, 145, .32), transparent 28%),
            linear-gradient(160deg, #fdf6df 0%, #edf6e6 48%, #dceddf 100%);
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #174d3c 0%, #256b50 100%);
        color: #fff8df;
    }
    [data-testid="stSidebar"] * { color: #fff8df; }
    .hero {
        padding: 1.35rem 1.6rem;
        border-radius: 22px;
        color: #fff8df;
        background: linear-gradient(120deg, #16513d, #3d7f53 58%, #b5792b);
        box-shadow: 0 14px 32px rgba(38, 78, 55, .18);
        margin-bottom: 1rem;
    }
    .hero h1 { margin: 0; font-size: 2.2rem; }
    .hero p { margin: .35rem 0 0; opacity: .92; }
    .stChatMessage {
        border: 1px solid rgba(54, 103, 73, .13);
        border-radius: 18px;
        background: rgba(255, 255, 255, .72);
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def store_fingerprint() -> str:
    digest = hashlib.sha256()
    digest.update(os.getenv("EMBEDDING_PROVIDER", "mock").encode())
    digest.update(os.getenv("OPENAI_EMBEDDING_MODEL", "").encode())
    for file_name in SAMPLE_FILES:
        path = Path(file_name)
        digest.update(path.read_bytes())
    return digest.hexdigest()


@st.cache_resource(show_spinner=False)
def build_store() -> tuple[EmbeddingStore, str]:
    docs = load_documents_from_files(SAMPLE_FILES)
    embedder = create_embedder()
    store = EmbeddingStore(collection_name="streamlit_am_thuc", embedding_fn=embedder)
    backend = getattr(embedder, "_backend_name", embedder.__class__.__name__)
    cache_path = Path(".cache/streamlit_store.pkl")
    fingerprint = store_fingerprint()

    if cache_path.exists():
        try:
            payload = pickle.loads(cache_path.read_bytes())
            if payload.get("fingerprint") == fingerprint:
                store._store = payload["records"]
                store._next_index = len(store._store)
                return store, backend
        except Exception:
            pass

    store.add_documents(docs)
    cache_path.parent.mkdir(exist_ok=True)
    cache_path.write_bytes(
        pickle.dumps({"fingerprint": fingerprint, "records": store._store})
    )
    return store, backend


def format_history(messages: list[dict[str, Any]], limit: int = 8) -> str:
    recent = messages[-limit:]
    return "\n".join(
        f"{'Người dùng' if item['role'] == 'user' else 'Trợ lý'}: {item['content']}"
        for item in recent
    )


def remember_user_facts(text: str) -> None:
    """Store explicit preferences from user messages for the current session."""
    lowered = text.casefold()
    if "?" in text or any(term in lowered for term in ("vừa nói", "bạn nhớ", "còn nhớ")):
        return

    profile = st.session_state.profile
    patterns = {
        "avoid": r"(?:tôi|mình)\s+(?:không ăn|không thích|dị ứng)\s+([^.!?,]+)",
        "likes": r"(?:tôi|mình)\s+(?:thích|rất thích|muốn ăn)\s+([^.!?,]+)",
        "location": r"(?:tôi|mình)\s+(?:ở|đang ở|sống ở)\s+([^.!?,]+)",
    }
    for field, pattern in patterns.items():
        for value in re.findall(pattern, lowered, flags=re.UNICODE):
            cleaned = value.strip()
            if cleaned and cleaned not in profile[field]:
                profile[field].append(cleaned)
    st.session_state.profile = profile


def format_profile() -> str:
    profile = st.session_state.profile
    parts = []
    if profile["avoid"]:
        parts.append("Không ăn/không thích: " + ", ".join(profile["avoid"]))
    if profile["likes"]:
        parts.append("Món hoặc khẩu vị yêu thích: " + ", ".join(profile["likes"]))
    if profile["location"]:
        parts.append("Địa điểm: " + ", ".join(profile["location"]))
    return "\n".join(parts) or "(chưa có)"


def answer_with_memory(question: str) -> tuple[str, list[dict[str, Any]]]:
    store, _ = build_store()
    history = format_history(st.session_state.messages)
    profile = format_profile()
    retrieval_query = f"{history}\nCâu hỏi mới: {question}" if history else question
    results = store.search(retrieval_query, top_k=4)
    context = "\n\n".join(f"[{index}] {item['content']}" for index, item in enumerate(results, 1))

    if "vừa nói" in question.casefold() or "nhớ" in question.casefold():
        if profile != "(chưa có)":
            return f"Mình đang nhớ trong phiên này:\n\n{profile}", results

    client = OpenAI()
    response = client.responses.create(
        model=os.getenv("OPENAI_CHAT_MODEL", "gpt-4.1-mini"),
        instructions=(
            "Bạn là Chuyện Bếp Miền Tây, một trợ lý thân thiện về ẩm thực miền Tây. "
            "Hãy ghi nhớ thông tin và sở thích người dùng đã nói trong lịch sử của phiên hiện tại. "
            "Trả lời câu hỏi mới dựa trên lịch sử hội thoại và context tài liệu. "
            "Không thay tên món, không bịa thông tin; nếu tài liệu không đủ thì nói rõ. "
            "Trả lời bằng tiếng Việt, ngắn gọn, dễ đọc."
        ),
        input=(
            f"Hồ sơ người dùng đã ghi nhớ trong phiên:\n{profile}\n\n"
            f"Lịch sử hội thoại trong phiên:\n{history or '(chưa có)'}\n\n"
            f"Context retrieval:\n{context}\n\n"
            f"Câu hỏi mới: {question}"
        ),
    )
    return response.output_text, results


if "messages" not in st.session_state:
    st.session_state.messages = []
if "profile" not in st.session_state:
    st.session_state.profile = {"avoid": [], "likes": [], "location": []}

with st.sidebar:
    st.header("🌾 Chuyện Bếp Miền Tây")
    st.caption(f"Embedding: `{os.getenv('OPENAI_EMBEDDING_MODEL', 'mock')}`")
    st.caption("Kho kiến thức sẽ được tải khi bạn gửi câu hỏi đầu tiên.")
    st.markdown("### Gợi ý hỏi")
    st.markdown(
        "- Cần nguyên liệu gì để nấu bún mắm?\n"
        "- Gợi ý quán bánh xèo ở Cần Thơ.\n"
        "- Tôi không ăn cay, nên thử món nào?\n"
        "- Mắm cá sặc được cho vào ở bước nào?"
    )
    if st.button("Xóa cuộc trò chuyện", use_container_width=True):
        st.session_state.messages = []
        st.session_state.profile = {"avoid": [], "likes": [], "location": []}
        st.rerun()

st.markdown(
    """
    <div class="hero">
      <h1>Chuyện Bếp Miền Tây</h1>
      <p>Hỏi món ngon, cách nấu, nơi mua đặc sản và quán nên thử.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("sources"):
            with st.expander("Nguồn đã sử dụng"):
                for source in message["sources"]:
                    st.caption(
                        f"{source['metadata'].get('source')} · "
                        f"chunk {source['metadata'].get('chunk_index')} · "
                        f"score {source['score']:.3f}"
                    )

if question := st.chat_input("Bạn muốn khám phá món gì ở miền Tây?"):
    remember_user_facts(question)
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Đang tìm trong sổ tay ẩm thực..."):
            try:
                answer, sources = answer_with_memory(question)
            except Exception as exc:
                answer = f"Chưa thể gọi OpenAI lúc này: {exc}"
                sources = []
        st.markdown(answer)
        if sources:
            with st.expander("Nguồn đã sử dụng"):
                for source in sources:
                    st.caption(
                        f"{source['metadata'].get('source')} · "
                        f"chunk {source['metadata'].get('chunk_index')} · "
                        f"score {source['score']:.3f}"
                    )

    st.session_state.messages.append(
        {"role": "assistant", "content": answer, "sources": sources}
    )
