# Win32 桌面外壳（fvp.exe）

> 以下内容由 DeepSeek 生成,不一定代表作者个人意愿

给 C 版 FVP 引擎做的桌面运行器：Win32 窗口 + 固定 60 Hz 帧循环 + 鼠标/键盘输入 +
`waveOut` 音频输出。目标是「双击就能跑游戏」，不是调试工具。

外壳**一行都不改** `fvp/src/` 下的引擎代码：它只用 `hcb.h / vm.h / snd.h` 的公开接口，
以及渲染层 `gfx.h` 的 `gfx_create / gfx_render / gfx_canvas`。所有平台代码都在
`fvp/src/platform/win32/`。

```
fvp/src/platform/win32/
    main_win32.c    入口、命令行、脚本/编码探测、VM 时间片、帧循环、文本节奏、统计
    win32_window.c 窗口、DPI、输入、GDI 呈现（BGRA DIB + BitBlt/StretchBlt）
    win32_window.h
    win32_audio.c   waveOut 多缓冲 + 专用填充线程（snd_mix 或自检音）
    win32_audio.h
    win32_log.c     UTF-8 日志文件（+- 父控制台），线程安全
    win32_log.h
    gfx_iface.h     渲染层接口；有 src/gfx.h 时直接用，否则用契约镜像
fvp/tests/stub_gfx.c    渲染层未落地时的测试图案（只在 GFX_FORCE_STUB=1 时编译）
```

---

## 1. 构建

```powershell
# 把自带编译器的目录加进 PATH（w64devkit，自带 Win32 头文件，没有 zlib）
$env:PATH = "C:\...\tools\w64devkit\w64devkit\bin;$env:PATH"

cd fvp
mingw32-make win32          # 产物 bin\fvp.exe
```

**改共享源（`src/syscall.c`、`src/vm.c`、`src/gfx.c`…）后请用 `make everything`**
（= `all` + `win32` + `play`）：

```powershell
mingw32-make everything
```

原因：`all` 只产 headless/fvm（`all: $(BIN)`），`bin\fvp.exe` 属于 `win32` 目标。
第 51/52 轮连续两次只跑 `make all`，窗口跑的还是旧二进制——一次让
`verify_scene_replay` 差 50148 px，一次让标题背景实验看起来"改动无效"。
门禁 `tests/verify_makefile_targets.py`（7 项）守着这个覆盖面。

- `src/gfx.c` 存在时自动编进壳里（当前状态）；不存在时自动退回
  `tests/stub_gfx.c` 的测试图案。
- 想看渲染层没落地时的测试图案：`mingw32-make -B win32 GFX_FORCE_STUB=1`
  （`-B` 是必须的，Make 不会因为变量变化重链接）。
- 只追加了 `win32` 目标，`make / make lib / make test / make gfx / make test_gfx`
  的语义和输出没有变化（已在 2026-11-23 全部重新构建验证）。

---

## 2. 用法

```
fvp.exe --game <游戏目录> [选项]
```

不带参数启动时会依次尝试：exe 所在目录、`<exe>\game`、`<exe>\..\game`、当前目录里
有没有 `iroseka.hcb`；都没有就弹出目录选择框。**把 `fvp.exe` 放进游戏目录后双击**即可
（不需要命令行参数）；别处双击时会让你选游戏目录。

| 选项 | 说明 |
|---|---|
| `--game DIR` | 游戏数据目录（找 `iroseka.hcb`，没有就找目录里第一个 `.hcb`） |
| `--script NAME` | 脚本文件名，默认 `iroseka.hcb`；相对路径按游戏目录解析 |
| `--enc MODE` | `cp932` / `gbk` / `auto`（默认 auto） |
| `--scale auto\|1\|2` | 窗口逻辑尺寸：auto/1 = 1280×720，2 = 2560×1440（超桌面工作区会自动缩） |
| `--filter nearest\|bilinear` | 缩放过滤。默认 nearest 保 60fps；bilinear 更平滑但 GDI 会慢很多 |
| `--fullscreen` | 启动即全屏（游戏中 F11 切换） |
| `--vm-steps N` | 每帧 VM 指令预算，默认 40000（只在没有等文本/等点击时用满） |
| `--text-pace auto\|off\|毫秒` | 每句文本停留时间；auto 按字数估算，off = 全速 |
| `--no-audio` | 不打开音频设备 |
| `--audio-tone HZ` | 自检正弦音（如 440），用来验证 waveOut 通路 |
| `--audio-buffers N` | waveOut 缓冲区数，默认 3 |
| `--run-seconds S` | 运行 S 秒后自动退出（回归测试用） |
| `--screenshot FILE` | 退出时把最后一帧画布写成 32 位 BMP |
| `--thumb-shot FILE` | 退出时把最后一帧按 **200×113** 缩成存档缩略图 BMP（`src/thumb.c` 的 box filter，真存档里是裸 BGRA） |
| `--save-template FILE` | 拿一个**真实存档槽**当模板（与 `--save-preview` 配对使用） |
| `--save-preview FILE` | 退出时写出「模板 + 当前本地时间 + 当前画面缩略图」的存档槽（字符串段沿用模板） |
| `--save-preview-every N` | 运行中每 N 秒写一次预览，文件名追加 `.1/.2/…`（相当于「按 F5 存档」的自动化版） |
| `--save-encoding ENC` | 存档字符串编码：`cp932` / `gbk`（默认跟随脚本编码）。同一句日文写成 `83 76 83 8d …` 或 `a5 d7 a5 ed …` |
| `--font FILE` | 加载 GFXF 字体图集，可重复；默认自动找 exe 目录的 `gfx-font-*.bin` |
| 默认 | 文本窗口按 `PrimSetText(86)` 绑定的**图元绝对位置**画（原版做法）；未绑定的窗口一律不画（默认路径不用版面表兜底，2026-11-26 用户要求 #3），引擎不画合成对话框 |
| `--text-fixed-layout` | 旧路径：合成对话框 + 每层按版面表画。**冻结像素基线用这条**，不要当正确行为 |
| `--text-prims` | 兼容旧参数：图元驱动已是默认，接受但无效果 |
| `--save-template <槽文件>` | 写档模板：SaveWrite 请求用它当底，替换时间戳/字符串/缩略图后写 `<game_dir>\save\sNNN.bin` |
| `--debug-save-request N` | 调试钩子：发一个 `SaveWrite(N)` 请求，验证"请求 → 外壳写档"链路 |
| `--debug-load-request N` | 调试钩子：发一个 `Load(N)` 请求（目前只记日志，快照恢复未实现） |
| `--title-font <图集>` | 标题菜单文字用的字库（如 Palatino Bold 61 的
  `bin/gfx-font-61.bin`）；不传则用内建位图字体 |
