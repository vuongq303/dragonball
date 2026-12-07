# Kết quả build và kiểm thử đa nền tảng

| Hạng mục | Trạng thái | Bằng chứng |
| --- | --- | --- |
| JAR client dùng chung | PASS | 5.406 tệp, trong đó có 529 lớp. SHA-256 `1230a0b604ba0e0ef7436038b2a1b966e82b93ba8661fc1324e1e60f3582820f`. Kiểm tra CRC và xác thực manifest thành công. Thử revision không hợp lệ trả lỗi và giữ nguyên đầu ra đã có. |
| Linux x86-64 Release và Debug | PASS | Temurin JDK 21.0.11+10 biên dịch launcher và FreeJ2ME-Plus. `jpackage` tạo ELF và Java runtime đi kèm. Release báo 16 cảnh báo trình biên dịch từ nguồn upstream. [Log build](platform/evidence/linux-build.log) |
| Mở game trên Linux | PASS | `dist/Linux/DragonBallOnline/bin/DragonBallOnline` mở cửa sổ và tải `main.GameMidlet` qua Xvfb. Menu Ngọc Rồng và hướng dẫn đầu game hiển thị. [Ảnh menu](platform/evidence/linux-menu.png) |
| Tạo nhân vật, vào bản đồ và di chuyển | PASS | Dùng chuột chọn ô lưu trống, bàn phím nhập tên giả và mũi tên phải di chuyển avatar. [Ảnh vào bản đồ](platform/evidence/linux-world.png) · [Ảnh sau di chuyển](platform/evidence/linux-moved.png) |
| Khởi động lại và đọc RMS cục bộ | PASS | Thoát qua menu desktop, mở lại cùng hồ sơ và chọn Chơi tiếp cho đúng nhân vật. Bản đồ mở lại, hướng dẫn đầu game xuất hiện lại. Chưa xác nhận khôi phục mọi mốc hướng dẫn hoặc vị trí. [Ảnh menu mở lại](platform/evidence/linux-reopen-menu.png) · [Ảnh bản đồ mở lại](platform/evidence/linux-resumed-world.png) |
| Điều phối iOS và server | PASS | Trả mã 1 và in BLOCKED cho từng đích thiếu runtime hoặc dự án. |
| Chuyển đổi game thành Android DEX | PASS | J2ME Loader converter xử lý 529 lớp và giữ 4.877 tệp tài nguyên. Google D8 ghi DEX v035 có 3.186.884 byte, SHA-256 `fc952a6883c96b40be7570971bdc795ffb7d26cc2c32a51a5704c3c42a8bf988`. Bốn cảnh báo thiếu API Java ME trong ca chỉ biên dịch DEX game. [Log D8](platform/evidence/android-dex.log) |
| Android Debug APK và AAB | PASS | Gradle 9.6 chạy thành công 98 tác vụ, gồm compile Java, DEX, NDK và ký debug. Các gói có bốn ABI arm64-v8a, armeabi-v7a, x86 và x86_64. [Log build Android](platform/evidence/android-build.log) |
| Khởi chạy Android | NOT_TESTED | Máy đám mây không có thiết bị Android hoặc emulator Android tương thích đang chạy. Chưa đo điều khiển cảm ứng, giao diện, âm thanh, FPS hay RMS trên Android. |
| Android Release | NOT_TESTED | Pipeline hỗ trợ tệp cấu hình ký nằm ngoài repo. Bản build thực tế dùng chế độ Debug. |
| Windows, macOS | BLOCKED | Có builder app-image sử dụng chung launcher. Máy build hiện tại chạy Linux x86-64. Chưa tạo hoặc khởi chạy EXE hay APP ở hệ điều hành đích. |
| iOS | BLOCKED | Chưa có dự án Xcode, AOT hoặc interpreter Java ME tương thích, macOS và thiết lập ký. |
| Kết nối server, đăng nhập online, cross-play | BLOCKED | Checkout thiếu backend, schema và giao thức có thẩm quyền. Bản desktop được kiểm thử trong mạng cô lập. |

