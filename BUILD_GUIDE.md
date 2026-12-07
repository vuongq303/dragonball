# Build đa nền tảng

Các bản đóng gói dùng chung bytecode MIDP 2.0 / CLDC 1.1 và tài nguyên đã commit. Bước staging lấy dữ liệu từ Git và kiểm tra CRC, manifest, lớp vào game và biểu tượng. Hai RAR mã hóa `info` và `info.txt` được loại khỏi bản đóng gói. Chúng vẫn nằm trong checkout.

## Linux, Windows và macOS

Cần Python 3.10+, Git, JDK 21 đầy đủ có `jpackage` và Java AWT, cùng checkout FreeJ2ME-Plus tại commit `e1059a9dcfb2af0c520ef26ddbcb9548f4fff4a6`. Dùng JDK đúng hệ điều hành và kiến trúc đích. Lấy nguồn FreeJ2ME-Plus rồi cung cấp đường dẫn qua `FREEJ2ME_PLUS_SOURCE`. Builder lấy đúng commit từ checkout này.

Linux:

```bash
export JAVA_HOME=/path/to/jdk-21
export FREEJ2ME_PLUS_SOURCE=/path/to/freej2me-plus
bash build_linux.sh Release
./dist/Linux/DragonBallOnline/bin/DragonBallOnline
```

Windows, trong CMD:

```bat
set "JAVA_HOME=C:\tools\jdk-21"
set "FREEJ2ME_PLUS_SOURCE=C:\src\freej2me-plus"
build_windows.bat Release
dist\Windows\DragonBallOnline\DragonBallOnline.exe
```

macOS:

```bash
export JAVA_HOME="$(/usr/libexec/java_home -v 21)"
export FREEJ2ME_PLUS_SOURCE=/path/to/freej2me-plus
bash build_macos.sh Release
open dist/macOS/DragonBallOnline.app
```

Dùng `Debug` để build ảnh debug ở thư mục `Debug` của nền tảng. Thư mục app-image chứa launcher, Java runtime và dữ liệu đi kèm. Phân phối cả thư mục Windows/Linux hoặc cả bundle macOS. EXE Windows là launcher của app-image. Bundle macOS tạo cục bộ cần quy trình ký và notarization phù hợp trước khi phát hành. Bản đóng gói không ghi khóa ký vào repo.

`python3 build_all.py --target desktop --mode release` tự chọn đích desktop theo hệ điều hành. Có thể lặp `--target` để thử nhiều đích. Trình điều phối trả mã lỗi nếu bất kỳ đích nào không build được, kể cả đích chưa hỗ trợ.

Bản desktop đặt RMS trong thư mục dữ liệu riêng của ứng dụng. Linux dùng `$XDG_DATA_HOME/DragonBallOnline` hoặc `~/.local/share/DragonBallOnline`. Windows dùng `%LOCALAPPDATA%\DragonBallOnline`. macOS dùng `~/Library/Application Support/DragonBallOnline`. Để kiểm tra launcher và cấu hình offline, truyền `--version` hoặc `--check-offline` cho file chạy.

## Android

Cần Python 3.10+, Git, JDK 21, Gradle 9.6, Android SDK Platform 37, Build Tools 36.0.0 và 37.0.0, Platform Tools và NDK r29 `29.0.14206865`. Chuẩn bị SDK và đồng ý giấy phép bằng SDK Manager. Dự án sử dụng J2ME Loader tag `1.9.1` tại `776f13e364380583338ce73af0bc984a7409f676`, bao gồm TinySoundFont đúng gitlink. ASM 9.11 tải từ Maven Central được script kiểm tra SHA-512. Hai dependency lấy từ bản nguồn tương ứng để tránh phụ thuộc JitPack.

| Thư mục bên ngoài repo | Nguồn và revision |
| --- | --- |
| `loader` | `nikita36078/J2ME-Loader`, tag `1.9.1`, checkout cả submodule |
| `vendor/pngj` | `nikita36078/pngj`, `93a07e88e6ea07bd6aee4ef34fa8c17630323ac8` |
| `vendor/filepicker` | `nikita36078/filepicker`, `dc26b8281e2e71019501db85f526daeca09dd80d` |

Chạy debug:

```bash
python3 platform/android/build.py --mode debug \
  --loader-source /path/to/loader --vendor-sources /path/to/vendor \
  --asm /path/to/asm-9.11.jar --sdk /path/to/android-sdk \
  --gradle /path/to/gradle/bin/gradle
```

Khi hoàn tất, đích debug là `dist/Android/Debug/DragonBallOnline.apk` và `DragonBallOnline.aab`. Dùng APK để cài thử trên thiết bị. AAB dành cho quy trình phân phối Android. Bản release dùng `--mode release --signing-properties /path/outside/repo/keystore.properties` và ghi vào `dist/Android/` sau khi kiểm tra. Tệp ký nằm ngoài repo, chứa `storeFile` tuyệt đối, `storePassword`, `keyAlias` và `keyPassword`. Cũng có thể dùng biến môi trường `J2ME_LOADER_SOURCE`, `ANDROID_VENDOR_SOURCES`, `ANDROID_ASM_JAR`, `ANDROID_HOME`, `ANDROID_GRADLE` và `ANDROID_SIGNING_PROPERTIES` cho `build_android.bat --mode debug` hoặc trình điều phối.

Để chỉ kiểm tra chuyển đổi game sang DEX, dùng `--prepare-only --output /path/to/client.dex` cùng `--loader-source`, `--asm` và `--sdk`. DEX này thiếu runtime Java ME và chỉ là đầu ra trung gian. Chỉ tải hoặc cài artifact sau khi bước tạo APK hoàn tất và kiểm tra manifest báo đạt.

## iOS và server

iOS cần runtime Java ME chạy trong tiến trình ứng dụng, lớp MIDP/LCDUI/RMS tương thích, dự án Xcode, macOS, thiết bị hoặc simulator và cấu hình ký IPA. Runtime desktop dựa trên AWT, còn frontend Libretro của emulator khởi chạy JVM bên ngoài. Các thành phần này chưa cung cấp lớp chạy iOS.

Server cần mã backend, cấu hình xác thực, đặc tả giao thức, schema và migration. Phiên offline hiện chạy trong client và lưu bằng RMS. Trình điều phối báo BLOCKED cho iOS và server và không sinh tệp sản phẩm cho hai đích này.

## Dùng bản Linux x86-64 đã build

Giải nén toàn bộ archive trên máy Linux x86-64 có môi trường đồ họa và thư viện X11/AWT tương thích. Launcher dùng runtime đi kèm.

```bash
tar -xzf dist/Linux/DragonBallOnline-linux-x86_64.tar.gz
./DragonBallOnline/bin/DragonBallOnline
```

Lần đầu chạy, chờ bộ đếm ở ba trang hướng dẫn rồi bấm Enter để tiếp tục. Dùng chuột hoặc phím để chọn Chơi mới, ô lưu và độ khó. Enter là nút chọn và Q là phím mềm trái trong cấu hình mặc định đã thử. RMS vẫn nằm trong thư mục ứng dụng khi thoát rồi chạy lại.

Gói chứa mã nguồn tương ứng và thông báo giấy phép của adapter FreeJ2ME-Plus trong thư mục `lib/app/desktop-source/`. Kiểm tra quyền phân phối tài nguyên game gốc trước khi phát hành công khai.
