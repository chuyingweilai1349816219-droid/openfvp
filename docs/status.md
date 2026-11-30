# 项目现状与差距总表（第 120 轮收尾）

> 本项目由 **6amm** 辅助 DeepSeek 完成，其中所有代码由 DeepSeek 生成。
> 赞助：<https://afdian.com/a/6ammm>
>
> 以下内容由 DeepSeek 生成,不一定代表作者个人意愿

这一页不是"功能介绍"，是**收尾时的对账**：现在到底到哪一步、每个数字怎么复核、
哪些是"没做"而不是"做坏了"。所有数字都能用本文末尾的命令重跑出来。

---

## 1. 一段话说清现状

引擎本体已经能**跑通两部目标作品**（`iroseka.hcb` / `Hoshimemo_HD.hcb`）：
脚本解释器与 Python 参考实现**逐字节一致**，渲染层与原版真值画面**平均差 5.4%**，
桌面外壳能开窗、能跑 60 fps、能存能读文件。没做到的是**"点进去像原版一样把游戏玩完"**：
读档只能"部分恢复"（原版存档里没有 pc/栈）、影片跳、设置项大多只读、
引擎侧 UI 只做了标题菜单与一个游戏内菜单。

| 维度 | 估计 | 依据 |
|---|---:|---|
| 引擎 / 运行时完整性 | **≈ 85–90%** | 148 条命令、40 个 opcode、资源/音频/存档/渲染全通；缺 WMV、LipSync、少数 UI 子系统 |
| 内容可玩度（能正常推进多少） | **≈ 55–65%** | 序章 + 正文可观看到逐字节级别；分支/存档恢复/菜单流程不完整 |
| "逐像素等于原版" | **部分** | 序章文本逐字节；标题画面实拍 mean_abs **13.79/255**（≈5.4%）；UI 字体协议已挖到并实现成开关 |

---

## 2. 七项目标的对账

| # | 目标 | 状态 | 证据 / 门禁 | 还差什么 |
|---|---|---|---|---|
| ① | 第二部作品兼容 | ✅ | `verify_multigame.py`：两作命令表 148 条逐条相同、VM 零修改跑出 164 行台词、桌面各出帧 | 第三部以后的作品没测过 |
| ② | 交互闭环 | 🟡 | 标题菜单 5 项（hover/点击/存档列表/白场过渡）、游戏内菜单 SAVE/LOAD/OPTION、`SaveWrite` 写真实槽 | `Load(40)` 只能"部分恢复"——存档里没有 pc/栈（`docs/save-snapshot.md` §4.6）；CG/回放/历史回溯界面没做 |
| ③ | 文本呈现 | 🟡 | `TextFont`(113) 属性、字体表模型、逐码点缺字回退、**原版 GDI 协议开关** | `TextShadowDist`/`Format`/`Function`/`Space` 仍是固定版式；`TextFormat` 的 d 参数（行首缩进）会动冻结基线，**需要授权才改** |
| ④ | 动画缓动 mode 1..5 | ✅ | `test_motion` 85 项：5 个 mode 的端点/中点/单调性/形态特征值 | 与实机动画曲线没有逐帧对照 |
| ⑤ | 语音 | 🟡 | 声道模型（BGM/BGM_ALT/VOICE/SE）、600 ms 交叉淡入、三级音量链 + 51 + 24 项单测 | LipSync 未在真实运行里观察到；语音 id 依赖存档层 |
| ⑥ | WMV 视频 | 🔴 | 只有 `Movie*` 跳过桩，画面不播 | 需要解码器（大项，独立于其它部分） |
| ⑦ | 跨平台 OS 抽象 | ✅ | `fvp_plat_*` seam + `bin/fvp-headless.exe` + `verify_headless.py` 门禁 | Android 外壳只有设计文档 |

---

## 3. 六个缺口的最新状态

> 这六条是 2026-11-25 中期列出的"离原版一模一样还差什么"。第 118–119 轮之后
> **⑥ 被降级**了：其中一半不再需要跑原版。

| 缺口 | 原判断 | 现状态 | 依据 |
|---|---|---|---|
| ① 文字管线（图集 vs GDI） | 需要原版对照 | 🟡 **已实现原版协议** | `ref/exe-gdi-params.json` 提取 + `tests/test_gdi_ggo.c` 28 项；`--glyph-original` 切换 |
| ② 缺原版帧语料 | 必须实拍 | 🔴 仍缺（等用户的原版日文版） | `docs/original-verification.md` §7 语料在 `out/`（不入库） |
| ③ 特效/叠加层参数 | 未知 | 🟡 部分已落地（背景叠加、菜单配色） | `docs/title-menu.md` §4.9 |
| ④ 存档无 pc/栈 → 不能续玩 | 硬限制 | 🔴 不变（可做"重放到台词"的近似） | `docs/save-snapshot.md` §4.6 |
| ⑤ WMV 影片 | 未实现 | 🔴 不变 | 同 ⑥ 目标 |
| ⑥ 原版 UI 一模一样 | "必须实拍逼近" | 🟢→🟡 **已拆成 A/B 两类**：A 类协议/常量已静态提取并冻结；B 类最终像素仍需实拍。且新线索：标题字的衬线体**不是** GDI 画的（全 exe 只有 1 个 `CreateFontA`，只能建 4 个日文非衬线族名）→ 更可能是**预渲染贴图** | `docs/original-verification.md` §8 |

---

## 4. 可复核的数字（全部能重跑）

