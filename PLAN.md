# Đặc tả Yêu cầu & Kế hoạch Thiết kế Hệ thống: J.A.R.V.I.S.

## Goal Description

Xây dựng **J.A.R.V.I.S.** — một **Chrome Extension (Manifest V3)** có giao diện **Side Panel chuẩn Atlassian Rovo × Stark HUD**, kết hợp **Local Python FastAPI Backend** vận hành **100% miễn phí** (chỉ dùng **`agy` CLI**, các thư viện ML/Audio/Forensics chạy cục bộ và các nguồn tìm kiếm công khai không cần API key).

Khác với công cụ quét tin giả một chiều, **J.A.R.V.I.S.** được thiết kế như một **trợ lý hội thoại đa năng theo ngữ cảnh mạng xã hội** trên **Facebook, YouTube, TikTok, X (Twitter), Threads** và trang web bất kỳ:
- **Trò chuyện & làm rõ thông tin đa lượt** trên bài viết, bình luận, ảnh và video đang xem (hỗ trợ **2 chế độ tốc độ** ngay trên khung chat: **`⚡ Trả lời nhanh`** và **`🧠 Suy nghĩ sâu`**).
- **Hệ thống `/skill` dạng Slash Command** (gõ `/` hoặc chọn từ thanh skill) gom gọn mọi năng lực chuyên sâu: `/verify`, `/deepfake`, `/listen`, `/compare`, `/bias`, `/recheck`, `/summary`.
- **Chọn mục tiêu chính xác & Ghim ngữ cảnh đa tab**: vừa tự đọc bài chính trên màn hình, vừa có **Target Picker** click chọn đúng bài/video/comment, và **Pin Multi-Tab** gom 2–4 bài từ nhiều nền tảng để so sánh chéo.

---

## 1. Phân tích Yêu cầu & Ma trận Đáp ứng (Requirements & Feasibility Matrix)

Bảng dưới đây đối chiếu trực tiếp từng yêu cầu thực tế với giải pháp kỹ thuật, giới hạn trung thực và cơ chế dự phòng để đảm bảo hệ thống **làm được thật — chạy ổn định — không đánh bóng quá thực tế**:

### 1.1. Yêu cầu Chức năng (Functional Requirements)

| Mã | Yêu cầu người dùng | Giải pháp kỹ thuật cụ thể | Rủi ro & Cơ chế xử lý |
| :--- | :--- | :--- | :--- |
| **FR-01** | **Trò chuyện, hỏi đáp, làm rõ thông tin theo ngữ cảnh** | Luồng chat đa lượt lưu theo `chat_threads` trong SQLite; đọc bài viết + bình luận + transcript + Verdict trước đó; stream phản hồi từng chữ qua SSE | Chống Prompt Injection từ bài đăng MXH bằng cách đóng khung dữ liệu bài viết tách biệt khỏi chỉ thị hệ thống |
| **FR-02** | **2 chế độ suy luận rõ ràng trên khung chat** | Toggle 2 mức: **`⚡ Trả lời nhanh`** (`effort: low`, 1 lượt `agy` cho chat / 2 lượt cho verify) và **`🧠 Suy nghĩ sâu`** (`effort: medium`, kích hoạt đầy đủ Hội đồng Đa Agent + Phản biện chéo) | Tránh độ trễ 40–60s khi người dùng chỉ muốn hỏi nhanh; giữ Live Agent Trace minh bạch ở chế độ Suy nghĩ sâu |
| **FR-03** | **Hệ thống `/skill` dễ dùng, mở rộng được** | Thanh gợi ý Slash Commands khi gõ `/` trong Chat Composer: `/verify`, `/deepfake`, `/listen`, `/compare`, `/bias`, `/recheck`, `/summary` | Hỗ trợ cả gõ tự nhiên không cần `/` (J.A.R.V.I.S. tự gợi ý chip `/skill` phù hợp chỉ với 1 click) |
| **FR-04** | **Đọc chính xác bài đăng trên 5 nền tảng MXH** | Content Script chuyên biệt cho **Facebook, YouTube, TikTok, X, Threads** + Generic Web; kết hợp **Target Picker** (hover highlight + click chọn đúng bài/ảnh/video/comment) | MXH đổi CSS class thường xuyên -> ưu tiên semantic ARIA selectors (`[role="article"]`, `article`, `video`, `time`) + Target Picker làm lưới an toàn 100% |
| **FR-05** | **Nghe & gỡ băng video không có phụ đề (`/listen`)** | YouTube ưu tiên `youtube-transcript-api` tức thì; TikTok & Facebook Reels dùng `chrome.tabCapture` + MV3 **Offscreen Document** ghi 15–30s âm thanh tab (không làm tắt tiếng video) -> PyAV (`av`) + **`faster-whisper`** cục bộ | Hoàn toàn không phụ thuộc `ffmpeg.exe` hay crawler dính login wall; chạy cục bộ trên CPU Windows Python 3.14 |
| **FR-06** | **Phát hiện Deepfake 4 loại (`/deepfake` + `/listen`)** | Tách rõ từng nhóm: (1) **EXIF/PNG/C2PA**, (2) **ELA Heatmap + Noise Residual** (cắt ghép Photoshop), (3) **FFT + ONNX AI/Face Detector + chuỗi 3–5 video keyframes + `agy` Isolated Vision** (ảnh AI & Face-swap), (4) **Audio Spectral/Jitter Forensics** (Voice-clone), (5) **Cross-Platform Timeline** (Cheapfake) | Ảnh qua filter MXH dễ gây báo động giả -> UI **tách bạch bằng chứng xác định cao** (C2PA, nguồn cũ hơn, báo chính thống) với **chỉ báo rủi ro tham khảo** (ELA/ONNX/Audio), không kết luận võ đoán |
| **FR-07** | **Đối chiếu đa nền tảng & Ghim đa tab (`/compare`)** | (A) Tự động đối chiếu tuyên bố qua **Google News RSS + DuckDuckGo + Wikipedia + Wayback Machine**; (B) Nút **`📌 Ghim`** lưu tối đa 4 bài từ nhiều tab (FB/TikTok/YouTube/Báo) vào cùng thread để `/compare` lập bảng so sánh mâu thuẫn | Facebook/TikTok chặn backend crawl bài riêng tư -> Pin Multi-Tab giải quyết triệt để bài toán so sánh bài trên MXH đóng! |
| **FR-08** | **Phân tích thiên kiến & Phản biện lại J.A.R.V.I.S. (`/bias`, `/recheck`)** | `/bias` soi clickbait, cắt câu lấy nghĩa, ngụy biện logic, ngôn ngữ kích động; `/recheck <góc nhìn/thời gian mới>` ép hệ thống chạy lại 1 lượt tìm kiếm mới và cập nhật nhận định trong thread | Tránh nhị phân hóa cứng nhắc "Đúng/Sai" với các bài viết thiên lệch/vùng xám |