## Môi trường chạy Linux

Hai lần chạy thoát mã 0, không OOM. [Thông số container](platform/evidence/linux-isolation.txt) · [Log lần đầu](platform/evidence/linux-runtime.log) · [Log mở lại](platform/evidence/linux-reopen.log)

Container rootless dùng mạng `none`, người dùng 65532, bỏ toàn bộ capabilities, root filesystem chỉ đọc, app-image mount chỉ đọc và thư mục hồ sơ thử nghiệm riêng. Xvfb 1280 × 800 cung cấp màn hình thử cục bộ. Chương trình release dùng runtime kèm theo để mở MIDlet. Builder đã kiểm tra launcher từ vị trí đóng gói thông qua `--version` và `--check-offline`. Adapter từ chối HTTPS, TCP socket, UDP và giao thức DoJa thử qua bốn đường dẫn loopback.

Log hiển thị một số ảnh x1 thiếu gồm `bg/light.png`, `mainImage/myTexture2dat-trai-dat.png`, `glass0.png` và `glass1.png`. Game vẫn vẽ được menu sau các cảnh báo. Chưa xác minh chất lượng ở mọi bản đồ hoặc mức scale. Audio line không có trong container. Chất lượng âm thanh, GPU, FPS, độ ổn định dài hạn và điều khiển trên thiết bị mobile chưa được đo.

Archive Linux SHA-256 `ff089ce730ab61a0cf396f04d72029024c55a54092b85e4f0557a5b368d3e704`. Đã đọc danh mục archive, xác nhận launcher, JAR và Java runtime có trong gói.


## Kiểm tra APK và AAB

Đã kiểm tra cấu trúc archive và DEX của APK/AAB. Đối chiếu SHA-256 xác nhận nguyên byte cho 4.877 tệp ngoài class trong từng gói so với JAR game. Cả hai gói có 21 tệp DEX, gồm MIDlet và runtime Java ME. Package APK debug là `dev.dragonball.offline.debug`, phiên bản 2.0.0. Activity khởi chạy là `javax.microedition.shell.MicroActivity`. Merged manifest đặt `usesCleartextTraffic=false`. `aapt2` xác nhận APK chỉ khai báo permission nội bộ bảo vệ broadcast receiver và không yêu cầu quyền Internet, camera, microphone, danh bạ hay vị trí.

`apksigner` xác minh thành công APK bằng scheme v1 và v2. Công cụ có cảnh báo đối với một số tệp metadata dưới META-INF ở chữ ký v1. `jarsigner` xác minh AAB và báo chứng chỉ debug tự ký, không có timestamp. Các khóa debug dùng cho ca build thử. Đọc toàn bộ 6.086 mục nội dung của AAB qua JarFile có bật xác minh xác nhận chữ ký từng mục. Release cần khóa và quy trình ký riêng.

| Sản phẩm | Kích thước | SHA-256 |
| --- | ---: | --- |
| APK Debug | 177.808.473 byte | `53421f085d70cdc6c27198821d735f145be5aa344c404a90b9c44f98f7d92092` |
| AAB Debug | 174.353.860 byte | `7de2d47f7ebecaf4d2ab2621fdc85a53540020c662b936c2cadce9b27b40ddec` |

Đã khắc phục lỗi môi trường Gradle, vùng lưu thiết lập Android chỉ đọc, nhận diện SDK Platform 37.0 và thiếu Build Tools 36.0.0 khi build module thư viện. Dependency JitPack được thay bằng hai checkout mã nguồn đúng revision và dependency tương ứng trên Maven Central. Cảnh báo native/Java từ upstream vẫn còn trong log. Các ca gameplay, hiệu suất dài hạn và khả năng tương thích Android chưa được xác nhận từ kiểm tra gói.
