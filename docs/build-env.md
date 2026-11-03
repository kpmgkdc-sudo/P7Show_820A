# 本机构建环境

Windows / Git Bash。无 Android Studio，纯命令行。

| 组件 | 版本 | 路径 |
|---|---|---|
| Temurin JDK | 17.0.20.1 | `C:\dev\jdk-17` |
| Android cmdline-tools | 16111833 | `C:\dev\android-sdk\cmdline-tools\latest` |
| platform-tools | 37.0.1 | `C:\dev\android-sdk\platform-tools` |
| platforms;android-36 | 36 (r02) | `C:\dev\android-sdk\platforms\android-36` |
| build-tools | 35.0.0 / 36.0.0 | `C:\dev\android-sdk\build-tools\` |
| Gradle | 8.9（wrapper 自动下载） | `~\.gradle\wrapper\dists` |

用户级环境变量：`JAVA_HOME` / `ANDROID_HOME` / `ANDROID_SDK_ROOT` / `Path`。

## 构建

```bat
gradlew.bat assembleDebug
```

产物：`app/build/outputs/apk/debug/app-debug.apk`

## 注意：本机网络会中途断流大文件下载

裸 `curl` 会在传输途中被重置（`curl: (56) Recv failure: Connection was reset`）。
一律使用断点续传脚本 `/c/dev/_setup/dl.sh`（内部是 `curl -C -` + 重试循环）：

```bash
bash /c/dev/_setup/dl.sh "<url>" "<目标文件>"
```

## 注意：新版 cmdline-tools 的 sdkmanager 不可用

cmdline-tools 16111833 已弃用 `sdkmanager`，改走新的 `android` CLI，而该 CLI 在本机断流环境下会
`gzip decompression failed: Peer disconnected`。因此 SDK 组件是**直接下载 zip 手动安装**的：

| 包 | 下载文件 | 安装位置 |
|---|---|---|
| platforms;android-36 | `platform-36_r02.zip` | `platforms/android-36/` |
| build-tools;36.0.0 | `build-tools_r36_windows.zip` | `build-tools/36.0.0/`（顶层目录 `android-<代号>` 需重命名） |
| build-tools;35.0.0 | `build-tools_r35_windows.zip` | `build-tools/35.0.0/` |
| platform-tools | `platform-tools_r37.0.1-win.zip` | `platform-tools/` |

各 zip 的准确下载地址需从对应平台的仓库 XML 取得（Windows 用 `repository2-1.xml`）。
注意 build-tools / platform-tools 的文件名带平台后缀且**平台间不同**（`_windows` / `-win`），
直接从 Linux 的 XML 抄会 404。

## 校验脚本

```bash
python tools/verify_disabled.py [--apk app/build/outputs/apk/debug/app-debug.apk]
```

断言「3D 悬浮歌词已停用、歌词获取链路保留」的源码与 APK 产物状态。

## 注意：本机 adb server 无法 bind 监听端口

`adb devices` / `adb start-server` / `adb connect` 全部挂起。诊断结论：

- adb server 进程能起来（trace 显示 `Using server socket: tcp:5037`、`port 5037 type tcp => fd 2048`），
  但**从不真正 bind/listen**；客户端的 SYN 一直是 `SYN_SENT`（`netstat -ano | grep 5037` 可见）。
- 换端口（`-P 5038`）同样失败；关闭 Claude Code 沙箱（`dangerouslyDisableSandbox`）同样失败 → 不是沙箱问题。
- 端口未被系统保留（`netsh interface ipv4 show excludedportrange protocol=tcp` 只排除了 21345）。
- 平台自带的 adb（platform-tools 37.0.1）与 MuMu 自带的 adb（`D:\Program Files\MuMuPlayer\nx_main\adb.exe`）表现一致。

### 绕过办法：直连 ADB 协议

模拟器的 adbd 本身是好的，**直接按 ADB 线路协议连它**即可，不经过 adb server。
实现见 `C:\dev\_setup\adbd.py`（与本仓库 `AdbClient.java` 同一套帧格式，24 字节头：
command/arg0/arg1/data_length/crc32/magic）。

MuMu 模拟器的 adb 端口：`127.0.0.1:16384`（也可用 5555 / 7555）。

```bash
export MSYS_NO_PATHCONV=1   # 设备路径 /data/... 不能被 Git Bash 转成 Windows 路径
python C:/dev/_setup/adbd.py 127.0.0.1 16384 shell "getprop ro.build.version.sdk"
python C:/dev/_setup/adbd.py 127.0.0.1 16384 push <本地文件> /data/local/tmp/x.apk
```

踩过的坑：

- **`shell:` 是一次性服务** —— 一条命令一条连接，跑完设备就 CLSE。在同一连接上跑第二条命令会拿到上一条的输出。
- **不要用双引号** —— adbd 会拒绝含 `"` 的 service 字符串（CLSE）；单引号和 `;`、`|` 可以。
- **`arg0` 才是对端的 local id** —— ADB 协议里 arg0=发送方 local id、arg1=接收方 local id。写反了设备会静默丢弃数据。
- **传文件走 `shell:cat > <path>` + 通道 stdin**，避开 `sync:` 协议：OPEN 后用 WRTE 帧灌数据，
  最后发 CLSE 表示 EOF。`sync:` 的请求字段顺序本机未试通。
- **Git Bash 路径转换**：`/data/local/tmp/x` 会被转成 `C:/Program Files/Git/data/local/tmp/x`。
  用 `MSYS_NO_PATHCONV=1`（此时本地路径必须写成 `C:/...` 形式）或 `MSYS2_ARG_CONV_EXCL='/data/*'`。