### 1.2. Yêu cầu Phi chức năng (Non-Functional Requirements)

| Hạng mục | Mục tiêu thiết kế | Cách đo lường & Đảm bảo |
| :--- | :--- | :--- |
| **Chi phí vận hành** | **0 VNĐ (100% miễn phí)** | Không yêu cầu Gemini API key, OpenAI key, Tavily key hay Ollama; chỉ dùng `agy` CLI + thư viện Python cục bộ + nguồn công khai |
| **Độ trễ (Latency)** | Chat nhanh bắt đầu stream trong **2–4s**; `/verify` Nhanh **~10–15s**; `/verify` Suy nghĩ sâu **~18–28s** | Tối ưu số lượt gọi `agy`, chạy song song Search + Fetch + Forensics bằng `asyncio.gather`, cache kết quả 24h trong SQLite |
| **Chống Rate-Limit Search** | Không chết pipeline khi DuckDuckGo giới hạn truy vấn | Dùng **Google News RSS** làm nguồn tin chính thống chủ lực (vi/en), DuckDuckGo chạy qua Semaphore + Backoff + Fallback Wikipedia/Wayback |
| **Bảo mật cục bộ** | Không lộ dữ liệu nội bộ, không bị tấn công SSRF | Backend chỉ bind `127.0.0.1:8765`, bắt buộc header `X-Jarvis-Token`, CORS chỉ mở cho extension, DNS-Pinned SSRF Guard chặn IP nội bộ |
| **Tương thích môi trường** | Chạy mượt trên **Windows + Python 3.14.2 + Node 24** | Chỉ dùng các gói đã kiểm chứng có sẵn wheel trên máy (`onnxruntime`, `tesserocr`, `faster-whisper`, `av`, `Pillow`, `numpy`) |

---

## User Review Required

> [!IMPORTANT]
> Trước khi bắt tay tạo mã nguồn tại `d:\AI-SUPER-PROJECT\jarvis-fact-checker\`, vui lòng kiểm tra và xác nhận **3 điểm thiết kế quan trọng** sau:
>
> 1. **Cơ chế phân vai giữa 2 Chế độ (`Trả lời nhanh` / `Suy nghĩ sâu`) và 7 `/skill`**:
>    - Trên thanh nhập liệu chỉ có **1 nút gạt 2 chế độ** cực gọn: **`⚡ Trả lời nhanh`** (mặc định khi chat thường) và **`🧠 Suy nghĩ sâu`** (bật Hội đồng Đa Agent + Phản biện chéo).
>    - Toàn bộ tính năng chuyên biệt được gọi qua nút **`/` (Skills)** hoặc gõ thẳng `/verify`, `/deepfake`, `/listen`, `/compare`, `/bias`, `/recheck`, `/summary` — giữ giao diện sạch đẹp đúng chuẩn Rovo.
> 2. **Kiểm chứng thực tế `agy` Isolated Vision ở Phase 0**:
>    - Phase 0 (`scripts/verify_env.py`) sẽ kiểm tra trực tiếp xem `agy` CLI chạy trong thư mục tạm biệt lập (`--sandbox --mode plan`) có đọc được ảnh PNG/JPG trực tiếp không. Nếu chưa hỗ trợ trong chế độ headless, `/deepfake` tự động vận hành ổn định bằng **EXIF/C2PA + ELA Heatmap + FFT + ONNX Local Classifier + `tesserocr` OCR + `agy` Text Synthesis**.
> 3. **Quyền Chrome Extension cho `/listen` (Nghe video TikTok/Reels)**:
>    - Để gỡ băng giọng nói và kiểm tra Audio Deepfake trên video không có phụ đề, Extension cần thêm 2 quyền chuẩn MV3 là `tabCapture` và `offscreen` (chỉ kích hoạt **duy nhất** khi người dùng chủ động bấm `/listen` và có đèn báo đang ghi 15–30s rõ ràng trên UI).

---

## Kiến trúc Hệ thống (System Architecture)

### 1. Kiến trúc Tổng thể

```mermaid
flowchart LR
    subgraph Ext["Chrome Extension MV3 · J.A.R.V.I.S."]
        SP["Rovo × J.A.R.V.I.S. Side Panel\nChat + Fast/Deep Toggle + /Skill Palette + Pin Tray"]
        BG["Service Worker\nTab Capture Cropper + Context Menu + Audio Trigger"]
        OFF["Offscreen Document\nTab Audio Recorder (15-30s WebM)"]
        CS["Content Scripts + Target Picker\nFB · YouTube · TikTok · X · Threads · Generic"]
    end

    subgraph Backend["Local Python FastAPI Backend (127.0.0.1:8765)"]
        API["REST + SSE API\nLocal Token Auth + DNS-Pinned SSRF Guard"]
        DISP["Skill & Mode Dispatcher\nFast Mode vs Deep Think Mode"]
        AGY["AgyCliClient\nStream Text · JSON Schema · Isolated Vision"]

        subgraph Skills["7 Composable Skills & Agents"]
            S_CHAT["Chat & /summary · /bias · /recheck\nMulti-Turn Context + Quick Search"]
            S_VERIFY["/verify · Multi-Agent Council\nClaim Decomposer + Evidence + Cross-Platform + Judge"]
            S_DF["/deepfake · Media Forensics\nEXIF/C2PA + ELA/FFT + ONNX + Burst Keyframes"]
            S_LISTEN["/listen · Audio Pipeline\nPyAV + faster-whisper + Voice-Clone Forensics"]
            S_CMP["/compare · Multi-Tab Matrix\nCross-Platform Diff on Pinned Contexts"]
        end
    end

    subgraph FreeStack["100% Free Local Storage & Public Sources"]
        DB["SQLite WAL\nThreads · Pinned Contexts · Verifications · Cache"]
        MEDIA["Local Media Cache\nKeyframes · ELA Heatmaps · Spectrograms"]
        SEARCH["Resilient Free Search Aggregator\nGoogle News RSS · Wikipedia · DDG · Wayback · YT Sub"]
    end

    CS <-->|DOM + Picker BBox| BG
    BG <-->|Stream ID| OFF
    SP <-->|Extension Messaging| BG
    SP <-->|HTTP + SSE| API
    API --> DISP
    DISP --> Skills
    Skills <--> AGY
    S_DF <--> MEDIA
    S_LISTEN <--> MEDIA
    S_VERIFY <--> SEARCH
    S_CHAT <--> SEARCH
    S_CMP <--> SEARCH
    DISP <--> DB
