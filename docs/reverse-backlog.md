# 引擎静态分析：未结项清单（"静态分析做完"的定义）

> 以下内容由 DeepSeek 生成,不一定代表作者个人意愿

本文是**阶段 A（把静态分析做完）**的工作清单。每一项都必须以「地址 + 指令 + 结论」收口，
并落到 `docs/` / `ref/` / `scripts/` / `tests/` 里；追不到就保留 `?` 并写明下一个要读的地址。

## 0. 判定标准

**阶段 A 已完成（2026-12-06，第 483 轮）**：本清单 11 项全部关闭，收尾报告见
[phase-a-summary.md](phase-a-summary.md)（含 11 项结论/证据/门禁对照表、家底统计、遗留 ? 清单、
阶段 B 准入条件现状）。阶段 A 完成后按用户指令**暂停**，等明确指令再进入阶段 B。



"静态分析做完"= **interactive 闭环上已无未知**：

```
鼠标/键盘 → 输入位掩码(0x441680) → 脚本 test/InputGet* → 菜单命中(PrimHit)
        → 选中/确认(g101/g163) → 正文推进 → 回想/系统菜单 → 回到正文
```

这条链上任何一环若还有"不知道原版怎么算"的地方，就不算做完。
**不**要求把 exe 每个函数都读完（那既不可行也无必要），要求的是**闭环内无未知**。

## 1. 已完成（可引用，勿重复劳动）

| 主题 | 收口依据 |
|---|---|
| 输入对象与键→位表 | `0x43778A`（app+0x120）、`0x442490`（`int8[256]`，-1=无位）、`0x441610`（查询） |
| 键盘位号表（22 条）+ 鼠标位 + 派生位 | `ref/exe-key-bits.json` |
| 归一化与边沿 | `0x44169E/0x4416B1/0x4416BE`、`0x4416DA..0x4416E4`；`tests/test_inputbits.c` |
| `Input*` 11 条命令 ↔ 字段 | `0x437750/0x437890/0x437860/0x4378C0/0x4378F0/0x4376C0..720` |
| 时间源与"一帧" | `0x45d2ec`(timeGetTime)、`0x442651`(泵)、`0x4426C7`(Frame)、`0x43EE90`(渲染循环) |
| delta → 转场 alpha | `0x43713E..0x43717F`（600 ms） |
| 线程六命令 + 执行器 | `0x437AF0..0x437C77`、`0x445440`（每条指令后查 `+0x810`） |
| 指令分派表 40 项 | `0x4815E0`（启动登记 `0x4463E0..0x446566`）；`ref/exe-vm-opcodes.json` |
| 标题命中在脚本 | `0x59087`（采光标 + `PrimHit` 测 5 项）、`0x59F13`（悬停/选中刷新）、`g101` |
| 5 项矩形与项号 | `tests/verify_title_items.py`（1501/1508/1522/1529；1515 由脚本置空） |
| 点击 → 选中 → 正文 | `tests/verify_click_hit.py`、`tests/verify_click_to_story.py` |
| **每帧 UI 子系统 11 个** | `0x43F6A0..0x43F781`：alpha 补间(256×24)/逐帧动画(32×1040)/位置补间(4096×28,5 模式)/旋转(512×24)/缩放(512×28)/Z 补间(512×24)/口型帧动画(4×32)/图元脏标志扫描/雪×2；CTRL 命中 `0x43F6D6` 时 `0x43F6E7 neg` 倒放。证据 `ref/exe-ui-subsystems.json` + `tests/verify_ui_subsystems.py` |
| **正文推进的输入语义** | `0x3B216`(51,079 调用点)→`0x3AB0D`(677 条)：推进 = `InputGetDown` 位 2/8/10 或滚轮向下（`0x3AFAC..0x3AFD5`）→ `0x3B01B` 返回；CTRL 位 1 提前返回（`0x3ADEE`→`0x3D55C`）；UP 位 9/滚轮向上 = 开回想（`0x3AF81 call 0x3CD9C`）。证据 `ref/script-advance-bits.json` + `tests/verify_advance_bits.py` |
| 帧时钟（外壳模型） | `--frame-every` + `tests/verify_frame_clock.py`；桌面 `--wall-clock` + `tests/verify_wall_clock.py` |
| 媒体对象与脚本时钟无关 | 6 个 `timeGetTime` 消费点 = 自研 WINMM 播放对象（`quartz.dll` 0 次） |

