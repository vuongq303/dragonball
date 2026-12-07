# Bản Android offline

Đường build này dùng flavor MIDlet của J2ME Loader 1.9.1. Converter chuyển bytecode CLDC sang dạng D8 hiểu được. Logic game và tài nguyên đọc từ Git. Launcher dùng Activity Android và bộ hiển thị LCDUI của trình giả lập.

## Chuẩn bị

- Git, Python 3.10+, Gradle 9.6.0, Android SDK Platform 37.0, Build Tools 36.0.0 và 37.0.0, Platform Tools, NDK 29.0.14206865. Build APK/AAB cần JDK chạy được Gradle 9.6.0 và Android Gradle Plugin 9.4.1, với compiler hỗ trợ Java 21 theo cấu hình của J2ME Loader. Đã kiểm thử build APK/AAB bằng JDK 21.
- Checkout [J2ME Loader](https://github.com/nikita36078/J2ME-Loader) tại `776f13e364380583338ce73af0bc984a7409f676` và khởi tạo submodule TinySoundFont của commit này.
- Hai checkout trong một thư mục vendor. [PNGJ](https://github.com/nikita36078/pngj) ở thư mục `pngj` tại `93a07e88e6ea07bd6aee4ef34fa8c17630323ac8` và [FilePicker](https://github.com/nikita36078/filepicker) ở thư mục `filepicker` tại `dc26b8281e2e71019501db85f526daeca09dd80d`. Bộ build đóng gói mã nguồn theo commit, thay cho tải thư viện qua JitPack.
- Tải `asm-9.11.jar` từ Maven Central. Bộ build đối chiếu SHA-512 đã ghim trong mã.

## Build

Từ checkout gốc, chỉ định các thư mục đầu vào trên máy:

```sh
python3 platform/android/build.py --mode debug \
  --loader-source /path/to/J2ME-Loader \
  --vendor-sources /path/to/vendor \
  --asm /path/to/asm-9.11.jar \
  --sdk /path/to/Android/Sdk \
  --gradle /path/to/gradle-9.6.0/bin/gradle
```

Trên Windows, dùng `build_android.bat` với cùng đối số. Các biến môi trường tương ứng là `J2ME_LOADER_SOURCE`, `ANDROID_VENDOR_SOURCES`, `ANDROID_ASM_JAR`, `ANDROID_HOME` và `ANDROID_GRADLE`. Đặt `ANDROID_USER_HOME` ở thư mục ghi được ngoài kho Git nếu muốn giữ khóa debug giữa các lần build.

Khi thành công, bản debug ghi APK và AAB vào `dist/Android/Debug/`. Bản release ghi vào `dist/Android/`. Dùng `--mode release --signing-properties /path/to/keystore.properties` hoặc biến `ANDROID_SIGNING_PROPERTIES` để chỉ đường dẫn cấu hình ký bên ngoài repository. Dùng đường dẫn tuyệt đối cho `storeFile`. Tuyệt đối không commit khóa hoặc mật khẩu ký.

Có thể chỉ kiểm tra chuyển đổi client bằng `--prepare-only --output /path/to/client.dex`, bỏ `--vendor-sources` và `--gradle`. Các lần kiểm thử với JDK 17, 21 và 26 tạo cùng bytecode DEX. Tệp này thiếu runtime Java ME và không cài được như APK.

## Phạm vi

Bản này tách lưu trữ vào thư mục riêng của ứng dụng Android, giới hạn giao tiếp J2ME vào FileConnection nội bộ và gỡ SDK crash reporting của upstream. Kiểm tra quyền trên manifest sau merge và trên APK là điều kiện phát hành đầu ra. Mọi đánh giá cài đặt, điều khiển cảm ứng, tái tạo giao diện, đồ họa và hiệu suất cần thực hiện trên thiết bị hoặc emulator Android cách ly.
