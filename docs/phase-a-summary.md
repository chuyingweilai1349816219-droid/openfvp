# 阶段 A 完成报告：把静态分析做完（interactive 闭环上已无未知）

> 以下内容由 DeepSeek 生成,不一定代表作者个人意愿

本文是 **阶段 A 的收尾报告**（2026-12-06，第 483 轮）。工作清单与判定标准见
[reverse-backlog.md](reverse-backlog.md)：清单 11 项（A1×4 / A2×3 / A3×4）**全部关闭**。
从这里开始，阶段 A 的结论可以直接引用，不必重复劳动；未收口的点集中列在文末「遗留 ?」。

## 1. 判定标准（复述）

"静态分析做完" = **interactive 闭环上已无未知**：

```
鼠标/键盘 → 输入位掩码(0x441680) → 脚本 test/InputGet* → 菜单命中(PrimHit)
        → 选中/确认(g101/g163) → 正文推进 → 回想/系统菜单 → 回到正文
```

闭环内每一环都要能追到「地址 + 指令 + 结论」。**不**要求把 exe 每个函数都读完。

## 2. 11 项收口一览

| # | 结论 | 证据文件 | 门禁 | 关键地址 |
|---|---|---|---|---|
| A1-1 | 正文推进 = `InputGetDown` 位 2/8/10 按下沿或滚轮向下；落地 `0x3B01B` | `ref/script-advance-bits.json`（61 条） | `tests/verify_advance_bits.py` | `0x3B216` → `0x3AB0D`，`0x3AFAC..0x3B01B` |
| A1-2 | `TextSkip(mode)` 决定"哪些按下沿算跳过推进"；脚本 4 个调用点 | `ref/exe-textskip.json` | `tests/verify_textskip.py` | handler `0x43CDD0`、消费端 `0x431084..0x4310AC`、`0x5BB0F` |
| A1-3 | 桌面壳同样进正文（旧"g163 恒 0"是 dump 格式读错） | `ref/…`（见 globals 门禁） | `tests/verify_globals_format.py` | `scripts/read_globals.py` |
| A1-4 | 返回 bool 的命令恰好 6 条；`thread+0x814` 是返回类型字节 | `ref/exe-command-returns.json` | `tests/verify_command_returns.py` | `0x439DA8`/`0x43A2C0`/`0x43BA05` 等 |
| A2-1 | 每帧 11 个 UI 子系统 + 命令→补间池对应 | `ref/exe-ui-subsystems.json`、`ref/exe-motion-pools.json` | `tests/verify_ui_subsystems.py`、`tests/verify_motion_pools.py` | `0x43F6A0..0x43F781`、7 个池基址 |
| A2-2 | 回想滚轮 = `g930` 累加 `InputGetWheel`、每格 120、`g921` 首行索引 | `ref/script-backlog-wheel.json` | `tests/verify_backlog_wheel.py` | `0x692E3`（`0x692F2`/`0x6934C`/`0x693AC`） |
| A2-3 | 回想 5 行 = 组 `2530..2534`，行距 210 px（`garr924[i]=210×(4-i)`） | `ref/script-backlog-geometry.json` | `tests/verify_backlog_geometry.py` | `0x686AF`、`0x69919`、`0x69B9F` |
| A3-1 | `prim+0x0A` = 父图元；链字段 `+0x0E/+0x10/+0x2A/+0x2C`；`+0x0C` = 图号 | `ref/exe-prim-chain.json` | `tests/verify_prim_chain.py` | `PrimGroupIn 0x43D6D0`、`0x43D678` |
| A3-2 | `engine+0x651D64` = 退出组边界（父链遍历到此即停） | 同上 | 同上 | `PrimExitGroup 0x43B960`、`0x43B90E` |
| A3-3 | `g81` = 系统菜单确认框打开锁（2 写 3 读） | `ref/script-g81.json` | `tests/verify_g81.py` | `0x578D0` / `0x57F54` / `0x5974C` |
| A3-4 | 光标四字段：`+0x60/0x64`=画布、`+0x68/0x6C`=显示、`+0x70/0x74`=居中偏移 | `ref/exe-cursor-transform.json` | `tests/verify_cursor_transform.py` | `0x4415A0` 正向 / `0x4417C0` 反向 |

## 3. 家底（2026-12-06）

| 项 | 数量 |
|---|---|
| `ref/*.json` 证据文件 | **115** |
| `scripts/*.py` 提取/扫描脚本 | **124**（其中 `extract-exe-*.py` 41、`scan-*.py` 18） |
| `docs/*.md` 文档 | **37** |
| `tests/verify_*.py` 门禁 | **165** |
| `tests/run_all.py` 步骤（静态条目） | **256** |
| `src/**/*.c` 引擎源码 | 37 个文件 / ≈39.6k 行 |
| 脚本规模 | 948,219 指令 / 3,435 函数 |

最近一次全量套件（2026-12-06 定版）：**202 passed / 0 failed / 5 skipped**（1976.2 s，256 步；含阶段 A 新增的全部门禁）。

## 4. 冻结基线

| 基线 | 状态 |
|---|---|
| `ref/ref-900k.txt`（`fvm.exe` 900k 步文本） | 逐字节不变（`tests/compare.py` PASS，sha256 `7f9837ff…`） |
| `tests/original-baseline.json` | 未改 |
| 像素 289 px / PSNR 49.95 / SSIM 0.99971 | 未改 |
| 渲染/文本/立绘回归基线 | 只在**证明行为确实变了**时更新（例：第 473 轮修 `PrimHit` 后重写），每次都在 CHANGELOG 写明原因 |

## 5. 遗留 `?`（阶段 B 的可选补读，不属于闭环）

| 来源 | 未读点 |
|---|---|
| `ref/exe-motion-pools.json` | `prim_alt+0x20` 阈值语义；`0x4242E0`/`0x424340` 两个 blit 变体差别 |
| `ref/exe-command-returns.json` | `*Test` 家族（44/47/59 等）的返回写法 |
| `ref/exe-cursor-transform.json` | `app+0x70/0x74` 居中偏移的消费者（Present 路径） |
| `ref/exe-prim-chain.json` | `0x43B5F0` 子矩形叠加细节；`engine+0x651D64` 初值 |
| `ref/script-g81.json` | 环形菜单第 8 项 → 确认框的运行期驱动（合成输入未走通） |
| `ref/script-advance-bits.json` | 位 10（DOWN）在运行期无法单独证明（被标题方向键吃掉） |

## 6. 阶段 B（重构引擎）准入条件现状

`docs/reverse-backlog.md` §3 要求：

1. **A1/A2/A3 全部有结论** —— ✅（本表 11/11 关闭，遗留 `?` 已显式列出）；
2. **全量 `run_all` 绿（0 failed）** —— ✅（**202 passed / 0 failed / 5 skipped**，2026-12-06 定版，1976.2 s）；
3. **冻结基线逐字节不变** —— ✅；
4. **`docs/` 能分清"引擎语义 vs 外壳模型"** —— ✅ 见 `docs/render-model.md`
   （`--frame-every` 步/帧比例、`--wall-clock` 默认关、`--click-mask`/`--click-hold` 合成输入、
   `--primhit-all` 诊断、`--key-mask` 常量、`--sprite-anchor` 选择、`--exe-cmp` 极性开关）。

⇒ 阶段 B 的**技术前置条件已满足**；按用户指令，阶段 A 完成后**暂停**，等明确指令再开始重构。