## 2. 未结项（按闭环价值排序）

### A1 正文可读（M2）

| # | 未知 | 已知 | 下一步地址 |
|---|---|---|---|
| A1-1 | ~~正文里"推进一句"用哪个位/哪种边沿~~ **已关闭（第 473 轮）** | **推进 = `InputGetDown` 位 2（CONFIRM）/ 位 8（SPACE）/ 位 10（DOWN）的按下沿，或滚轮向下**（`0x3AFAC..0x3AFD5`，被 `g34 != true` 与 `PrimHit(52)` 两道闸门拦；光标在 prim 64 上时不走这条）；**本地返回** = `0x3AFFB g120` 为真 → `0x3B011 g123==false` → `0x3B01B jmp 0x3B16D`。另有 `0x3ADEE` 的位 1（CTRL）按下沿提前返回（`call 0x3D55C` 快捷栏高亮）。全脚本 `0x3B216` 有 51,079 个调用点 | 已落地：`ref/script-advance-bits.json`（61 条地址/指令断言）+ `scripts/extract-advance-bits.py` + `tests/verify_advance_bits.py`；遗留 `?` = 位 10 在运行期没能单独驱动推进（方向键先被标题/回想拿走），下一步读 `0x5AAEC` 读 `InputGetState` 位 9..12 的那几支 |
| A1-2 | ~~自动/跳过（`TextSkip(127)`）的输入条件~~ **已关闭（第 478 轮）** | 引擎：handler `0x43CDD0`（arg0 = 文字窗口 0..31、arg1 = mode 0..3）→ `tw+0x5D7`；消费端 `0x431084..0x4310AC`：mode bit0 → 掩码 `0x90`（鼠标左|RETURN）、bit1 → `0x60`（鼠标右|ESC），与按下边沿 `engine+0x43C` 相交 → `tw+0x5D8`（跳过闩锁），打字机 `0x4335BE` 消费后整行全显。脚本侧 4 个调用点：`0x39FE5 (0,3)`、`0x5BB0F (0,0)`（`g159` 门控）、`0x7100C`/`0x710FF`（`garr1345[arg1]`,0）。`g159` 由对话等待循环的滚轮向下置真（`0x3AFE7`）、`0x5BB13` 清零；`0x3A764` 的 setter 无调用点（死代码） | 已落地：`ref/exe-textskip.json`（13 exe 条 + 4 script 条）+ `scripts/extract-textskip.py` + `tests/verify_textskip.py`（运行期 13/13/13，无滚轮时 0/0/0）；剩 `0x4310B9` 之后 CTRL 状态机未逐条读 |
| A1-4 | ~~**命令返回值类型审计**（布尔类）~~ **已关闭（第 482 轮）** | `thread+0x814` = 返回 Variant 类型字节（0=false/null、1=bool、2=int、5=float、6=str），`+0x818` = 值；三个 `movb $0` 是线程状态复位（`0x441D7B/0x4447BF/0x444A10`）要排除。本作返回 bool 的命令**恰好 6 条**：`AudioState(3)` `DissolveWait(15)` `FlagGet(18)` `MotionMoveS2Test(56)` `PrimHit(76)` `TextPrint(123)`。本引擎：`PrimHit`（473 轮）、`AudioState`/`FlagGet`（482 轮）已改 `fvp_vm_make_bool`；`DissolveWait`/`MotionMoveS2Test` 早已分叉正确；`TextPrint` 未实现返回但脚本 48 个调用点 0 个读它 | 已落地：`ref/exe-command-returns.json`（25 条命令返回写点）+ `scripts/extract-exe-command-returns.py` + `tests/verify_command_returns.py`；剩 `?`：`*Test` 家族（44/47/59）的返回写法未逐个读 |
| A1-3 | ~~**桌面壳进正文**（`g163` 恒 0）~~ **已关闭（第 472 轮）** | **实际桌面壳早就进正文了**：`fvp.exe --wall-clock --click-xy 1600,530 --click-mask 0x10 --auto-click 120` 在 `step=1314600` 就把 `g163` 写成 **2000**（`FVP_DBG_GWATCH=163`）。此前"`g163` 恒 0"是**解析错误**：桌面 dump 是 `index type value` 三列，我按"第 2 列是值"读成了 type=0 | 已修：`scripts/read_globals.py` 统一解析 + `tests/verify_globals_format.py` 门禁 |

### A2 回想 / 系统菜单（M3）