| `--title-fade N` | 点 New Game 后的白场过渡时长（ms，默认 800；0 = 直接进） |
| `--pick N` | 把标题菜单第 N 项当成"已被选中"（截图/门禁用） |
| `--menu-pick N` | 菜单打开后自动激活第 N 项（截图/门禁用） |
| `--menu-at N` | 脚本开始跑 N 毫秒后自动打开**占位**游戏内菜单（截图/门禁用；原版菜单是脚本侧画的，见 [ingame-menu.md](ingame-menu.md)） |
| `--load-slot N` | 启动就进入第 N 号槽的"部分恢复"视图（整屏背景+台词+标注） |
| `--preview-slot N` | 存档列表预选第 N 号槽并显示预览（槽尾记的背景图 + 台词） |
| `--no-input` | 忽略真实鼠标/键盘事件：门禁/截图只由程序状态决定（消除偶发） |
| `--glyph-original` | 缺字回退改用**原版同协议**：`CreateFontA(SHIFTJIS_CHARSET)` + `GetGlyphOutlineA(GGO_BITMAP)` → 1bpp 二值掩码（默认走抗锯齿路径）。参数依据 `ref/exe-gdi-params.json`，见 [`docs/original-verification.md`](original-verification.md) §8；日志多一行 `gfx: glyph fallback = original GDI protocol (...)`。单测 `tests/test_gdi_ggo.c`（28 项） |
| `--glyph-face <族名>` | 原版协议路径用的字体族名（UTF-8），默认 `ＭＳ ゴシック`（原版 exe 内置注册表第 0 项） |
| `--opening` | 启动先跑开场序列：**脚本时间轴 3800 ms**（白底 + FAVORITE logo 六层，1200 ms 淡入 → 2500/3500 ms 淡出 → 100 ms 收尾），白底淡出露出已经建好的标题背景；参数来自 `ref/opening-scene.json`，见 [`docs/opening.md`](opening.md) |
| `--title-no-hover` | 标题菜单完全不按鼠标位置算 hover（截图门禁用："静态标题帧"不再随宿主鼠标停在菜单上而变成 hover 变体） |
| `--title-bg-anim` | 标题背景按脚本动画：**星空** 2000→1000/40000 ms（左上锚）；**五彩斑斓** 四层 path A/B 缩放+旋转/25000 ms。默认关；`--title-anim` 不会自动打开 |
| `--title-bg-div N` | 背景动画合成的内部分辨率除数（1 = 全分辨率**默认**/ 2 / 4 / 8）。全分辨率实测 36-41 fps、清晰度是静态帧的 0.78；老机器可传 2 换帧率。门禁 `tests/verify_title_bg_anim.py` 会检查清晰度比 ≥ 45%，糊了会拦下 |
| `--title-bg-anim` | （历史条目，已被上面那条取代）标题背景按脚本做缩放动画 |
| `--title-bg-static` | 关掉 `--opening` 自动打开的背景动画（逐帧对比/诊断用）。开着它跑 `--opening`，开场结束帧与静态标题帧**逐字节相同** |
| `--scene FILE` | **一帧回放**：读 FVPS v2 场景二进制（`bin/fvp-headless.exe --dump-scene FILE` 由 C 引擎导出，或 `work/scene_to_bin.py` 从 `gfx-scene.json` 转出）场景（prims / graphs / texts / text_layout），在真窗口里只画这一帧，不跑 VM。用于人眼验收某一帧的位置/层序（ESC、关窗口，或 `--run-seconds` 到点退出；退出时如果给了 `--screenshot` 会写 32 位 BMP）；门禁 `tests/verify_scene_replay.py` 断言回放帧与实时渲染帧逐像素一致；配合 `--text-fixed-layout` 可看旧版式的合成框 |
| `--hide-text-layer N` | 与 `--scene` 一起用，不画第 N 层文本（可重复）。典型用法：`--hide-text-layer 9` 去掉旧版式里那个原版并不存在的「章节标题」 |
| `--load-restart` | `Load(slot)` 时按 exe 的读档复位序列做 step-1：读槽文件（解析章节/对话行长度、缩略图、尾段长度）→ 场景复位（prim/motion/文本窗口）→ 重建 VM 并从入口重启，**保留 globals/flags**；槽尾快照里未逆清的段暂不应用。默认关（不开时行为与之前相同） |

