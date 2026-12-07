# Thay đổi build đa nền tảng

- Thêm bước staging dùng chung từ commit Git, kiểm tra archive và in SHA-256. Gói thử không chứa hai archive RAR mã hóa. Các tệp game gốc vẫn nằm trong checkout.
- Thêm launcher desktop, build FreeJ2ME-Plus từ nguồn upstream ghim commit và tạo app-image native cho Linux, Windows hoặc macOS theo máy build. Launcher dùng vùng dữ liệu ứng dụng và adapter Java ME giới hạn kết nối của bản offline.
- Thêm pipeline chuyển đổi ứng dụng Android, bản APK/AAB Debug đã kiểm tra cấu trúc và trình điều phối nhiều đích. Các lỗi hoặc build host thiếu điều kiện được trả về cho lệnh gọi.
- Thêm báo cáo đa nền tảng, hướng dẫn build và kết quả kiểm thử. Sản phẩm được ghi vào `dist/` sau khi bước build và kiểm tra tương ứng thành công.

## Tự động chọn JDK cho Desktop

- Dò JDK đã cài qua `JAVA_HOME`, `PATH`, Windows Registry, `java_home` và các thư mục cài đặt thường dùng. Hỗ trợ chỉ định đường dẫn hoặc phiên bản Java.
- Biên dịch FreeJ2ME-Plus và launcher với target Java 17. Xác minh compiler, AWT, giải mã ISO-8859-1 và công cụ đóng gói bằng phép thử thực tế.
- Đóng gói native khi có `jpackage` và tạo bản JAR kèm script cùng runtime khi thiếu công cụ đó. Lấy nguồn trình giả lập theo commit cố định và dùng lại bộ nhớ đệm.
- Làm rõ Java 21 là target của dự án Android upstream. Tác vụ chuyển đổi riêng sang DEX được kiểm tra trên cả các JDK khác.