| 指标 | 数值 |
|---|---|
| C 版 vs Python 参考（900k 步） | **6,496 字节 / 195 行**，sha256 `7f9837ffaf3b7b5759581c625698c9554e83f2cdbdeadf635dca6fc9c01b3ea2` |
| C 版 vs Python 参考（2M 步） | **15,378 字节 / 450 行**，sha256 `32d7d4e2dce4…` |
| 渲染层像素 | **289 px / 2,073,600 = 0.0139%**，PSNR 49.95 dB，SSIM 0.99971 |
| 标题画面 vs 原版实拍 | mean abs diff **13.79 / 255**（基线 13.93 + 1.5） |
| 原版绘制协议（静态提取） | `fdwCharSet = 0x80`、`GetGlyphOutlineA` 只用 `GGO_METRICS`/`GGO_BITMAP`、`MAT2` = 单位矩阵、字体名表 2 份 × 4 项 |
| 命令表 argc 实测对账 | 两部作品 **825 / 865** 个可判定调用点，**82 / 83** 条命令的 argc 被证实；仅 3 条已知表达式临时值异常（两作完全相同） |
| 抗锯齿 vs 原版协议（同字同字号） | 「日」@32：**54 / 1224 ≈ 4.4%** 的像素是原版根本不会产生的中间值 |
| `make check` | **34 组**单测全 PASS（`test_savetail` 49 项：槽尾动态字符串表位置随全局变量条数平移，含空表与真实槽） |
| `tests/run_all.py` | **76 步**（本轮加 `test_savetail` 后全 PASS；缺游戏数据时相关步 SKIP） |
| `scripts/check-docs.py` | PASS：**33 篇**文档，引用路径 0 缺失，DeepSeek 声明齐全 |
| 健壮性 | 27,300 次 HCB 变异（0 崩溃）、339 个资产畸形用例、43 个 VM 边界用例 |
| 读档续玩 step-1 | `--load-restart`：读槽文件（thumb 200×113/tail 584.9 KB）→ 场景复位（prim/motion/text）→ 重建 VM 从入口重启并保留 globals/flags；重启后脚本继续跑（40952 步、有文本）、画面非黑；槽尾快照段暂不应用 |
| 存档/读档引擎侧流程 | `Load(40)`/`SaveWrite(96)` handler、请求字段 `0xFCA/0xFCB/0xFCC`、每帧消费点、线程重启 `+0xFD9`、路径 `%s/save/s%03d.bin` 已冻结（`ref/exe-load-flow.json`）；`0x4344C0` 字段映射与场景选择仍未知 |
| 存档槽写/读顺序（2026-11-26，修正） | 写档序列化器 `0x43DE90..0x43E67B`（2,028 B）→ **31 段**；读档侧在 `0x43EE90` 内联、游标从偏移 7 开始 → **20 步**，两者段顺序一致，全部冻结进 `ref/exe-save-serialize.json`。数据侧 6 份真实存档实测：`tail[0:0x3068]` = **1549 条 × 8 字节每槽全局变量**（type 字节 ∈ 0..6）→ 32 个协程上下文 `0x3068..0x19408`（每项 0xB1D）→ **线程下标 `0x19408` + 非空条数 + 128 槽动态字符串表 `0x19410` 起** → 0x100×2 → u32 → **256 项表**（每项 12+12×count）→ 0x200×2 → 1B+16×9B → 调色板 0x400 → **走查无缺口直接落到台词历史环**；`tail+0x18 = 02` 是第 4 条全局变量的 type（旧文档的"1471 条 / 0x16610 / 协程快照紧贴 tail+0"已作废） |
| 文本渲染默认改图元驱动（本轮，2026-11-26） | 默认不再用“合成对话框 + 版面表”：绑到 `PrimSetText(86)` 文本图元的窗口按图元树顺序/绝对坐标画（alpha/draw 跟图元），**未绑定的窗口一律不画**（2026-11-26 用户要求 #3：默认路径不用版面表兜底） —— 修掉用户实机反馈的“正文页出现原版没有的标题”。旧路径完整保留为 `--text-fixed-layout`，`test_gfx` 显式钉住它，`verify_gfx` 289 px 等冻结数字不变；`test_textprims` 20→29 项 |
| 读档 step-2 第一段（本轮） | `--load-restart` 现在会把槽尾第 20 段**台词历史环**回灌进引擎（`src/savehist.c`：结构判据定位 + `fvp_savehist_apply`，对应 exe `0x43F25A` 的 count/pos + 100 条回填）；无窗口 `fvm --save-history` 可复现（s905 → `count=11/pos=10`、最新台词"　谁这样说道。"，编码自动判定 GBK/CP932）；单测 `test_savehist` 53 项、端到端门禁 `verify_load_restart` 新增 A/C 段；`count==100`（环写满）的候选如实拒收（判据不足） |
| 槽尾全局变量 + 动态字符串表定位（**2026-11-26 第三版**） | 全局变量数组 = **G1+G2 条**：槽尾写前 **G1 = 1549 条（0x3068）**、`save.bin` 写后 **G2 = 1471 条**（写档 `0x439743` 源 = 数组+G1×8）；`G1+G2 = 3020` = 脚本最大全局下标 3019 + 1。32 个协程上下文每项写盘 **0xB1D**（读档器 `0x445540` 逐段累加 = 2845）→ `0x163A0`，于是线程下标落在 `0x3068+0x163A0 = 0x19408`（旧文档的"标签 0x20"其实是线程下标 `0x20`，后面的表是 128 槽动态字符串表）。`src/savetail.c` 按 `0x163A0 + globals` 扫描定位并允许空表；新增/改写单测 `test_savetail` 与 `verify_exe_save_serialize.py` 的走查断言（6/6 落点与独立扫描的历史环记录起点一致）；256 项表补齐后走查**无缺口**，直接落到台词历史环；环固定 100 条 → 外字表（4 组/12 条/0x15a）→ 4096 项表首项 `graph/main_window_mask`（6/6 常量） |
| 台词历史（2026-11-26） | `HistorySet(26)` 0x43A5E0 / `HistoryGet(25)` 0x43A490 的判据、容器构造（**count 初值 = 1**，不是 0）、记录环（100 × 12B `{text0,text1,value}`）的写 0x437FA0 / 读 0x437EE0、读档回填全部冻结进 `ref/exe-history.json`；C 侧修掉"用 argc<1 当 null"的判据、`fvp_history_init` 改成 count=1，新增 VM 级用例（`test_history` 172→**202 项**）；6 份真实存档的槽尾历史环全部解析成功（s481 `count=1/pos=0`、s905 `count=11/pos=10`，最新一条台词 == 槽头台词）；**槽尾第 20 段 = 台词历史环**（旧文档误标"全局变量 + flag 位图"）；`begin` 的真实触发源仍列为未解 |
| 脚本开关（global3 / global236 / global232） | `global3` = 体验版布局开关：两作都只有 1 个写点且写 0 ⇒ 隐藏 1521/1522/1528/1529、trial 徽标、−81 px 分支都**不可达**；`global236`（五彩）/`global232`（星空）= 跳过动画开关（写 0/1 都有，读点 25/24）。`ref/script-globals.json` + 门禁 `verify_script_globals.py` |
| RS 分支变换 / 旋转角单位 | exe 0x42B21E：`final = T2 + S·(R·(图头−OP) + prim + accum)`，`T2 = 画面中心`；**渲染 1 角度单位 = 0.05°**（`a/3600·π`，7200 一圈；旧文档的 0.1° 已修正）。`ref/exe-rs-transform.json` + 门禁 `verify_exe_rs_transform.py` |
| 截图门禁确定性 | 新增 `--title-no-hover`：之前"静态标题帧"会随宿主鼠标停在菜单上变成 hover 变体，`verify_opening_render` 偶发 0.42 mean_abs 失败；三个渲染门禁现在都带这个开关 |
| 标题背景动画（两作都已接画面） | 星空 2000→1000/40000 ms（**40 s 后与静态帧逐字节 0 差**、~55 fps）；五彩四层 path A/B 缩放+旋转/25000 ms（动画中 vs 静态 mean_abs 20.96、1/4 分辨率合成 ~52 fps、相邻帧差 min 0.178/median 0.386/max 1.13） |
| 标题背景缩放/旋转（参数基线） | 五彩 4 层 258..261：缩放 1300/1600/2500/4000→900/800/800/800、旋转 15/25/55/125°→0°（25000 ms、mode 3），OP=(1200,675)；星空只有 258：2000→1000、40000 ms、**不旋转**。HZC1 头无旋转信息 |
| 标题进场（脚本时间轴） | 逐元素错开，**两作各一套**：五彩 logo 2000/菜单 2400（总 4000 ms）、星空 logo 1000/菜单 1400（总 3000 ms）；端到端：五彩 mean_abs 5.02、星空 3.31，两作进场结束后都与静态帧逐字节 0 差 |
| 开场 FAVORITE logo（脚本时间轴） | **3800 ms**（1200 淡入 + 2500 淡出 + 100 收尾，旧拟合值 5400 已作废）；六层/逐层 alpha/缩放/旋转/位移；**两作**端到端：五彩 淡出中 mean_abs 47.97、星空 32.34，两作结束帧都与静态标题帧**逐字节 0 差** |
| 游戏内菜单归属（2026-11-26，2026-11-27 更正） | **脚本画的，不是外壳**：命令表 148 条里带 `Menu` 的只有 `MenuMessSkip(41)`/`TitleMenu(141)`；exe 1,506 条 CP932 字符串里没有独立菜单标签。**系统菜单** = `0x54480..0x54A00` 的 8 项 `sys_*`（图元 141..164，三态），打开点 `0x5B596`（主循环 `InputGetState/Down` bit1）；**确认框** = `0x57300..0x57800` 的 7 张 `menu_*_mes` 提示图（是问句，不是菜单标签）+ yes/no 95..98 + 光标 137，开关 `global[1593..1599]`。几何全部来自 **HZC1 头 `0x18/0x1A`**（1920×1080 实机像素），脚本里这 8 项一条 `PrimSetXY` 都没有；门禁 `verify_ingame_menu.py` **84 项**；外壳 `--menu-at` 的 5 项文字菜单标注为占位 |
| 游戏内 UI 素材清单（2026-11-27，新） | 同一条载入包装 `0x2354B` 被用 **98 次**：`sys_` 44（8×3 环 + 3 侧窗 + 17 抓屏帧）、`fc_` 37（11 键 × 常态/高亮 + 4 额外态 + 11 帮助条；键全 40×40、两排交错 y=1010/1035）、`menu_` 14、`slf_` 3（全屏背景，图元 2500/2501，不经包装）。几何全部来自 HZC1 头 `0x18/0x1A`；`sys_cap_000..017` 在六个 `graph*` 包里都不存在 → 运行时抓屏、无素材矩形（门禁把"无矩形的必须是 `sys_cap_*`"钉成断言） |
| UI 几何的渲染语义（2026-11-27，新） | **绘制位置 = 图元坐标 + HZC1 头坐标**：`test_gfx_xform` 第 10 组 7 项钉住 —— prim(10,10)+头(40,25) → 墨迹 `(50,35)..(89,64)`、prim x=100 → `(140,35)`、直接 `gfx_draw_image_at` 不叠加头坐标。`bin/test_gfx_xform.exe` **95 passed** |
| 文本缩进（2026-11-27，新） | `TextFormat(118)` 的 arg4（`tw+0x5AC`，0..64）**就是行首缩进**：排版起点 `pen_x := 0x5AC`（`0x4337A9`）、逐字推进（`0x4247C4/DA`）、换行判据（`0x433011`）、换行后恢复行首值（`0x4330A8`）→ 每行都缩进。已实现在 `src/gfx.c`；`test_textprims` **43 项**（arg4=40 首个墨迹右移 40 px）；冻结基线 `ref/exe-text-layout.json` + 门禁 `verify_exe_text_layout.py`（15 项）。同轮确认 `TextSpace(128)` 的两个字段 `tw+0x5A8/0x5AA` **一个读点都没有**（只记录是对的）。像素基线 289 px 未变（该帧 fmt[3]=0） |
| 文本样式字段的死存储清单（2026-11-27，新） | `TextFormat`/`TextFunction`/`TextSpace` 共 12 个参数里**只有 arg4 被消费**：`tw+0x5A4/5A5/5A6/5A8/5AA/5AE/5B0/5B4` 各 2–3 个写点、**0 读点、0 读改写**（判据只看指令形状）。顺带修正 `exe-text-fields.json` 里 `0x5AE` 的宽度推断伪命中。冻结在 `ref/exe-text-layout.json` 的 `dead_fields`，门禁 `verify_exe_text_layout.py` **28 项** |
| `TextSkip`(127) 有消费者（2026-11-27，新） | `tw+0x5D7` 低两位各选一组输入掩码：bit0→`0x90`、bit1→`0x60`，与 `engine+0x43C` 求交，命中则 `tw+0x5D8=1`（`0x4310AC`）；`0x5D8` 在 `0x43110D`/`0x43111C`/`0x4335BE` 被读、三处被清。`0x42DB78` 是存档序列化（假读点）。命中后怎么跳未跟完 → **不改渲染行为**，只冻结 9 个站点 |
| 跨作品 UI 对账（2026-11-27，新） | 两作同一套命名：`sys_` 44（五彩）/35（星空，少 8 张 `_M` + `sys_window_title`）、`menu_` 14/14 **完全相同**、`fc_` 37/37 **完全相同**、`slf_` 3/4（星空多 `slf_prt_mask`）；载入点 98/90。8 个动作两作都是 `_1`/`_2` 齐备。`ref/ui-cross.json` + 门禁 `verify_ui_cross.py` **25 项** |
| 图元号跨作品同构（2026-11-27，新） | 89 个共有 UI 素材的图元号**逐个相同**（0 处不同）：环形项 `141+3k`/`142+3k`、确认框 93/94/137/95..98。星空只是少了第三态那张图，图元号空洞保留、不往前挤 → 按图元号索引 UI 的实现可跨作品复用 |
| UI 模块地址（2026-11-27，新） | 两作同构的两个模块、各 **1 个调用点**：环形装载器 `0x54520`/`0x6B8E1`（481/401 指令、44/35 素材、图元 141..421），确认框装载器 `0x57383`/`0x6E297`（345/324、**13/13** 素材、图元 93..137），入口 `0x54C68`/`0x577C8` 与 `0x6BEE4`/`0x6E6BA` 由唯一调用点反推。`ref/ui-modules.json` + 门禁 `verify_ui_modules.py` **50 项**。打开路径两作同构：环形入口各 **5** 个调用点（4 个由 `InputGetDown(31)` 掩码值 1 触发 + 1 个 `ControlPulse`），确认框入口各 **12** 个（0 个输入触发） |
| 输入掩码使用表（2026-11-27，新） | 脚本对 `InputGetDown(31)`/`InputGetState(34)` 只测 **11 个掩码值**（0/1/2/3/4/5/6/7/8/10/16，两作集合相同）：五彩 238 / 星空 225 个调用点；第 0 位（掩码 1）是主力（153 / 147），第 4 位两作各只 1 次。只用第 0..4 位，更高位无引用。`ref/input-bits.json` + 门禁 `verify_input_bits.py` **20 项**；术语统一为"掩码值 + 位号"（`mask=1` 是第 0 位） |
| 全量回归（2026-11-27，新） | 完整 `run_all.py --fast`（含 fuzz）：**104 passed / 0 failed / 1 skipped**（452.7 s）。两轮之前的 98/2 与 101/1 都是"门禁在断言旧行为/机器速度"：`verify_headless`、`verify_load_restart` 期望旧摘要与"文本 ≥1 行"（带 gfx 的外壳忠实卡在 prim 265，0 行才对）；`verify_title_bg_anim` 的 `fps ≥ 38` 把某次采样（~48 fps）的机器速度写死了，现改为 **`fps ≥ max(25, 0.5×静态 fps)`**（五彩四层 `max(15, 0.35×静态)`），同机同刻相对比较，实测星空 0.62、五彩 0.49 |
| ① 的卡点重定位（2026-11-27，新） | pctrace 显示带 gfx 的外壳空转在 **`0x59264..0x5928C`**、从未到 `0x592DF`：第一个卡点是 `DissolveWait(15)`，**不是** `MotionAlphaTest(265)`（后者在这段之后）。exe 的 DissolveWait（`0x437520`）对非空实参**不写返回值**（只写类型=1 / 置线程标志 `0x10`+`0x810=1`），所以循环出口取决于线程 temp 残留值（变体比较语义）；`--bool-type` 下卡点换到 `0x235C9`，印证这一判断。`ref/exe-dissolve.json` + 门禁 `verify_exe_dissolve.py` **26 项**（22 个 exe 站点 + 4 个脚本站点）。**调度器放行路径（`0x445440`）也不写返回值**：等待标志 `+0x808 bit4`、放行条件 `engine+0x10146C <= 1`、只清 bit4 与 `+0x810`；所以循环出口只能由变体比较（int vs bool 的 `eq`）决定 |
| UI 几何直读归档（2026-11-27，新） | 不解包、只读 44 字节 HZC1 头：五彩 81 / 星空 73 个矩形（两作都缺 17 张 `sys_cap_*`）。**五彩两条路径互证**（归档直读 vs 解包文件）81 条逐条相等。星空几何另成一档：8 个环形项 **125×125**、y 8..942 贴右，侧窗是两块**整高**面板（560/460×1080），命令条 55×50 + 197×16（lock 四态）+ 25×25。`ref/ui-rects.json` + 门禁 `verify_ui_rects.py` **29 项** |
| 菜单开关的写入方（2026-11-27，新） | 7 个开关共 **35 个写点 / 4 个函数**：`0x22F48` 初始化清 7 个 false、`0x25E93` 选项面板按选项号 47..53 写、`0x6CE71` 配置块把 `global[976..982]` 拷到 `1596/1597/1598/1593/1599/1595/1594`、`0x577C8` 菜单自身 7 true + 7 false。**选项号顺序 ≠ 菜单顺序**（47→第 4 项）；两条独立路径落点一致才冻结。`0x577C8` 那 14 个取反写回语义仍未定 |
| **VM 指令表与类型字节（2026-11-27，更正）** | 从 PE 字节重抄 40 条指令 + 三张 7×7 比较矩阵：派发点 `0x4454C7`（表基址 `0x4815E0`）；**`0x08` = pushfalse（`0x444940` 只写类型字节 0）、`0x09` = pushtrue（`0x444960` 只写 1）** —— 旧解码器把两个名字写反了，所有早期文档里的 `pushtrue` 实际指 `0x08`；`pushtemp`（`0x4449F0`）压栈后**清返回槽** `+0x814`；`jmpcond` 只看类型字节（`int 0` 也算真）；eq 表里 `true` 与除 null/动态串外的任何值判等。`ref/exe-vm-ops.json` + 生成器 `scripts/extract-exe-vm-ops.py` + 门禁 `verify_vm_ops.py`。四条字节语义放在 **`--faithful-ops`** 后面（默认关，冻结文本基线不变）；A/B：默认 195 行 6496 B（与 `ref-900k.txt` 逐字节一致）、`--faithful-ops` 184 行且内容不同 —— ① 的三个等待环（`DissolveWait` 查询、`MotionAlphaTest(35)`、`MotionMoveZTest(190)`）都过去了，但文本流差异要先逐段解释才能转默认 |
| ① 卡点的第三个环（2026-11-27，新） | 修掉前两个之后，pctrace 的热点换成 `0x3F297`：`pushint16 190; syscall 59 (MotionMoveZTest); pushtemp; pushtrue; eq; jmpcond` + `ThreadNext`，即 `while (MotionMoveZTest(190) == true) yield;`。原版 handler `0x43AE00` 查动作容器 `engine+0x680A6C`，把结果写成**类型字节** 1/0；没有容器时什么都不写（= false）。我们以前对 `59/145/62` 恒写 int 1（"当作还在跑"），于是这类等待环永远出不来 |
| eq 表 C 的 11 个谓词格（2026-11-27，新） | `~` 的根因：表 C（`0x481518`）的 17 项覆盖里 **11 项是"恒返回 1"的谓词**（`0x444F70`），不是三态比较器；旧代码用 `ok ? (c == 0) : 0` 把 `(0,0)` 当"未覆盖" → `eq(null,null)` 假（原版是真）→ 正文模板 `0x3A1CA` 的 `g226 == pushfalse` 判据走错支 → 每行多 `~`。新增 `fvp_pair_eq_faithful()` 逐格实现（`eq` 取布尔、`neq` 取反），三态比较器只留给 `0x24..0x27`。`ref/exe-vm-ops.json` 新增 `eq_table_c` 块。实测：默认 195 / `--faithful-ops` 184（带 `」`）/ `--cmp-matrix` 146 / `--faithful-ops --cmp-matrix` **193**，后两档 `」` 与 `~` 都没有 |
| 行尾 `」` 的因果（2026-11-27，新） | `--faithful-ops` 每行多一个 `」`：正文模板 `0x3A1F3..0x3A2B0` 拿 `pushfalse`（类型 0）当模式位，与 **int 0** 比较（`0x3A22B 10 fe 0c 00 22`），成立才 `g226 += "」"`（`0x3A2A2`）。exe 的 eq 矩阵里 `(type 0, type 2)` 未覆盖 → 恒假 → 原版不追加；我们的宽松 eq 把 null 当 0 → 相等 → 多一个 `」`。旁证：真实存档 s905 台词历史环 11 条都不带 `」`。新增只换比较的开关 `--cmp-matrix`（默认关）：四档 195 / 184 / 196 / 196 行，后两档 `」` 消失；单独开**不卡**（更正上一轮"卡在 `0x235C9`"的说法 —— 那是收窄前连带翻了 `0x24..0x27` 极性的构建，`0x235C9` 本身只是每帧清图元的例程）。（`~` 与 `[0] 0/1` 已在下一行修掉。）`ref/exe-vm-ops.json` 的 `text_template` 块 + 门禁 74 项钉住 |
| 忠实语义的剩余差异（2026-11-27，新） | 新增 `scripts/diff-text-baseline.py`：把两份 `--text-out` 逐行对齐并按**文本形状**分类（quote / tilde / null-text / nameplate / other），冻结成 `ref/text-delta-faithful.json`。当前 `--faithful-ops --cmp-matrix` 对 `ref/ref-900k.txt`：193 vs 195 行（净 **-2**）、**18** 个差异块、`quote`/`tilde` 各 **0**、`null-text` 18 块 + `nameplate` 17 块（1 块纯 null-text、17 块成对）。门禁 `tests/verify_text_delta.py` 10 项：块数/净行数/分类集合一变就红 |
| 第一处正文分歧（2026-11-27，新） | 新增 `scripts/trace-text-prints.py`：两遍都开 `FVP_DBG_TEXT`，按行号对齐 `TextPrint` 日志，只看 `(pc, layer, text)` 找第一处正文不同（只有栈槽类型不同的单独计数）。当前：`TextPrint` 195 vs 193 条，第一处分歧第 **33** 条、`pc=0x3A547`（layer 0）、默认 `g226` 是字符串而忠实语义下是 **int 0**（打出 `"0"`），另有 30 条只是类型不同。调用点 `0x3A52B..0x3A539` 的 8 个实参里没有任何文本 → 正文来自模板内部读的全局（`g1551 / g245 / g91`）。`ref/text-print-divergence.json` + 门禁 `tests/verify_text_divergence.py` 12 项 |
| 正文构建函数的实参（2026-11-27，新） | `FVP_DBG_CALL=1`（目标为 `0x3A11F` 时打印栈顶 4 个实参）实测：arg1 = 正文（两种语义下都是字符串）、arg2/3/4 = 调用方压的 op 0x08 哨兵（默认下是 bool、`--faithful-ops` 下是 null）。调用链：脚本 `0x7E07B` 起的一批调用点 → `0x3A2EE`（4 实参转发）→ `0x3A11F`（`initstack 4|0`）。顺带钉住 `add` 兜底 `0x444C36`：其余类型对（含 null + 字符串）写类型字节 0 → 结果是 **null** 不是 int 0；本站仍返回 int 0，因为改成 null 会让忠实语义从 193 行掉到 128 行（null 顺着 add 链传播），病根在上游 g226 为空。`ref/exe-vm-ops.json` 的 `text_builder` 块 + 门禁 83 项 |
| 序章的 118 个正文调用点（2026-11-27，新） | `FVP_DBG_CALL=1` 日志按 `from=` 去重：**118 个脚本站点**，范围 `0x7E810..0x80512`，每个站点各调一次（236 次 = 118 站点 + 118 次转发器内部）。形状统一：`pushstring <正文>; pushfalse ×3; call 0x3A2EE`。静态扫字节会命中数据段里的 5 万多个同形序列，只有运行时日志可信。顺带排除一假设：构建器里 `0x3A208..0x3A215` 那条「填内容」分支一次都没执行（栈深打印零命中），所以 g226 的内容只能来自前缀分支。`ref/text-builder-calls.json` + 门禁 `tests/verify_text_builder_calls.py` 11 项 |
| 窗口渲染：刷新正常、标题图元缺纹理（2026-11-27 第三次更正） | `--opening --shot-every 1500` 抓的帧**前两帧不同**（`48331CDB33` / `F42AE0A4BA`），随后稳定为 `2415FDB5C9` —— 所以**呈现循环是刷新的**，静止只是标题背景本来就不动。之前"屏幕不刷新"的判断作废。`--dump-prims` 现在多一列 `tex=WxH name=…`：标题阶段的 135 个图元里，`265 / 277 / 278 / 552 / 553 / 291 / 767` 等 **`tex=-`（纹理没加载）**，其中 265 正是 ① 里提到的批次动画图元。另外父组修复已生效：`265/277/278/553/767` 现在都是 `parent=0`。下一步：查这些图元的 graph 槽为什么没有纹理（名字解析错？包路径错？还是脚本还没加载） |
| 图元树 + `--dump-prims`（2026-11-27，新） | 窗口构建新增 `--dump-prims`：退出时把"活着"的图元打一行一条（id/type/draw/alpha/parent/xy/wh/graph/tw/z），底层是 `gfx_debug_dump_prims()`。实测标题画面 135 个图元，改动前**绝大部分 `parent=-1`**（不在任何组里）；而 `gfx_prim_hit` 的判据（照原版 `0x43B904`/`0x43B8FB`）要求父链走到 prim 0，`parent<0` 直接判未命中。已把新建图元的默认父改成**根组 0**（0 号自己仍是 -1），只剩 `PrimGroupOut(75)` 摘出去的 1 个（250）。像素基线不变（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971，`verify_gfx` PASS）。门禁 `tests/verify_prim_tree.py` 6 项。注意：这一改**没有**让标题点得进去 —— 日志显示 `prim hit 0 call(s)`，脚本在这个标题循环里根本不调 PrimHit，所以卡点不在命中判定 |
| 窗口也能开语义开关了 + ① 的卡点复核（2026-11-27，新） | 外壳以前**没有** `--faithful-ops` / `--cmp-matrix` / `--bool-type` 三个开关（只有 `fvm` 有），所以窗口永远跑历史语义。现在三个都接上并写日志 `semantics: faithful_ops=… cmp_matrix=… bool_type=…`。用 `FVP_TRACE_CIDS=1` 对账：`fvm` 400k 步到达 **84** 条命令，窗口只到 **60** 条，最后一条新命令是 `44 MotionAlphaTest`（step≈29800）—— 之后再无新命令，开着 `--faithful-ops --cmp-matrix` 也一样。结合 `--dump-prims`：图元 **265 的 graph 槽从来没被加载过**（`tex=-`），所以那个动作永远不会"跑起来/跑完"，等待环原地打转 —— 这与 ① 的描述完全吻合：批次动画只覆盖 250/252..261，265 没被覆盖 |
| ① 的两个真卡点（2026-11-27，新） | 用 `FVP_MOTION_TEST_INVERT=1` 把 `*Test` 的返回值翻成 0，窗口立刻从 **60** 条命令推进到 **82** 条 —— 证明卡的就是动作测试等待环。再打开 `FVP_DEBUG_MOTION=1`，看到两个具体缺陷：① 脚本对 `MotionAlpha(42, 252, 0→255, 1200ms)` 只发了一次，但探测时 **`table=0`**（补间根本没进表）；② `now_ms` **冻结在 384 ms** —— 说明 VM 自旋期间帧循环没有推进（帧不产出，`gfx_motion_advance` 就不走）。所以 ① 不是"265 没纹理"这么简单：是**动作没登记 + 帧不推进**两件事。`FVP_DBG_MOTION=1` 留在 `motion.c`（默认关），下次直接看这两项 |
| ① 的动作等待环已修（2026-11-27，新） | 根因：补间引擎默认关（外壳 `--motion`）时，`Motion*` handler 只把值**直接落位、不登记记录** → 脚本发完 `MotionAlpha(42,252,0→255,1200ms)` 后的 `while (MotionAlphaTest(252) == 1) yield;`（pc `0x5834A`）恒收到 0，空转 2 万多次。修法两条：① 关补间时**仍然登记记录**（值照旧直接落位）；② `fvp_motion_test` 只在"活跃（没跑完）"时答 1（对应原版 `0x422990` 查的 `+0x4` 活跃标志）。效果：窗口命令覆盖 **60 → 63**，`44` 之后继续出现 `4/0/1`（越过等待环）。像素基线不变（289 px / 0.0139%），`make check` 34 组 0 failed。门禁 `tests/verify_motion_wait.py`（4 项）|
| ① 的下一层：`eq(0, pushtrue)` 判错（2026-11-27，新） | 动作等待环修好之后，窗口**第一次走到故事区 `0x592xx`**，撞上的正是 ① 描述的那个环：`0x592D4` 判 `g236`（跳过动画开关）→ `0x592DF pushint16 265; syscall 44 (MotionAlphaTest); pushtemp; pushtrue; eq; jmpcond`。`MotionAlphaTest(265)` 我们答 **0**（265 确实没有动作记录 —— 批次动画只覆盖 250..257，实测 `sys 42` 的 prim 参数只有 250/252/253/254/255/256/257），但 `eq(0, pushtrue)` 在**默认（旧）语义**下为**真**：因为旧语义里 op `0x09` 压的是 **null**，而 `eq(int 0, null)` 按数值比较得 0==0 → 真 → 循环不退出（实测空转 32103 次）。开 `--faithful-ops`（0x09 压 bool）这一格就对了，但整条链太脆：窗口只到 **6** 条命令就停。所以下一步不是"打开忠实语义"，而是**只把这一格修对**（int 与 pushtrue 常量比较时不应把 null 当 0）|
| **① 通了：窗口画出正文图元（2026-11-27，第 326 轮）** | 三处"为迁就基线而写反"的语义按 exe 字节改正（`0x08`→null、`0x09`→bool、`*Test`→bool/null、`DissolveWait` 状态 0 不写返回槽），并且**把帧/栈模型按字节重写成原版的单一栈**（`call 0x4458c0` / `initstack 0x445890→0x444580` / `pushstack 0x445c20` / `copystack 0x445e00` / `pushtop 0x444980` / 返回 `0x444660`，全部 `base + (int8)偏移`）。冻结文本基线 `ref/ref-900k.txt` **逐字节不变**；窗口 `--title-menu --pick 0` 从 63 条命令 / 0 行文本 → **85 条命令 / 13 行文本**，`prim 551 type=5 alpha=255 xy=461,435 tw=0` 正是用户指定的浮游旁白原点 (461.25, 435.375)。诚实负面：屏幕上仍只画出一个 `」`（文本窗口 0 的缓冲区内容还不对），背景仍是暗转层 `graph/EF_e08`、没有 CG，`--dump-text-prims` 报 1 drawn / 3 bound。证据与约束见 CHANGELOG 一百三十四续、`docs/vm-commands.md` §2.1 |
| **帧/栈模型双口径（2026-11-27，第 327 轮）** | 更正 134 续：那次「基线不变」是 `make headless` 没重建 `bin/fvm.exe`、比了旧二进制造成的（真值：`5c9ceb9` 默认 0 行）。现在 exe 的单一栈模型（`0x44473D`：`sp = 标记槽 - A`）与 Python 参考实现的数组模型**并存**：`fvm` 默认旧口径（900k 逐字节命中 `ref-900k.txt`），窗口/`--exe-frames` 走 exe 口径（headless 32 行、窗口 9–13 行正文）。`compare.py` 现在拒绝比较过期二进制；新门禁 `verify_exe_frames.py`。已知负面：`--exe-frames --cmp-matrix` 卡住（0 行）、`」` 只在 exe 口径且不开 cmp-matrix 时出现、读档重启在 exe 口径下 0 行 |
| **外字黑底（2026-11-27，第 328 轮）** | HZC1 `fmt=4` 是**掩码**不是灰阶图：值 0 = 无 ink（必须透明）、1 = 字形。旧解码 `v*255` + `alpha=255` 把整块黑底当不透明贴上画面（用户报的"正文黑底水滴/汗/怒"）。全 1112 个素材里只有 **12** 个是 fmt-4，全是 `gaiji_*`（`0705..0716`，102/156/234 三档）；`main_window_mask` 是 fmt=1，不受影响。修完像素基线仍 **289 px / PSNR 49.95**（那一帧无 fmt-4 素材）、文本基线逐字节 PASS；新门禁 `verify_gaiji_mask.py`（逐像素对账，缺本地 `extract/graph/` 时 SKIP）。诚实负面：字形颜色/合成未定论 —— 掩码现在解成不透明白，而原版若走加算（`0x425534`：`blend==1 → DESTBLEND=ONE`）应是发光；脚本首次 `PrimSetBlend(78)` 在 691173 步、外字在 13567 步就出现，说明这批图元从未设过 blend |
| **eq 表 C 的 null 行/列补进默认模型（2026-11-27，第 330 轮）** | 表 C 里 (0,0) 是「恒返回 1」的谓词，(0,x)/(x,0) **全部未覆盖** → 落默认 helper `0x444F50` = 假。默认模型以前把 null 当数值 0 比，于是 `eq(pushfalse, int 0)` 判真，正文模板`0x3A22B` 的模式位因此多追加一个 `」`。现在只补这一条（不动整张矩阵）：900k 步文本 **195 → 353 行 / 6496 → 11515 B**，冻结基线仍是**字节前缀**（前 6496 B 一字不差），353 行里 `」` 0 个、在 HCB 里找不到的 0 行。`compare.py` 新增「反向前缀」判据；`verify_frame_slots` / `verify_exe_frames` / `verify_vm_ops` / `verify_threads` / `verify_multigame` 的「逐字节相同」改成「前缀」。诚实负面：**窗口**那条路的 `」` 当时还在。**第 334 轮更正**：那不是「实参槽被改写成 int 0」——写它的是模板**自己的序言**（`0x3A122..0x3A12D`：`arg4 == null` → `arg4 = int 0`），所以 `int 0` 是脚本的既定行为；`」` 的真正门是 `0x3A28D` 的 `pushglobal 222; pushint8 1; 0x25`，见下一行 |
| **正文模板的判据链 + `--null-unset`（2026-11-29，第 334 轮）** | `0x3A11F`（`initstack 4,0`）的实参布局按 `sp = 标记槽 - A` 定死：arg1=正文 `base-5`、arg2=名牌 `base-4`、arg3 `base-3`、arg4=引号模式 `base-2`；序言两处改写是脚本自己做的（arg4 null→`int 0`；`g814==1` → arg3=`int 1`），**没有槽被外部改写**。`g222` 是行样式：0=旁白（前缀 `　`，`0x3A1D8`）/ 1=台词（前缀 `「`，`0x3A235`）/ ≥2=`~　`（`0x3A1E5`）。行尾 `」` 的门是 `0x3A28D` 的 `g222 0x25 1`：exe 的 `0x25` = `a>=b`，旁白（g222=0）→ 假 → 跳过；台词（g222=1）→ 真 → 追加。我们默认极性是 `a<=b` → 旁白也追加 → 用户看到的 `」`（默认回归口径因为 `pushstack 254` 读到别的槽、arg4≠0，同一段不追加，353 行 0 个 `」`）。另修：未赋值 global 应读 **null**（exe 的 Variant 全局数组零初始化 = type 0），新增 `--null-unset`（窗口默认开）：`--exe-frames` 34 行→33 行，2 行 `[0] 0` 幽灵行去掉 1 行（`0x3A6D8`），其余逐字节不变，冻结基线仍是前缀。诚实负面：剩下那行（`0x3A547`，g222=99）根因是同一个 `0x25`；当时 `--exe-cmp` 还不能当默认（第一处 pctrace 分叉在 `0x6D84C`），**第 335 轮已查明那是无害的清数组循环，真正的卡点是 `MotionMoveZTest` 恒 1，见下一行**。细节见 `docs/text-template.md`、门禁 `tests/verify_null_unset.py` |
| **正文 `」` 修掉 = `MotionMoveZTest` 恒 1 的等待环（2026-11-29，第 335 轮）** | 上一轮说"`--exe-cmp` 不能当默认，第一处分叉在 `0x6D84C`"——那个清数组循环是**无害的**。真正卡住的是脚本的"等动作"例程 `0x4ECB0..0x4ED5B`：四段 `for (i=100; i<=131; i++)`，每段 `syscall 50/59/53/56` 问"还在跑吗"，还在跑就 `call 145447`（等一帧）再重测同一格。我们的 `MotionMoveZTest`(59) / `V3DMotionTest`(145) 在非 `--faithful-ops` 时是**恒返回 int 1**（历史行为），于是 exe 极性下故事线程永远出不去（summary 里 `thread 0 ... pc=0x4ECDA`）。现在历史行为只留给 `legacy_frames`，exe 口径走真实查询。结果：`--exe-frames` 900k 步 34 → **250 行 / 8158 B**；`--exe-frames --exe-cmp` **115 行**；再加 `--null-unset` **124 行 / 0 幽灵行**（比上一条多走 10 行真实内容，删掉那行 `[0] 0` 后是逐字节前缀）。**窗口默认改成 exe 极性**（`--legacy-frames` 切回）：25 s 内 **13 条 `text:` / 0 行带 `」` / 0 行幽灵 / 5/5 菜单纹理（含 Album）**，改前是 15 条里 11–12 行带 `」`。门禁重钉：`verify_exe_frames`（250 行 / 8158 B）、`verify_null_unset`（115→124、前缀性质）。诚实边界：headless `fvm` 默认仍是 legacy 口径（冻结基线），要看窗口语义要同时给 `--exe-frames --exe-cmp --null-unset` |
| **标题页 Album 缺项 = `0x25` 极性（2026-11-27，第 331 轮）** | 用户看到的「4 项 vs 5 项」不是两套 UI：album 分支的门是 `0x587BB..0x587CB` 的 `pushglobal 3; pushint8 1; le; jmpcond → 加载 title_album*`，`global3` 恒 0。exe 的 `0x25` 是「表 A + sete」= `!(a<b)` = **a>=b** → `0 >= 1` 假 → 跳转 → 加载 Album；我们的默认路径把它写成 `le`（`a<=b`）→ 不跳 → Album 整组 `tex=-`。新增开关 `--exe-cmp`（`vm.exe_polarity`）。第 335 轮起**窗口默认开**（`--legacy-frames` 时关）：旧极性能跑通只是因为 `MotionMoveZTest` 恒 1 把等待环卡住了，那个 bug 修掉后 exe 极性才走得通（见上一行） |
| **`PrimGroupIn` 父子链冻结；正文右下角白块锁定（2026-11-29，第 343 轮）** | 用户报的"正文 CG 右下角白色矩形"逐 sprite 打点后定位到 `sprite prim=493 name=graph/EF_e08 x=1645 y=895 w=1920 h=1080`：1920×1080 的转场层被父链 `493→777→5` 带到 (1645,895)，只剩左上角露在画面里。父链是脚本自己挂的（`PrimGroupIn` 轨迹 `('777','5')`/`('493','777')` 各 1 次），问题在"挂上之后我们怎么解释"。本轮把 `0x43D640`（引擎）与 `0x43D6D0`（syscall 包装）读成 `ref/exe-prim-group.json` + `tests/verify_exe_prim_group.py`（21 条指令）：脚本顺序是 `PrimGroupIn(child, parent)`；引擎写 `0x0A` 父 / `0x0E,0x10` 前后兄弟 / `0x2A,0x2C` 首末子 / `0x06` bit6 重画位；**不写 `0x04`（type）**、**不写 `0x0C`（绘制派发 0x438AB0 读的父链）**。我们的 `gfx_prim_group_in()` 既建父子链又把父图元强改 `type=1`、渲染端还用同一条链累加坐标 —— 这是白块的直接可疑点（门禁里如实记录这条差异，修掉后要翻成"没有它"）。诚实负面：`0x0C` 由谁写、脚本组是否参与绘制坐标累加仍无定论，本轮**不改渲染器**；尝试直接跑原版做像素对照失败（直接启动 10 s 退出；`_StartGameZH.bat` 能拉起窗口但十几秒后同样退出、无日志无崩溃记录），所以结论仍只来自 exe 字节。**续查（同一轮）**：`PrimGroupIn` 开头 `0x43D64C` 会 `call 0x439BF0(parent, 1)`，而 `0x439BF0` 是"改 type"：`0x439C39` 写 `prim+0x04 = newType`、`0x439C40..0x439C5A` 在 newType==1 时把 `0x2A/0x2C` 清空并把 **x/y 归零**、`0x439C65` 清 `0x0C`；我们的 `gfx_prim_group_in()` 只改 `type=1`、**不归零** —— 这就是 `prim 5` 的 (1645,895) 留下来的原因（下一轮把 `0x439BF0` 冻结进 `ref/` 再改）。另：`EF_e08` 从 `graph.bin` 索引 554 取出是 **fmt=1 BGRA32 1920x1080、RGB 恒 (255,255,255)** 的全屏白闪层，不是 CG。排除项：`--motion` 开着白块仍在（`out/w16motion.png`），不是"淡出没跑"；按用户 2026-11-29 说明，OP/ED 是**开场/结尾两段影片（WMV）**，影片解码暂缓，标题/开场动画时序仍在范围内 |
| **白块的时序闭环 + 归零实验（2026-11-29，第 345 轮）** | 给调试层加共享 `seq` 后同轨迹对比：`prim 5` 的 `PrimSetXY(5,1645,895)` 在 **seq 27**，第一次 `PrimGroupIn(*,5)` 在 **seq 4771**（`0x439BF0(5,1)` 在这一刻按 exe 语义把 x/y 归零），正文挂层 `493→777→5` 在 **seq 5405/5406** —— 顺序明确：设坐标远早于转组，所以正文时刻 `prim 5` 在 exe 里应是 (0,0)，我们的"不归零"就是白块的直接原因。又抓了 `prim 493` 的全部字段写入：`z=1000 type=4 graph=493 op1=540`、**`blend=1`（加算）**；`EF_e08` 的 alpha 四角≈230、中心 0，本来是柔光层而非硬方块。对照实验（只在 `out/dbgsrc` 调试副本里按 `0x439BF0` 补归零）：白块从右下角**搬到整屏**、顶部露出 101 px 黑边（`out/w16zero.png`）——原因不是归零错，而是背景 `BG063_000`（2400×1350，`prim 12 y=236`，按 oversized 居中算出 y=101）本来就没盖满顶部。结论：归零该补，但必须先解决背景落点，否则只是把一次截图换成另一次。本轮**未改生产代码** |
| **顶部黑边一直存在；居中规则待证伪（2026-11-29，第 346 轮）** | 更正上一轮"补归零后顶部露出 101 px 黑边"的读法：四帧重新采样（`out/shot_15000.bmp`/`out/w16.bmp`/`out/w16zero.bmp`/`out/w16motion.bmp`）证明**生产帧本来就有这条黑边**（(5,5)/(100,100)/(960,5) 全是 (0,0,0)），归零只是把白层铺满、把黑边照亮（灰 178 = 白 229 加算到黑底）。算术可算：`BG063_000` 2400×1350、`prim 12 y=236`，按 `render_sprite()` 的 bg 分支 `y=(1080−1350)/2+236=101`，所以 `y∈[0,101)` 没有背景。关键负面：`docs/c-gfx.md` §3.1 的三锚点（char/bg/ui）是参考实现 render.py 的版式，**不是 exe 常量**；exe 的精灵落点 `0x42AE40` 只做"surface 子矩形 + 调用方 (x,y) + prim w/h/OP"，函数体里没有 1920/1080 常量、也没有 `(W−w)/2` 居中算式 —— 所以"超尺寸图先居中"目前只有"画面看起来满屏"一条理由，属于待证伪的拟合规则。下一轮读 `0x42AE40` 的 dest 矩形算式（surface `0x508/0x510..0x51A` 与 prim `0x18..0x22`）后再决定改背景落点还是改居中规则 |
| **上屏函数 `0x42AE40` 冻结：只裁剪、不居中（2026-11-29，第 347 轮）** | 新增 `ref/exe-sprite-blit.json`（`scripts/extract-exe-sprite-blit.py`，18 条关键指令）+ `tests/verify_exe_sprite_blit.py`（已登记 run_all）。签名 `0x42AE40(this=ecx, x, y, prim, surface)`、`ret $0x10`；`0x42AE4D/0x42AE61` 取 surface/prim，`0x42AE50` 判 surface 内容标志、`0x42AE64` 判 prim alpha，`0x42AEC8/0x42AF08` 按 prim `0x06` 的 bit0（WH 写过）/bit1（OP 写过）选源矩形，`0x42AF30` 用 surface `0x518/0x51a` 当兜底偏移，`0x42AF55..0x42AFD6` **只做画布裁剪**。结论：dest 就是调用方给的 (x,y)，函数体里没有 `(1920-w)/2`、没有 1920/1080 常量 → `docs/c-gfx.md` §3.1 的"超尺寸图先居中"**确认是我们的拟合规则**，已标成待证伪；它与顶部 101 px 黑边是同一件事（`BG063_000` 2400×1350 + `prim 12 y=236` → 居中落点 101）。门禁第 4 节交叉核对"`render_sprite()` 仍有我们的居中分支 + 文档已标待证伪"，规则一旦替换成 exe 版本门禁会变红提醒重钉 |
| **全 exe 只有一处写 `prim+0x0C`，且是清成 `0xFFFF`（2026-11-29，第 348 轮）** | `0x438AB0` 的上溯分支读 `prim+0x0C` 当绘制父链。本轮把 `work/iroseka_HD.asm` 里所有写 `+0xc` 的指令（593 条）列出，回看前 160 条找图元表基址 `0x61DD64`/`0x61DD74`：只有 **`0x439C65 mov %ax,0xc(%esi)`** 命中，而它在 `0x439BF0`（`prim_set_type`）收尾、`ax=0xFFFF`，是**清空**不是写父 id。若成立，上溯分支永不触发、叶子图元只画在组迭代传下来的 `(x_in,y_in)` 上（叶子自身 x/y 不参与），这正好解释 `0x42AE40` 的 dest 直接用调用方坐标；那么 `BG063_000` 的 `prim 12 y=236` 不该生效、背景应从 (0,0) 铺满，文本 (461,435) 则来自文本窗口自己的 `tw+0x5E8/0x5EA` / surface `0x518/0x51a`。诚实边界：图元基址也可能经 `0x481368 → engine` 装进寄存器，字面回看会漏，所以本轮**只记录可复核的负面结果、不改渲染器**；下一轮用"叶子不叠加自身 x/y"的调试实验证伪/证真 |
| **exe 落点语义落地：右下白块 + 顶部黑边同时消失（2026-11-29，第 349 轮）** | 新增 `Gfx.exe_leaf` 开关（默认关；窗口默认开、`--legacy-frames` 关）：①`render_sprite()` 在 `exe_leaf && parent>=0` 时**不叠加自身 x/y**（依据 `ref/exe-sprite-blit.json`：`0x42AE40` 的 dest 只有调用方 (x,y) + 裁剪）；②超尺寸分支在 `exe_leaf` 时**不居中、1:1 画在 (x,y)**；③`gfx_prim_group_in()` 在父图元当时不是 type 1 时按 `0x439BF0` 把 x/y 归零。16 s 同场景实测：右下硬边白块**消失**、顶部 101 px 黑边**消失**、正文仍在 (461,435)（`out/w16exe.png` 对比 `out/w16.png`）。旧口径（居中 + 父链求和）保留给 `fvm`/headless/冻结基线：`compare.py --run` PASS（6496 B 前缀不变）、`verify_gfx.ps1 -SkipDump` PASS（289 px / PSNR 49.95）。诚实负面：四边仍有一圈白色柔光（`EF_e08` 加算层 alpha 255，淡出时序未接）；"叶子不叠加自身 x/y"仍依赖上一轮那条有寄存器漏检风险的扫描，需要标题/开场/存档界面更多场景交叉验证 |
| **`exe_leaf` 交叉验证：标题 0 像素差、开场最大差 7（2026-11-29，第 350 轮）** | 用改前/改后两个二进制各抓一次同参数帧：标题页（`--title-menu` 3 s、shot-at 1500）**diff px 0 / max 0**；开场（`--opening --title-menu` 4 s、shot-at 1500）diff px 1,725,850 但 **max 7 / mean 0.78**（位置差一两像素 + 混合取整，`out/x350/new_open.png` 里 logo 与天空正常）。又查了 1.6 s 的"全白"：`--shot-at 1600 --dump-prims` 那一刻图元表**只有 prim 5**，背景 `BG063_000` 与 `EF_e08` 都还没建 —— 脚本还在 New Game 白色转场里，所以上一轮把 `verify_multigame` 取样点挪到 2600 ms 是**按状态判的**。未决项：`EF_e08` 那圈柔光 —— 16 s 全量字段跟踪里 prim 5/776/777/493 只被写过 `type/graph/z/op1/blend`，**没有任何 alpha 写入**，所以它是"加算层 alpha 恒 255 的静态柔光"，既没有淡出证据也没有"不该存在"的证据 |
| **正文"暗色小字"是脚本设定，不是渲染 bug（2026-11-29，第 351 轮）** | 更正上一轮"字号偏小、颜色暗红（应为白字描边）"的猜测：`FVP_DEBUG_TEXT` 实测脚本对层 0 的设定是 `TextColor 10,11,100`（深藏青，三通道和 121，不会触发旧版式那条 `>600 → (32,40,60)` 的兜底）、`TextSize w=39 h=19`、`TextBuff 1024x540`、`PrimSetText prim=551 tw=0 x=461 y=435`。真正没照做的是**格宽当步进**：`docs/render-model.md` 已量到 `TextSize(0,64,32)` 三个字宽 96.8 = 3×32，说明 `w` 是固定 advance；我们的排版用字体自然 advance、忽略了 `w=39`，所以 19 px 的字挤在一起、看起来又小又密。下一步在图元驱动路径里把 `tw->size[0]` 当固定步进（旧版式/冻结基线不动）再对比。附带：`work/orig_scaled.png` 是原版**标题页**真帧（天空 + 风车 + logo + 五项衬线菜单），以后标题 UI 可拿它做像素对照 |
| **"格宽当步进"实验撤回（2026-11-29，第 352 轮）** | 在图元驱动路径里试了"`TextSize` 的格宽当固定步进"（`draw_text_run(cell)`，旧版式传 0），16 s 截图 `out/x351/crop_adv.png` 显示字距变成 39 px ≈ 两倍字高，观感明显变差。撤回依据是 `docs/render-model.md` 那条原文："宽度 96.8 = `TextSize(0,64,32)` 的 **32 px 步进**" —— 步进对应的是**第二个参数**，本场景 `TextSize(0,39,19)` 的第二个参数是 19，正好等于 19 px 字号的自然 advance，所以自然推进本来就是对的。`src/gfx.c` 已 `git checkout` 还原、`bin/fvp.exe` 用回滚源码重建。诚实边界：`TextSize` 两参数谁是"格高/步进"仍互相矛盾（合法区间 12..64 / 8..32 vs 96.8 的测量），下一轮去读 exe 的 `0x43CD60`（写 `tw+0x592/+0x594` 哪一个）与 `0x424550`（排版读哪一个当步进）再拍板 |
| **`TextSize` 字段落点冻结：宽 0x592 / 高 0x594，笔位按字形度量（2026-11-29，第 353 轮）** | 新增 `ref/exe-text-size.json`（`scripts/extract-exe-text-size.py`，15 条关键指令）+ `tests/verify_exe_text_size.py`（已登记 run_all）。handler `0x43CD60`：arg2（0xC..0x40）→ `0x424820` → `tw+0x592`（宽），arg3（0x8..0x20）→ `0x424870` → `tw+0x594`（高）；TextBuff 初始化 `0x430F6E/0x430F75` 默认 16/12；笔位前进 `0x433029..0x433048` 是 `pen(0x5E8) += (edi − 项)/2`，`edi` 是字形度量 —— **引擎不拿格宽当固定步进**，所以自然 advance 是对的，上一轮"格宽当步进"的实验撤回正确。门禁第 4 节还会检查 `src/gfx.c` 里没有 `FVP_TEXT_ADV` 实验代码。未决：19 px 字模格高是否就是原版观感，缺原版正文帧，不拿"我觉得小"当依据 |
| **① 验收通过：悬停 + 点击可从标题进正文（2026-11-29，第 354 轮）** | 以前的验收一直用 `--title-menu --pick 0`（把第 0 项当成已点过），**绕开了点击路径**。本轮 `--title-hover 0 --auto-click 1500`（不给 `--pick`）实测走通：`title: picked New Game` → `title: start transition (800 ms, white)` → `vm: started at pc=0x22f48` → 14 s 内 7 条正文、0 条 `」`、13 s 截图 mean 167。结论：目标 ① 描述的"卡 265 等待环点不进去"在第 335 轮 `Motion*Test` 改成真实查询后**已经不在了**，缺的是验收方式。新门禁 `tests/verify_title_click_to_story.py`（已登记 run_all，14 s 一次，缺 bin/游戏数据时 SKIP）。诚实负面：只证明点击路径通，不证明 265 的 MotionAlpha 动画真的播了（属目标 ③）；日志里 `picked New Game (item 0 at 17741332 ms)` 的时间戳是错的（`title_shown_at` 未初始化），下一轮修 |
| **标题菜单计时基准修正（2026-11-29，第 355 轮）** | `title: picked New Game (item 0 at 17741332 ms)` 的假数字来自 `title_shown_at` 只在渲染块初始化：点击发生在同一帧渲染之前（`--title-hover`+自动点击就是这种情形）时，`now - title_shown_at` 减的是 0。修法是在主循环取到 `now` 之后、处理输入之前补 `if (title_active && !opening_active && title_shown_at == 0.0) title_shown_at = now;`。重跑点击路径输出 `at 0 ms`（点击发生在菜单出现的同一帧，合理）。同轮把 `verify_title_click_to_story.py` 纳入 `run_all`（全量 **115 步**） |
| **headless 语义开关 + 发现红门禁 `verify_scene_replay`（2026-11-29，第 356 轮）** | 给 `bin/fvp-headless.exe` 补 `--exe-frames / --exe-cmp / --null-unset`（默认保持原行为 `legacy_frames=0`，另加 `--legacy-frames` 切回）。证据：900k 步同一份脚本，旧口径导出 text 0 是 `64x32`/panel 1024x1024，exe 口径是 **`39x19`**/panel 1024x202 —— 正是窗口里脚本的 `TextSize(0,39,19)`。顺带发现 `tests/verify_scene_replay.py`（"离线帧 == 窗口帧"）**当前是红的**：`pixels 2020090/2073600 changed (97.4195%), max channel diff 532`，而且它**没登记在 `run_all.py`**，所以全量套件一直绿、这条红被藏住。诚实负面：headless 900k 到的场景（`真紅`/`学校・屋上`）与窗口 16 s 到的（`空から羽根が降っている`）不是同一处，输入序列不同 —— 下一步先修回放、再对齐场景 |
| **② 核心验收：场景回放与实时帧逐像素一致（2026-11-29，第 12/13 轮）** | 白帧的最后一环由 phase 探针定位：场景帧里 `prim 250`（`graph/logo_bg` 1920×1080）是 **phase=2（树之后的尾兜底）** 画的，所以永远排最后。修法全在 `Gfx.scene_strict` 后面：①孤儿精灵按 id 升序**在 `walk_tree` 之前**画；②场景模式下**尾兜底整段关闭**。结果 `pixels 0/2073600 changed (0.0000%), max channel diff 0`，`tests/verify_scene_replay.py` **已登记进 `run_all`**（900 s）。`--dump-scene` 现在写 FVPS **v3**（根组 0 + 绘制顺序 + 文本窗口 color/size/panel/pos/lines）。冻结基线未动：`verify_gfx` PASS（289 px）、`compare.py` PASS（6496 B 前缀、sha `7f9837ff…`）。诚实负面：验的是 30k 步的标题/开场帧，**不是正文浮游旁白那帧**；要验旁白位置还需让 headless 与窗口跑到同一场景 |
| **② 验收到正文：窗口导出浮游旁白帧，回放逐字节一致（2026-11-29，第 14 轮）** | 桌面外壳新增 `--dump-scene FILE --dump-scene-at MS`：在"刚渲染完这一帧"的位置导出 FVPS，与 `--shot-at` 截图严格同帧，于是正文帧可离线验了。对账时发现 FVPS 少了 `TextFormat(118)` 的参数：27 s 那一帧 `tw0.fmt[3]=27`（行首缩进），回放侧全 0 → 整行画左 27 px（实测 268 px 不同、墨迹形状相同）。修法 = **FVPS v4**（文本记录补 `fmt[0..5]`）。结果：场景 v4 / 97 graphs / 124 prims / 3 texts；旁白图元 `551 type=5 tw=0 draw=1 alpha=255 xy=(461,435)`（脚本面板原点 461.25,435.375）；`tw0` 字模格 39×19、面板 1024×540、1 行「　……夢。」；层 9「空」的图元 `553 draw=1 alpha=0` 不上屏；回放与实时帧 **8,294,454 B 完全相同**。顺带修 `make headless` 不依赖 `src/gfx.o`（`GFX_OBJ` 定义顺序）和 `Options.dump_prims/dump_text_prims` 未初始化。新门禁 `tests/verify_narration_scene.py`（全量 **119 步**）。诚实负面：面板是 1024×540 而非用户最初写的 1500×540（**第 15 轮更正**：1500×540 是同一段显式几何 `0x367B0` 的钳位前画布值，该段代码**确实执行了** —— 运行期 `PrimSetText prim=551 x=461 y=435` 就是它；此前写的"执行 0 次"错了）；「字面偏移 (25.5,24.4)」在仓库里查不到出处，垂直偏移未解；层 9 不画目前靠 `alpha=0`，不是硬屏蔽。**续**：该门禁在套件里翻车过一次（27 s 墙钟在负载下旁白还没淡入），已给外壳加 `--dump-scene-prim ID[:ALPHA]` / `--dump-scene-xy X,Y` 改成按状态触发导出 —— 顺带发现图元 551 会先以常规对话框 (431,880)/1024×202 淡入到 255、之后才挪到 (461,435)/1024×540，所以 xy 也要钉住；改完该门禁 8～30 s 稳定 PASS |
| **「1500×540」与「1024×540」的差：TextBuff 包装的上限 1024 钳位（2026-11-29，第 15 轮）** | 正文帧导出显示 `tw0` 面板 **1024×540**，旧基线写 1500×1024（"下限 1024"）。静态分析脚本 `TextBuff` 包装 `0x35D76`：`pushstack 0; pushint16 1024; le; jmpcond 0x35DA5; pushint16 1024; copystack 0`（h 同构）。极性由 `0x39F27` 的 `pushfalse` 哨兵惯用法定死（`jmpcond` 只在条件不成立时跳），`le` 的成立条件是"1024 <= 换算值"⇒ **生效面板 = min(换算值, 1024)**。运行期印证：缺省几何 1380×202.5 → **1024×202**，显式几何 1500×540 → **1024×540**。所以用户说的 1500×540 是钳位**前**的画布换算值，两者都是脚本事实。修正了 `ref/script-window-calls.json`（`panel` 改 min + 新增 `textbuff_clamp`）、`ref/script-window-geometry.json`（`textbuff_min_size`→`textbuff_max_size`）、`ref/exe-textbuff.json`（结论：正文层不会越界，旧结论"原版窗口设置会中断"被证伪）、三个门禁与 `docs/render-model.md` 三处。诚实负面：无渲染器改动；「字面偏移 (25.5,24.4)」的水平部分现在有主（`TextFormat` arg4 = 27 px），垂直部分仍无对应常量 |
| **文本样式字段「谁读谁写」进基线 + TextSkip 逆清（2026-11-29，第 16 轮）** | 以前「只有 `0x5AC` 被读、其余只写不读」只写在 `docs/02-text-format.md`，`work/` 审计脚本不入库、无基线无门禁。本轮把十个样式字段（`0x5A4/5A5/5A6`、`0x5A8/5AA`、`0x5AC`、`0x5AE/5B0/5B4`、`0x5D7`）的**每个读/写点**扫进 `ref/exe-text-handlers.json` 的 `style_fields`（按操作数位置判读写），门禁断言"只有 `0x5AC`（2 读）和 `0x5D7`（2 读）被消费、其余 8 个只写不读"。顺带逆清 **`TextSkip`(127) 不是排版参数而是输入掩码开关**：`0x431084` 按 `mode&1→0x90`/`mode&2→0x60` 拼掩码，`test %edx,0x43C(engine)` 命中就置 `win+0x5D8=1`（跳过中）；另一读点 `0x42DB78` 是存档序列化。C 侧修 `syscall.c` case 127 未检查实参类型（原版要求两个分量都是 int）。诚实负面：`TextSkip` 的消费者**未实现**（输入位映射与 `0x5D8` 效果无证据）、`TextFunction` 三开关仍无读点、`0x5E8` 语义仍待批准实现 |
| **`engine+0x43C` 没有写点：TextSkip 的位映射来自 exe 之外（2026-11-29，第 17 轮）** | 要实现上一轮逆清的 `TextSkip` 消费者（`0x431084` 把 `mode&1→0x90`/`mode&2→0x60` 拼掩码再 `test %edx,0x43c(engine)`），只差"位 ↔ 按键"映射。把整个 `.text`（0x5B522 B，覆盖到 0x45C51D）里 `0x43C` 的引用扫完，**只有 2 个读点、0 个写点**（`0x4310A4` TextSkip 测试、`0x437770` 输入查询）⇒ 掩码值来自 exe 之外，静态拿不到映射。键→位机制存在（`0x441610`：映射表→`shl %cl,%edx`→清/置位）但作用于 **`0x308`**（5 读 7 写），不是 `0x43C`。顺带确认：exe 的 USER32 导入里没有 `GetAsyncKeyState`/`GetKeyboardState`、也没有 DINPUT8；`FVPKernel.dll` 只 import KERNEL32 且不被 exe 导入（不是输入/渲染内核）。产物 `ref/exe-input-mask.json` + `scripts/audit-input-mask.py` + 门禁 `tests/verify_exe_input_mask.py`（全量 **120 步**）。诚实负面：本轮无新语义实现，产出是"证据 + 冻结的缺口"；我们的 `click_mask=0x0B` 明确是引擎侧输入模型，不是原版常量 |
| **常规对话框帧纳入离线验收 + 发现 FVPS 缺 `size_h_set`（2026-11-29，第 18 轮）** | 目标 ② 以前只验「浮游旁白」帧（551 @ (461,435)、面板 1024×540）。新门禁 `tests/verify_dialogue_scene.py`（全量 **121 步**）把**常规对话框帧**也钉住：551 @ (431,880)/面板 1024×202、名字牌 552 @ (375,852)/面板 431×162、层 9 `alpha=0` 不上屏、`--scene` 回放与实时帧逐字节一致。第一次跑就红（差 5554 B）：加 `FVP_DEBUG_TEXT` 的 `textwin layer=… size=… font=…` 诊断后定位到**实时 `size=34/size_h_set=0`、回放 `size=32/size_h_set=1`** —— 脚本对层 8 只设了 `TextSize` 的**宽度**，`size[1]=32` 只是 `gfx_create()` 结构体初值，绘制实际用版面表的 34；而 FVPS v4 只导出数值、回放侧 `gfx_text_set_size()` 无条件把 flag 置 1 → 名字牌整块差 1765 px。修法 = **FVPS v5**（行数据之后补 `size_h_set`，回放按它决定是否写高度）。顺带把 FVPS 解析器抽成 `tests/fvps.py` 给三个场景门禁共用。诚实负面：常规对话框帧要等 ~57 s 墙钟才出现，这条门禁是全套最慢的一条（~58 s）；hoshimemo 的正文帧没有对应验证 |
| **标题菜单「字体」问题的确切答案：没有字体，是五张预渲染贴图（2026-11-30，第 21 轮）** | 从 `graph.bin` 索引 + 每张图的 HZC1 头读出：`title_start` 340×80 @(1445,495)、`title_continue` 290×80 @(1495,595)、`title_album` 225×80 @(1560,695)、`title_option` 225×90 @(1560,795)、`title_end` 140×80 @(1645,895) —— **五项右边缘全 1785、行距 100**，坐标写在素材头里；旁证：`iroseka.hcb` 里 `New Game/Continue/Album/Option` 字符串计数为 **0**，exe 唯一字体面名是 `MS UI Gothic`（正文/系统文本用），`font/sarasa-*.ttf` 是汉化补丁的替换字体。更正两条旧结论：`docs/title-menu.md` §3.1「只有 New Game 有贴图」错（五项都有）、§4.11/4.12 的 Palatino ≈61 只是**文字退化模式**的近似。我们的实现实测已是贴图模式：日志 `title: 5/5 menu textures loaded`，iroseka 选中态=换图、hoshimemo=5 层发光，无文字退化。新门禁 `tests/verify_title_images.py`（全量 **122 步**）；`verify_vs_original` 仍 PASS（标题帧 mean abs 13.11，基线不变）。诚实负面：上一轮全量套件 2 条失败是**并发杀进程/重编 exe** 造成的无效结果，需干净重跑 |
| **标题帧残差拆解：抓帧原点校正 (3,29)→(3,26) + UI 区域指标（2026-11-30，第 23 轮）** | iroseka 标题帧的 mean abs 13.11 里有 3.13 是**我们自己切错**：抓帧 1926×1109 = 左3+1920+右3 / 上26+1080+下3 → 客户区原点 **(3,26)**（旧值 (3,29) 把整帧向下切 3 px）。校正后全图 **9.98**。另外用 `--title-bg-anim` 扫描背景动画相位（t=0 27.50 / t=8 16.62 / **t=12 8.55** / t=25 17.20，静态 9.96），证明剩余残差被**背景 25 s 动画的相位**主导（差图全在边缘）。因此给 `tests/original-baseline.json` 加 `ui_regions` + `ui_mean_abs`，`verify_vs_original.py` 增加 `mean_abs_diff_rects()`：**UI 区域**（菜单 5 项/logo/版权行）实测 **5.82**，独立断言、不受背景相位影响。分区实测：logo 4.24、New Game 9.47、Continue 8.69、Album 18.45（相位 t=12 时 8.05）、Option 5.65、Exit 8.25、版权行 10.24、背景 11.10。诚实负面：没把相位对齐写进门禁（抓帧时刻只能扫描出"大约 t≈12 s 最像"，属拟合）；背景 11.10 里有多少是取样/纹理过滤差别仍无结论 |
| **标题背景四层 24 种叠放顺序全扫：Z 不是画序、也不是残差主因（2026-11-30，第 24 轮）** | 新增诊断开关 `FVP_TITLE_BG_ORDER="A,C,D,B"`（不改默认行为）+ `FVP_DBG_TITLE` 打印 `overlay draw order`，在 gate 条件下把四层 24 种排列与原版帧逐一对账：最小 C→D→A→B **8.29**（纯拟合，不采用）／当前默认 A→C→D→B **9.96**／脚本 GraphLoad 创建序 A→B→C→D 10.49／**把 A 放最后（z=1000 的自然读法）11.1–12.8 最差**。结论：① `PrimSetZ` 不是这张表的画序（与 render-model「按树顺序画」一致）；② 树顺序无静态证据（标题场景区段 `PrimGroupIn` 计数 0）；③ 叠放顺序的影响只有 8.3–12.8，**残差主因是背景 25 s 动画的抓帧相位**（t=0 27.50 / t=8 16.62 / t=12 8.55 / t=25 17.20 / 静态 9.96）。因此默认顺序不改、基线不变，数据写进 `docs/title-menu.md` §13.1/§13.2。顺带修了诊断开关第一版的槽号映射 bug（B/C/D 记反，导致扫描结果全乱）。诚实负面：本轮无渲染行为改动；背景残差里"取样 vs D3D 纹理过滤"的份额仍无结论 |
| 文档门禁 | `scripts/check-docs.py` PASS：**35 篇** Markdown（含根目录 README/CHANGELOG/CONTRIBUTING），引用路径 5,279 条、缺失 0，DeepSeek 声明齐全 |

