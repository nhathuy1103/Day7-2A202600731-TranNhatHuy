# Báo Cáo Lab 7: Embedding & Vector Store

**Họ tên:** [Tên sinh viên]
**Nhóm:** [Tên nhóm]
**Ngày:** [Ngày nộp]

---

## 1. Warm-up (5 điểm)

### Cosine Similarity (Ex 1.1)

**High cosine similarity nghĩa là gì?**
> là hai vector có hướng rất giống nhau, hay nói cách khác là hai đối tượng được biểu diễn bởi vector có ý nghĩa tương tự nhau.

**Ví dụ HIGH similarity:**
- Sentence A: Tôi muốn ăn bún bò Huế
- Sentence B: Cho tôi 1 tô bún bò Huế
- Tại sao tương đồng: là hai câu đều nói về cùng chủ đề là bún bò Huế

**Ví dụ LOW similarity:**
- Sentence A: Tôi đang đi học ở trường đại học bách khoa hà nội
- Sentence B: Thời tiết hôm nay trời Hà Nội khá đẹp
- Tại sao khác: là hai câu không có bất kì liên quan nào với nhau

**Tại sao cosine similarity được ưu tiên hơn Euclidean distance cho text embeddings?**
> Vì cosine similarity không phụ thuộc vào độ dài của vector, mà chỉ quan tâm đến hướng của vector. Trong khi Euclidean distance lại phụ thuộc vào độ dài của vector. Khi hai văn bản có cùng ý nghĩa nhưng khác độ dài thì cosine similarity vẫn có thể cao, trong khi Euclidean distance có thể cao. Do đó, cosine similarity được ưu tiên hơn Euclidean distance cho text embeddings.

### Chunking Math (Ex 1.2)

**Document 10,000 ký tự, chunk_size=500, overlap=50. Bao nhiêu chunks?**
> *Trình bày phép tính:*
> num_chunks = ceil((doc_length - overlap) / (chunk_size - overlap))
> num_chunks = ceil((10000 - 50) / (500 - 50)) = ceil(9950 / 450) = ceil(22.11) = 23
> *Đáp án:* 23 chunks

**Nếu overlap tăng lên 100, chunk count thay đổi thế nào? Tại sao muốn overlap nhiều hơn?**
> Nếu overlap tăng lên 100 thì chunk count sẽ tăng lên thành 25 chunk: ceil((10000 - 100) / (500 - 100)) = ceil(9900 / 400) = ceil(24.75) = 25 chunks. Việc tăng overlap giúp bảo toàn tính toàn vẹn của thông tin tốt hơn ở các biên phân đoạn (ranh giới giữa các chunk), tránh trường hợp các câu hoặc ý nghĩa ngữ cảnh bị cắt làm đôi và mất thông tin liên kết khi truy vấn.

---

## 2. Document Selection — Nhóm (10 điểm)

### Domain & Lý Do Chọn

**Domain:** Ẩm thực miền Tây

**Tại sao nhóm chọn domain này?**
> Ẩm thực miền Tây rất đa dạng với nhiều món ăn đặc trưng như bún mắm, lẩu mắm, bánh xèo, cá lóc nướng trui và các loại đặc sản địa phương. Tuy nhiên, thông tin về món ăn, cách chế biến và nguồn gốc thường phân tán ở nhiều nơi, gây khó khăn cho người dùng khi tìm kiếm. Nhóm lựa chọn domain này để xây dựng hệ thống hỗ trợ tra cứu và tư vấn ẩm thực miền Tây, giúp người dùng dễ dàng tiếp cận và khám phá nét văn hóa ẩm thực đặc sắc của vùng Đồng bằng sông Cửu Long.

### Data Inventory

