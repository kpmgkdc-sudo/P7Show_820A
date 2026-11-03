#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
P7Show 离线校验：确认「已停用的功能」确实处于停用状态，且其源码完整保留可恢复。

当前覆盖的停用项：
  1. 3D 悬浮桌面歌词      —— ENABLE_LYRIC_SPRITE_3D（仍停用）；2D 歌词面板已恢复（ENABLE_LYRIC_PANEL_2D）
  2. 底部音频频谱条      —— SPECTRUM_ENABLED（原生侧麦克风采集同步停用）

以及倒影渲染优化（v2.4）：
  3. 倒影合并几何体 / 烘焙贴图两种模式 —— REFL_RENDER_MODE

用法:
    python tools/verify_disabled.py [--apk <apk路径>]

退出码: 0 = 全部通过；1 = 有检查项失败。
"""
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX_JS = os.path.join(ROOT, 'app', 'src', 'main', 'assets', 'index.html')
MAIN_JAVA = os.path.join(ROOT, 'app', 'src', 'main', 'java', 'com', 'show', 'p7', 'MainActivity.java')
ADB_JAVA = os.path.join(ROOT, 'app', 'src', 'main', 'java', 'com', 'show', 'p7', 'AdbClient.java')

results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))


def read(path):
    with open(path, 'r', encoding='utf-8') as f:
        return f.read()


def method_body(text, header):
    """取出某个方法体的花括号内容（简单括号配平，忽略字符串里的花括号）。"""
    i = text.find(header)
    if i < 0:
        return ''
    j = text.find('{', i)
    if j < 0:
        return ''
    depth = 0
    for k in range(j, len(text)):
        if text[k] == '{':
            depth += 1
        elif text[k] == '}':
            depth -= 1
            if depth == 0:
                return text[j:k + 1]
    return ''


def live_lines(body):
    """去掉整行注释与空行，只留真正会执行的语句。"""
    out = []
    for line in body.split('\n'):
        s = line.strip()
        if not s or s.startswith('//') or s.startswith('*') or s.startswith('/*'):
            continue
        out.append(s)
    return out


def main():
    # Windows 控制台默认 ANSI 代码页，中文输出会乱码；强制 UTF-8
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

    idx = read(INDEX_JS)
    jav = read(MAIN_JAVA)
    adb = read(ADB_JAVA)

    # ================= 一、3D 悬浮桌面歌词 =================
    check('index.html 声明 ENABLE_LYRIC_SPRITE_3D = false',
          re.search(r'var\s+ENABLE_LYRIC_SPRITE_3D\s*=\s*false\s*;', idx) is not None)

    calls = list(re.finditer(r'createLyricSprite3D\(\)\s*;', idx))
    check('index.html 中 createLyricSprite3D() 调用点恰为 1 处', len(calls) == 1,
          '实际 %d 处' % len(calls))
    if calls:
        ctx = idx[max(0, calls[0].start() - 400):calls[0].start()]
        check('createLyricSprite3D() 调用点受 ENABLE_LYRIC_SPRITE_3D 保护',
              'ENABLE_LYRIC_SPRITE_3D' in ctx)

    m = re.search(r'function\s+applyLyricPos\s*\([^)]*\)\s*\{', idx)
    if m:
        body = idx[m.end():m.end() + 400]
        check('applyLyricPos() 内含 ENABLE_LYRIC_SPRITE_3D 守卫',
              'ENABLE_LYRIC_SPRITE_3D' in body)
    else:
        check('applyLyricPos() 内含 ENABLE_LYRIC_SPRITE_3D 守卫', False, '未找到函数定义')

    check('歌词跟随视角按钮已删除（3D 歌词整体停用，开关无意义）',
          'drawerLyricFollowBtn' not in idx
          and 'p7showLyricFollow' not in idx)

    check('MainActivity.java 声明 PUSH_LYRIC_TEXT = true（2D 歌词面板需要原生推送歌词内容与播放位置）',
          re.search(r'PUSH_LYRIC_TEXT\s*=\s*true\s*;', jav) is not None)
    check('fetchLyric() 调用受 PUSH_LYRIC_TEXT 保护',
          re.search(r'PUSH_LYRIC_TEXT\s*\?\s*fetchLyric\s*\(', jav) is not None)
    check('fetchPosition() 调用受 PUSH_LYRIC_TEXT 保护',
          re.search(r'PUSH_LYRIC_TEXT\s*\?\s*fetchPosition\s*\(', jav) is not None)

    m_media = re.search(r'^[ \t]*(?:String\[\]\s*\w+\s*=\s*)?fetchMediaInfo\s*\(.*$', jav, re.M)
    check('fetchMediaInfo() 仍被无条件调用（歌名/歌手）',
          m_media is not None and 'PUSH_LYRIC_TEXT' not in m_media.group(0),
          m_media.group(0).strip() if m_media else '未找到调用')
    m_stat = re.search(r'^[ \t]*(?:int\s+\w+\s*=\s*)?fetchPlayStatus\s*\(.*$', jav, re.M)
    check('fetchPlayStatus() 仍被无条件调用（频谱播放门控）',
          m_stat is not None and 'PUSH_LYRIC_TEXT' not in m_stat.group(0),
          m_stat.group(0).strip() if m_stat else '未找到调用')

    # ---------- 一·B、2D 歌词面板（右上角固定层）----------
    check('index.html 声明 ENABLE_LYRIC_PANEL_2D = true',
          re.search(r'var\s+ENABLE_LYRIC_PANEL_2D\s*=\s*true\s*;', idx) is not None)
    check('2D 面板显隐：有歌曲信息时显示（无歌曲整体隐藏）',
          "lyricPanel.style.display = (ENABLE_LYRIC_PANEL_2D && lyricPanelHasSong) ? 'block' : 'none';" in idx
          and 'var lyricPanelHasSong = false;' in idx)
    check('2D 面板的歌词时钟对齐已放开（applyLyricPos 不再被 3D 开关挡住）',
          'if (!ENABLE_LYRIC_SPRITE_3D && !ENABLE_LYRIC_PANEL_2D) return;' in idx)
    check('3D 悬浮歌词仍然停用（不与 2D 面板混开）',
          re.search(r'var\s+ENABLE_LYRIC_SPRITE_3D\s*=\s*false\s*;', idx) is not None)
    check('车机 WebView 兼容：歌词占位层不用 inset 简写',
          'inset:' not in idx.split('#lyricPlaceholder {')[1].split('}')[0])
    check('歌词字号与原右下角歌名字号一致（3.6vh）',
          'font-size: 3.6vh; /* v2.x：与原右下角歌名字号相同（3.6vh），以屏幕纵向为基准 */' in idx)
    check('歌名 / 歌手 / 歌词全部右对齐',
          'text-align: right;' in idx.split('#lyricMeta {')[1].split('}')[0]
          and 'text-align: right;   /* v2.x：歌词右对齐 */' in idx
          and 'text-align: right; /* v2.x：面板内文字整体右对齐 */' in idx)
    check('歌名 + 歌手合并成一行（中间减号），字号略大于歌词（4.2vh vs 3.6vh）',
          'font-size: 4.2vh;       /* 歌名 - 歌手：略大于歌词 */' in idx
          and "(d.artist ? ' - ' + d.artist : '')" in idx
          and 'id="lyricSong"' not in idx and 'id="lyricArtist"' not in idx)
    check('超长歌名 / 歌手用 ellipsis 截断，不越出面板',
          'text-overflow: ellipsis;' in idx.split('#lyricMeta {')[1].split('}')[0])
    check('歌词面板在右下角、宽度为屏幕 2/3',
          'bottom: 2vw;   /* v2.x：右下角，离底留一点安全距离 */' in idx
          and 'width: 66.67vw; /* v2.x：宽度放开到整个屏幕的 2/3 */' in idx
          and "lyricPanel.style.top = 'auto';" in idx)
    check('歌词只显示 3 行（上一句 / 当前句 / 下一句），当前句高亮',
          'function fillLyricRows(idx)' in idx
          and "rows[1].className = 'lyric-line active';" in idx
          and 'lyricLines[idx - 1]' in idx and 'lyricLines[idx + 1]' in idx)
    check('歌词不做滚动动画（无 transform 位移）',
          'scrollLyricRows' not in idx
          and "lyricBody.style.transform" not in idx)
    check('右下角歌名 / 歌手已移除（DOM、样式、JS 全部清干净）',
          'id="songMeta"' not in idx
          and '#songTitle {' not in idx
          and '#songArtist {' not in idx
          and 'updateSongMeta' not in idx
          and 'songTitleEl' not in idx)

    # ================= 二、底部音频频谱条 =================
    check('index.html 声明 SPECTRUM_ENABLED = false',
          re.search(r'var\s+SPECTRUM_ENABLED\s*=\s*false\s*;', idx) is not None)
    check('freqCanvas 的创建被 SPECTRUM_ENABLED 保护',
          re.search(r'if\s*\(SPECTRUM_ENABLED\)\s*\{[\s\S]{0,600}?createElement\(\s*[\'"]canvas[\'"]\s*\)', idx) is not None)

    df_lines = [l for l in idx.split('\n') if 'drawFreq();' in l]
    check('animate() 不再逐帧调用 drawFreq()',
          len(df_lines) > 0 and all(l.strip().startswith('//') for l in df_lines),
          '%d 行未注释' % sum(1 for l in df_lines if not l.strip().startswith('//')))

    # 原生侧：麦克风采集是频谱条唯一的数据源，随之停用
    mic_entry = [l for l in jav.split('\n') if re.search(r'\bstartMicCaptureIfPermitted\(\);', l)]
    check('MainActivity 中 startMicCaptureIfPermitted() 的调用点已全部注释',
          len(mic_entry) > 0 and all(l.strip().startswith('//') for l in mic_entry),
          '%d 处未注释' % sum(1 for l in mic_entry if not l.strip().startswith('//')))

    pause_body = method_body(jav, 'protected void onPause()')
    check('onPause() 不再停止麦克风采集',
          pause_body != '' and not any('stopMicCaptureReadLoop();' in l for l in live_lines(pause_body)),
          'onPause 未找到' if pause_body == '' else '仍有生效调用')

    destroy_body = method_body(jav, 'protected void onDestroy()')
    check('onDestroy() 不再释放麦克风采集',
          destroy_body != '' and not any('releaseMicCapture();' in l for l in live_lines(destroy_body)),
          'onDestroy 未找到' if destroy_body == '' else '仍有生效调用')

    check('MainActivity 不再申请 RECORD_AUDIO 权限',
          re.search(r'^[ \t]*//\s*requestPermissions\(new String\[\]\{Manifest\.permission\.RECORD_AUDIO\}', jav, re.M) is not None)

    # 源码必须完整保留（停用 ≠ 删代码）
    check('频谱源码完整保留（drawFreq 函数体仍在）',
          'function drawFreq() {' in idx and 'spectrumOn' in idx)
    check('频谱开关按钮已删除（频谱条整体停用）',
          'drawerSpectrumBtn' not in idx)
    check('麦克风采集源码完整保留（micCaptureLoop / estimateBinsLog / fft 仍在）',
          all(re.search(r'\b%s\s*\(' % fn, jav) is not None
              for fn in ('micCaptureLoop', 'estimateBinsLog', 'fft')))

    # ================= 三、车底效果（v2.x：镜像倒影已彻底移除，只保留阴影贴片） =================
    # 目标：车底只保留「阴影贴片」（着色器算圆角矩形 SDF，1 quad / 2 三角面 / 零纹理），
    #      镜像倒影（model.clone() 翻转 + 合并几何体，52.6 万三角面）整条链路删除。
    check('镜像倒影代码已彻底移除（buildReflection / mergePositionOnly / reflection）',
          'function buildReflection(' not in idx
          and 'function mergePositionOnly(' not in idx
          and not re.search(r'^\s*var\s+reflection\s*=', idx, re.M))
    check('车底效果模式开关已移除（REFL_RENDER_MODE / drawerReflModeBtn / setReflectionRenderMode）',
          'REFL_RENDER_MODE' not in idx
          and 'drawerReflModeBtn' not in idx
          and 'setReflectionRenderMode' not in idx
          and 'p7showReflMode' not in idx)
    check('车底阴影贴片路径完整（圆角矩形 SDF + 边缘渐变，无贴图）',
          'function buildShadowQuad(' in idx
          and 'uShadowTint' in idx
          and 'uFeather' in idx
          and 'smoothstep(-uFeather, 0.0, sd)' in idx)
    check('阴影贴片在模型加载后构建（唯一车底效果）',
          re.search(r'buildShadowQuad\(\);\s*\n', idx) is not None)
    check('阴影深浅仍随场景切换同步（reflColor 与 uShadowTint 同一 Color 对象）',
          'shader.uniforms.uShadowTint = { value: reflColor };' in idx
          and 'reflColor.copy(water.material.color).multiplyScalar(' in idx)
    check('MSAA 已关闭（820A 芯片上多采样填充开销大）',
          re.search(r'new THREE\.WebGLRenderer\(\{\s*antialias:\s*false', idx) is not None)
    check('渲染像素比降为 0.85（820A 车机填充率优化：降采样渲染）',
          re.search(r'var\s+PIXEL_RATIO\s*=\s*0\.85\s*;', idx) is not None
          and 'renderer.setPixelRatio(PIXEL_RATIO);' in idx)
    check('充电场景左侧补光存在（+x 侧方向光瞄向车体，仅充电场景开启/关闭）',
          'chargeSideLight = new THREE.DirectionalLight(' in idx
          and 'scene.add(chargeSideLight.target);' in idx
          and 'CHARGE_SIDE_LIGHT_INTENSITY' in idx
          and idx.count('if (chargeSideLight) chargeSideLight.visible = false;') >= 2)
    check('充电场景车底电池（CSS 绘制，填充比例 = 实时 SOC）',
          'id="chargeBattery"' in idx
          and 'function updateChargeBattery()' in idx
          and 's.soc' in idx)
    check('电池填充用显式能量块（20 块，按电量点亮前 N 个），不依赖百分比宽度裁剪',
          'CB_BLOCK_COUNT = 20' in idx
          and 'cbBlockEls' in idx
          and 'cbBlock on' in idx
          and 'cbFillEl' not in idx)
    check('电池为绿色能量块 + 每 2 秒扫过的光',
          '#chargeBattery .cbBlock.on' in idx
          and '@keyframes cbSweep' in idx
          and 'animation: cbSweep 2s linear infinite;' in idx)
    check('车机 WebView（Chrome 70~77）兼容：电池样式不用 inset 简写与 flex gap',
          'inset:' not in idx.split('#chargeBattery .cbShell')[1].split('#chargeBattery .cbLabel')[0]
          and 'gap:' not in idx.split('#chargeBattery .cbShell')[1].split('#chargeBattery .cbLabel')[0])
    _cb_html = idx.split('id="chargeBattery"')[1]
    _ci_css = idx.split('#chargeInfoModule {')[1].split('}')[0]
    check('充电信息模块移到电量百分比下方（嵌入 #chargeBattery，不再固定定位在左下角）',
          'id="chargeInfoModule"' in _cb_html
          and _cb_html.index('class="cbLabel"') < _cb_html.index('id="chargeInfoModule"')
          and 'position: absolute' in _ci_css
          and 'position: fixed' not in _ci_css
          and 'bottom:' not in _ci_css
          and 'left: 2.4vw' not in _ci_css)
    check('充电信息模块字号沿用原值（数值 1.58vw / 标签 1.02vw）',
          'font-size: 1.58vw' in _ci_css
          and 'font-size: 1.02vw' in idx.split('#chargeInfoModule .chargeInfoLabel')[1].split('}')[0])
    check('旧的底部定位逻辑已清理（applyChargeInfoLayout / style.left）',
          'applyChargeInfoLayout' not in idx
          and 'chargeInfoModule.style.left' not in idx)

    # ================= 三·B、档位指示（PDNR） =================
    # 目标：日期下方显示 P/D/N/R 四个档位，当前档位高亮。属性 VCU_CURRENT_GEARLEV。
    check('档位枚举存在（1=D 2=N 3=R 4=P）',
          re.search(r'GEAR_LETTERS\s*=\s*\{\s*1:\s*\'D\',\s*2:\s*\'N\',\s*3:\s*\'R\',\s*4:\s*\'P\'', idx) is not None)
    check('档位指示行挂在日期（#clockDay）下方',
          'id="gearRow"' in idx
          and idx.split('id="clockDate"')[1].split('</div>')[0].index('id="clockDay"')
              < idx.split('id="clockDate"')[1].split('</div>')[0].index('id="gearRow"')
          and 'data-gear="P"' in idx and 'data-gear="D"' in idx
          and 'data-gear="N"' in idx and 'data-gear="R"' in idx)
    check('档位指示由 ADB 快照驱动（updateGearRow）',
          'function updateGearRow(gear)' in idx
          and 'updateGearRow(snap ? snap.gear : null)' in idx)
    check('档位指示样式：当前档位高亮（.gearItem.on），未激活档位淡化',
          '#gearRow .gearItem.on' in idx
          and 'opacity: 0.25' in idx)
    check('车机 WebView（Chrome 70~77）兼容：档位行不用 flex gap',
          'gap:' not in idx.split('#gearRow {')[1].split('}')[0]
          and 'gap:' not in idx.split('#gearRow .gearItem {')[1].split('}')[0])
    check('档位行字号随分屏模式同步缩放',
          "document.getElementById('gearRow')" in idx
          and 'gearItems[gk].style.fontSize = dateFs(2.4 * tScale);' in idx)
    check('读不到档位时整行隐藏（不留一排灰字）',
          "gearRowEl.style.display = (letter === null) ? 'none' : 'flex';" in idx)
    check('档位行初始即为隐藏状态，且首次调用也会落显隐（未知≠未初始化）',
          'id="gearRow" style="display:none;"' in idx
          and 'var gearRowInit = false;' in idx
          and 'if (gearRowInit && letter === lastGearLetter) return;' in idx)
    check('参数页显示具体档位（D/N/R/P 挡）',
          'GEAR_LETTERS[gv] ? (GEAR_LETTERS[gv] + \' 挡\')' in idx)
    check('D 档地图只认 D 档（GEAR_DRIVE=1），R/N 档不触发退后台',
          'var GEAR_DRIVE = 1;' in idx
          and 'var dNow = (gVal === GEAR_DRIVE);' in idx
          and 'function dMapOnGear(isDrive)' in idx
          and "lastDMapDir = isDrive ? 'home' : 'fore';" in idx)
    check('D 档地图按 D 档边沿触发（lastIsD 去重），不再按 P/非P 触发',
          'var lastIsD = null;' in idx
          and 'var dFlip = (lastIsD === null || dNow !== lastIsD);' in idx
          and 'dMapTakeOver = dMapOnGear(dNow);' in idx)
    check('离开 D 档时先取消在飞的过渡动画（不受 1.5s 防抖影响）',
          'if (!dNow && dMapAnim) { dMapAnim = null; controls.enabled = true; }' in idx)
    check('档位属性有 floatValues 兜底（int32 缺失时回退取整）',
          's.gear = pickInt(intVals, floatVals, "VCU_CURRENT_GEARLEV");' in adb
          and 'private static Integer pickInt(' in adb
          and 'Math.round(f.floatValue())' in adb)

    # ================= 三·C、老 WebView（车机 Chrome 70~77）版式适配 =================
    # 背景：车机 WebView 不支持 flex gap（Chrome 84+ 才有）→ 抽屉按钮、参数页的竖向间距会全部消失。
    _css_gaps = [ln for ln in idx.split(chr(10)) if 'gap:' in ln]
    _non_grid_gap = [ln for ln in _css_gaps if 'grid' not in ln]
    check('全局不再使用 flex gap（仅保留 CSS Grid 的 gap，Chrome 57+ 支持）',
          len(_non_grid_gap) == 0)
    check('抽屉与参数页的竖向间距改用相邻兄弟 margin',
          '#drawer > * + * { margin-top: 1vw; }' in idx
          and '#drawerScroll > * + * { margin-top: 1vw; }' in idx
          and '.paramGroup > * + * { margin-top: 0.8vw; }' in idx
          and '#paramPage > * + * { margin-top: 1vw; }' in idx)
    check('横向并排按钮间距改用 margin-left',
          '#drawerSceneWrap > * + * { margin-left: 0.8vw; }' in idx
          and '#paintPresetRow > * { margin-right: 0.6vw; }' in idx)
    check('JS 不再写 style.gap（全部改为写 margin）',
          'style.gap' not in idx)
    check('参数页字号已放大（行 1.3vw / 分组标题 1.45vw / 提示 1.25vw）',
          'font-size: 1.3vw; /* v2.x：参数页字号整体放大（1.05vw → 1.3vw） */' in idx
          and 'font-size: 1.45vw; /* v2.x：参数页字号整体放大 */' in idx
          and 'font-size: 1.25vw; /* v2.x：参数页字号整体放大 */' in idx)
    check('参数页新增「显示环境」诊断（视口/屏幕/DPI/分屏模式/gap 支持）',
          "paramGroupHtml('显示环境'" in idx
          and "'窗口占比'" in idx
          and "CSS.supports('gap', '1px')" in idx)
    check('WebView 文字缩放固定 100%（车机系统字号不再缩放网页文字）',
          'settings.setTextZoom(100);' in jav)

    # ================= 三·D、相机机位距离 =================
    # 目标：模型离镜头更远（全局距离倍率），所有默认机位统一缩放。
    check('全局机位距离倍率常量存在（>1 拉远）',
          re.search(r'var\s+CAM_DIST_SCALE\s*=\s*1\.2\s*;', idx) is not None)
    check('所有默认机位都乘了全局距离倍率（6 情况 + 开门联动 + 充电场景）',
          'var d7 = Math.max(dV7, dH7) * 0.8 * CAM_DIST_SCALE;' in idx
          and "put('P13', p13Dir, d13 * 3 * CAM_DIST_SCALE, 0.06);" in idx
          and 'var dNonP = Math.max(sz.length() / 2 * 2.6, 3) * 1.3 * CAM_DIST_SCALE;' in idx
          and "put('NFull', sideDir, dCharge * 2 * CAM_DIST_SCALE, 0.02);" in idx
          and 'ph.x / (0.43 * tanH)) * 0.8 * CAM_DIST_SCALE;' in idx
          and '1.25 * 1.25 * 1.17 * CAM_DIST_SCALE;' in idx)

    # ================= 三·E、车机版式（视口 1600×1200 CSS px / DPR 0.9） =================
    # 车机 WebView 视口 1600×1200 CSS px：抽屉只有 33vw 宽，长文案换行，
    # 定高滚动容器里的列 flex 子项会被压扁（按钮框变矮 → 文字溢出压到下一行）。
    check('列 flex 容器子项禁止收缩（按钮框不再被压扁，文字不溢出）',
          '#drawerScroll > * { flex-shrink: 0; }' in idx
          and '#paramPage > * { flex-shrink: 0; }' in idx
          and '#paramGroups > * { flex-shrink: 0; }' in idx
          and '.paramGroup > * { flex-shrink: 0; }' in idx
          and '#customPageBody > * { flex-shrink: 0; }' in idx
          and '#viewSwitchWrap > * { flex-shrink: 0; }' in idx
          and '#adbConfigWrap > * { flex-shrink: 0; }' in idx)
    _sky_btn = idx.split(chr(10) + '  .skyBtn {')[1].split('}')[0]
    check('抽屉按钮字号 / 内边距收紧（车机窄抽屉长文案一行放下）',
          'font-size: 1.3vw;' in _sky_btn
          and 'padding: 0.7vw 0.9vw;' in _sky_btn
          and 'letter-spacing: 0.06vw;' in _sky_btn
          and 'padding: 4vw 1.8vw;' in idx.split(chr(10) + '  #drawer {')[1].split('}')[0])
    check('抽屉 / 参数页各项竖向间距收紧到 1vw（车机竖向空间利用率）',
          '#drawerScroll > * + * { margin-top: 1vw; }' in idx
          and '#paramPage > * + * { margin-top: 1vw; }' in idx
          and '.paramGroup > * + * { margin-top: 0.8vw; }' in idx)

    # ================= 三·F、档位读取 =================
    check('档位属性按「属性名本身」过滤（不依赖 lastEvent 与 Property= 之间的空格）',
          "grep -E 'VCU_CURRENT_GEARLEV|VCU_BMS_SOCDISP|" in adb
          and 'lastEvent: Property=VCU_CURRENT_GEARLEV' not in adb)
    check('档位属性有 floatValues 兜底（int32 缺失时回退取整）',
          's.gear = pickInt(intVals, floatVals, "VCU_CURRENT_GEARLEV");' in adb
          and 'private static Integer pickInt(' in adb
          and 'Math.round(f.floatValue())' in adb)
    check('档位原始行诊断回传（gearRaw → 参数页「档位原始」）',
          'String gearRaw;' in adb
          and 'glines[gi].contains("VCU_CURRENT_GEARLEV")' in adb
          and 'jsStr(s.gearRaw)' in adb
          and "paramRowHtml('档位原始'" in idx)
    check('参数页长原始值换行，不压住左侧标签',
          '.paramRow > span:first-child { flex: 0 0 auto; }' in idx
          and '.paramRow .pv { flex: 1 1 auto; min-width: 0; text-align: right; word-break: break-all; }' in idx)

    # ================= 四、启动自动连接 ADB =================
    # 目标：程序启动后自动连一次 adbd，用户不需要手动点「ADB 连接」。
    check('启动自动连接入口存在（window.__adbAutoConnect）',
          'window.__adbAutoConnect' in idx and 'function adbAutoConnect(' in idx)
    check('自动连接由原生 onPageFinished 触发',
          '__adbAutoConnect' in jav
          and 'onPageFinished' in jav)
    check('自动连接等待原生桥就绪后再发起（最多 12s）',
          re.search(r'ADB_AUTO_BRIDGE_TRIES\s*=\s*40\s*;', idx) is not None
          and 'adbAutoWaitBridge' in idx)
    check('自动连接失败有界重试且不掐断在途连接',
          re.search(r'ADB_AUTO_RETRY_TRIES\s*=\s*3\s*;', idx) is not None
          and re.search(r'ADB_AUTO_CHECK_MS\s*=\s*3500\s*;', idx) is not None
          and 'adbAutoPendingTries' in idx)
    check('自动连接重试不打断车机配对弹窗',
          "indexOf('配对')" in idx)
    check('ADB 地址持久化（localStorage），启动时恢复上次地址',
          "p7showAdbHost" in idx and "p7showAdbPort" in idx
          and 'function adbRestoreTarget(' in idx and 'function adbSaveTarget(' in idx)
    check('手动连接与自动连接共用同一条连接路径',
          'function adbDoConnect(' in idx
          and idx.count('adbDoConnect(') >= 4)

    # ================= 五、红绿灯卡移到续航/电量区域右侧 =================
    # 目标：红绿灯卡不再独占一行压在续航模块下方，改为与续航/电量数值行横向并排。
    check('红绿灯卡与续航数值行同属一个横向容器（#topInfoRow）',
          re.search(r'<div id="topInfoRow">', idx) is not None
          and idx.index('id="topInfoRow"') < idx.index('id="lightCard"'))
    check('红绿灯卡在 #topInfoRow 内、续航数值行之后',
          re.search(r'id="topInfoRow">.*?id="rangeMain".*?id="lightCard".*?</div>\s*</div>',
                    idx, re.S) is not None)
    check('红绿灯卡不再是独立 fixed 定位元素',
          re.search(r'#lightCard\s*\{[^}]*position:\s*fixed', idx) is None
          and 'lightCard.style.top' not in idx
          and 'lightCard.style.left' not in idx)
    check('顶栏信息区由 #topInfoWrap 统一定位',
          re.search(r'#topInfoWrap\s*\{[^}]*position:\s*fixed', idx) is not None
          and 'topInfoWrap.style.top' in idx)
    check('时钟改为跟随顶栏信息区实测底边定位（不与红绿灯卡压字）',
          'topInfoWrap.getBoundingClientRect()' in idx
          and re.search(r'clock\.style\.top\s*=\s*clockTop', idx) is not None)
    check('旧的 #rangeModule 容器已移除（续航/电量与红绿灯卡合并到 #topInfoWrap）',
          'id="rangeModule"' not in idx and '#rangeModule' not in idx)

    # ================= 六、红绿灯卡显示开关 =================
    # 目标：设置页可隐藏/显示左上角红绿灯卡片；只影响显示，不影响红绿灯 SDK 与扫码激活。
    check('红绿灯显示开关按钮存在（#drawerLightCardBtn）',
          'id="drawerLightCardBtn"' in idx
          and '红绿灯显示' in idx)
    check('显示开关状态持久化（localStorage p7showLightCard）',
          "p7showLightCard" in idx
          and "localStorage.getItem('p7showLightCard')" in idx
          and "localStorage.setItem('p7showLightCard'" in idx)
    check('隐藏时用 display:none 摘除卡片（不影响 SDK 轮询与扫码激活）',
          re.search(r"lightCardVisible\s*\?\s*''\s*:\s*'none'", idx) is not None)
    check('显示开关按 id 直接取元素（不依赖 initLightCard 之后才赋值的 lightCardEl）',
          re.search(r"var card = document\.getElementById\('lightCard'\);", idx) is not None)
    check('切换显示后重排顶栏（时钟位置跟随卡片显隐）',
          re.search(r'applyLightCardVisible\(\);\s*\n\s*//[^\n]*\n[^\n]*try \{ applyStatusBarSafeArea\(\);', idx) is not None
          or 'applyStatusBarSafeArea(); } catch (e) { /* 重排失败不影响开关本身 */ }' in idx)

    # ================= 七、车灯开关（emissive 自发光控制） =================
    # 目标：「车灯开关」按钮真正生效。原实现按材质名 light_off / light_on 切换网格 visible，
    # 但模型里根本没有这两个材质，整段逻辑从未执行。
    check('旧的 light_off / light_on 材质匹配逻辑已移除',
          re.search(r'^\s*var\s+lightMesh\s*=\s*null\s*,\s*lightOnMesh\s*=\s*null', idx, re.M) is None
          and "mm.name === 'light_off'" not in idx
          and "mm.name === 'light_on'" not in idx)
    check('车灯材质清单存在（4 种自发光灯材质）',
          re.search(r"var\s+LAMP_MAT_NAMES\s*=\s*\[", idx) is not None
          and all(("'%s'" % n) in idx for n in
                  ('P7 | White front LED', 'P7 | Red rear LED',
                   'P7 | Amber indicator lens', 'P7 | t_light_d')))
    check('车灯材质按名字收集（同一材质只登记一次）',
          'function collectLampMaterials(' in idx
          and 'LAMP_MAT_NAMES.indexOf(mm.name)' in idx
          and 'seen[mm.uuid]' in idx)
    check('applyLight 通过自发光强度控制（关灯 = emissive 归零 + intensity 0）',
          re.search(r"L\.mat\.emissive\.setRGB\(0,\s*0,\s*0\)\s*;", idx) is not None
          and re.search(r"L\.mat\.emissiveIntensity\s*=\s*0\s*;", idx) is not None)
    check('开灯恢复原始自发光颜色与强度',
          'L.mat.emissive.copy(L.em0)' in idx
          and 'L.mat.emissiveIntensity = L.ei0' in idx)
    check('carLightApply 无条件挂载（场景自动开灯 / 充电场景关灯受开关约束）',
          re.search(r"carLightApply\s*=\s*function\s*\(on\)\s*\{\s*applyLight\(lightSwitchOn\s*&&\s*on\)\s*;\s*\}", idx) is not None)
    check('车灯开关状态持久化（localStorage p7showLightSwitch）',
          "p7showLightSwitch" in idx
          and "localStorage.getItem('p7showLightSwitch')" in idx
          and "localStorage.setItem('p7showLightSwitch'" in idx)
    check('手势逻辑已从永不成立的 if 分支中解封（双击空白记录自定义视角可用）',
          re.search(r'^\s*if\s*\(\s*lightMesh\s*&&\s*lightOnMesh\s*\)', idx, re.M) is None
          and 'recordCustomHome();' in idx)

    # ================= 八、夜间场景模型补光 =================
    # 目标：夜间 HDR 数据层乘 0.15 后 IBL 极暗，车身近乎全黑；给模型单独补一盏方向光
    #      + 提升环境补光，只照模型、不影响背景天空球。
    check('夜间场景配置了模型补光（SKY_SCENES[].fill）',
          re.search(r"key:\s*'night'[\s\S]{0,900}?fill:\s*\{", idx) is not None)
    check('模型补光用独立方向光（挂在相机上，不污染背景）',
          'modelFillLight = new THREE.DirectionalLight(' in idx
          and 'camera.add(modelFillLight);' in idx)
    check('applyModelFill 统一应用补光与场景环境补光强度',
          'function applyModelFill(' in idx
          and 'modelFillLight.intensity = f.intensity;' in idx
          and 'AMBIENT_BASE' in idx)
    check('补光在场景切换时立即生效（switchSky + applyEXRScene 两处调用）',
          idx.count('applyModelFill(key)') >= 3)
    check('充电场景关闭模型补光，离开时按场景恢复',
          re.search(r'if \(modelFillLight\) modelFillLight\.visible = false;', idx) is not None)
    check('非夜间场景补光关闭（补光只作用于有 fill 配置的场景）',
          re.search(r'modelFillLight\.visible = false;\s*\n\s*modelFillLight\.intensity = 0;', idx) is not None)
    check('夜间轮廓光（rim）独立一盏方向光，随 fill.rim 配置启停',
          'modelRimLight = new THREE.DirectionalLight(' in idx
          and 'camera.add(modelRimLight);' in idx
          and 'var rim = (f && f.rim) || null;' in idx)

    # ================= 九、APK 产物（可选） =================
    apk = None
    if len(sys.argv) > 2 and sys.argv[1] == '--apk':
        apk = sys.argv[2]
    if apk:
        try:
            with zipfile.ZipFile(apk) as z:
                names = set(z.namelist())
                check('APK 含 assets/index.html', 'assets/index.html' in names)
                check('APK 含 assets/myp7mod.glb', 'assets/myp7mod.glb' in names)
                check('APK 含三套 HDR 背景',
                      all(('assets/background/' + n) in names for n in
                          ('daylight_2k.hdr', 'dusk_2k.hdr', 'qwantani_moon_noon_puresky_2k.hdr')))
                check('APK 含 liblight.so（arm64-v8a / armeabi-v7a / armeabi 至少）',
                      all(('lib/%s/liblight.so' % abi) in names for abi in
                          ('arm64-v8a', 'armeabi-v7a', 'armeabi')))
                idx_apk = z.read('assets/index.html').decode('utf-8', 'replace')
                check('APK 内 index.html 含 ENABLE_LYRIC_SPRITE_3D = false',
                      re.search(r'var\s+ENABLE_LYRIC_SPRITE_3D\s*=\s*false\s*;', idx_apk) is not None)
                check('APK 内 index.html 含 SPECTRUM_ENABLED = false',
                      re.search(r'var\s+SPECTRUM_ENABLED\s*=\s*false\s*;', idx_apk) is not None)
                check('APK 内 index.html 含车底效果模式开关',
                      re.search(r"var\s+REFL_RENDER_MODE\s*=\s*'(shadow|merged)'\s*;", idx_apk) is not None)
                check('APK 内 index.html 只含阴影贴片（镜像倒影已移除）',
                      'buildShadowQuad' in idx_apk
                      and 'mergePositionOnly' not in idx_apk
                      and 'drawerReflModeBtn' not in idx_apk)
                check('APK 内 index.html 含启动自动连接 ADB 入口',
                      'window.__adbAutoConnect' in idx_apk
                      and 'function adbAutoConnect(' in idx_apk)
                check('APK 内 index.html 含红绿灯卡与续航数值行的横向容器',
                      'id="topInfoRow"' in idx_apk and 'id="topInfoWrap"' in idx_apk)
                check('APK 内 index.html 含红绿灯显示开关',
                      'id="drawerLightCardBtn"' in idx_apk
                      and 'p7showLightCard' in idx_apk)
                check('APK 内 index.html 含车灯开关的自发光控制',
                      'LAMP_MAT_NAMES' in idx_apk
                      and 'function applyLight(on)' in idx_apk
                      and 'p7showLightSwitch' in idx_apk)
                check('APK 内 index.html 含夜间场景模型补光',
                      'function applyModelFill(' in idx_apk
                      and 'modelFillLight' in idx_apk)
        except Exception as e:
            check('APK 可读', False, str(e))

    # --- 输出 ---
    width = max(len(n) for n, _, _ in results)
    failed = 0
    for name, ok, detail in results:
        mark = 'PASS' if ok else 'FAIL'
        if not ok:
            failed += 1
        line = '[%s] %-*s' % (mark, width, name)
        if detail and not ok:
            line += '   -> ' + detail
        print(line)
    print('')
    print('%d 项检查，%d 项通过，%d 项失败' % (len(results), len(results) - failed, failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