---

## 5. 怎么一键复核

```bash
# 构建（w64devkit 的 cc 要在 PATH 里）
mingw32-make -f Makefile all headless check

# 核心三道
python tests/compare.py --run                     # 逐字节
powershell -ExecutionPolicy Bypass -File tests/verify_gfx.ps1 -SkipDump   # 像素
python tests/run_all.py                           # 全部 76 步

# 原版相关（缺语料/缺 exe 时自己 SKIP 并返回 0）
python tests/verify_exe_gdi_params.py             # 从 exe 静态提取的绘制协议
python tests/verify_script_argc.py                # 命令表 argc 与真实调用点对账
python tests/verify_vs_original.py                # 与原版实拍帧的平均差

# 文档
python scripts/check-docs.py
```

---

## 6. 下一步（**先结构分析文件，不要先抓帧**）

> 2026-11-25 立的方法论（用户两次追加，已写进项目目标）：
> **遇到问题先考虑结构分析。抓帧最多只能做到"看起来一样"，做不到"实际操作上一样"**——
> 它拿不到参数、单位、取值范围、状态机、缺省语义、取消/回滚行为。
> 抓帧只剩两个合法用途：① 最终像素验证（B 类，受字体版本/GPU 混合/DPI 影响）；
> ② 影片解码后的画面。而且**结构分析结论与截图扫描冲突时，以结构分析为准**，
> 再去查截图为什么不同（相位/时间/环境差异）——第 130/131 轮的 `MotionMoveS2`
> 之争就是范例：截图说 1.0、脚本参数被我误读成 0.9，最后是 handler 静态分析
> （时长 7 ms + Stop 只取消）把结论定成 1.0。