| # | Tên tài liệu | Nguồn | Số ký tự | Metadata đã gán |
|---|--------------|-------|----------|-----------------|
| 1 | Công thức món bún mắm | src/data/bun-mam.txt | 1879 | `{"dish": "bun_mam", "category": "mon_nuoc", "difficulty": "trung_binh"}` |
| 2 | Công thức món lẩu mắm | src/data/lau-mam.txt | 1851 | `{"dish": "lau_mam", "category": "mon_lau", "difficulty": "trung_binh"}` |
| 3 | Công thức món bánh xèo | src/data/banh-xeo.txt | 1685 | `{"dish": "banh_xeo", "category": "mon_banh", "difficulty": "trung_binh"}` |
| 4 | Công thức món cá lóc nướng trui | src/data/ca-loc-nuong-trui.txt | 2035 | `{"dish": "ca_loc_nuong_trui", "category": "mon_nuong", "difficulty": "de"}` |
| 5 | Công thức món vịt nấu chao | src/data/vit-nau-chao.txt | 2602 | `{"dish": "vit_nau_chao", "category": "mon_lau", "difficulty": "trung_binh"}` |

### Metadata Schema

| Trường metadata | Kiểu | Ví dụ giá trị | Tại sao hữu ích cho retrieval? |
|----------------|------|---------------|-------------------------------|
| `dish` | string | `"bun_mam"` | Xác định món ăn cụ thể, lọc nhanh khi câu hỏi nhắc trực tiếp tới món đó |
| `category` | string | `"mon_lau"` | Lọc theo kiểu chế biến của món ăn (món nước, món lẩu, món nướng, v.v.) |
| `difficulty` | string | `"trung_binh"` | Phân loại theo độ khó chế biến, hữu ích khi người dùng hỏi các món dễ nấu |

---

## 3. Chunking Strategy — Cá nhân chọn, nhóm so sánh (15 điểm)

### Baseline Analysis

Chạy `ChunkingStrategyComparator().compare()` trên 2-3 tài liệu:

| Tài liệu | Strategy | Chunk Count | Avg Length | Preserves Context? |
|-----------|----------|-------------|------------|-------------------|
| | FixedSizeChunker (`fixed_size`) | | | |
| | SentenceChunker (`by_sentences`) | | | |
| | RecursiveChunker (`recursive`) | | | |

### Strategy Của Tôi

**Loại:** [FixedSizeChunker / SentenceChunker / RecursiveChunker / custom strategy]

**Mô tả cách hoạt động:**
> *Viết 3-4 câu: strategy chunk thế nào? Dựa trên dấu hiệu gì?*

**Tại sao tôi chọn strategy này cho domain nhóm?**
> *Viết 2-3 câu: domain có pattern gì mà strategy khai thác?*

**Code snippet (nếu custom):**
```python
# Paste implementation here
```

### So Sánh: Strategy của tôi vs Baseline

| Tài liệu | Strategy | Chunk Count | Avg Length | Retrieval Quality? |
|-----------|----------|-------------|------------|--------------------|
| | best baseline | | | |
| | **của tôi** | | | |

### So Sánh Với Thành Viên Khác

| Thành viên | Strategy | Retrieval Score (/10) | Điểm mạnh | Điểm yếu |
|-----------|----------|----------------------|-----------|----------|
| Tôi | | | | |
| [Tên] | | | | |
| [Tên] | | | | |

**Strategy nào tốt nhất cho domain này? Tại sao?**
> *Viết 2-3 câu:*

---

## 4. My Approach — Cá nhân (10 điểm)

Giải thích cách tiếp cận của bạn khi implement các phần chính trong package `src`.

### Chunking Functions

**`SentenceChunker.chunk`** — approach:
> *Viết 2-3 câu: dùng regex gì để detect sentence? Xử lý edge case nào?*

**`RecursiveChunker.chunk` / `_split`** — approach:
> *Viết 2-3 câu: algorithm hoạt động thế nào? Base case là gì?*

### EmbeddingStore

**`add_documents` + `search`** — approach:
> *Viết 2-3 câu: lưu trữ thế nào? Tính similarity ra sao?*

**`search_with_filter` + `delete_document`** — approach:
> *Viết 2-3 câu: filter trước hay sau? Delete bằng cách nào?*

### KnowledgeBaseAgent

**`answer`** — approach:
> *Viết 2-3 câu: prompt structure? Cách inject context?*

### Test Results

```
# Paste output of: pytest tests/ -v
```

**Số tests pass:** __ / __

---

## 5. Similarity Predictions — Cá nhân (5 điểm)

