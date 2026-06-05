# Báo Cáo Lab 7: Embedding & Vector Store

**Họ tên:** Trần Nhất Huy
**Nhóm:** Nhóm HSDA
**Ngày:** 5/6/2026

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
| 1 | dac_san_am_thuc | `data/dac_san_am_thuc.md` — nhóm tổng hợp | 8.950 | `{"category":"dac_san","topics":["mon_an","van_hoa"],"locations":["mien_tay"],"intent":"kham_pha","language":"vi"}` |
| 2 | danh_sach_tu | `data/danh_sach_tu.md` — nhóm tổng hợp | 2.998 | `{"category":"tu_dien","topics":["tu_vung_nau_an","tu_dong_nghia"],"locations":["mien_tay","mien_bac"],"intent":"giai_nghia","language":"vi"}` |
| 3 | huong_dan_nau_an | `data/huong_dan_nau_an.md` — nhóm tổng hợp | 8.788 | `{"category":"cong_thuc","topics":["bun_mam","banh_xeo"],"locations":["mien_tay"],"intent":"nau_an","language":"vi"}` |
| 4 | mua_mam | `data/mua_mam.md` — nhóm tổng hợp | 1.905 | `{"category":"diem_mua","topics":["mam_ca_linh","mam_ca_sac"],"locations":["ha_noi","online"],"intent":"mua_sam","language":"vi"}` |
| 5 | quan_an_nen_thu | `data/quan_an_nen_thu.md` — nhóm tổng hợp | 8.845 | `{"category":"quan_an","topics":["mon_an","dia_chi_quan"],"locations":["mien_tay"],"intent":"tim_quan","language":"vi"}` |

**Quy mô bộ dữ liệu:** 5 tài liệu, tổng cộng **31.486 ký tự**. Số ký tự được tính từ nội dung UTF-8 sau khi giải mã, bao gồm khoảng trắng và ký tự xuống dòng.

### Metadata Schema

| Trường metadata | Kiểu | Ví dụ giá trị | Tại sao hữu ích cho retrieval? |
|----------------|------|---------------|-------------------------------|
| `doc_id` | string | `"huong_dan_nau_an"` | Định danh ổn định để truy vết nguồn, gom các chunk cùng tài liệu và xóa/cập nhật tài liệu. |
| `source_file` | string | `"data/huong_dan_nau_an.md"` | Cho biết chunk được lấy từ đâu, giúp kiểm chứng câu trả lời và minh bạch nguồn. |
| `category` | string | `"cong_thuc"` | Lọc đúng loại thông tin như công thức, từ điển, đặc sản, điểm mua hoặc quán ăn. |
| `topics` | list[string] | `["bun_mam", "banh_xeo"]` | Tăng khả năng tìm đúng món/chủ đề khi một tài liệu chứa nhiều nội dung liên quan. |
| `locations` | list[string] | `["can_tho", "an_giang"]` | Hỗ trợ các câu hỏi có điều kiện địa lý, ví dụ tìm quán tại Cần Thơ hoặc nơi mua mắm tại Hà Nội. |
| `intent` | string | `"nau_an"` | Cho phép lọc theo nhu cầu người dùng: khám phá món, nấu ăn, giải nghĩa, mua sắm hoặc tìm quán. |
| `language` | string | `"vi"` | Giúp giới hạn kết quả theo ngôn ngữ và thuận tiện khi mở rộng bộ dữ liệu đa ngôn ngữ. |
| `dish` | string hoặc null | `"lau_mam"` | Gán ở cấp chunk khi chunk nói về một món cụ thể; tránh gán một món duy nhất cho tài liệu chứa nhiều món. |

Metadata cấp tài liệu được kế thừa cho mọi chunk. Khi chia tài liệu theo tiêu đề hoặc từng mục, nhóm bổ sung `dish` và `locations` cụ thể ở cấp chunk để metadata filtering trả về đúng món và đúng địa phương hơn.

---

## 3. Chunking Strategy — Cá nhân chọn, nhóm so sánh (15 điểm)

### Baseline Analysis

Chạy `ChunkingStrategyComparator().compare()` trên 2-3 tài liệu:

| Tài liệu | Strategy | Chunk Count | Avg Length | Preserves Context? |
|-----------|----------|-------------|------------|-------------------|
| `huong_dan_nau_an.md` | FixedSizeChunker (`fixed_size`) | 20 | 480,9 | Không ổn định: có thể cắt giữa danh sách nguyên liệu hoặc bước nấu. |
| `huong_dan_nau_an.md` | SentenceChunker (`by_sentences`) | 30 | 287,8 | Khá tốt với đoạn văn, nhưng danh sách gạch đầu dòng có thể tạo chunk dài tới 903 ký tự. |
| `huong_dan_nau_an.md` | RecursiveChunker (`recursive`) | 22 | 393,0 | Giữ ranh giới dòng tốt hơn fixed-size nhưng đôi khi tách tiêu đề khỏi nội dung. |
| `dac_san_am_thuc.md` | FixedSizeChunker (`fixed_size`) | 20 | 492,8 | Có thể cắt ngang phần mô tả một món ăn. |
| `dac_san_am_thuc.md` | SentenceChunker (`by_sentences`) | 33 | 268,7 | Giữ câu hoàn chỉnh nhưng dễ tách tên món khỏi phần mô tả. |
| `dac_san_am_thuc.md` | RecursiveChunker (`recursive`) | 24 | 370,1 | Khá tốt do tài liệu có nhiều đoạn và dòng phân cách. |
| `quan_an_nen_thu.md` | FixedSizeChunker (`fixed_size`) | 20 | 486,9 | Có thể tách tên quán khỏi địa chỉ. |
| `quan_an_nen_thu.md` | SentenceChunker (`by_sentences`) | 22 | 398,4 | Giữ câu nhưng có chunk dài tới 773 ký tự. |
| `quan_an_nen_thu.md` | RecursiveChunker (`recursive`) | 25 | 350,5 | Giữ dòng địa chỉ tương đối tốt nhưng thiếu tiêu đề ngữ cảnh ở một số chunk. |

### Strategy Của Tôi

**Loại:** Custom strategy — `SectionAwareChunker`

**Mô tả cách hoạt động:**
> Strategy chia tài liệu theo dòng và nhận diện tiêu đề dựa trên Markdown heading, số thứ tự như `1.1.` hoặc `Bước 2`, cùng các nhãn như `Nguyên liệu`, `Nhân bánh`, `Nước mắm chấm`. Khi bắt đầu một section mới, chunk hiện tại được kết thúc để tránh trộn nội dung của hai món hoặc hai bước khác nhau. Tên tài liệu và tiêu đề section gần nhất được gắn lại vào mỗi chunk con. Chunk chỉ tiếp tục được tách theo giới hạn kích thước khi một section quá dài.

**Tại sao tôi chọn strategy này cho domain nhóm?**
> Tài liệu ẩm thực có cấu trúc rõ theo tên món, danh sách nguyên liệu, từng bước chế biến và địa chỉ quán. Giữ tiêu đề section cùng nội dung giúp query như “khi nào cho mắm cá sặc vào” hoặc “nguyên liệu nấu bún mắm” tìm đúng chunk mà không mất ngữ cảnh món ăn. Strategy cũng tránh tách tên quán khỏi địa chỉ và giảm số chunk cần lưu.

**Code snippet (nếu custom):**
```python
class SectionAwareChunker:
    def __init__(self, chunk_size: int = 1000):
        self.chunk_size = chunk_size

    def chunk(self, text: str) -> list[str]:
        # Nhận diện heading/section, giữ heading trong mỗi chunk con.
        return chunk_with_section_context(text, chunk_size=self.chunk_size)
```

### So Sánh: Strategy của tôi vs Baseline

| Tài liệu | Strategy | Chunk Count | Avg Length | Retrieval Quality? |
|-----------|----------|-------------|------------|--------------------|
| 3 tài liệu benchmark | SentenceChunker — best baseline | 85 | 309,0 | Top-3: 4/4; Top-1: 4/4, nhưng tạo nhiều chunk và có chunk quá dài. |
| 3 tài liệu benchmark | **SectionAwareChunker — của tôi** | **54** | **639,5** | **Top-3: 4/4; Top-1: 4/4; giữ tiêu đề và nội dung cùng nhau.** |

Benchmark thử nghiệm gồm 4 query: nguyên liệu bún mắm, thời điểm cho mắm cá sặc, địa chỉ quán bánh xèo và đặc điểm cá lóc nướng trui. Kết quả dùng lexical fallback vì môi trường hiện tại chưa cấu hình semantic embedding thật.

### So Sánh Với Thành Viên Khác