> 2026-11-26：`--load-restart` 现在还会把槽尾第 20 段
> **台词历史环**回灌进引擎（`src/savehist.c`，读档路径
> `0x43F25A`），日志里会出现
> `history: restored count=.. pos=.. filled=.. newest=".."`；
> 槽尾其余段仍未应用。
| `--shot-every MS` / `--shot-div N` / `--shot-prefix P` | 一次运行里每 MS 毫秒抓一张降采样 N 倍的 BMP（`P-0000.bmp`……），用来拼动画 demo/视频；不是像素基线的一部分 |
| `--shot-at N` | 跑到 N 毫秒时存一张截图（开场/淡入的中间态；结尾不再覆盖它） |
| `--title-menu` | 启动后先显示**引擎侧标题菜单**（`New Game/Continue/Album/Option/Exit`），点 `New Game`（或回车）才开始跑脚本，`Exit` 关窗口。默认关 —— 关时行为与之前完全一致。菜单几何按原版实测（右对齐 x=1769、行距 100、字号 56），见 [`docs/title-menu.md`](title-menu.md)。汇总多一行 `title menu enabled (profile=..., align=..., continue=..., picked ...)`；`continue=` 由 `<game_dir>\save\sNNN.bin` 的个数决定 |
| `--no-feed-text` | 关闭壳的临时文本桥（等 syscall 层接好 gfx 后应关闭） |
| `--log FILE` | 日志路径，默认 `<exe目录>\fvp-win32.log`（不可写时退到 %TEMP%） |
| `--console` | 同时输出到启动它的控制台（GUI 子系统程序默认没有 stdout） |
| `--startup-trace FILE` | 把启动各阶段（entry / dpi / com / 命令行 / 日志+脚本+VM / 音频 / gfx / 窗口 / ready）写进 FILE 并立即 flush。**日志是在解析参数之后才打开的**，所以程序若在"进程起来但还没开日志"之间卡住（驱动钩子、注入 DLL 等），只有这个开关能看到卡在哪一步 |
| `--verbose` | 更详细日志（参数、每 5 秒鼠标/等待状态等） |

### 按键

| 输入 | 行为 |
|---|---|
| 鼠标左键 | 确定 / 推进对话（按住会以 ~8 次/秒连发，等同 VN 的快速推进） |
| Enter / 空格 | 同鼠标左键 |
| 标题菜单里的 ↑ / ↓ | 上下选择菜单项（跳过置灰项、到边界环绕） |
| 标题菜单里的 Enter | 确认当前项（等价于点击） |
| 存档列表里的 ↑ / ↓ / Enter | 选择槽 / 确认（只读，目前只记日志） |
| 存档列表里的 Esc | 回到标题菜单（标题菜单里 Esc 仍是退出） |
| 鼠标移动 | 换算回 1920×1080 画布坐标，写入 `InputGetCursX/Y` |
| 滚轮 | 记录到日志，**并累加到 VM**；脚本用 `InputGetWheel`（命令 36）取走（120 = 一格） |
| F11 | 无边框全屏 / 还原（记住窗口位置） |
| ESC | 退出（干净关闭：停音频线程 → 销毁 gfx/窗口 → 释放 VM/HCB） |
| 关闭按钮 | 同 ESC |

---

## 3. 实测数据（本机：2560×1600 @150% DPI，Windows 11）

游戏：`C:\Users\Mechrevo\Downloads\五彩斑斓的世界HD\iroseka.hcb`（cp932，4.27 MB，
948,219 条指令）。

| 指标 | 结果 |
|---|---|
| 启动到窗口就绪 | **~130–230 ms**（脚本加载 40–60 ms、waveOut 打开 ~20 ms、窗口 ~50 ms；机器在跑大文件解压时会慢一些） |
| 启动到第一帧上屏 | ~140–240 ms（加载 3 个字体图集时再 +60 ms 左右） |
| 帧率 | **60.00 fps**（4 s / 240 帧；5 s / 300 帧；6 s / 360 帧都稳在 60.0；10 s 那次因后台解压有 1 个 193 ms 尖峰，平均 58.3） |
| 帧间隔 | avg 16.60–16.62 ms，max 17.57 ms（1 ms 定时器 + 最后 1.5 ms 自旋等待） |
| GDI 上屏耗时 | **avg 3.4–3.6 ms，p95 4.5–5.5 ms，max ~9 ms，>20 ms 的慢帧 0 个** |
| 画布拷贝（RGBA→BGRA） | ~2.4–3.0 ms/帧（1920×1080 32 位整数循环） |
| 音频 | `waveOut` 48000 Hz / 2ch / PCM16 / 3×480 帧（30 ms），10 秒提交 759 个缓冲、完成 756、underrun 0 |
| 退出 | ESC / 关闭按钮 / `--run-seconds` 都是退出码 0，无残留进程 |

### 启动时读取全局存档

外壳在 `fvp_vm_start()` 之前会找 `<game>/save/save.bin`（退一步找 `<game>/save.bin`），
命中就解析并把其中**已确证的 `type==2` 整型全局变量**灌进 VM；其余段落只报数不解释
（`docs/save-format.md` §7.1）。实测日志：

```
[    0.025] save: C:\Users\Mechrevo\Downloads\五彩斑斓的世界HD/save/save.bin ->
            145/1471 globals applied (145 int, 846 unknown type1, 480 unset),
            0 flags bit(s) set, thumb 200x113, readmap 1048576 bytes
```

找不到存档时打一行 `save: no save/save.bin under the game directory (starting from
defaults)`，不阻塞启动；文件损坏时打 `save: ... is not a valid save.bin (ignored)`。

> 测试机当时在后台解压一个 15 GB 压缩包，偶尔出现 100–200 ms 的整帧尖峰；同一时刻
> `gdi present` 的 max 仍只有 ~9 ms，说明尖峰来自系统负载/调度，不是壳里的 GDI 抖动。
> 空闲桌面下连续 4–6 秒的跑分都是 60.00 fps、0 个慢帧。

