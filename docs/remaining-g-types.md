# 剩余 G 的 17 类机器分类（第 311 轮快照）

> 以下内容由 DeepSeek 生成，不一定代表作者个人意愿。

**数据来源**：[script-functions.json](../ref/script-functions.json)（函数索引）、[cmd_table.json](../ref/cmd_table.json)（syscall id → 名称）、[fvm_ref.py](../ref/fvm_ref.py)（hcb 解码器）。
**生成脚本**：[classify-remaining-g.py](../scripts/classify-remaining-g.py)
**冻结结果**：[remaining-g-types.json](../ref/remaining-g-types.json)
**门禁**：[verify_remaining_g.py](../tests/verify_remaining_g.py)

本表为第 311 轮快照（G 252 条）；随 A 级推进由 `scripts/classify-remaining-g.py` 重算，门禁保证与索引一致。

---

## 0 先把限定写清楚：这是机器级分类，不是 A 级

- 这里的 **G** 指 `ref/script-functions.json` 中 `purpose_confidence == "G"` 的函数，即**尚未人读字节码**的剩余项。本文只按 opcode 直方图与调用/字符串特征把它们**归并成族**，回答“剩下的大致是哪些东西”，不回答“每条具体在演什么”。
- 17 类全部是**机器级**结论：规则可复算、结果可复现，但没有任何一条函数因为本文被抬到 A 级。**把函数抬到 A 级仍然必须人读字节码、补证据链**，本文不改变索引里的任何 `purpose_confidence`。
- 分类只做归并，不做语义断言；规则命中即止，因此处在规则分界上的函数会有“两种读法都说得通”的情况——两个已核对的边界样本见 §5，它们都**保留原规则、不凑数改判**。

## 1 方法：opcode 画像

对每个 G 函数取函数体指令流（**从该函数的 `initstack` 指令起（含），到下一个 `initstack` 指令前（不含）**），逐条解码为 `(op, name, args)`，统计三类特征：

| 特征 | 来源 | 用途 |
|---|---|---|
| `call` 目标直方图 | opcode 0x02 的操作数 | 识别对白分发（`0x3A2EE`）、OPTION 表（`0x24124`）、背景帧表（`0x6E1BA`）等固定调用点 |
| `syscall` 名称直方图 | opcode 0x03 的操作数按 [cmd_table.json](../ref/cmd_table.json) 的 `id → name` 映射 | 识别引擎族（`Input`/`Motion`/`Prim`/`Audio`/`Text`/`Save`…） |
| `pushstring` 字面量序列 | opcode 0x0E 的操作数（cp932 解码） | 识别 `staff_` / `title` / `sel_` / `bunner` / `opt_` 等命名约定 |

分类规则（**按顺序，命中即止**；opcode、调用目标、前缀均来自上表）：

1. `call 0x3A2EE` 次数 ≥ 10 → **A**；
2. 任一 `pushstring` 以 `staff_` 开头 → **B**；
3. 前 8 个 `pushstring` 中任一含子串 `title` → **C**；
4. 前 12 个 `pushstring` 中任一以 `sel_` 或 `bunner` 开头 → **D**；
5. 存在 `call 0x6DCD9`，或 `call 0x24124` 次数 ≥ 20，或任一字符串以 `opt_` 开头 → **E**；
6. `call 0x6E1BA` 次数 ≥ 20 → **F**；
7. 无 syscall、无 call、无 `pushstring` → **G**；
8. 有 syscall 且存在 `Input*`/`Cursor*` 名字：若还存在 `Prim*`/`Graph*`，或存在 `call 0x23804`，或存在 `call 0x2383C` → **H**，否则 → **I**；
9. 任一 syscall 名以 `Motion` 开头 → **J**；
10. 任一 syscall 名以 `Audio`/`Sound` 开头 → **K**；
11. 任一 syscall 名以 `Prim`/`Graph` 开头 → **L**；
12. 任一 syscall 名以 `Save`/`Load` 开头 → **M**；
13. 任一 syscall 名以 `Text` 开头 → **N**；
14. 有 syscall → **O**；
15. 有字符串 → **P**；
16. 否则 → **Q**。

复算口径：`hcb` 路径用 glob 在用户 `Downloads` 目录下查找 `*/iroseka.hcb`，不写死任何本地化目录名；解码统一用 `Code(data, 'cp932')`，与 [fvm_ref.py](../ref/fvm_ref.py) 一致。