```

### 2. Kiến trúc 2 Tốc độ: `⚡ Trả lời nhanh` vs `🧠 Suy nghĩ sâu`

```mermaid
sequenceDiagram
    participant U as Người dùng (Side Panel)
    participant API as FastAPI Skill Dispatcher (SSE)
    participant PY as Python Parallel Tools (Search / Forensics / Whisper)
    participant AGY as agy CLI (Gemini Hydrogen)

    alt Chế độ ⚡ Trả lời nhanh (Chat thường / /summary / /bias)
        U->>API: Gửi câu hỏi + Context đang xem / Ghim
        opt Câu hỏi cần kiến thức nền ngoài bài viết
            API->>PY: Quick Lookup (Google News RSS + Wikipedia ~1-2s)
            PY-->>API: Top 3 trích đoạn nguồn
        end
        API->>AGY: 1 lượt agy streaming (effort: low)
        AGY-->>U: SSE text_delta (2-4s bắt đầu hiện chữ + nguồn [1][2])
    else Chế độ 🧠 Suy nghĩ sâu (/verify / /deepfake / /compare)
        U->>API: Gửi lệnh /skill + Context + Media/Keyframes
        API->>AGY: Lượt 1 (effort: low): Tách Atomic Claims + Query Plan
        AGY-->>U: SSE agent_done (Claim Decomposer)
        API->>PY: Chạy song song: Forensics (ELA/FFT/ONNX) + Google News RSS + DDG + Wiki + Wayback
        PY-->>U: SSE live tool traces + ELA Heatmap + Sources
        API->>AGY: Lượt 2-3 (effort: medium): Skeptic phản biện + Judge hiệu chuẩn điểm tin cậy
        AGY-->>U: SSE final_verdict (Rich Verdict Card + Citations + Follow-up Chips)
    end