| # | 未知 | 已知 | 下一步地址 |
|---|---|---|---|
| A2-1 | ~~`0x43F600` 的 11 个 UI 子系统语义~~ **已关闭（第 483 轮）** | 11 个对象全认出（附三十三）+ **命令→池对应也对上**（附三十六）：`MotionAlpha/Stop/Test`(42/43/44)→alpha `0x651E04`、`MotionAnim`(45..47)→frame `0x65380C`、`MotionMove`(48..50)→move `0x65BA54`、`MotionMoveR`(51..53)→rotate `0x679A5C`、`MotionMoveS2`(54..56)→scale `0x67CE64`、`MotionMoveZ`(57..59)→z `0x680A6C`、`LipAnim/LipSync`(38/39)→lip-sync `0x683E74`；判据是 handler 里 `add $池,%ecx` / `lea 池(%reg),%ecx`。子系统 #1（`0x42D3B0`/tick `0x42D330`）= 8 槽**矩形裁剪 alpha 贴图**，辅助 `0x429950`/`0x429700`（prim_alt→sprite→`0x4242E0/0x424340` blit→`0x437330` 刷新） | 已落地：`ref/exe-motion-pools.json` + `scripts/extract-exe-motion-pools.py` + `tests/verify_motion_pools.py`；剩 `?`：prim_alt`+0x20` 阈值、两个 blit 变体差别 |
| A2-2 | ~~回想滚轮的脚本差分（`g929`）~~ **已关闭（第 476 轮）** | `0x692E3`（405 条）由主循环 `0x68D79` 每帧调两次：`0x68DF3` 传 false = 按键、`0x68E72` 传 true = **滚轮累加**（`0x692EF g930` + `0x692F2 InputGetWheel` + `0x692F6 add` + `0x692F7 g930`）；每格 **120**（`0x6934C` / `0x693AC`）；`g930 > 0 ⇒ g921 += 1`（`0x6933A`），`g930 < 0 ⇒ g921 -= 1`（`0x6939A`），两侧都 `call 0x6977B` 重排 5 行 + `call 0x69CDC(2)`；`g921 ∈ [0, g920-5]`；向下到底两次（`g931/g932`）→ `0x693E8 ret2 9999` 关界面 | 已落地：`ref/script-backlog-wheel.json`（65 条断言）+ `scripts/extract-backlog-wheel.py` + `tests/verify_backlog_wheel.py`（运行期 -120/-240/-480 ⇒ g921 94/93/91、-120+120 ⇒ 95、pctrace 0x692F2 544 次/0x6939A 2 次） |
| A2-3 | ~~回想 5 行文本的几何来源~~ **已关闭（第 477 轮）** | 5 行 = 组 `2530..2534`，每组挂行底图 `2516..2520`（`0x69B9F`）、行文字 `2539..2543`（`0x699A0`，层 20..24，固定 `(582,40)`）、人名板 `2551..2555`（`0x69A3E`，graph 2507，`(100,20)`）；Y 表 `garr924[i] = 210×(4-i)`（`0x686AF`），经 `garr925`（`0x6977B`）应用到组（`0x69919`）⇒ **行距 210 px**；运行期 `--exe-cmp` 下组 y = 840/630/420/210/0 | 已落地：`ref/script-backlog-geometry.json`（49 条）+ `scripts/extract-backlog-geometry.py` + `tests/verify_backlog_geometry.py`；顺带量到 legacy 极性会让这 5 行叠在 y=0（0x25 极性坑） |

### A3 残留单点