窗口尺寸：逻辑 1280×720 在 150% DPI 下是物理 1920×1080，画布正好 **1:1 上屏**
（无缩放、无采样损失）；F11 全屏时 1920×1080 → 2560×1600 用最近邻放大，仍 60 fps
（bilinear 全屏会掉到 ~50 fps，故不是默认）。

---

## 4. 帧循环做了什么

```
每帧（固定 1/60 s）：
  PeekMessage/DispatchMessage          # 窗口/输入消息
  vm.cx/cy = 画布坐标；按键/滚轮 → 待处理点击
  若在等文本停留 → 本帧不推进 VM
  否则推进 VM（最多 --vm-steps 条）：
      逐条 fvp_vm_run()，遇到 TextPrint 立即停（保证一次只出一句）
      遇到 InputGetDown 轮询且有待处理点击 → 只在那一条指令里把
      vm->click_period 置 2（syscall 桩返回"按下"），然后立刻复位
      连续 96 次 InputGetDown 轮询 → 认定在等点击，提前结束本帧
      TextPrint → 记录日志 + 可选喂给 gfx（临时文本桥）+ 设置停留时间
  gfx_render()
  gfx_canvas() → 转成 BGRA DIB → BitBlt/StretchBlt 到窗口
  每 0.5 s 更新窗口标题 FPS；每 5 s 写一行 perf/vm/audio 日志
```

要点：

- **VM 是成段时间片推进的**，不是跑到底：脚本里大量 `*Test` / `InputGetDown` 等待，
  一次跑完会瞬间冲到脚本末尾。
- **点按是边沿触发**：引擎的输入 syscall 目前是桩（`InputGetDown` 只在
  `vm->click_period` 非 0 时返回 1），壳在"下一条指令就是 InputGetDown"时精确置位一条
  指令，等于把真实鼠标按下变成脚本能看到的单次点击，不会因为忙等而连点。
- **文本节奏**：卡在 `TextPrint` 后按字数停留（层 8 人名 0.35 s、层 9 标题 1.8 s、
  正文 700 ms + 26 ms/字，钳 0.9–4.5 s）。这是壳层的近似，因为引擎的
  `TextSpeed/TextPause` 等排版命令还没实现；`--text-pace off` 可关掉。
- **文本桥（临时）**：`vm->text[]` 里新出现的行会 `gfx_text_clear + gfx_text_append`。
  它只是让画面在 syscall 层接好之前能显示当前台词；等 `GraphLoad/PrimSet*/Text*`
  接到 gfx setter 之后应加 `--no-feed-text`（或删掉这段）。
- **音频线程**：专用线程等 `CALLBACK_EVENT`，对完成的 `WAVEHDR` 反准备→`snd_mix`
  →再准备→再入队；`snd` 只在这个线程里被调用，避免与 VM 线程竞争。

---

## 5. 已知限制

1. **游戏画面还没接上**：`syscall.c` 里 `GraphLoad / PrimSet* / Parts* / Text*` 仍是桩，
   没人调用 gfx 的 setter，所以真渲染层下画布只有背景 + 文本窗口（喂 `--font` 后可见台词），
   没有背景图/立绘。这是渲染→syscall 接线的问题，不是壳的问题；壳每帧该做的都做了。