0. **开场/标题的动画收尾（见 `docs/opening.md` §6）**：① 标题背景的 25 s 慢缩放 + 慢旋转（`MotionMoveS2 1300→900`、`MotionMoveR 150/250/550/1250→0`，均 25000 ms）需要把标题背景改成按图元 OP 轴心绘制；② 标题装饰层 262/263/264 （`title_frame`/`title_frame2` 找不到 GraphLoad 调用点，见 §21 与 `ref/title-enter.json`）；③ 1522/1529 的 `global3` 分支特例（终点 −81 px）；④ 开场函数里的 `call 0x3F6A0` / `call 0x42AC6` 两个 helper（疑似 BGM/淡入）。
1. **把标题菜单的图元矩形按素材头改正（第 123 轮已解出，见 `docs/title-menu.md` §9）**：
   `ref/title-rects.json` 里是**原值**——五彩斑斓右边缘全部 **1785**、行距 **100**、
   行 y=495/595/695/795/895，`title_option` 素材高 **90**；星空居中 **960**、行距 **90**。
   下一步：把 `src/titlemenu.c` 的 profile 常量（现在是截图反推的 `img_y0=492`）改成素材头
   的值，并单独量标题画面的像素差（会动标题渲染，需与 `verify_vs_original` 一起看）。
   历史记录（已完成）：
   标题画面是**脚本画的**——`title_*` 素材 + `GraphLoad` + `PrimHit`；菜单项就是图元
   （五彩斑斓 **1501/1508/1515/1522/1529**，星空 **266/268/270/272/274**）。
   下一步把这些图元的 `PrimSetSprt`/`PrimSetXY`/`PrimSetWH`/`PrimSetUV` 实参解出来，
   得到与原版一致的按钮矩形，冻结成基线并用 `PrimHit` 语义做门禁。
   工具与基线：`scripts/extract-title-scene.py`、`ref/title-scene.json`、
   `tests/verify_title_scene.py`。**全程不需要抓帧。**