| Thành viên | Strategy | Retrieval Score (/10) | Điểm mạnh | Điểm yếu |
|-----------|----------|----------------------|-----------|----------|
| Trần Nhất Huy | SectionAwareChunker | 10/10 trên benchmark thử nghiệm | Giữ nguyên section, ít chunk, dễ truy vết ngữ cảnh. | Chunk có thể dài hơn baseline nếu một section chứa nhiều nội dung. |
|Nguyễn Trung Dân | RecursiveChunker + metadata filter | 10/10 trên benchmark thử nghiệm | Giữ cụm bước nấu tự nhiên, dễ trace source/chunk; metadata filter giúp tránh lấy nhầm món khác. | Filter theo file còn thô, với file nhiều section cần thêm section_title. |
| Đặng Sỹ Tiến |HybridChunker |10/10 trên benchmark thử nghiệm |Tôn trọng ranh giới dấu chấm câu, giữ nguyên vẹn ngữ nghĩa. Các chunk có độ dài đồng đều (gần 800 ký tự) giúp cung cấp đầy đủ và trọn vẹn ngữ cảnh nhất cho LLM sinh câu trả lời. |Logic tách chuỗi phức tạp hơn, có thể gặp nhầm nếu văn bản thiếu dấu chấm câu rõ ràng ở cuối các đoạn. |

**Strategy nào tốt nhất cho domain này? Tại sao?**
> Trong thử nghiệm hiện tại, `SectionAwareChunker` phù hợp nhất vì đạt chất lượng retrieval ngang với baseline tốt nhất nhưng chỉ tạo 54 chunks thay vì 85 chunks. Strategy giữ tên món, tiêu đề bước và danh sách liên quan trong cùng chunk, nên kết quả dễ đọc và giúp agent trả lời có căn cứ hơn. Tuy nhiên, nhóm vẫn cần chạy chung 5 benchmark queries chính thức để so sánh công bằng với strategy của các thành viên khác.

---

## 4. My Approach — Cá nhân (10 điểm)

Giải thích cách tiếp cận của bạn khi implement các phần chính trong package `src`.

### Chunking Functions

**`SentenceChunker.chunk`** — approach:
> Tôi dùng regex `(?<=[.!?]) +|(?<=\.)\n` để tách tại khoảng trắng sau dấu `.`, `!`, `?` hoặc xuống dòng sau dấu chấm. Sau khi tách, các câu rỗng và khoảng trắng thừa được loại bỏ rồi nhóm tối đa theo `max_sentences_per_chunk`. Giá trị `max_sentences_per_chunk` được ép tối thiểu bằng 1 để tránh vòng lặp hoặc chunk không hợp lệ.

**`RecursiveChunker.chunk` / `_split`** — approach:
> `RecursiveChunker` thử các separator theo thứ tự ưu tiên: đoạn trống, xuống dòng, dấu chấm, khoảng trắng và cuối cùng là từng ký tự. Các phần nhỏ được ghép lại cho tới khi thêm phần tiếp theo sẽ vượt `chunk_size`; phần quá lớn tiếp tục được `_split` đệ quy bằng separator kế tiếp. Base case là khi nội dung đã ngắn hơn `chunk_size` hoặc không còn separator để thử.

### EmbeddingStore

**`add_documents` + `search`** — approach:
> `add_documents` chuyển mỗi `Document` thành một record gồm `id`, `content`, embedding và metadata; trường `doc_id` được thêm vào metadata để truy vết tài liệu gốc. Với embedding thật, `search` tạo embedding cho query, tính dot product với từng record, sắp xếp score giảm dần và trả về `top_k`. Khi dùng mock embedding trong môi trường demo, hệ thống dùng lexical fallback dựa trên từ khóa, độ hiếm của từ và cụm từ liên tiếp để kết quả không bị xếp hạng ngẫu nhiên.

**`search_with_filter` + `delete_document`** — approach:
> `search_with_filter` lọc records theo tất cả cặp key-value trong `metadata_filter` trước, sau đó mới chạy xếp hạng trên tập ứng viên còn lại. Cách filter trước giúp giảm nhiễu và phù hợp với query có điều kiện như loại tài liệu hoặc địa điểm. `delete_document` tạo lại danh sách store, loại mọi record có metadata `doc_id` trùng với tài liệu cần xóa và trả về `True` nếu số record thực sự giảm.

### KnowledgeBaseAgent

**`answer`** — approach:
> `answer` gọi `store.search(question, top_k)` để lấy các chunk liên quan nhất, sau đó đánh số `[1]`, `[2]`, `[3]` và ghép chúng thành phần `Context`. Prompt có cấu trúc gồm yêu cầu trả lời dựa trên context, các chunk retrieval, câu hỏi người dùng và nhãn `Answer:`. Prompt hoàn chỉnh được truyền vào `llm_fn`, nhờ đó có thể thay mock LLM bằng một LLM thật mà không cần thay đổi logic agent.

### Test Results