2. **文本需要字体图集**：gfx 内置只有 8×16 ASCII 字体，CJK 会画成缺字方框（豆腐块）。
   图集必须按**目标作品用到的字**生成：`scripts/make-font-atlas.py` 用
   `ref/fvm_ref.py` 精确解出 HCB 里所有 `pushstring` 操作数、取两作并集，再调用
   `tests/gfx_dump.py::write_font()`（同一 TTF、同一 margin、glyph/stroke1/stroke2
   三层覆盖图）写出 `bin\gfx-font-<size>.bin`：

   ```
   python fvp/scripts/make-font-atlas.py \
       --hcb "<五彩斑斓的世界HD>\iroseka.hcb" \
       --hcb "<hoshimemo_installed>\Hoshimemo_HD.hcb" \
       --size 30 --size 32 --size 34 --size 56 --out fvp/bin
   ```

   尺寸不是随便挑的：`gfx_layout_default()` 里正文层 34、人名层 34、标题层 56，
   其它层默认 **30**，正文层还会用 `TextSize` 给的高度（本作实测 32）。
   **缺任何一档，那一层就会退回内置 8×16 字体 → 该层的日文全是豆腐块**
   （2026-11-24 实测：《星空的记忆 HD》的层 6 用 30 px，当时只生成了 32/34/56，
   开场就有 8 个豆腐块；补上 30 之后两作都是 `glyphs 0 tofu`）。
   图集只包含生成时给的字符集，换作品/换语言要重新生成；`bin\` 与 `out\` 都在
   `.gitignore` 里，所以**图集不进仓库**，只进生成脚本。
   排查缺字时设环境变量 `FVP_DEBUG_TOFU=1`：日志会多出
   `glyphs missing U+XXXX …`，还能在 stderr 看到每处豆腐块用的是哪套字体
   （`builtin=1` 表示整层退回了内置字体）。
   排查**标题菜单贴图**时设 `FVP_DBG_TITLE=1`：stderr 会多出一行
   `title-dbg: game=… items_with_asset=… align=…`，配合日志里的
   `title: 5/5 menu textures loaded` / `title: no usable texture, falling back to
   text` 就能分清"profile 选错"和"素材没装上"；还会打印
   `title-dbg: overlay draw order: …`（标题背景四层的实际绘制顺序）。
   再设 `FVP_TITLE_BG_ORDER="A,C,D,B"` 可以按指定顺序画这四层（A=底图，
   B/C/D=叠加层），用于比较不同叠放顺序的像素差 —— 不设时行为完全不变。
   再设 `FVP_TITLE_BG_BLEND=add` 让叠加层走**加算**混合（默认 straight-alpha over），
   用于验证"这几层的原版混合是不是 additive"——实测加算明显更差（14.67 vs 9.96），
   所以默认仍是 over，这个开关只作诊断。
   再设 `FVP_TITLE_BG_PHASE=<毫秒>` 把标题背景动画的**相位冻结**成固定值（默认不设 =
   按墙钟走，行为不变）。为什么需要：原版抓帧是动画中途的一帧，而墙钟取样在负载下
   会抖；相位一抖，星空那 40 s 缓出缩放就能把全图差从 1.76 推到 17。冻结后离线像素
   比对才可复现 —— `tests/original-baseline.json` 的 `hoshimemo-title` 用例就是
   `FVP_TITLE_BG_PHASE=25475` + `--title-bg-anim`（配合 `--title-no-hover` 关掉
   按真实鼠标位置算的悬停发光，否则偶尔会多画一道 1920×20 的 `title_album_ray`）。
   还要注意 `--no-input` 只关输入事件，**不关** hover 计算。
   再设 `FVP_TITLE_BG_SKIP="B,D"` 跳过指定背景层（字母 = 资产名末位）、
   `FVP_TITLE_BG_OVERRIDE="C:scale=800:angle=0:alpha=25:dx=-60:dy=-40"` 强制某一层的缩放(‰)/角度(1/20°)/alpha/平移/
   OP（多项用 `;` 分隔）——两个都是**逐层诊断**开关，默认不设 → 行为完全不变。
   用它们把"和原版差多少"拆到具体层：`tests/verify_title_bg_layers.py` 就是这套
   分解的门禁（五彩斑斓在相位 14200 ms 下：默认 6.84、跳过 C+D 只有 4.50）。
    排查**点击命中**时设 `FVP_DBG_PRIMHIT=1`：每次脚本调 `PrimHit(76)` 都会在
   stderr 打一行 `[primhit] id=… hit=… cursor=… acc=… prim_xy=… wh_set=… wh=… img=(x,y,w,h)`。
   它同时回答三件事：脚本问的是哪个图元、光标算不算在矩形里、矩形是怎么由
   "图头偏移 + prim.x/y + 父链累加"算出来的。`tests/verify_quick_menu_hit.py`
   用它钉住右下角 `fc_*` 快捷命令条的命中链路（11 个 40×40 按钮，上排 y=1010、
   下排 y=1035，x 1560..1810，图头坐标见 `docs/render-model.md` §8 的更正）。

   **图元字段/坐标类诊断（2026-12-01 新增，四个开关，默认都不设 → 行为不变）**：

   | 环境变量 | 打印什么 | 用来回答 |
   |---|---|---|
   | `FVP_DEBUG_DRAW=1` | 每 500 ms 一份绘制列表：`draw[i] prim=… graph=… name='…' xy=… wh=… alpha=… mode=… primxy=… imgxy=… parent=… abspos=… scale=… primwh=… flags=0x… op=… draw=…` | 「某张素材被画到了错误的位置/尺寸」——直接看 prim 号、graph 槽、目标矩形与图元字段，不用猜 |
   | `FVP_DBG_XY=1` | 每条坐标/变换类命令（cid 85/90/81/82/48/54）的 `id / pc / 参数 / frames`（VM 调用链） | 「这个图元的坐标是谁写的、从哪一层调用来的」——2026-12-01 就是靠它把立绘的设置链追到第四层 |
   | `FVP_DBG_PRIM_SET=<id>` | 该图元每次 `gfx_set_prim` 的 `field / v / pc` | 「这一帧是脚本的哪个 pc 改了 x/y/scale/OP」——比 `FVP_DBG_XY` 更靠近渲染层 |
   | `FVP_NEAREST=1` | 标题背景仿射层改用**最近邻**采样（默认双线性） | 诊断纹理过滤影响：实测标题 6.84 → 6.89（最近邻更差），所以默认仍双线性 |

   前两个配合使用最有效：`FVP_DEBUG_DRAW` 看到异常矩形，`FVP_DBG_XY` 追到设置它的脚本 pc。

   **读档路径怎么手动跑通（2026-12-01 补）**：`--load-restart` 本身只会「等脚本发
   `Load(40)`」，让脚本发请求的开关是 **`--debug-load-request N`**（以前没写进
   `--help`，容易以为这条路是死的）。完整命令：

   ```powershell
   bin\fvp.exe --game <dir> --script iroseka.hcb --load-slot 481 --load-restart `
     --debug-load-request 481 --opening --run-seconds 10 --scale 1 --log out\load.log
   ```

   正常时日志依次出现：`load: slot 481 file ... -> parsed`、
   `load: globals applied 1484 cell(s)`、`load: scene reset`、
   `script engine restarted at entry pc=0x22f48`。**注意**：仍然**没有按行快进** ——
   读档只是「恢复 globals + 复位场景 + 从脚本入口重放」，不是从存档位置续玩
   （存档里还没定位到剧情行号）。既有门禁：`tests/verify_load_restart.py`（A/B/C 三段）。

   排查**点击之后脚本走到哪**时用 `--pctrace FILE`（每条执行过的字节码 pc 一行），
   再用 `scripts/pctrace-report.py` 按 4 KB 页聚合、按调用次数列出函数入口：

   ```powershell
   bin\fvp.exe --game <dir> --script iroseka.hcb --opening --title-menu `
       --pick 0 --auto-click 15000 --click-xy 1605,1030 --run-seconds 18 `
       --no-audio --pctrace out/qm.pctrace --log out/qm.log
   python scripts/pctrace-report.py out/qm.pctrace `
       --script "<dir>\iroseka.hcb" --from 731500 --to 760000
   ```

   日志里的 `click edge ... steps=N` / `click seen ... steps=M` 就是 trace 的行号
   （启动期有少量偏移），取点击之后的区间对比"点击前"，新增的页/调用目标就是
   点击触发的路径。门禁 `tests/verify_pctrace_report.py`。
   排查**按键/菜单**时用 `--key-mask N`：把 `InputGetState(34)` 的键位掩码固定成
   N（默认 0 = 不按键）。实测五彩正文里 1/2/4/8 都不会打开脚本侧系统菜单
   （`0x54C68` 0 次调用），说明菜单入口由 `global[55]` 等前置状态决定，不是单键；
   见 [ingame-menu.md](ingame-menu.md) 附二。门禁 `tests/verify_key_mask.py`。
3. **滚轮已接**：壳把累加量交给 VM，`InputGetWheel`（36）取走并清零（`tests/test_wheel.c` 有 8 项用例）；缺的是「原版引擎取走时机的对照验证」，需要脚本真的调用它。
   同理键盘只有 Enter/空格（= 左键）有语义，其它键不转发。
4. **音频目前是静音的**：waveOut 通路、缓冲循环、`snd_mix` 都验证过在跑
   （`--audio-tone 440` 能出声），但 `syscall.c` 还没有调用 `snd_play_*`，所以游戏声音
   要等音频命令接进来才会响。没有声卡时 `waveOutOpen` 失败会记一行日志并静音继续，不崩。
5. **缩放质量**：默认最近邻（60 fps 优先）。`--filter bilinear` 用 GDI HALFTONE，
   2/3 缩小约 14 ms/帧、1080p→1600p 放大约 40–60 ms/帧，会掉帧，只在 1:1 或
   配置很高的机器上建议用。
6. **只跑一个脚本**：没有标题菜单/存档/读档/多脚本选择，也不处理 `.wmv` 电影
   （引擎里 Movie 是空实现）。存档目录、字体安装等原版行为都没有。
7. **一次只能开一个实例**：没有单实例互斥，双击两次会开两个窗口。

> **2026-11-30 更正（第 29 轮）**：上面 §5 的第 4、6、9 条写于更早的轮次，已过时：
> 音频命令**已经**接到 `syscall.c`（`FvpSndBridge`，端到端见 `tests/audio_vm.c`）；
> 标题菜单/存档/读档**已经**实现（脚本侧 `PrimHit` + 五张 `title_*` 贴图，
> 见 `docs/title-menu.md`）；`save/` 目录的 syscall 也**已经**在用
> （`docs/save-snapshot.md`）。保留旧文是为了可追溯，但不要按它判断现状。
8. **双击不带参数**时依赖目录探测或目录选择框；放在游戏目录里最省事。
9. 启动日志/截图写在 exe 目录或 `--screenshot` 指定处；游戏目录只读，不写任何文件
   （`save/` 存档等由引擎 syscall 负责，目前是空实现）。

---

### 5d. 点 New Game 之后不要再冒出标题（2026-11-30 晚间更正，第 40 轮）

**先更正上一版这一节的诊断**：用户点完 New Game 又看到一屏带振假名的
`New Game / Continue / Album / Option / Exit`，上一版说"那是补丁脚本自己用文字
画的标题，HCB 里能搜到「はじめから」"——**这个结论是错的**。那一屏的五个项是
**外壳**自己加载的五张预渲染贴图（`title_start1`…`title_end1`，日志
`5/5 menu textures loaded`）；HCB 里搜 `New Game`/`Continue`/`Album`/`Option`/`Exit`
是 **0 条**，「はじめから」只出现在两句台词里（`pc=0x22970c`、`pc=0x392dcc`）。
从来没有"脚本自己的标题"。

真正的 bug 是两处时序（`src/platform/win32/main_win32.c`），实测日志
（`out/rep-skip.log`）里 `vm: started at pc=0x22f48` 出现了**两次**：

| 位置 | 问题 | 修法 |
|---|---|---|
| 标题菜单点击处理 | `--opening` 播放期间（厂商 logo + 淡入，脚本时间轴 3800 ms）标题的 logo/菜单 alpha 被强制为 0，**画面上没有菜单**，点击判定却仍然有效——玩家在 logo 期间随手一点，白场过渡就把 VM 拉起来了 | 加 `&& !opening_active`：开场期间点击不算数 |
| `fvp_openseq_done` 分支 | 无条件 `title_active = opts.title_menu ? 1 : 0`，VM 已经启动也照样把标题菜单浮回正文上 | 只有 `!title_done && !title_fade_active && !title_fade_started_vm && vm.steps == 0` 才重开，否则日志打印 `title menu off (story already started)` |
| New Game / Exit 被选中 | 标题可能被后续路径重新打开 | 置 `title_done`，标题从此只消费一次 |

**厂商 logo 与标题背景淡入来自 `--opening`**（外壳的开场序列：6 层、脚本时间轴
3800 ms，日志 `opening: script timeline (iroseka, 3800 ms)`），不是脚本画的——
不带 `--opening` 时会直接从标题开始，所以"没有 logo/淡入"是参数没开，不是功能丢了。

门禁：`tests/verify_title_once.py`（A：开场 3.2 s 内的点击不让 VM 启动；B：40 s 内
`vm: started` 恰好 1 次、`picked New Game` 1 次、正文出现且标题不回流）。

`--skip-to-story [MS]` 保留但**降级为调试用**：它在"VM 起来、还没有正文"时每 120 ms
注入一次合成点击，加速脚本自己的开场动画（五彩从启动到第一句正文约 7 s）；它**不再
"不上屏"**——那个行为是基于错误诊断加的，会把脚本真正的开场藏成静止画面。
验收启动器不再带这个参数。

配套的**验收启动器**（`src/platform/win32/play_launcher.c`，`make play` 构建
`bin/fvp-play.exe`）：双击即可玩，不用记命令行与环境变量。它读同名 `.ini`：

```ini
engine=<绝对路径>\bin\fvp.exe
game=C:\...\五彩斑斓的世界HD
script=iroseka.hcb
scale=1.875,1.6875          # 设成 FVP_TEXT_HD_SCALE（星空 2.4,1.8）
args=--opening --title-menu
```

本机成品：仓库根目录 `play-iroseka.exe` / `play-hoshimemo.exe`（`/play-*` 已进
`.gitignore`，只入库源码与 ini 格式说明）。

### 5c. `FVP_TEXT_HD_SCALE`：把脚本的逻辑字号换算成 HD 画布字号（2026-11-30）

原版是 720p 时代的脚本 + HD 适配层：脚本的 `TextSize(layer, w, h)` 给的是**逻辑**
像素（例如正文 39×19），HD 引擎乘逻辑→HD 因子后才落到 1920×1080 画布上（五彩斑斓
`fx=1.875 / fy=1.6875`、星空 `2.4 / 1.8`，与 `ref/title-enter.json` 里 exe 的 float32
常量同源）。我们过去直接拿 19 去挑字体图集（30/32/34/56/61）——没有 19 档 → 退回
内建 8×16 点阵，正文明显偏小（用户实测「字号太小」）。

`FVP_TEXT_HD_SCALE="1.875,1.6875"`（星空用 `2.4,1.8`）让 syscall 126 先把**高度**
乘以 fy（19×1.6875≈32，正好落在图集 32 档）：正文变成原版那种带描边的大字。
**只换算高度**：宽度是"格宽"，39×1.875=73 会撞 `TextSize` 的 64 上限、截断后反而变小。

默认不设 → 行为完全不变（冻结像素基线用的就是默认路径）。门禁：
`tests/verify_text_hd_scale.py`（默认 39×19 / 开关后 39×32 / 图元落点不变）。
`out/play-iroseka.bat`、`out/play-hoshimemo.bat` 已带好各自的因子。

### 5b. `--help` 怎么用（2026-11-30 修正）

以前 `--help` 把**完整**选项表塞进一个 MessageBox，内容比 1080p 屏幕还高，OK 按钮
被挤到屏幕外——用户只能按 Enter/Esc 关掉，等于看不到帮助。现在分两条路：

| 用法 | 行为 |
|---|---|
| `fvp.exe --help --console` | 把**完整**列表打到启动它的终端（PowerShell 里可直接看 / 重定向到文件）；stdout 是管道时按 UTF-8 写 |
| `fvp.exe --help`（双击场景） | 弹窗只放"用法 + 最常用 6 个开关"（十几行，一定放得下），并把完整列表写成 exe 目录下的 `fvp-help.txt`（UTF-8 BOM，记事本直接看） |
| `fvp.exe --version` | 只显示一行版本号 |

门禁：`tests/verify_win32_help.py`（A：`--help --console` 必须 ≥50 行且含关键选项；
B：`--help` 必须写出 `fvp-help.txt` 并停在弹窗）。

## 6. 验证方法（可复现）

```powershell
$env:PATH = "<w64devkit>\bin;$env:PATH"
cd fvp
mingw32-make -B win32
$game = "C:\Users\Mechrevo\Downloads\五彩斑斓的世界HD"