2. **`TextShadowDist`(125) / `TextFormat`(118) 的真实参数**：先查 exe 里 `HTextStyler`
   类（这个类有 RTTI）的字段读写与命令 handler 的写入偏移，再谈实现；
   `TextFormat` 的 d 参数会移动冻结基线，需要授权。
3. **`Load(40)` 的续玩**：先确认存档尾部的协程上下文里到底有没有 pc/栈
   （`docs/save-snapshot.md` §4.6 的结论要再验一次），再决定"重放到台词"还是"真恢复"。
4. **效果/叠加层参数（③）**：查 exe 里 `HPrimAlpha` / `HPrimAnim` / `HGraphPrim`
   的字段布局与 D3D 渲染状态设置，而不是靠画面反推。
5. **WMV（⑥）**：先确定影片容器/编码（资源包里的文件头 + exe 里的 DirectShow 用法），
   再选解码器；解出来之后才谈画面。
6. 上述都做完之后的**验证环节**才用原版抓帧：标题 1 帧、正文 1 帧、游戏内菜单/设置/
   存档各 1 帧、OP 几帧（`scripts/capture-original.ps1`）。

---

## 7. 已知限制（照实写，不粉饰）

- **不提交任何游戏数据**：语料、抓帧、`.hcb`、字体图集全在 `out/`（gitignore）；
  仓库里只有参数、代码与文档。
- **"逐字节一致"只证明到序章**：900k / 2M 两档；其它步数没有参考可比。
- **原版实拍对照依赖环境**：本机 `iroseka_HD.exe` 是全屏 D3D9，`PrintWindow` 时好时坏；
  字体版本/DPI 会影响像素差。
- **`Load(40)` 的"部分恢复"是近似**，不是原版行为（原版存档不含 pc/栈，
  见 `docs/save-snapshot.md`）。
- **汉化文本超出原版能力**：原版是 cp932 的 ANSI 程序，cp932 之外的简化字它自己也
  画不出来——这不是我们的 bug（`docs/c-gfx.md` 末节）。
- **`TextFormat` 的行首缩进没动**：改了会移动冻结基线，需要明确的授权。
- **Android 外壳**只有设计文档，不是当前主线。
