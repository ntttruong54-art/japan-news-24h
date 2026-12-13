# Japan News 24h (`日本ニュース24時`)

Hệ thống báo điện tử tổng hợp tin tức Nhật Bản tự động 24/24, chạy miễn phí trên **Vercel** kết hợp **GitHub Actions** cập nhật tin mới mỗi 1 giờ (theo giờ Nhật Bản JST).

## Tính năng nổi bật
- **Thu thập tin tự động từ báo Nhật uy tín (`scripts/fetch_news.py`):** NHKニュース, Yahoo!ニュース, TBS NEWS DIG, FNNプライムオンライン, 朝日新聞デジタル, 東洋経済オンライン, ITmedia NEWS.
- **Lọc trùng thông minh & chuẩn hóa dữ liệu:** Giữ 60–100 bài mới nhất, đầy đủ trường `id`, `title`, `summary`, `link`, `source`, `category`, `published_at` (JST), `thumbnail` (ảnh HD kèm fallback SVG tự động), `is_hot` và `last_updated`.
- **Public JSON API sẵn sàng tích hợp:** `public/data/news.json` cấu hình sẵn CORS (`*`) để các công cụ tạo video Shorts/TikTok/Reels đọc trực tiếp.
- **Tự động 24/24 miễn phí (`.github/workflows/update-news.yml`):** Chạy `cron: '0 * * * *'` + nút `workflow_dispatch`, tự động commit & push lên `main` kích hoạt Vercel deploy lại trong vài giây.
- **Giao diện hiện đại chuẩn báo Nhật (`public/`):** Font `Noto Sans JP`, hiển thị trạng thái `Cập nhật lúc: HH:mm (JST)`, khối Hero `速報 / HOT`, lọc theo chuyên mục & nguồn báo, tìm kiếm tức thì, chế độ Sáng/Tối và khung đọc nhanh kèm nút đọc bài gốc.

Xem hướng dẫn triển khai chi tiết từng bước tại [DEPLOY.md](DEPLOY.md).