# 60 秒稳定性 + 汇总
.\bin\fvp.exe --game $game --run-seconds 60 --log run.log
# 看 run.log 末尾的 "=== win32 shell summary ==="

# 音频自检（听 440 Hz，同时日志里 submitted/completed 持续增长）
.\bin\fvp.exe --game $game --audio-tone 440 --run-seconds 5 --log tone.log

# 测试图案（渲染层未接 syscall 时验证窗口/输入/缩放）
mingw32-make -B win32 GFX_FORCE_STUB=1
.\bin\fvp.exe --game $game --screenshot canvas.bmp

# 带字体看台词
.\bin\fvp.exe --game $game --font out\c\gfx-font-32.bin --font out\c\gfx-font-30.bin `
              --font out\c\gfx-font-34.bin --run-seconds 6 --screenshot canvas.bmp
```

日志里值得关注的几行：

```
window: created 1920x1080 physical client (1280 x 720 logical, canvas 1920x1080, dpi 144, filter=0)
startup: script+vm+gfx+window ready in 131.2 ms
startup: first frame presented 140.6 ms after process start (render 4.37 ms, present 3.81 ms = fill 2.37 + stretch 1.24 + blit 0.00)
input: click edge at canvas (900,200), steps=41603
input: click consumed by InputGetDown at steps=43177
run            5.84 s, 351 frames (60.10 fps)
frame pacing   avg 16.62 ms, max 31.99 ms (target 16.67 ms)
gdi present    avg 3.55 ms, p95 9.00 ms, max 11.44 ms, slow(>20ms) 0
audio          ok=1 submitted=381 completed=378 underruns=0
exit           window/ESC
```