```

### 3. Bố cục Giao diện Side Panel (Rovo × J.A.R.V.I.S.)

```text
┌─────────────────────────────────────────────────────────┐
│ [◉] J.A.R.V.I.S.                  [+ Mới] [📜] [☀] [⚙]  │ ← Arc Core Status + Rovo Controls
├─────────────────────────────────────────────────────────┤
│ ● [FB] Page Tin Nóng · 2 ảnh · 1 video     [🎯][📌][ON] │ ← Context Pill + Picker + Pin + Toggle
│ Đã ghim (2): [📌 FB: Bài viết A ×] [📌 TT: Video B ×]    │ ← Multi-Tab Pinned Context Tray
├─────────────────────────────────────────────────────────┤
│                                                         │
│  [User]: Video này nói vụ gì mà mọi người tranh cãi vậy?│ ← Multi-Turn Conversation Feed
│                                                         │
│  [J.A.R.V.I.S.]: Thưa bạn, tôi vừa đọc bối cảnh bài viết│
│  và tóm tắt 3 ý chính... Bạn có muốn tôi chạy `/listen` │
│  để nghe lời nói trong video hoặc `/verify` kiểm chứng? │
│  [🎙 /listen] [🛡 /verify] [⚖ /bias]                    │ ← 1-click Suggested Skill Chips
│                                                         │
│  [User]: /verify                                        │
│  ▼ Nhật ký Hội đồng · Chế độ Suy nghĩ sâu (16.2s)       │ ← Collapsible Live SSE Trace
│    ✓ Claim Decomposer · Forensics · News/Wiki · Judge   │
│  ┌───────────────────────────────────────────────────┐  │
│  │ ⚠ GÂY HIỂU LẦM · TIN CŨ XÀO LẠI       [Tin cậy 26]│  │ ← Rovo-Style Rich Verdict Card
│  │ [Luận điểm (3)] [Deepfake & ELA] [Đa nền tảng]    │  │
│  │ • Bằng chứng xác định: Ảnh gốc đăng 2022 trên X[1]│  │
│  │ • Chỉ báo thị giác: ELA phát hiện sửa biển hiệu   │  │
│  │ [🔍 So sánh ELA] [🌐 Tra ảnh gốc] [Nguồn: VTV[1]] │  │
│  └───────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────┤
│ Nhắn hỏi J.A.R.V.I.S. hoặc gõ / để chọn skill...        │ ← Rovo Composer + /Skill Popover
│ [/ Skills] [📎 Ảnh]     [⚡ Nhanh | 🧠 Suy nghĩ sâu] [↵]│ ← Clean 2-Mode Toggle
└─────────────────────────────────────────────────────────┘
```

### 4. Đặc tả Chi tiết 7 `/skill` của J.A.R.V.I.S.

| Lệnh `/skill` | Vai trò & Đầu vào | Đầu ra hiển thị trên Side Panel |
| :--- | :--- | :--- |
| **`/verify`** | Kiểm chứng toàn diện bài đăng/video đang xem (hoặc đoạn text người dùng dán) | **Live Agent Trace** + **Verdict Card** (Trust Score 0–100, Claims, Media Forensics, Cross-Platform Timeline, Citations `[1][2]`) |
| **`/deepfake`** | Chuyên sâu soi ảnh hiện tại hoặc chụp chuỗi **3–5 keyframes** từ video | **Media Forensics Card**: EXIF/C2PA + **ELA Before/After Slider** + FFT + ONNX AI/Face score + `agy` Vision + phân tách rõ *Bằng chứng cứng* vs *Chỉ báo tham khảo* |
| **`/listen`** | Thu âm 15–30s từ tab video đang phát (TikTok/Reels/YouTube) hoặc lấy phụ đề YouTube | **Transcript Card** (văn bản lời nói đã gỡ băng tự động gắn vào Context) + **Audio Voice-Clone Risk Report** (Spectrogram + chỉ số giọng AI) + nút 1-click `/verify` trên lời nói vừa nghe |
| **`/compare`** | Đối chiếu chéo từ **2–4 bài đã Ghim (`📌`)** ở các tab/nền tảng khác nhau | **Cross-Platform Comparison Card**: Bảng điểm đồng thuận, điểm mâu thuẫn, mốc thời gian xuất hiện sớm nhất và nguồn đáng tin hơn |
| **`/bias`** | Phân tích ngụy biện, giật tít (clickbait), cắt câu lấy nghĩa và thao túng cảm xúc | **Bias & Rhetoric Card**: Mức độ trung lập/giật tít, liệt kê câu từ cảm tính/ngụy biện kèm giải thích khách quan |
| **`/recheck <yêu cầu>`** | Chạy lại lượt tra cứu mới theo phản biện/gợi ý của người dùng (VD: `/recheck tìm nguồn mới năm 2026`) | Cập nhật nguồn mới tìm được + đối chiếu xem nhận định cũ có cần thay đổi không |
| **`/summary`** | Tóm tắt nhanh ý chính, bối cảnh, nhân vật và giải thích thuật ngữ khó trong bài/video | Phản hồi Markdown gọn đẹp có cấu trúc + gợi ý các câu hỏi đào sâu |

---

## Proposed Changes

Toàn bộ dự án được tổ chức tại `d:\AI-SUPER-PROJECT\jarvis-fact-checker\` gồm 2 module độc lập: `backend/` (Python FastAPI) và `extension/` (Chrome Manifest V3 + React + Vite).

---

### Component 1: Khung Dự án, Kiểm chứng Môi trường & `agy` CLI Adapter

#### [NEW] `jarvis-fact-checker/.env.example`
```ini
JARVIS_HOST=127.0.0.1
JARVIS_PORT=8765
JARVIS_TOKEN=jarvis-local-dev-token
AGY_ENABLED=true
AGY_BIN=agy
AGY_MODEL=gemini-4-hydrogen-medium
AGY_FAST_EFFORT=low
AGY_DEEP_EFFORT=medium
AGY_CONCURRENCY=3
AGY_VISION_ENABLED=true
ONNX_DEEPFAKE_ENABLED=true
WHISPER_MODEL=base
CACHE_TTL_HOURS=24
```

#### [NEW] `jarvis-fact-checker/backend/pyproject.toml`
#### [NEW] `jarvis-fact-checker/backend/requirements.txt`
Toàn bộ gói 100% tương thích **Python 3.14.2 Windows**:
- API & Web: `fastapi`, `uvicorn[standard]`, `pydantic-settings`, `httpx`, `python-multipart`, `beautifulsoup4`, `ddgs`, `youtube-transcript-api`
- Forensics, OCR & Audio: `pillow`, `numpy`, `onnxruntime`, `tesserocr`, `av`, `faster-whisper`
- Quality: `pytest`, `pytest-asyncio`, `ruff`

#### [NEW] `jarvis-fact-checker/backend/scripts/verify_env.py`
Script kiểm chứng Phase 0 xác nhận trên máy thực tế:
1. `agy` CLI phản hồi JSON Schema ở cả `effort=low` và `effort=medium`.
2. Khả năng đọc ảnh trực tiếp (`Isolated Image Vision`) của `agy` trong `TemporaryDirectory` với `--sandbox --mode plan`.
3. Import và smoke-test thành công `Pillow`, `numpy`, `onnxruntime`, `tesserocr`, `av`, `faster_whisper`, `ddgs`, `youtube_transcript_api` + Google News RSS fetch.

#### [NEW] `jarvis-fact-checker/backend/app/llm/agy_client.py`
Bọc `agy.exe` qua `asyncio.create_subprocess_exec` hỗ trợ tham số `effort` động (`low` cho chế độ Nhanh, `medium` cho chế độ Suy nghĩ sâu):
- `generate_text_stream(prompt, system_prompt, effort, timeout, on_delta)`: stream token real-time cho chat & `/summary` & `/bias`.
- `generate_structured(prompt, schema_model, system_prompt, effort, timeout)`: dùng `--json-schema` kết hợp validate Pydantic 2 lần thử.
- `analyze_media_isolated(image_paths, prompt, schema_model, effort, timeout)`: chạy `agy` trong thư mục tạm chỉ chứa ảnh cần soi; tự động fallback sang Local Forensics nếu headless vision chưa khả dụng.

---

### Component 2: Backend Core, Bảo mật & Lưu trữ SQLite

#### [NEW] `jarvis-fact-checker/backend/app/config.py`
#### [NEW] `jarvis-fact-checker/backend/app/security.py`
- **Local Token Auth** (`X-Jarvis-Token`) + giới hạn CORS cho `chrome-extension://*` và `http://127.0.0.1:*`.
- **DNS-Pinned SSRF Guard** (kế thừa cơ chế kiểm tra `ip.is_global`, pin IP và giữ `sni_hostname` từ `ai-personal-memory/backend/app/ingestion/web.py`), bảo vệ toàn bộ luồng tải bài báo và tải ảnh gốc.