```
============================= test session starts =============================
collected 42 items

tests/test_solution.py ..........................................       [100%]

============================= 42 passed in 0.06s ==============================
```

**Số tests pass:** 42 / 42

---

## 5. Similarity Predictions — Cá nhân (5 điểm)

| Pair | Sentence A | Sentence B | Dự đoán | Actual Score | Đúng? |
|------|-----------|-----------|---------|--------------|-------|
| 1 | Cần nguyên liệu gì để nấu bún mắm? | Nấu bún mắm cần chuẩn bị những nguyên liệu nào? | high | 0,8399 | Đúng |
| 2 | Khi nào cho mắm cá sặc vào nồi? | Mắm cá sặc được cho vào ở bước nào? | high | 0,7680 | Đúng |
| 3 | Bánh xèo miền Tây ăn kèm với rau sống. | Thời tiết Hà Nội hôm nay có mưa. | low | 0,4600 | Đúng |
| 4 | Địa chỉ quán bánh xèo ngon ở Cần Thơ. | Tìm nơi ăn bánh xèo miền Tây. | high | 0,5264 | Đúng |
| 5 | Cá lóc nướng trui có thịt ngọt và thơm. | Cá diêu hồng được luộc để nấu bún mắm. | low | 0,4840 | Đúng |

Các score được tính bằng `LocalEmbedder` với model `all-MiniLM-L6-v2` và hàm `compute_similarity()`. Tôi sử dụng ngưỡng `0,5`: score từ `0,5` trở lên được xem là high similarity, thấp hơn `0,5` là low similarity.

**Kết quả nào bất ngờ nhất? Điều này nói gì về cách embeddings biểu diễn nghĩa?**
> Cặp 3 bất ngờ nhất vì hai câu nói về bánh xèo và thời tiết hoàn toàn khác chủ đề nhưng vẫn đạt score `0,4600`, khá gần ngưỡng high. Điều này cho thấy embedding không chỉ phản ánh đúng/sai về mặt chủ đề mà còn chịu ảnh hưởng bởi cách diễn đạt, cấu trúc câu và giới hạn của model khi xử lý tiếng Việt. Vì vậy, cần đánh giá score theo dữ liệu thực tế và không nên dùng một ngưỡng similarity cố định cho mọi domain.

---

## 6. Results — Cá nhân (10 điểm)

Chạy 5 benchmark queries của nhóm trên implementation cá nhân của bạn trong package `src`. **5 queries phải trùng với các thành viên cùng nhóm.**

### Benchmark Queries & Gold Answers (nhóm thống nhất)

| # | Query | Gold Answer |
|---|-------|-------------|
| 1 | Bún mắm có ăn cùng với cá không |  Bún mắm có ăn cùng với cá. Trong cách nấu bún mắm chuẩn vị miền Tây, nguyên liệu bao gồm cá diêu hồng được làm sạch, cắt khúc giữa, bỏ xương, cắt miếng vừa ăn. Cá kết hợp với mực, heo quay và các loại rau tươi tạo nên hương vị đặc trưng của món bún mắm.|
| 2 | Trong nấu ăn, người miền Bắc gọi các nguyên liệu "trái thơm", "khổ qua", "củ sắn" và các hành động "bắc nồi", "lặt rau" là gì?|Trong nấu ăn, người miền Bắc gọi các nguyên liệu và hành động đó như sau:Trái thơm: DứaKhổ qua: Mướp đắngCủ sắn: Củ đậuBắc nồi: Đặt nồi lên bếpLặt rau: Nhặt rau |
| 3 |Ở miền tây có ăn chuột đồng không? | Có, ở miền Tây người ta ăn chuột đồng, đặc biệt là món chuột đồng nướng lu. Chuột đồng được bắt ở ruộng lúa, thịt chắc ngọt, được ướp gia vị rồi nướng trong lu đất cho đến khi vàng ruộm và thơm lừng. Món ăn này ăn kèm với rau sống, dưa leo, chấm muối ớt rất hợp vị và là đặc sản “chuẩn miền Tây”. |
| 4 |Làm sao để bánh xèo giòn lâu? |Cho toàn bộ gói bột bánh xèo pha sẵn vào tô lớn. Vì là bột pha sẵn nên đã có đầy đủ gia vị, hành khô, nước dừa. Tuy nhiên, nếu bạn muốn bánh xèo giòn rụm và thơm hơn, đừng quên làm theo công thức hướng dẫn để bột thêm phần hoàn hảo, giòn, béo và lâu bị ỉu. |
|5|Đặc sản nào ngon nhất vào mùa nước nổi?|Đặc sản ngon nhất vào mùa nước nổi là món Cá Linh Bông Điên Điển và Lẩu Cá Linh. Cá linh non, xương mềm, kết hợp với bông điên điển vàng rực, vị chua thanh của me, vị bùi của cá, vị giòn mát của bông điên điển tạo nên hương vị đặc trưng của mùa nước nổi miền Tây. Người dân miền Tây thường nói: “Ai chưa ăn cá linh bông điên điển là chưa biết mùa nước nổi”. Ngoài ra, món lẩu cá linh với rau nhút, kèo nèo và nhiều loại rau đồng quê cũng rất thơm ngon, đậm chất mùa lũ miền Tây.|

