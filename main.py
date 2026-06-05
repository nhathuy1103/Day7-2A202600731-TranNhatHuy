from __future__ import annotations

import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

from src.agent import KnowledgeBaseAgent
from src.embeddings import (
    EMBEDDING_PROVIDER_ENV,
    LOCAL_EMBEDDING_MODEL,
    OPENAI_EMBEDDING_MODEL,
    LocalEmbedder,
    OpenAIEmbedder,
    _mock_embed,
)
from src.models import Document
from src.store import EmbeddingStore

SAMPLE_FILES = [
    "data/dac_san_am_thuc.md",
    "data/danh_sach_tu.md",
    "data/huong_dan_nau_an.md",
    "data/mua_mam.md",
    "data/quan_an_nen_thu.md",
]


def create_embedder():
    """Create the configured embedding backend."""
    load_dotenv(override=False)
    provider = os.getenv(EMBEDDING_PROVIDER_ENV, "mock").strip().lower()
    if provider == "local":
        try:
            return LocalEmbedder(model_name=os.getenv("LOCAL_EMBEDDING_MODEL", LOCAL_EMBEDDING_MODEL))
        except Exception:
            return _mock_embed
    if provider == "openai":
        try:
            return OpenAIEmbedder(model_name=os.getenv("OPENAI_EMBEDDING_MODEL", OPENAI_EMBEDDING_MODEL))
        except Exception:
            return _mock_embed
    return _mock_embed


def create_llm():
    """Create an OpenAI response function when configured, otherwise use demo mode."""
    load_dotenv(override=False)
    if not os.getenv("OPENAI_API_KEY"):
        return demo_llm

    from openai import OpenAI

    client = OpenAI()
    model = os.getenv("OPENAI_CHAT_MODEL", "gpt-4.1-mini")

    def openai_llm(prompt: str) -> str:
        extracted_answer = demo_llm(prompt)
        if not extracted_answer.startswith("[DEMO MODE"):
            return extracted_answer

        response = client.responses.create(
            model=model,
            instructions=(
                "Bạn là chatbot tư vấn ẩm thực miền Tây. Chỉ trả lời dựa trên context "
                "được cung cấp và phải trả lời đúng món ăn được hỏi. Ưu tiên trích xuất "
                "bước làm, số lượng, địa chỉ hoặc chi tiết cụ thể từ context. Không được "
                "thay tên món, suy diễn hoặc bổ sung kiến thức ngoài context. Nếu context "
                "không đủ, hãy nói rõ là chưa có thông tin."
            ),
            input=prompt,
        )
        return response.output_text

    return openai_llm


def chunk_with_section_context(content: str, chunk_size: int = 1000) -> list[str]:
    """Chunk by lines while carrying the nearest section heading forward."""
    title = next((line.strip("# ").strip() for line in content.splitlines() if line.strip()), "")
    chunks: list[str] = []
    current_lines: list[str] = []
    section_heading = ""

    def render(lines: list[str], heading: str) -> str:
        prefix = [value for value in (title, heading) if value and value not in lines]
        return "\n".join(prefix + lines)

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        is_heading = bool(
            re.match(r"^(#{1,6}\s+|\d+(?:\.\d+)*[.)]?\s+)", line)
            or line.casefold().startswith(("nguyên liệu", "phần vỏ", "nhân bánh", "nước mắm chấm"))
        )
        if is_heading and not line.startswith("•"):
            if current_lines:
                chunks.append(render(current_lines, section_heading))
                current_lines = []
            section_heading = line.strip("# ").strip()

        if current_lines and len(render(current_lines + [line], section_heading)) > chunk_size:
            chunks.append(render(current_lines, section_heading))
            current_lines = [line]
        else:
            current_lines.append(line)

    if current_lines:
        chunks.append(render(current_lines, section_heading))
    return chunks


def load_documents_from_files(file_paths: list[str]) -> list[Document]:
    """Load and chunk documents from file paths for the manual demo."""
    allowed_extensions = {".md", ".txt"}
    documents: list[Document] = []

    for raw_path in file_paths:
        path = Path(raw_path)

        if path.suffix.lower() not in allowed_extensions:
            print(f"Skipping unsupported file type: {path} (allowed: .md, .txt)")
            continue

        if not path.exists() or not path.is_file():
            print(f"Skipping missing file: {path}")
            continue

        content = path.read_text(encoding="utf-8")
        for chunk_index, chunk in enumerate(chunk_with_section_context(content)):
            documents.append(
                Document(
                    id=f"{path.stem}_{chunk_index}",
                    content=chunk,
                    metadata={
                        "source": str(path),
                        "extension": path.suffix.lower(),
                        "chunk_index": chunk_index,
                    },
                )
            )

    return documents