#### [NEW] `jarvis-fact-checker/backend/app/db/database.py`
#### [NEW] `jarvis-fact-checker/backend/app/db/domain_tiers.json`
SQLite WAL với 5 bảng:
- `chat_threads`: quản lý phiên hội thoại (`id`, `title`, `platform`, `source_url`, `updated_at`).
- `pinned_contexts`: lưu tối đa 4 bài đăng/video/transcript được ghim trong mỗi `thread_id` (phục vụ `/compare` & chat đa nguồn).
- `chat_messages`: lưu toàn bộ lượt hỏi-đáp + tin nhắn dạng Rich Card (`text`, `verdict_card`, `deepfake_card`, `transcript_card`, `compare_card`, `bias_card`).
- `verifications`: lưu kết quả kiểm chứng chuẩn hóa & hash để tái sử dụng nhanh.
- `evidence_cache`: cache kết quả tìm kiếm/bài báo 24h chống rate-limit.

#### [NEW] `jarvis-fact-checker/backend/app/schemas/models.py`
#### [NEW] `jarvis-fact-checker/backend/app/schemas/events.py`
Định nghĩa hợp đồng Pydantic cho `ExtractedPost`, `PinnedContext`, `ChatRequest` (`mode: "fast" | "deep"`, `skill: Optional[SkillName]`), `VerdictCard`, `MediaForensicsReport` (tách riêng `hard_evidence[]` và `heuristic_signals[]`), `AudioAnalysisReport`, `BiasReport`, `ComparisonMatrix`, và các sự kiện SSE (`text_delta`, `agent_start`, `tool_log`, `agent_done`, `rich_card`, `suggested_actions`, `error`).

---

### Component 3: Bộ Công cụ Miễn phí, Deepfake Forensics & Audio Pipeline

#### [NEW] `jarvis-fact-checker/backend/app/tools/search_aggregator.py`
Bộ tìm kiếm tổng hợp 100% miễn phí có cơ chế chống rate-limit:
1. **Google News RSS (`news.google.com/rss/search`)** cho tiếng Việt (`hl=vi&gl=VN`) & tiếng Anh (`hl=en-US&gl=US`) — cập nhật tin nóng báo chính thống theo phút.
2. **Wikipedia REST API** (`vi.wikipedia.org`, `en.wikipedia.org`) — tra cứu nhanh nhân vật/sự kiện/thuật ngữ (<300ms).
3. **DuckDuckGo (`ddgs`)** đi qua `asyncio.Semaphore(2)` + backoff + cache SQLite — truy vấn rộng và tìm chéo MXH (`site:youtube.com`, `site:x.com`, `site:factcheck.afp.com`, `site:tingia.gov.vn`).
4. **Wayback Machine CDX API** (`web.archive.org`) — kiểm tra mốc lưu trữ sớm nhất của URL.

#### [NEW] `jarvis-fact-checker/backend/app/tools/page_fetcher.py`
#### [NEW] `jarvis-fact-checker/backend/app/tools/youtube_transcript.py`
- Tải nội dung bài báo nguồn qua DNS-Pinned SSRF Guard, trích ngày đăng (`datePublished` / meta tags) và các đoạn văn sát claim nhất.
- Lấy phụ đề YouTube/Shorts đa ngôn ngữ kèm timestamp quanh vị trí đang xem.

#### [NEW] `jarvis-fact-checker/backend/app/forensics/metadata.py`
#### [NEW] `jarvis-fact-checker/backend/app/forensics/signal_analysis.py`
#### [NEW] `jarvis-fact-checker/backend/app/forensics/ml_detector.py`
#### [NEW] `jarvis-fact-checker/backend/app/forensics/ocr.py`
- **Metadata/Provenance**: EXIF, XMP, PNG AI-prompt chunks, kiểm tra byte C2PA/JUMBF, ghi nhận trung thực khi MXH đã xóa EXIF.
- **Signal Forensics**: Sinh ảnh **ELA Heatmap** (PNG lưu `media_cache/`), tính **FFT 2D Spectral Score**, **Local Noise Residual Variance**, **Perceptual dHash**, và hỗ trợ đánh giá đồng bộ trên chuỗi **3–5 video keyframes**.
- **Optional Local ONNX Detector**: Nạp model ONNX qua `onnxruntime` (face crop + AI/Deepfake score) với graceful fallback nếu người dùng chưa tải trọng số.
- **Local OCR**: `tesserocr` (`vie+eng`) trích chữ từ ảnh/meme/video overlay.