### Kết Quả Của Tôi

| # | Query | Top-1 Retrieved Chunk (tóm tắt) | Score | Relevant? | Agent Answer (tóm tắt) |
|---|-------|--------------------------------|-------|-----------|------------------------|
| 1 | Nguyên liệu nấu bún mắm cho 4 người | Mục `1.1. Chuẩn bị nguyên liệu`, chứa đầy đủ định lượng heo quay, cá, tôm, mực và mắm. | 0,9398 | Có — Top-1 | Liệt kê đầy đủ nguyên liệu và định lượng cho 4 người. |
| 2 | Khi nào cho mắm cá sặc vào nồi? | Mục các bước chế biến, chứa `Bước 2: Nấu mắm cá` và hướng dẫn nấu 300gr mắm với 500ml nước. | 0,8312 | Có — Top-1 | Trả lời cho mắm cá sặc vào ở Bước 2, sau đó dằm và lọc lấy nước cốt. |
| 3 | Địa chỉ quán bánh xèo ngon ở Cần Thơ | Chunk giới thiệu quán bánh xèo nhưng phần địa chỉ được retrieve chỉ có quán tại Tiền Giang. | 0,9031 | Không | Agent nói context chưa có địa chỉ bánh xèo cụ thể tại Cần Thơ. |
| 4 | Thời gian mùa nước nổi miền Tây | Chunk `Cá Linh Bông Điên Điển — Món Quà Mùa Nước Nổi`, ghi rõ tháng 8 đến tháng 11. | 0,7245 | Có — Top-1 | Trả lời mùa nước nổi diễn ra từ tháng 8 đến tháng 11. |
| 5 | Nơi mua mắm cá linh tại Hà Nội | Chunk CleverFood Goldmark City, có địa chỉ và xác nhận bán mắm cá linh. | 1,0016 | Có — Top-1; gold cụ thể ở Top-2 | Gợi ý Goldmark City, CleverFood Mỹ Đình và Mắm Bà Thạo Châu Đốc. |

**Bao nhiêu queries trả về chunk relevant trong top-3?** 4 / 5

---

## 7. What I Learned (5 điểm — Demo)

**Điều hay nhất tôi học được từ thành viên khác trong nhóm:**
> Tôi học được rằng không có một chiến lược chunking phù hợp với mọi loại tài liệu. Việc so sánh kết quả giữa các thành viên giúp tôi nhận ra cần lựa chọn chunk size và ranh giới chunk dựa trên cấu trúc thực tế của dữ liệu.

**Điều hay nhất tôi học được từ nhóm khác (qua demo):**
> Tôi học được cách sử dụng metadata filtering để tăng độ chính xác của retrieval và giảm các kết quả không liên quan. Các nhóm khác cũng cho thấy việc xây dựng benchmark queries đa dạng và phân tích failure case quan trọng không kém việc lựa chọn embedding model.

**Nếu làm lại, tôi sẽ thay đổi gì trong data strategy?**
>Tôi sẽ chuẩn hóa cấu trúc tài liệu ngay từ đầu và chia mỗi món ăn, bước nấu hoặc địa chỉ quán thành một section riêng. Tôi cũng sẽ gắn metadata chi tiết ở cấp chunk như dish, location, category và intent để cải thiện các query có điều kiện, đặc biệt là tìm quán theo địa điểm.

---

## Tự Đánh Giá

| Tiêu chí | Loại | Điểm tự đánh giá |
|----------|------|-------------------|
| Warm-up | Cá nhân | 5 / 5 |
| Document selection | Nhóm | 8 / 10 |
| Chunking strategy | Nhóm | 15 / 15 |
| My approach | Cá nhân | 10 / 10 |
| Similarity predictions | Cá nhân | 5 / 5 |
| Results | Cá nhân | 10 / 10 |
| Core implementation (tests) | Cá nhân | 30 / 30 |
| Demo | Nhóm | 5 / 5 |
| **Tổng** | | **98 / 100** |