def demo_llm(prompt: str) -> str:
    """Extract a concise answer from retrieved context when no LLM is configured."""
    context = prompt.split("Context:\n", 1)[-1].split("\n\nQuestion:", 1)[0]
    question = prompt.split("\n\nQuestion:", 1)[-1].split("\n\nAnswer:", 1)[0].casefold()
    first_result = context.split("\n\n[2]", 1)[0]
    if "nguyên liệu" in question:
        ingredients = [
            line.strip()
            for line in first_result.splitlines()
            if line.strip().startswith("•")
        ]
        if ingredients:
            return "Nguyên liệu cần chuẩn bị:\n" + "\n".join(ingredients)

    if any(term in question for term in ("khi nào", "bước nào", "cách nào", "làm sao")):
        question_terms = {
            token
            for token in re.findall(r"\w+", question, flags=re.UNICODE)
            if token not in {"khi", "nào", "bước", "cách", "làm", "sao", "cho", "vào"}
        }
        lines = [
            line.strip()
            for line in context.splitlines()
            if line.strip() and not re.match(r"^\[\d+\]", line.strip())
        ]
        best_index = max(
            range(len(lines)),
            key=lambda index: sum(term in lines[index].casefold() for term in question_terms),
            default=0,
        )
        step_index = next(
            (
                index
                for index in range(best_index, -1, -1)
                if lines[index].casefold().startswith("bước ")
            ),
            best_index,
        )
        answer_lines = lines[step_index : best_index + 2]
        return "\n".join(answer_lines)

    return (
        "[DEMO MODE - chưa cấu hình LLM]\n"
        "Các đoạn dữ liệu được retrieval để bạn dùng trả lời:\n"
        f"{context}"
    )


def run_manual_demo(question: str | None = None, sample_files: list[str] | None = None) -> int:
    files = sample_files or SAMPLE_FILES
    query = question or "Summarize the key information from the loaded files."

    print("=== Manual File Test ===")
    print("Accepted file types: .md, .txt")
    print("Input file list:")
    for file_path in files:
        print(f"  - {file_path}")

    docs = load_documents_from_files(files)
    if not docs:
        print("\nNo valid input files were loaded.")
        print("Create files matching the sample paths above, then rerun:")
        print("  python3 main.py")
        return 1

    print(f"\nLoaded {len(docs)} chunks from {len(files)} files")

    embedder = create_embedder()

    print(f"\nEmbedding backend: {getattr(embedder, '_backend_name', embedder.__class__.__name__)}")

    store = EmbeddingStore(collection_name="manual_test_store", embedding_fn=embedder)
    store.add_documents(docs)

    print(f"\nStored {store.get_collection_size()} documents in EmbeddingStore")
    print("\n=== EmbeddingStore Search Test ===")
    print(f"Query: {query}")
    search_results = store.search(query, top_k=3)
    for index, result in enumerate(search_results, start=1):
        print(f"{index}. score={result['score']:.3f} source={result['metadata'].get('source')}")
        print(f"   content preview: {result['content'][:120].replace(chr(10), ' ')}...")

    print("\n=== KnowledgeBaseAgent Test ===")
    agent = KnowledgeBaseAgent(store=store, llm_fn=create_llm())
    print(f"Question: {query}")
    print("Agent answer:")
    print(agent.answer(query, top_k=3))
    return 0


def run_chatbot(sample_files: list[str] | None = None) -> int:
    """Start an interactive RAG chatbot and reuse the indexed store."""
    files = sample_files or SAMPLE_FILES
    docs = load_documents_from_files(files)
    if not docs:
        print("Không tìm thấy tài liệu hợp lệ.")
        return 1

    embedder = create_embedder()
    print(f"Đang index {len(docs)} chunks bằng {getattr(embedder, '_backend_name', embedder.__class__.__name__)}...")
    store = EmbeddingStore(collection_name="am_thuc_chatbot", embedding_fn=embedder)
    store.add_documents(docs)
    agent = KnowledgeBaseAgent(store=store, llm_fn=create_llm())

    print("\nChatbot ẩm thực miền Tây đã sẵn sàng.")
    print("Nhập câu hỏi, hoặc nhập 'exit' để thoát.\n")
    while True:
        try:
            question = input("Bạn: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nTạm biệt!")
            return 0
        if not question:
            continue
        if question.casefold() in {"exit", "quit", "thoát", "thoat"}:
            print("Tạm biệt!")
            return 0
        print(f"Chatbot: {agent.answer(question, top_k=3)}\n")


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--chat":
        return run_chatbot()
    question = " ".join(sys.argv[1:]).strip() if len(sys.argv) > 1 else None
    return run_manual_demo(question=question)


if __name__ == "__main__":
    raise SystemExit(main())