#### [NEW] `jarvis-fact-checker/backend/app/forensics/audio_pipeline.py`
Đường ống cho `/listen`:
- Giải mã file audio WebM/OGG/MP3 bằng **PyAV (`av`)** thành PCM 16kHz (không cần `ffmpeg.exe`).
- Gỡ băng giọng nói sang văn bản bằng **`faster-whisper`** (`base`, `compute_type="int8"`).
- **Audio Voice-Clone Forensics**: Phân tích phổ tần số cao (vocoder high-frequency roll-off), độ biến thiên cao độ tự nhiên (F0 jitter), độ phẳng của khoảng lặng (synthetic room-tone silence) + xuất ảnh **Spectrogram PNG** để hiển thị minh họa và báo chỉ báo rủi ro giọng AI một cách minh bạch.

---

### Component 4: Skill Dispatcher, Multi-Agent Council & FastAPI Routes

#### [NEW] `jarvis-fact-checker/backend/app/llm/prompts.py`
#### [NEW] `jarvis-fact-checker/backend/app/agents/dispatcher.py`
#### [NEW] `jarvis-fact-checker/backend/app/agents/chat_agent.py`
#### [NEW] `jarvis-fact-checker/backend/app/agents/council.py`
#### [NEW] `jarvis-fact-checker/backend/app/agents/skills_extra.py`
- **`dispatcher.py`**: Nhận tin nhắn từ khung chat, phân tách cú pháp `/skill` (nếu có) và cờ `mode` (`fast` vs `deep`) để định tuyến sạch sẽ:
  - Chat tự do (`chat_agent.py`): đọc Context đang xem + Pinned Contexts + lịch sử Thread; nếu câu hỏi cần thông tin ngoài bài (heuristic nhẹ không tốn thêm lượt `agy`), tự gọi nhanh Google News RSS + Wikipedia rồi stream câu trả lời kèm `[1][2]` và gợi ý chip `/skill`.
  - `/verify` (`council.py`):
    - **Chế độ Nhanh**: 2 lượt `agy` (`effort: low` tách claims -> chạy song song Forensics + Search Aggregator + Wayback -> `effort: low/medium` chốt Verdict Card, ~10–15s).
    - **Chế độ Suy nghĩ sâu**: 3 lượt `agy` (`effort: low` tách claims -> chạy song song Forensics 3 lớp + Multi-Source Search + Cross-Platform Timeline -> `effort: medium` Skeptic phản biện mâu thuẫn & Judge hiệu chuẩn điểm tin cậy, ~18–28s).
  - `/deepfake`, `/bias`, `/compare`, `/recheck`, `/summary` (`skills_extra.py`): thực thi chuyên biệt theo đúng cấu trúc card tương ứng.

#### [NEW] `jarvis-fact-checker/backend/app/api/routes_chat.py`
#### [NEW] `jarvis-fact-checker/backend/app/api/routes_audio.py`
#### [NEW] `jarvis-fact-checker/backend/app/api/routes_threads.py`
#### [NEW] `jarvis-fact-checker/backend/app/api/routes_health.py`
#### [NEW] `jarvis-fact-checker/backend/app/main.py`
#### [NEW] `jarvis-fact-checker/run.py`
Các endpoint chính:
- `GET /api/health`
- `POST /api/chat/stream` (SSE hợp nhất cho mọi cuộc trò chuyện và 7 `/skill`)
- `POST /api/audio/analyze` (nhận WebM audio từ `/listen`, trả transcript + Audio Voice-Clone report + tự gắn vào `thread_id`)
- `GET/POST/DELETE /api/threads`, `/api/threads/{id}/pins`, `GET /api/media/{filename}`

---

### Component 5: Chrome Extension MV3 — Multi-Platform Extractors, Target Picker & Tab Audio Capture

#### [NEW] `jarvis-fact-checker/extension/manifest.json`
Manifest V3 với quyền tối thiểu cần thiết: `sidePanel`, `activeTab`, `tabs`, `scripting`, `storage`, `contextMenus`, `tabCapture`, `offscreen`.

#### [NEW] `jarvis-fact-checker/extension/src/background/service-worker.ts`
#### [NEW] `jarvis-fact-checker/extension/src/offscreen/offscreen.html`
#### [NEW] `jarvis-fact-checker/extension/src/offscreen/offscreen.ts`
- Mở Side Panel khi click icon; đăng ký Context Menu chuột phải (*"Hỏi / Kiểm chứng bằng J.A.R.V.I.S."*).
- **Single & Burst Keyframe Capture**: Dùng `chrome.tabs.captureVisibleTab` + `OffscreenCanvas` crop theo bounding box (hỗ trợ chụp 1 ảnh hoặc **3–5 keyframes cách nhau 0.8s** khi chạy `/deepfake` trên video).
- **Tab Audio Capture (`/listen`)**: Lấy `streamId` qua `chrome.tabCapture.getMediaStreamId`, mở Offscreen Document ghi 15–30s âm thanh `audio/webm` (đồng thời nối âm thanh ra loa `audioCtx.destination` để người dùng vẫn nghe video bình thường), gửi blob lên Backend.