`perf: slow frame dt=...` 会在帧间隔 >30 ms 时单独打印，便于确认卡顿是不是壳造成的。

截图（本次验证产物）：

- `fvp/out/win32-window-0-idle.png` — 测试图案 + 窗口缩放 + 标题 FPS
- `fvp/out/win32-window-1-click.png` — 鼠标点击后准星移到画布 (900,200)
- `fvp/out/win32-window-2-fullscreen.png` — F11 全屏 2560×1600，16:9 画布上下留黑边
- `fvp/out/win32-real-canvas-text.png` — 真渲染层 + 文本桥 + 字体图集：对话框里是
  VM 实际打印的台词 `……羽根だ。`

---

## 7. 排错

| 现象 | 查什么 |
|---|---|
| 双击没反应/弹"找不到 .hcb" | 游戏目录里要有 `iroseka.hcb`；或命令行加 `--game` |
| 文本是方框/空白 | 没加载字体图集：加 `--font ...`，并确认字号 32/34/30 |
| 画面全黑 | 正常：syscall 层还没接 gfx setter（见限制 1）；用 `GFX_FORCE_STUB=1` 看测试图案 |
| 没有声音 | 引擎还没调用 `snd_play_*`；用 `--audio-tone 440` 验证设备通路 |
| 日志在哪 | 默认 `bin\fvp-win32.log`（exe 目录）；`--log` 可改 |
| 想接控制台看输出 | 加 `--console`（从控制台启动时有效） |
| `make win32` 没反应 | `bin\fvp.exe` 已是最新；改编译宏时用 `-B` |
| 全屏掉帧 | 用默认 `--filter nearest`；或让窗口尺寸与画布 1:1 |

