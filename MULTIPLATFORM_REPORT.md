# Báo cáo triển khai đa nền tảng

## Kiến trúc đã chọn

Checkout tại `bf345d77d7879d05abd359cb697c3a139c3c1d1e` cung cấp 529 lớp Java ME đã biên dịch, manifest MIDlet và tài nguyên. Hai commit cục bộ không có mã Java game, dự án server, launcher nguồn hay schema database. Phần dùng chung là JAR MIDP 2.0 / CLDC 1.1. Từng nền tảng dùng lớp thực thi Java ME tương thích để giữ logic và tài nguyên trong cùng đầu vào.

- **Desktop.** Launcher Java khởi động MIDlet đã đóng gói và đặt cấu hình, log cùng RMS vào thư mục ứng dụng của hệ điều hành. FreeJ2ME-Plus cung cấp LCDUI, đồ họa Java AWT và xử lý bàn phím/chuột. `jpackage` tạo launcher native và runtime Java cho đúng máy build.
- **Android.** Luồng chuyển đổi nhắm vào bản MIDlet native Android của J2ME Loader. Cùng bytecode CLDC được chuyển đổi để D8 tạo DEX, trong khi tài nguyên giữ nguyên. Đã ghép runtime J2ME Loader và thư viện native vào APK/AAB Debug. Manifest đặt hướng ngang và không yêu cầu quyền Internet. Chưa chạy trên thiết bị Android.
- **iOS.** Chưa có runtime Java ME chạy trong tiến trình iOS hoặc mã game để chuyển sang runtime khác. FreeJ2ME-Plus phụ thuộc Java AWT. Frontend Libretro từ upstream dùng tiến trình JVM bên ngoài. Xcode, simulator, thiết bị và ký IPA cũng chưa có trên máy Linux này.
- **Phiên và dữ liệu.** Client hiện xử lý phiên mặc định trong tiến trình và dùng RMS cục bộ. Mã LAN TCP/UDP nằm riêng và không cung cấp backend có thẩm quyền hoặc đăng nhập dùng chung. Thay đổi vùng lưu của launcher không chuyển RMS thành dữ liệu máy chủ.

## Phạm vi gameplay, giao diện và an toàn

Phần hiển thị đã xác định trong checkout là game 2D dùng Java ME Canvas, sprite, atlas và tile. Các lớp gói giữ bộ bản đồ, ảnh, animation và âm thanh đã commit. Giao diện Canvas gốc nhận phím và một con trỏ. Các tính năng mobile như joystick tùy chỉnh, đa điểm, chụm zoom, vùng an toàn và chuyển bố cục theo thiết bị vẫn cần triển khai và xác minh trên runtime mobile. Không có bằng chứng engine hiện tại có pipeline 3D, shader hay LOD. Các mức đồ họa mới, tối ưu GPU và các giới hạn 90/120 FPS chưa được xác nhận.

Gói offline chủ động giới hạn luồng mạng. Điểm tích hợp desktop giữ tệp thông qua API FileConnection trong vùng dữ liệu ứng dụng. Bước staging xác minh archive ZIP và loại hai RAR mã hóa chưa xác minh khỏi gói, giữ nguyên checkout. Các chứng cứ runtime chỉ áp dụng trong phạm vi cô lập đã thử. Các điểm yếu lưu mật khẩu RMS, liên kết thanh toán HTTP và cơ chế LAN của game gốc vẫn cần đánh giá riêng nếu hỗ trợ bản online.

Cross-play, cấu hình máy chủ có thẩm quyền, xác thực, đồng bộ nhân vật và vật phẩm, reconnect và xử lý đăng nhập đồng thời vẫn BLOCKED. Cần mã backend đúng phiên bản, giao thức tương thích, schema/migration và tài khoản thử. Không tạo server giả để báo đã tương thích.

Linux x86-64 Release và Debug đã build. Bản Release đã mở game, tạo nhân vật, di chuyển và mở lại từ RMS. Windows/macOS có builder dùng chung nhưng cần máy đích để build và xác minh.

Chi tiết sản phẩm và kiểm thử nằm trong [TEST_REPORT.md](TEST_REPORT.md). Lệnh build từng đích nằm trong [BUILD_GUIDE.md](BUILD_GUIDE.md).