#### [NEW] `jarvis-fact-checker/extension/src/content/index.ts`
#### [NEW] `jarvis-fact-checker/extension/src/content/picker.ts`
#### [NEW] `jarvis-fact-checker/extension/src/content/extractors/facebook.ts`
#### [NEW] `jarvis-fact-checker/extension/src/content/extractors/youtube.ts`
#### [NEW] `jarvis-fact-checker/extension/src/content/extractors/tiktok.ts`
#### [NEW] `jarvis-fact-checker/extension/src/content/extractors/x_threads.ts`
#### [NEW] `jarvis-fact-checker/extension/src/content/extractors/generic.ts`
- **Target Picker (`picker.ts`)**: Khi người dùng bấm nút `🎯 Chọn bài` trong Side Panel, vẽ khung highlight cyan mảnh theo con trỏ chuột trên các khối bài đăng/video/ảnh/comment; click 1 lần để khóa đúng mục tiêu và tự nhấn *"Xem thêm"* nếu cần (chỉ trên đúng bài người dùng chọn).

---

### Component 6: Giao diện Side Panel Chuẩn Rovo × J.A.R.V.I.S.

#### [NEW] `jarvis-fact-checker/extension/package.json`
#### [NEW] `jarvis-fact-checker/extension/vite.config.ts`
#### [NEW] `jarvis-fact-checker/extension/src/shared/types.ts`
#### [NEW] `jarvis-fact-checker/extension/src/sidepanel/App.tsx`
#### [NEW] `jarvis-fact-checker/extension/src/sidepanel/components/HeaderBar.tsx`
#### [NEW] `jarvis-fact-checker/extension/src/sidepanel/components/ContextBar.tsx`
- Hiển thị Context hiện tại (`[FB]`, `[YT]`, `[TT]`, `[X]`, `[TH]`, `[WEB]`), nút `🎯 Chọn bài`, nút `📌 Ghim`, toggle ON/OFF, và **Pinned Context Tray** hiện các bài đã ghim từ nhiều tab.
#### [NEW] `jarvis-fact-checker/extension/src/sidepanel/components/ChatFeed.tsx`
- Luồng hội thoại đa lượt stream Markdown mượt mà + inline citation pills `[1][2]` + nhúng trực tiếp các Rich Cards (`VerdictCard`, `DeepfakeCard`, `TranscriptCard`, `CompareCard`, `BiasCard`) + Suggested Skill Chips sau mỗi phản hồi.
#### [NEW] `jarvis-fact-checker/extension/src/sidepanel/components/ChatComposer.tsx`
- Khung nhập liệu chuẩn Rovo tích hợp:
  - **Slash Command Popover (`/`)**: gõ `/` hoặc bấm nút `/ Skills` mở danh sách 7 skill có mô tả ngắn + phím mũi tên chọn nhanh.
  - **2-Mode Pill Toggle**: `⚡ Trả lời nhanh` | `🧠 Suy nghĩ sâu`.
  - Đính kèm ảnh / nút chụp nhanh khung video / nút ghi âm `/listen` có đồng hồ đếm giây.
#### [NEW] `jarvis-fact-checker/extension/src/sidepanel/components/LiveAgentTrace.tsx`
#### [NEW] `jarvis-fact-checker/extension/src/sidepanel/components/VerdictCard.tsx`
#### [NEW] `jarvis-fact-checker/extension/src/sidepanel/components/ElaHeatmapModal.tsx`
- Trình so sánh trượt **Before / After Slider** (Ảnh gốc vs ELA Heatmap), tách rõ *Bằng chứng xác định* vs *Chỉ báo tham khảo*, kèm nút mở nhanh tra cứu ảnh đảo chiều (Google Lens / TinEye).
#### [NEW] `jarvis-fact-checker/extension/src/sidepanel/components/ThreadDrawer.tsx`
#### [NEW] `jarvis-fact-checker/extension/src/sidepanel/components/SettingsModal.tsx`
#### [NEW] `jarvis-fact-checker/extension/src/sidepanel/lib/api.ts`
#### [NEW] `jarvis-fact-checker/extension/src/sidepanel/lib/chrome-bridge.ts`

---

## Lộ trình Thực thi (Phased Execution Order)