| Pair | Sentence A | Sentence B | Dự đoán | Actual Score | Đúng? |
|------|-----------|-----------|---------|--------------|-------|
| 1 | | | high / low | | |
| 2 | | | high / low | | |
| 3 | | | high / low | | |
| 4 | | | high / low | | |
| 5 | | | high / low | | |

**Kết quả nào bất ngờ nhất? Điều này nói gì về cách embeddings biểu diễn nghĩa?**
> *Viết 2-3 câu:*

---

## 6. Results — Cá nhân (10 điểm)

Chạy 5 benchmark queries của nhóm trên implementation cá nhân của bạn trong package `src`. **5 queries phải trùng với các thành viên cùng nhóm.**

### Benchmark Queries & Gold Answers (nhóm thống nhất)

| # | Query | Gold Answer |
|---|-------|-------------|
| 1 | | |
| 2 | | |
| 3 | | |
| 4 | | |
| 5 | | |

### Kết Quả Của Tôi

| # | Query | Top-1 Retrieved Chunk (tóm tắt) | Score | Relevant? | Agent Answer (tóm tắt) |
|---|-------|--------------------------------|-------|-----------|------------------------|
| 1 | Nguyên liệu nấu bún mắm cho 4 người | Mục `1.1. Chuẩn bị nguyên liệu`, chứa đầy đủ định lượng heo quay, cá, tôm, mực và mắm. | 0,9398 | Có — Top-1 | Liệt kê đầy đủ nguyên liệu và định lượng cho 4 người. |
| 2 | Khi nào cho mắm cá sặc vào nồi? | Mục các bước chế biến, chứa `Bước 2: Nấu mắm cá` và hướng dẫn nấu 300gr mắm với 500ml nước. | 0,8312 | Có — Top-1 | Trả lời cho mắm cá sặc vào ở Bước 2, sau đó dằm và lọc lấy nước cốt. |
| 3 | Địa chỉ quán bánh xèo ngon ở Cần Thơ | Chunk giới thiệu quán bánh xèo nhưng phần địa chỉ được retrieve chỉ có quán tại Tiền Giang. | 0,9031 | Không | Agent nói context chưa có địa chỉ bánh xèo cụ thể tại Cần Thơ. |
| 4 | Thời gian mùa nước nổi miền Tây | Chunk `Cá Linh Bông Điên Điển — Món Quà Mùa Nước Nổi`, ghi rõ tháng 8 đến tháng 11. | 0,7245 | Có — Top-1 | Trả lời mùa nước nổi diễn ra từ tháng 8 đến tháng 11. |
| 5 | Nơi mua mắm cá linh tại Hà Nội | Chunk CleverFood Goldmark City, có địa chỉ và xác nhận bán mắm cá linh. | 1,0016 | Có — Top-1; gold cụ thể ở Top-2 | Gợi ý Goldmark City, CleverFood Mỹ Đình và Mắm Bà Thạo Châu Đốc. |

**Bao nhiêu queries trả về chunk relevant trong top-3?** 4 / 5

Kết quả được chạy bằng OpenAI embedding `text-embedding-3-small`, hybrid semantic–lexical retrieval và OpenAI chat model `gpt-4.1-mini`. Query số 3 là failure case vì địa chỉ Bánh xèo 7 Tới tại Cần Thơ bị tách sang chunk khác và không xuất hiện trong Top-3.

---

## 7. What I Learned (5 điểm — Demo)

**Điều hay nhất tôi học được từ thành viên khác trong nhóm:**
> *Viết 2-3 câu:*

**Điều hay nhất tôi học được từ nhóm khác (qua demo):**
> *Viết 2-3 câu:*

**Nếu làm lại, tôi sẽ thay đổi gì trong data strategy?**
> *Viết 2-3 câu:*

---

## Tự Đánh Giá

| Tiêu chí | Loại | Điểm tự đánh giá |
|----------|------|-------------------|
| Warm-up | Cá nhân | / 5 |
| Document selection | Nhóm | / 10 |
| Chunking strategy | Nhóm | / 15 |
| My approach | Cá nhân | / 10 |
| Similarity predictions | Cá nhân | / 5 |
| Results | Cá nhân | / 10 |
| Core implementation (tests) | Cá nhân | / 30 |
| Demo | Nhóm | / 5 |
| **Tổng** | | **/ 100** |