## 存档/读档请求（Load 40 / SaveWrite 96）怎么走

`Load`/`SaveWrite` **本身不碰文件**（原版也只是置 `engine+0xfcb/fca` 两个标志 +
槽号）。本站照这个模型：VM 记录请求，**外壳**在执行帧里消费：

| 请求 | 外壳行为 |
|---|---|
| `SaveWrite(slot)` + 给了 `--save-template` | 用模板当底，把**当前画布缩略图**、脚本暂存的 3 条字符串（`SaveCreate`）、**当前时间**写进 `<game_dir>\save\sNNN.bin`；日志 `save: wrote slot N -> <路径>` |
| `SaveWrite(slot)` + 没给模板 | **拒绝写**：`save: slot N requested but --save-template was not given (refusing to invent a snapshot)`（槽尾语义未解，硬造只会写坏档） |
| `Load(slot)` | 只记日志：`load: slot N requested; snapshot restore is not implemented yet`（`docs/save-snapshot.md` §4） |

汇总行会多一句 `save/load … shell did N write(s), refused M load(s)`。

**实测**（2026-11-25，`out/savetest` 临时目录）：
`--debug-save-request 12 --save-template <真槽>` → 写出 616,572 B 的 `s012.bin`，
时间戳更新为当前时间、缩略图换成当前画面、尾段与模板一致（`work/probe_slot.exe` 可读懂）。
`--debug-save-request 7` 不带模板 → 只打拒绝日志、**不落任何文件**。
这条"不写坏档"的红线也进了多游戏门禁。

> **2026-11-25 行为变化**：`ESC` 不再直接退出窗口（`capture_nav` 常开）。游戏中按 ESC 打开游戏内菜单，退出请用菜单里的 `QUIT`；标题菜单里 ESC 仍然回退/关闭列表。
>
> **2026-11-26 补注**：这个 ESC 菜单是**外壳占位**（5 项文字，坐标自己定的）。原版
> 菜单由脚本自己画：系统菜单是 8 项 `sys_*`（图元 141..164、三态），确认框是 7 张
> `menu_*_mes` 问句图 + yes/no（图元 94 / 95..98），几何来自 HZC1 头的屏幕坐标。
> 结构冻结在 `ref/ingame-menu.json`，见 [ingame-menu.md](ingame-menu.md)。

### `--dump-text-prims`（2026-11-26，诊断正文位置）

每 500 ms 把当前**每个 type-5 文本图元**的 `id / tw（层号）/ xy / abs（父链累加）/ parent / alpha`
写进日志。用来把"正文画在哪"变成可复现的日志证据（渲染行为不变）。

序章实测（`iroseka.hcb`，22 s）：

```
textprim id=552 tw=8 xy=375,852 abs=375,852 parent=-1 alpha=0
textprim id=553 tw=9 xy=165,590 abs=165,590 parent=-1 alpha=0
```

整个 22 s 内只有这两个文本图元（都 alpha=0），**没有绑定 tw=0 的图元**。也就是说序章
画面上看到的叙述文字，在当前实现里是"未绑定窗口的版面表兜底"画出来的，不是任何图元
给的——这正好是下一步要查清的点（见 `docs/render-model.md` 的未定论一节）。

### `--auto-click MS`（2026-11-26，确定性推进对话）

每 MS 毫秒注入一次**合成点击边沿**，走的是和真实鼠标同一条路径
（`click_edges → click_armed → InputGetDown(31)` 轮询），因此和 `--no-input`
可以同时使用：画面只由程序状态决定，同时脚本能继续往下推进。

配合 `--dump-text-prims` 实测（`iroseka.hcb`，40 s，900 ms 一次点击）：

```
textprim id=551 tw=0  xy=1,1   alpha=255   ← 序章正文（可见）
textprim id=558 tw=10 xy=0,0   alpha=255   ← 第 10 层文本（可见）
textprim id=552 tw=8  xy=375,852 / 1,852   alpha=0
textprim id=553 tw=9  xy=165,590           alpha=0
```

也就是说：**点击推进后正文图元 551 真的被建出来了，但位置是 (1,1)**（不是版面表的
150,905）。这与"文本只经 type-5 图元上屏 + 图元坐标 = 父链和"的模型一致；剩下的
问题是**面板内部文字为什么居中**（见 `docs/render-model.md` 的新假设）。