1. **Phase 0 — Khởi tạo & Kiểm chứng Môi trường**: Tạo `d:\AI-SUPER-PROJECT\jarvis-fact-checker\`, sao lưu `PLAN.md`, cài `.venv` & `extension/node_modules`, chạy `verify_env.py` kiểm chứng `agy` CLI (`low`/`medium` + isolated vision), `faster-whisper`, `av`, `onnxruntime`, `tesserocr`, Google News RSS & `ddgs`.
2. **Phase 1 — Backend Core, Security & SQLite Threads/Pins**: FastAPI (`127.0.0.1:8765`), Local Token Auth, DNS-Pinned SSRF Guard, SQLite WAL (5 bảng), `domain_tiers.json`, `AgyCliClient`.
3. **Phase 2 — Free Search Aggregator, Forensics & Audio Pipeline**: Google News RSS + Wikipedia + DDG + Wayback + YouTube Transcript; ELA Heatmap + FFT + EXIF/C2PA + ONNX + OCR; PyAV + `faster-whisper` + Audio Voice-Clone Forensics.
4. **Phase 3 — Skill Dispatcher, Interactive Chat & 2-Speed Multi-Agent Council**: Triển khai đầy đủ chat ngữ cảnh đa lượt + 7 `/skill` (`/verify`, `/deepfake`, `/listen`, `/compare`, `/bias`, `/recheck`, `/summary`) + chế độ `⚡ Nhanh` / `🧠 Suy nghĩ sâu` + SSE streaming.
5. **Phase 4 — Chrome Extension MV3 (Extractors, Target Picker, Burst Frame & Tab Audio Capture)**: Manifest V3, Service Worker, Offscreen Audio Recorder, Target Picker, và 6 DOM Extractors.
6. **Phase 5 — Giao diện Side Panel Chuẩn Rovo × J.A.R.V.I.S.**: Hoàn thiện toàn bộ UI components (Header Arc Core, Context Bar + Pinned Tray, ChatFeed + 5 Rich Cards, Composer + `/` Skill Palette + Fast/Deep Toggle, ELA Slider, Stark Light & Arc Dark themes).
7. **Phase 6 — Kiểm thử Tự động, Tối ưu & Demo Showcase**: Chạy toàn bộ `pytest`, `ruff`, `tsc`, `vite build`, benchmark 5 ca kiểm thử thực tế và hoàn thiện `README.md` + `walkthrough.md`.

---

## Verification Plan

### Automated Tests
Toàn bộ các lệnh kiểm thử tự động sau sẽ được chạy và xác nhận pass 100%:

1. **Kiểm chứng môi trường & `agy` CLI**:
   ```powershell
   & "d:\AI-SUPER-PROJECT\jarvis-fact-checker\backend\.venv\Scripts\python.exe" "d:\AI-SUPER-PROJECT\jarvis-fact-checker\backend\scripts\verify_env.py"
   ```
2. **Backend Unit & Integration Tests (`pytest`) + Lint (`ruff`)**:
   ```powershell
   & "d:\AI-SUPER-PROJECT\jarvis-fact-checker\backend\.venv\Scripts\pytest.exe" "d:\AI-SUPER-PROJECT\jarvis-fact-checker\backend\tests" -v
   & "d:\AI-SUPER-PROJECT\jarvis-fact-checker\backend\.venv\Scripts\ruff.exe" check "d:\AI-SUPER-PROJECT\jarvis-fact-checker\backend"
   ```
   Bộ test bao gồm:
   - `test_forensics.py`: kiểm thử ELA Heatmap phát hiện vùng ảnh ghép, EXIF/PNG chunk parser, FFT score, audio spectral forensics trên tín hiệu sóng tổng hợp, và graceful fallback khi không có ONNX model.
   - `test_ssrf_and_auth.py`: xác nhận DNS-Pinned SSRF Guard chặn IP nội bộ (`127.0.0.1`, `169.254.169.254`, `10.0.0.1`) và API từ chối request thiếu `X-Jarvis-Token`.
   - `test_search_and_skills.py`: kiểm thử Google News RSS parser, rate-limit backoff của DDG, cú pháp phân tách 7 `/skill`, và luồng Pin Multi-Tab `/compare`.
   - `test_council_and_stream.py`: mock `AgyCliClient` kiểm thử cả 2 chế độ `fast` và `deep`, kiểm tra quy tắc Skeptic (*ảnh thật nhưng sai ngữ cảnh -> `misleading`*), kiểm tra SSE streaming cho Chat, `/verify`, `/bias`, `/recheck` và lưu lịch sử thread vào SQLite.
3. **Extension Type Check & Production Build**:
   ```powershell
   cd "d:\AI-SUPER-PROJECT\jarvis-fact-checker\extension"
   npm run typecheck
   npm run build
   ```

### Manual Verification (E2E trên Chrome/Edge)
1. Chạy `python run.py` khởi động Backend tại `127.0.0.1:8765`, mở `chrome://extensions` -> **Load unpacked** thư mục `extension/dist`.
2. **Kịch bản 1 — Trò chuyện nhanh & Target Picker (Facebook / X / Threads)**: Mở feed có nhiều bài -> bấm `🎯 Chọn bài` click đúng 1 bài -> nhắn hỏi tự nhiên bằng chế độ `⚡ Trả lời nhanh` (*"Bài này đang tranh cãi chuyện gì?"*) -> kiểm tra stream chữ mượt trong 2–4s và gợi ý chip `/skill`.
3. **Kịch bản 2 — Nghe & kiểm chứng video không phụ đề (`/listen` -> `/verify` trên TikTok / Facebook Reels)**: Mở 1 video đang phát tiếng -> gõ `/listen` -> xác nhận video vẫn phát tiếng bình thường, sau 15s trả về **Transcript Card** + **Audio Voice-Clone Report** -> bấm 1-click `/verify` kiểm chứng lời nói vừa nghe.
4. **Kịch bản 3 — Soi Deepfake ảnh/video (`/deepfake`)**: Chạy `/deepfake` trên 1 ảnh nghi chỉnh sửa và 1 video -> xác nhận mở được **ELA Before/After Slider** và báo cáo tách bạch rõ *Bằng chứng xác định* vs *Chỉ báo tham khảo*.
5. **Kịch bản 4 — So sánh chéo đa nền tảng (`📌 Ghim` + `/compare`)**: Ghim 1 bài từ Facebook và 1 bài/video từ YouTube hoặc báo điện tử -> gõ `/compare` -> xác nhận ra **Cross-Platform Comparison Matrix**.
6. **Kịch bản 5 — Phân tích thiên kiến & Phản biện (`/bias`, `/recheck`, Suy nghĩ sâu)**: Chuyển sang **`🧠 Suy nghĩ sâu`**, chạy `/bias` trên bài giật tít và thử phản biện `/recheck tìm nguồn chính thống mới hơn` -> xác nhận J.A.R.V.I.S. chạy lại tìm kiếm và cập nhật câu trả lời trong cùng thread.