**交叉验证**：在抬 A 之前的 257 条快照上，本脚本按上述规则复算得到 131,728 条指令、17 类分布与主代理的人工盘点**逐类全等**；随后 5 条函数抬到 A 级（`0x01476`/`0x4EC2C`/`0x4F710`/`0x537A6`/`0x5713A`，合计 965 条指令），按同一脚本重算即为下表。

## 2 17 类分布（第 311 轮：252 条 / 130,763 条指令）

| 类型 | 条数 | 指令 | 占比 |
|---|---:|---:|---:|
| A 剧情对白事件流 | 10 | 46,913 | 35.88% |
| L 图元装载/演出包装 | 63 | 16,108 | 12.32% |
| H 输入驱动菜单/模态 UI | 24 | 14,878 | 11.38% |
| J 位移动画执行器 | 44 | 9,923 | 7.59% |
| B スタッフロール | 2 | 8,852 | 6.77% |
| I 输入轮询/光标包装 | 22 | 6,006 | 4.59% |
| E OPTION 选项定义表/调试 | 8 | 5,971 | 4.57% |
| Q 纯脚本逻辑(无 syscall) | 24 | 5,618 | 4.30% |
| O 其它引擎 syscall | 14 | 2,933 | 2.24% |
| P 数据表(字符串为主) | 14 | 2,606 | 1.99% |
| K 音频设置/播放控制 | 4 | 2,346 | 1.79% |
| G 纯状态机/标志计算 | 8 | 2,219 | 1.70% |
| C 标题/开场画面 | 4 | 2,161 | 1.65% |
| F 背景帧序列数据表 | 1 | 1,893 | 1.45% |
| D 选择肢/角色选择画面 | 2 | 1,360 | 1.04% |
| N 文本排版/显示控制 | 4 | 593 | 0.45% |
| M 存档界面/读写 | 4 | 383 | 0.29% |
| **合计** | **252** | **130,763** | **100%** |

读法：**A + L + H + J 四类占 67.17%** 的剩余指令；单 A 一类（10 条剧情事件流）就占 35.88%。剩下的 13 类合计不到三分之一，且 B/I/E/Q 之后每类不足 5%。

## 3 A 类 10 条明细

`dialogue_lines` = 该函数体内 `call 0x3A2EE`（对白分发调用）的出现次数，**只统计行数，不转写任何台词文本**。

| 地址 | 指令 | 调用点 | 台词行数 |
|---|---:|---:|---:|
| `0x3D5033` | 7,465 | 3 | 674 |
| `0x4068C4` | 5,897 | 3 | 524 |
| `0x3DEFB5` | 5,723 | 3 | 474 |
| `0x3EB61A` | 4,686 | 3 | 417 |
| `0x3FBB12` | 4,219 | 3 | 366 |
| `0x401314` | 4,119 | 3 | 335 |
| `0x3F14E5` | 4,057 | 3 | 354 |
| `0x40E37E` | 3,821 | 3 | 284 |
| `0x3E689A` | 3,775 | 3 | 301 |
| `0x3F709C` | 3,151 | 3 | 262 |

10 条合计 46,913 条指令。共同形态：`call 0x3A2EE` 高频、无 syscall（或极少）、被 3 个调用点共享——与“整段剧情对白事件流”的读法一致。这些条目仍属 G（机器级），**没有逐句人读**。

## 4 热 G（调用点 ≥21）

第 310 轮清单是 11 条；其中 5 条已抬到 A 级（`0x01476`、`0x4EC2C`、`0x4F710`、`0x537A6`、`0x5713A`），当前仍为 G 的热函数是 **6 条**：

| 地址 | 指令 | 调用点 | 类型 | 代表证据（本函数体内统计） |
|---|---:|---:|---|---|
| `0x38B22` | 504 | 167 | C 标题/开场画面 | 前 8 个 `pushstring` 含子串 `title`（`eyecatch_title` 一族）；`InputGetState`×9、`MotionMoveS2`×1 |
| `0x365AC` | 395 | 69 | J 位移动画执行器 | `MotionMoveTest`×2；`call 0x23804`×13（输入/让帧点） |
| `0x4E555` | 689 | 59 | J 位移动画执行器 | `MotionMoveTest`/`MotionMoveZTest`/`MotionMoveRTest` 各 1；`call 0x23827`×3 |
| `0x59F13` | 366 | 53 | L 图元装载/演出包装 | `PrimHit`×5；`call 0x23804`×30；无字符串 |
| `0x5004D` | 753 | 46 | D 选择肢/角色选择画面 | 前 12 个 `pushstring` 以 `sel_` 开头（`sel_chr1_a` 一族）；`call 0x234A3`×72、`PrimSetOP`×12、`TextPrint`×6 |
| `0x39254` | 585 | 33 | C 标题/开场画面 | 前 8 个 `pushstring` 含 `title`（`eyecatch_title_BG_01` 一族）；`InputGetState`×9、`PrimSetAlpha`×1 |

