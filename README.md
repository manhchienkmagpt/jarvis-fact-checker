# J.A.R.V.I.S. · Multi-Agent Fact Checker

Chrome Extension (Manifest V3) với giao diện Side Panel **Dark Pixel-Art HUD** kết hợp Backend Python cục bộ giúp tự động theo dõi bài đăng khi lướt mạng xã hội (**Facebook, YouTube, TikTok, X, Threads**), trò chuyện làm rõ thông tin và xác minh đa phương tiện (văn bản, hình ảnh, video, âm thanh).

## Hình minh họa ứng dụng

<p align="center">
  <img src="docs/images/welcome-hud.png" alt="J.A.R.V.I.S. Welcome HUD" width="275" />
  <img src="docs/images/skills-menu.png" alt="J.A.R.V.I.S. Skills Menu" width="275" />
  <img src="docs/images/verdict-card.png" alt="J.A.R.V.I.S. Checking Verdict Card" width="275" />
</p>

## Yêu cầu môi trường

- **Python** `3.12+` (đã kiểm thử trên Python `3.14` Windows)
- **Node.js** `20+` và `npm`
- **Antigravity CLI (`agy`)** đã đăng nhập (`agy login`)
- **Google Chrome** hoặc **Microsoft Edge**

## Hướng dẫn Setup

### 1. Clone dự án & cấu hình `.env`

```powershell
git clone https://github.com/manhchienkmagpt/jarvis-fact-checker.git
cd jarvis-fact-checker
copy .env.example .env
```

### 2. Cài đặt và khởi chạy Backend cục bộ

```powershell
python -m venv backend\.venv
.\backend\.venv\Scripts\pip.exe install -r backend\requirements.txt
.\backend\.venv\Scripts\python.exe run.py
```

Backend sẽ chạy tại `http://127.0.0.1:8765` (kiểm tra trạng thái tại `http://127.0.0.1:8765/api/health`).

### 3. Build và nạp Chrome Extension

```powershell
cd extension
npm install
npm run build
```

1. Mở trình duyệt Chrome/Edge và truy cập `chrome://extensions` (hoặc `edge://extensions`).
2. Bật **Developer mode** (Chế độ dành cho nhà phát triển).
3. Bấm **Load unpacked** (Tải tiện ích đã giải nén) và chọn thư mục `extension/dist`.
4. Ghim icon **J.A.R.V.I.S.** lên thanh công cụ và bấm mở Side Panel.

## Sử dụng nhanh

- Cuộn tới bất kỳ bài đăng hoặc video nào trên **Facebook, YouTube, TikTok, X, Threads** — J.A.R.V.I.S. sẽ tự động nhận diện bài đăng hiện tại.
- Nhắn câu hỏi tự nhiên (hệ thống tự định tuyến) hoặc gõ `/` để chọn nhanh kỹ năng bằng phím `↑` / `↓`, `Tab`, `Enter` hoặc click chuột:
  - `/checking`: Kiểm chứng toàn diện đa phương tiện (văn bản, hình ảnh/ELA, video, âm thanh)
  - `/questioning`: Hỏi đáp và làm rõ thông tin bài đăng hoặc kiến thức liên quan
  - `/summarize`: Tổng hợp các thông tin quan trọng nhất của bài đăng