| # | 未知 | 已知 | 下一步地址 |
|---|---|---|---|
| A3-1 | ~~`prim+0x0C` proxy 链是否真未被使用~~ **已关闭（第 481 轮）** | 字段口径彻底纠正：`prim+0x0A` = **父图元 id**（`PrimGroupIn` handler `0x43D6D0` → `0x43D678 mov %bx,0xa(%eax)`）、`+0x0E/+0x10` = 次/前兄弟、`+0x2A/+0x2C` = 首/末子、`+0x0C` = 当前图号；出组 `0x437301/0x43731E` 把父 id 写回 `0xFFFF`，兄弟位插入 `0x438E59`。链在本作被大量使用（`PrimGroupIn` 174 / `PrimHit` 211）⇒ 旧疑问"代理链未使用"不成立，真正不成立的是"把 +0x0C 当链"的读法 | 已落地：`ref/exe-prim-chain.json`（25 条）+ `scripts/extract-exe-prim-chain.py` + `tests/verify_prim_chain.py` |
| A3-2 | ~~`engine+0x651D64` 语义~~ **已关闭（第 481 轮）** | **退出组边界**：`PrimExitGroup`(72) handler `0x43B960` 在 `0x43B977 mov %eax,0x651d64(%ecx)` 写入（arg 0..0xFFF）；父链遍历 `0x43B8D0` 在 `0x43B90E cmp 0x651d64(%ecx),%ebx` 命中即停（另 `0x43B906` 父 id==0 也算边界），随后 `0x43B953 call 0x43B5F0` 用累积坐标做矩形命中 ⇒ 命中测试/补间只在组内累积偏移。读点还有 `0x42287D/0x422A09`（补间父链有效性） | 已落地同上；剩 `?`：`0x43B5F0` 矩形判定细节、`engine+0x651D64` 初值 |
| A3-3 | ~~**`g81` 的语义与写点**~~ **已关闭（第 480 轮）** | `g81` = **系统菜单确认框打开锁**：写点 2 个 —— `0x578D0` 置真（`0x577C8` 的 arg1==3 分支，前置防重入 `0x578BF..0x578C9`，随后 `0x24093(1,false)` 暂停 + `ExitMode(3)`）、`0x57F54` 清（关闭时，随后恢复 prim 93/137/94/95/96）；读点 3 个 —— `0x578BF` 防重入、`0x5974C` 标题循环跳过取输入（`0x59756 jmp 0x5973B`）、`0x5C0E6` 退出判定。动作分发 `0x577C8(arg1 1..7)` 配忙标志 `g1593..g1599`（arg1==3 → `g1595`） | 已落地：`ref/script-g81.json`（44 条）+ `scripts/extract-script-g81.py` + `tests/verify_g81.py`；剩 `?` 运行期：合成输入还没驱动环形菜单第 8 项 → 确认框 |
| A3-4 | ~~`0x4415A0` 四字段~~ **已关闭（第 479 轮）** | 正向 `0x4415A0`（`0x4415AF ScreenToClient` + `0x4415BE/B2` 乘 `app+0x60` 除 `app+0x68` + `0x4415D0/D5` 乘 `app+0x64` 除 `app+0x6C` + `0x4415E7/F0` 画布边界）与反向 `0x4417C0`（`0x4417CA/D3` 乘 `0x68` 除 `0x60` + `ClientToScreen 0x4417F3` + `SetCursorPos 0x441803`）互证 ⇒ **`app+0x60/0x64` = 画布尺寸、`app+0x68/0x6C` = 显示尺寸、`0x70/0x74` = 居中偏移**。设置点 `0x441951..0x44195E`（无缩放）与 `0x441A37..0x441AA3`（等比适配） | 已落地：`ref/exe-cursor-transform.json`（28 条）+ `scripts/extract-exe-cursor-transform.py` + `tests/verify_cursor_transform.py` + `tests/test_win32_mapping.c`（本壳映射单测）；剩 `?`：`0x70/0x74` 居中偏移在 Present 路径的消费者未读（原版两个映射函数都不减它） |

## 3. 阶段 B（重构引擎）的准入条件

阶段 B 开始前必须满足：

1. 上面 A1/A2/A3 全部有结论（或明确写"不改、原因 + 差距"）；
2. 全量 `run_all` 绿（0 failed），且**门禁版本**与仓库一致；
3. 冻结基线逐字节不变（`ref/ref-900k.txt`、`tests/original-baseline.json`、像素 289 px / PSNR 49.95 / SSIM 0.99971）；
4. `docs/` 里能说清"哪些是引擎语义、哪些是外壳模型"（当前清单：`--frame-every` 步/帧比例、
   `--wall-clock` 默认关、`--click-mask`/`--click-hold` 合成输入、`--primhit-all` 诊断、
   `--key-mask` 常量）。

## 4. 本轮（第 470 轮）新增的收口

- `FVP_DBG_GWATCH=<idx>`：盯单个全局量的每次写入（`src/vm.c` 的 `popglobal`）。
  桌面壳实测 `g101` 写了 29 次、1↔0 交替 ⇒ **桌面壳确实选中过**，
  上一轮"总以清空收尾"是**退出快照的采样假象**，已撤回。
- `g81` 写点定位：`0x578D0`（函数 `0x577C8`），细节见 A3-3。