热条目的价值在于调用点密度：`0x38B22` 被 167 个调用点复用，读一条即覆盖一批场景的入口；`0x5004D` 则是 72 个 `sel_*` 素材的选择画面装配器，归 D 的两条里它更大。

## 5 两个有归并歧义的边界样本

### 5.1 `0x242D7`（1,992 条指令 / 1 个调用点）：像 OPTION 表，也像调试输出

- 体内统计：`pushstring`×85（大量 `opt_001`…`opt_0xx`）、`call 0x24124`×85、`call 0x6D830`×1、syscall **0**。
- 读法一（OPTION 定义表）：`opt_*` 命名约定 + 85 次 `call 0x24124`，规则 5 的两条支路（`0x24124`≥20、字符串以 `opt_` 开头）同时命中。
- 读法二（调试输出）：抓 `0x24124` 本体会发现它是一个 138 条的小函数，内部 `Debmess` 打印 `[ Prim Count ] Over`——即“图元数量超限”告警；85 次调用更像逐项注册时顺带做超限告警，末尾还有 1 次对纯计算函数 `0x6D830`（531 条、无 call/syscall/字符串）的调用。
- 结论：两种读法都落到 **E**（规则 5 不歧义），歧义在 E 这个名字本身——**“表定义”与“调试转储”被合并成一类**。保留原规则，不改判。

### 5.2 `0x28312`（1,549 条指令 / 2 个调用点）：实为调试输出，却归入 Q

- 体内统计：syscall **0**、`pushstring` **0**、`call`×66（`0x2822D`×65、`0x6D830`×1）。
- 抓被调用者：`0x2822D` 是 94 条的小函数，内部 `Debmess` 打印 `[ SL Prim Count ] Over`（即“SL prim 数量超限”告警）。因此 `0x28312` 实际是**逐项调用告警器的调试输出路径**（65 个告警点），不是“纯计算逻辑”。
- 规则行为：本函数体自身无 syscall、无字符串，规则 7 因有 call 不命中，规则 8–13 无 syscall 不命中，规则 14 不命中、规则 15 无字符串不命中，最终落到规则 16 → **Q**。
- 结论：这是规则分层的已知边界——**“调用了会 Debmess 的帮助函数”的信息在第 7 条被 call 掩掉，本函数体看起来像纯脚本逻辑**。若要单列“经调用链落到调试输出”的类型，需要新增规则并重算全表；本轮保持 17 类与快照不变，只把这个边界记录在案。

## 6 可复算

```powershell
# 重算并写 ref/remaining-g-types.json
.\out\pyenv\runner.exe scripts\classify-remaining-g.py
# 复算校验：与冻结 JSON 严格比对，不一致退出码 1 并打印差异
.\out\pyenv\runner.exe scripts\classify-remaining-g.py --check
# 门禁：校验 JSON schema / 总数 / 17 类表 / 排序 / dialogue_lines 位置，并调用 --check
.\out\pyenv\runner.exe tests\verify_remaining_g.py
# 文档检查：相对路径链接是否存在、文首声明是否齐全
.\out\pyenv\runner.exe scripts\check-docs.py
```

数字不是手抄的：`types[].count` / `types[].instr` / `entries[].instr` / `dialogue_lines` 全部由脚本从 hcb 解码结果现算；`--check` 会在索引或 hcb 变化时立刻退出码 1。

## 7 更新流程（抬 A 之后）

1. 索引更新后运行 `scripts/classify-remaining-g.py` 重写 JSON（`total_functions` / `total_instr` / 17 类表随之变化）；
2. 同步更新 [verify_remaining_g.py](../tests/verify_remaining_g.py) 顶部的 `TYPES_FUNCS` / `TYPES_INSTR` / `EXPECTED_TYPES` 快照常量；
3. 依次跑上面四条命令，全过再交付。

本次快照：252 条 / 130,763 条指令 / 17 类；第 310 轮抬 A 的 5 条（965 条指令）已不在表中。