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

Archive Linux trước thay đổi bộ dò JDK có SHA-256 `ff089ce730ab61a0cf396f04d72029024c55a54092b85e4f0557a5b368d3e704`. Đã đọc danh mục archive, xác nhận launcher, JAR và Java runtime có trong gói.


## Kiểm tra APK và AAB

Đã kiểm tra cấu trúc archive và DEX của APK/AAB. Đối chiếu SHA-256 xác nhận nguyên byte cho 4.877 tệp ngoài class trong từng gói so với JAR game. Cả hai gói có 21 tệp DEX, gồm MIDlet và runtime Java ME. Package APK debug là `dev.dragonball.offline.debug`, phiên bản 2.0.0. Activity khởi chạy là `javax.microedition.shell.MicroActivity`. Merged manifest đặt `usesCleartextTraffic=false`. `aapt2` xác nhận APK chỉ khai báo permission nội bộ bảo vệ broadcast receiver và không yêu cầu quyền Internet, camera, microphone, danh bạ hay vị trí.

`apksigner` xác minh thành công APK bằng scheme v1 và v2. Công cụ có cảnh báo đối với một số tệp metadata dưới META-INF ở chữ ký v1. `jarsigner` xác minh AAB và báo chứng chỉ debug tự ký, không có timestamp. Các khóa debug dùng cho ca build thử. Đọc toàn bộ 6.086 mục nội dung của AAB qua JarFile có bật xác minh xác nhận chữ ký từng mục. Release cần khóa và quy trình ký riêng.

| Sản phẩm | Kích thước | SHA-256 |
| --- | ---: | --- |
| APK Debug | 177.808.473 byte | `53421f085d70cdc6c27198821d735f145be5aa344c404a90b9c44f98f7d92092` |
| AAB Debug | 174.353.860 byte | `7de2d47f7ebecaf4d2ab2621fdc85a53540020c662b936c2cadce9b27b40ddec` |

Đã khắc phục lỗi môi trường Gradle, vùng lưu thiết lập Android chỉ đọc, nhận diện SDK Platform 37.0 và thiếu Build Tools 36.0.0 khi build module thư viện. Dependency JitPack được thay bằng hai checkout mã nguồn đúng revision và dependency tương ứng trên Maven Central. Cảnh báo native/Java từ upstream vẫn còn trong log. Các ca gameplay, hiệu suất dài hạn và khả năng tương thích Android chưa được xác nhận từ kiểm tra gói.


## Kiểm thử bộ dò JDK Desktop

Toàn bộ 1.198 nguồn Java đã biên dịch với `--release 17`. Mỗi gói có 1.452 lớp Desktop ở classfile major 61. Kiểm tra riêng mức ngôn ngữ của mã nguồn xác nhận `--release 11` có thể biên dịch, còn `--release 10` thất bại tại các API như `String.repeat` và `Path.of`. Mức tối thiểu mà pipeline Desktop hỗ trợ là Java 17. Bộ dò chấp nhận JDK mới hơn khi compiler, runtime và công cụ cần dùng vượt qua phép thử.

| Temurin JDK trên Linux x86-64 | Build native + launcher + kiểm tra offline |
| --- | --- |
| 17.0.21.1+2 | PASS. [Log](platform/evidence/jdk-matrix/linux-jdk17.log) |
| 21.0.11+10 | PASS. [Log](platform/evidence/jdk-matrix/linux-jdk21.log) |
| 22.0.2+9 | PASS. [Log](platform/evidence/jdk-matrix/linux-jdk22.log) |
| 23.0.2+7 | PASS. [Log](platform/evidence/jdk-matrix/linux-jdk23.log) |
| 24.0.2+12 | PASS. [Log](platform/evidence/jdk-matrix/linux-jdk24.log) |
| 25.0.5.1+2 | PASS. [Log](platform/evidence/jdk-matrix/linux-jdk25.log) |
| 26.0.2.1+1 | PASS. [Log](platform/evidence/jdk-matrix/default-26-final.log) |

