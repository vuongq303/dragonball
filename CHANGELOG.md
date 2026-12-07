# Thay đổi build đa nền tảng

- Thêm bước staging dùng chung từ commit Git, kiểm tra archive và in SHA-256. Gói thử không chứa hai archive RAR mã hóa. Các tệp game gốc vẫn nằm trong checkout.
- Thêm launcher desktop, build FreeJ2ME-Plus từ nguồn upstream ghim commit và tạo app-image native cho Linux, Windows hoặc macOS theo máy build. Launcher dùng vùng dữ liệu ứng dụng và adapter Java ME giới hạn kết nối của bản offline.
- Thêm pipeline chuyển đổi ứng dụng Android, bản APK/AAB Debug đã kiểm tra cấu trúc và trình điều phối nhiều đích. Các lỗi hoặc build host thiếu điều kiện được trả về cho lệnh gọi.
- Thêm báo cáo đa nền tảng, hướng dẫn build và kết quả kiểm thử. Sản phẩm được ghi vào `dist/` sau khi bước build và kiểm tra tương ứng thành công.
