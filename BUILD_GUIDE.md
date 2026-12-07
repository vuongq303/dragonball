# Build đa nền tảng

Các bản đóng gói dùng chung bytecode MIDP 2.0 / CLDC 1.1 và tài nguyên đã commit. Bước staging lấy dữ liệu từ Git và kiểm tra CRC, manifest, lớp vào game và biểu tượng. Hai RAR mã hóa `info` và `info.txt` được loại khỏi bản đóng gói. Chúng vẫn nằm trong checkout.

## Linux, Windows và macOS

Cần Python 3.10+, Git và một JDK đầy đủ trên hệ điều hành đích. **Mức hỗ trợ tối thiểu của Desktop là Java 17.** FreeJ2ME-Plus và launcher được biên dịch bằng `javac --release 17`. Bản build thử compiler, chạy một phép kiểm tra AWT và kiểm tra runtime thực tế. Các phiên bản mới hơn được chấp nhận nếu vượt qua các bước này.

Chạy lệnh phù hợp từ thư mục repo.

| Hệ điều hành | Lệnh | Launcher native mặc định |
| --- | --- | --- |
| Windows | `build_windows.bat Release` | `dist\Windows\DragonBallOnline\DragonBallOnline.exe` |
| Linux | `bash build_linux.sh Release` | `dist/Linux/DragonBallOnline/bin/DragonBallOnline` |
| macOS | `bash build_macos.sh Release` | `dist/macOS/DragonBallOnline.app` |

Desktop dò lần lượt `JAVA_HOME`, `PATH`, Windows Registry hoặc `java_home` trên macOS, rồi các thư mục cài đặt phổ biến. Các trình cài Oracle, Eclipse Temurin, Microsoft OpenJDK, Amazon Corretto, Azul Zulu và OpenJDK được dò qua các vị trí tương ứng. Nếu một bản chỉ có runtime hoặc không biên dịch được target Java 17, build sẽ kiểm tra bản tiếp theo. Không cần thay đổi cài đặt Java của hệ thống.

Có thể chỉ định phiên bản Java hoặc đường dẫn đến JDK đã cài.

```bat
build_windows.bat Release --java-version 25
build_windows.bat Release --jdk-home "C:\Program Files\Eclipse Adoptium\jdk-17"
```

Lần đầu cần truy cập GitHub để lấy đúng commit FreeJ2ME-Plus `e1059a9dcfb2af0c520ef26ddbcb9548f4fff4a6`. Build lưu nguồn dưới `dist/.desktop-dependencies/` để các lần sau dùng lại. Khi đã có checkout upstream hoặc cần build offline, truyền `--emulator-source /path/to/freej2me-plus` hoặc đặt `FREEJ2ME_PLUS_SOURCE`.

- Mặc định, builder ưu tiên `jpackage` có thể chạy và đóng gói launcher native. Nếu JDK hợp lệ thiếu công cụ này, builder tạo thư mục `DragonBallOnline-portable` gồm JAR, dữ liệu game, Java runtime và script khởi động. Dùng `DragonBallOnline.bat` trên Windows hoặc `DragonBallOnline.sh` trên Linux/macOS. Có thể chọn bằng `--package native` hoặc `--package portable`.
- Cả hai kiểu gói đều có runtime đi kèm. Phân phối nguyên thư mục Windows/Linux hoặc nguyên bundle macOS. Bundle macOS cần ký và notarization phù hợp trước khi phát hành công khai.
- Mode `Debug` ghi vào thư mục `Debug` của nền tảng. `--output-dir` đổi thư mục đích của một lần build.
- `python3 build_all.py --target desktop --mode release` chọn hệ điều hành hiện tại. Có thể truyền các tùy chọn Desktop `--jdk-home`, `--java-version` và `--package` cho trình điều phối.

Ma trận Linux đã build đạt với Temurin 17, 21, 22, 23, 24, 25 và 26. Xem phiên bản đầy đủ, các ca chạy gameplay và phạm vi chưa kiểm thử trong [TEST_REPORT.md](TEST_REPORT.md).

Bản desktop đặt RMS trong thư mục dữ liệu riêng của ứng dụng. Linux dùng `$XDG_DATA_HOME/DragonBallOnline` hoặc `~/.local/share/DragonBallOnline`. Windows dùng `%LOCALAPPDATA%\DragonBallOnline`. macOS dùng `~/Library/Application Support/DragonBallOnline`. Để kiểm tra launcher và cấu hình offline, truyền `--version` hoặc `--check-offline` cho file chạy.

## Android

Cần Python 3.10+, Git, JDK tương thích Gradle 9.6/AGP 9.4.1 và compiler hỗ trợ target Java 21 của J2ME Loader, Gradle 9.6, Android SDK Platform 37, Build Tools 36.0.0 và 37.0.0, Platform Tools và NDK r29 `29.0.14206865`. Chuẩn bị SDK và đồng ý giấy phép bằng SDK Manager. Dự án sử dụng J2ME Loader tag `1.9.1` tại `776f13e364380583338ce73af0bc984a7409f676`, bao gồm TinySoundFont đúng gitlink. ASM 9.11 tải từ Maven Central được script kiểm tra SHA-512. Hai dependency lấy từ bản nguồn tương ứng để tránh phụ thuộc JitPack.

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