- **Tự chọn JDK.** Build 17 không có `JAVA_HOME`, chọn Java từ `PATH` và tự tải commit FreeJ2ME-Plus cố định. Build 26 tái sử dụng cache. OpenJDK Debian 21.0.13 mặc định thất bại phép thử compiler do bộ cài hiện tại thiếu hỗ trợ `--release 17`. Script đã thử bản Temurin 21 đầy đủ tiếp theo. `--java-version 25` chọn đúng JDK 25 dù `JAVA_HOME` trỏ đến 21. Sáu kiểm thử hồi quy Python đạt. [Log lựa chọn 25](platform/evidence/jdk-matrix/linux-jdk25-selector.log)
- **Thiếu công cụ đóng gói.** Đã build JAR với script và runtime đi kèm từ bản JDK 17 thử nghiệm thiếu `jpackage`. Mở hồ sơ RMS và vào bản đồ bằng script trong container. Một ca riêng thiếu cả `jar`, `jlink` và `jpackage` đi tới kiểm tra launcher thành công với ZIP JAR và runtime đầy đủ được sao chép. Đã sửa script POSIX để có thể tìm runtime bằng cú pháp shell khi môi trường tối giản thiếu `dirname`. [Log portable](platform/evidence/jdk-matrix/portable-final.log) · [Ảnh game](platform/evidence/jdk-matrix/linux-portable-world.png) · [Log bản thiếu ba công cụ](platform/evidence/jdk-matrix/compiler-only.log)
- **Gameplay, đồ họa và RMS.** JDK 17 mở game từ hồ sơ trống, tạo nhân vật, vào bản đồ, di chuyển và đọc lại cùng ô lưu sau khi mở lại. JDK 26 đọc được hồ sơ thử từ bản trước rồi vào bản đồ và phản hồi phím di chuyển. JDK 25 hiển thị cảnh game, phản hồi di chuyển/nhảy và ghi 89.344 byte PCM khác 0 qua thiết bị âm thanh ảo trong lúc chơi. Đây là kiểm tra tín hiệu âm thanh và hành vi trong Xvfb/Docker ngắt mạng, UID không đặc quyền. [JDK 17 mở lại RMS](platform/evidence/jdk-matrix/jdk17-native-restored-menu.png) · [JDK 26 di chuyển](platform/evidence/jdk-matrix/linux-jdk26-world.png) · [JDK 25 âm thanh](platform/evidence/jdk-matrix/linux-jdk25-audio.txt) · [Thông số container](platform/evidence/jdk-matrix/gui-isolation.txt)
- **Khởi động trên các JDK còn lại trong ma trận.** JDK 21, 22, 23 và 24 đều mở MIDlet và vẽ menu trong Xvfb. [JDK 21](platform/evidence/jdk-matrix/linux-jdk21-menu.png) · [JDK 22](platform/evidence/jdk-matrix/linux-jdk22-menu.png) · [JDK 23](platform/evidence/jdk-matrix/linux-jdk23-menu.png) · [JDK 24](platform/evidence/jdk-matrix/linux-jdk24-menu.png)
- **Bảo toàn game.** Đối chiếu SHA-256 theo từng tệp xác nhận 5.406 mục của JAR game trùng với bản đóng gói trước ở cả bảy phiên bản Java và hai ca portable. Bốn phép thử chặn mạng của launcher vẫn đạt trên từng gói. Khác biệt checksum toàn archive của JAR game đến từ chú thích commit của Git.
- **Android.** Bước chuẩn bị DEX đã chạy trên Temurin 17, 21 và 26, cho kết quả trùng byte. Build APK/AAB đầy đủ vẫn theo target Java 21 của J2ME Loader và cần JDK tương thích Gradle/AGP. Bản APK/AAB đã xác thực trước đây dùng JDK 21. Đợt này không chạy lại build Android đầy đủ.

Windows Registry và macOS `java_home` đã có bộ dò nhưng chưa chạy thử trên máy Windows/macOS. Chưa xác minh các bản JDK ngoài ma trận trên, kể cả JDK 27 trở lên. Chưa đo FPS, tải GPU hoặc độ ổn định dài hạn.

| Archive Linux hiện tại | SHA-256 |
| --- | --- |
| Native với Temurin 26 | `7287c9194afd1a08a848c463b3b8a9d67f858a24572d6b1871f289846aa98c5a` |
| Portable với Temurin 17 | `cb70d663c455fcf7f8783366bec01f426131f2e52b5fefc1545530e7bffea130` |
