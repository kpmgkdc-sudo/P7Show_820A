---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 82be59fe8c0c454d99e3059d89db290a_4e042038c52d11f19063525400393706
    ReservedCode1: r9Ve0XGckj3lTKTM/NQHNrfF3H8JssnyRROOwqHGLcD/PF0Qh+7lwo/zsGEpORJpbzgkLS6TiGrvXGsGGA/hcb4RlTO8UGR1V+5wb1NMWmhoEAXshhI20DOCZ1pptTU9zQf2DV1U5C+skdUwCXespmU24xrERKOIL4/WHuhEW7nih+vs8PQln8zPH+c=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 82be59fe8c0c454d99e3059d89db290a_4e042038c52d11f19063525400393706
    ReservedCode2: r9Ve0XGckj3lTKTM/NQHNrfF3H8JssnyRROOwqHGLcD/PF0Qh+7lwo/zsGEpORJpbzgkLS6TiGrvXGsGGA/hcb4RlTO8UGR1V+5wb1NMWmhoEAXshhI20DOCZ1pptTU9zQf2DV1U5C+skdUwCXespmU24xrERKOIL4/WHuhEW7nih+vs8PQln8zPH+c=
---

# P7Show 820A

**P7Show 820A** 是基于开源项目 [Hades-Heyds/P7Show](https://github.com/Hades-Heyds/P7Show) 二次开发的版本，针对 **小鹏 P7 820A 芯片**车型的算力与车机显示环境做了专门的适配与优化。

上游原版是面向 8295P 换芯 P7 的初版应用（原版 README 明确写着「推荐 8295P 运行；820A 芯片功能可正常运作，但受限于性能存在明显的卡顿」）。本仓库把目标机型换成了 820A，围绕**降负载**和**车机版式**两条线做了系统性改造，同时补齐了车辆状态联动。

| 项目 | 地址 | 说明 |
| --- | --- | --- |
| 上游原项目 | https://github.com/Hades-Heyds/P7Show | 原作者 Hades-Heyds 的 P7Show，本仓库的代码基线 |
| 本仓库 | https://github.com/anyb0714/P7Show_820A | 基于上游源码的 820A 优化版本 |

## 相对上游的改动

### 一、820A 性能优化（降负载）
- **停用 3D 悬浮桌面歌词**：`ENABLE_LYRIC_SPRITE_3D = false`，原生侧同步停用 `PUSH_LYRIC_TEXT`；歌词获取链路代码完整保留
- **停用底部音频频谱条**：`SPECTRUM_ENABLED = false`，麦克风采集 / FFT / `RECORD_AUDIO` 权限申请一并停用；相关代码完整保留
- **移除车底镜像倒影**：原实现 177 draw call + 45.9 万三角面，已彻底删除，只保留阴影贴片（着色器算圆角矩形阴影，1 quad / 2 三角面 / 零纹理）；「车底效果」切换项一并移除

### 二、车机 WebView 版式适配
820A 车机的 WebView 是 Chrome 70~77，视口 **1600×1200 CSS px / DPR 0.9**（物理 1440×1080，嵌在 2400×1200 整屏中），存在两个原版没处理的渲染问题：
- **不支持 flex `gap`**（Chrome 84+ 才有）→ 原版抽屉按钮、参数页竖向间距在车机上全部消失、挤成一团。现全站改用「相邻兄弟 margin」实现间距（静态 CSS `> * + *`，动态由 JS 写 margin）
- **定高列 flex 容器会压扁子项**（`flex-shrink: 1`）→ 按钮框变矮而换行后的文字仍占两行，文字溢出压到下一行。现统一 `flex-shrink: 0`

### 三、车辆状态联动（上游没有的部分）
通过车机 ADB 读取车辆属性（`dumpsys car_service`）实现：
- **车门状态联动**：四车门 + 前备箱 + 后尾箱开关状态与实车同步
- **充电状态联动**：进入充电场景并显示充电数据（功率 / 电压 / 电流 / 累计）
- **档位联动**：左上角 P / D / N / R 指示灯，D 档切系统地图 / P 档返回 3D 桌面（对齐 `P7_ViewAssist` 的判定：1=D 2=N 3=R 4=P）

### 四、显示与交互打磨
- **2D 歌词面板**（右下角，宽度 2/3 屏）：歌名 + 歌手一行，歌词 3 行窗口（上一句 / 当前句加粗 / 下一句）全部右对齐
- **参数页可读性**：字号放大、分组间距加大、WebView 文字缩放固定 100%，新增「显示环境」诊断分组
- **相机机位整体拉远**：全局系数 `CAM_DIST_SCALE`（当前 1.2），一处调整即可整体缩放
- **车灯开关真正生效**：按车灯材质的自发光强度（emissive）控制亮/灭
- **夜间场景模型补光**：night 场景给模型单独补方向光，避免车身近乎全黑

## 功能

- 3D 车模展示与交互：拖拽手动旋转 / 双指捏合 / 默认视角自定义
- HDRI 场景切换：daylight / twilight / night 三套场景 + 可随时间自动变换
- 自定义车漆配色：5 套原厂预设 + 自定义调色
- P7 天玑系统分屏模式适配：三分屏 / 七分屏 / 全屏适配
- 车机音乐信息同步：读取车机自带音乐软件的歌名 / 歌手 / 播放状态，2D 歌词面板展示
- 巡航红绿灯提醒：liblight.so + 扫码激活
- UI 信息展示：续航、时间、档位等
- 车门 / 充电 / 档位状态联动（见上）
- **启动自动连接 ADB**：启动后自动连一次车机 adbd（默认 `127.0.0.1:5555`），地址 localStorage 持久化；连不上时有界重试，不打断车机配对弹窗，失败也不影响页面

## 技术栈

- 包名：`com.show.p7`，应用名：`P7 SHOW`
- compileSdk 36 / minSdk 24 / targetSdk 36
- Gradle 8.9 + AGP 8.7.3（兼容 JDK 17-21 运行）
- three.js r128（本地化，无外部 CDN 依赖）
- 模型：`assets/myp7mod.glb`（glTF 2.0，74 网格 / 58 材质）

## 构建

```bat
gradlew.bat assembleDebug
```

产物：`app/build/outputs/apk/debug/P7Show_<版本号>_820a.apk`
（例如 `P7Show_2.0.3_820a.apk`；release 同名，位于 `outputs/apk/release/`）

版本号与产物名同源：`app/build.gradle` 顶部的 `appVersionName` / `appVersionCode` 同时写入 `defaultConfig` 与产物文件名，改一处即可。

也可直接用 Android Studio 打开本目录构建。

## 目录结构

```
P7Show_820A/
├─ settings.gradle / build.gradle / gradle.properties
├─ gradlew / gradlew.bat / gradle/wrapper/
├─ tools/
│  └─ verify_disabled.py        # 离线校验脚本（停用项 / 版式 / 档位读取等 110 项）
├─ docs/                         # 构建环境说明、设计稿与实施计划
└─ app/
   ├─ build.gradle / proguard-rules.pro
   └─ src/main/
      ├─ AndroidManifest.xml
      ├─ java/com/show/p7/
      │  ├─ MainActivity.java        # WebView 宿主、歌词 IPC、车灯 SDK 桥接
      │  ├─ AdbClient.java           # 车机 ADB 连接与车辆属性轮询解析
      │  └─ LightSdkController.java   # 巡航红绿灯 SDK 封装
      ├─ java/com/xlsyn/light/        # 红绿灯 SDK 原始 Java 绑定
      ├─ jniLibs/*/liblight.so        # 红绿灯 SDK 原生库
      ├─ assets/
      │  ├─ index.html                # 前端全部逻辑与样式（WebView 主页）
      │  ├─ three.min.js / GLTFLoader.js / OrbitControls.js / RGBELoader.js
      │  ├─ myp7mod.glb
      │  └─ background/*.hdr
      └─ res/ (layout / values / drawable / mipmap / raw)
```

## 离线校验

改动前端或原生代码后，可跑一次离线检查（无需连接车机 / 模拟器）：

```bat
python tools/verify_disabled.py
```

覆盖停用项、2D 歌词面板、相机距离、flex-shrink、车机版式、档位读取等 110 项断言。

## 致谢与许可

- 本项目**完全基于上游开源项目 [Hades-Heyds/P7Show](https://github.com/Hades-Heyds/P7Show) 开发**，原作者为 **Hades-Heyds**。本仓库仅在其源码基础上做 820A 车型的适配与优化，保留原作者全部署名，成果归原作者与本仓库作者共同所有
- 上游仓库未附带 LICENSE 文件；本仓库以 **MIT** 许可发布（见仓库根目录 `LICENSE`）。对外分发前请自行确认原项目的著作权要求
- 3D 车模来源：Sketchfab · supercarmodels · 2022 XPeng P7 · **CC-BY-4.0** —— 发布时请保留原作者署名
- 巡航红绿灯 SDK（`liblight.so` / `com.xlsyn.light`）由上游项目带入，版权归其提供方所有

*（内容由 AI 生成，仅供参考）*
