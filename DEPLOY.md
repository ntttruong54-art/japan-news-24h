# Hướng dẫn Triển khai `japan-news-24h` Chạy Tự Động 24/24 (Miễn phí)

Tài liệu này hướng dẫn chi tiết từng bước đưa dự án **Japan News 24h** lên **GitHub + GitHub Actions + Vercel** để website tự động thu thập tin mới từ báo Nhật **mỗi 1 giờ 1 lần 24/24** mà **không cần bật máy tính** và **hoàn toàn miễn phí**.

---

## Tổng quan cơ chế hoạt động 24/24

```text
GitHub Actions (cron: '0 * * * *' — mỗi giờ chạy 1 lần)
   │
   ▼
Chạy `python scripts/fetch_news.py`
(Quét RSS/JSON chính thức từ NHK, Yahoo! Japan, TBS NEWS DIG, FNN, Asahi...)
   │
   ▼
Xuất 60–100 bài mới nhất kèm ảnh HD -> `public/data/news.json`
   │
   ▼
Tự động `git commit` & `git push` lên nhánh `main` (nếu có tin mới)
   │
   ▼
Vercel tự động phát hiện commit mới -> Build & cập nhật web trong ~5 giây
   │
   ▼
Website đọc tin + Public JSON API (`https://<domain>/data/news.json`) luôn mới 24/24!
```

---

## Bước 1: Tạo Repository trên GitHub và đẩy code lên nhánh `main`

1. Đăng nhập [GitHub](https://github.com) → bấm dấu **`+`** ở góc phải trên → chọn **`New repository`**.
2. Đặt tên repo: `japan-news-24h` (nên để **Public** để tận hưởng hạn mức GitHub Actions miễn phí không giới hạn phút chạy!).
3. Không cần tích tạo sẵn README hay `.gitignore` → bấm **`Create repository`**.
4. Mở Terminal / PowerShell ngay tại thư mục gốc của dự án `japan-news-24h` và chạy lần lượt các lệnh sau (thay `<TEN_GITHUB_CUA_BAN>` bằng username GitHub của bạn):

```bash
git init
git add .
git commit -m "feat: initial Japan News 24h auto-updating news portal"
git branch -M main
git remote add origin https://github.com/<TEN_GITHUB_CUA_BAN>/japan-news-24h.git
git push -u origin main
```

---

## Bước 2: Bật quyền ghi (`Read and write permissions`) cho GitHub Actions (QUAN TRỌNG)

Để GitHub Actions có quyền tự động `commit` và `push` file `public/data/news.json` mới mỗi giờ lên nhánh `main`, bạn **bắt buộc** thực hiện bước này một lần duy nhất:

1. Mở repository `japan-news-24h` trên GitHub.
2. Vào tab **`Settings`** (Cài đặt) ở thanh menu trên cùng.
3. Ở cột menu bên trái, chọn **`Actions`** → **`General`**.
4. Cuộn xuống mục **`Workflow permissions`**.
5. Chọn tùy chọn **`Read and write permissions`** *(Đọc và ghi)*.
6. Bấm nút **`Save`** để lưu lại.

> **Lưu ý:** Nếu bỏ qua bước này, workflow sẽ báo lỗi `403 Permission denied` khi thực hiện `git push`.

---

## Bước 3: Kiểm tra chạy thử thủ công trên GitHub Actions

Bạn không cần đợi tới đầu giờ tiếp theo để kiểm tra — workflow đã cấu hình sẵn `workflow_dispatch`:

1. Trên trang repo GitHub, bấm vào tab **`Actions`**.
2. Ở danh sách bên trái, chọn **`Auto Update Japan News (Hourly)`**.
3. Bấm nút **`Run workflow`** (bên phải) → giữ nguyên nhánh `main` → bấm **`Run workflow`**.
4. Đợi khoảng 15–25 giây để dấu tích chuyển sang **màu xanh lá** (`Success`).
5. Quay lại tab **`Code`** — bạn sẽ thấy commit mới nhất từ **`github-actions[bot]`** với nội dung `chore(news): auto-update Japanese news (YYYY-MM-DD HH:MM JST)`.

Từ lúc này, GitHub Actions sẽ tự động chạy đúng lịch `cron: '0 * * * *'` mỗi tiếng 1 lần suốt 24/24 giờ.

> **Mẹo về giới hạn GitHub Actions:** GitHub có thể tự tạm dừng cron nếu repo không có hoạt động thủ công nào trong suốt 60 ngày liên tiếp (GitHub sẽ gửi email báo trước). Chỉ cần bấm **`Run workflow`** 1 lần là tiếp tục chạy bình thường.

---

## Bước 4: Kết nối với Vercel để Website tự cập nhật 24/24

1. Truy cập [Vercel Dashboard](https://vercel.com/new) và đăng nhập bằng tài khoản GitHub của bạn.
2. Tìm repository **`japan-news-24h`** → bấm **`Import`**.
3. Ở màn hình cấu hình dự án, Vercel sẽ **tự động đọc file `vercel.json`** có sẵn trong dự án:
   - **Framework Preset:** `Other`
   - **Build Command:** *(để trống — không cần build nặng)*
   - **Output Directory:** `.` *(hoặc để mặc định theo `vercel.json`)*
4. Bấm **`Deploy`** và đợi khoảng 5–10 giây.
5. Xong! Bạn sẽ nhận được đường link chính thức dạng `https://japan-news-24h.vercel.app`.

Kể từ đây, mỗi khi GitHub Actions tự cập nhật file `public/data/news.json` hàng giờ và đẩy lên nhánh `main`, **Vercel sẽ tự động cập nhật lại website ngay lập tức** hoàn toàn miễn phí!

---

## Bước 5: Sử dụng Public JSON API cho công cụ làm Video Shorts / TikTok

File `public/data/news.json` đã được cấu hình sẵn header **`Access-Control-Allow-Origin: *`** trong `vercel.json`, đóng vai trò như một **REST API công khai miễn phí**:

- **URL API sau khi deploy:** `https://<ten-mien-cua-ban>.vercel.app/data/news.json`
- **Ví dụ đọc trực tiếp bằng Python để lấy tin HOT làm video Shorts:**

```python
import json, urllib.request

url = "https://<ten-mien-cua-ban>.vercel.app/data/news.json"
data = json.loads(urllib.request.urlopen(url).read().decode("utf-8"))

print("Cập nhật lúc:", data["last_updated_jst"])
hot_news = [a for a in data["articles"] if a["is_hot"]]
for item in hot_news[:5]:
    print(f"[{item['source']}] {item['title']} -> {item['thumbnail']}")
```

---

## Chạy thử nghiệm và cập nhật thủ công trên máy cục bộ (Local)

1. **Cài thư viện nhẹ (chỉ cần `certifi`):**
   ```bash
   pip install -r scripts/requirements.txt
   ```
2. **Lấy tin Nhật Bản mới nhất ngay lập tức:**
   ```bash
   python scripts/fetch_news.py
   ```
3. **Mở máy chủ xem trước giao diện tại `http://localhost:8095`:**
   ```bash
   python scripts/serve_local.py
   ```
