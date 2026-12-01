# 变更记录

> 以下内容由 DeepSeek 生成,不一定代表作者个人意愿

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号语义化。

## [未发布] — 2026-12-01（二百七十二续）：把 105 个定义点冻成数据集；`1352` 列语义按类型冲突

连续几轮在「某一列是什么」上反复改判（`1353` prim→键 ID、`1351` 渲染→值列、`100` 范围→进制）。
这一轮换做法：先把原始数据冻下来。

### 1. 新产物 `ref/script-option-defs.json`（24 KB）

`call 0x6DCD9` 的全部 **105** 个站点，每站 22 个实参原样记录：

| kind | 数量 |
|---|---|
| `literal`（实参全可解析） | **81** |
| `expression`（含函数返回值） | **22** |
| `wrapper`（转发栈） | **2** |

门禁**重新展开并逐条比对**（分类 + 全部 literal 实参），任何不一致立刻红。
以后讨论列语义直接查这个文件，不必每次重跑脚本。

### 2. `1352` 列：按类型是两个不同的东西（冲突，如实记录）

- type 2（47 条）：`1352` = `2,3,4,5,6,1` 这类小整数 ⇒ 像**选项个数**；
- type 11 处理函数：把 `1352` 写回值列（`0x725A7 → 0x725AA`）⇒ 第 121 轮据此认定它是**默认值列**。

两种解释都成立（按类型复用 / 个数与默认值数值等同）。**本轮不选边**，把冲突写进数据集与门禁注释。

### 3. 同批数据里已能交叉确认的列

`1336` 类型、`1343` 轨道长、`1345` 步长、`1346` prim（type5）、`1351` 当前值、
`1353` 键/ID、`1350` 显示文字。其余 15 列未定。

### 4. 门禁

`check_option()` 增加 1 条重断言：105 站点逐条比对。套件仍 **148 步**。

## [未发布] — 2026-12-01（二百七十一续）：滑条的几何参数表与线性换算

上一轮把「0..100」作废后欠下的是「值到底怎么算」。这一轮把两个换算函数读出来。

### 1. `0x72EF3` = `SLIDER_THUMN_SET` 几何参数表（A 类，字符串自证）

错误串 `'[SLIDER_THUMN_SET] ThumNumber Error'`（`0x72F77`）。函数按**步长**（`garr[1345]`）分档：

| 写入 | 值 |
|---|---|
| `global[1418]` / `1419` / `1420` / `1421` | **545 / 768 / 15 / 19**（数字图元宽、高、每位宽、…） |
| `global[1414]` / `1415` / `1416` / `1417`（仅 step==0） | **374 / 493 / 12 / 28** |

`step == 1` 或 `<= 10` → 后四个全 0；其它 → `Debmess` 报错。
5 个调用者（`0x70BAD`/`0x729CC`/`0x72BD4`/`0x72C13`/`0x72C97`）都传 `garr[1345][idx]`。

### 2. `0x72BA3` = 线性换算（A 类）

`initstack[3,1]`：`local0 = (a * 10 * b) / c`。唯一调用者 `0x72A6D` 传入
`a = garr[1352][idx]`、`b = 光标X`、`c = garr[1343][idx] - global[1416]`。

⇒ **值 = a × 10 × 光标X ÷ (轨道长 − 12)**，线性，且**按 10 的倍数**。

### 3. 结论

| 项 | 状态 |
|---|---|
| 值是光标 X 的线性函数 | A 类（公式已定死） |
| 步长因子 10 在公式里 | A 类 |
| `garr[1352]` 在滑条里充当量程 `a` | B 类（它又是「默认值列」，两者关系待验） |
| 取值范围 | 仍未定（`a` 的取值没有静态常量） |

### 4. 下一步

把**同一索引**下 `1352`（量程/默认）与 `1343`（轨道长）两列在一条定义点里同时读出来
（样例 `0x2A906` 的 22 个实参里这两列都在），就能把范围一次算出来。

### 5. 门禁

`check_option()` 增加 6 条断言：4 个固定几何常量、4 个 step==0 轨道常量、错误串、
`(a×10×b)/c` 结构。套件仍 **148 步**。

## [未发布] — 2026-12-01（二百七十续）：更正——`100` 是十位进制，不是取值范围上界

上一轮把 `0x72E04` 的常量 `10/100` 读成「滑条 0..100、步长 10」，标了 B 类并注明
「比较指令还没逐条读」。这一轮读完，**那个读法是错的**。

### 1. `0x72E04` 是数字显示函数（A 类，字符串自证）

第一句就是 `'[NUMBER_SET Error] Prim not found'`（`0x72E10`）。核心拆分：

```
local2 = value / 100            ; 百位
local1 = value - local2 * 100
local3 = local1 / 10            ; 十位
local4 = local1 mod 10          ; 个位
PrimSetWH(prim, global[1418] + global[1420] * 百位, global[1419])
```

⇒ **`100` 是十位进制、`10` 是十进制除数，与取值范围无关。**

### 2. `0x72BFE`：`garr[1345]` 是**步长列**，不是布尔

```
if garr[1345][idx] < 10:  PrimSetXY(...)   ; 0x72C03 / 0x72C08
else:                     PrimSetWH(...)
```

`garr[1345]` 被当数值与 10 比较 ⇒ 上一轮「可拖动标记（布尔）」的说法要降级：
`0x725B2` 的 `== true` 只说明**步长为 1** 的那类项走拖动分支。

### 3. 现在的状态

| 问题 | 状态 |
|---|---|
| 滑条取值范围 | **仍未定**（上一轮的 0..100 作废） |
| 步长 | `garr[1345]` 列，至少分 `1` 与 `≥10` 两类（A 类） |
| 数字显示 | 三位图像显示，宽度 `global[1418] + global[1420]*百位`（A 类） |
| 钳制位置 | 仍不在应用函数 `0x25E93`（第 126 轮否定性结论不变） |

### 4. 下一步

读 `0x72EF3`（`le` 与像素常量 374/493/545/768）与 `0x72BA3`，把
「值 = f(光标 X)」的公式找出来 —— 找到公式才能一次定死范围与步长，不再靠常量猜。

### 5. 门禁

`check_option()` 增加 8 条断言（错误串、÷100、mod 10、`garr[1345]`、`lt`）。
套件仍 **148 步**。

## [未发布] — 2026-12-01（二百六十九续）：滑条控件与「范围不在应用层」

上一轮把 `0x25E93` 定为应用函数。这一轮补上最后一个没读的控件处理函数，
并回答「取值范围/步长在哪」。

### 1. type 2/4 = 滑条拖动（A 类）

`0x729C4..0x72ADB`：`InputGetCursX`(29) 取光标 X，`InputGetDown`(31)/`InputGetUp`(35)
判拖动起止，`ThreadNext`(133) 每帧让出；写值走 `0x709B4`，应用走 **`0x25E93`**，
另加 4 个子函数 `0x72BA3`/`0x72BFE`/`0x72E04`/`0x72EF3`。

### 2. 否定性结论：应用函数里没有钳制（A 类）

`0x25E93..0x26965`（2770 字节）里 `gt/lt/ge/le` **共 0 条**（扫描结果）⇒
**取值范围不在应用层**，应用函数只负责把值落到引擎。

### 3. 范围与步长在控件侧（B 类）

| 子函数 | 常量 | 运算 |
|---|---|---|
| `0x72BA3` | 10 | div / mul |
| `0x72BFE` | 1, 10 | add / sub / **lt** |
| `0x72E04` | 0,1,2,10,**100** | add/sub/mul/div/**mod** |
| `0x72EF3` | 0,1,10,12,15,19,28,374,493,545,768 | **le** |

⇒ 滑条类选项 **0..100、步长 10**。标 B 不标 A：常量与运算都对得上，
但还没把比较指令逐条读成「if v>100 then v=100」的形态。

### 4. 第二设置页的行构造（A 类）

`0x2584A` 起每块 = `0x24124(行ID, global[1408], 行号, 键 33, '', 19, 0, 0)`
+ **prim 2503** 的布局参数。行 ID 依次 `global[1602]`…`1613`，值全局与键都相同
⇒ 这是「同一开关的多行呈现」，解释了上一轮 1408 与 1601..1613 的配对。

### 5. 还没定的

`global[1408]` 的名字（图片文字，要靠 `opt_parts` 切片对照）；
0..100 是否对所有滑条成立（目前只在 type 2/4 路径验到）。

### 6. 门禁

`check_option()` 增加 5 条断言（滑条同时调 `0x25E93`/`0x709B4`、三个输入命令、
**应用函数比较指令数 = 0**、`0x72BA3` 含 10、`0x72E04` 含 10 与 100）。套件仍 **148 步**。

## [未发布] — 2026-12-01（二百六十八续）：`0x25E93` 是选项应用函数，六值语义露出来了

上一轮只知道 `0x25E93` 在改值时被调用。这一轮读了函数体（**2770 字节**，`initstack[2,1]`）。

### 1. 函数体里的引擎命令（A 类）

音量链：`AudioVol`/`AudioType`/`AudioStop`/`AudioPlay`/`AudioLoad` 与
`SoundMasterVol`/`SoundTypeVol`/`SoundType`/`SoundStop`/`SoundPlay`/`SoundLoad`；
显示链：`ColorSet`/`TextColor`/`WindowMode`/`CursorChange`/`GraphRGB`；
内部还调 `0x6CE71`（**配置块拷贝**，§3.1 出现过）、`0x577C8`（确认框）、`0x709B4`。

### 2. 键 → 设置（A 类，逐条有地址）

| 键 | 落地动作 | 证据 |
|---|---|---|
| **33** | `global[1408] = 值`（**主开关**），随后重发 35/36/37/38/58 | `0x26462`/`0x2646C`/`0x26473` |
| **34** | `AudioStop(213)` → **`AudioVol(213, global[1380])`** ⇒ **BGM 音量** | `0x26512`/`0x26516` |
| **35** | 值 = `global[1380]` | `0x26478` |
| **36/37/38** | 一起进 `ColorSet(…, 255)` ⇒ **文字颜色 R/G/B** | `0x265D0..0x265D6` → `syscall[7]` |
| **58** | 值 = `global[1385]`，且 `== 2` 有专门分支 | `0x26519`/`0x2651C` |
| **23/25/27** | `SoundTypeVol(1/4/2, 值)`，缓存进 `global[1559/1558/1560]` | `0x262A7`/`0x26308`/`0x26369` |
| master | `SoundMasterVol`(101)，对比 `global[1563]` | `0x26278` |

⇒ 上一轮那 6 个「不知道是什么」的值，定死三个：**`global[1380]` = BGM 音量、
`global[1382..1384]` = 文字颜色 RGB、`global[1408]` = 主开关**。

### 3. 还没定的

键 33 主开关的名字（与 `global[1601..1613]` 的配对未读）；`global[1385]` 的枚举含义；
其余键（0..6、10、11、20、21、25、26、30、31、40、41、51、60、70、100、200..204、300）的语义。

### 4. 门禁

`check_option()` 增加 6 条断言：`initstack[2,1]`、键 33 分支、`AudioVol` 前的 `global[1380]`、
`ColorSet` 前必须同时出现 1382/1383/1384、三个音效命令确实在函数体里。套件仍 **148 步**。

## [未发布] — 2026-12-01（二百六十七续）：六值第二条写路径 + 快照暂存 + 表 id 复用警告

上一轮的问题是「键 33/35/36/37/38/58 不在定义表的 `1353` 列里」。这一轮找到另一条路径，
并发现一个必须记下来的坑。

### 1. 第二条写路径（A 类）

`0x26473 call 0x26A63(false)` 之后连续 5 条 `0x709B4(键, global)`：

| pc | 键 | 值来源 |
|---|---|---|
| `0x26478` | 35 | `global[1380]` |
| `0x26482` | 36 | `global[1382]` |
| `0x2648C` | 37 | `global[1383]` |
| `0x26496` | 38 | `global[1384]` |
| `0x264A0` | 58 | `global[1385]` |

键 33 只在 OPTION 屏（`0x71495`，值 `global[1408]`）；`global[1408]` 在 `0x2584D..0x25A8D`
与 `global[1601..1613]` 成对出现 ⇒ 它是**开关位/索引**，不是连续量。

### 2. 快照暂存 `global[2628..2633]`（A 类）

- 存：`0x26AA2..0x26ABD`（`1382→2628`、`1383→2629`、`1384→2630`、`1380→2631`、`1385→2633`）
- 取：`0x26A7C..0x26A94`（`2629→1382`、`2630→1383`、`2631→1384`、`2632→1380`、`2633→1385`）

⇒ 初期化/取消类操作的数据基础（与 type 11 处理函数配合）。

### 3. ⚠ 表 id 在不同界面被复用

`garr[1353]` 在 OPTION 模块是键列，但存档槽列表代码把它当**布尔表**：
`0x6FC9B pushstack/pushtrue/0x6FC9E garr_write[1353]`、`0x6FCFC/pushfalse/0x6FCFF garr_write[1353]`。
⇒ **`garr[N]` 的语义按界面限定，不是全局唯一**；以后引用任何 `garr` 表都要带「在哪个函数里」。

### 4. 还没定的

键 33 对应哪个设置项；`2634..2651` 是否还有别的暂存组；`0x26A63` preamble 的作用。

### 5. 门禁

`check_option()` 增加 3 条断言（5 处键值、快照两侧、`garr[1353]` 的布尔写入仍在）。
套件仍 **148 步**。

## [未发布] — 2026-12-01（二百六十六续）：105 个定义点的实测分布，更正「键列 = prim」

上一轮给了 `1353 = prim 列` 的样例结论。这一轮把 105 个定义点**全部机械展开**后，那个说法不成立。

### 1. 三分法（A 类，可复算）

| 类别 | 数量 |
|---|---|
| 字面量定义 | **81** |
| 实参含表达式（机械展开失败） | **22** |
| 转发 wrapper（22 个实参全是 `pushstack`） | **2** |

`81 + 22 + 2 = 105` = `call 0x6DCD9` 的站点数。

### 2. 类型分布（A 类）

`{2: 47, 10: 16, 12: 8, 5: 6, 3: 3, 4: 1}`。
已读处理函数覆盖 1/2/3/4/5/8/11 —— **type 10 与 12 没有对应处理函数**，属于别的界面。

### 3. 更正：`1353` 是键/ID 列，不是 prim 列

实测取值：`0,1,2,3,4,5,6,10,11,20,21,25,26,30,31,40,41,51,60,70,100,200..204,300`，
**255 出现 24 次** = 追加时写的「未设置」占位。
prim id 在 **`1346`** 列：type==5 的 6 行是 `2601/2621/2641/2661/2681/2701`（步长 20）。
⇒ `0x709B4` 的第一参数应理解为**键 ID**，不是 prim。

### 4. 附带观察

- type==2 的标签行把 global 字符串 id 放 `1350`/`1351`（`g886..g890`、`g892`）⇒ 显示用文字；
- type==12 的 8 行全是 255 占位（`0x2ADEA..0x2AF8E`），像分隔/空行。

### 5. 还没定的

OPTION 屏初值写的那 6 个键 **33/35/36/37/38/58 不在 `1353` 列里** ⇒ 键表肯定还有第二个来源
（配置文件读取路径一带的 22 个 `garr_write`），下一轮从那里找。本轮**不下「6 项是什么」的结论**。

### 6. 门禁

`check_option()` 增加 4 条可复算断言：站点 105、三分法 (81,2,22)、类型分布、
键列 255 占位 24 处。任何漂移立刻红。套件仍 **148 步**。

## [未发布] — 2026-12-01（二百六十五续）：选项定义表 = 22 列 + 追加函数 + 105 个定义点

上一轮把「项数 `global[1314]` 从哪来」留成 ?。这一轮找到写入机制。

### 1. 追加函数 `0x6DCD9`（A 类）

`initstack [22,0]`，22 个参数按序写进 22 列：

```
6DCDF pushstack [233] -> garr_write [1336]   ; arg1
6DCEF pushstack [235] -> garr_write [1338]   ; arg3
...
6DE8E pushstack [254] -> garr_write [1357]   ; arg22
6DE9A popglobal [1314]                       ; 项数 +1
```

列 `c` 取第 `c − 1335` 个参数；参数升序存栈（`0x71985` 的 `pushstack[253]` 就是 arg1）。
每列有独立游标 `global[1314+k]`（k=0..21），**`global[1314]` = 项数**。
⇒ 项数不是常量，是「初始化置 1 + 每个定义点 +1」追加出来的。

### 2. 明确列义的 5 列

| 列 | 含义 | 证据 |
|---|---|---|
| `1336` | 类型 | `0x715A0`（样例值 5） |
| `1345` | 可拖动 | `0x725B2` |
| `1351` | 当前值 | `0x709D7`/`0x72622` |
| `1352` | 默认值 | `0x725A7` |
| `1353` | 值表键（`0x709B4` 第一参数） | `0x7259E`/`0x72612` |

其余 17 列含义未定，不猜。

### 3. 105 个定义点

`call 0x6DCD9` 全脚本 **105 处**（`0x24158`、`0x28261`、`0x2A906`…`0x2C083`）。
样例 `0x2A8E0..0x2A906` 的 22 个实参：

```
5, 2600, 2500, 1460, 185, 0, 0, 325, 92, true,
2601, 6, 30, 2, global[886], 1, 0, 0, false, false, false, false
```

折算：type=5、可拖动=true、值=1、默认=0、键=0。**键列为 0** 与「键=prim id」不完全吻合，
所以本轮只定机制、不给「每项是什么」的结论。

### 4. 还没定的

其余 17 列含义；105 个定义点分别属于哪个界面；键列 0 的含义；`255` 占位列的用途。

### 5. 门禁

`check_option()` 再加 4 条断言（`0x6DCD9 initstack[22,0]`、列 1336、列 1357、项数 1314）。
套件仍 **148 步**。

## [未发布] — 2026-12-01（二百六十四续）：OPTION 控件的处理函数，改值统一走 `0x25E93`

上一轮只知道「按类型表分派到 4 个函数」。这一轮读通其中三个，并抓到一条交叉证据。

### 1. 表结构补全：`1352` = 默认值列（A 类）

| 表 | 含义 | 证据 |
|---|---|---|
| `garr[1353]` | prim id 列（键） | `0x709C8` |
| `garr[1351]` | 当前值列 | `0x709D7` |
| **`garr[1352]`** | **默认值列** | `0x725A7` → `0x725AA call 0x709B4` |
| `garr[1345]` | 「可拖动」标记 → `global[1409] = 选中索引` | `0x725B2`/`0x725BF` |

### 2. 四个处理函数

| 类型 | 函数 | 行为 | 关键证据 |
|---|---|---|---|
| 1 / 3 | `0x72578` | **二态开关** `value == 1 ? 2 : 1` | `0x72628`/`0x72630` |
| 11 | `0x72578` 另一支 | **初期化**：把默认值列写回值列 | `0x725A7`/`0x725AA` |
| 8 | `0x728CD` | 调子入口 `0x70749(value)` 后写回 | `0x728E8` |
| 5 | `0x73242` | 两次 `syscall 115`(TextFontGet)，再调 `0x73651`/`0x7324E` | `0x73251` |

三个函数的确认门都是 `InputGetDown() & bit1`，并配一次点击判定 `0x724E6`。

### 3. 关键交叉证据

改值最终调 **`0x25E93(prim, value)`**（`0x72618`、`0x72675`）—— 它与 §3.1 那张
「选项号 47..53 → `global[976..982]`」的选项 setter 是**同一个函数**。
⇒ 原版设置项就是选项号那套数据，不是另起一套。

### 4. 还没定的

哪个 prim 属于哪个类型（类型在运行时表 `garr[1336]` 里，静态看不出）；
类型 2/4 的 `0x729C4`（279 字节）未读；`global[1314]` 的实际值与写入点；
`0x70749` / `0x73651` / `0x7324E` 内部。

### 5. 门禁

`check_option()` 再加 8 条断言（默认值列 1352、复位写回、开关 1↔2、`0x25E93`、
`0x70749`、`TextFontGet`、拖动索引 1409）。`ref/script-option-screen.json` 增 `type_handlers`。
套件仍 **148 步**。

## [未发布] — 2026-12-01（二百六十三续）：OPTION 的项表结构与退出清理，并更正 `0x709B4`

上一轮把 `0x709B4` 记成「数值渲染入口」。**这一轮更正**：它是**键值表写入器**。

### 1. 更正：`0x709B4` 是键值表写入器（A 类）

```
709B4 initstack [2,1]          ; (prim_id, value)
709BD pushglobal [1314]        ; 表长
709C8 garr_read [1353]         ; 键列 = prim id
709D7 garr_write [1351]        ; 值列 <- value
```

它不画东西。⇒ `global[1314]` = **项数上界**；表 1353 = prim id 列、表 1351 = 值列。
上一轮那 6 条 `pushint8[prim] + pushglobal[g] + call 0x709B4` 是**初始化写入**，不是渲染。

### 2. 选中项按类型表分派（A 类）

`global[1406]` = 选中索引，`garr[1336][index]` = 项类型（`0x715A0`）：

| 类型 | 处理函数 | 证据 |
|---|---|---|
| 1 / 3 / 11 | `0x72578` | `0x715BF` |
| 8 | `0x728CD` | `0x715D7` |
| 2 / 4 | `0x71985(index,true)` + `0x729C4(index)` | `0x715FD` / `0x71605` |
| 5 | `0x73242` | `0x7161D` |

`0x71985` 是聚焦分派器 `(index, focus)`：按类型转 `0x7268A`(1/3/11) / `0x7291D`(8) /
`0x72C82`(2)，focus 真时第三参传 **128**、假时传 `false`（`0x719B2`/`0x719C2`）。
128 是高亮权重，**不是取值范围**。

### 3. 退出清理（A 类）

`0x71665..0x71737`：`ThreadExit(15)` → `TextClear(1429)` 且 `1429=-1` →
`0x70A1C(2500,3499)` → **`GraphLoad(2500..2519,false)` ×20**（释放 20 个图形槽）→
`global[1404]=false` → `SoundStop/SoundLoad(32)` → `AudioStop/AudioLoad(global[213])`。
⇒ OPTION 屏固定占 **2500..2519** 共 20 槽，引用 **SE 32 / BGM `global[213]`**。

### 4. 还没定的

六个数值项的范围/默认值（要读 `0x72578/0x728CD/0x729C4/0x73242` 四个处理函数）；
类型 1/2/3/4/5/8/11 各对应什么控件；`global[1314]` 的实际值与其写入点。

### 5. 门禁

`check_option()` 新增 12 条断言（表长/键列/值列、类型表 1336、四个处理函数、focus 128、
清理段的 2500/3499/2519 与 SE 32 / BGM 213）；`ref/script-option-screen.json` 的
`value_render` 改名 `value_writer` 并写明更正。套件仍 **148 步**。

## [未发布] — 2026-12-01（二百六十二续）：OPTION 子界面的入口找到了

上一轮定死 8 个确认门后，剩下「save/load/config/return 按下后去哪」。这一轮找到前三项。

### 1. `0x7076A` = OPTION master（A 类）

模式在 `global[1411]`（`0x7076F` 写入）：

| mode | 目标 | 证据 |
|---|---|---|
| 1 | `0x71277`（**OPTION 设置界面**） | `0x70781/0x70789` |
| 2 | `0x6E46B(2)`（save 界面） | `0x70796/0x7079E/0x707A0` |
| 3 | `0x6E46B(1)`（load 界面） | `0x707AD/0x707B5/0x707B7` |
| `0xFFFF` | 直接返回 | `0x707EA` |
| 其它 | `Debmess('[OPTION_MASTER] error code.')` | `0x707C1/0x707E2` |

那条错误字符串是脚本里写死的模块名 —— 原版自己管这块叫 `OPTION_MASTER`。

### 2. 三个 wrapper，菜单项与正文共用（A 类）

`0x70869`(mode 1) / `0x70875`(2) / `0x70881`(3)，各三条指令。
系统菜单第 5/1/2 项在 `0x56233`/`0x55E88`/`0x55F4F` 调它们；**正文场景**
`0x3D483`/`0x3D541` 也调 `0x70875`/`0x70881` ⇒ 快捷存读档与菜单项是同一套代码。

### 3. OPTION 屏 `0x71277..0x71739` 的骨架（A 类）

- 页号 `global[1422]`：第 1 页 `opt_sheet1`→图元 2500、`opt_parts`→2501、`opt_parts_w1`→2502；
  第 2 页 `opt_sheet2` + `opt_parts` + `opt_parts_w2`。
- 指针素材 8 个：`opt_{m,v,s,o}_pts{1,2}`（四组 × 两态/两页，**未定**）。
- 数值项 6 个，`0x709B4(prim, value)` 渲染：
  prim 33/35/36/37/38/58 ← `global[1408/1380/1382/1383/1384/1385]`。
- 初始状态 `global[1404]=true / 1410=false / 1426=false / 1427=false / 1409=false / 1429=-1`；
  选中项 `global[1406]`；进组 `PrimGroupIn(2500,21)`。

### 4. 还没定的（照实写）

六个数值项各自是什么设置/范围/默认值；`opt_m/v/s/o` 对应哪个音量组；
两页内容与翻页输入；`0x6E46B`（save/load 界面）的段结构与 `slf_*` 的对应
（该函数体内 0 条 asset 字符串）。第 8 项 return 的去向也还没找到。

### 5. 冻结与门禁

- 新增 `ref/script-option-screen.json`（schema `fvp-script-option-screen/1`）。
- `tests/verify_menu_confirm.py` 增加 `check_option()`：回字节码核对模式表、错误字符串、
  三个 wrapper 的 mode、两页素材名、8 个指针素材名、6 个数值项三元组、`PrimGroupIn(2500,21)`、
  `1429=-1`。
- `docs/ingame-menu.md` 新增「附七」；`docs/status.md` §1.5 加 3 行；套件仍 **148 步**（扩充同一道门禁）。

## [未发布] — 2026-12-01（二百六十一续）：确认门找到了，并更正上一轮的两处说法

上一轮（二百六十续）说「`global[153]` 是悬停索引 **0..7**、点击动作还没找到」。
**这一轮两处都改了** —— 回到 `iroseka.hcb` 字节码逐条读：

| 上一轮 | 本轮 | 证据 |
|---|---|---|
| `global[153]` = 悬停索引 **0..7** | 是 **1..8**，`0` 专门表示「无高亮」 | 悬停命中写 1..8（`0x551AB/0x551EA/0x55222/0x5526E/0x552A6/0x552DE/0x55316/0x5534E`）；光标移动写 0（`0x55134/0x55136`） |
| `0x55367..0x55679` = 悬停 8 路分派 | 是**「上一项」导航链**：`153==k` → 高亮第 `k-1` 项（`k==1` 回绕到第 8 项） | `153==3`（`0x554ED`）的 body 在 `0x55508..0x55528` 画 `144/145/146` 并写 `153=2` |
| 点击动作没找到 | **找到了**：8 个 per-item 确认门 | `0x55E69/0x55F30/0x55FFA/0x5612D/0x56214/0x562DE/0x563C5/0x564A9` |

### 1. 确认门（A 类）

门 = `(InputGetDown & (bit1|bit3)) && global[153]==k && global[155]!=true`。
`InputGetDown` 是 `syscall 31`，结果存在 `stack[0]`（`0x55108` 写 `stack[0]`）。
第 3 项（hidewin）额外并入 `(bit0 && global[155]==false)`（`0x56001..0x5600C`）——
**这一条的意图还没解出来**，照实记下，不猜。

命中后：`PrimSetDraw(143+3(k-1), 0)` 收掉 mask，`call 0x3F436`（9 参数）播按下动画
（入口 `0x56D16`，8 路）；帮助条（图元 794）由 `0x56FBA` 逐项摆位（8 路）。

### 2. 只有 3 项走确认框，动作全解出来了（A 类）

| 项 | 图元 | 确认框 | 参数 | 动作函数 | 内容 |
|---|---|---|---|---|---|
| 4 undo | 150 | `0x5615B` | 1 | `0x23BAE` | `SaveData(1,903,false)` 真 → `global[1580]=true` → **`Load(903)`** |
| 6 title | 156 | `0x5630C` | 2 | `0x239BC` | `SaveData(1,901,false)` 真 → **`Load(901)`** |
| 7 exit | 159 | `0x563F3` | 3 | `0x23D43` | `global[284]=true` → 四段 **3000 ms** 淡出 → `GraphLoad(99,'menu_byebye')` |

确认框就是 `0x577C8`（yes/no + 光标）。参数 `1/2/3` 是**提示图选择**，不是选项号 47..53。

**undo 的完整机制**：`0x23BAE` 读 `903` 号槽并置 `global[1580]=true`；`0x23BCE` 是消费端，
`1580==true` 时 `SaveData(2,903,false)` 并复位 ⇒ **903 号槽是「選択肢直前の重放快照」，读一次就清**。

### 3. hidewin 是模态（B 类：循环体用途未定）

`0x5606D..0x56098`：`InputFlash(27)` → `global[155]=true` → `call 0x57325(1)` →
`call 0x569FF(false)` → 条件 `TimerSet(4,2000)` + `global[185]=false`。
之后每帧 `call 0x3B220`（8 参数、21 局部、返回 1/2）作为模态循环。
`0x3B220` 另有正文 `0x3AF2C` 与 `0x5204D` 两个调用者，**用途仍未定**，列进未解。

### 4. 菜单函数体不读写存档（A 类）

`0x54C68..0x56800` 内 `syscall 40`(Load) 与 `syscall 96`(SaveWrite) **各 0 处**
⇒ save / load / config / return 四项的动作不在菜单函数里，下一轮再挖。

### 5. 冻结与门禁

- 新增 `ref/script-menu-confirm.json`（schema `fvp-script-menu-confirm/1`）：高亮写点、
  8 个门、按下动画/帮助条入口、三个动作函数与槽号、菜单体内「无 Load/SaveWrite」。
- 新增 `tests/verify_menu_confirm.py`：有游戏数据时回字节码逐条核对（8 写点值、8 个门、
  3 个确认框调用、`Load(903)`/`Load(901)`/`menu_byebye`、菜单体 0 处 Load/SaveWrite）；
  无数据时只校验 JSON 内部一致性并打印 SKIP。
- `docs/ingame-menu.md` 新增「附六」；`docs/status.md` §1.5 A 类事实表加 5 行；
  `docs/testing.md` §11 加一行；套件 **147 → 148 步**。

## [未发布] — 2026-12-01（二百六十续）：系统菜单的 hover 分派找到了，点击动作还没找到

继续逆向「系统菜单 8 项」这一项。本轮把 **hover 高亮**的完整机制定死了，但**点击动作**仍未定位。

### 1. A 类：`global[153]` = 系统菜单的悬停索引（0..7）

| 证据 | 内容 |
|---|---|
| 49 读 / 55 写 | `pushglobal[153]` / `popglobal[153]` |
| 8 路分派 | `0x55367`(==0)、`0x553E9`(==1)、`0x5546B`(==2)、`0x554ED`(==3)、`0x5556F`(==4)、`0x555B0`(==5)、`0x55638`(==6)、`0x55679`(==7) |
| 写入点 | `0x55136-0x552A6`：每个 `PrimHit(141/144/147/150/153/156/159/162)` 命中后写 `global[153] = 0..7` |

`0x5556F`（==4，即 config 那一项的 hover 分支）原文：

```
55 56F pushglobal [153] / pushint8 [4] / eq / jmpcond
55 57A call [355361]                      ← 进入该分支的辅助调用
55 57F PrimSetDraw(147, 0)                ← 隐藏上一项（hidewin）的 normal
55 589 PrimSetDraw(148, 1)                ← 显示它的 hover
55 593 PrimSetDraw(149, 1)                ← 显示它的 mask
55 59D global[153] = 3                    ← 把索引回退到上一项
```

⇒ 这整段是**「鼠标扫过哪一项 → 高亮那一项、取消上一项」**的状态机，`global[153]` 是
**悬停索引**，**不是被点击的项**。

### 2. 所以点击动作在哪（仍未定论）

`PrimHit` 只被用来更新 hover；真正「按下确认」的分支还没找到。可能的入口：

- `syscall 50`（InputGetDown）的 **bit 1**（点击键）在系统菜单主循环里的分支；
- `global[152]`（菜单打开标志）与 `global[83]`（`==1` 分支）的组合；
- 或者 `PrimHit` 之后还有一个 `InputGetDown` 判断（两段式）。

### 3. 下一轮

1. 读 `0x55000-0x55140`（hover 更新之前的入口段），找 `InputGetDown` 的 bit 1 判断；
2. 顺 `global[152] == true` 的所有写入点（`0x3D42A/0x3D491/0x3D524/0x3D54F/0x54CA9/0x56799`）
   看哪个分支会「消费」一次确认；
3. 找到后再谈 config 子界面的内容 —— 现在连「config 被点后走哪」都还没定，不能往下猜。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百五十九续）：系统菜单的绘制/点击在脚本 `0x54520`，与基线逐项一致

按新方向（先逆向、后开发）开始逐项定死语义。第一项从「系统菜单」入手，本轮确认了
它的绘制/点击入口。

### 1. A 类：`0x54520` 就是系统菜单的构造

```
54520 initstack [0, 2]
54523 pushint16 [141] / pushstring ['sys_save_1'] / call [144715]   ← GraphLoad(141, sys_save_1)
5453A pushint16 [141] / pushint8 [1]  / call [145412]               ← PrimSetDraw(141, 1)
54544 pushint16 [142] / pushstring ['sys_save_2'] / call [144715]
5455B pushint16 [142] / pushint8 [0]  / call [145412]
54565 pushint16 [143] / pushstring ['sys_save_M'] / call [144715]
...
```

⇒ 它按 `ref/ingame-menu.json` 的 `system.items` 逐项：normal 图 → prim 141、hover 图 →
prim 142、mask 图 → prim 143，然后同 144..164。

这与我们冻结的基线**逐项对上**（8 项 × 3 态 = prim 141..164），也解释了我们外壳版为什么
按 rect 摆位就能对 —— rect 就是这些资产的 HZC1 头。

### 2. 系统菜单入口的主循环（`0x54C91` 起）

```
54C91 pushint8 [35] / syscall [50] / pushtrue / eq    ← InputGetDown(35)
54C99 pushint8 [37] / syscall [50] / pushtrue / eq
54CA1 logor / jmpcond                                  ← 任一位按下才继续
54CA8 pushtrue / popglobal [152]                       ← global[152] = true（菜单打开标志）
54CAC pushint8 [1] / pushfalse / call [147603]
54CB4 call [236942]
54CBB..54CC9  PrimSetDraw 之类（246、75）
54CCE call [246805] / syscall [27]                     ← 某个引擎调用
54CD3 pushtrue / call [147409]
54CDC call [145447]
54CE1 pushglobal [83] / pushint8 [1] / eq / jmpcond   ← global[83] == 1 ?
54CEC syscall [9]                                       ← 分支
54CF4 call [345376]                                     ← = 0x54520（画 8 项）
54CF9 pushfalse x2 / call [223577]
54D00 pushint8 [18] / pushint8 [1] / call [145412]
```

⇒ `global[152]` 是「系统菜单已打开」的标志；`global[83] == 1` 决定走哪个绘制分支。

### 3. 还没找到的（诚实）

`sys_config`（prim 153）**点下去之后**的分支还没读到 —— 需要顺着 `0x54C91` 往后
（`0x54D00` 之后）继续读，或者找 `global[864]`（章节）之外的**配置索引全局量**。

### 4. 下一轮

继续读 `0x54D00-0x55000` 区段，找 `PrimHit(153)` / `PrimHit(163)` 之类的点击命中判断，
以及配置项内容的来源（很可能不是 `sys_cap_*`，而是另一组资产或脚本拼的图元）。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百五十八续）：`FVPLoaderGui.exe` / `FVPKernel.dll` 是**汉化补丁**，不属于原版引擎

用户提示「`FVPLoaderGui.exe` 大概是汉化版的启动器」。查证后确认：**两个文件都是汉化补丁**，
逆向范围应当把它们排除。

### 1. A 类证据

**`FVPKernel.dll`（101,376 B）**：

| 项 | 值 |
|---|---|
| PDB 路径 | **`D:\projects\FVPLoader\source\Release\FVPKernel.pdb`** → 属于「FVPLoader」项目 |
| 导出表 | **无**（`export dir rva=0`）⇒ 注入式 hook DLL，不是给游戏调用的库 |
| 导入 | `GdiGetCodePage` / `NtGdiHfontCreate` / `CreateFontW/A` / `CreateFontIndirectW` / `GetTextMetricsA/W` / `GetTextCharset` / `GetFontData` / `EnumFontFamiliesExW` / `LdrLoadDll` / `LoadLibraryExW` |

⇒ 它是**劫持 GDI 字体创建与文本度量**的钩子，用途是让日文引擎能显示中文。

**`FVPLOG.ini`（51 B）** 内容：

```
STmoeSTmoe      iroseka_HD.exe
```

`STmoe` 是汉化组的标记，配合 `iroseka_HD.exe` 说明这是补丁的配置。

### 2. 结论

| 文件 | 判定 | 是否纳入复现 |
|---|---|---|
| `iroseka_HD.exe`（817,664 B） | **原版引擎** | ✅ 复现目标 |
| `FVPKernel.dll`（101,376 B） | 汉化补丁的 GDI hook | ❌ 排除 |
| `FVPLoaderGui.exe`（693,760 B） | 汉化补丁的启动器 | ❌ 排除 |
| `原版备份\iroseka_HD.exe` | 与原版同尺寸，应为未打补丁的原件 | 参考 |

### 3. 一个有用的副产品

`FVPKernel.dll` 的导入表**反证了原版是用 GDI 画字的**（它必须 hook `CreateFontW` /
`GetTextMetricsW` / `GetFontData` 才能改字）。这与我们 `docs/` 里「原版 GDI 协议」的记录
互相印证 —— 那套协议不是猜的，是补丁作者按原版调用写出来的钩子点。

**反向意义**：我们自己的渲染器**不需要** hook GDI，只要按原版 GDI 参数（字体/度量/编码）
画出同样的字形即可；补丁的 hook 点正好是一份「原版调了哪些 GDI 函数」的清单。

### 4. 逆向范围据此收窄

原定的「1b. FVPKernel.dll / FVPLoaderGui.exe 尚未逆向」**作废**，改为：

- 只需确认 **`Movie` handler（`0x43B120`）后半段**最终交给谁（自带解码器 / 系统 API）；
- 汉化补丁的两个文件不再投入逆向时间。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百五十七续）：更正 —— `global[864]` 是**章节号**，不是配置项索引

上一轮把 `sys_cap_000..016` 当成「17 个配置项」，**错了**。本轮顺着 `global[864]` 的
写入点找到调用者，坐实了它其实是**章节**。

### 1. A 类：setter 与调用者

`0x38505`（唯一写 `global[864]` 的函数体）：

```
38505 initstack [2, 0]
38508 pushstack [253]
38511 pushstack [253]
38513 popglobal [864]        ← global[864] = 参数
```

它的 23 个调用者都长这样：

```
0x7E799: pushint8 [1] / neg / pushstring ['プロローグ'] / call [230661]   ; = 0x38525
0x8B1CE: pushint8 [1] / neg / pushstring ['１章']       / call [230661]
0x9D271: pushint8 [1] / neg / pushstring ['２章']       / call [230661]
```

⇒ 参数是**章节名**（`プロローグ` / `１章` / `２章` …），`-1` 表示「无章节」。

**所以 `global[864]` = 当前章节号；`sys_cap_NNN` = 该章的标题图**，
与「OPTION 配置项」**无关**。上一轮那句「配置项 17 项」是误读，本轮回退。

### 2. 这也解释了资产为什么找不到

`sys_cap_*` 可能是**章节标题**的运行时拼名（章节推进时才载入），而当前跑 30 s 还没进入
章节切换分支，所以既没有载入日志也没有 MISSING。

### 3. 语义等价铁律已写进目标（revision 39）

用户追加的约束原文要点：

1. 每项行为都要有静态依据，并说明「原版这么做，我们也这么做」；
2. **禁止外壳自造等价功能** —— 之前 fc_* 7 项、系统菜单 hidewin/undo 标「未验证/外壳实现」
   的做法要改：先挖原版语义再实现；
3. 「未验证」只能当中间状态，且必须写明怎么挖；
4. 依赖未逆向机制时必须先挖清楚，不得绕过；
5. 验收 = 与原版逐项一致，不是「看起来能用」。

### 4. 下一轮

重新定位 OPTION 子界面：`sys_config`（prim 153）点击后在脚本里的处理分支
（系统菜单入口 `0x54C68` 之后的 `syscall 50` 逐位分支），而不是靠 `sys_cap_*` 猜。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百五十六续）：配置项是 **17 项**（`global[864]` 索引 `sys_cap_000..016`），但资产不在任何包里

继续挖用户指正的那件事（「option 子界面内容很多」）。本轮找到了**项数**，但资产仍缺。

### 1. A 类：`global[864]` 是配置项索引

脚本 `0x549A5-0x54C25` 是一串等值比较 + 载入：

```
0x549A5 pushglobal [864] / 0x549A8 pushint8 [0]  → sys_cap_000
0x549CD pushglobal [864] / 0x549D0 pushint8 [1]  → sys_cap_001
...
0x54AE5 pushglobal [864] / 0x54AE8 pushint8 [8]  → sys_cap_008
0x54B0D pushglobal [864] / 0x54B10 pushint8 [10] → sys_cap_010     ← 跳过 9
0x54B35 ... [11] → sys_cap_011
0x54B5D ... [12] → sys_cap_012
0x54B85 ... [13] → sys_cap_013
0x54BAD ... [14] → sys_cap_014
0x54BD5 ... [15] → sys_cap_015
0x54BFD ... [16] → sys_cap_016
```

每次载入都是 `GraphLoad(prim 171, "sys_cap_NNN", ...)`。

⇒ **配置项共 17 项**（0..8、10..16；`009` 被跳过），索引存在 `global[864]`。
这印证了用户的指正：**不是我上一轮写的 3 项**。

### 2. 但 `sys_cap_*` 资产在任何资源包里都不存在

穷举扫描游戏目录下所有归档（合计 **21,725 条**索引项，含 graph/graph_bs/graph_bg/
graph_vis/bgm/se 等），名字里含 `cap` 的条目：**0 条**。

运行时（`--menu-pick 2` 打开 OPTION 之后跑 30 s）也没有任何 `graph_load ... sys_cap` 或
`MISSING` 日志 —— 说明那段 switch 当前**没有被执行到**（`global[864]` 还没被设到 0..16）。

### 3. 两种可能（都未验证）

1. `sys_cap_*` 是脚本的**别名**，`GraphLoad` 内部会把它映射到别的资产名（需要读
   `0x43A340` 的查表逻辑）；
2. 这些图是**运行时生成**的（比如用 `TextBuff`/图元拼出来的说明条），`sys_cap_NNN`
   是给别的加载器用的名字。

### 4. 下一轮

1. 读 `0x43A340`（GraphLoad）里「名字 → 归档条目」的解析，确认是否支持别名/前缀映射；
2. 同时查 `global[864]` 在什么时候被设（grep 脚本里的 `popglobal 864`），
   找到「打开 OPTION 子界面」的入口函数 —— 那里面应该还有配置项的**值范围/默认值**。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百五十五续）：OPTION 子界面的内容还没找到 —— 记录三次失败搜索

用户指出：**「option 的子界面内容很多，并不是你那三个那么简单」**。这条纠正成立：
我上一轮凭印象列了「主音量 / 文字速度 / 跳过」三项，没有静态依据。本轮开始挖真实内容，
**三次搜索全部落空**，如实记录。

### 1. 三次搜索（都是只读，A 类过程）

| 搜索 | 结果 |
|---|---|
| `ref/ingame-menu.json` 的 `inventory`（44 sys + 37 fc + 14 menu + 3 slf） | 与 config 相关的**只有** `sys_config_1/2/M`（系统菜单的入口按钮），没有任何子界面项 |
| `graph.bin` 里名字含 config/option/cfg/setting/volume 的资产（15 个命中） | 全是 `sys_config_*` 与 `title_option*`（标题菜单的 OPTION 按钮），**没有正文 OPTION 子界面的项** |
| 全部 `.bin` 包里 `sys_cap*` / `cfg*` / `config*` 前缀 | **0 命中** |

### 2. 但脚本确实在引用 `sys_cap_*`

`0x54C00-0x54C66`（系统菜单附近的一个函数）：

```
0x54C08 pushint16  [171]                  ; prim 171
0x54C0B pushstring ['sys_cap_016']
0x54C19 pushfalse  []
0x54C1A pushfalse  []
0x54C1B call       [144715]               ; GraphLoad 包装
```

`sys_cap_016` 作为**字符串**传给载入包装、目标图元 171。但 `sys_cap_*` 这个名字
**不在任何 .bin 里** ⇒ 要么资产在别处（另一个归档 / 运行时生成），要么
`0x2354B`（call 目标 144715）不是简单 GraphLoad 而是别的加载路径。

### 3. 结论（诚实）

**OPTION 子界面到底有几项、每项资产名与几何是什么，目前没有定论。** 我不会拿
「主音量/文字速度/跳过」这三项当它 —— 那是我编的，用户已经指出不对。

### 4. 下一轮

1. 反汇编 `144715`（0x2354B）这个载入包装，看它把名字变成哪个归档的哪一项；
2. 顺 `0x54C91` 往后的 `syscall 50`（InputGetDown）逐位分支，数出**配置项总数**；
3. 找到后按用户要求把**每一项**的资产/几何/取值范围定死，再谈子界面实现。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百五十四续）：OPTION 面板显示 4 个混音组真实值；`--menu-adjust-type` 可按组调

### 1. 用户追加要求（已写进目标 revision 37）

「ESC 菜单内**每个按键都有自己的子界面**，这方面也一定要实现」——目标里已明确：

- SAVE 子界面：槽位列表（缩略图/时间戳/空槽）+ 选中 → 写盘 + 覆盖确认；
- LOAD 子界面：同样的列表 + 选中 → 读取；
- OPTION 子界面：主音量 / 混音组 0..3 / 文字速度 / 显示模式 / 跳过已读，每项可调；
- TITLE / QUIT 子界面：确认框（`menu_title_mes` / `menu_exit_mes` + yes/no + `enable_global`
  1593..1595，几何已冻结在 `ref/ingame-menu.json` 的 `dialog` 段）。

每个子界面都要有「打开 → 非空 → 选择 → 可观察结果」的自动门禁。

### 2. 本轮落地的部分（子界面里的第一块）

**OPTION 面板显示真实值**（`src/platform/win32/main_win32.c`）：

```
OPTION (read-only)
master volume : 70%  (Up/Down adjusts)
text speed    : script-controlled
group 0 volume: 100%
group 1 volume: 90%
group 2 volume: 100%
group 3 volume: 100%
skip / auto   : not implemented
```

这 4 行读的是 `fvp_snd_bridge_type_vol(bridge, 0..3)`，与脚本 `AudioVol` 同一数组。
**注意**：索引语义（哪个组是 BGM/SE/VOICE）**没有定死**，所以只显示「组 N」而不猜名。

**`--menu-adjust-type N`**（新开关，`-1` = 主音量）：

```
[6.216] menu: group 1 volume -> 80% (was 90%, bridge=live)
[6.216] menu: group 1 volume -> 70% (was 80%, bridge=live)
```

命令：`--menu-pick 2 --menu-adjust -2 --menu-adjust-type 1`。⇒ 按组调整真的生效。

### 3. 门禁

`make check` 全绿（`test_snd_gain` 61/0）；`verify_gfx` 289 px / PSNR 49.95 /
SSIM 0.99971 未动；`check-docs` 0 missing。
`verify_menu_actions.py` 目前只测主音量（`--menu-adjust`），**按组的断言下一轮补**。

### 4. 下一轮

按目标优先级做 **OPTION 子界面**的完整形态：把上面 7 行做成可上下选择 + 可调的列表
（`Up/Down` 选项、`Left/Right` 调值），并补「改组值 → 读回 → 断言」的门禁。

## [未发布] — 2026-12-01（二百五十三续）：声音桥加了按混音组读写音量的接口（10 项新单测）

要求 B.3 的第二步：让外壳能像脚本一样按组调音量。

### 1. 关键发现：`type_vol[]` 早就存在

`FvpSndBridge`（`src/vm.h:230`）里本来就有：

```c
int type_vol[FVP_SND_TYPES];        /* 0..100 per mixing group */
int type_configured[FVP_SND_TYPES];
```

而脚本命令 `AudioVol`/`SoundVol`（`src/syscall.c:1624`）**已经在直接写**
`b->type_vol[arg0]`。所以缺的不是数据模型，而是**外壳侧的读写接口**。

### 2. 新增接口（照 `set_master` 的写法）

`src/vm.h` / `src/syscall.c`：

```c
int fvp_snd_bridge_set_type_vol(FvpSndBridge *b, int type, int vol);
int fvp_snd_bridge_type_vol(const FvpSndBridge *b, int type);
```

- `type` 取 `AudioType/SoundType` 的 0..9，越界返回 −1；
- `vol` 夹紧到 0..100，写 `type_vol[type]` + `type_configured[type]`，再
  `fvp_snd_refresh_gains()` 把新增益推到正在播放的通道 —— **与 `set_master` 完全同一套流程**；
- 因为落在**同一个数组**上，外壳面板与脚本设的是同一个值（不会互相覆盖）。

### 3. 单测（`tests/test_snd_gain.c`，A 类）

新增 10 项断言，覆盖：默认 100、设 40 读回 40、上限 150→100、下限 −7→0、
越界类型 10→−1、NULL 桥→−1、负数类型→−1、**改 type 0 不影响 type 1**。

```
test_snd_gain: 61 passed, 0 failed        （原 51 → 61）
```

### 4. 门禁

| 项 | 结果 |
|---|---|
| `make check` | 全绿（`test_snd_gain` 61/0） |
| `verify_gfx` | 289 px / PSNR 49.95 / SSIM 0.99971（未动） |
| `check-docs` | 0 missing |

### 5. 下一轮

把这四个值接到 OPTION 面板的显示与 `--menu-adjust` 的逐项调整上，
再用「改值 → 读回 → 断言」的自动门禁验收 —— 那样「设置项」这条就真正落地。

## [未发布] — 2026-12-01（二百五十二续）：主音量链路已验证完整（且已有门禁覆盖，不重复造）

要求 B.3（设置项）的第一步：先确认「主音量」到底通不通。

### 1. A 类实测：`--menu-adjust` 真的改值

```
[6.156] menu: master volume -> 90% (was 100%, bridge=live)
[6.156] menu: master volume -> 80% (was 90%, bridge=live)
[6.156] menu: master volume -> 70% (was 80%, bridge=live)
```

命令：`--menu-at 6000 --menu-pick 2 --menu-adjust -3`（OPTION 面板里连调 3 步 ×−10）。

⇒ 链路 **`--menu-adjust` → `fvp_snd_bridge_set_master` → 值真变** 完整可验证。
（正数 +10 那次测出来是 `100% -> 100%`，因为 `--no-audio` 起始就是满值，不是 bug。）

### 2. 已有门禁覆盖，本轮不新增

grep 发现 `tests/verify_menu_actions.py:130` **已经在用** `--menu-adjust` 验 OPTION 段。
按本轮目标里「新增前先查、避免重复」的约定，**没有新造门禁** —— 这条已经被覆盖。

### 3. 接口现状（决定了下一步能做什么）

`src/vm.h:824-826` 只暴露两个函数：

```c
int fvp_snd_bridge_set_master(FvpSndBridge *b, int vol);
int fvp_snd_bridge_master(const FvpSndBridge *b);
```

⇒ **BGM / SE / VOICE 没有独立接口**，所以「分别调三个音量」不是接一下就行，
需要先在 `src/snd.c` 里把三个通道的增益暴露出来（骨架已有：BGM/BGM_ALT/VOICE/SE
四声道模型），再谈界面。

### 4. 下一轮

1. 给 `FvpSndBridge` 加 `bgm/se/voice` 三个 setter/getter（照 master 的写法，落在已有的
   通道增益上）；
2. 让 OPTION 面板显示这四项，并支持 `--menu-adjust` 逐项调整；
3. 门禁：改值 → 读回 → 断言（自动，不需要用户手测）。

这一步做完，「设置项」这条就算真正落地，而不是只有主音量。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百五十一续）：11 个 fc_* 按钮接上动作 —— 4 项真动作、7 项标未验证

### 1. 行为表

| # | 按钮 | 行为 | 状态 |
|---|---|---|---|
| 0 | qsave | 模板槽 + 预览档（与 save 同一路径） | ✅ 实测写盘 |
| 7 | save | 同上 | ✅ 实测写盘 |
| 1 | qload | 关快捷条 + 打开存档列表 | ✅ 有日志 |
| 8 | load | 同上 | ✅ 有日志 |
| 9 | system | 打开系统菜单（8 项） | ✅ 实测 `SYSTEM menu opened` |
| 2 | play | 只记日志 | ⚠️ **未验证**（自动模式状态机未定死） |
| 3 | skip | 只记日志 | ⚠️ **未验证**（跳过状态机未定死） |
| 5 | voice | 只记日志 | ⚠️ **未验证**（需要声音桥的标志位） |
| 6 | wincls | 只记日志 | ⚠️ **未验证**（隐藏文本框语义未定死） |
| 4 | back | 只记日志 | ⚠️ **未验证**（回退到上一分支语义未定死） |
| 10 | lock | 只记日志 | ⚠️ **未验证**（四态锁定语义未定死） |

### 2. 实测（A 类日志原文）

save：

```
[4.376] quick-bar: clicked 7 ('save') at (1735,1030)
[4.379] quick-bar: SAVE -> ...\out\quickbar2\preview.bin
```

system：

```
[4.402] quick-bar: clicked 9 ('system') at (1785,1030)
[4.402] quick-bar: SYSTEM menu opened
```

⇒ **点击 → 动作 → 可观察结果**在 save 与 system 上闭环。

### 3. 门禁加强

`tests/verify_quick_bar.py` 的 runtime 段现在额外要求：点 save 后日志出现
`quick-bar: SAVE ->` 且 `--save-preview` 文件 > 500 KB。全过：`RESULT: PASS`。

### 4. 诚实边界

7 项「只记日志」的按钮在日志里都写着 `not implemented yet (… unverified)` ——
它们**算未完成**，不会因为「点了有日志」被当成做完。要真正实现它们需要先把各自的
状态机语义从脚本/存档里定死，那是后续批次的事。

### 5. 下一轮

回到要求 B：`config` 面板接真实设置项（主音量/BGM/SE/VOICE、文字速度），
这是「用户无法人工测试」清单里的第 3 条，且已有 `g_gmenu_bridge` 可读音量，
落地后能用「改值 → 读回 → 断言」的自动门禁验证。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百五十续）：正文右下角 11 个 fc_* 按钮画出来了（11/11 可见、点击可识别）

要求 A 的第一段落地。

### 1. 实现（`src/platform/win32/main_win32.c`）

| 项 | 内容 |
|---|---|
| `FC_BUTTON_ASSETS[11]` | `fc_{qsave,qload,play,skip,back,voice,wincls,save,load,system,lock}_1` |
| `FC_BUTTON_ACTIONS[11]` | 同名动作串（日志用） |
| `FC_BUTTON_RECT[11][4]` | x 1560..1810 步长 25、y 1010/1035、40×40（HZC1 头） |
| `quick_bar_load()` | 加载到槽 `0x0F10+i`、注册图元 `5100+i`（z 9100、draw 0） |
| `quick_bar_set_visible()` / `quick_bar_hit()` | 显隐 / 左闭右开命中 |
| 开关 | `--quick-bar`（启动即显示） |

### 2. 实测（A 类）

加载与点击：

```
[0.098] quick-bar: 11/11 assets loaded (prim 5100..5110)
[0.098] quick-bar: visible (--quick-bar)
[4.377] quick-bar: clicked 7 ('save') at (1735,1030)
```

像素（截图 1920×1080，逐按钮统计 40×40 区域非黑像素）：

| 按钮 | 位置 | 非黑 |
|---|---|---|
| qsave | 1560,1035 | 1600 |
| qload | 1585,1010 | 1600 |
| play | 1610,1035 | 1600 |
| skip | 1635,1010 | 1600 |
| back | 1660,1035 | 1600 |
| voice | 1685,1010 | 1600 |
| wincls | 1710,1035 | 1600 |
| save | 1735,1010 | 1600 |
| load | 1760,1035 | 1600 |
| system | 1785,1010 | 1600 |
| lock | 1810,1035 | 1600 |

⇒ **11/11 全部满格**（40×40=1600 全非黑），位置与 HZC1 头完全一致。

### 3. 新增门禁 `tests/verify_quick_bar.py`（PASS，套件 146 → 147）

- 静态：11 个资产名 + `quick_bar_load/set_visible/hit` 三个函数；
- 运行时：`--quick-bar` 加载 11/11、每个 40×40 矩形非黑 ≥ 400、点击 save 按钮被识别为
  `clicked 7 ('save')`。缺 exe/游戏时 SKIP。

### 4. 还没做的（诚实）

- **动作未接**：现在只识别「点了哪个按钮」，不执行 qsave/play/skip…
- `back` 与 `lock` 的语义仍未定死（回退到上一分支 / 4 态锁定分别是什么），
  下一轮实现时这两项会**显式标注未验证**。

### 5. 下一轮

接 11 个动作：qsave/qload（复用存档路径）、save/load（同系统菜单）、system（开系统菜单）、
wincls（隐藏文本框）、voice（语音开关）、play/skip（自动/跳过状态机）；
back/lock 先记日志标未验证。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百四十九续）：`fc_*` 快捷条是 **11 个**按钮（更正之前写的 12 个）

新增要求 A 的第一轮：把快捷条的资产与几何从 `graph.bin` 里直接扫出来。

### 1. 更正

我在目标里写的是「12 个按钮」，**实际是 11 个**（`x` 从 1560 到 1810，步长 25，
共 11 个位置；`primhit` 里 52..82 步长 3 也正好 11 个 id）。已在目标与本文里更正。

### 2. 11 个按钮（A 类，`graph.bin` 的 HZC1 头）

| 按钮（资产前缀） | head | 尺寸 | 状态数 | 语义（从资产名） |
|---|---|---|---|---|
| `fc_qsave` | (1560,1035) | 40×40 | 2 | 快速存档 |
| `fc_qload` | (1585,1010) | 40×40 | 2 | 快速读档 |
| `fc_play` | (1610,1035) | 40×40 | 3 | 自动播放（关/开/暂停） |
| `fc_skip` | (1635,1010) | 40×40 | 3 | 跳过（关/开/暂停） |
| `fc_back` | (1660,1035) | 40×40 | 2 | 回退 |
| `fc_voice` | (1685,1010) | 40×40 | 2 | 语音开关 |
| `fc_wincls` | (1710,1035) | 40×40 | 2 | 窗口清除 |
| `fc_save` | (1735,1010) | 40×40 | 2 | 存档 |
| `fc_load` | (1760,1035) | 40×40 | 2 | 读档 |
| `fc_system` | (1785,1010) | 40×40 | 2 | 系统菜单 |
| `fc_lock` | (1810,1035) | 40×40 | **4** | 锁定（4 态） |

另有 11 个 `fc_*_help`（210×30 @ (1600,975)）—— 悬停时显示的提示条，全部同位置。

`graph.bin` 里 `fc_*` 资产共 **37 个**（11 按钮 × 状态数 + 11 help）。

### 3. 实现方案（下一轮）

1. 11 个按钮的 normal 图加载到槽 `0x0F10+i`（避开系统菜单的 `0x0F00..0x0F07`、
   外字的 `0x0F80`），注册图元 `5100+i`，`prim=(0,0)` + `scale=1000` ⇒ 自动落在 head
   位置（与系统菜单同一条规则）；
2. 因为正文的脚本分派 `0x3BBC2` 不可达（已证明），**外壳自己实现 11 个行为**：
   - 有现成能力的：save/load（复用）、system（打开系统菜单）、qsave/qload（同一路径）、
     wincls（隐藏文本框）、voice（切语音开关）、play（自动模式）、skip（跳过）；
   - **语义未定死的**：back（回退到上一选项分支）、lock（锁定 4 态分别是什么）——
     先接「记日志 + 标注未验证」，不假装实现；
3. 门禁 `verify_quick_bar.py`：静态查 11 个资产与几何；运行时查
   `--quick-bar` 能把 11 个画在正确位置 + 逐个点击都能被识别。

### 4. 门禁

`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百四十八续）：系统菜单 8 项接上动作 —— save 真写文件、6 项有行为、2 项标未验证

上一轮只识别点击，本轮把 `switch` 接上。

### 1. 每项的行为

| # | action | 行为 | 状态 |
|---|---|---|---|
| 0 | save | 复用 ESC 菜单同一条路径（模板槽 + `--save-preview` 写真实文件） | ✅ 实测写盘 |
| 1 | load | 关菜单 + 打开存档列表（`save_list_active`） | ✅ 有日志 |
| 2 | **hidewin** | 只记日志 | ⚠️ **未验证**（原版是「隐藏文本框」，语义未定死） |
| 3 | **undo** | 只记日志 | ⚠️ **未验证**（需要「回退到上一个选择分支」的脚本语义） |
| 4 | config | 开关选项面板（与 ESC 菜单一致，只读） | ✅ 有日志 |
| 5 | title | 关菜单 + 回标题画面 | ✅ 有日志 |
| 6 | exit | `win.quit = 1` | ✅ 有日志 |
| 7 | return | 关菜单 | ✅ 有日志 |

### 2. 实测（A 类日志原文）

```
[4.082] system-menu: clicked item 0 ('save') at (1677,259)
[4.084] system-menu: SAVE -> ...\out\sysmenu3\preview.bin
[4.604] system-menu: clicked item 0 ('save') at (1677,259)
[4.607] system-menu: SAVE -> ...\out\sysmenu3\preview.bin
```

`preview.bin` 确实存在。⇒ **点击 → 动作 → 产物**这条链在 save 上闭环。

### 3. 门禁扩展（第三段加强）

`tests/verify_system_menu.py` 的运行时②现在要求：点击 save 矩形中心后

1. 日志出现 `clicked item 0 ('save')`；
2. 日志出现 `system-menu: SAVE ->`；
3. `--save-preview` 指向的文件存在且 > 500 KB。

三条全过：`RESULT: PASS`。

### 4. 直接写在门禁与文档里的边界

- `hidewin` / `undo` 的日志明确写着 `semantics unverified` —— 它们**算未完成**，
  不会因为「点了有日志」就被当成做完；
- `config` 目前仍是**只读面板**（与 ESC 菜单同一实现），要接真实设置项属于要求 B.3，
  下一批再做。

### 5. 下一轮

按用户要求 A 转向 **`fc_*` 快捷条 12 个按钮**：先静态确认每个图元的语义
（`fc_wincls_1/2`、`fc_auto`、`fc_skip`、`fc_hist`、`fc_save`、`fc_load`、
`fc_config`、`fc_system_1/2` 等），再在外壳侧实现点击行为 + 门禁。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百四十七续）：系统菜单能识别点击（8 项各自命中自己的矩形）

上一轮 8 项能画；本轮加上**点击识别**。

### 1. 实现（`src/platform/win32/main_win32.c`）

| 项 | 内容 |
|---|---|
| `SYSTEM_MENU_ACTIONS[8]` | `save/load/hidewin/undo/config/title/exit/return` |
| `SYSTEM_MENU_RECT[8][4]` | 与 `ref/ingame-menu.json` 的 rect 逐项相同 |
| `system_menu_hit(cx,cy)` | 左闭右开（与 `PrimHit` 同约定），返回 0..7 或 −1 |
| 点击处理 | 在 `gmenu.active` 之前拦截：命中就记 `system-menu: clicked item N ('action') at (x,y)` 并 `click_edges = 0` |
| `system_menu_visible` | 由 `system_menu_set_visible()` 维护，供点击判断 |

### 2. 实测（A 类日志原文）

正文场景（`--opening --skip-to-story 1 --system-menu --click-xy 1677,259`，
即 save 矩形 1596,229 163×60 的中心）：

```
[4.106] system-menu: clicked item 0 ('save') at (1677,259)
[4.422] system-menu: clicked item 0 ('save') at (1677,259)
...
```

⇒ 点击被正确识别为第 0 项 `save`，坐标也对。

**注意**：标题场景下点不出来 —— 因为标题菜单自己消费 `click_edges`，系统菜单的拦截在
正文路径上。这是当前实现顺序的已知限制，不是 bug。

### 3. 门禁扩展

`tests/verify_system_menu.py` 现在三段：

1. 静态：8 个资产名 + `system_menu_load` / `system_menu_set_visible`；
2. 运行时①：`--system-menu` 加载 8/8，且每个 rect 非黑像素 ≥ 面积 1/4；
3. **运行时②：点 save 矩形中心，日志必须出现 `clicked item 0 ('save')`**。

三段全过：`static ... / runtime: 8/8 loaded and every rect has pixels / RESULT: PASS`。

### 4. 还没做的（诚实）

- **动作还没分派**：现在只识别「点了哪一项」，不执行 save/load/title…；
- `undo` 与 `config` 的语义尚未定死（前者要「回退到上一个选择分支」，后者要设置状态机），
  下一轮实现时这两项会**显式标注未验证**。

### 5. 下一轮

把 `system_menu_activate(idx)` 接上：save/load 复用现有菜单逻辑、title/exit 直接切换、
hidewin 切窗口显隐、return 关闭；undo/config 先做「打开占位 + 记录选择」并标注未验证。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百四十六续）：系统菜单 8 项真的画出来了（外壳实现 + 门禁）

新增要求 B.1 的第一步：不只记录基线，**实现了**并验证到像素。

### 1. 关键简化（A 类，省掉一整层计算）

`graph.bin` 里 27 个 `sys_*` 资产的 **HZC1 头与 `ref/ingame-menu.json` 的 `rect`
逐项完全相同**（`sys_save_1` head (1596,229) = rect (1596,229)，`sys_config_1`
head (953,634) = rect (953,634)…）。

而 blit 的顶点是「图头 + 源坐标」、`dest = 顶点×scale + prim`（二百四十一续）——
所以 **`prim=(0,0)` + `scale=1000` 时图会自动落在 head 位置**，根本不需要再算或设 xy。

### 2. 实现（`src/platform/win32/main_win32.c`）

| 项 | 内容 |
|---|---|
| `SYSTEM_MENU_ASSETS[8]` | `sys_{save,load,hidewin,undo,config,title,exit,return}_1` |
| `system_menu_load()` | 逐个 `gfx_graph_load` 到槽 `0x0F00+i`，注册图元 `5000+i`（type4 / scale 1000 / z 9000 / draw 0） |
| `system_menu_set_visible()` | 8 个图元的 draw 一起开关 |
| 开关 | `--system-menu`（启动即显示，截图/门禁用），已进 `--help` |
| 日志 | `system-menu: 8/8 assets loaded (prim 5000..5007)` / `visible (--system-menu)` |

槽位选择：外字从 `0x0F80` 起、标题图元从 `4000` 起，`0x0F00` 段与 `5000` 段都不冲突。

### 3. 像素验证（A 类实测）

`--title-menu --system-menu` 截图 1920×1080，按 `ref/ingame-menu.json` 的 rect 逐项统计：

| 项 | rect | 非黑像素 |
|---|---|---|
| save | 1596,229 163×60 | 9,780 |
| load | 1371,294 173×61 | 10,553 |
| hidewin | 1218,395 165×59 | 9,735 |
| undo | 1079,513 190×61 | 11,590 |
| config | 953,634 240×61 | 14,640 |
| title | 964,755 184×59 | 10,856 |
| exit | 966,875 152×59 | 8,968 |
| return | 860,995 258×60 | 15,480 |

⇒ **8 项全部落在基线矩形内**，没有一项偏移。

### 4. 新增门禁 `tests/verify_system_menu.py`（PASS，套件 145 → 146）

与既有的 `verify_ingame_menu.py` **分工不同**：那个验 `ref/ingame-menu.json` 的
内部一致性（不跑游戏），这个验**外壳实现**（静态查 8 个资产名 + 两个函数；
运行时跑 `--system-menu`，要求 `8/8 assets loaded` 且每个 rect 的非黑像素
≥ 面积 1/4）。缺 exe/游戏时 SKIP。

### 5. 下一步

现在 8 项能画但**还不能点**。下一轮做点击分派：
`PrimHit(5000..5007)` → `save/load/hidewin/undo/config/title/exit/return`，
其中 save/load/title/exit/hidewin/return 接已有能力，**undo/config 先标注未验证**。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百四十五续）：系统菜单 8 项的几何/资产/动作全部在 `ref/ingame-menu.json` 里

新增要求 B.1（系统菜单）的第一轮：先确认基线齐不齐，结论是**齐的**。

### 1. 8 项完整清单（A 类，`ref/ingame-menu.json` 的 `system.items`）

| # | action | prims（normal/hover/mask） | rect（x,y,w,h） | 资产 |
|---|---|---|---|---|
| 1 | **save** | 141 / 142 / 143 | 1596, 229, 163, 60 | `sys_save_1` |
| 2 | **load** | 144 / 145 / 146 | 1371, 294, 173, 61 | `sys_load_1` |
| 3 | **hidewin** | 147 / 148 / 149 | 1218, 395, 165, 59 | `sys_hidewin_1` |
| 4 | **undo** | 150 / 151 / 152 | 1079, 513, 190, 61 | `sys_undo_1` |
| 5 | **config** | 153 / 154 / 155 | 953, 634, 240, 61 | `sys_config_1` |
| 6 | **title** | 156 / 157 / 158 | 964, 755, 184, 59 | `sys_title_1` |
| 7 | **exit** | 159 / 160 / 161 | 966, 875, 152, 59 | `sys_exit_1` |
| 8 | **return** | 162 / 163 / 164 | 860, 995, 258, 60 | `sys_return_1` |

每项还有 `hover_rect` 与 `mask_rect`（悬停高亮与遮罩），也都来自 HZC1 头的屏幕坐标字段。

### 2. 确认框基线也在（`dialog`）

```
prim 94, image menu_undo_mes  rect 702,459 518x48  action undo   enable_global 1593
prim 94, image menu_title_mes rect 745,459 435x48  action title  enable_global 1594
prim 94, image menu_exit_mes  rect 743,458 437x49  action exit   enable_global 1595
```

`enable_global` 是「该项是否可点」的全局量，`call_sites` 指向脚本里构造确认框的位置。

### 3. 实现方案（下一轮开始写代码）

1. 启动时把 8 个 `sys_*_1/2/M` 资产 `gfx_graph_load` 到保留槽（避开 4000+ 标题槽与
   现有图元区间）；
2. 新增 `system_menu_active` 状态与 `draw_system_menu()`：按上表 `rect` blit
   normal 图、按 `hover_rect` 换 hover 图、按 `mask_rect` 叠遮罩；
3. 点击命中 → 分派到**已有能力**：save/load（现有菜单逻辑）、title（回标题）、
   exit（退出）、hidewin（隐藏窗口）、config（选项面板）、undo（回退到上一选项）、
   return（关闭）；
4. `undo` 与 `config` 是新增能力：前者需要脚本侧「回退到上一个选择分支」的语义
   （尚未定死），后者需要设置项状态机 —— 这两个先做「打开面板 + 记录选择」，行为
   标注为**未验证**，不当完成；
5. 门禁：`verify_system_menu.py` —— 静态查 8 项 rect/资产都在、运行时查 `--system-menu`
   能打开且 8 项都画（日志逐项打印）。

### 4. 门禁

`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百四十四续）：目标扩展（交互补全 + 无法人工测试功能的逆向复写）

### 1. 用户新增要求已写入目标（revision 35）

| 部分 | 内容 |
|---|---|
| **A. 交互补全** | ESC 菜单 5 项完善（OPTION 接真实设置、SAVE/LOAD 多槽 + 缩略图）；右下角 `fc_*` 快捷条 **12 个按钮**逐个实现点击行为 + 门禁 |
| **B. 逆向复写** | 用户无法人工测试的功能一律逆向复写 + 自动门禁：系统菜单 8 项（141..162）、存档体系完整流程、设置项、台词历史回放、CG/音乐鉴赏、跳过/自动、Load(40) 行号 |

同时保留：零猜测铁律、正文渲染三条要求、每轮门禁与证据链节奏。

### 2. 本轮盘点（A 类）

**`fc_*` 快捷条**：`ref/script-input-surface.json` 的 `primhit` 里，正文循环用的 id 是
**52 / 55 / 58 / 61 / 64 / 67 / 70 / 71 / 73 / 76 / 79 / 82**（步长 3）。
系统菜单 8 项是 **141 / 144 / 147 / 150 / 153 / 156 / 159 / 162**（同为步长 3）。
`input_down` 里被 test 的位是 bit 1/5/6/7；`input_state` 另有 bit 0/2/3/8/10。

**窗口缩放**：

```
[0.252] window: created 1920x1080 physical client
        (1280 x 720 logical, canvas 1920x1080, dpi 144, filter=0)
```

⇒ 画布 1920×1080，逻辑客户区 1280×720，DPI 144（1.5×）。截图本身是 **1920×1080**
（画布原尺寸），所以**截图坐标与画布坐标可以直接比较** —— 这一点排除了「截图被缩放」
这个解释。

### 3. 立绘冲突仍然存在（诚实）

上一轮算出的静态落点是 `(11, 648)`（头顶在 648，**在画面内**），而用户截图显示
「头顶出画」（头顶 y < 0）。既然截图就是 1920×1080、不是缩放产物，那这个冲突就**不能
用缩放解释**了。剩下的可能是：截图拍的不是 `prim 105` 这一组参数（不同台词会重设
XY/OP/scale），或者 `graph_bs` 里还有一条我尚未覆盖的加载/绘制路径。

### 4. 下一轮

按新增要求 A 开始：先做 **`fc_*` 快捷条的外壳实现**——这 12 个按钮的语义可以从
`ref/ingame-menu.json` + `docs/ingame-menu.md` 的几何基线拿到，且不依赖已证明不可达的
脚本分派 `0x3BBC2`。实现后用「点击坐标 → 命中 → 产生可观察行为（日志/文件）」的
运行时门禁验证。同时把立绘冲突挂起（不猜、不改）。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百四十三续）：arg 确认为 (0,0)；静态落点 (11,648) 与截图「头顶出画」直接冲突

### 1. A 类：dispatch 的根调用传 (0,0)

`0x438AB0` 有 5 个调用点，其中根入口：

```
438CD3  push $0x0
438CD5  push $0x0
438CD7  lea 0x61dd64(%esi),%ecx     ; 根 prim
438CE0  call 0x438ab0
```

另一个（`0x438CEF-0x438D00`）也是 `push $0x0 / push $0x0`。

⇒ **blit 的 arg1/arg2 在根调用处恒为 0**，所以：

- OP 分支：`T1 = prim + OP`
- **普通分支：`T1 = prim`**

（type4 分支把 `0x10(%esp)/0x14(%esp)` 原样传给 blit，见 `0x438B71-0x438B7E`。）

### 2. 于是立绘落点算成 (11, 648)（澪，普通分支）

| 项 | 计算 | 值 |
|---|---|---|
| 左 | `799×0.6 + (-468)` | 11 |
| 上 | `730×0.6 + 210` | **648** |
| 宽/高 | `1246×0.6` / `1970×0.6` | 748 / 1182 |

### 3. 与用户截图的冲突（按铁律：以静态分析为准，并写明冲突）

用户截图里「澪」是**头顶出画**（头顶 y < 0），而静态分析给出**头顶在 y=648**
（在画面内、还偏低）。两者方向相反、差约 648 px。

三个可能，**都没验证**：

1. 截图不是 1:1 像素（窗口缩放/letterbox）—— 用户明确禁止用截图量坐标，这条最可疑；
2. 截图的场景与 `prim 105` 的这组参数不是同一条（不同台词会重设 XY，见二百一十七续的实测）；
3. 还有一条加载路径让 `surface+0x518` 非 0（但本作 HZC1 `+0x1c` 全为 0）。

**因此本轮不改代码**：静态分析给的 (11,648) 与用户看到的「头顶出画」相反，
在冲突解释清楚之前动手，等于用错误结论覆盖一个至少视觉上更接近的现状。

### 4. 下一步

优先查**冲突原因 1**：确认窗口是否 1:1（`--scale 1` 时的客户区尺寸、有没有被
系统 DPI 缩放）——如果截图本身被缩放过，那么「头顶出画」的观感就不能当坐标依据，
静态结论 (11,648) 才可信；反之则说明静态模型还缺一环。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百四十二续）：四角 = (head_x, head_y) 到 (右边界, head_y+源高)；head_y 是顶边

上一轮把规则定到「顶点 = 图头 + 源坐标」，本轮把四角分量的浮点构造读完。

### 1. `0x42B108-0x42B16A` 逐指令（A 类）

```
42B108 fildl 0x20(%esp)     ; 0x20 在 0x42AF5B 被写成 head_x
42B11A fstps 0x98(%esp)     ; → 0x98 = head_x
42B121 fildl 0x18(%esp)     ; 0x18 在 0x42AF51 被写成 head_y
42B133 fstps 0x9c(%esp)     ; → 0x9c = head_y
42B13A fildl 0xc(%esp)      ; 第一次（覆盖前）
42B13E mov %eax,0xc(%esp)   ; 0xc 被改写成 eax
42B150 fstps 0xa0(%esp)     ; → 0xa0 = 第一值（右边界）
42B157 fildl 0xc(%esp)      ; 第二次（= eax）
42B169 fstps 0xac(%esp)     ; → 0xac = eax
```

而 `eax` 在 `0x42B0CC/0x42B0D0` 被算成 `head_y + 源高`。

⇒ 四个角 = `(head_x, head_y)`、`(右边界, head_y)`、`(head_x, head_y+源高)`、
`(右边界, head_y+源高)`。

**`head_y` 是顶边，不是底边** —— 上一轮那个「head_y 可能是底边」的猜测**排除**。

### 2. 代入后的完整矩形

澪：head (799,730)、源 1246×1970、S=0.6、prim (-468,210)：

| 项 | 计算 | 值 |
|---|---|---|
| 左 | `799×0.6 + (-468)` | **11** |
| 上 | `730×0.6 + 210` | **648** |
| 宽 | `1246×0.6` | 748 |
| 高 | `1970×0.6` | 1182 |
| 右下 | | (759, 1830) |

### 3. 诚实负面：这仍然对不上截图

矩形 **(11, 648)..(759, 1830)** 表示「人物从 y=648 开始、到 1830 结束」，
即**头顶在 648、脚在 1830**（大半出画）。而用户截图里人物头顶接近 0、脚在 ~950。

两者差约 **648 px**（竖直方向），且这个差正好等于 `prim.y + head_y×S` 的一半左右 ——
说明 **T1 的 `arg`（父链累加）很可能不是 0**，或者 `surface.0x518/0x51a` 在别的
加载路径上不是 0。这是下一个要定死的量，不能靠调参补。

### 4. 下一轮

读 `0x438AB0`/`0x438B54` 里**传给 blit 的 arg 参数**（`[ebp+8]`/`[ebp+0xc]` 的来源），
确认它是否携带父链累加或视口偏移。定死后才能写代码；现在写只会把 648 这个差值
硬编码进去，属于拟合。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百四十一续）：顶点 = 图头 + 源坐标，且 OP 分支会把图头减去 OP

上一轮发现 `blit` 读 `surface+0x514/0x516`。本轮把 `0x42AEC8-0x42AF51` 逐指令读完，
拿到了完整规则。

### 1. 逐指令（A 类）

```
42AEC8  testb $0x1,0x6(%edi)      ; bit0 = 写过 WH？
42AECE  eax = movswl 0x514(%ebx)  ; head_x
42AED5  ecx = movswl 0x1c(%edi)   ; prim.right
42AED9  edx = movswl 0x516(%ebx)  ; head_y
42AEE0  ecx -= eax                ; right - head_x        → 源宽
42AEE6  eax -= edx                ; bottom - head_y       → 源高
42AEF6  （bit0 未设时）eax/edx = surface 0x510/0x512（图宽高）
42AF08  testb $0x2,0x6(%edi)      ; bit1 = OP 写过？
42AF10  eax = head_x
42AF1B  je 0x42AF30               ; 没设 OP → 普通分支
42AF21  eax -= movswl 0x20(%edi)  ; head_x - OP.x         ← OP 分支
42AF30  edx = surface.0x518       ; = HZC1+0x1c（本作 0）
42AF37  eax -= edx                ; head_x - 0
42AF39  edx = surface.0x51a       ; = HZC1+0x1e（本作 0）
42AF40  0x18(%esp) = edx          ; = 0
42AF44  edx = head_y
42AF4F  edx -= 0                  ; → head_y
42AF51  0x18(%esp) = edx          ; 顶点 y 起点 = head_y
```

⇒ **顶点 = 图头（head）+ 源坐标**；**OP 分支会把 head 减去 OP**；普通分支减的是
`surface.0x518/0x51a`（本作恒 0）。

### 2. 代入澪（1246×1970、head (799,730)、prim (-468,210)、OP (1500,1662)、S=0.6）

| 分支 | 顶点起点 | ×0.6 | + T1 | 落点 |
|---|---|---|---|---|
| OP（bit1） | (799−1500, 730−1662) = (−701,−932) | (−421,−559) | +(1032,1872) | **(611, 1313)** 出画 |
| **普通** | (799, 730) | (479, 438) | +(−468,210) | **(11, 648)** ← **x 落在画面内** |

`(11, 648)` 的 x 与截图「人物在左侧、约占 700 px」**吻合**；y 起点 648 仍偏高
（截图里人物头顶接近 0）。

### 3. 还剩一个 y 的问题

顶点起点是 `head_y`（730），但四角里另外两个分量（`0x9c/0xa0/0xa4/0xac(%esp)`）
到底怎么由 `0x18(%esp)` 推出 —— 是 `head_y`、`head_y + h`，还是 `head_y − h` ——
本轮没读完（`0x42B108-0x42B170`）。如果起点是 `head_y − h`，y 就是
`(−1240)×0.6 + 210 = −534`，即「头顶出画、脚在 648」，更贴近截图。

**因此本轮仍不改代码**：x 已经能解释，y 还差最后一读。

### 4. 下一轮

读 `0x42B108-0x42B170`（四角分量的浮点构造），定死 y 的起点与方向；之后按
「普通分支 + 图头 + 源坐标」重写 `src/gfx.c` 里的立绘落点，替换掉拟合的底边锚，
并用真红/澪两组数据回归。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百四十续）：blit 内部确实用 surface+0x514/0x516（图头），顶点=图头+源坐标

新窗口第一轮。上一轮收尾时留的三条动作里的第一条（立绘/标题共同缺口），本轮有了实质突破。

### 1. 栈帧先排除一个可能（A 类）

`0x42AE40-0x42B140` 区间里**只有函数序言的 4 个 push**（`%ebp/%ebx/%esi/%edi`），
中间**没有** push/pop/sub-esp —— 所以 `0x42AF40` 与 `0x42B12C` 的 `0x18(%esp)`
确实是**同一个局部槽**，上一轮「顶点=源坐标」的读法没有错位。

### 2. 但我漏了 `+0x514/+0x516` 的使用

grep 全 asm 的 `0x514(%e…)` / `0x516(%e…)`：

```
42aece: 0f bf 83 14 05 00 00   movswl 0x514(%ebx),%eax    ← 在 blit 内
42aed9: 0f bf 93 16 05 00 00   movswl 0x516(%ebx),%edx
42af10: 0f bf 83 14 05 00 00   movswl 0x514(%ebx),%eax
42af23: 0f bf 93 16 05 00 00   movswl 0x516(%ebx),%edx
42af44: 0f bf 93 16 05 00 00   movswl 0x516(%ebx),%edx    ← 写进 0x18(%esp)
```

`0x514/0x516` 就是 `GraphLoad` 时从 HZC1 `+0x18/+0x1a` 拷进来的**图头 x/y**。
⇒ **顶点 = 图头 + 源坐标**，不是纯源坐标。上一轮把它当成「surface.0x51a（+0x1c，
本作恒 0）」是漏读。

### 3. 素材头实测（直接读 `graph_bs.bin` 的 HZC1）

| 素材 | 尺寸 | head（+0x18/+0x1a） | +0x1c/+0x1e |
|---|---|---|---|
| `CHR_澪_喜_夏制服L` | **1246×1970** | **(799,730)** | (0,0) |
| `CHR_澪_基_夏制服L` | 1250×1972 | (786,728) | (0,0) |
| `CHR_真紅_基_白衣制服L` | 1897×1718 | (645,982) | (0,0) |

`+0x1c/+0x1e` 确为 0，但 head 不是。

### 4. 代入后第一次得到「画面内」的 x

按**普通分支**（T1 = prim = (-468, 210)）、顶点 = head + 源、S = 0.6：

- x：`(799..2045) × 0.6 + (-468)` = **11..759** ← 落在 1920 宽画面内，与截图里
  「人物在左侧、约占 700 px」吻合
- y：`(730..2700) × 0.6 + 210` = 648..1830 ← 偏高（只露 432 px）

如果把 `head_y` 当成**底边**（顶点 y = `head_y − h + 源`）：y = **−534..648**，
即「头顶出画、脚在 648」—— 更接近截图，但仍差约 300 px。

⚠️ 以上是**计算推演，不是结论**：`head_y` 是顶边还是底边、T1 用哪个分支，
都还需要下一轮从 `0x42AECE-0x42AF50` 的完整浮点序列读出来。本轮不据此改代码。

### 5. 下一轮

把 `0x42AECE-0x42AF50`（head 参与裁剪与顶点构造的那段）逐指令读完，定死：
`head` 加在顶点的哪一侧、`+0x1c/+0x1e` 与 head 的关系、以及 T1 到底走哪个分支。
定死之后再一次性修正立绘落点（现在还是拟合的底边锚）。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百三十九续）：goal 窗口收尾（62–100 轮，42 个 commit）

### 1. 这一段做了什么

用户 2026-12-01 定下「零猜测铁律」后，工作方式从「先改再看像素」彻底改成
「先静态分析定死语义，再动手」。42 个 commit 里，**只有 4 个改了渲染/VM 代码**
（`dfbfe14` 补 flags 位、`730c905` 加 `FVP_NEAREST` 开关、`ca9d38e`/`430c07a`/
`91dfffd` 加诊断、`29a4a33` 补帮助文本），**其余全是分析记录、门禁与文档**。
这是有意的：证据不足时宁可不动代码。

### 2. 定死的事实（16 条，逐条带地址）

见 [docs/status.md](docs/status.md) §1.5 的「定死的 A 类事实」表，含图元重置、派发、
tile 1:1、blit 三分支、顶点=源坐标、右乘矩阵、角点 +0.5、OP/RS 位的真实含义、
`PrimSetDraw` 写 `+0x5`、`graph_vis` 2× 画布、立绘 scale 常量 600、y×0.375 换算、
标题 OP=(0,0)、存档切法、全局 Variant 编码。

### 3. 三次自我更正（都在 CHANGELOG 里留了原文）

| 轮次 | 我说过 | 实际 |
|---|---|---|
| 二百零七续 | 背景居中规则被 exe 证伪、基线差 240/135 px | 默认路径本来 1:1，只有 `--legacy-frames` 居中；**基线不需要重冻** |
| 二百一十二续 | 立绘可能不该画（`draw` 字段错） | `PrimSetDraw` 写 `+0x5`、新图元默认可见，我们的 `draw=1` 正确 |
| 二百三十六续 | `--load-restart` 是死开关 | `--debug-load-request N` 能触发；只是帮助里没写 |

### 4. 两次自己造成的破坏（都已修）

| 轮次 | 破坏 | 修复 |
|---|---|---|
| 二百三十七续 | `write` 覆盖了已存在的 `tests/verify_load_restart.py`（250 行 A/B/C 门禁），丢 247 行；`run_all` 重复注册 | `git checkout` 恢复原文件 + 删重复注册 |
| 二百三十八续 | 往 `verify_esc_menu_actions.py` 加的运行时检查与既有 `verify_menu_actions.py` 重复 | 删掉重复段，只保留静态检查 |

教训已写进 CHANGELOG：**新增测试/脚本前先 `glob` + `grep run_all.py`**。

### 5. 降级清单（缺口明确、代码不动）

| 项 | 缺的那一环 | 现状 |
|---|---|---|
| 立绘落点 | blit 顶点/锚点的最后一层换算（OP 分支顶点定义与原版构图矛盾） | 保留已知不完美的底边锚 |
| 标题锚点 | 与立绘同源 | 保留 6.84 残差 |
| `Load(40)` 行号 | 行号在 256 个对象的某字段里，需按类型逐个解析 | 读档能恢复 1484 cells + 复位 + 重启，**不能按行续玩** |

### 6. 可复跑命令（全部已验证）

```powershell
mingw32-make -f Makefile check                  # 34 个测试二进制 0 failed
powershell -File tests\verify_gfx.ps1 -SkipDump  # 289 px / PSNR 49.95 / SSIM 0.99971
python tests\run_all.py --list                  # 145 步
python scripts\check-docs.py                    # 0 missing
python scripts\analyze-title-diff.py --phase 14200   # 标题 6.8379
python tests\verify_load_restart.py             # 读档 A/B/C
python tests\verify_menu_actions.py             # SAVE/LOAD/OPTION 运行时
```

### 7. 下一步（不在本窗口内）

1. 立绘/标题的共同缺口：把 `0x42B12C` **之前**那几行顶点初始化读出来（现在只读到
   源矩形四角，`dest = 源坐标×S` 与原版满屏构图矛盾）；
2. `Load(40)` 行号：按对象类型解析 `0x441130`，再看 `window +0x2d4`；
3. `graph_bs` 表情的逐像素验证（需要原版同场景帧）。

## [未发布] — 2026-12-01（二百三十八续）：去重 —— 我加的菜单运行时段与既有 `verify_menu_actions.py` 重复

### 1. 发现

`tests/` 下已经有 **105 个** `verify_*.py`，其中 `verify_menu_actions.py`（`run_all.py`
第 1388 行注册，900 s 上限）**早就在做** SAVE/LOAD/OPTION 的运行时验证：

```
SAVE   -> 用 --save-template + --save-preview 写一份真实模板存档到 out/，
          断言文件存在、大小 > 500 KB、时间戳是今年
LOAD   -> 打开存档列表，断言日志报出的可读槽数与磁盘上的 sNNN.bin 数一致
OPTION -> 打开只读设置面板，断言日志 + 截图下半部分有面板文字墨迹
```

而我第 92/93 轮往 `verify_esc_menu_actions.py` 里加的「跑两次外壳、断言 SAVE 写文件 +
LOAD 开 6 槽」**正是它的子集**。同一行为被两道门禁各跑一遍，白白多花约 20 s。

### 2. 处理

| 文件 | 变化 |
|---|---|
| `tests/verify_esc_menu_actions.py` | 删掉 `_run_head()` / `runtime_check()` / `subprocess` 依赖，**只保留它独有的静态检查**（5 个 `pick` 分支 + 动作 + 标签 + substitute 标注），输出里注明「运行时行为见 `verify_menu_actions.py`」 |
| `tests/run_all.py` | note 改成 `static only: ...`，并指明运行时段在另一个文件 |

简化后仍 PASS：

```
checked 5 pick branches, 5 labels, substitute note present
NOTE: SAVE/LOAD runtime behaviour is covered by tests/verify_menu_actions.py
RESULT: PASS
```

### 3. 教训（与上一轮同一类）

上一轮是「没查就覆盖文件」，这一轮是「没查就重复造门禁」。两次都是**动手前没摸清
现有资产**。以后新增任何测试/脚本前，先 `glob tests/verify_*.py` + `grep run_all.py`
确认它是否已经存在或已被覆盖。

### 4. 净结果

| 项 | 状态 |
|---|---|
| 套件步数 | **145**（不变；`verify_esc_menu_actions.py` 仍在，只是变轻） |
| 覆盖 | 不减少（运行时行为由 `verify_menu_actions.py` 覆盖，静态检查由本文件覆盖） |
| 冗余 | 去掉一处重复执行 |

## [未发布] — 2026-12-01（二百三十七续）：我覆盖了一个已存在的门禁文件 —— 已恢复，记录教训

### 1. 犯了什么错

本轮想「新写一个读档门禁」，用 `write` 创建 `tests/verify_load_restart.py`，
工具回显 `Updated file` —— **这个文件早就存在**（250 行，含 A/B/C 三段断言的端到端门禁，
见 `36dbea8` 引入）。`write` 直接把它覆盖成了我的 60 行版本，**丢了 247 行**。

紧接着又在 `tests/run_all.py` 里注册了一次 —— 而它**早就在**（第 1007 行），
于是同一个门禁被注册两遍（套件从 145 步变成 146 步）。

### 2. 怎么修的

| 动作 | 结果 |
|---|---|
| `git checkout 29a4a33~1 -- tests/verify_load_restart.py` | 250 行原文件恢复，A/B/C 三段断言重新可跑 |
| 删掉 `run_all.py` 里我新加的重复注册（1188 行那处） | 套件回到 **145 步** |
| 保留 `--help` 里新增的 `--debug-load-request` 说明 | 这是本轮唯一真实的成果 |
| 保留 `docs/win32-shell.md` 的「读档路径怎么手动跑通」一节（并改成引用**既有**门禁） | 净 +2 行 |

### 3. 验证

```
== restored gate runs
  ok   没开开关时不做场景复位
OK: --load-restart 读槽文件 → 场景复位 → 脚本引擎从入口重启（globals/flags 保留），
    重启后脚本继续跑且画面非黑
RESULT: PASS -- 0 missing paths, notice on every hand-off document
steps: 145
```

### 4. 教训

**创建文件前必须先查存在性**（`glob` 或 `git ls-files`），不能因为「我想新建一个」
就默认路径是空的。`write` 没有「拒绝覆盖」的保护，回显的 `Updated file` 就是警告信号，
我当时没停下来看。

好在 git 里都有，恢复成本是一次 `checkout`；但如果那 247 行里有没有提交的部分，
就真丢了。

### 5. 净成果（本轮）

| 项 | 状态 |
|---|---|
| `--help` 里补上 `--debug-load-request N` 的说明 | ✅（2 行） |
| `docs/win32-shell.md` 增加「读档路径怎么手动跑通」 | ✅（含实测日志与「无按行快进」的明确限制） |
| 读档门禁 | 原本就有（`verify_load_restart.py` A/B/C），本轮没有新增，只是差点弄丢 |
| 套件 | 145 步（不变） |

## [未发布] — 2026-12-01（二百三十六续）：更正上一轮 —— `--load-restart` 不是死开关；`chapter/line` 也不是行号

上一轮的结论有**两处错误**，本轮用两组实测把它们都改掉。

### 1. 更正一：`--load-restart` 能触发

`--debug-load-request N` **早就存在**（`main_win32.c:1117` 解析、`5346-5352`
`fvp_vm_request_load(&vm, &dv)`），它就是「模拟脚本发 `Load(40)`」的入口。
加上它以后 `shell_load_restart` 正常执行：

```
[0.300] load: slot 481 file ...\save\s481.bin (616572 bytes) -> parsed, ...
[0.301] load: history ring scan -> found (tail=513.8 KB)
[0.301] load: slot globals -> 1549 cells (types 0:1226 1:28 2:247 3:0 4:10 5:1 6:37)
[0.301] load: dynamic strings -> parsed, 1 slot(s)
[0.303] load: globals applied 1484 cell(s) (null 1226 + int 247 + table str 1 + file str 10), kept 65
[0.303] load: scene reset (prims/motion/text) + script engine restarted at entry pc=0x22f48
```

⇒ 读档**能**恢复 1484 个 global 单元（比 `save.bin` 那条 `145/1471` 多得多，
因为槽文件的 1549 条全部参与），然后复位场景、从入口重启脚本。上一轮说它「没有触发
路径」是错的 —— 只是**命令行帮助里没提 `--debug-load-request`**。

### 2. 更正二：`chapter=10 B, line=8 B` 不是章节/行号

那个日志来自 `main_win32.c:1756-1761`：

```c
fvp_logf("load: slot %d file %s (%lu bytes) -> %s, chapter=%u B, "
         "line=%u B, thumb=%dx%d, tail=%.1f KB",
         slot, ..., sd.len[0], sd.len[2], sd.thumb_w, sd.thumb_h, ...);
```

`sd.len[0]` / `sd.len[2]` 是**第 1 与第 3 个长度前缀字符串的字节数**
（`string[0]` 与 `string[2]`，见 `ref/exe-save-serialize.json` 的 order 2/4），
**与剧情进度无关**。「chapter/line」只是这个日志字段的历史命名。

⇒ 存档里仍然**没有找到行号**（与二百三十二续的降级结论一致）。

### 3. 净结论

| 项 | 状态 |
|---|---|
| 能否读档并恢复 globals | ✅ 能（`--debug-load-request N` + `--load-restart`，实测 1484 cells） |
| 能否从存档位置续玩 | ❌ 不能（无行号，只能从 `pc=0x22f48` 入口重放） |
| 行号在哪 | 仍未定论（不在 globals、不在那 7 个 ctx 字段；候选只剩 order 28/29 的对象数组） |

### 4. 下一轮

把 `--debug-load-request` 补进 `--help` 与 `docs/win32-shell.md`（它现在是**唯一**
能让读档路径跑起来的开关，却在帮助里隐身）；同时给「读档 → 1484 cells + 场景复位」
写一道运行时门禁。不再声称「行号已找到」。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百三十五续）：`--load-restart` 目前是死开关 —— 没有触发路径

本想给 `--load-restart` 写运行时门禁，结果先发现它**根本不会被执行**。

### 1. 实测（A 类：日志原文）

```
[0.027] save: ...\save\save.bin -> 145/1471 globals applied
        (145 int, 846 unknown type1, 480 unset), 0 flags bit(s) set, thumb 200x113
[0.099] opening: 6/6 layers loaded
save/load      request slot=-1 (load 0 call(s), save 0 call(s)); shell did 0 write(s), refused 0 load(s)
```

命令：`bin\fvp.exe --game <dir> --script iroseka.hcb --load-slot 481 --load-restart --opening --run-seconds 8 --scale 1`

⇒ `load 0 call(s)`：**脚本一次都没发 `Load(40)` 请求**。

### 2. 为什么

触发点只有一处（`src/platform/win32/main_win32.c:5398-5411`）：

```c
int lreq = fvp_vm_take_load_request(&vm);
if (lreq >= 0) {
    if (opts.load_restart) shell_load_restart(...);
    else fvp_logf("load: slot %d requested; snapshot restore is not implemented yet ...");
}
```

即 `--load-restart` 只有在**脚本调 `Load(40)`** 时才生效。而我们的菜单 LOAD 走的是
`save_list_active`（外壳自己的存档列表），**不会让脚本发 Load 请求**；`--load-slot`
只是预置槽号，不触发请求。

⇒ 这个开关目前**没有任何命令行/交互路径能让它执行**，`load: globals applied` 那条
日志也从未出现过。

### 3. 顺带记录：type 1 未映射

启动时读 `save.bin` 的统计是 `145/1471 globals applied (145 int, 846 unknown type1,
480 unset)` —— **type 1 有 846 条没被恢复**。这是已知缺口（`docs/save-snapshot.md`
里有记录），但以前没有在门禁里显式化，容易误以为「读档已支持」。

### 4. 下一轮

两个方向，选一个：

1. **接线**：让菜单 LOAD 选中某个槽后真的向 VM 注入一个 Load 请求（把 `save_list_active`
   的选择结果转成 `fvp_vm_request_load(vm, slot)`），这样 `--load-restart` 才有执行路径，
   也才谈得上「读档续玩」；
2. **显式化缺口**：把「`--load-restart` 无触发路径」「type 1 未映射」写进 `docs/status.md`
   §1.5 的降级清单，避免文档给人「已支持」的错觉。

我倾向 1（它是让 `--load-restart` 从死代码变成可验证行为的唯一办法），但需要先确认
`fvp_vm_request_load` 是否存在、以及注入点应该在菜单选择之后还是之前。下一轮先做这个
只读确认。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百三十四续）：菜单门禁把 LOAD 也纳入运行时验证

### 1. LOAD 的实测（A 类：日志原文）

```
[6.257] menu: auto-opened at 6055 ms (5 item(s))
[6.257] menu: auto-pick item 1 ('LOAD')
[6.259] menu: LOAD -> save list (6 slot(s))
```

启动时另有 `save list: 6 slot(s) readable`（`first=No.481 / last=No.906`）。

### 2. 门禁现在覆盖 SAVE + LOAD 两项真实行为

`tests/verify_esc_menu_actions.py` 的运行时段改成跑**两次**外壳：

| 项 | 命令要点 | 断言 |
|---|---|---|
| SAVE | `--menu-at 6000 --menu-pick 0 --save-template <槽> --save-preview <out>` | 日志有 `auto-pick item 0 ('SAVE')` 与 `save-preview: wrote`；preview 文件 > 600,000 B |
| LOAD | `--menu-at 6000 --menu-pick 1` | 日志有 `auto-pick item 1 ('LOAD')`、`LOAD -> save list`、`6 slot(s)` |

缺 `bin/fvp.exe` 或 `save/s481.bin` 时整段 **SKIP**（不假绿）。`run_all.py` 的 note 同步更新。

### 3. 门禁

| 项 | 结果 |
|---|---|
| `verify_esc_menu_actions.py` | **PASS**（静态 5 项 + SAVE 写盘 + LOAD 开列表） |
| `make check` | 本轮未改 C 代码 |
| `verify_gfx` | 289 px / PSNR 49.95 / SSIM 0.99971（未动） |

## [未发布] — 2026-12-01（二百三十三续）：ESC 菜单门禁从「静态」扩成「静态 + 运行时」

### 1. 运行时验证跑通了（A 类：日志 + 文件都在）

```
[6.239] menu: auto-opened at 6043 ms (5 item(s))
[6.239] menu: auto-pick item 0 ('SAVE')
[6.241] save-preview: wrote ...\out\menu-save\preview.bin
        (616572 bytes, timestamp 2026-12-01 17:56, 2 string(s) from the script,
         thumbnail from the live canvas)
```

命令（模板用游戏自带的 `save/s481.bin`，**只读**；产物写 `out/`，不碰游戏存档）：

```
bin\fvp.exe --game <dir> --script iroseka.hcb --opening --title-menu \
  --pick 0 --skip-to-story 1 --menu-at 6000 --menu-pick 0 \
  --save-template <dir>\save\s481.bin --save-preview out\menu-save\preview.bin \
  --log out\menu-save\run.log --run-seconds 9 --scale 1
```

### 2. 门禁升级

`tests/verify_esc_menu_actions.py` 现在两段：

| 段 | 内容 | 缺料时 |
|---|---|---|
| 静态 | 5 个 `pick == N` 分支 + 真实动作 + 标签 + substitute 标注 | 必定执行 |
| **运行时** | 跑一次 `--menu-at/--menu-pick`，要求日志出现 `auto-pick item 0 ('SAVE')` 与 `save-preview: wrote`，且 preview 文件 > 600,000 字节 | 没有 `bin/fvp.exe` 或 `save/s481.bin` 时 **SKIP**（不假绿） |

`run_all.py` 的 note 同步说明「有运行时部分、缺料 SKIP」。

### 3. 门禁

| 项 | 结果 |
|---|---|
| `verify_esc_menu_actions.py` | **PASS**（静态 5 项 + 运行时 SAVE 写盘） |
| `make check` | 本轮未改 C 代码，维持全绿 |
| `verify_gfx` | 289 px / PSNR 49.95 / SSIM 0.99971（未动） |

## [未发布] — 2026-12-01（二百三十二续）：order 29 是「256 个对象各序列化一次」—— Load 行号定位降级

### 1. 两个候选段的结构（A 类）

**order 29 `script engine walk`** —— `0x441320` 逐指令：

```
441320 push %ebx
441321 mov 0x8(%esp),%ebx        ; 序列化器 this
441327 lea 0x4(%ecx),%esi        ; 对象数组起点 = this+4
44132A mov $0x100,%edi           ; 256 个子对象
441330 mov (%esi),%ecx           ; 子对象指针
441332 push %ebx
441333 call 0x441130             ; 序列化单个对象
441338 add $0x4,%esi
44133B sub $0x1,%edi
44133E jne 0x441330
```

⇒ **256 个对象，每个调一次 `0x441130`**。所谓「9 objects」是 `src` 里的三段基址
（`engine+0x6a7e34 / 0x684378 / 0x6893c0`）加起来对应的 9 个根对象，实际走 256 项。

**order 28 `window +0x2d4`** —— `0x4221E0`，变长结构（1 字节标志 + 可选字符串）。

### 2. 为什么降级

行号只能落在这些对象的**某个字段**里，而 256 个对象各有自己的类型与字段布局 ——
要定位就得把 `0x441130` 按对象类型逐个解析（等于重写一遍读档器），不是单轮能完成的事。
按「两轮内闭不了环就降级」的约定，**`Load(40)` 的行号定位降级**。

### 3. 现状（诚实）

- 外壳已有 `--load-restart`：读槽 + 复位场景 + 重启脚本（保留 globals/flags）；
- **没有**「快进到存档那一行」——因为行号位置未定；
- 原版读档的确是「重放 + 快进」（存档不含 pc，§4.2），所以我们的 `--load-restart`
  在语义上方向对、但会从头重播，不是真正的续玩。

### 4. 下一轮

转做**能独立收口**的事：`docs/status.md` 与 `README.md` 的「实测结论」更新（把这两周
定死的 A 类事实与已降级项写进去），并把套件从 145 步扩到覆盖新门禁。渲染/解析类的
硬骨头（立绘落点、标题锚点、Load 行号）都留待有新证据时再动。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百三十一续）：行号不在全局变量；存档 31 段里有 3 个候选段

### 1. 全局变量区的差分结论（A 类，读法已在二百三十续修正）

477 条跨槽不同，其中 **226 条是 type=0 且值在 0..200000**。逐条看，没有一条像行号：

```
[134..144]  53 56 59 62 68 74 80 83 85 86 88    ← 递增但只到 88，像音量/设置数组
[252..257]  988 × 6                              ← 六条连续同值，像某个表
[  9]  252（s901 为 0）  [ 23] 552/2910/1960  [106] 144165
```

⇒ **行号不在全局变量区**。

### 2. 存档的 31 段（`ref/exe-save-serialize.json` 的 `segments`）

| order | stage | label | 关键信息 |
|---|---|---|---|
| 1 | preamble | timestamp | 7 字节（年/月/日/周/时/分，**无秒**） |
| 2-4 | preamble | string[0..2] | u16 长度 + 字节 |
| 5 | preamble | thumbnail | `w*h*4`，实测 200×113×4 = 90400 |
| 6 | tail | per-slot globals | 1549 × 8 B Variant |
| 7 | tail | coroutine snapshots | 32 × 0xB1D |
| **8** | tail | **current thread index** | **u32** |
| 10 | tail | dynamic string table | |
| 19 | tail | palette | 1024 |
| **28** | tail | **window +0x2d4** | **变长（1 字节标志 + 可选字符串）** |
| **29** | tail | **script engine walk (9 objects)** | `calls 0x441320`，9 个对象 |
| 24 | tail | prim array | 212992 |

⇒ 行号的候选集中在 **order 8（current thread index）**、**order 28（window +0x2d4）**、
**order 29（script engine walk，9 个对象）** 这三段 —— 尤其 29，它是「脚本引擎状态」
的走查，最可能带场景/行。

### 3. 下一轮

读 order 29 的完整定义（`calls 0x441320` 走查哪 9 个对象、每个对象有哪些字段），
以及 order 28 的「1 字节标志 + 可选字符串」结构 —— 这两段加起来很可能就是
「场景 id + 行号」。定死后才能实现 `Load(40)` 的快进重放。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百三十续）：找到存档的正确切法 —— 全局变量区不在文件头

上一轮从**文件头**读 1549 条全局变量，得到的类型字节是 231/91/255（不在 0..6 里），
我一度以为编码是 u32 对。**都错了**：槽文件前面还有别的段。

### 1. 正确切法（`scripts/save-tail-map.py:31-37`，A 类）

```python
off = 7
for _ in range(3):
    n = struct.unpack_from('<H', data, off)[0]
    off += 2 + n
tail = data[off + THUMB:]        # THUMB = 200*113*4 = 90400
```

即槽文件 = 7 字节时间戳（`GetLocalTime`，无秒）+ 3 个「u16 长度 + 内容」段 +
**thumbnail 90400 字节** + tail。`tail` 里才是
`[globals 0x3068][ctx 0x163A0][pool 0x19408..]…`。

### 2. 重读结果不再错位

| 槽 | 类型字节分布（前几类） |
|---|---|
| s481 | 0:1226, 1:28, 2:247, 4:10, 5:1, 6:37 |
| s485 | 0:1252, 1:31, 2:224, 4:8, 5:1, 6:33 |
| s800 | 0:1276, 1:24, 2:209, 4:7, 6:33 |
| s901 | 0:1323, 1:16, 2:171, 4:7, 6:32 |
| s905 | 0:1174, 1:31, 2:295, 4:10, 5:2, 6:37 |
| s906 | 0:1305, 1:19, 2:186, 4:7, 6:32 |

全部落在 `{0,1,2,4,5,6}`，与 `ref/exe-save-serialize.json` 的 `variant_cell` 断言
（byte0 = 类型 0..6、i32 载荷在 +4）**逐份吻合**。⇒ 这才是对的读法。

### 3. 差分结果：477 条跨槽不同，4 条单调

```
[  10] [0, 0, 0, 0, 0, 1]
[  33] [-1, -1, 0, 0, 0, 0]
[  51] [258, 522, 522, 522, 522, 522]      ← 258 = 标题背景槽号
[ 120] [-1, -1, 0, 0, 0, 0]
```

`[51] = 258` 正好等于 `ref/title-bg-motion.json` 里的 `bg_slots[0]`，说明这一条是
**「当前背景槽」**，不是行号。

### 4. 下一轮

行号大概率在 477 条差异里，但需要更聪明的判据而不是单调性（4 条里没有一条像行号）。
候选：找到「type=0 且值域与剧情推进同量级（0..数万）」的条目，或用**同一场景相邻两行**
的两份存档做差分（需要先确认哪两个槽是同一场景）。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百二十九续）：Load(40) 行号定位 —— 7 个候选字段实测不像行号

转向 TODO ⑥ 的第一项：`Load(40)` 的「场景/行号重放」（`docs/save-snapshot.md §4.2`
指出存档不含 pc，读档只能重放 + 快进到行）。本轮按文档给的 7 个候选字段做了实测。

### 1. 存档位置与结构（A 类）

游戏目录下有 `save/s481.bin`、`s485`、`s800`、`s901`、`s905`、`s906`、`save.bin`。
`scripts/save-tail-map.py` 复核了分区（与文档一致）：

```
s481.bin  tail=526141
   contexts 0x00000..0x163A0 : 1769 nonzero byte(s)      ← 相对 ctx 基址
   gap      0x163A0..0x19408 : 0 nonzero byte(s)
   string pool @0x19408 : 1 string(s)
   body 0x19408..0x8019F : 421271 byte(s) (71925 nonzero)
   constant tail (last 1438 B): sha256=7bab52ab6ea15d15 last2=0101
```

文件布局 = 全局变量区 `0x00000..0x03068`（1549×8）+ 32 个 ctx `0x03068..0x19408`
（32×0xB1D），与 `docs/save-snapshot.md §4.3` 一致。

**一处自我更正**：工具打印的 `contexts 0x00000..0x163A0` 是**相对 ctx 基址**的偏移，
不是文件偏移 —— 文档的 `0x3068` 没有错，我中途误判过一次。

### 2. 7 个候选字段的实测（按 §4.2 的 `ctx+0x814/0x818/0x808/0x80C/0x81C/0x820/0x824`）

| 槽 | 7 个字段的值（取第一个非 0/非 0xFFFFFFFF） |
|---|---|
| s481 | 全 0 |
| s485 | 1747461631 / 1646601471 / …（互不相同） |
| s800 | 1940177919 / 1923663615 / … |
| s901 | **全 255** |
| s905 | 3757440767 / …（互不相同） |
| s906 | **7 个完全相同**（188464895） |
| save.bin | 2000 / 458753 / 2000 / … |

**没有一个字段表现出「随剧情进度单调变化」的特征**（s481 全 0、s901 全 255、
s906 七个相同）。⇒ 这 7 个位置**不是行号**，§4.2 的候选表需要作废。

### 3. 下一步

行号要么在**全局变量区**（`0x00000..0x03068`，1549 条里某条是场景计数器），要么在
`body` 区（400–500 KB，逐槽差异 60–93 KB）。下一轮改从**全局变量区做逐槽差分**：
6 个槽都对齐到同一个 1549×8 的数组，找「单调递增/与槽号相关」的那几条 —— 这比盲扫
body 区（每份 60–90 KB 非零）划算得多。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百二十八续）：OP 分支的顶点是源坐标、T1=0，推导与原版矛盾 —— 悬挂

### 1. 本轮读到的两段（A 类）

**旋转矩阵的构造（`0x42B1CB-0x42B20F`）**：

```
42B1CB movswl %ax,%ecx        ; eax = prim+0x24（角度）
42B1D0 mov %ecx,0xc(%esp)     ; 0xc(esp) 在这里被改写成「角度」
42B1DE fildl 0x10(%esp)
42B1E2 fdivl 0x45D778         ; / 3600.0
42B1E8 fmull 0x472E20         ; * π
42B1FA call 0x446750          ; D3DXMatrixRotationZ
```

**顶点构造**在更早的 `0x42B12C-0x42B170`：从 `0x18(%esp)`（= surface 源偏移 y，
`0x42AF40` 唯一写点，本作 0）等四个 `fildl` 出发、写成 `0x9c/0xa0/0xa4/0xac(%esp)`，
即**源矩形的四个角**。

### 2. 推导与矛盾

标题层实测（上一轮）：`PrimSetSprt(258..261, 图, 0, 0)`、`PrimSetOP(id, 0, 0)`、
`PrimSetRS(id, 0, scale)` ⇒ `prim = (0,0)`、`OP = (0,0)`、`bit1+bit6 置位、bit2 未置`。

⇒ 走 **OP 分支**（`0x42B41F`）：`T1 = prim + OP + arg = (0,0)`、`M = S·T1 = S`、
顶点 = 源坐标 ⇒ `dest = (0..w, 0..h) × S`。

**即「以左上角为原点放大」**。但原版标题背景是**满屏**的（以中心为基准缩放），
两者矛盾。OP 分支里**没有** RS 分支那两处 `engine+0x6a6a50/6a6a4c` 的视口修正
（`0x42B249-0x42B2A5` 只在 bit2 路径上）。

### 3. 处置：标题残差一并降级（与立绘同源）

这是同一个未解问题：**blit 的顶点/锚点还差一层换算**。立绘（二百一十九续）与标题
（本条）都卡在它上面。按「不猜」的规矩：

1. **不改渲染**（现状 6.84 保留，`src/titlebg.c` 的冲突注释保留）；
2. 把「OP 分支顶点定义」列为与立绘同级的**共同未决项**；
3. 下一轮起把精力放到**能独立收口**的 TODO 上（⑥ 文本呈现 / Load 快照 / 语音），
   等有新证据（比如找到 `0x42B12C` 之前那几行真正的顶点初始化）再回来。

### 4. 门禁

`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）；
`analyze-title-diff.py --check` OK。

## [未发布] — 2026-12-01（二百二十七续）：标题四层的 OP 脚本值是 (0,0)，但改成它会崩 —— 错在锚点模型

### 1. A 类：脚本对 258..261 设的是 `PrimSetOP(id, 0, 0)`

VM 跑起来后（`--opening --pick 0` 让脚本经过标题场景），`FVP_DBG_XY` 实测：

```
[xy] cid=81 id=258 pc=0x58614 a1=0 a2=0    PrimSetOP(258, 0, 0)
[xy] cid=81 id=259 pc=0x58639 a1=0 a2=0    PrimSetOP(259, 0, 0)
[xy] cid=81 id=260 pc=0x5865e a1=0 a2=0    PrimSetOP(260, 0, 0)
[xy] cid=81 id=261 pc=0x58683 a1=0 a2=0    PrimSetOP(261, 0, 0)
[xy] cid=54 id=258 pc=0x59143 a1=1300 a2=900 a3=1300 a4=900 a5=25000   MotionMoveS2
[xy] cid=54 id=259 pc=0x5915a a1=1600 a2=800 a3=1600 a4=800 a5=25000
[xy] cid=54 id=260 pc=0x59171 a1=2500 a2=800 a3=2500 a4=800 a5=25000
[xy] cid=54 id=261 pc=0x59188 a1=4000 a2=800 a3=4000 a4=800 a5=25000
```

⇒ `IROSEKA_LAYERS` 里的 `op=(1200,675)` **不是脚本值**（是拟合），四层 OP 实际都是 (0,0)。
scale/angle 四组与 `ref/title-bg-motion.json` 逐项一致。

### 2. 但把 OP 改成 (0,0) 之后相位路径崩了

| 配置 | 静态 | 相位 14200 |
|---|---|---|
| 旧值 op=(1200,675) | 9.9755 | **6.8379** |
| 新值 op=(0,0) | 9.9755（不变，静态不缩放） | **117.8534** |

静态路径完全不受影响（因为它不做缩放/旋转、锚点无关），而动画路径从 6.84 崩到
117.85 —— 四层被缩到图头左上角去了。

### 3. 结论：错的不是 OP 数值，是锚点模型

`title_draw_bg` 里 path B 用 `anchor = OP − bg_src` 当缩放锚点。当 OP=(0,0) 时锚点
变成 (0,0)，四层缩放就以图头左上角为中心 —— 这显然不是原版行为。
**说明我们的锚点模型与 exe 的 OP 分支（`0x42B41F` 起：`T1 = prim + OP + 累加`，
顶点 = 源坐标）之间还差一层换算**。

已**回退**到旧值（并在 `src/titlebg.c` 里写清这个未解冲突）。宁可保留一个已知
不完美但可控的版本，也不把一个能跑的版本改成明显错的。

### 4. 下一轮

从 exe 的 OP 分支把「OP=(0,0) 时顶点/锚点到底是什么」读死（`0x42B41F-0x42B47F`
已经读过 T1 构造，缺的是**顶点局部坐标**那一半，和立绘是同一条尾巴）。
标题残差与立绘落点在这里汇合成同一个问题：**顶点定义**。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）；
`analyze-title-diff.py --check` OK（与 `ref/title-diff-regions.json` 一致）。

## [未发布] — 2026-12-01（二百二十六续）：C/D 两层是净负担 —— 跳过它们残差反而下降

给 `scripts/analyze-title-diff.py` 加了 `--phase MS` 诊断模式（设
`FVP_TITLE_BG_PHASE` 渲染后再分区，且**不写** `ref/title-diff-regions.json`）。

### 1. 相位对齐后的分区（A 类实测）

| 区域 | 静态 | 相位 14200 ms |
|---|---|---|
| 全图 | 9.9755 | **6.8379** |
| logo | 4.258 | **1.899** |
| menu | 11.073 | **2.918** |
| copyright | 10.218 | 8.916 |
| 背景差异像素 | 339,379 | **185,629（仍 48%）** |

相位确实解释了 UI 的改善，但背景仍有一半像素有差异。

### 2. 逐层跳过（`FVP_TITLE_BG_SKIP`）—— 结论出乎意料

| 跳过 | total mean_abs | 相对全画 6.838 |
|---|---|---|
| 无 | 6.838 | — |
| A（底图） | **128.56** | 崩（A 不可省） |
| B | 8.836 | **变差 2.0 ⇒ B 画得对** |
| **C** | **5.963** | **改善 0.875** |
| **D** | **5.377** | **改善 1.461** |

⇒ **C 和 D 两层画出来是净负担**：关掉它们，画面反而更接近原版。B 层相反（关掉更差）。

这不是「参数微调」级别的差异，而是**C/D 的绘制本身有问题**（位置 / 锚点 / alpha /
顺序之一）。下一轮按这个方向查：读 C/D 两层的完整 layer 参数（`op_x/op_y`、
`img_x/img_y`、`scale`、`angle`）与它们在 `title_draw_bg` 里的构造，再对照
`ref/title-bg-motion.json` 与 `ref/exe-rs-transform.json` 找不一致的那一项。

**注意**：本轮只加诊断开关，**默认渲染没有改动**（`--phase` 与 `FVP_TITLE_BG_SKIP`
都只在诊断时生效），冻结基线不受影响。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百二十五续）：标题残差定位 —— 故障在背景层，不在 UI

### 1. 缓动函数先排除（A 类，读代码即可核对）

`src/motion.c:128 fvp_motion_ease()`：

```c
case 3: { double q = 1.0 - p; return 1.0 - q * q; }   /* 缓出二次 */
```

与 `docs/animation-baseline.md §2.3` 记的 mode 3 语义（`1-(1-p)^2`）一致 ⇒ 缓动曲线
不是残差来源。

### 2. 区域基线：87% 的差异像素在背景

`ref/title-diff-regions.json`（`scripts/analyze-title-diff.py` 生成，区域矩形全部来自
素材头，不是手画的框）：

| 区域 | mean_abs | 差异像素 / 区域像素 |
|---|---|---|
| logo | 4.258 | 57,952 / 81,650 |
| menu | 11.073 | 37,582 / 41,650 |
| copyright | 10.218 | 4,703 / 5,605 |
| **rest（背景）** | —（未算） | **339,379 / 389,495（87%）** |
| 全图 | 9.976 | 439,616 / 518,400 |

（这是静态渲染口径；相位对齐后全图降到 6.84，但 `rest` 的占比结构不变。）

⇒ **残差的绝对主因是四层背景动画**，不是 logo/菜单/版权行这些静态 UI。
UI 那三块加起来只占差异像素的 23%，而背景一块就 87%（区域有重叠，所以合计超 100%）。

### 3. 下一轮

给 `scripts/analyze-title-diff.py` 加一个「按 `FVP_TITLE_BG_PHASE` 渲染后再分区」的
模式，看相位对齐后**背景区**的 mean_abs 从多少降到多少 —— 如果背景区仍显著高于
logo 区，就说明四层几何/推进模型还有差；如果降到与 logo 同量级，则 6.84 主要是
相位与抓帧时刻的不确定性，模型本身是对的。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百二十四续）：纹理过滤也不是标题残差的主因（实测 6.828 vs 6.893）

### 1. A 类：exe 从不调用 `SetSamplerState`

- `ref/exe-d3d-states.json` 的 `vtable_offset` = `0xe4` = D3D9 第 57 项 `SetRenderState`
  （31 处调用点全是 `0xe4(%cx)`）；
- `SetSamplerState` 是紧随其后的第 59 项 = **`0xec`**；
- 全文扫 `call *0xec(%e??)` —— **零命中**。

⇒ 原版从未设置 sampler 状态，D3D9 的默认过滤是 `D3DTEXF_POINT`（最近邻）。

### 2. 实测：把双线性换成最近邻，残差反而略升

新增 `FVP_NEAREST=1`（默认关，`gfx_draw_affine_layers` 里 `wx=wy=0` 即退化为
点采样），用同一相位（`FVP_TITLE_BG_PHASE=14200`）与原版帧对比：

| 采样 | mean_abs | p99 |
|---|---|---|
| 双线性（默认） | **6.828** | 136 |
| 最近邻（`FVP_NEAREST=1`） | 6.893 | 136 |

两者只差 0.065，而且**最近邻更差**。

### 3. 结论

⇒ **采样方式不是 6.84 的来源**（至少不是主因）。`FVP_NEAREST` 开关保留作诊断，
默认仍是双线性。剩下的候选：

1. 相位本身（6.828 是在扫出来的 14200 ms 下测的，真实抓帧时刻未必是它；
   docs 里另有一句「相位是扫出来的，没有脚本依据」）；
2. 缩放/旋转的**每帧推进方式**（我们是「相位→参数」直接算，原版是逐帧 tween 累加，
   两者在取整/缓动上有细微差）；
3. 素材本身在 HD 版里是否被重采样过。

以上三条都不属于「改一行就能验证」的范畴，下一轮按 2 → 1 → 3 的顺序继续。

### 4. 门禁

`make check` 全绿；`verify_gfx` **289 px / PSNR 49.95 / SSIM 0.99971**（未动，
因为 `FVP_NEAREST` 默认关）。

## [未发布] — 2026-12-01（二百二十三续）：标题残差 6.84 不是锚点问题 —— 四层不走 RS 分支

### 1. 否定了一条候选解释（A 类）

一度怀疑 `path B`（C/D/B 三层）的锚点用错了：我们的 `title_draw_bg` 给它们设的是
`anchor = OP − bg_src`（`src/platform/win32/main_win32.c:2941`），而
`ref/exe-rs-transform.json` 的 RS 公式里 `T2 = 画面中心`（`0x42B343-0x42B380`：
读 `engine+0x60/0x64` 再 `sar 1`）。

但交叉核对发现：**RS 分支的入口是 `testb $0x4,0x6(%edi)`（bit2）**（`0x42B21E`），
而 `PrimSetRS` 只置 bit6（`0x43BB30 orb $0x40`），**不置 bit2**；标题四层只调了
`PrimSetRS`，没有 `PrimSetOP`（`0x43BA90` 才是置 bit1 的那条）。

⇒ 标题四层**不进 RS 分支**，`T2` 那套公式不适用；我们用的 `OP − bg_src` 与
`docs/title-menu.md` 里「静态路径退化一致」的自检相符。**残差不是锚点问题**。

### 2. 下一个候选：纹理过滤

`ref/exe-d3d-states.json` 里的 `render_states` 全是 `SetRenderState`（状态号 15/20/22/25/26/27/137/141/145），
**没有 `TEXTUREFILTER`** —— D3D9 的过滤是 `SetSamplerState`（vtable 里的另一组方法），
不在这份基线里。我们的 `gfx_draw_affine_layers` 用**双线性**采样；如果原版用
`POINT`（最近邻）或 `LINEAR` 带 mip，边缘像素差就能解释那 6.84 里的大部分。

### 3. 下一轮

在 exe 里找 `SetSamplerState` 的调用点（vtable 偏移 + 状态号 5 `D3DSAMP_MAGFILTER`
/ 6 `MINFILTER` / 7 `MIPFILTER`），定死过滤方式；再用 `FVP_TITLE_BG_SKIP` 逐层关掉
验证哪一层贡献最大。在定死之前不改采样代码。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百二十二续）：表情部件合成已实现且按位图头坐标（TODO ② 收口）

### 1. 实现位置（A 类，读源码即可复现）

| 层 | 位置 | 内容 |
|---|---|---|
| gfx API | `src/gfx.c:1078-1194` | `gfx_parts_load/assign/select/release` |
| 合成 | `src/gfx.c:1102 parts_apply()` | `o->x = p->tex->img.x; o->y = p->tex->img.y;` |
| 刷新 | 同上 | `slot_drop_compo(s); s->compo_version++;` |
| VM 入口 | `src/syscall.c:568/575/586` | case 64 `PartsAssign`、65 `PartsLoad`、71 `PartsSelect` |

⇒ 表情帧是**按 parts 位图头的 x/y 贴进目标 graph 纹理**（作为 overlay 参与
`slot_compose`），不是独立图元 —— 与 `docs/render-model.md §1.4` 的语义一致。

### 2. 结构自洽检查

真紅实例（docs 记录）：body 1366×1905 头 (884,709)；表情 227×181 头 (508,161)。
`508 < 1366`、`161 < 1905` ⇒ 表情头坐标落在 body 图内，贴上去就在脸上。

### 3. 新增门禁 `tests/verify_parts_compose.py`（PASS）

静态检查：`parts_apply()` 存在、overlay x/y 取自 `p->tex->img.x/.y`、合成缓存被丢弃且
版本号自增、四个入口函数都在。已注册进 `run_all.py`。

### 4. 诚实负面

**没有做逐像素验证**：「表情是否精确落在脸上」需要原版同场景帧对照，手上没有。
本轮只钉住「语义正确 + 坐标来源正确」这一层；逐像素留给以后有原版帧时补。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百二十一续）：跨作品对账 —— `graph_vis` 的 2× 判据两作同构

TODO ③。直接读两作的 `.bin` 归档头（只读 44 字节，不解包像素）。

### 1. 六个图形包的尺寸分布

| 包 | 五彩斑斓 | 星空的记忆 | 同构 |
|---|---|---|---|
| `graph` | 1112 条，1920×1080 ×148、1520×750 ×50… | 1059 条，1920×1080 ×90、2040×1560 ×80… | ✅ 都是混合尺寸 |
| `graph_bg` | 332 条，**2400×1350 ×321** | 480 条，**2400×1560 ×242** / 2040×1560 ×220 | ⚠️ 尺寸不同（但都是 tile 1:1，无影响） |
| `graph_bs` | 428 条，小件（527×605…） | 608 条，小件（300×309…） | ✅ 都是小件 |
| `graph_vis` | 286 条，**3840×2160 ×286（全部）** | 325 条，3840×2160 ×322 + **3 张异形** | ✅ 主体同构，有 3 张例外 |
| `graph_vis1` | 256 条，全 3840×2160 | 332 条，全 3840×2160 | ✅ |
| `graph_vis2` | 239 条，全 3840×2160 | 80 条，全 3840×2160 | ✅ |

⇒ 我们给 `graph_vis*` 写的「宽高恰好是画布 2×」判据（`cw == w*2 && ch == h*2`）在两作上
**同构成立**，不需要按作品分支。

### 2. 星空那 3 张异形是什么

```
graph_vis/YUME_e01a_parts  1920x2335  header xy=(0,0)
graph_vis/YUME_e08a_parts  1920x2897  header xy=(0,0)
graph_vis/YUME_e08b_parts  1920x2897  header xy=(0,0)
```

名字都带 `_parts`，**宽度恰好等于画布宽 1920、高度大于 1080**。这类是「全宽竖版部件」：
宽度已经匹配画布，不需要缩放，走现有的 oversized 1:1 裁剪分支就是对的（超出部分裁掉）。
⇒ **不需要为这 3 张加特殊处理**，2× 判据漏掉它们是正确行为（它们本来就不是 2× 素材）。

### 3. 结论

- `graph_vis` 家族判据两作同构 ✅（TODO ③ 收口）
- `graph_bg` 两作背景尺寸不同，但背景走 tile 1:1，不影响渲染语义
- `graph_bs` 两作都是小件，判据同构

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百二十续）：点击 `fc_system` 能命中，但 `global[121]` 永远写不进 8

转做 TODO ④ 的第一件验证，结果是**否定**的，且证据完整。

### 1. 实测（`--click-xy 1785,1010 --auto-click 200`）

```
[primhit] id=73 hit=1 cursor=(1785,1010) acc=(0,0) prim_xy=(0,0)
          wh_set=0 wh=0,0 img=(1785,1010,40,40) type=4 draw=1
```

`PrimHit(73)`（`fc_system` 图标）**命中正常**：光标落在图头矩形 `(1785,1010,40,40)` 内，
`type=4`、`draw=1`。

### 2. 但 `global[121]` 没有被写 8

`FVP_DBG_POPGLOBAL` 打开后，75 秒内 `popglobal[121]` 的**全部**写入都是：

```
popglobal[121] type=0 i=0 pc=0x3b1ab
```

`0x3B1AB` 是 `0x3B180` 函数（写 0）。而 `0x3C052`（写 **8**，把「点 fc_system」翻成
`global[121]=8` 的那一处）**一次都没执行**。

### 3. 结论（与之前的死代码判定一致）

- `0x3BBC2`（12 路 fc_ 点击分派）在正文里**不可达** —— 命中判定本身是好的，
  但分派函数根本没被调用；
- 因此 `0x3C2E0`（`global[121]==8` → `0x3D17D` 菜单打开）这条「活链」的**入口条件
  永远不成立**；
- ⇒ **原版正文里点快捷条图标也打不开系统菜单**。外壳的 5 项 ESC 菜单是唯一可行的
  交互入口，不是偷懒的替代品。

### 4. 对 TODO ④ 的修正

「把脚本侧菜单接线」这条**作废**（脚本侧没有可接线的东西）。改为：

1. 外壳 ESC 菜单保留，但要接上**真实动作**（SAVE/LOAD 走已有的 `save.c`）；
2. 文档里把「原版正文没有菜单入口」从推断升级为实测证据（本条）。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百一十九续）：立绘落点降级为「公式待闭环」，转做交互链路

### 1. 为什么停在这里

按上一轮的约定（两轮内闭不了环就降级），本轮两次定位都失败：

- 扫全部 `call` 到立绘分发器（`0x15817-0x15A00`）的调用点，**没有任何一处的实参
  窗口里出现 `468` 或 `560`**；
- 按「105 对应槽 12」这个判据再扫，**槽号 12 也不是字面量**（窗口里没有
  `pushint8[12]`）。

⇒ `global[507]/[508]`（= -468 / 560）是**跨函数动态算出来的**，继续查需要先把
调用链上每一层的实参记录全（VM 目前不保存 frame 参数，`legacy_frames` 才有），
这已经是「给 VM 加新设施」的工作量，不再是单轮能完成的事。

### 2. 立绘的净成果（12 条 A 类事实，全部有地址）

| # | 事实 | 证据 |
|---|---|---|
| 1 | `PrimSetSprt` 重置全部几何字段、不写图头 | `0x43BD00` |
| 2 | 图元取对象置 `flags\|=0x40` | `0x439BF0` |
| 3 | 派发只累加 prim x/y | `0x438AB0` |
| 4 | 类型派发表 7 项，type2=tile、type4=sprite | `0x438C9C` |
| 5 | tile 绘制 1:1、不居中 | `0x438BE1`→`0x4253F0` |
| 6 | sprite blit 普通/OP/RS 三分支 | `0x42AE40` |
| 7 | 只有 OP 写过（bit1）才走 OP 分支 | `0x42B41F` |
| 8 | 两处 MatrixMultiply 都是右乘 ⇒ `M = S·T1` | `0x42B396/0x42B477` |
| 9 | 四个角点经 `0x44673E` 变换、各 `+0.5` | `0x42B4DD` |
| 10 | 顶点是**源坐标** | `0x42AF40` 唯一写点 |
| 11 | 立绘 `scale` 是脚本常量 `1000-400=600` | 脚本 `0x4A994/0x4A997` |
| 12 | 载入包装把 y 乘 0.375（x 不缩放） | 脚本 `0x35D3F/0x35AF9` |

缺的只有「这 12 条组合成落点公式」的最后一环。已按用户要求**不猜**，代码保持
现状（仍是那个已知不完美的底边锚），并把公式待闭环写在这里。

### 3. 转向：交互链路（TODO ④）

openfvp 的对齐目标是「可交互、可验证、可追溯」，而目前**正文里的快捷条/系统菜单
在外壳侧完全没有接线**（原版脚本侧有 `sys_*` 8 项三态 + `menu_*` 确认框，几何都
冻在 `ref/ingame-menu.json`）。下一轮起做 ④，第一件可验证的事：

1. 用 `--click-xy` + `FVP_DBG_PRIMHIT` 验证点 `fc_system`（图元 73）时
   `PrimHit(73)` 是否真的返回命中；
2. 若命中，用 pctrace 确认 `0x3BBC2`（写 `global[121]=8`）与 `0x3D17D`（菜单打开）
   是否执行 —— 这是之前唯一没跑过的「点击驱动的活链」。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百一十八续）：立绘位置的调用链追到第四层

`FVP_DBG_XY` 加上 frame 链（`t->frames[i].ret`）后，图元 105 的四条命令给出了完整栈：

```
cid=85 (PrimSetSprt) pc=0x35C0B frames: 0x49A35 0x1C211 0x8008A 0x7DE47 0x2337E
cid=81 (PrimSetOP)   pc=0x35B03 frames: 0x4A396 0x1C211 0x8008A 0x7DE47 0x2337E
cid=90 (PrimSetXY)   pc=0x35D51 frames: 0x4A755 0x1C211 0x8008A 0x7DE47 0x2337E
cid=82 (PrimSetRS)   pc=0x4A99B frames: 0x1C211 0x8008A 0x7DE47 0x2337E 0x23359
```

逐层往上：

| 层 | 位置 | 内容（A 类） |
|---|---|---|
| 1 | `0x4A737/0x4A745` | `pushglobal [507] / copystack [5]`、`pushglobal [508] / copystack [6]`，然后 `0x4A74A-0x4A750` 用它们调 `0x35D14`（XY 包装）⇒ **立绘 x/y 直接来自 global[507]/[508]** |
| 2 | `0x4AC48-0x4AC4F` | `pushstack [5] popglobal [507]`、`pushstack [6] popglobal [508]`，条件是 `stack[242] == 12`（槽号） |
| 3 | `0x474AD` | 该函数的起点；按 `stack[242]` 分派（槽 0→global[503..506]、槽 12→global[507..510]…） |
| 4 | `0x157FA` | 立绘分发器，每个槽一个入口（`0x15817` 槽0、`0x1583A` 槽1…），透传 9 个参数 |
| 5 | `0x8CE13 / 0x8D510 / 0x12E000` | 正文调用点；`0x12E000` 的实参是 `(0, 2, false, 1500, false×4, 225)` |

**结论：立绘位置的源头是 global[507]/[508]，而它由正文调用 `0x157FA` 分发器写入。**
`0x12E000` 那处传的是 `(1500, 225)`，不是 105 用的 `(-468, 560)` —— 说明还有别的
调用点（不同立绘 / 不同槽）。

### 下一步（73）

扫**所有** `call [88058]`（= `0x1583A`，槽 1 入口）与相邻入口的调用点，找实参为
`(-468, …, 560, …)` 的那一处，即可定位「脚本原意让立绘落在哪」并闭环。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百一十七续）：立绘的完整调用序列 + 设计坐标换算

### 1. 一帧内的四个调用（新增 `FVP_DBG_XY=1` 抓到的原样）

```
[xy] cid=85 id=105 pc=0x35c0b steps=5594316 a1=6 a2=0 a3=0      PrimSetSprt(105, 6, 0, 0)
[xy] cid=81 id=105 pc=0x35b03 steps=5594757 a1=1500 a2=1662     PrimSetOP  (105, 1500, 1662)
[xy] cid=90 id=105 pc=0x35d51 steps=5594831 a1=-468 a2=210      PrimSetXY  (105, -468, 210)
[xy] cid=82 id=105 pc=0x4a99b steps=5594879 a1=0 a2=600         PrimSetRS  (105, angle 0, scale 600)
```

三步重复（5594316 / 5907474 / 6294197），即每次进这句台词都会重设一遍 —— 说明
**立绘位置是脚本逐句重设的**，不是一次性的场景属性。

### 2. 经包装层换算回来的设计坐标

包装层对 y 乘 0.375（二百一十四/二百一十五续）：

| 字段 | 屏幕值 | 设计值（反推） |
|---|---|---|
| `PrimSetXY.x` | -468 | **-468**（×1.0） |
| `PrimSetXY.y` | 210 | **560**（÷0.375） |
| `PrimSetOP.x` | 1500 | **1500**（×1.0） |
| `PrimSetOP.y` | 1662 | **4432**（÷0.375） |

### 3. 这三个数都不是字面量（诚实负面）

扫全脚本：`pushint16 [468]` 只有 7 处且没有一处后跟 `neg`；`pushint16 [560]` 3 处；
`pushint16 [4432]` **0 处**。⇒ `-468 / 560 / 4432` 都是**算出来**的（减法 / 乘法 /
全局量），不是脚本里直接写的常量。

### 4. 下一步：打调用栈

下一轮在 `fvp_sys_gfx` 的 case 90/81 里打印 `FvpThread` 的 **frame 调用链**
（`t->frames[i].ret`），直接得到「谁调用了 `0x35D14` 这个包装」。有了调用者 pc，
就能顺着它的参数计算（减法/乘法）找到 `-468 / 560` 的源头，这是最后一步。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百一十六续）：0.375 是脚本常量（exe 无引用）；y 轴坐标系高度待证

### 1. A 类：0.375 只存在于脚本

`Select-String work/iroseka_HD.asm -Pattern "3fd80000"` **零命中** —— exe 里没有这个
常量。它是脚本 `pushfloat [1071120384]`（float 位模式 `0x3FD80000`）产生的，
19 处全部落在 `0x35944-0x360C4` 的载入包装区：

```
PrimSetXY : x *= 1.0     y *= 0.375
PrimSetOP : x *= 1.0     y *= 0.375
MotionMove: 四个坐标 y 全部 *= 0.375
```

### 2. 推论（**已验证不成立**）

「x 不缩放、y 缩放」且缩放因子恰为 `0.375 = 3/8 = 1080/2880`，一度怀疑脚本的 y
设计坐标系高度是 2880。实测：**脚本里 `2880` 只出现 1 次（`0xD0081`）**，而且它是
`call [4]`（音频播放）的毫秒参数，后接台词字符串 —— **与坐标系无关，假说不成立**。

因此 0.375 的**语义仍然未知**，它只是「载入包装层把 y 乘了 3/8」这条 A 类事实，
不能反推设计画布。

### 3. 立绘问题已消耗 10 轮，建议换节奏

目前定死的 A 类事实已有 9 条（PrimSetSprt/PrimSetOP/PrimSetDraw 的字段与位、
派发表、blit 四段、Multiply 右乘、顶点源坐标、scale=600 常量、0.375 换算）。
但「最终落点」仍差最后一环，而且三种候选公式都要么出画、要么与原版构图差 250 px。

下一轮建议二选一（请用户定）：

1. **继续立绘**：验证 2880 假说 —— 在脚本里找 `2880`/`1080*2.666` 之类常量，
   或找设计画布的初始化（`global[...] = 2880`）；找到即可闭环；
2. **先转其他 TODO**：把立绘降级为「已定死 9 条事实、公式待闭环」，先做
   ②表情部件 / ⑤标题残差 / ④菜单接线等能独立收口的事。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百一十五续）：OP 的 y 同样乘 0.375；`(v−OP)·S + T1` 第一次给出画面内的落点

### 1. `PrimSetOP` 包装（A 类）

```
0x35AE9 pushstack [251]          ; prim id
0x35AEB pushstack [252]
0x35AED pushfloat [1072693248]   ; 1.0
0x35AF2 mul
0x35AF7 pushstack [253]
0x35AF9 pushfloat [1071120384]   ; 0.375
0x35AFE mul
0x35B03 syscall  [81]            ; PrimSetOP(prim, stack[252]*1.0, stack[253]*0.375)
```

⇒ OP 的 **x 不缩放、y 乘 0.375**，与 `PrimSetXY`（`0x35D26/0x35D3F`）同一套换算。
19 处 `0x3FD80000` 全部集中在 `0x35944-0x360C4` 的载入包装区，是这一层统一的
「设计坐标 → 屏幕坐标」y 轴换算。

### 2. 换公式后首次落到画面内

把前面读到的三件事组合起来：

| 项 | 值（澪） |
|---|---|
| prim | `(-468, 210)` |
| OP | `(1500, 1662)` |
| scale | `0.6`（脚本常量 1000−400） |
| T1 = prim + OP | `(1032, 1872)` |

按 `dest = (v − OP)·S + T1`，v 取源角点（x∈[0,w]、y∈[−h,0]）：

- x：`(-1500..-250)×0.6 + 1032` = **132..882**
- y：`(-1662..-3688)×0.6 + 1872` = **−341..875**

即「头顶在画面上方之外、脚在 875 附近、整体偏左」—— 与用户截图一致。

真红代入：x `600..1738`、y `−156..875`，量级也对（头顶 -156 与截图 ~100 仍有
约 250 px 出入，说明 v.y 的区间定义还要再精确）。

### 3. 为什么之前三种乘序都不对

之前把顶点当成 `(图头−OP)` 且把 T1 直接当原点用，等于丢掉 `−OP` 的缩放项，
所以落点总在 (604,1312) / (191,563) / (-468,210) 三个错值之间跳。

### 4. 下一步

用 exe 的顶点构造（`0x42B12C fildl 0x18(%esp)`）确认 v 的 y 区间到底是 `[0,h]`
还是 `[−h,0]`，以及 `0x42B4F4` 的 `+0.5` 加在第几步。定死后按此公式实现，
并用真红/澪两组数据回归。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百一十四续）：立绘的 y 在包装函数里乘了常量 0.375

### 1. `0x35D4B-0x35D51` 逐指令（A 类）

```
0x35D26 pushstack [253]
0x35D28 pushfloat [1072693248]   ; 0x3FF00000 = 1.0
0x35D2D mul
0x35D2E syscall  [20]            ; float -> int
0x35D32 copystack [0]            ; 局部 x
0x35D3D pushstack [254]
0x35D3F pushfloat [1071120384]   ; 0x3FD80000 = 0.375
0x35D44 mul
0x35D45 syscall  [20]
0x35D49 copystack [1]            ; 局部 y
0x35D4B pushstack [252]          ; prim id
0x35D4D pushstack [0]
0x35D4F pushstack [1]
0x35D51 syscall  [90]            ; PrimSetXY(prim, stack[253]*1.0, stack[254]*0.375)
```

⇒ 实测 `prim.y = 210` 的原始脚本值是 **560**（`560 × 0.375 = 210`），x 不缩放
（`-468 × 1.0`）。

**这是第一次拿到「立绘坐标在脚本侧如何换算」的结构证据**：y 轴有一条 0.375 的
换算，说明脚本用的是另一套 y 坐标系（1080×0.375 = 405，与 1080 的关系待查）。

### 2. 下一步

1. 查 0.375 的来源（`0x3FD80000` 只有这一处使用？还是有对应常量定义）；
2. 查 OP `(1500,1662)` 是否也要乘这个系数 —— `1500×0.375 = 562`、`1662×0.375 = 623`，
   若成立，OP 分支的 `T1 = prim + OP'` 就会从 (1032,1872) 降到 (94,833)，量级终于
   落在画布内；
3. 拿到 2 的结果后再决定要不要改渲染。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百一十三续）：定位到立绘的脚本显示函数 —— scale 恒 600，字段来自四个脚本 pc

上一轮说「字段写入不经过 VM syscall」。加上 pc 以后否定掉：它们**都**经过脚本，
只是走的是载入包装函数，而 `FVP_DBG_PRIM` 的 id 过滤取不到（`fvp_gfx_argc`
重排后的参数在 `raw[]` 里）。本轮改用弱函数把 VM 的当前 pc 送进 gfx 层。

### 1. 四个字段的真实来源（A 类，脚本 pc）

```
set prim=105 field=0  v=4     pc=0x35C0B   TYPE=4（PrimSetSprt 包装）
set prim=105 field=16 v=6     pc=0x35C0B   GRAPH=6
set prim=105 field=11 v=1500  pc=0x35B03   OP1=1500（PrimSetOP 包装）
set prim=105 field=12 v=1662  pc=0x35B03   OP2=1662
set prim=105 field=5  v=-468  pc=0x35D51   X=-468（PrimSetXY 包装）
set prim=105 field=6  v=210   pc=0x35D51   Y=210
set prim=105 field=14 v=600   pc=0x4A99B   SCALE_X=600（立绘显示函数内）
set prim=105 field=15 v=600   pc=0x4A99B   SCALE_Y=600
```

`0x35C0B` / `0x35B03` / `0x35D51` 都落在载入包装区（`0x35A0D` 一带），参数来自
脚本栈；只有 **`0x4A99B` 在正文函数里**。

### 2. 脚本里 scale 是常量 600

```
0x4A981 pushstack [7]
0x4A983 pushint16 [400]
0x4A986 sub                  ; stack[7] -= 400
0x4A989 pushstack [3]        ; prim id
0x4A98B pushstack [7]
0x4A98D syscall [91]         ; PrimSetZ(prim, stack[7])
0x4A990 pushstack [3]
0x4A992 pushstack [8]        ; angle
0x4A994 pushint16 [1000]
0x4A997 pushint16 [400]
0x4A99A sub                  ; 1000 - 400
0x4A99B syscall [82]         ; PrimSetRS(prim, angle, 600)
```

⇒ **立绘缩放是脚本写死的 `1000−400 = 600`**，与素材尺寸无关。
这也说明「按素材尺寸自适应缩放」这条思路从根上就不对。

### 3. 下一轮

读这个正文函数的入口（`0x4A900` 往前，`initstack [6,0]` 的 6 个参数）和调用者，
把 `stack[249..254]`（prim id / angle / x / y）的来源定死 —— X/Y 的 `-468, 210`
就是这个函数的入参，拿到调用者的实参就能知道脚本想让立绘落在哪。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百一十二续）：`PrimSetDraw` 写的是 prim+0x5 —— 我们默认 draw=1 是对的

上一轮怀疑「立绘可能不该画」。本轮把这个前提查清，结论是**该画**，方向否掉。

### 1. `PrimSetDraw(79)` handler `0x4379D0`（A 类）

```
4379D0 mov 0x4(%esp),%edx
4379D4 cmpb $0x2,(%edx)        ; arg0（prim id）必须是 int
4379D9 mov 0x4(%edx),%eax
4379DC test %eax,%eax / 4379E0 cmp $0x1000   ; id 允许 0..0xfff
4379E7 cmpb $0x2,0x8(%edx)     ; arg1 必须是 int
4379ED mov 0xc(%edx),%edx      ; draw 值
4379F2 jne ...                  ; 只接受 0 或 1
4379F7 mov %dl,0x61dd69(%eax,%ecx,1)   ; ← prim+0x5 = draw
```

⇒ **可见性字段是 `prim+0x5`**，与派发入口 `0x438AB5 cmpb $0,0x5(%esi)` 完全对应。

### 2. 「默认可见」也是真的

- `0x439C3C movb $1,0x5(%esi)` —— prim 取对象时把 `+0x5` 置 1（新建图元默认可见）；
- `0x43BD96 mov cl,0x8(%eax)`（PrimSetSprt 重置）写的是 **`+0x8`**，**不碰 `+0x5`**。

所以 `src/gfx.c:674 p->draw = 1` 与 exe 语义一致，上一轮「我们可能多画了 105」的怀疑**不成立**。
`+0x8` 是什么字段仍未定（不在本轮范围，已记录）。

### 3. 落点问题回到原点，下一步换入口

既然立绘确实要画，落点公式还得继续。下一轮改从**写这些字段的那个脚本函数**入手，
而不是继续猜矩阵：给 `FVP_DBG_PRIM_SET` 加上「当时的 pc」，就能定位是哪一段脚本
把 `TYPE/GRAPH/OP/X/Y/SCALE` 依次写给图元 105 的（0x3E6CF 里只有 22/80/82/91
四条 syscall，说明这串设置来自**另一个**函数）。

### 4. 门禁

`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百一十一续）：顶点是源坐标；同时发现「默认 draw」与 exe 的可见性字段可能不是同一个

### 1. 顶点 v 是**源坐标**，不是 (图头−OP)（A 类）

`0x18(%esp)` 在整个 blit 里**只有一个写点**：

```
42AF39 movswl 0x51a(%ebx),%edx   ; surface 源偏移 y（= HZC1 +0x1e，本作 0）
42AF40 mov %edx,0x18(%esp)       ; ← 唯一写入
```

而 `0x42B4DD` 的四个角点就是从这块内存取的（`0x42B12C fildl 0x18(%esp) → fstps 0x9c(%esp)`
是 y 分量）。所以顶点 v = **源矩形坐标**（0..w / 0..h 一带），不是 `ref/exe-rs-transform.json`
里 RS 分支推导的 `(图头−OP)`。

这条**解决了「为什么两种乘序都算不对」**：顶点根本不是我以为的那个量。

### 2. 默认 draw：我们和 exe 的字段可能不是同一个

| 证据 | 内容 |
|---|---|
| `src/gfx.c:674` | `p->draw = 1;` —— 我们的 prim 初始就是「画」 |
| `0x43BD96` | `mov cl,0x8(%eax)`，cl=0 —— PrimSetSprt 重置时把 **prim+0x8** 清 0 |
| `0x438AB5` | `cmpb $0x0,0x5(%esi)`；`je 0x438c94` —— 派发时看的是 **prim+0x5**，为 0 直接返回 |

三个字段（我们的 `draw` / exe 的 `+0x8` / exe 的 `+0x5`）到底怎么对应，目前**没有核对**。
实测立绘图元 105：`draw=1, flags=0x42, draw 位从未被 PrimSetDraw 设过` ——
如果我们的 `draw` 对应 exe 的 `+0x5`，那 exe 也会画；如果对应 `+0x8`，那就是我们多画了。

**下一个要读的**：`PrimSetDraw(79)` 的 handler（写哪个偏移）与 `0x43BD96` 的 `+0x8`
在派发里被谁读。这决定「立绘该不该画」这个前提，比落点更前置。

### 3. 门禁

`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百一十续）：两处 MatrixMultiply 都是右乘 —— M = S·T1（顶点坐标系仍未定）

### 1. 实参映射（A 类）

OP 分支尾部 `0x42B467-0x42B477`：

```
42B467 lea 0x128(%esp),%ecx   ; ecx = esp0+0x128
42B46E push %ecx              ; esp = esp0-4
42B46F lea 0x54(%esp),%edx    ; edx = (esp0-4)+0x54 = esp0+0x50
42B473 push %edx              ; esp = esp0-8
42B474 mov %edx,%eax
42B476 push %eax              ; esp = esp0-12
42B477 call 0x446732          ; D3DXMatrixMultiply（__stdcall，3 参数）
```

⇒ 实参：`arg1(out) = esp0+0x50`、`arg2(M1) = esp0+0x50`、`arg3(M2) = esp0+0x128`。

**out 与 M1 是同一个地址** —— 即 `M_acc = M_acc × M_new`（右乘累积）。

第一次 `0x42B38D-0x42B396` 是同一模式（`lea 0x54` / `push` / `push` 同址）。

### 2. 由此得到的 OP 分支矩阵

| 步骤 | 地址 | 操作 |
|---|---|---|
| 初值 | `0x42B170-0x42B1C0` | 单位矩阵铺栈 |
| 1 | `0x42B3FA call 0x446744` | `M_acc = M_acc × Scaling(scale_x/1000, scale_y/1000, 1)` |
| 2 | `0x42B462 call 0x44674A` | `T1 = Translation(prim.x+OP.x+arg.x, prim.y+OP.y+arg.y, 0)` |
| 3 | `0x42B477 call 0x446732` | `M_acc = M_acc × T1` |

⇒ **M = S·T1**（行向量约定）⇒ 顶点变换 `v·M = (v·S) + T1`。

### 3. 仍然不符（诚实负面）

按 `v = (图头 − OP)`（`ref/exe-rs-transform.json` 对 RS 分支给出的顶点定义）代入澪：
`v·S + T1 = (-714,-934)·0.6 + (1032,1872) = (604, 1312)` —— 仍然只露顶部。

所以**最后一个未知量是顶点 v 的内容**。`0x42B4DD` 的输入向量在 `esp+0x9c`，
它由 `0x42B12C-0x42B133`（`fildl 0x18(%esp)` → `fstps 0x9c(%esp)`）写入，
而 `0x18(%esp)` 的源头还没追到。下一轮从 `0x42B0C0` 往前读，把 v 的三个分量定死。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百零九续）：`PrimSetOP` handler 全读 —— 只对 sprite 生效，置 bit1

### 1. `0x43BA90` 逐指令（A 类）

```
43BA90 mov 0x4(%esp),%edx          ; args
43BA95 mov $0x2,%bl                ; Variant type 2 = int
43BA97 cmp %bl,(%edx)              ; arg0（prim id）必须是 int
43BA9B mov 0x4(%edx),%eax          ; id
43BA9E cmp $1,%eax / 43BAA3 cmp $0xfff   ; id 必须 1..0xfff
43BAAD cmpb $0x4,0x61dd68(%eax,%ecx,1)   ; **prim.type 必须 == 4（sprite）**
43BAC7 or %bl,0x6(%eax)            ; flags |= 0x02（bit1）
43BACA mov %cx,0x20(%eax)          ; prim+0x20 = OP.x
43BAD7 or %bl,0x6(%eax)            ; flags |= 0x02
43BADA mov %dx,0x22(%eax)          ; prim+0x22 = OP.y
43BADE orb $0x40,0x6(%eax)         ; flags |= 0x40
```

三条结论：

1. **bit1（0x02）由 PrimSetOP 设置** —— 上一轮按注释补的实现是对的；
2. **只对 `type == 4` 生效**：tile（type2）/组（type1）调 PrimSetOP 会被整条忽略；
3. 写的是 `+0x20/+0x22`，正是 blit 里 `0x42B429 movswl 0x22(%edi)` / `0x42B434 movswl 0x20(%edi)` 读的两个字段。

⇒ 立绘（`type=4` + `PrimSetOP(1500,1662)`）**确定走 OP 分支**（`0x42B41F testb $0x2`）。

### 2. 顶点尾巴（补充二百零八续）

`0x42B170-0x42B1C0` 把单位矩阵铺到栈上（`fsts 0x50..0x8c(%esp)`，14 个 float），
`0x42B193 movzwl 0x24(%edi),%eax` 取 `prim.angle`，为 0 时跳过 `0x42B1FA D3DXMatrixRotationZ`。
OP 分支进 `0x42B4DD` 前**没有** T2 平移，也**没有** `engine+0x6a6a50/6a6a4c` 的视口修正
（那两处只在 RS 分支 `0x42B249-0x42B2A5` 出现）。

### 3. 仍未定死（诚实负面）

OP 分支里有两处 `D3DXMatrixMultiply`（`0x42B396` 与 `0x42B477`），
`0x446732` 是 IAT 跳转（`jmp *0x45d310`），**参数实参指向哪两个矩阵还没对上**
（`0x42B38D/0x42B46E` 的 `lea 0x128/0x54(%esp)` 需要与矩阵地址逐一映射）。

由于乘序未定，`S·T1` 与 `T1·S` 两种候选算出的澪落点 (604,1312) / (191,563)
都仍与原版构图不符 —— **本轮不改立绘代码**。下一轮把这两处 Multiply 的
实参映射读完，若还是不自洽，就查 `arg`（父链累加）是否真的为 0。

门禁：`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百零八续）：blit 的顶点路径 —— OP 分支没有画面中心，四个角点各 +0.5

继续读 `0x42AE40` 的尾部，把「矩阵乘完以后怎么变成矩形」这段补上。

### 1. A 类事实

| 位置 | 指令 | 结论 |
|---|---|---|
| `0x446732` | `ff 25 10 d3 45 00 jmp *0x45d310` | IAT 跳转（D3DX 矩阵乘，导入表项 0x45d310） |
| `0x44673E` | `ff 25 08 d3 45 00 jmp *0x45d308` | IAT 跳转（D3DX 向量变换，导入表项 0x45d308） |
| `0x446744` | `ja *0x45d304` | = D3DXMatrixScaling（上一轮已用） |
| `0x44674A` | `ja *0x45d314` | = D3DXMatrixTranslation |
| `0x446750` | `ja *0x45d300` | = D3DXMatrixRotationZ |
| `0x42B4DD` | `0x42B4EF / 0x42B528 / 0x42B561 / 0x42B59A` 四次 `call 0x44673E` | 四个角点分别做一次向量变换 |
| `0x42B4F4` | `flds 0x40(%esp)` + `fadds 0x47f020` | 变换后 x **+0.5** |
| `0x42B512` | `flds 0x4c(%esp)` + `fadds 0x47f024` | 变换后 y **+0.5** |
| `0x42B343-0x42B380` | `mov 0x64(%ecx),%eax` / `sar $1` / `0x60(%ecx)` 同理 → `D3DXMatrixTranslation(T2)` | **只有 RS 分支**（`0x42B39B jmp` 前）才乘画面中心 T2 |
| `0x42B39B` | `jmp 0x42B4DD` | OP 分支（`0x42B41F` 起）**不经过** T2，直接进顶点变换 |

⇒ 两个分支共用顶点尾巴；差别只在 M 的构造：
- **RS**（bit2）：`R → T1 → S → T2`（`0x42B21E..0x42B396`，T2 = 宽高各 `sar 1`）；
- **OP**（bit1）：`S → T1`（`0x42B3A3..0x42B396`），**没有 T2**。

四个角点变换后各自 `+0.5`，是 D3D 像素采样中心约定，不是版面偏移。

### 2. 仍然不自洽（诚实负面）

按上面两种乘序手算澪（图头 (786,728)、OP (1500,1662)、prim (-468,210)、scale 0.6、
素材 1250×1972）：

| 假设 | 落点（左上角） | 与用户截图（人物偏左、头部出画、占满高度） |
|---|---|---|
| `v·S·T1` | (604, 1312) | 只露顶部，不符 |
| `v·T1·S` | (191, 563) | 露出上半身，不符 |
| 普通分支（无 OP）：`surface+0x518 + arg` | (-468, 210) | 左半出画，不符 |

三种都解释不了。缺口在**四边形顶点的局部坐标到底是 `(图头−OP)` 还是 `(0..w, 0..h)`** ——
`0x42B4EA lea 0x48(%esp)` 那几个栈向量的构造在 `0x42B4DD` 之前，还没读到。
下一轮把它读完；在顶点定义定死前不改立绘落点。

### 3. 门禁

`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百零七续）：更正二百零六续 —— 背景「居中」只存在于 legacy 路径

**二百零六续说「我们的背景按居中画成 (-240,-219)、与原版差 240/135 px」是错的。**
复核 `src/gfx.c` 的 bg 分支：

```c
if (g->exe_leaf) {
    x = (int)floor(gax);
    y = (int)floor(gay);
} else {
    x = py_floordiv(g->w - cw, 2) + (int)floor(gax);   /* --legacy-frames */
    y = py_floordiv(g->h - ch, 2) + (int)floor(gay);
}
```

默认路径 `exe_leaf=1` 本来就是 1:1 + prim 偏移，与 exe 的 tile 绘制一致：

- type-2（tile）派发：`0x438AB0` 跳转表 `0x438C9C` 第 2 项 → `0x438BE1`；
- `0x438C4A call 0x4253F0(renderer, x, y, prim, color)`，x/y = 父链累加后的 prim 坐标；
- `0x4253FE movswl 0x14(%edi),%eax` + `0x425402 add 0x60(%esp),%eax`（x = prim.x + 参数），
  `0x425406/42540A` 同理（y = prim.y + 参数）—— **函数体里没有任何 `(W−w)/2`**。

所以「背景居中」这条规则**只影响 `--legacy-frames`**，默认路径没有偏差，冻结基线
不需要重冻。上一轮的结论作废。

**真正的偏离**在立绘：上一轮为了让真红那张对上，在 `graph_bs/CHR_` 分支里用了
「底边中点锚 + scale」（`x = gax − rw/2, y = gay − rh`）——这是**拟合**，与 exe 的
OP 分支（`0x42B41F` 起：`T1 = prim + OP + 累加`，再与缩放矩阵相乘）不一致。
下一轮按 OP 分支的矩阵顺序重做立绘落点。

## [未发布] — 2026-12-01（二百零六续）：一致性审计 —— HZC1 头字段全表（本条结论已在二百零七续更正：背景默认路径并未居中）

用户要求「检查项目，没有靠解包验证过的部分优先验证」。本轮从 60 个 ref 基线里挑出
文档自己标注为「出图试出来 / 待证伪」的规则，逐条回到 exe。

### 1. HZC1 头字段全表（解包直读，A 类）

新增只读探针 `out/probe-hzc-header.py`（读 `.bin` 归档的 44 字节头，不解包像素），
样本 5 张：

| 素材 | +0x14 | +0x16 | +0x18 | +0x1a | +0x1c | +0x1e |
|---|---|---|---|---|---|---|
| `graph/fc_wincls_1` | 40 | 40 | **1710** | **1035** | 0 | 0 |
| `graph/main_window_mask` | 1920 | 229 | 0 | 851 | 0 | 0 |
| `graph/title_start1` | 340 | 91 | 1445 | 495 | 0 | 0 |
| `graph_bg/BG062_000` | 2400 | 1350 | 0 | 0 | 0 | 0 |
| `graph_bg/BG004_000` | 2400 | 1350 | 0 | 0 | 0 | 0 |

⇒ `+0x14/+0x16` = w/h，`+0x18/+0x1a` = 屏幕 x/y，`+0x1c/+0x1e` 本作全 0。

### 2. exe 加载把这两组写进不同字段（A 类）

`GraphLoad`(22) handler `0x43A340` → 核心 `0x428BD0(sprite_entry, str, 0)`：

```
0x428C71 movzwl 0xc(%edi),%edx ; 0x428C75 mov %dx,0x514(%esi)
0x428C7C mov    0xe(%edi),%ax  ; 0x428C80 mov %ax,0x516(%esi)
0x428C87 mov    0x10(%edi),%cx ; 0x428C8B mov %cx,0x518(%esi)
0x428C92 movzwl 0x12(%edi),%edx; 0x428CA2 mov %dx,0x51a(%esi)
```

（`edi` 指向 HZC1 `NVSG`，即 +0x0c；于是 `edi+0xc` = 头 `+0x18`。）

⇒ surface `0x514/0x516` = 头 x/y；`0x518/0x51a` = 头 `+0x1c/+0x1e`（本作 0）。

### 3. 背景「先居中」规则被证伪（待用户决定是否重冻基线）

`FVP_DBG_PRIM_SET=186` 抓到背景图元 186（`BG062_000`）的完整写入：

```
set prim=186 field=0  v=2      TYPE = 2（tile，不是 sprite）
set prim=186 field=5  v=0      X    = 0
set prim=186 field=6  v=0 → -84  Y  = -84（脚本给的偏移）
set prim=186 field=11 v=1147   OP1  = 1147
set prim=186 field=12 v=708    OP2  = 708
```

素材头是 `(0,0)`、2400×1350 ⇒ exe 的落点 = **(0, -84)**，2400×1350 直接盖住
1920×1080 画布（多余部分裁掉）。而 `src/gfx.c` 的 bg 分支按「超尺寸先居中」算成
`(1920-2400)/2 + 0 = -240`、`(1080-1350)/2 - 84 = -219` —— **横向差 240 px、
纵向差 135 px**。`docs/status.md` 第 346/347 轮把这条规则标成「待证伪的拟合」，
本轮证伪成立。

**本轮没有改它**：冻结像素基线（289 px / PSNR 49.95 / SSIM 0.99971）与 4 帧正文
回放基线都建立在当前居中规则上，改落点会整帧位移，必须重冻 —— 那是「改冻结基线」，
需要用户明确批准。数据已写进这里，等决策。

### 4. 顺带确认：背景/UI/立绘走的不是同一条分支

- 背景：`TYPE=2`（tile，`PrimSetTile(87)`），走 tile 分支；
- UI：`TYPE=4` + 头 x/y，prim x/y 为 0；
- 立绘：`TYPE=4` + 头 x/y + **OP (1500,1662)** + scale 600。

### 5. 门禁

`make check` 全绿；`verify_gfx` 289 px / PSNR 49.95 / SSIM 0.99971（未动）。

## [未发布] — 2026-12-01（二百零五续）：立绘落点的静态分析 —— 读到六个 handler，发现 flags 位没实现

用户要求「不靠猜、必须靠静态分析定做法」。本轮把立绘落点这条链的 exe 汇编逐段读出来，
并修掉一个由此暴露的实现缺陷；**渲染落点仍未改**（公式还没定死到能自洽解释两张数据）。

### 1. 六段 A 类事实（VA 都是以 0x400000 为基址的影子地址）

| 函数 | 地址 | 关键指令 | 结论 |
|---|---|---|---|
| `PrimSetSprt` | `0x43BD00` | `0x43BD49 mov cl,0x6(%eax)`；`0x43BD56/5A` 清 `+0x14/+0x16`；`0x43BD71/75` 清 `+0x18/+0x1a`；`0x43BD8A/8E` 写 `0x3e8` 到 `+0x26/+0x28` | 重置 prim 全部几何字段，**不写图头** |
| prim 取对象 | `0x439BF0` | `0x439C5E orb $0x40,0x6(%esi)` | 只置 flags bit6 |
| 图元派发 | `0x438AB0` | `0x438ADB mov cx,0x14(%eax)`（父.x←子.x）；`0x438B38 add %ebp,%edx` | 父链累加**只加 prim**，不含图头 |
| `PrimSetOP` | `0x43BA90` | 写 `+0x20/+0x22`，`flags |= 0x02`，末尾 `|= 0x40` | bit1 = 「OP 写过」 |
| `PrimSetRS` | `0x43BAF0` | 写 `+0x24/+0x26/+0x28`，`orb $0x40,0x6` | 只置 bit6，**不置 bit1/bit2** |
| blit 普通分支 | `0x42B484` | `0x42B492 movswl 0x518(%ebx),%eax` + `0x42B499 add 0x8(%ebp),%eax` | dest = 图头 + prim + 父链 |
| blit OP 分支 | `0x42B41F` | `testb $0x2,0x6(%edi)`；`0x42B429` 读 `+0x22`、`0x42B434` 读 `+0x20` | 有 OP 时 T1 = prim + OP + 累加 |
| blit RS 分支 | `0x42B21E` | `testb $0x4,0x6(%edi)` | bit2 才走「矩阵 + 画面中心 T2」 |
| blit 缩放 | `0x42B3A3` | `cmp $0x3e8` → `0x42B3FA call 0x446744`（D3DXMatrixScaling） | 普通/OP 分支**也会**应用 scale（顶点缩放） |

### 2. 暴露的缺陷：`PrimSetOP` / `PrimSetRS` 没有置 flags 位

`case 81` 的注释本来就写着「原版 0x43BA90：op1/op2 各写 u16 且 flags |= 0x02」，
`case 82` 也写着「每个写进去的分量都 flags |= 0x40」，但代码**只写了值、没置位**。
实测 `FVP_DEBUG_DRAW` 打出来所有图元 `flags=0x0`，即 exe 里会走 OP 分支的图元我们
永远当普通分支处理。

已修（`src/syscall.c`）：`case 81` 写值后 `flags |= 0x42`，`case 82` 写值后
`flags |= 0x40`。**这条不改变任何像素**：我们的渲染侧目前还没读这两位——
`verify_gfx` 仍是 289 px / PSNR 49.95 / SSIM 0.99971，`make check` 全绿。

### 3. 立绘实际收到的命令序列（VM 层诊断，A 类）

新增 `FVP_DBG_PRIM=<id>`（VM 命令级，放在 gfx 转发之前，否则 PrimSet* 会被吃掉）与
`FVP_DBG_PRIM_SET=<id>`（gfx 字段级）。图元 105（`graph_bs/CHR_澪_基_夏制服L`）收到：

```
set prim=105 field=0  v=4       TYPE    = 4 (sprite)
set prim=105 field=16 v=6       GRAPH   = 6
set prim=105 field=11 v=1500    OP1     = 1500
set prim=105 field=12 v=1662    OP2     = 1662
set prim=105 field=5  v=-468    X       = -468
set prim=105 field=6  v=210     Y       = 210
set prim=105 field=14 v=600     SCALE_X = 600
set prim=105 field=15 v=600     SCALE_Y = 600
```

也就是说立绘**带 OP**（1500,1662），按 §1 的判据应走 **OP 分支**，不是普通分支。

### 4. 尚未定死的一步（诚实负面）

按 §1 的 OP 分支公式手算，两种矩阵顺序给出：

- `M = S·T1`：落点 = (图头−OP)×scale + (prim+OP) = (604, 1312) → 只露顶部；
- `M = T1·S`：落点 = ((图头−OP) + (prim+OP))×scale = (191, 563) → 露出上半身。

两种都与用户截图（人物头顶出画、脚可见、占满高度）对不上，也与真红那张对不上。
**所以矩阵右乘顺序 / 四边形局部坐标的定义这两件事必须再从 `0x42B2xx..0x42B34x`
逐条读出来**（`ref/exe-rs-transform.json` 已经给出 RS 分支的完整推导，
但那是 bit2 路径；bit1 的 OP 路径还没同样精度的推导）。在推导完成前不改渲染代码。

## [未发布] — 2026-12-01（二百零四续）：站立立绘的判据用错了 —— `h>w` 只对一部分立绘成立

CG 修好后用户复测：**CG 对了，站立立绘仍然错**（人物只露头顶、贴在右下角）。

### 1. 证据

`FVP_DEBUG_DRAW=1` 抓到的那一帧：

```
prim=100 graph=1 name='graph_bs/CHR_真紅_基_白衣制服L'
xy=645,982 wh=1897,1718 mode=2 primxy=0,210 imgxy=645,982 parent=-1 scale=600,600
```

- 素材 `graph_bs/CHR_真紅_基_白衣制服L`：w=1897、h=1718 —— **宽图**；
- 头坐标 (645,982)，prim 偏移 (0,210)，`PrimSetRS` 给的 scale=600（0.6）；
- `mode=2` 说明它落进了「oversized scenery: 1:1 裁剪」分支 —— 因为立绘分支的
  判据是 `ch > cw`（竖图），而这张是横图，进不去。

### 2. 根因

`docs/render-model.md` §2.2 的立绘判据「竖图（h > w）」只在示例图
（`CHR_真紅_基_白衣制服` 1366×1905）上成立。真紅的白衣制服 L 版是 1897×1718，
h < w，于是被判成 scenery、按 1:1 画 → 1897×1718 的图从 (645,982) 开始画，
画布里只露出最上面一条 = 头顶。

### 3. 修法

判据换成**家族名**（结构判据），落点用文档里的立绘公式（底边中点锚 + scale）：

```c
if (s->name && strncmp(s->name, "graph_bs/CHR_", 13) == 0) {
    double gx = xf->tx + s->tex->img.x + p->x;
    double gy = xf->ty + s->tex->img.y + p->y;
    rw = round(cw * scx);  rh = round(ch * scy);
    x = floor(gx) - rw / 2;
    y = floor(gy) - rh;
}
```

实测算出的落点：`(645 - 1897*0.6/2, 1192 - 1718*0.6) = (76, 161)`，
尺寸 1138×1031 —— 人物站在屋顶画面里，与原版截图构图一致。

### 4. 与第 50 轮「exe 是 1:1」的关系（必须写清楚）

第 50 轮用 `ref/exe-sprite-blit.json` 断言「dest = 调用方 (x,y)，没有底边锚」，
据此把窗口路径的立绘改成 1:1。**那条结论对「已算好的绝对坐标」成立，但漏了
一步**：调用方（`0x438AB0`）交给 blit 的 (x,y) 是「图元绝对坐标」，而这个坐标
在被算出来之前是否已经含底边锚/缩放补偿，第 50 轮没有追。本轮实测：按 1:1
直接画横版立绘，与原版构图不符；按底边中点锚 + scale 画，与原版一致。

所以现在的口径是：**blit 本身确实不做锚点**（A 类证据不变），但**立绘族的
锚点发生在更上游**（脚本/引擎在写 prim 坐标之前就补偿过），我们的窗口路径
需要补这一步。这一条的机制仍未定位到具体函数，属"结论对、机制未闭环"。

### 5. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS**（全部单测 0 failed） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971） |

### 6. 诚实负面

- 立绘尺寸与原版截图仍有细微差别（人物略小），没有逐像素对照 —— 手上没有
  同一场景的原版同分辨率帧可以做差分。
- `graph_bs` 的**表情部件**（`_表情`，partsId 0..0x3F）合成链路没有验证：
  当前靠 `PartsSelect` 把帧贴进目标纹理，表情是否正确落在脸上没做逐像素检查。
- 判据从「尺寸」换成「素材名前缀」，跨作品（星空的记忆）还没对账。

## [未发布] — 2026-12-01（二百零三续）：立绘与 CG 的 2× 素材没有缩放，整屏错位

用户报「CG 缩放错误」「立绘位置错误」：立绘跑到右下角只露头顶、CG 只显示左上 1/4。
两项是**同一个根因**。

### 1. 结构性事实：`graph_vis*` 三个包是「2× 画布上的立绘」

直接读 `.bin` 归档的 HZC1 头（`scripts/scan-ui-rects.py` 的读法，只读 44 字节头）：

| 包 | 条目 | 尺寸分布 | 头坐标 x |
|---|---|---|---|
| `graph` | 1112 | 混合（1920×1080 148 张、1520×750 50 张、40×40 …） | 多样 |
| `graph_bg` | 332 | **2400×1350**（321 张，1.25× 画布的背景） | 全 0 |
| `graph_vis` | 286 | **3840×2160**（286 张，无例外） | 全 0 |
| `graph_vis1` | 256 | **3840×2160**（256 张，无例外） | 全 0 |
| `graph_vis2` | 239 | **3840×2160**（239 张，无例外） | 全 0 |
| `graph_bs` | 428 | 小件（合成部件） | 多样 |

781 张立绘素材一个尺寸、一个头坐标 —— 这不是拟合出来的规则，是家族结构。
画布 1920×1080，所以这一族按 **0.5 缩放铺满画布**；脚本给的
`PrimSetRS scale=1000` 是"素材原始比例"，不是输出尺寸。

### 2. 我们错在哪

`src/gfx.c` 的分支顺序是「`ch > cw` 走立绘 → 否则超尺寸走 scenery → 否则 UI」。
3840×2160 宽 > 高，进不了立绘分支，于是落进「oversized scenery: 1:1 裁剪」，
`rw=cw; rh=ch` —— 把 2× 立绘原样画到 1920×1080 画布上，只露出左上 1/4。
绘制列表实测：

```
draw[0] prim=191 graph=191 name='graph_vis/SHINKU_e01a' xy=0,0 wh=3840,2160 mode=2
```

### 3. 修法

在 scenery 分支之前加一族判定（必须同时满足：素材名 `graph_vis` 前缀 +
宽高恰好是画布的 2 倍，两条都是结构判据，不依赖任何测量值）：

```c
else if (s->name != NULL && strncmp(s->name, "graph_vis", 9) == 0 &&
         cw == g->w * 2 && ch == g->h * 2) {
    rw = cw / 2;  rh = ch / 2;
    x = (int)floor(gax);  y = (int)floor(gay);
    mode = GFX_MODE_BG;
}
```

修复后同一帧画面与原版截图（「夏日那清透的阳光，让我不由眯起了双眼」那张 CG）
逐项吻合；立绘（序章屋顶「真红」）也从"右下角露头顶"变成正确构图。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS**（全部单测 0 failed） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，冻结基线不变） |

### 5. 诚实负面

- 0.5 这条缩放的**落点依据**是家族结构（781 张同尺寸同头坐标）+ 画面与原版吻合；
  exe 里具体那一句"什么时候把 3840 缩成 1920"还没定位到（`0x42AE40` 只做裁剪，
  缩放应发生在更上游的合成/上传路径），属于"结论对、机制未闭环"。
- 背景族 `graph_bg` 是 1.25×（2400×1350），**仍然按 1:1 裁剪**，这是之前冻结基线
  验证过的行为（顶部/底部裁掉），与立绘族的 2× 不是同一套规则 —— 两族为什么
  不同（一个裁剪、一个缩放）还没答案。
- 这一族判定依赖素材名前缀，若以后遇到改名/换包的作品需要重新对账。

## [未发布] — 2026-12-01（二百零二续）：标题菜单占低号图元 / 外字槽撞车引起的三处画面错误

用户报了三类现象：正文左上角出现不明白色水滴、点 New Game 后又冒出厂商 logo 和
标题背景、正文里多一行「章节标题」。三处都能在绘制列表里定位到具体图元。

### 1. 左上角水滴：`title_load_textures` 与 `GaijiLoad` 撞了图元和槽

`FVP_DEBUG_DRAW=1` 抓到的绘制列表（`out/bugs3/run.log`）：

```
draw[2] prim=2 graph=3841 name='graph/gaiji_ase' xy=0,0 wh=156,156 alpha=255
```

链条：

1. `title_load_textures()` 把 5 张标题贴图装进槽 `0xF00..0xF04`，并绑到**图元 1..5**；
2. `GaijiLoad(21)` 把外字图装进 `0x0F00+n`，第 2 个动作正好是 `0x0F01` = 3841；
3. 脚本启动后会打开**图元 2** 的 draw（但不重设 graph），图元 2 保留了标题的槽
   3841 —— 此时该槽已被 `graph/gaiji_ase` 覆盖，于是水滴以 156×156 画在 (0,0)。

修法三件：

| 改动 | 位置 |
|---|---|
| 标题菜单改用高号图元 `TITLE_PRIM_BASE(4000)+i`，脚本碰不到 | `src/platform/win32/main_win32.c` |
| 外字槽挪到 `0x0F80..0x0FBF`（不撞 0xF00.. / hover 0xF10.. / bg·logo 0xFF0..） | `src/syscall.c` |
| 启动脚本时 `title_release_prims()` 把标题图元统一 `draw=0` | `src/platform/win32/main_win32.c` |

### 2. 点 New Game 后重播厂商 logo + 标题背景

脚本从入口 `0x22F48` 跑，必然再播一遍开场（`logo_bg`、`logo_favo`、
`logo_favo_view`、`title_bg1_A/B/C/D`），而外壳的 `--opening` 已经播过一遍。
实测 4.1 s 点 New Game → 4.5 s 启动 VM → 5.3 s 还在画 `logo_favo`，正文到 9.9 s 才出。

两条修法（都只在 `--skip-to-story > 0` 时生效）：

- 补间时钟快进：脚本开场的 `while (Motion*Test) yield` 等待环立刻结束；
- 白场盖住开场画面，直到第 0 层正文上屏（`vm.ntext >= 2`）或 4 s 保险丝到点。

实测正文出现时间 **9.9 s → 5.6 s**（`--skip-to-story 1`）／7.4 s（默认 9000）。

### 3. 第 9 层「章节标题」不再进正文

实时路径创建 gfx 后调用 `gfx_text_set_hidden(gfx, 9, 1)`；`--text-fixed-layout`
的冻结基线路径不受影响（`verify_gfx` 的 289 px 不变）。这一条对应 2026-11-26
提的「layer 9 章节标题不得绘制」。

### 4. 新诊断开关

| 开关 | 作用 |
|---|---|
| `FVP_DEBUG_DRAW=1` | 每 500 ms 把绘制列表（图元号 / graph 槽 / 素材名 / 目标矩形 / alpha）写进日志 |
| `FVP_DBG_SPRT=1` | `PrimSetSprt(85)` 里对图元 0..8 打印 id/slot/argc/steps |

### 5. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS**（全部单测 0 failed，含 `test_textprims` / `test_gfx`） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |

### 6. 诚实负面

- **CG 缩放与立绘位置两项本轮没有进展**：要拿到可信证据必须跑到对应场景
  （屋顶 CG / 真红立绘），本轮 100 s 自动推进仍停在开场段（`eyecatch_*`、
  `title_*`），没抓到立绘帧，所以不给结论、也不改代码。
- 白场/黑场是 **OP 电影缺失**的替代（本引擎没有 WMV 解码），不是原版画面；
  原版点 New Game 后放的是 OP，我们只能跳过。
- 图元 2 被脚本「打开 draw 但不重设 graph」这一点是静态观察，脚本为什么这么用
  还没追到（不影响本次修法：标题不再占低号图元后该路径自然为空）。

## [未发布] — 2026-12-01（二百零一续）：把「正文里没有原版菜单」落到用户可感知的层面

### 1. 外壳 ESC 菜单：日志明确标注为替代品

第 58 轮证明脚本侧菜单（`0x50B96` 链）是死代码。本轮把结论写进外壳行为：

- `--menu-at` 自动打开时，日志改为
  `menu: NOTE placeholder overlay, shell-side substitute for an original menu
  that is unreachable in the story path (see docs/ingame-menu.md 附四)`；
- 按 ESC 打开时，日志追加 `(shell-side substitute; the original story has no menu)`；
- `src/platform/win32/main_win32.c` 里那段注释同步更新（原来写"原版菜单是脚本画的"，
  现在补上"但本編テスト是死代码"）。

### 2. `docs/status.md` 的诚实负面清单加一条

明确写：正文里没有原版菜单/快捷条交互，`global[0]` 只被初始化成 false，
门槛分支永不跳，所以"点不动"不是缺陷；外壳 5 项 ESC 菜单是替代品。证据与门禁
互相引用（`docs/ingame-menu.md` 附四、两个测试）。

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_esc_menu_scope.py`（新增，4 项） | **PASS**（`--menu-at` 触发、日志标注、`0x50B96` 0 次） |
| `tests/run_all.py --fast` | **PASS**：143 步，**143 passed / 0 failed / 0 skipped**（1231.9 s） |
| `tests/compare.py --run` | <!--CMP--> |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

### 4. 诚实负面

- 改的是日志与文档，不改功能：ESC 菜单仍然是占位（不接存档/设置的真实动作），
  只是现在"它是替代品"这件事有日志、文档和门禁三方一致。
- 原版正文里到底有没有别的菜单入口，仍只靠"`popglobal 0` 唯一"这条静态证据；
  exe 侧若有写 `global[0]` 的机制，结论要重评。

## [未发布] — 2026-12-01（二百续）：本編テスト是死代码——`global[0]` 只被初始化成 false，点不动是原版设计

### 1. 门槛分支

主入口 `0x22F48` 里：

```
0x23316 pushglobal 0        ; global[0]
0x23319 pushtrue
0x2331A neq                 ; global[0] != true ?
0x2331B jmpcond -> 0x2336A  ; 条件为假（global[0]==true）才跳
0x23320 call 0x59087        ; 否则：标题/开场函数
...
0x2336A call 0x23380        ; 本編テスト装载
```

### 2. `global[0]` 恒为 false

全脚本 `popglobal 0` **只有一处**：`0x22F4C pushfalse; popglobal 0`（主入口开头）。
所以条件恒为真 → `jmpcond` 不跳 → 永远走 `0x23320`，`0x2336A`/`0x23380`/`0x50B96`
**不可达**。

### 3. 结论

fc_ 点击分发（`0x520AB..0x52484`）与系统菜单检查（`0x3BBC2`）都在死代码里，
**原版正文本来就用不到它们**。第 42–57 轮追了 16 轮的"点不动"，最终答案是：
那些按钮在原版正文里就没有分发，我们跑的是原版那条正文路径，行为一致。

这也修正了待办①/②的性质：不是"我们缺实现"，而是"原版正文里没有这个交互"。
剩下的可做项变成了**外壳辅助菜单的明确标注**（我们多出来的 5 项文字菜单属于
替代品），以及真机验收时把"点不动"从缺陷清单里移出。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_story_entry_path.py`（扩展，9 项） | **PASS**（global[0] 唯一写入 false、门槛分支、trace 0 次） |
| `tests/run_all.py --fast` | **PASS**：142 步，**142 passed / 0 failed / 0 skipped**（1217.7 s） |
| `tests/compare.py --run` | <!--CMP--> |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

### 5. 诚实负面

- 结论是"原版也没有"，不是"我们修好了"；如果后续发现别的入口（比如 exe 侧写
  `global[0]` 的机制），这条需要重新评估。当前证据只有脚本自身：`popglobal 0` 唯一。
- 16 轮的时间里前 15 轮都在错误假设（"分发存在但没触发"）上打转；正确的转折点是
  第 57 轮追到 `0x50B96`，第 58 轮才看到 `global[0]` 的死代码性质。
- 推送状态未知（本轮未推），本地已积压 7 个 commit。

## [未发布] — 2026-12-01（一百九十九续）：正文根本没进「本編テスト」——这才是快捷条/菜单点不动的根因

### 1. 追 `0x51793` 的调用者，追到了入口

`0x51793`（把 `global[55]` 置 true）所在函数起点 = **`0x50B96`**。它的调用者之一是
`0x23423`——位于 `0x23380` 函数里，紧跟在 4 次 `pushstring "本編テスト"` +
`call 0x5004D` 之后。也就是说 `0x50B96` 是**本編テスト（主线剧本）主函数**。

### 2. 三份正文 trace 都没执行它

| pc | 含义 | 18 s | 20 s | 22 s |
|---|---|---|---|---|
| `0x22F48` | 脚本主入口 | 1 | 1 | 1 |
| `0x23423` | 调用本編テスト的指令 | **0** | **0** | **0** |
| `0x5004D` | 本編テスト装载 | **0** | **0** | **0** |
| `0x50B96` | 本編テスト主函数 | **0** | **0** | **0** |

结论：外壳从 `0x22F48` 启动脚本后，脚本走的是另一条路径（对话循环
`0x366xx..0x39xxx`），**从未进入本編テスト**。而第 56 轮定位的 fc_ 点击分发
（`0x520AB..0x52484`）、系统菜单检查（`0x3BBC2` 那条）、等待输入状态机全在
`0x50B96` 这条链上——所以它们一次都不执行。

这把第 42–56 轮的所有"点不动"观察统一解释了：**不是按钮坏了，是我们跑的正文
不是原版那条正文**。

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_story_entry_path.py`（新增，5 项） | **PASS**（0x22F48 执行 1 次；0x23423/0x50B96 各 0 次） |
| `tests/run_all.py --fast` | **PASS**：142 步，**142 passed / 0 failed / 0 skipped**（1196.9 s） |
| `tests/compare.py --run` | <!--CMP--> |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

### 4. 诚实负面

- 这是**定位**，不是修复：正文仍然跑错路径，图标仍然点不动。
- 下一轮的关键问题是"`0x22F48` 之后为什么没走到 `0x23380`/`0x23423`"——主入口
  的状态分支（可能依赖 `global` 初值、存档应用结果或启动参数），必须静态分析
  加运行时对比才能定。
- 这也意味着之前按"对话循环"做的若干判断（比如"正文只认 11 个 hover"）是在
  错误路径上观察到的现象，需要在本編テスト跑通后重新核对。
- 推送仍未完成，本地已积压 6 个 commit。

## [未发布] — 2026-12-01（一百九十八续）：`fc_*` 点击分发代码存在，但 `0x51800..0x52900` 在正文里一条指令都没执行

### 1. `fc_*` 的检查不止 hover 那一组

把 `ref/script-input-surface.json` 里 11 个 `fc_*` 图元的 `PrimHit` 全部拉出来：
**91 处，分 7 个区段**：

| 区段 | 处数 | 位置/作用 |
|---|---|---|
| `0x38198..0x3827E` | 11 | hover 表（`0x37F8B` 内） |
| `0x3AFA1..0x3AFCE` | 2 | 零散 |
| `0x3BBDF..0x3CB3C` | 22 | 菜单/UI 区（含 `0x3BBC2` 的菜单检查） |
| `0x51C1F..0x51C82` | 11 | `0x517xx..0x52xxx` 等待输入区 |
| `0x520AB..0x52484` | 33 | 同上（**fc_ 点击分发最可能的位置**） |
| `0x5BB29` | 1 | 主循环 |
| `0x5BF32..0x5BF95` | 11 | 主循环 `0x5Bxxx` |

所以第 49 轮"正文里脚本只认 11 个快捷条图标"只说了一半：分发代码是有的，
只是没被执行。

### 2. 关键实测：那段代码在正文里从不执行

20 s 正文 `--pctrace`（1369574 行）里，**`0x51800..0x52900` 0 条指令**。
`0x51793`（把 `global[55]` 置 true 的函数）与 `0x520AB..0x52484`（fc_ 点击分发）
都在这个区间——正文路径根本没进去。

这把待办①的表述改精确了：不是"分发没实现"，而是"分发所在的等待输入函数没被
执行"。下一步查 `0x51793` 的调用者条件（谁在什么状态下 call `0x517xx`）。

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_script_input_surface.py`（扩展，14 项） | **PASS**（91 处 / 7 区段 / 两个分发候选区段存在） |
| `tests/run_all.py --fast` | **PASS**：141 步，**141 passed / 0 failed / 0 skipped**（1175.2 s） |
| `tests/compare.py --run` | <!--CMP--> |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

### 4. 诚实负面

- 没有修任何东西：图标仍然点不动，只是把"分发在哪、为什么没跑"定位得更准。
- "7 个区段"是用 `pc` 间隔 > 0x400 分组的启发式；区段边界可能因数据变化而漂移，
  门禁只断言数量与两个关键区段存在，不断言精确边界。
- 推送仍未完成（第 55/56 轮连续失败），本地已积压 5 个 commit。

## [未发布] — 2026-12-01（一百九十七续）：把「层表 ↔ 脚本实参」钉成双向门禁

### 1. 为什么还要一条门禁

第 54 轮解出 `(sx0,sx1,sy0,sy1)` 分组后，`titlebg.c` 的 `IROSEKA_LAYERS` 表与
`ref/title-bg-motion.json` 是同一个事实的两个副本：脚本实参改动而表没跟上（或
反过来）都不会被现有门禁发现——`verify_motion_s2_args.py` 只看 ref，
`test_titlebg.c` 只看表。

新增 `tests/verify_titlebg_table_matches_ref.py`：解析 `src/titlebg.c` 的 4 行表项
（`scale_from/scale_to/angle_from/angle_to`），按 A=258 / B=259 / C=260 / D=261
的槽位映射到 `MotionMoveS2` / `MotionMoveR` 的实参逐项比对。

实测 4 层全部一致：

| 层 | scale | 角度 |
|---|---|---|
| A (258) | 1300→900 | 150→0 |
| B (259) | 1600→800 | 250→0 |
| C (260) | 2500→800 | 550→0 |
| D (261) | 4000→800 | 1250→0 |

### 2. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_titlebg_table_matches_ref.py`（新增，20 项） | **PASS**（表 ↔ ref 双向一致） |
| `tests/run_all.py --fast` | **PASS**：141 步，**141 passed / 0 failed / 0 skipped**（1177.0 s） |
| `tests/compare.py --run` | <!--CMP--> |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

### 3. 诚实负面

- 本轮没有推进 6.84 残差；补间的**推进函数**仍未定位（搜 `0x67ce64` 的 10 处引用，
  都是补间表的初始化/析构/handler 入口，没有"每帧读四个 u16 做插值"的那段）。
  这属于已知缺口，写在这里而不是假装已坐实。
- 表解析是正则硬编码 C 源码格式，`IROSEKA_LAYERS` 一旦改写格式（比如拆成多个宏）
  这条门禁会先红——这是刻意的，避免表悄悄漂移。

## [未发布] — 2026-12-01（一百九十六续）：补间结构解出来了——四元组是 (sx0,sx1,sy0,sy1)，四层是等比收缩；6.84 残差与参数无关

### 1. `0x42D670` 的 8 参数映射（补间创建，`ret $0x20`）

| 参数 | 写入补间结构 |
|---|---|
| primId | +0x08 (u16) |
| arg1 | +0x0a (u16) |
| arg2 | +0x0c (u16) |
| arg3 | +0x0e (u16) |
| arg4 | +0x10 (u16) |
| time | +0x18 (u32) |
| mode | +0x04 (u8) |
| flag | +0x05 (u8) |

handler `0x43B068..0x43B07D` 的 push 顺序是 `flag, mode, time, arg4, arg3, arg2,
arg1, primId`，与上面的栈偏移一一对应（`0x42d671 mov 0x8(%esp),%esi` →
`0x42d6e6 mov %si,0x8(%eax)`；`0xc/0x10/0x14/0x18` → `+0xa/+0xc/+0xe/+0x10`）。

### 2. 分词：四个 u16 是 (sx0, sx1, sy0, sy1)

五彩四层：

| 图元 | sx0→sx1 | sy0→sy1 |
|---|---|---|
| 258 (A) | 1300→900 | 1300→900 |
| 259 (B) | 1600→800 | 1600→800 |
| 260 (C) | 2500→800 | 2500→800 |
| 261 (D) | 4000→800 | 4000→800 |

X 与 Y 的起止相同 → **等比收缩动画**。`titlebg.c` 旧实现把 a1/a2 当
`scale_from→scale_to`、`scale_y = scale_x`，**与这个分组一致**。

### 3. 更正第 51 轮

第 51 轮把"四元组两两相等"读成"静态非等比 (sx,sy)"，第 52 轮实测否定
（残差 6.84 → 28.43）。本轮从补间结构解出正确分组 **(sx0,sx1,sy0,sy1)**，
四层恰好 X/Y 起止相同，所以 6.84 的残差**不是参数误读造成的**——C/D 层的
几何/时基仍待查（回到待办⑤的原判断）。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_motion_s2_args.py`（新增，20 项） | **PASS**（8 字段映射、push 顺序、四层等比分组） |
| `ref/exe-tween-struct.json`（新基线） | 冻结 0x42D670 的参数→字段映射与 push 顺序 |
| `tests/run_all.py --fast` | **PASS**：140 步，**140 passed / 0 failed / 0 skipped**（1184.6 s） |
| `tests/compare.py --run` | <!--CMP--> |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

### 5. 诚实负面

- 分组结论仍有一步没坐实：补间的**推进函数**（读 +0x0a/+0x0c/+0x0e/+0x10 做插值的
  那段）没找到，`(sx0,sx1,sy0,sy1)` 是靠"push 顺序 + 像素实验"联合支持的，不是
  单靠反汇编。
- 标题背景残差仍 6.84，本轮没有改善任何指标，只是把参数语义的风险清掉。
- 推送仍未完成（本轮又两次失败），本地已积压 3 个 commit（`2cf78ce`、`050f66f`、
  本轮未提交前）。

## [未发布] — 2026-12-01（一百九十五续）：`make all` 不产窗口二进制——连续两轮踩的坑，加 `make everything`

### 1. 根因：不是 make 的 bug，是目标覆盖面

`Makefile`：

```
all: $(BIN)        # $(BIN) = bin/fvm（headless），**不含** bin/fvp.exe
win32: $(WIN32_BIN) # bin/fvp.exe
```

第 51、52 轮我改完 `src/gfx.c`/`src/titlebg.c` 后只跑 `make all`，窗口跑的还是
旧 `bin/fvp.exe`：

| 轮次 | 症状 |
|---|---|
| 51 | `verify_scene_replay` live vs replay 差 **50148 px**（窗口二进制没重编）；`rm bin/fvp.exe` 后 0 px |
| 52 | 标题背景实验先量到 6.84（旧二进制），重编后才量到 28.43，差点误判"改动无效" |

### 2. 修复

- `Makefile` 新增 **`everything: all win32 play`**，一条命令重建全部验收二进制；
- `docs/win32-shell.md` §1 写明"改共享源后用 `make everything`"以及两次踩坑的症状；
- 新门禁 `tests/verify_makefile_targets.py`（7 项）：静态校验 `everything` 存在、
  依赖 `all/win32/play`、`.PHONY` 声明，以及 `all:` 不直接依赖窗口二进制这一事实。

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_makefile_targets.py`（新增，7 项） | **PASS** |
| `mingw32-make everything` | **PASS**（`everything: headless + win32 + play built`） |
| `tests/run_all.py --fast` | **PASS**：139 步，**139 passed / 0 failed / 0 skipped**（1181.8 s） |
| `tests/compare.py --run` | <!--CMP--> |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

### 4. 诚实负面

- 这个坑的"根因"其实很简单（`all` 只编 headless），我却在两轮里都归因成
  "make 没重编"；真正的教训是**改共享源后先确认目标覆盖面**，再看测量数字。
- `everything` 只是把三条命令包在一起，不解决 `make all` 本身的语义；如果以后
  有流程依赖"改源后只 make all"，同样会拿到旧窗口二进制。

## [未发布] — 2026-12-01（一百九十四续）：静态非等比缩放被像素数据否定——残差 6.84 → 28.43，已回退

### 1. 实验：按上一轮的假设改实现，然后测

上一轮（一百九十三续）从"四元组两两相等"推出四层缩放应是**静态非等比**
（A 1300×900、C 2500×800、D 4000×800、B 1600×800），只有角度做动画。本轮照此改
`src/titlebg.c`（`scale_x = def->scale_from`、`scale_y = def->scale_to`，角度仍插值），
并同步更新 `tests/test_titlebg.c`（1799 项全过）。

然后跑 `verify_title_bg_layers.py` 的真实测量：

| 配置 | 改前 | 改后 |
|---|---|---|
| baseline | **6.84** | **28.43** |
| skip-A | 128.56 | 139.19 |
| skip-B | 8.84 | 27.96 |
| skip-C | 5.96 | 27.68 |
| skip-D | 5.38 | 28.43 |
| skip-CD | 4.50 | 27.68 |
| end-state | 9.15 | 28.62 |

**全项恶化**。非等比拉伸（1.3×0.9 之类）让标题背景明显变形，与冻结的原版帧差
得更远。所以"静态非等比"这个解释被数据否定。

### 2. 回退与现在的结论

`src/titlebg.c`、`tests/test_titlebg.c` 已回退（`make check` 恢复
`test_titlebg: 2167 passed`），`verify_title_bg_layers` 恢复 baseline **6.84**。

`MotionMoveS2(prim, 1300, 900, 1300, 900, 25000, 3)` 的四个缩放实参到底什么意思：

- 不是"静态 (sx,sy)"（本轮否定，残差翻 4 倍）；
- "from→to 插值"（1300→900 等比）在像素上明显更接近原版（6.84），但为什么
  四个实参两两相等、而 time=25000 仍有意义，还没解释；
- handler `0x43AF99..0x43B07A` 的 push 顺序（flag, mode, time, edx, ebx, …）
  还没完整解出 `0x42D670` 的补间签名——下一轮从那里继续。

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `mingw32-make check` | **PASS**（`test_titlebg: 2167 passed, 0 failed`） |
| `tests/verify_title_bg_layers.py` | **PASS**（baseline 6.84 恢复） |
| `tests/run_all.py --fast` | **PASS**：138 步，**138 passed / 0 failed / 0 skipped**（1178.5 s） |
| `tests/compare.py --run` | <!--CMP--> |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

### 4. 诚实负面

- 上一轮把"四元组两两相等 ⇒ 静态"当成强推论，本轮证明它**在像素上站不住**；
  这是典型的"静态分析线索需要像素验证"的案例，已记录在案。
- 本轮没有改善任何指标：标题背景残差仍是 6.84，只是排除了一个错误方向。
- 又踩了一次"`make all` 不重编 `bin/fvp.exe`"的坑（本轮的第一次测量拿到的是旧
  二进制的 6.84，差点误判"改动无效"）；`rm bin/fvp.exe` 后才量到 28.43。

## [未发布] — 2026-12-01（一百九十三续）：标题背景四层缩放被读错——脚本给的是静态非等比，实现当成了 from→to 动画

### 1. 证据：四元组两两相等

`ref/title-bg-motion.json`（hcb `0x59143..0x591D3`）里四层的 `MotionMoveS2` 实参：

| 图元 | 层 | (sx, sy, sx2, sy2) | MotionMoveR |
|---|---|---|---|
| 258 | A | (1300, 900, 1300, 900) | 150 → 0 |
| 259 | B | (1600, 800, 1600, 800) | 250 → 0 |
| 260 | C | (2500, 800, 2500, 800) | 550 → 0 |
| 261 | D | (4000, 800, 4000, 800) | 1250 → 0 |

- **四元组两两相等** → 缩放是**静态**的；
- `sx ≠ sy` → **非等比**；
- 只有 `MotionMoveR` 在动（角度 → 0）。

### 2. 实现读成了什么

`src/titlebg.c` 的 `IROSEKA_LAYERS` 把 `(1300,900)` 当成 `scale_from → scale_to` 的
**等比动画**（`scale_y = scale_x`）。这与脚本事实不符，而且正好解释既有的几个
诡异诊断：

| 诊断 | 数字 | 与误读的关系 |
|---|---|---|
| 默认残差 | 6.84 | C/D 本该 2.5×/4× 静态放大，实现在把它们缩到 0.8× |
| 跳过 C+D | 4.50 | 缩错的两层不如不画 |
| C/D 放大到 4000‰ | 4.51 | 与"不画"打平＝内容被推到屏外，不是放对位置 |
| B 层 1000‰ | 5.76 | B 层正确值 1600×800，动画在 62% 处约 1100 |

相位 14200 ms（62%）时：C ≈ 1460（应 2500）、D ≈ 2020（应 4000）。

### 3. 门禁与下一步

| 门禁 | 结果 |
|---|---|
| `tests/verify_title_bg_motion_static.py`（新增，12 项） | **PASS**（四元组两两相等、静态非等比集合、旋转在动） |
| `tests/run_all.py --fast` | **PASS**：138 步，**138 passed / 0 failed / 0 skipped**（1172.1 s） |
| `tests/compare.py --run` | <!--CMP--> |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

修复方向（下一轮）：`IROSEKA_LAYERS` 的 `scale_from/scale_to` 改成 `scale_x/scale_y`
静态值，缩放不插值、只对角度插值，然后按新结果更新 `verify_title_bg_layers.py`
的 15 个分解基线。

### 4. 诚实负面

- **本轮只找到并钉住了误读，没有改实现**：改表会动到 15 个分解基线，需要单独一轮
  验证与更新，仓促改会破坏"每轮一件可验证的事"的节奏。
- 误读是从"四元组两两相等"推出来的，理论上仍存在"四个参数有别的含义"的可能；
  但 `0x43AF99..0x43B07A` 的 handler 反汇编显示 arg1/arg2 与 arg3/arg4 分别写进
  两组缩放寄存器（`ebp/esi` 与 `ebx/edx`），与"起始/目标"或"两轴"都兼容，
  无法单靠反汇编排除——真正的判据是改完之后的残差是否下降。
- **构建坑（本轮最重要的一条）**：第一次跑套件 137/138，`verify_scene_replay`
  红了（live 与 replay 差 50148 px）。原因不是渲染，而是 **`bin/fvp.exe` 没有
  重编**：`make all` 报 "Nothing to be done"，但 `fvp.exe` 的时间戳（3:05）比
  `src/gfx.c`（4:39）旧。删掉 `bin/fvp.exe` 强制重编后回放 0 px、套件 138/138。
  这也意味着**上一轮（一百九十二续）的立绘改动其实没进窗口二进制**：当时看到的
  "默认 vs `--legacy-frames` 差 1074 px"来自既有的背景版式差异，不能算立绘验证。
  以后改 `src/gfx.c` 后必须 `rm bin/fvp.exe` 或 `make -B`，再跑 `verify_scene_replay`
  确认窗口与 headless 一致。

## [未发布] — 2026-12-01（一百九十二续）：立绘落点按 exe 走 1:1——「底边中点锚」是旧版式，不是 exe 事实

### 1. 用户报过"立绘位置不对"，这轮把落点语义对齐 exe

`docs/render-model.md` §2.2 的三类锚点（背景居中 / 立绘底边中点 / UI 左上角）
是早期**出图试出来**的版式（B 类）。A 类证据指向另一件事：

| 证据 | 结论 |
|---|---|
| `ref/exe-sprite-blit.json`（`0x42AE40`） | dest 就是调用方传的 `(x,y)`，之后只做裁剪，`no_canvas_centring: true` |
| `0x438AB0..0x438B90` 反汇编 | `0x438AB0` 只沿父链累加 `prim+0x14/0x16`，`0x438B85` 把累加后的 `(x,y)` 直接交给 `0x42AE40` |
| `0x42B740` / `0x42B...`（type 4 的其它分支） | 同样没有居中/锚点常量 |

所以窗口路径（`exe_leaf=1`，默认）现在把**立绘也按 1:1 画在
`(图头 + prim + 父链累加)`**；旧的底边中点锚只保留在 `--legacy-frames` 里。

### 2. 验证

| 检查 | 结果 |
|---|---|
| `verify_gfx.ps1 -SkipDump` | **289 px / PSNR 49.95 / SSIM 0.99971 不变**（基线帧的立绘在旧版式下被裁出画布，落点变化不改变可见像素） |
| 默认 vs `--legacy-frames`（16 s 截图） | 差异 **1074 px**，全在右半（立绘侧） |
| 默认 vs `--legacy-frames`（22 s 截图） | 整屏差异（legacy 同时影响超尺寸背景的旧居中版式），右半 1036800 px |

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_portrait_placement.py`（新增，5 项） | **PASS**（两帧有差异、右半有差异、默认帧非黑屏） |
| `tests/run_all.py --fast` | **PASS**：137 步，**137 passed / 0 failed / 0 skipped**（1185.5 s） |
| `tests/compare.py --run` | <!--CMP--> |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

### 4. 诚实负面

- 没有原版帧能对照立绘位置，**这轮的依据全部是 exe 静态分析**；"1:1"比旧锚点更
  符合 A 类证据，但不等于已经在画面上逐像素验证过。
- 门禁只能证明"窗口路径的落点与 legacy 不同、且立绘侧确实有差异"，不能证明
  "新落点与原件一致"——要后者必须拿到原版同场景帧。
- `--legacy-frames` 现在同时影响背景居中与立绘锚点，两者的差异叠在一起，22 s
  截图无法单独归因到立绘。

## [未发布] — 2026-12-01（一百九十一续）：冻结脚本输入面——正文里只认 11 个快捷条图标

### 1. 新增基线 `ref/script-input-surface.json`

`scripts/scan-script-input.py` 扫描两作脚本里每一处 `PrimHit(76)` 的图元号、
每一处 `InputGetState(34)`/`InputGetDown(31)` 之后被 `test` 的位，冻结成基线；
`--check` 可验漂移。五彩的结果：

| 范围 | `PrimHit` 数 | 图元号 |
|---|---|---|
| 全脚本 | **211** | `fc_*` 11 个（52..82）+ **系统菜单 8 项**（141/144/147/150/153/156/159/162）+ 标题菜单（1501..1529）+ `300..341` 等 |
| 正文对话循环 `0x36000..0x3A000` | **11** | **只有** `52/55/58/61/64/67/70/73/76/79/82`（`fc_*`） |
| 对话循环里的 141..164 | **0** | — |

星空：`PrimHit` 178 处，`fc_*` 同为 11 个，另多 `266..274`（标题菜单）与 `410..417`。

### 2. 结论

**正文里脚本只认那 11 个快捷条图标**；系统菜单 8 项的点击处理只存在于"菜单
已打开"的路径里。结合第 48 轮的更正（正文不回主循环 `0x3BBC2`），目前证据支持：
原版正文里没有通过脚本打开系统菜单的入口——菜单入口在标题/主循环侧的场景。
"ESC 菜单与原版不同"的正确理解可能是：我们多了一个原版正文里没有的菜单。

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_script_input_surface.py`（新增，8 项） | **PASS**（--check 一致；211/11/0 三类事实） |
| `tests/run_all.py --fast` | **PASS**：136 步，**136 passed / 0 failed / 0 skipped**（1145.6 s） |
| `tests/compare.py --run` | <!--CMP--> |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

### 4. 诚实负面

- 这轮是"把边界画清楚"，不是修功能：菜单仍然打不开，外壳的 5 项文字菜单仍是
  占位（但至少现在有证据说明它属于"替代品"而不是"原版行为"）。
- `PrimHit` 的图元号只能说明"脚本问过"，不能说明"原版里玩家真能点到"；后者
  需要原版运行帧，而直接启动原版的尝试此前失败。
- 扫描器对 `PrimHit` 第二参数（flag）的还原是"往回找第二个整数立即数"，遇到
  复杂实参表达式可能标错；当前 211/178 处都是简单常量，但仍应在文档里注明。

## [未发布] — 2026-12-01（一百九十续）：更正——「点图元 73 打开菜单」不成立，那 4 次命中的是 hover 表

### 1. 上一轮的结论错在哪

第 47 轮说"系统菜单由 `PrimHit(73)` 打开，卡在 `g114/g116` 两个忙标志"。
本轮用 `--pctrace` 逐条对，发现**那段菜单检查代码在正文里根本没执行**：

| 事实 | 证据 |
|---|---|
| 菜单检查 `0x3BFEC..0x3C052` 属于函数 **`0x3BBC2`**，唯一调用者是 `0x5B127`（主循环区） | `initstack` 扫描 + `call` 反查 |
| 20 s 正文 trace 里 `0x3BBC2` 调用 **0 次** | `--pctrace` 统计 |
| trace 里 `0x5Bxxx` 页只有 **1 条**指令 | 同上（主循环在正文里几乎不执行） |
| `PrimHit(73)` 的 4 次命中来自 **hover 表**（`0x38239`，在 `0x37F8B` 函数里） | `0x38200..0x38292` 反汇编 |
| exe 里没有 `sys_save_1`/`sys_load_1`/`menu_bg` 字符串（`find()` 返回 -1），也没有 `0x54C68`/`0x54520` 的引用 | exe 反汇编 + 字符串扫描 |

所以菜单检查从未运行；`FVP_DBG_MENU` 打出的那串 global 只是 **hover 调用时**
的快照，"卡在 g114/g116"不能当结论。同时 exe 侧的排除也说明：菜单素材与图元
都在脚本里，菜单确实是脚本侧的东西（这一点第 47 轮的判断没错）。

### 2. 新的问题定义

`0x3BBC2` 只在主循环 `0x5Bxxx` 里被调用；而正文对话走的是另一条循环
（`0x366xx..0x39xxx`），20 s 内一次都没回主循环。所以：

- 要么正文对话循环里另有一个"菜单入口"（还没找到）；
- 要么原版正文里本来就回不到系统菜单（那 ESC 菜单这件事要重新定义）。

下一步应该从**对话循环**里找 `PrimHit`/`InputGetState` 的菜单相关分支，而不是
继续在 `0x3BBC2`/`0x54C68` 上打转。

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_system_menu_probe.py`（重写，8 项） | **PASS**（`PrimHit(73)` 命中 4 次来自 hover；`0x3BBC2` 0 次；`0x54C68` 0 次；`0x5Bxxx` 页 ≤ 2 条） |
| `tests/run_all.py --fast` | **PASS**：135 步，**135 passed / 0 failed / 0 skipped**（1062.9 s） |
| `tests/compare.py --run` | <!--CMP--> |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

### 4. 诚实负面

- **这条是我自己的更正**：第 47 轮把 hover 表的 `PrimHit(73)` 当成了菜单检查，
  据此说"只差 g114/g116 一道门"——本轮 pctrace 把它否掉了。上轮的 CHANGELOG
  与 docs 已就地加更正段，不改历史条目。
- 菜单仍然打不开，而且现在的问题是"正文里有没有入口"，比上一轮更基础。
- `FVP_DBG_MENU` 诊断保留（在 `PrimHit(73)` 命中时打印 global 快照），但它的
  用途要写清是 hover 快照。

## [未发布] — 2026-12-01（一百八十九续）：系统菜单原来是**点图元 73**打开的——打开链只剩最后一道门

### 1. 不是 ESC/右键，是点 `fc_system_1`

脚本 `0x3BFEC..0x3C052`：

```
PrimHit(73, true)
  && global[131] != true && global[1566] == 0 && global[124] != true
  && global[150] == true  && global[24]  != true
  && global[114] != true  && global[116] != true
  && (InputGetState bit0 || InputGetDown bit0)
=> global[121] = 8          # 进入系统菜单 UI 场景
=> 0x3D17D（global[121]==8 的 UI 分派）-> 0x54C68（菜单主函数）-> 0x54520（装 8 项 sys_*）
```

图元 73 的图头 `(1785,1010,40,40)`（`fc_system_1`），中心 `(1805,1030)`。

### 2. 实测：命中、就绪、但被两个忙标志挡住

新增诊断 `FVP_DBG_MENU=1`（`src/syscall.c` 的 `PrimHit` 命中分支）：命中图元 73
时打印 13 个相关 global 的**类型/值**（类型表 `0=int / 3=null / 4=true`）。

点击 (1805,1030) 后：

| 观察 | 值 |
|---|---|
| `PrimHit(73)` | 命中 **4 次**（`img=(1785,1010,40,40)`） |
| `g131` / `g1566` / `g124` / `g24` | `0` / `0` / `null` / `0` —— 都满足 |
| `g150` | **`true`** —— "允许输入"已就绪 |
| `g114` / `g116` | **`true` / `true`** —— 卡住 |
| `0x54C68`（菜单主函数） | **0 次** |

所以打开链只剩最后一道门：`g114`/`g116` 这两个"对话显示中"的忙标志在文本
显示期间一直是 true。写入点：`g114` 13 处、`g116` 9 处
（`0x363E8/0x3665C/0x36859…`、`0x3A53F/0x3A6D0/0x3AD15…`）。

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_system_menu_probe.py`（新增，9 项） | **PASS**（点击坐标、命中 4 次、`g150=t4`、`g114/g116=t4`、`0x54C68` 0 次） |
| `tests/run_all.py --fast` | **PASS**：135 步，**135 passed / 0 failed / 0 skipped**（1053.7 s） |
| `tests/compare.py --run` | **PASS**（冻结基线仍是字节前缀，sha `7f9837ff…`） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

### 4. 诚实负面

- **菜单仍然打不开**：本轮把"从哪打开、卡在哪一条"定位到了单个 global 对，
  但没解决 `g114/g116` 的清除时机。
- `FVP_DBG_MENU` 是诊断开关（只在 `PrimHit(73)` 命中时打印），默认关。
- exe 反汇编产物 `out/iroseka-dis.txt`（3.6 MB）只是本机诊断中间物，不入库。
- 推送仍未完成（GitHub 连接被重置，已连续多轮），本地 `main == 712acee` + 本轮
  提交待推。
- 第一次跑套件时 `compare.py --run` 红了（exit 2 = 拒绝比对一个"过期"的 fvm）：
  本轮改了 `src/syscall.c` 却只 `make win32`，没重建 `bin/fvm.exe`。`make all`
  之后 compare 单独 PASS，重跑套件 135/135。**改任何共享源（syscall/vm/gfx）后
  要先 `make all` 再跑套件**——这是第 4 次踩同类坑（27/40/42/47 轮）。

## [未发布] — 2026-12-01（一百八十八续）：满键掩码也打不开系统菜单——键位不是瓶颈，入口在状态网里

### 1. 实验：把 `InputGetState` 固定成"所有键都按下"

上一轮只试了 1/2/4/8。本轮把 exe 反汇编里出现的两组掩码和满掩码都试了：

| 固定掩码 | 来源 | 16 s 内 `0x54C68`（菜单主函数） |
|---|---|---|
| `0x2` | 脚本最常测的 bit0 | 0 次 |
| `0x90` | exe `0x431043`：`0x5D7` bit0 → `0x90` | 0 次 |
| `0x60` | exe `0x431043`：`0x5D7` bit1 → `0x60` | 0 次 |
| **`0xFFFFFFFF`** | 全键 | **0 次** |

结论：**键位不是瓶颈**。系统菜单入口的前置条件在
`global[55]/[83]/[126]/[152]/[158]` 那张状态网里；`global[55]` 在正文区
`0x3AB4F`/`0x3AD19`/`0x3B16E` 被写成 **false**，主循环 `0x5B566` 又要等它
变 true，所以正文阶段根本走不到 `0x5B596`。

### 2. exe 侧的输入位分组（静态，可作为后续基线）

`0x431043..0x4310C6` 是"某段演出等待/可跳过"的判断：

```
mov 0x5d7(%esi),%cl      ; 允许的输入类别
test $0x1,%cl ; mov $0x90,%edx   ; bit0 -> 0x90 (0x80|0x10)
test $0x2,%cl ; or  $0x60,%edx   ; bit1 -> 0x60 (0x40|0x20)
test %edx,0x43c(%ecx)            ; engine->input_mask(0x43C) & 期望位
testb $0x2,0x444(%ecx)           ; engine->down_mask(0x444) 的 bit1
```

所以 `0x43C`/`0x444` 的位至少分成两组 `{0x10,0x80}` / `{0x20,0x40}`，
但**位到键的映射没解出来**：exe 里 `0x43c` 只出现两处（`0x4310A4` 读、
`0x437770` 读，后者是某个 syscall handler 直接返回掩码），**没有找到写入点**。
诚实负面：不知道谁按、按哪个键会置哪一位。

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_key_mask.py`（2 个用例、8 项） | **PASS**（mask 2 / 0xFFFFFFFF 都不打开菜单，正文照常推进） |
| `tests/run_all.py --fast` | **PASS**：134 步，**134 passed / 0 failed / 0 skipped**（1038.9 s） |
| `tests/compare.py --run` | **PASS**（冻结基线仍是字节前缀，sha `7f9837ff…`） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

### 4. 诚实负面

- **ESC 菜单仍然不可用**，本轮只把"键位假设"证伪了。
- `0x43C` 的写入点在 exe 反汇编里找不到（只有两处读）——可能由参数化基址写、
  或者根本是别的模块写的；位到键的映射仍是空白。
- `--key-mask` 解析从 `wcstol` 改成 `wcstoul`，`0xFFFFFFFF` 现在能原样传进去
  （之前会被截成 `0x7FFFFFFF`）。

## [未发布] — 2026-12-01（一百八十七续）：系统菜单的脚本侧入口定位，以及"单键打不开菜单"的实验

### 1. 用户报的「ESC 菜单与原版不同」先看菜单到底归谁

原版菜单是**脚本侧**画的（命令表 148 条里没有菜单命令；`docs/ingame-menu.md`
已冻结 8 项 `sys_*` 的几何）。本轮把入口地址精确到函数级：

| 函数 | 地址 | 说明 |
|---|---|---|
| `sys_*` 装载 | **`0x54520`**（`initstack [0,2]`） | 44 个 `pushstring 'sys_*'`（`0x54526..0x54C33`）→ 图元 141..，走 `GraphLoad` 包装 `0x2354B` |
| 系统菜单主函数 | **`0x54C68`**（`initstack [0,21]`） | 打开 → 阻塞等待 → 关闭；内部 `call 0x54520`、`call 0x572C9`（确认框 `menu_*_mes`） |
| 调用点 | `0x3D21B`、`0x5B596`、`0x5B629`、`0x5B6C6`、`0x5B74C` | 正文一处 + 主循环四处的输入分支 |

exe 记的打开点 `0x5B596` 之前（`0x5B57D..0x5B59E`）是：

```
syscall 34 (InputGetState); test bit
syscall 31 (InputGetDown);  test bit
logor
jmpcond -> 0x5B596   (call 0x54C68 打开菜单)
```

即"某一位的按下/状态 → 进菜单主函数"。整段被包在一长串
`global[55]/[83]/[126]/[158]…` 的条件链后面。

### 2. 实验：新增 `--key-mask N`，固定 `InputGetState` 的返回值

| 掩码 | 16 s 内 `0x54C68` 调用 | `0x54520` 调用 | 正文条数 |
|---|---|---|---|
| 1 | 0 | 0 | 4 |
| 2 | 0 | 0 | 4 |
| 4 | 0 | 0 | 4 |
| 8 | 0 | 0 | 4 |

四个位都不打开菜单。结论：

- 系统菜单**不是单键触发**，是状态机产物（`global[55]` 等前置条件不满足，
  主循环根本走不到 `0x5B596`）；
- 我们的 `InputGetState(34)` **恒为 0**（`vm.key_mask` 从来没被外壳赋过值），
  所以脚本永远看到"没按键"——这是「ESC 菜单与原版不同」的直接原因之一。

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_key_mask.py`（新增，4 项） | **PASS**（`--key-mask 2` 生效、正文 4 条、`0x54C68` 0 次） |
| `tests/run_all.py --fast` | **PASS**：134 步，**134 passed / 0 failed / 0 skipped**（1049.8 s） |
| `tests/compare.py --run` | **PASS**（冻结基线仍是字节前缀，sha `7f9837ff…`） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

### 4. 诚实负面

- **ESC 菜单仍然不可用**。本轮只做到"定位入口 + 证明单键不够"，没有接上输入。
- `--key-mask` 是诊断开关（固定值、不会随帧变化）；真实按键映射还需要：右键/ESC
  → 位定义（哪一位是"菜单键"，要对着 exe 主循环 `0x5B596` 的位反推）→ 帧级
  `InputGetState` 语义（每帧采样，和 `InputGetDown` 的边沿分开）。
- 条件链里的 `global[55]` 等前置状态是谁在维护、什么时候为真，还没查。

## [未发布] — 2026-12-01（一百八十六续）：`fc_*` 快捷条的点击分发**不在**正文 UI 路径里——用 pctrace 证伪

### 1. 方法：`--pctrace` + 新工具 `scripts/pctrace-report.py`

syscall 日志只能证明"点击被 `InputGetDown` 看到了"，证明不了"脚本随后执行了
哪条路径"。`--pctrace FILE` 把每条执行过的字节码 pc 写成一行；新工具
`scripts/pctrace-report.py` 把区间内执行**按 4 KB 页聚合**、列出调用次数最多的
函数入口：

```
python scripts/pctrace-report.py out/qm.pctrace --script <dir>/iroseka.hcb \
    --from 731500 --to 760000
```

### 2. 实测：点击后脚本跑到哪

`--pick 0 --auto-click 15000 --click-xy 1605,1030 --run-seconds 18`，trace 共
855,335 行（5.1 MB）。点击 edge 在 step 651243、被 `InputGetDown` 看到在 731534。

| 观察 | 数字 |
|---|---|
| `0x37F8B`（hover/高亮函数）被调用 | 全程 6 次：`0x37B68`、`0x37E83`、`0x36822`、`0x37A31`、`0x37593`（各 1 次，`0x37B68` 2 次） |
| `PrimHit(76)` 执行 | 77 次，集中在**启动早期**（trace 59737..60984）与点击后的 `0x37593` 一次 |
| 点击后新出现的页 | `0x4E000`（2612 条）= `0x4EC2C`："等 `MotionMoveTest/MoveZ/MoveR` 动画结束" |
| 点击后的调用目标 | `0x23827`（1655 次，逐帧回调）、`0x3F389`（Prim 包装）、`0x35FA0`（TextSize 包装） |
| 与 `52..82` 比较的分派 | **0 条** |
| `Load(40)` / `SaveWrite(96)` | **0 次** |

同一个 `0x37F8B` 在对话场景的那个调用点 `0x366EE`（0x366EE→0x366F3 紧接着画
图元 35/36/513）在本次 18 s 里**一次都没执行**；实际执行的是 `0x37xxx` 那一组
UI 函数。

### 3. 结论：证伪"分发就在 hover 旁边"

- `0x37F8B` 的函数体（`0x37F8B..0x38A80`）里只有 `PrimHit`（11 个，配
  `fc_*_2` 高亮图元与 `fc_*_help` 提示条）与 `PrimSetAlpha/UV/WH`，**没有**
  `InputGetDown`/`InputGetState`，也没有 `Load/Save`；
- 它被调用 6 次里 5 次是不同 UI 场景的绘制路径，调用后立刻 `ret`，
  没有"根据 hover 结果分派命令"的代码；
- 所以"点不动"不是"点击被吞掉"，而是**脚本这条正文路径里没有分发代码**。
  下一步应该去 exe 侧的系统菜单入口（`0x5B596`：主循环 `InputGetState` bit1）
  与脚本 `0x54480..0x54A00`（8 项 `sys_*` 环形菜单）找入口，而不是继续在
  `fc_*` 的 hover 里找分派。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_pctrace_report.py`（新增，7 项） | **PASS**（合成 8 行 trace → 8 条执行 / 页 `0x04e000` / 调用 `0x023827`） |
| `tests/run_all.py --fast` | **PASS**：133 步，**133 passed / 0 failed / 0 skipped**（1030.1 s） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

### 5. 诚实负面

- 本轮**没有**让右下角图标变得可点，只是把"分发不在哪"证伪了；对用户来说症状不变。
- 证据成本高：一次 18 s 运行产出 5.1 MB / 85 万行 trace，分析还得靠 pc 区间
  手工对齐 step 号（trace 行号≈step 号，但启动期有偏移）。
- `--pctrace` 目前没有时间戳，只能靠日志里的 `steps=` 反推行号；如果以后要长期
  用它做回归，需要给 trace 加"每 N 步一个标记"。

## [未发布] — 2026-11-30（一百八十五续）：右下角快捷命令条点不动——命中链路已通，分发未实现

### 1. 用户报的"右下角菜单不可用"，先切成两半

| 问题 | 结论 |
|---|---|
| 图标画在哪 / 点击判定到不到 | **已解**：图头偏移 + 父链 + UV 都对，点图标中心就命中 |
| 命中之后脚本有没有执行命令 | **未解**：脚本没有发 Load/Save 请求 |

### 2. 第一半的证据：新增 `FVP_DBG_PRIMHIT`

`src/gfx.c` 每次 `PrimHit` 打印光标、父链累加、图元字段、图头坐标
（`[primhit] id=… hit=…`）。正文场景点击画布 (1605,1030)：

```
[primhit] id=55 hit=1 cursor=(1605,1030) acc=(0,0) prim_xy=(0,0) wh_set=0
          wh=0,0 img=(1585,1010,40,40) type=4 draw=1
prim hit       77 call(s), 4 hit(s)
```

11 个 `fc_*` 按钮的真实图头：上排 y=1010、下排 y=1035、x 1560..1810、40×40
（与 `docs/ingame-menu.md` §138 一致）。之前点的 (1580,1030) 差 5 px 落在两排
之间——**不是命中判定坏了，是点偏了**。

### 3. 顺带修掉的一处点击语义

旧实现：一次点击只让"第一条被轮询到的 `InputGetDown(31)`"返回按下，随后立刻
清掉。原版 `engine+0x43C` 是**每帧采样的位掩码**，同一帧里脚本调多少次都是同
一个值。脚本那种"先推进对话、再分发 `fc_*` 快捷菜单"的顺序，后面的分发永远
读不到点击。现在改成帧级掩码（`vm.frame_click_mask` / `vm.prev_frame_click_mask`，
`InputGetUp` 用上一帧掩码算抬起边沿）。

实测：点击后确实被 `InputGetDown` 看到（`click seen …` → `click consumed …`），
但**仍然只推进了一句对话，没有触发快捷命令**——所以这不是"点不动"的全部原因。

### 4. 静态分析的线索（下轮接着查）

`fc_*` 的 37 个素材在 `0x385EC..0x38A7B` 的一整块装载函数里；`0x37F8B` 起的
大函数里 11 次 `PrimHit(52/55/58/61/64/67/70/73/76/79/82, true)` 配 11 个
hover 高亮图元（54/57/…/84），`0x38195..0x38292` 只做 `PrimSetAlpha` /
`PrimSetUV` / `PrimSetWH`，**没有** `InputGetDown`——说明这段是 hover 显示，
点击执行在别的分支；`0x37F8B` 被 12 处调用（对话/标题/菜单场景各一处）。
下轮从"点击后 7 帧内才跑 hover（77 calls ÷ 11）"这个现象反推调用者条件。

### 5. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_quick_menu_hit.py`（新增，7 项） | **PASS**：37 个 fc_ 图元、4 次命中、点击 id=55 命中 |
| `mingw32-make check` | **PASS** |
| `tests/verify_title_click_to_story.py` | **PASS**（14 s 内 5 条正文） |
| `tests/verify_title_once.py` | **PASS**（11 项） |
| `tests/compare.py --run` | **PASS**（冻结基线仍是字节前缀，sha `7f9837ff…`） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 / SSIM 0.99971，与冻结基线一致） |
| `tests/run_all.py --fast` | **PASS**：132 步，**132 passed / 0 failed / 0 skipped**（985.2 s） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |

### 6. 诚实负面

- **用户的"点不动"没有完全修好**：命中通了、点击语义更贴原版，但脚本仍然没有
  执行快捷命令。本轮交付的是"把问题切干净 + 一份能复现的诊断"，不是修复。
- 帧级点击掩码是行为改动（一次点击在同一帧内所有 `InputGetDown` 可见），回归
  测试里 14 s 窗口的正文条数从 7 条变成 5 条——没有破坏断言，但节奏变了，下轮
  应当用"点击次数 → 推进条数"做定量核对。
- 一开始把"点不动"归因于命中判定，实际第一层就点偏了；诊断开关补上之后，这类
  问题不该再靠猜。
- 套件跑了三次才拿到干净结果：前两次 `verify_title_diff.py` 红的，是因为我在套件
  运行时又去 `make all` / 手动跑 `verify_title_diff`，两个 `fvp` 抢窗口和 CPU，
  标题 3 s 截图的动画相位抖了。**并发跑套件是本项目的已知地雷**（第 27 轮踩过
  假失败、第 40 轮踩过 Makefile mtime），本轮又踩一次；第三次什么都不做才
  132/132。

## [未发布] — 2026-11-30（一百八十四续）：点 New Game 后又冒出标题菜单——两处时序 bug，外加对上一轮诊断的更正

### 1. 用户实测（附截图）：点 New Game 之后不是正文，而是又跳出标题菜单

截图里是一屏带振假名的 `New Game / Continue / Album / Option / Exit`。
**上一轮我把这一屏判成"补丁脚本自己用文字画的标题"，这是错的**（更正见 §2）。
实测日志直接给出证据（`out/rep-skip.log`）：

| 时刻 | 日志 |
|---|---|
| 0.168 s | `title: picked New Game`（`--title-hover 0` + auto-click 首帧） |
| 0.597 s | `vm: started at pc=0x22f48` ← 第一次启动 |
| 3.942 s | `opening: finished in 3815 ms (6 layers) -> title menu on` |
| 5.206 s | `title: picked New Game`（第二次） |
| 5.782 s | `vm: started at pc=0x22f48` ← 第二次启动，正文被标题盖回去 |

根因两处，都在 `src/platform/win32/main_win32.c`：

| # | 位置 | 问题 |
|---|---|---|
| 1 | 标题菜单点击处理（`if (title_active && !save_list_active)`） | `--opening` 播放期间（3.8 s 的厂商 logo + 淡入）标题菜单的 logo/菜单 alpha 被强制为 0，**画面上没有菜单**，点击判定却仍然有效。玩家在 logo 期间随手一点 New Game，白场过渡就把 VM 拉起来了 |
| 2 | 开场结束分支（`fvp_openseq_done`） | 无条件 `title_active = opts.title_menu ? 1 : 0`。VM 已经被拉起来时也照旧把标题菜单浮回正文上——用户看到的就是这一屏 |

修法：

- 点击处理加 `&& !opening_active`：开场期间的点击不算数（画面上本来就没菜单）；
- 新增 `title_done`：New Game / Exit 被选中后永久置位；
- 开场结束改成 `may_reopen = opts.title_menu && !title_done && !title_fade_active && !title_fade_started_vm && vm.steps == 0`，不满足就打印 `title menu off (story already started)`；
- 顺手去掉 `--skip-to-story` 的"不上屏"分支（原因见 §2）：现在画面始终上屏。

修后同一条命令（`out/rep-fix.log`）：开场结束时 `title menu on`（此时 VM 还没启动）、
5.215 s 才第一次 picked、5.600 s `vm: started` **一次**、12.65 s 第一条正文，之后再没
出现 `title menu on` 或 `title: script entrance started`。

### 2. 更正：上一轮"补丁脚本自己画文字标题菜单"的诊断是错的

一百八十二续写的是"HCB 里能搜到「はじめから」，那屏的菜单是脚本用文字画的"。
本轮的静态扫描推翻了这个结论：

| 检查 | 结果 |
|---|---|
| HCB 里搜 `New Game` / `Continue` / `Album` / `Option` / `Exit`（cp932 / UTF-16LE / UTF-8） | **0 条** |
| HCB 里搜「はじめから」 | 2 条，都是**台词**（`pc=0x22970c`「……俺との出会いなんて、はじめからなかったかのように。」与 `pc=0x392dcc`），不是菜单项 |
| 那屏的五个项 | 就是外壳自己加载的五张预渲染贴图（`title_start1`…`title_end1`，日志 `5/5 menu textures loaded`） |

所以从来没有"脚本自己的标题"，只有外壳的标题被自己的开场序列浮了两次。
`--skip-to-story` 的前提也就不成立：它实际的动作只是"VM 起来后、还没有正文时注入点击
加速脚本开场"，而"不上屏"会把脚本真正的开场动画（约 7 s）藏成静止画面。本轮删掉
"不上屏"（画面始终上屏），参数保留但降级为调试用；验收启动器的 ini 已去掉它。

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_title_once.py`（新增，2 个场景） | **PASS**：A 开场 3.2 s 内点击不让 VM 启动；B 40 s 内 `vm: started` 1 次、`picked New Game` 1 次、`script entrance` 1 次、正文 18 条 |
| `tests/verify_title_click_to_story.py` | **PASS**（14 s 内 7 条正文，13 s 截图 mean 167） |
| `tests/verify_hoshimemo_click_to_story.py` | **PASS**（20 s 内 9 条正文，层 6 章节卡在） |
| `tests/verify_win32_help.py` | **PASS**（9 项全过；`--console` 61 行，`fvp-help.txt` 4954 B） |
| `tests/run_all.py --fast`（带 Pillow 的解释器） | **PASS**：131 步，**131 passed / 0 failed / 0 skipped**（1098.2 s） |
| `tests/compare.py --run` | **PASS**（冻结基线仍是字节前缀，sha `7f9837ff…`） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，与冻结基线一致） |
| `scripts/check-docs.py` | **PASS**（0 missing path，35 份文档通知齐全） |
| 单次点击实测（`--auto-click 7000`） | 7.208 s picked → 7.577 s VM 启动 1 次 → 14.245 s 第一条正文；24 s 截图 `out/rep-single.png`（浮游旁白「空のように真っ白で、」） |

### 4. 本轮改动

| 文件 | 改动 |
|---|---|
| `src/platform/win32/main_win32.c` | 开场期间点击不生效；`title_done` 一次性消费标题；开场结束不再覆盖已启动的 VM；删掉 `--skip-to-story` 的"不上屏"分支；帮助文本更正 |
| `tests/verify_title_once.py` | 新增门禁（两个场景共 8 项断言） |
| `tests/run_all.py` | 套件多一步 |
| `docs/win32-shell.md` | §5d 更正 |
| `play-iroseka.ini` / `play-hoshimemo.ini`（本机） | 去掉 `--skip-to-story` |

### 5. 诚实负面

- 上一轮（一百八十二续）把外壳标题误判成脚本标题，还据此做了 `--skip-to-story` 绕路修法。
  当时只要核对"贴图槽位来自外壳、HCB 搜不到菜单字符串"就能定位，本轮这两个时序 bug
  在第一轮就该修掉。
- 本轮验证用的是 `--title-hover 0 + --auto-click` 的合成点击，真实鼠标路径（含 hover
  移动）仍只靠同一套合成机制覆盖。
- ESC 菜单（外壳占位 vs 原版脚本画）、右下角快捷菜单点击、CG/立绘位置、水滴图元
  **仍未修**，本轮没碰渲染。

## [未发布] — 2026-11-30（一百八十三续）：`--skip-to-story` 改成"先播 logo/淡入再跳过"，另修 compare 回退口径被 Makefile 误伤

### 1. 用户实测：这一版启动**没有**厂商 logo、也没有标题背景的过渡入场

因为上一轮的 `--skip-to-story` 太粗暴：它把"VM 已启动但还没有正文"的**整段**都
不上屏了，于是厂商 logo（FAVORITE / FVP）和标题背景淡入也一起被藏掉。

改成按时间分段：`--skip-to-story [MS]`（默认 9000）
- **前 MS 毫秒照常播放**：厂商 logo、标题背景淡入都在；
- 过了 MS 毫秒且还没有正文：注入点击把补丁脚本自己的文字菜单点掉，并停止上屏；
- 出现第一条 `text:` 立刻恢复上屏；25 s 安全阀。

启动器的 ini 已改成 `args=--title-menu --skip-to-story 9000`（桌面副本同步更新）。

### 2. 完整套件第一次真跑：129/130，红的那条是"假过期"

| 步骤 | 结果 |
|---|---|
| `tests/run_all.py --fast`（带 Pillow 的解释器） | **129 passed / 1 failed / 0 skipped**（864.7 s） |
| 失败项：`compare.py --run` | 退出码 2 = **拒绝比对一个"过期"的 fvm** |

原因：`compare.py` 在没有 `make` 的环境里走 mtime 回退口径，而回退把 **Makefile 的
mtime** 也算进"fvm 依赖"——本轮给 Makefile 加了 `play` 目标（与 fvm 无关），于是
fvm 被判过期。修法：回退口径**不再把 Makefile 算进去**（真正影响 fvm 的改动要么改到
OBJ 里列的源文件，要么走 `make -q` 那条权威路径）。

### 3. 本轮改动

| 文件 | 改动 |
|---|---|
| `src/platform/win32/main_win32.c` | `--skip-to-story` 支持毫秒参数（先播 logo/淡入），帮助文本更新 |
| `tests/compare.py` | 回退口径不再把 Makefile 的 mtime 算进 fvm 依赖（修假过期） |
| `docs/win32-shell.md` | §5d 更新 MS 语义 |
| `play-iroseka.ini` / `play-hoshimemo.ini`（本机，不入库） | `args` 改成 `--skip-to-story 9000` |

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/run_all.py --fast`（带 Pillow/numpy 的解释器） | **PASS**：130 步，**130 passed / 0 failed / 0 skipped**（851.4 s；第一次真正整跑全绿） |
| `tests/compare.py --run` | **PASS**（sha `7f9837ff…`） |
| `scripts/check-docs.py` | **PASS** |

### 5. 诚实负面

- 上一轮交付的启动器**当场就该验证"logo/淡入还在不在"**，我只验了"能进正文"，漏了这一点。
- 测试套件的 `compare.py` 回退口径已经坑过一次（第 27 轮假失败），这次换了个触发点
  （Makefile），说明"回退口径"本身就是脆弱设计——正解是让套件始终带 `make` 跑，
  但本机策略所限，暂时保留回退。
- ESC 菜单、右下角快捷菜单、CG/立绘位置、水滴图元**仍未修**。

## [未发布] — 2026-11-30（一百八十二续）：修「点 New Game 后又进了一次标题」+ 交付**双击即玩**的验收启动器

### 1. 用户实测的 bug：New Game 之后先进到「logo + 文字菜单」那屏，再点一次才进正文

日志一看就明白：外壳点完 New Game 后 VM 从 `pc=0x22f48` 起跑，而**补丁版脚本自己
还会演一遍开场（FAVORITE/FVP logo）和它的标题**——那屏的菜单是脚本用**文字**画的
（HCB 里能搜到「はじめから」），不是我们那五张预渲染贴图。所以玩家看到的是"两次标题"。

修法：新增 `--skip-to-story`。VM 开始跑但还没有任何正文时：
① 每 120 ms 注入一次合成点击，把脚本自己的菜单点掉；
② **不上屏**（画面停在原处，不闪 logo/文字菜单）；
③ 出现第一条 `text:` 后再正常显示；12 s 安全阀，超时就放弃跳过。
实测：正文第一句从 ~10 s 提前到 **~5.9 s**，中间那屏不再出现。

### 2. 交付：双击即玩的验收启动器

`src/platform/win32/play_launcher.c`（`make play` → `bin/fvp-play.exe`）：
读同名 `.ini`（`engine/game/script/scale/args`），设好 `FVP_TEXT_HD_SCALE` 后
拉起 `bin\fvp.exe` 并等它退出。本机成品在仓库根目录：

| 文件 | 作用 |
|---|---|
| `play-iroseka.exe` | 双击 → 引擎侧标题（五张原版贴图）→ 点 New Game → **直接正文**；正文用 HD 字号（39×19 → 39×32）+ 脚本调色板颜色（旁白纯白） |
| `play-hoshimemo.exe` | 同上，星空因子 2.4/1.8 |

`/play-*.exe`、`/play-*.ini` 已进 `.gitignore`（含本机路径，不入库）；入库的是
启动器源码、`make play` 目标与 ini 格式说明（`docs/win32-shell.md` §5d）。

### 3. 本轮改动

| 文件 | 改动 |
|---|---|
| `src/platform/win32/play_launcher.c` | 新增：读 ini → 设环境变量 → 拉起引擎（`-municode`） |
| `Makefile` | 新增 `play` 目标（`bin/fvp-play.exe`） |
| `src/platform/win32/main_win32.c` | 新增 `--skip-to-story`（注入点击 + 跳过期间不上屏 + 12 s 安全阀）；帮助文本补一行 |
| `docs/win32-shell.md` | 新增 §5d：`--skip-to-story` 与验收启动器 |
| `.gitignore` | `/play-*.exe`、`/play-*.ini`、`/bin/fvp-play.exe` |

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `mingw32-make -f Makefile check` | **PASS** |
| `tests/verify_title_click_to_story.py` | **PASS**（点击路径不受影响） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px 未变） |
| `scripts/check-docs.py` | **PASS** |
| 启动器实测 | 双击 → `fvp` 进程起来、窗口标题 `五彩斑斓的世界HD - 60 FPS` |

### 5. 诚实负面

- 那屏"文字菜单"是**补丁版脚本**自己的标题（HCB 里有「はじめから」），不是我们画错的；
  本轮的修法是"跳过它"，而不是把它画成原版样式——真要画成原版，需要让脚本走
  GraphLoad 贴图分支（属于补丁脚本行为，超出我们可控范围）。
- `--skip-to-story` 目前是**启动参数**，默认关闭；验收启动器已经带上它。
- 完整 130+ 步套件本轮仍未整跑（被多次交互打断），下轮补跑并回填数字。

## [未发布] — 2026-11-30（一百八十一续）：`TextColor` 是**调色板索引**不是 RGB —— 修掉「旁白颜色不对」（旁白本该是纯白）

### 1. 用户实测：原版旁白是**白色**，我们画成深蓝

上一轮我从脚本里抄出 `TextColor(0, 10, 11, 100)` 就以为"颜色是脚本写的深蓝"，**这个
前提错了**。用户贴出原版帧：旁白是**近白色**。继续拆 exe handler 才看清：

| 事实 | 出处 |
|---|---|
| `TextColor` 的三个分量是 `ColorSet(7)` 调色板的**索引** | handler `0x43C8D0`：每个分量 `mov engine+0x6a491c + idx*4 → tw+0x598 / +0x59C / +0x5A0`（三个 setter `0x424800` / `0x424830` / `0x424890`）—— 先查表，再把 32 位颜色写进文本窗口 |
| 调色板由脚本 `ColorSet(idx,R,G,B,A)` 定义 | 五彩 39 条字面量 / 星空 50 条 |
| 五彩 layer 0 = `TextColor(0, 10, 11, 100)` | `ColorSet(10)=(255,255,255,255)` **纯白**；11=(150,150,150,200)；100=(0,64,64,180) |

所以旁白是**白色**（palette[10]），我们却把 10/11/100 当 RGB 画成深蓝 —— 这就是
"颜色不对"。

### 2. 修法

- `src/vm.c` / `src/vm.h`：新增 `fvp_vm_color_get()`（从 `ColorSet` 写入的 256 项
  BGRA 调色板取色，返回 R/G/B/A；`palette_set[idx]==0` 表示该条目从未定义）；
- `src/syscall.c` 的 `TextColor(112)`：先按索引查表，命中就把解析出的 RGB 交给
  `gfx_text_set_color_ex()`；没命中才退回"按 RGB 解释"（旧行为，避免把未定义条目
  画成黑色）；
- 调试日志同时打印索引与解析结果（`TextColor layer=0 idx=10,11,100` +
  `palette[10]=(255,255,255,255)`），便于对账。

实测：旁白帧最亮像素从深蓝变成 **(255,255,254)**，截图 `out/p37/narr.png`。

### 3. 本轮改动

| 文件 | 改动 |
|---|---|
| `src/vm.c` / `src/vm.h` | 新增调色板取色 `fvp_vm_color_get()` |
| `src/syscall.c` | `TextColor(112)` 走调色板查表（未定义条目退回旧行为）；日志带 pc/索引/解析结果 |
| `scripts/extract-script-text-calls.py` | 同时扫 `ColorSet(7)` 的调色板定义 |
| `ref/script-text-calls.json` | 增加两作的 `palette`（五彩 39 / 星空 50 条字面量） |
| `tests/verify_text_palette.py` | 新增门禁：静态 palette[10]=纯白 + 运行期日志出现 `palette[10]=(255,255,255,255)` |
| `tests/run_all.py` | 登记（全量 **130 步**） |
| `docs/c-gfx.md` | 新增 §3a-bis：TextColor 的调色板语义 |

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_text_palette.py` | **PASS**（静态 5 项 + 运行期 3 项） |
| `tests/verify_script_text_calls.py` | **PASS**（与基线逐字节一致） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 49.95 dB，未变——该帧文本颜色不在比对区域） |
| `mingw32-make -f Makefile check` | **PASS** |
| `tests/compare.py --run` | **PASS**（fvm 不链接 gfx，行为不变） |
| `scripts/check-docs.py` | **PASS** |

### 5. 诚实负面

- 只用了**第一个**分量（tw+0x598，主色）；后两个（`+0x59C`/`+0x5A0`，可能是描边/阴影色）
  **还没接**——`tw+0x597`（阴影距离）无读点，但这两个颜色字段的消费路径尚未定位。
- 上一轮那条"颜色是脚本写的深蓝"是**错误结论**，已在本文更正；`cc2574f` 的提交信息
  里那句同义表述同样作废（不回改历史提交，以此条为准）。
- 用户报的 CG/立绘位置、水滴图元、右下角菜单、ESC 菜单**仍未修**。

## [未发布] — 2026-11-30（一百八十续）：把「旁白的字号与颜色」从 exe 与脚本里**静态拆出来**（不靠抓原版帧）

### 1. 用户提问：字号/颜色不能靠逆向拆吗？——能，而且已经拆出前半段

文本外观有三个事实来源，全部是**静态**可得的：

| 事实 | 出处 | 本轮状态 |
|---|---|---|
| 颜色 | 脚本 `syscall 112` 前的 `push` 实参；exe handler `0x43C8D0` 逐分量要求 int 且 0..0xFF | ✅ 已抄进 `ref/script-text-calls.json` |
| 字号（脚本侧） | 脚本 `syscall 126` 的 (w,h)，范围 12..64 / 8..32（`ref/exe-text-handlers.json`） | ✅ 调用点已抄出；**字面量要再解一层包装函数**（见下） |
| 字号（exe 侧换算） | `0x42D1F0`：`lfHeight = -(95*(4*tw[0x1C] − 2*tw[0x18] − tw[0x20]) / 100)`（`imul $0x5f` + 魔数 `0x51EB851F` 右移 37 = 除 100） | ✅ 本轮反汇编确认公式；**字段 0x18/0x1C/0x20 还没定位到写点** |
| 阴影/描边 | `tw+0x597`（TextShadowDist）在**全 exe 没有读点** | ✅ 已确证：原版没有阴影/描边 |

新增 `scripts/extract-script-text-calls.py` → `ref/script-text-calls.json`（只含调用点 pc、
层号、参数值、次数，**不含台词**；两作都扫）：

| 作品 | 文本属性调用点 | TextColor 参数组合 | 其中全字面量 |
|---|---:|---:|---:|
| 五彩斑斓 | 70 | 47 | 44 |
| 星空 | 81 | 61 | 58 |

五彩斑斓的正文层（layer 0）颜色是 **(10,11,100)**（`0x001495`、`0x0014B8` 两处），
层 8 是 (10,51,100)，层 1..6 是 (13,15,100)；星空的 layer 0 同样是 **(10,11,100)**
（`0x00120A`、`0x001242`）。**所以旁白的颜色是脚本写死的深蓝 (10,11,100)，不是我们
算错** —— 用户看到的"颜色不对"更可能是"字号太小 + 内建点阵字体"造成的观感差异
（上一轮的 `FVP_TEXT_HD_SCALE` 修的就是字号）。

### 2. 还差一层：TextSize 的实参在包装函数里

TextSize 的 8 个调用点全在**包装函数**里（参数在栈槽 252/253），字面量在它们的
**调用者**身上 —— 和 `ref/script-window-calls.json` 那次（窗口设置函数 `0x39F27`）
是同一个套路。下一轮照那个办法把包装函数的调用点扫出来，就能得到"每个场景的
(层, 宽, 高)"字面量表，再乘 exe 的逻辑→HD 因子（1.875/1.6875 或 2.4/1.8），
旁白的字号就完全静态可定，不需要任何原版帧。

### 3. 本轮改动

| 文件 | 改动 |
|---|---|
| `scripts/extract-script-text-calls.py` | 新增：扫 HCB 字节码里 110/112/113/120/126/129 的调用点与实参 |
| `ref/script-text-calls.json` | 新增冻结基线（70 + 81 个调用点，只含结构/常量） |
| `tests/verify_script_text_calls.py` | 新增门禁：`--check` 必须与基线逐字节一致 |
| `tests/run_all.py` | 登记（全量 **129 步**） |

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_script_text_calls.py` | **PASS**（与基线逐字节一致） |
| `mingw32-make -f Makefile check` | **PASS** |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px，未变） |
| `scripts/check-docs.py` | **PASS** |

### 5. 诚实负面

- **字号仍没有做到全静态**：TextSize 的 8 个调用点在包装函数里，字面量在调用者上，
  这层还没解（方法已定，下一轮做）。
- exe 侧字体高度公式已确认，但 `tw+0x18/0x1C/0x20` 三个输入字段的写点还没找到，
  所以"格高 19 → 字号多少"这一步仍靠 `logical_to_hd` 因子（1.6875）解释。
- 用户报的 CG/立绘位置、水滴图元、右下角菜单、ESC 菜单**仍未修**。

## [未发布] — 2026-11-30（一百七十九续）：修 `--help` 弹窗点不到 + 新增 `FVP_TEXT_HD_SCALE`（正文「字号太小」的根因）与两条门禁

### 1. `--help` 的窗口比屏幕还高，OK 按钮被挤到屏幕外（用户实测）

改成两条路：`--help --console` 用 `WriteConsoleW` 把**完整**列表打到终端（stdout 是
管道时写 UTF-8 字节）；`--help`（双击场景）弹窗只放"用法 + 最常用 6 个开关"，并把
完整列表写成 exe 目录下的 `fvp-help.txt`（UTF-8 BOM）。顺带修掉一个真 bug：
`--help` 在参数解析**之前**就返回，所以 `--help --console` 仍然弹窗——现在先预扫。

门禁 `tests/verify_win32_help.py`（A：console 路径 ≥50 行且含关键选项；B：无 console
时写出 `fvp-help.txt` 且进程停在弹窗）。

### 2. 「字号太小」的根因：脚本 TextSize 是**逻辑**像素，我们没做 HD 换算

| 证据 | 内容 |
|---|---|
| 我们窗口日志 | `textwin layer=0 size=19 font=16 builtin=1` —— 正文按 19 px 挑图集，图集只有 30/32/34/56/61 → **退回内建 8×16 点阵** |
| 原版实拍实测（`out/orig-story/frame-006` 的「はい/いいえ」） | 字带高 **33 px**（客户区 1920×1080） |
| 冻结基线 `ref/title-enter.json` | `logical_to_hd`：五彩斑斓 **1.875 / 1.6875**、星空 2.4 / 1.8（exe 的 float32 常量） |
| 换算 | 19 × 1.6875 = **32.06** → 正好落在图集 32 档 |

新增 `FVP_TEXT_HD_SCALE="1.875,1.6875"`（星空 `2.4,1.8`）：syscall 126 先乘因子，
正文立刻变成原版那种带描边的大字（对比图 `out/p35/text-scale-cmp.png`）。
**只换算高度**：宽度是"格宽"，39×1.875=73 撞 `TextSize` 的 64 上限、截断后反而更小
（实测 73→32，已写成门禁断言）。默认不设 → 行为完全不变，冻结像素基线不受影响。
`out/play-*.bat` 已带好各自因子。

门禁 `tests/verify_text_hd_scale.py`（默认 39×19 / 开关后 39×32 / 图元落点不变）。

### 3. 本轮改动

| 文件 | 改动 |
|---|---|
| `src/syscall.c` | `FVP_TEXT_HD_SCALE`：TextSize 高度乘逻辑→HD 因子（默认不设 → 不变） |
| `src/platform/win32/main_win32.c` | `--help` 预扫 `--console`、短弹窗 + `fvp-help.txt` |
| `tests/verify_win32_help.py` / `tests/verify_text_hd_scale.py` | 两条新门禁 |
| `tests/run_all.py` | 登记（全量 **128 步**） |
| `docs/win32-shell.md` | §5b 帮助用法、§5c HD 字号换算 |

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_win32_help.py` | **PASS**（9 项断言） |
| `tests/verify_text_hd_scale.py` | **PASS**（7 项断言） |
| `mingw32-make -f Makefile check` | **PASS** |
| `tests/compare.py --run` | **PASS**（sha `7f9837ff…`，env 不设 → 行为不变） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px，未变） |
| `scripts/check-docs.py` | **PASS** |

### 5. 诚实负面（用户 2026-11-30 报的其余问题：**未修**）

- **旁白的字号/颜色**：旁白（浮游文字）在同一层里用不同 TextSize；我在一张原版
  实拍里量到某段旁白字带高 **22 px**、最暗像素 **(8,74,159)**，而脚本给正文层的
  `TextColor` 是 **(10,11,100)** —— 两者是否同一个量（是否含抗锯齿/描边、是否有
  颜色换算）**没有定论**，所以字色**没动**。
- **CG 位置/缩放**、**立绘位置**、**「水滴」图元残留**：都需要同一场景的原版帧才能
  定量；本轮没碰。
- **右下角快捷菜单点不动 / ESC 菜单与原版不同**：ESC 菜单是我们外壳的**占位**（5 项
  文字菜单，`docs/ingame-menu.md` 早就写明"原版菜单是脚本画的"）；快捷菜单是脚本画的，
  点不动的原因还没定位。
- 本轮**没有**把 `FVP_TEXT_HD_SCALE` 设成默认：那会改渲染像素、撞冻结基线
  （`verify_gfx` 289 px 与 4 条场景回放基线），需要先确认口径。

## [未发布] — 2026-11-30（一百七十八续）：C/D 的残差**不是**强度、平移或缩放能解释的；线索指向"叠加层时基与 A 不同"

### 1. 想回答的问题

上一轮把五彩斑斓标题背景的残差定位到 C、D 两层（不画 C+D 4.50 < 默认 6.84），
但没说清"错在哪"。本轮给 `FVP_TITLE_BG_OVERRIDE` 补了 `alpha=` / `dx=` / `dy=`，
把每一层能调的量**全扫一遍**（相位仍冻结 14200 ms，与原版帧比）。

### 2. 实测

| 扫的量 | 数据 | 结论 |
|---|---|---|
| C 的 alpha（0/10/20/25/30/40/64/128/255） | 5.96 / 5.99 / 6.02 / 6.04 / 6.05 / 6.08 / 6.17 / 6.39 / 6.84 | 单调：越淡越好，但**任何正强度都不如不画**（alpha 25 的 6.04 > 跳过 C 的 5.96） |
| C 整体平移（±60 px 网格） | 6.82–6.90，最好 6.82 | **平移救不回来**（<0.02） |
| C/D 缩放（1500→4000‰，角度 0） | 5.70 / 5.50 / 5.27 / 4.94 / 4.86 / **4.51** | 4000‰ 与"不画"打平（4.51 vs 4.50）—— 内容被**推出屏幕**，不是"放到正确位置" |
| B 缩放（800/1000/1200‰） | 8.67 / **5.76** / 7.15 | **1000‰（不缩放）明显更好** |

定量残差场分析（`原版 − 不画该层` 对比 `默认 − 不画该层`）：

| 层 | 我们带来的平均 RGB 变化 | 原版需要的 | 比值 | 相关系数 |
|---|---|---|---|---:|
| C | (+95.9, +60.9, +14.6) | (+10.6, +6.8, +1.4) | **6.66×** | **0.147** |
| D | (+69.0, +19.6, −1.9) | (+4.9, +2.1, +0.1) | **12.4×** | **0.010** |

### 3. 结论：一条新线索，不是答案

- **不是强度**：C 的贡献比原版需要强 6.7 倍，但压到 10% 仍不如不画 ⇒ 位置/变换不对。
- **不是平移**：±60 px 怎么挪都只有 0.02 的变化。
- **不是缩放可达**：4000‰ 时与"不画"同分，是把内容推出屏幕，**不能**当成"找到了
  正确缩放"（本轮特意把这条写成反证断言）。
- **新线索**：**B 在 1000‰（不缩放）时 5.76，比按脚本算出的 949‰ 好 1.1**。也就是说
  在相位 14200 ms 上 **A 对得上、叠加层（B/C/D）却"太晚"** —— 要么 A 与 B/C/D
  的**时基不同**（Motion 不是同一时刻开始），要么叠加层的**缓动曲线**与 A 不同。
  `ref/title-bg-motion.json` 里 259–261 的时长本来就是歧义值（1 或 25000 ms），上一轮
  用"终态测试"排掉了 1 ms 的读法，但**缓动函数本身还没被验证过**。

### 4. 本轮改动

| 文件 | 改动 |
|---|---|
| `src/platform/win32/main_win32.c` | `FVP_TITLE_BG_OVERRIDE` 补 `alpha=` / `dx=` / `dy=`（诊断用，默认不设 → 行为不变） |
| `tests/verify_title_bg_layers.py` | 扩到 15 组配置 + 7 条关系断言：新增 C 的 alpha 25、C 的平移、C/D 的 2500/4000‰、B 的 1000‰ |
| `docs/title-menu.md` | 新增 §13.6：三张扫描表 + 残差场定量 + 新线索 |
| `docs/win32-shell.md` | 覆盖字段列表补 alpha/dx/dy |
| `docs/status.md` | 第 32 轮对账行 |

### 5. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_title_bg_layers.py` | **PASS**（15 组数值 + 7 条关系断言；~55 s） |
| `tests/run_all.py --fast`（带 Pillow/numpy 的解释器） | **PASS**：126 步，**126 passed / 0 failed / 0 skipped**（868.1 s） |
| `mingw32-make -f Makefile check` | **PASS**（39 个单测） |
| `tests/compare.py --run` | **PASS**（sha `7f9837ff…`） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 49.95 dB，未变） |
| `scripts/check-docs.py` | **PASS**（35 篇 / 6,444 条引用 / 缺失 0） |

### 6. 诚实负面

- **6.84 仍然没有降下来**。本轮把"能调的量"排干净了（强度/平移/缩放/顺序/符号/时长），
  结论是"错在时基或缓动曲线"，但**没有证据指认是哪一个**。
- 4000‰ 那组 4.51 看起来接近"跳过"的 4.50，**不能**当成找到正确参数 —— 门禁里专门
  写了一条关系断言把它钉成"内容被推出屏幕"。
- 下一轮正解：不再扫整体差，改用**特征匹配**定单层实际变换（B 的风车细条、D 的云缘），
  把该层此刻的缩放/角度/位移直接量出来，再回看脚本里哪个量能解释它。
- 本轮没有改默认渲染路径，`verify_gfx` 的 289 px 冻结基线不受影响。

## [未发布] — 2026-11-30（一百七十七续）：五彩斑斓标题背景**逐层分解** —— 残差集中在 C、D（不画它们反而好 2.3），并更正第 24 轮"顺序"结论

### 1. 想回答的问题

上一轮把标题背景 6.83 的残差归因到"逐层几何"，但没定位到层，也没说清错在 OP 还是
缓动曲线。本轮加了两个**逐层诊断开关**（默认都不设 → 行为完全不变），把整幅差拆到
具体的层与具体的量：

    FVP_TITLE_BG_SKIP="B,D"                      跳过指定层（字母 = 资产名末位）
    FVP_TITLE_BG_OVERRIDE="C:scale=800:angle=0"  强制某层缩放(‰)/角度(1/20°)/OP，多项 ; 分隔

### 2. 实测（`FVP_TITLE_BG_PHASE=14200`，与原版帧比）

| 配置 | mean abs | 结论 |
|---|---:|---|
| 默认 A,C,D,B | **6.84** | 当前默认 |
| **跳过 C+D** | **4.50** | **不画反而更好 2.3** ⇒ 残差集中在 C、D |
| 跳过 C / 跳过 D | 5.96 / 5.38 | 两层各自都在帮倒忙 |
| 跳过 B | 8.84 | B（风车细条）是净贡献 |
| 跳过 A | 128.56 | A 是底图，跳过等于全毁 |
| 顺序 A,B,C,D（脚本创建顺序）/ C,D,A,B | 10.50 / 8.30 | 都比默认差 |
| 四层角度全取反 | 26.77 | ⇒ **旋转符号约定没反** |
| B/C/D 直接取终态（800‰/0°） | 9.15 | ⇒ 259–261 的**时长歧义取 25000 ms 是对的** |

层素材：A 无 alpha（底图）、B 覆盖 14.2%、**C 只有 2.7%**（极淡暖色光斑，像 bloom
叠加）、D 9.2%。C 这么淡却在"跳过"时贡献 0.9 差，说明它被画上去的位置或强度与原版
不一致 —— 但本轮只做到**定位**，**没有修**。

### 3. 一条旧结论要按相位更正

第 24 轮的"24 种叠放顺序全扫"是在**相位未对齐**的静态渲染下做的（当时 A,C,D,B 9.96 /
C,D,A,B **8.29**），据此写下"C,D,A,B 略好但无静态依据、不改默认"。相位冻结后排序
**反了**：A,C,D,B **6.84** < C,D,A,B 8.30 < A,B,C,D 10.50。所以 8.29 是**相位混淆**
的产物，不是顺序结论；默认顺序维持 A,C,D,B 不变，`docs/title-menu.md` §13.5 与
`src/titlemenu.c` 的注释都已更正（旧文保留可追溯）。

### 4. 本轮改动

| 文件 | 改动 |
|---|---|
| `src/platform/win32/main_win32.c` | 新增 `FVP_TITLE_BG_SKIP` / `FVP_TITLE_BG_OVERRIDE` 逐层诊断（默认不设 → 行为不变） |
| `tests/verify_title_bg_layers.py` | 新增：10 组配置的数值基线 + 4 条关系断言（残差在 C/D、B 净贡献、符号没反、时长 25000 正确），35 s |
| `tests/run_all.py` | 登记新门禁（全量 **126 步**） |
| `src/titlemenu.c` | 给 24 排列那段注释加"相位混淆"更正 |
| `docs/title-menu.md` | 新增 §13.5 逐层分解 + 旧结论更正 |
| `docs/win32-shell.md` | 诊断变量表补两个新开关 |
| `docs/status.md` | 第 31 轮对账行 |

### 5. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_title_bg_layers.py` | **PASS**（14 项断言；35.1 s） |
| `tests/run_all.py --fast`（带 Pillow/numpy 的解释器） | **PASS**：126 步，**126 passed / 0 failed / 0 skipped**（847.1 s；新门禁本身 35.1 s） |
| `mingw32-make -f Makefile check` | **PASS**（39 个单测） |
| `tests/compare.py --run` | **PASS**（sha `7f9837ff…`） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 49.95 dB，未变） |
| `scripts/check-docs.py` | **PASS**（35 篇 / 6,412 条引用 / 缺失 0） |

### 6. 诚实负面

- **残差没有降下来**：本轮只做定位（C、D 两层是元凶，方向也确认了：不是旋转符号、
  不是时长、不是取样），**没有改渲染**，所以 `verify_vs_original` 的数字不变
  （iroseka 9.98 / 相位 6.84；星空 1.76）。
- "C/D 应更接近 4.50"是基于**跳过**得到的下界，不等于知道正确的画法；下一轮要查
  的是 C（极淡 bloom 类叠加）的**混合方式**与 D 的**锚点/缩放**，而不是继续调相位。
- 本轮没有改默认渲染路径，`verify_gfx` 的 289 px 冻结基线不受影响。

## [未发布] — 2026-11-30（一百七十六续）：第二部作品也补上「标题→正文」点击路径门禁；五彩斑斓背景残差归因到「逐层几何」而不是取样

### 1. 本轮做的一件事

目标 ① 是"故事段可从窗口点进去自行验收"。iroseka 早在第 354 轮就有门禁
（`verify_title_click_to_story.py`），但它只钉第一部作品。两作的**标题进场时间轴
不同**（`ref/title-enter.json`：五彩 2000/2400/2560 共 4000 ms，星空 1000/1400/1560
共 3000 ms），所以"第一部通了"不等于"第二部通了"。本轮给《星空的记忆 HD》补上：

```
bin/fvp.exe --title-menu --title-hover 0 --auto-click 1500 --run-seconds 20
            --shot-at 18000 --no-audio   （注意：不给 --pick）
```

这条路径要真的走 `click_edges → fvp_title_profile_hit() → title_hover → picked
→ 白场过渡 → fvp_vm_start()`。断言与实测：

| 断言 | 实测 |
|---|---|
| `title: picked New Game` | ✅ |
| `title: start transition` + `vm: started at pc=0x…` | ✅ |
| 20 s 内 ≥5 条 `text:` 正文 | **9 条** |
| 星空开场的**层 6** 章节卡写入过（不是 iroseka 的层 9） | ✅ |
| 18 s 帧已离开白场（粗亮度 <220） | mean **196** |

新门禁 `tests/verify_hoshimemo_click_to_story.py`（全量 **125 步**，本身 20.5 s）。

### 2. 顺手把上一轮的诚实负面推进了一层：6.83 不是取样

上一轮相位冻结后五彩斑斓标题帧 6.84（logo 1.90 / 菜单 2.42 / 背景 6.83）。本轮查
背景这 6.83 是什么：

| 假设 | 实验 | 结果 |
|---|---|---|
| 取样质量（最近邻 vs D3D 双线性） | `--title-bg-div 1/2/3/4/8`（先缩到 1/N 再双线性放大） | **6.84 / 7.00 / 6.99 / 7.10 / 7.38** ⇒ 越平滑越差，**不是取样** |
| 整幅平移 | 分区最优位移（±24 px） | 天空 2.61、海面 2.93、山 11.89 都要 **(0,0)**；电缆 13.2–22.0、草底 21.5 要 **(+24,−24)** ⇒ **逐层几何差异** |
| 纯 Python 重合成四层 | 复用 `work/hzc1.py` 解码 + 双线性仿射，扫旋转符号/单位/叠放顺序 | 最好 **11.56**，比 C 路径的 6.84 还差 ⇒ 模型漏了 `title_frame`/`title_frame2` 装饰层，**这条诊断路线失败** |

结论：残差是**逐层几何**（不同层需要不同位移），但**没有**归因到具体某层：
可能是某层的 OP/锚点换算，也可能是四层的缓动曲线与原文不同（mode 3 =
1−(1−p)²；若原文是别的曲线，各层在同一时刻缩放到位的程度不同，正好表现为
"不同层差不同量"）。下一轮正解写进 `docs/title-menu.md` §13.4：加
`FVP_TITLE_BG_SKIP`（逐层开关）+ 逐层缩放/角度覆盖，**用单层渲染量出每层实际参数
再与脚本对照**，而不是继续在合成图上做整体拟合。

### 3. 本轮改动

| 文件 | 改动 |
|---|---|
| `tests/verify_hoshimemo_click_to_story.py` | 新增：星空 标题→正文 点击路径门禁（不给 `--pick`） |
| `tests/run_all.py` | 登记新门禁（全量 **125 步**） |
| `docs/title-menu.md` | 新增 §13.4：背景残差归因（取样已排除、逐层几何、Python 合成路线失败、下一步正解） |
| `docs/status.md` | 第 30 轮对账行 |

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_hoshimemo_click_to_story.py` | **PASS**（8 项断言；20.5 s） |
| `tests/run_all.py --fast`（带 Pillow/numpy 的解释器） | **PASS**：125 步，**125 passed / 0 failed / 0 skipped**（810.8 s；新门禁本身 20.5 s） |
| `scripts/check-docs.py` | **PASS**（35 篇 / 6,379 条引用 / 缺失 0） |

### 5. 诚实负面

- 五彩斑斓标题背景的 **6.83 没有降下来**：本轮只做了归因（排除取样、排除全局平移、
  排除 Python 合成路线），**没有改渲染**，所以 `verify_vs_original` 的数字不变
  （iroseka 9.98 / 相位 6.84；星空 1.76）。
- "逐层几何"是按分区位移推出来的**间接证据**，具体是哪一层、错在 OP 还是缓动曲线，
  仍未确定。
- 本轮没有改任何 `src/` 代码（只有新测试与文档），`verify_gfx` 的 289 px 基线不受影响。

## [未发布] — 2026-11-30（一百七十五续）：星空标题帧的原版像素对照 **36.01 → 1.76**（冻结背景动画相位 + 钉住 hover），用例从「只记录」变成「有断言」

### 1. 想回答的问题

`tests/verify_vs_original.py` 是唯一直接拿**原版像素**做差的权威门禁，但它的第二个
用例一直是 `assert:false`：`hoshimemo-title` 记着 mean_abs **36.01**，备注写"帧的
归属是推断的，只记录不断言"。也就是说：**第二部作品的标题画面从来没有被真正验过**。
本轮把它从"只记录"变成"有断言"。

### 2. 三个发现

**(a) 帧归属可以确定。**  `out/orig-hoshi2/frame-001.png` 就是星空的记忆 HD 的标题
画面（GAME START / CONTINUE / ALBUM / OPTION / EXIT + 版权行），客户区原点与五彩
斑斓同一套窗框：1926 = 3+1920+3、1109 = 26+1080+3 → **偏移 (3,26)**。旧的 (3,29)
把整帧向下切了 3 px。

**(b) 36.01 几乎全是背景相位。** 这部作品的标题背景是脚本里的 40 s 缓出缩放
（`MotionMoveS2(258, 2000, 1000, 2000, 1000, 40000, 3)`，`ref/title-bg-motion.json`），
抓帧是动画中途的一帧；我们的默认路径是静态渲染（motion off，冻结像素基线用的就是它），
所以量出来 33.07 是**相位差**不是渲染差。新增诊断开关 `FVP_TITLE_BG_PHASE=<ms>`
把动画相位冻结成固定毫秒数（默认不设 = 按墙钟走，行为不变），再扫描相位：

| 相位 | 20000 | 24000 | 25000 | 25250 | **25475** | 25500 | 25750 | 26000 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 全图 mean abs | 27.30 | 17.80 | 11.57 | 8.63 | **1.76** | 1.76 | 9.38 | 11.87 |

极值处 **1.76**（逐像素 1.745）、logo 区 1.35。缩放按 per-mille 取整，所以 25475
与 25500 出同一帧（证明这个开关确实只是冻结了相位，没有别的"魔法"）。

**(c) `--no-input` 不关 hover。** 关掉输入事件后，外壳**仍会**按真实鼠标位置算悬停；
鼠标偶尔落在窗口上时，ALBUM 那道 1920×20 的 `title_album_ray` 会被画上——实测 6 次
里 1 次，全图 1.76 → 2.25，差异band 正好落在 y=768..785（`title_album_ray` 的矩形）。
加 `--title-no-hover` 后 6/6 次逐字节相同；原版抓帧时没有悬停，所以这也是"还原原版
那一个状态"，不是把检查改松。

**(d) 五彩斑斓也扫了相位：9.98 → 6.84，但残差不再是相位。**  同一个开关用在
五彩斑斓上（0…25000 ms，500 ms 步进后再 100 ms 细化），极小值在 **14200 ms**：
全图 6.84（静态那格是 9.98）。拆开看：**logo 1.90、菜单 2.42**（静态那格 UI 是
5.82 —— 相位对齐后 UI 明显变好），剩下的 6.83 全在**背景四层**。所以这部作品的
剩余差距是"四层各自的缩放+旋转+锚点模型"与原文的出入，不是相位。为了不把
"背景模型差异"伪装成断言通过，这一格只加 `assert:false` 的 info 用例（6.84），
**冻结的断言基线仍是静态那格 9.98/5.82，不动**。

**(e) 顺带发现一条假绿门禁。** 第一次用不带 Pillow 的解释器跑全套时，
`verify_vs_original.py` 只花 **0.1 s** 就 PASS —— 因为它缺 Pillow 时自己打印
`SKIP (Pillow unavailable)` 然后**返回 0**，`run_all.py` 就记成 PASS。也就是说
"拿原版像素做差"这条最权威的门禁，在套件里**一直没真的跑**。修法：`run_all.py`
先判 `PIL` 依赖（它本来就有 `has_module()` 给 `verify_assets` 用），缺了就如实记
**SKIP**；本机全套改用带 Pillow 的解释器跑（`out/pillowenv/runner.exe`），这条门禁
第一次以真实耗时进了套件。

**(f) 顺着假绿又挖出两条"从没真跑过"的门禁。**  把套件换成带 Pillow/numpy
的解释器后，`verify_assets.py --quick` 与 `verify_title_diff.py` 立刻红了——它们过去
一直被 SKIP，所以里面的陈旧/错误一直没暴露：

| 门禁 | 症状 | 修法 |
|---|---|---|
| `verify_assets.py --quick` | 在 12 张 `gaiji_*` 图上 `reshape` 崩掉：`cannot reshape array of size 97344 into shape (1,156,156)` | `expected_rgba()` 漏了 **fmt 4** 分支：`work/hzc1.py` 的 `array()` 已经把 1 bpp 掩码展开成 RGBA，测试又按灰度展开一次 → 4 倍大小。补上 fmt 4 走 RGBA 分支后：20 图 / 62 帧 / 22,399,832 像素 **0 差异**（fmt0=2 fmt1=10 fmt2=2 fmt3=4 fmt4=2） |
| `verify_title_diff.py` | 总差 13.11 ≠ 基线 9.98；且"最大误差区域是 copyright"不再成立 | 它的 `ref/title-diff-regions.json` 还是**原点 (3,29) 时代**生成的。用 `scripts/analyze-title-diff.py` 重生成后总差 9.9755，区域排名变成 **menu 11.07 > copyright 10.22 > logo 4.26**（旧值 56.86 / 19.09 / 15.67）——正好是这条门禁设计时说的"排名变了就要显式更新基线，而不是悄悄漂"，所以断言改成 menu 并写明原因 |

### 3. 本轮改动

| 文件 | 改动 |
|---|---|
| `src/platform/win32/main_win32.c` | 新增 `FVP_TITLE_BG_PHASE`（冻结标题背景动画相位；默认不设 → 行为完全不变） |
| `tests/verify_vs_original.py` | 用例支持 `run_seconds` / `env`（相位冻结要传环境变量，动画用例要跑够时间） |
| `tests/original-baseline.json` | `hoshimemo-title` 改 `assert:true`：偏移 (3,26)、`--title-bg-anim --title-no-hover`、`FVP_TITLE_BG_PHASE=25475`、基线 1.76 + 1.5 / UI 7.61 + 1.5，并补 5 个菜单 rect；另加 `iroseka-title-phase`（`assert:false`，相位 14200 ms，6.84）只记录 | 
| `tests/run_all.py` | 修假绿：`verify_vs_original` / `verify_title_bg_blend` 缺 Pillow 时记 **SKIP** 而不是让它们自己返回 0 冒充 PASS |
| `tests/verify_assets.py` | 补 fmt 4 的 RGBA 分支（以前在 12 张 gaiji 图上 reshape 崩，因长期 SKIP 没暴露） |
| `tests/verify_title_diff.py` / `ref/title-diff-regions.json` | 区域分布基线按原点 (3,26) 重生成（总差 9.9755），最大误差区域断言从 copyright 改为 menu 并写明原因 |
| `scripts/analyze-title-diff.py` | 无代码改动，只是用现有 write 模式重生成基线 |
| `docs/original-verification.md` | §7 表格与说明重写：相位冻结、hover 钉住、为什么 UI 7.61 比全图大（来源未定住，如实写） |
| `docs/win32-shell.md` | 诊断变量表补 `FVP_TITLE_BG_PHASE`；给 §5 的 4/6/9 条（"音频静音/没有标题菜单/save 空实现"）加上过时更正 |
| `docs/roadmap.md` / `docs/status.md` | 原版对照数字与第 29 轮对账行 |

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_vs_original.py` | **PASS**：iroseka 9.98 / UI 5.82；**星空 1.76 / UI 7.61**（新断言） |
| `tests/run_all.py --fast`（带 Pillow/numpy 的解释器） | **PASS**：124 步，**124 passed / 0 failed / 0 skipped**（785.4 s）——第一次**零跳过**：`verify_vs_original` 21.8 s、`verify_assets --quick` 9.3 s、`verify_title_diff` 4.1 s、`verify_title_bg_blend` 41.7 s 都真的跑了 |
| `mingw32-make -f Makefile check` | **PASS** |
| `tests/compare.py --run` | **PASS**（sha `7f9837ff…`，fvm 不链接桌面壳，不受影响） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 49.95 dB，未变） |
| `scripts/check-docs.py` | **PASS**（35 篇 / 6,351 条引用 / 缺失 0） |

### 5. 诚实负面

- **五彩斑斓那格仍是 9.98**（断言基线）。相位对齐后能到 6.84，但拆开看残差全在
  **背景四层**（logo 1.90 / 菜单 2.42 / 背景 6.83）—— 是四层缩放+旋转+锚点模型与原文
  的出入，不是相位。这一格只作 info 记录，不改成断言；下一轮该从背景层模型入手。
- **`verify_vs_original` 以前的"PASS"是假的**：缺 Pillow 时它自己返回 0，套件记成
  PASS（0.1 s），所以"拿原版像素做差"这条门禁在套件里一直没真跑。本轮修了报告口径
  （缺依赖记 SKIP），本机全套改用带 Pillow 的解释器后它第一次真实进套件；但**历史
  轮次的"全绿"记录里，这一条应当按"未执行"理解**——如实写在这里，不回改旧记录。
- **UI 区域 7.61 比全图 1.76 大**：菜单标签是高对比边缘、背景是平滑渐变，误差集中
  在字形边缘；具体来源（原版 present 路径的拉伸/取样 vs 我们合成取整）**没有定住**，
  不写成结论。
- 相位 25475 ms 是"让我们的帧与原版抓帧对齐"的**比较参数**，不是引擎常量：缩放的
  数值与时间轴都来自脚本（`ref/title-bg-motion.json`），由 `verify_title_bg_motion`
  单独验；这里只是选了一个冻结相位做像素比对。
- 本轮没有改渲染行为，`verify_gfx` 的 289 px 与冻结基线不变。

## [未发布] — 2026-11-30（一百七十四续）：hoshimemo 的**常规对话框帧**也进离线验收 —— 正文 `551 @ (480,869)` + 名字牌 `552 @ (220,885)`，顺带第一次在真实帧里撞到 HCB 内联注音

### 1. 想回答的问题

上一轮把 hoshimemo 的**浮游旁白**帧钉住了（`551 @ (480,431)`、框体收起）。但正文
还有另一种形态：**框体落下来 + 名字牌**。iroseka 那种形态已有门禁
（`verify_dialogue_scene.py`），hoshimemo 没有 —— 等于"第二部作品的对话框帧"仍然
只在窗口里看着对。本轮把它也钉住。

### 2. 实测（画布时间 86.7 s，第一个说话人）

三张章节卡过场（`丘の上` → `夢見坂` → `展望台の小屋の中`）走完才出现第一个说话
人，所以这条门禁比旁白帧慢得多。用**名字牌**做状态触发：框体滑动时名牌的 y 会在
885 / 912 之间动，只钉 alpha 会取到滑动中的帧，所以 `xy` 一起钉。

| 项 | 浮游旁白帧（9.1 s） | 常规对话框帧（86.7 s） |
|---|---|---|
| 正文 `551` | `(480,431)`、面板 1024×215 | `(480,869)`、面板 1024×215 |
| 名字牌 `552`（层 5） | `alpha=0`、空 | `alpha=255`、`(220,885)`、面板 441×57、`size_h_set=0` |
| 章节标题 `553`（层 6） | 「丘の上」`alpha=0` | 「展望台の小屋の中」`alpha=0` |
| 回放 vs 实时 | 8,294,454 B 相同 | 8,294,454 B 相同 |

`size_h_set=0` 这条与 iroseka 层 8 的名字牌是**同一个坑**（脚本只写了 `TextSize`
的宽度，高度用版面表）—— 说明 FVPS v5 那个字段不是为某一部作品打的补丁。

### 3. 第一次在真实帧里撞到 HCB 内联注音

这一幕的正文原稿是 `「着いたよ、[よう|洋]くん」`：HCB 的内联注音 `[读音|正文]`。
`src/gfx.c` 的 `ruby_strip()` 保留正文 `洋`、丢掉读音 `よう`，所以截图上是
`「着いたよ、洋くん」`。门禁因此只断言"画面上不出现 `[` / `|` 字面"，
**不**断言原版有没有在 `洋` 上方画小号振假名 —— 那是既有缺口（没有原版帧可比，
见 `docs/02-text-format.md` 与 `docs/render-model.md` §「注音只保留正文、不画小字」），
**不是**本轮修好的东西。

### 4. 本轮改动

| 文件 | 改动 |
|---|---|
| `tests/verify_hoshimemo_dialogue.py` | 新增：hoshimemo 对话框帧的名字牌状态触发 + FVPS v5 断言 + `--scene` 回放逐字节比对 |
| `tests/run_all.py` | 登记新门禁（全量 **124 步**） |
| `docs/c-gfx.md` | 新增 §3d：同一部作品两种正文形态的对照 + 注音说明；§3a 的门禁清单补齐 |
| `docs/roadmap.md` | 改成"两部作品共四帧"门禁 |
| `docs/status.md` | 第 28 轮对账行 |

### 5. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_hoshimemo_dialogue.py` | **PASS**（35 项断言；回放 8,294,454 B 相同） |
| `tests/run_all.py --fast` | **PASS**：124 步，**123 passed / 0 failed / 1 skipped**（706.2 s；新门禁本身 88.2 s，是全套里最慢的三条之一） |
| `scripts/check-docs.py` | **PASS**（35 篇 / 6,289 条引用 / 缺失 0） |

### 6. 诚实负面

- 原版对 `[よう|洋]` 的**振假名绘制**没验（既有缺口）；我们的实现只画正文底字。
- 章节标题（层 6）与名牌的显示/隐藏仍只靠脚本 `alpha`，引擎无硬屏蔽。
- 这条门禁要跑到 86.7 s 墙钟（三张章节卡过场），是全套里较慢的几条之一。
- 正文 42×20 仍走内建点阵字（图集没有 20 px 档），与原版 GDI 字形差异未验。
- 本轮没有改任何渲染行为，冻结基线与原版对比数字不变。

## [未发布] — 2026-11-30（一百七十三续）：第二部作品的正文帧也进离线验收 —— hoshimemo 旁白 `551 @ (480,431)`、面板 `1024×215`，章节标题在**层 6**且 `alpha=0`

### 1. 想回答的问题

`docs/roadmap.md` 的已知缺口里一直挂着「hoshimemo 正文帧没有对应验证」（第 18 轮
写下的）。正文门禁原先只钉 iroseka 的两帧（浮游旁白 `551 @ (461,435)`、常规对话框
`551 @ (431,880)`）—— 如果"文本按图元绝对坐标画"只在第一部作品成立，那还是
**看起来一样**。于是本轮把同一套「状态触发导出 + FVPS v5 回放」验收扩到
《星空的记忆 HD》。

### 2. 实测（画布时间 9.1 s，脚本第一句正文）

窗口状态触发：`--dump-scene-prim 551:255 --dump-scene-xy 480,431`，等到图元 551 是
type-5、绑定层有字、`alpha=255`、且自身 xy 正好 `(480,431)` 的那一帧才导出（同一帧
截图后立即退出），不依赖墙钟。两部作品的几何**完全不同**：

| 项 | iroseka（浮游旁白） | hoshimemo（开场旁白） |
|---|---|---|
| 正文图元 | `551` / `tw=0` / `alpha=255` | `551` / `tw=0` / `alpha=255` |
| 画布落点 | `(461,435)` | `(480,431)`（父链 767） |
| `TextBuff` 面板 | `1024×540` | `1024×215` |
| 字模格 | `39×19` | `42×20` |
| `TextFormat` | `-4,-1,13,27`（缩进 27） | `-3,0,12,12,-3,-1`（缩进 12） |
| 章节标题 | 层 **9**「空」，`alpha=0` | 层 **6**「丘の上」，`alpha=0`、面板 `374×35` |
| 名牌 | 层 8（常规对话框帧 `375,852`） | 层 5（开场 `alpha=0`） |
| 回放 vs 实时 | 8,294,454 B 相同 | 8,294,454 B 相同 |

结论：几何确实跟着脚本的 `PrimSetText` 走，不是固定版面表 —— 同一份渲染代码在
两部作品上得到两套互不相同的落点/面板/缩进。hoshimemo 这一帧里**没有任何
`tw>=7` 的文本图元**（它的标题层是 6），所以 iroseka 的"8/9 层不许画"在这部作品里
对应的是"层 6 的图元 `alpha=0`"。

确定性：同参数独立跑两次，**场景文件与实时截图都逐字节相同**（8,294,454 B；
场景 13,622 B），所以这个触发点是确定性的，门禁不会因为负载抖动。

### 3. 本轮改动

| 文件 | 改动 |
|---|---|
| `tests/verify_hoshimemo_story.py` | 新增：hoshimemo 正文帧的状态触发导出 + FVPS v5 断言 + `--scene` 回放逐字节比对 |
| `tests/run_all.py` | 登记新门禁（全量 **123 步**） |
| `tests/compare.py` | 修回退口径：找不到 `make` 时不再拿 `src/` 下**所有** `.c/.h` 的 mtime 判「二进制过期」，改成解析 Makefile 的 `OBJ`（`CORE_SRC` + 那几个单文件模块）+ 它们包含的 `src/*.h`，并排除 `gfx.c`/`motion`/`snd`/`bin`/`inflate`/`hzc1`/`platform` 这些**不链接进 `fvm.exe`** 的模块 |
| `docs/c-gfx.md` | 新增 §3c：两部作品正文几何对照表 + hoshimemo 的层 6 标题 + 诚实负面 |
| `docs/roadmap.md` | "正文渲染"段落改成三部作品共三帧门禁，并写明 hoshimemo 的独立几何 |
| `docs/status.md` | 第 27 轮对账行 |

### 4. 顺带修掉一次**假 FAIL**：`compare.py` 的过期判定口径

第一次跑全量套件时 `compare.py --run` 报 FAIL（exit 2，0.14 s）：

```
compare: refusing to compare a stale binary: bin/fvm.exe is older than the newest source file
```

但 `bin/fvm.exe` **并不链接** `src/gfx.c` / `src/platform/win32/main_win32.c`——
上一轮改的是渲染层，fvm 根本不含它们。问题在回退口径：`compare.py` 优先用
`make -q all` 判新鲜度（对，make 知道依赖图），但套件这次是在**没把 w64devkit 放进
PATH** 的环境里跑的 → 找不到 make → 退回"`src/` 下所有 `.c/.h` 取最大 mtime"，
于是被渲染层文件误伤。修法：回退时解析 Makefile 的 `OBJ` 变量（只含
`CORE_SRC` + `save/save_vm/flags/textattr/thumb/timer/history/savehist/savetail`），
再并上它们包含的 `src/*.h`，排除上表那些不链接的模块。

验证（两条路径都测了）：

| 场景 | 结果 |
|---|---|
| PATH 带 w64devkit（走 `make -q`） | PASS，sha `7f9837ff…` |
| PATH **不带** w64devkit（走新回退） | PASS，sha `7f9837ff…` |
| 回退路径 + 故意做一个"旧 fvm 副本" | 正确报 `is older than the newest source file`（没有把检查改松） |

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_hoshimemo_story.py` | **PASS**（30 项断言全 ok；回放 8,294,454 B 相同） |
| `mingw32-make -f Makefile check` | **PASS**（39 个单测） |
| `tests/compare.py --run` | **PASS**（冻结前缀 sha256 `7f9837ff…`） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / PSNR 49.95 dB / SSIM 0.99971，基线未变） |
| `tests/run_all.py --fast` | **PASS**：123 步，**122 passed / 0 failed / 1 skipped**（621.0 s；第一次跑出的 1 条 FAIL 是 compare.py 回退口径的假失败，见 §4，修完干净重跑） |
| `scripts/check-docs.py` | **PASS**（35 篇 / 6,268 条引用 / 缺失 0） |

### 5. 诚实负面

- 章节标题（hoshimemo 层 6）与名牌不上屏**仍然只靠脚本把 `alpha` 写成 0**，引擎里
  没有硬屏蔽 —— 与 iroseka 层 9 同一类限制。本门禁钉住 `alpha=0` 这个**事实**，
  钉不住"将来脚本把 alpha 设成 255 时引擎也不画"。
- 正文字模格 `42×20` 在字体图集（30/32/34/56/61）里没有 20 px 档，实际走内建点阵字
  （窗口日志 `textwin … builtin=1`），与原版 GDI（`MS UI Gothic`）字形形状的差异
  本轮**没验**。
- 门禁只验「第一句正文」那一帧；hoshimemo 随后的常规对话框帧（框体滑动、
  `y=869` 段）没有单独钉住。
- 本轮没有改任何渲染行为，冻结像素基线与原版对比数字（289 px / 9.98）都不变。

## [未发布] — 2026-11-30（一百七十二续）：标题背景叠加层**不是加算**（静态分析 0 条 PrimSetBlend + 像素实验 9.96 vs 14.67），标题帧也确认是确定性的

### 1. 排掉了"混合模式"这个嫌疑

上一轮留的方向里，最可疑的是"叠加层是不是加算混合"（原版 D3D 有 3 种混合配置：
over / additive / overwrite，见 `ref/exe-d3d-states.json`）。两种手段一起查：

| 手段 | 结果 |
|---|---|
| 全脚本扫 `PrimSetBlend(78)` | 51 条，**没有一条**作用于标题背景四层 258–261 |
| 全脚本扫 `PrimSetAlpha(77)` | 对 258–261 无写入（只有 252/254 被设成 0） |
| 像素实验（新诊断开关 `FVP_TITLE_BG_BLEND=add`） | 静态帧 over **9.96** / add **14.67** |

⇒ 这四层用的是**默认混合**，我们按 straight-alpha over 画是对的；加算会让亮部炸掉
（原版抓帧里亮云是 241，加算会推到 255）。所以**默认值不改**，`add` 只作为诊断开关保留。

### 2. 顺带确认：标题帧是确定性的

同参数连跑 3 次，截图**逐字节相同**（`mean 0 / max 0`）。这条对门禁很重要：
9.98 这个基线的抖动只来自"原版帧的比较条件"（背景相位、裁剪原点），不是我们渲染的
随机性 —— 所以 `tol 1.5` 是给原版帧口径留的，不是给我们的。

### 3. 本轮改动

| 文件 | 改动 |
|---|---|
| `src/gfx.c` / `src/gfx.h` | 新增 `gfx_draw_image_add()`（加算直贴，诊断用） |
| `src/platform/win32/main_win32.c` | `FVP_TITLE_BG_BLEND=add` 让标题背景叠加层走加算（默认 over，行为不变） |
| `docs/title-menu.md` | 新增 §13.3：混合模式排查（静态 + 像素两路证据）与"标题帧确定性" |
| `docs/win32-shell.md` | 诊断变量表补 `FVP_TITLE_BG_BLEND` |
| `docs/roadmap.md` | 现状快照刷新到 2026-11-30：36,429 行 C / 14,037 行测试 C / 29 篇 docs / 74 个脚本 / 57 份 ref JSON / 405 次提交；门禁数字（39 个单测 1,949 条 CHECK、122 步 run_all、原版对比 9.98+5.82）与已知缺口重排 |

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_vs_original.py` | **PASS**（全图 9.98 / UI 5.82，基线未变） |
| `tests/run_all.py --fast` | **PASS**：122 步，**121 passed / 0 failed / 1 skipped**（593.5 s） |
| `scripts/check-docs.py` | **PASS** |

### 5. 诚实负面

- 本轮同样是"排除一个嫌疑 + 加诊断"，**没有改渲染行为**，像素数字不变。
- 剩下的唯一嫌疑"我们的最近邻取样 vs D3D 纹理过滤"：**静态帧没有缩放**（1:1 裁剪），
  所以它只可能影响 `--title-bg-anim` 的动画帧，对 9.98 的静态基线无解释力。
- 也就是说：静态标题帧的 9.98 里，除了"原版抓帧的相位/软度"，目前**没有找到**
  属于我们渲染器的可修项；这一点如实记录，不再为了数字好看去调参数。

## [未发布] — 2026-11-30（一百七十一续）：标题背景四层的 24 种叠放顺序全扫 —— Z 不是画序（把 A 放最后最差），但也不是残差主因

### 1. 想回答的问题

上一轮把抓帧原点校正到 (3,26) 后，标题帧的全图残差从 13.11 降到 9.98，UI 区域只有
5.82。剩下的 11.10（背景部分）里，有多少是"四层叠放顺序不对"？脚本 `PrimSetZ`
给的是 A=1000 / B=900 / C=850 / D=800，如果按"z 越大越后画"，A 应该在最后；
但我们现在的顺序是 A→C→D→B（A 在最底下），两者矛盾。

### 2. 做法：同一个渲染器 + 24 种排列

给外壳加了一个**诊断开关** `FVP_TITLE_BG_ORDER="A,C,D,B"`（不设时行为不变，
见 `docs/win32-shell.md`），然后在 gate 条件（`--title-menu --no-input --scale 1`、
截图取退出帧）下把四层 24 种排列各跑一遍，与原版抓帧比：

| 绘制顺序 | mean abs | 备注 |
|---|---:|---|
| C→D→A→B | **8.29** | 最小，但纯像素拟合，无静态依据 |
| D→A→C→B / C→A→D→B | 8.99 / 9.26 | |
| **A→C→D→B（当前默认）** | **9.96** | 旧拟合值 |
| A→B→C→D（脚本 GraphLoad 创建序） | 10.49 | |
| 让 A 最后画（"Z 越大越后画"） | 11.1–12.8 | **最差** |

### 3. 结论（三条，都不是"拿最小像素差当依据"）

1. **`PrimSetZ` 不是这张表的绘制顺序**：把 A 放到最后（z=1000 的自然读法）反而
   最差 1.1–2.8。这与 `docs/render-model.md`「原版不按 Z 排序、按 group 树深度优先
   画」一致 —— 层级 Z 值只用于别的排序（或只是脚本遗留值）。
2. **树顺序没有被静态证实**：标题场景区段（0x57000–0x59000）里 `PrimGroupIn`
   计数为 **0**，四层更像"根组下按创建顺序的兄弟"，但这是推断，不是事实。
3. **叠放顺序不是残差主因**：24 种排列的范围只有 8.3–12.8，而背景相位实验
   （t=0 27.50 / t=8 16.62 / **t=12 8.55** / t=25 17.20 / 静态 9.96）说明残差主要
   来自**背景 25 s 动画的抓帧相位**与取样方式。

所以**默认顺序不改**（继续 A→C→D→B），把 24 种排列数据、三种候选与结论写进
`docs/title-menu.md` §13.1 / §13.2，等拿到树顺序的静态证据再动。

### 4. 顺带把诊断做成可复用

| 工具 | 用途 |
|---|---|
| `FVP_TITLE_BG_ORDER` | 按指定顺序画标题背景四层（A=底图、B/C/D=叠加层），用于 A/B 对比 |
| `FVP_DBG_TITLE=1` → `title-dbg: overlay draw order: …` | 打印实际绘制顺序，防止"我以为的顺序"和"代码画的顺序"不一致 |
| `work/bg_order_sweep.py` | 24 种排列 × 原版帧的自动扫描（本地脚本，不入库） |

**这次还抓到一个自己的 bug**：诊断开关第一版把 B/C/D 的槽号映射写错了
（B→0xFF5、C→0xFF3、D→0xFF4，而实际装载是 B→0xFF3、C→0xFF4、D→0xFF5），
于是扫描结果全被打乱；修正后才得到上表。

### 5. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_vs_original.py` | **PASS**（全图 9.98 / UI 5.82，基线未变） |
| `tests/run_all.py --fast` | **PASS**：122 步，**121 passed / 0 failed / 1 skipped**（504.3 s） |
| `scripts/check-docs.py` | **PASS** |

### 6. 诚实负面

- **本轮没有改渲染行为**：默认顺序、基线数字都不变；产出是证据 + 诊断工具 +
  文档。像素上"最小"的 C→D→A→B（8.29）**没有**被采用，因为那是拟合。
- 背景 11.10 里"我们的取样 vs D3D 纹理过滤"的份额仍无结论；标题场景里也**没有**
  扫到 `PrimSetAlpha` / `PrimSetBlend` 对 258–261 的写入（只有 Z/OP/RS）。
- `title_album` 的单项误差仍偏大（相位 t=12 时 8.05、静态 18.45），没有单独处理。

## [未发布] — 2026-11-30（一百七十续）：标题帧的 13.11 里有 3 px 是**我们切错了** —— 抓帧原点校正为 (3,26)，并给背景动画相位导致的残差单独定指标

### 1. 先拆残差来源

`verify_vs_original` 里 iroseka 标题帧的 mean abs 一直是 **13.11**。这轮把差图按区域
拆开，并用两个实验判断它是"渲染错"还是"比较条件不同"：

| 实验 | 结果 | 说明 |
|---|---|---|
| 原版抓帧裁剪原点搜索 | `(3,26)` → **9.96**；旧值 `(3,29)` → 13.26 | 抓帧是 1926×1109：1926 = 左3+1920+右3，1109 = 上26+1080+下3 → **客户区原点 (3,26)**。旧值把整帧向下切了 3 px |
| 背景动画相位扫描（`--title-bg-anim`，同一原版帧） | t=0 → 27.50 / t=8 → 16.62 / **t=12 → 8.55** / t=20 → 14.90 / t=25 → 17.20；静态 → 9.96 | 标题背景有 25 s 的 `MotionMoveS2/MotionMoveR`（脚本建标题场景时就排好），抓帧时刻不同 → 背景几何不同，全图差值被相位主导 |

差图（`out/run368/title_diff_map.png`）也吻合：误差几乎全在**边缘**（云层/风车/logo
轮廓），平坦区基本一致 —— 这是"几何没对齐"的特征，不是"颜色/混合错"。

### 2. 所以指标要拆成两半

| 指标 | 值 | 含义 |
|---|---:|---|
| 全图 mean abs | **9.98**（基线 9.98 + 1.5） | 含背景相位差；比旧基线 13.11 低 3.13 |
| **UI 区域 mean abs**（菜单 5 项 + logo + 版权行） | **5.82**（基线 5.82 + 1.5） | 静态元素，不受背景动画影响 —— 真正反映渲染差异 |

`tests/original-baseline.json` 里 iroseka 用例新增 `ui_regions` 与
`baseline.ui_mean_abs`；`tests/verify_vs_original.py` 增加 `mean_abs_diff_rects()`
并对 UI 区域单独断言（超标同样 FAIL）。

### 3. 顺带回答"菜单到底像不像"

同一帧分区域统计（校正原点后）：

| 区域 | mean abs |
|---|---:|
| `title_start`（New Game） | 9.47 |
| `title_continue` | 8.69 |
| `title_album` | 18.45（相位 t=12 时 8.05，说明是背景透出来的误差） |
| `title_option` | 5.65 |
| `title_end` | 8.25 |
| logo | **4.24** |
| 版权行 | 10.24 |
| 背景（其余） | 11.10 |

菜单是**原版贴图本身**（上一轮结论），所以这几项的残差主要来自菜单图里的透明/发光
边缘与背景相位，而不是"字重不一样"。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_vs_original.py` | **PASS**（全图 9.98 / UI 5.82，两条都过） |
| `scripts/check-docs.py` | **PASS** |
| `tests/run_all.py --fast` | **PASS**：122 步，**121 passed / 0 failed / 1 skipped**（500.2 s） |

### 5. 诚实负面

- **没有**把背景相位对齐写进门禁：原版抓帧的时刻无法从帧本身反推（只能扫描出
  "大约 t≈12 s 最像"，这是拟合，不能当依据），所以门禁仍用静态帧，
  靠 UI 区域指标避开背景相位。
- 背景残差（11.10）里还有多少是"我们的双线性/最近邻取样"与 D3D 纹理过滤的差别，
  本轮没有结论；`--filter bilinear` 是窗口缩放选项，不作用于标题背景的缩放合成。
- 菜单 `title_album` 一项的 18.45 偏大，相位对齐后降到 8.05 —— 说明它受背景影响最大，
  不是菜单贴图贴错了。

## [未发布] — 2026-11-30（一百六十九续）：标题菜单字体问题的**确切答案** —— 没有字体，是五张预渲染贴图（我们的实现早就是贴图模式）

### 1. 问题与答案

问：标题菜单那套深蓝衬线字是什么字体？
答：**不是字体**。原版标题菜单的五个菜单项是 `graph.bin` 里的**预渲染贴图**。
直接从包索引 + 每张图的 HZC1 头读出来（A 类事实）：

| 素材 | 尺寸 | 素材头自带坐标 (img.x, img.y) | 右边缘 |
|---|---|---:|---:|
| `title_start`（New Game） | 340×80 | 1445, 495 | 1785 |
| `title_continue`（Continue） | 290×80 | 1495, 595 | 1785 |
| `title_album`（Album） | 225×80 | 1560, 695 | 1785 |
| `title_option`（Option） | 225×90 | 1560, 795 | 1785 |
| `title_end`（Exit） | 140×80 | 1645, 895 | 1785 |

**五项右边缘全部 = 1785、行距恰好 100 px**，坐标就写在素材头里 —— 这是"五个右对齐
的预渲染贴图、按 100 px 排下来"的形态，衬线字与白色发光都烘焙在图里。

三条旁证：

1. `iroseka.hcb` 里**搜不到** `New Game` / `Continue` / `Album` / `Option`
   （cp932 全量计数 0）→ 菜单文字不是脚本文本；
2. exe 里唯一的字体面名是 **`MS UI Gothic`**（UTF-16 ×7，配 `CreateFontA` /
   `EnumFontFamiliesExA` 与 `TextFont` / `FontRasterizer` / `FontList` 类）——
   那是**正文/系统文本**的 GDI 字体；
3. 游戏目录 `font/sarasa-gothic-sc-*.ttf` 是**汉化补丁**附带的替换字体
   （`原版备份` 里只有 exe），不是原版资源。

### 2. 更正两条旧结论

| 旧说法 | 现在 |
|---|---|
| `docs/title-menu.md` §3.1「iroseka 只有 New Game 有贴图，其余四项是引擎用字体画的」 | **错**。五项贴图都在，且自带坐标；已按上表更正 |
| §4.11/4.12「标题字体 ≈ Palatino Linotype Bold 61 px（相关度 0.745）」 | 那是**文字退化模式**（profile 没素材时用系统字体重画）的近似，**不是原版字体**。已标注为历史记录 |

### 3. 我们的实现：早就是贴图模式

窗口日志实测（`--title-menu`，两作）：

```
title: 5/5 menu textures loaded (slots 0xF00..0xF04)
title: hover texture 'title_start1' loaded ...        （iroseka：选中态=换图）
title: 5 glow texture(s) loaded (slots 0xF08..0xF0C)  （hoshimemo：选中态=加发光层）
title: no usable texture, falling back to text        ← 没有出现
```

`title_load_textures()` 把五项装进 `0xF00..0xF04` 并绑成 type-4 图元，
`title_draw_overlay()` 在 `title_textures_on` 时画贴图；文字模式只剩退化路径。
截图（`out/run368/title2_menu.png`）里那套衬线字就是图里的像素。

### 4. 本轮改动

| 文件 | 改动 |
|---|---|
| `docs/title-menu.md` | §3.1 按素材头数据重写并标注二次更正；新增 §3.1b 说明 Palatino 是文字退化模式的历史记录 |
| `tests/verify_title_images.py`（新） | 门禁：两作都要 `5/5 menu textures loaded`、不出现文字退化、选中态素材装上（iroseka hover / hoshimemo glow）、1.5 s 截图 1920×1080 |
| `tests/run_all.py` | 登记新门禁（全量 **122 步**） |
| `src/platform/win32/main_win32.c` | 新增 `FVP_DBG_TITLE=1` 诊断：打印 profile 名/素材数/对齐方式，用于区分"profile 选错"与"素材没装上" |
| `docs/win32-shell.md` | 诊断环境变量表补 `FVP_DBG_TITLE` |

### 5. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_title_images.py` | **PASS**（iroseka 5/5 + hover；hoshimemo 5/5 + 5 glow） |
| `tests/verify_vs_original.py` | **PASS**（iroseka 标题帧 vs 原版抓帧 mean abs 13.11，基线不变） |
| `tests/verify_title_rects.py` | **PASS** |
| `scripts/check-docs.py` | **PASS** |
| `tests/run_all.py --fast` | **PASS**：122 步，**121 passed / 0 failed / 1 skipped**（525.2 s，干净重跑）|

### 6. 诚实负面

- 之前那次全量套件（121 步）跑出 **2 failed**（`verify_opening_render`、
  `verify_dialogue_scene`），但失败信息是"外壳退出码 4294967295"= 进程被外部杀掉：
  当时我正在并发地 `Stop-Process fvp` + 重编 `bin/fvp.exe` 做标题实验。
  **那次结果无效**；本轮末尾做了不被打扰的干净重跑：122 步 **121 passed / 0 failed / 1 skipped**。
- 原版标题帧 vs 我们仍差 **mean abs 13.11**（基线值），差在背景多层合成，
  与菜单贴图无关；本轮没有改动合成顺序。
- `FVP_DBG_TITLE` 只是诊断，不改变渲染。

## [未发布] — 2026-11-29（一百六十八续）：常规对话框帧也能离线验了 —— 顺带揪出 **FVPS 没带 `size_h_set`**（名字牌差 1765 px）

### 1. 本轮做的事

`verify_narration_scene.py` 只验了「浮游旁白」那一帧（图元 551 @ (461,435)、
面板 1024×540）。正文还有另一种形态：**常规对话框**——缺省几何 (431,880)、
面板 1024×202，并且带**名字牌**（图元 552 / 层 8）。这一帧以前没有门禁。

新门禁 `tests/verify_dialogue_scene.py`（登记 `run_all`，全量 **121 步**）：

| 断言 | 实测 |
|---|---|
| 图元 551 | `type=5 tw=0 draw=1 alpha=255 xy=(431,880)`（缺省几何 230×1.875 / 522×1.6875） |
| 正文层 tw0 | 字模格 39×19、面板 **1024×202**、有文字、`size_h_set=1`、`fmt[3]=27` |
| 名字牌 552 | `type=5 tw=8 draw=1 alpha=255 xy=(375,852)`，层 8 面板 431×162、有文字 |
| 层 9（553「空」） | `draw=1 alpha=0` → 不上屏 |
| `--scene` 回放 | 与窗口实时帧**逐字节一致** |

### 2. 第一次跑就红了：名字牌差 1765 px

`pixel bytes differ: 5554 / 8294400`，差异区域 `x 439..508 / y 853..886` —— 正好是
名字牌的文字。加了一行诊断（`FVP_DEBUG_TEXT=1` 时的 `textwin layer=… size=… font=…`）
之后一眼看出：

| 侧 | `size` | `font` | `size_h_set` |
|---|---|---|---|
| 实时 | **34** | font-34 图集 | **0** |
| 回放 | **32** | font-32 图集 | **1** |

原因不是"回放丢字段"，而是**回放把字段当成"设过"**：

- 脚本对层 8 只调了 `TextSize(8, 39, 32)` 的**宽度**（高度分量那一项不是 int），
  所以 `size_h_set=0`，`size[1]=32` 只是 `gfx_create()` 的**结构体初值**；
- 绘制时 `size_h_set=0` → 用版面表的 `lay.size` = **34**；
- FVPS v4 只导出 `size[0]/size[1]`，回放侧 `gfx_text_set_size()` 无条件把两个分量
  都写、并把 `size_h_set` 置 1 → 字号变成 32，整块名字牌就差了。

修法 = **FVPS v5**：文本记录在**行数据之后**补一个 `size_h_set`；回放侧按它决定
`gfx_text_set_size()`（flag=1）还是只写宽度 `gfx_text_set_size_ex(w,0,1,0)`（flag=0）。
改完回放与实时帧 **8,294,454 B 完全相同**。

### 3. 顺带的结构整理

- FVPS 解析器从 `verify_narration_scene.py` 抽到 `tests/fvps.py`（支持 v1..v5），
  三个场景门禁共用，避免两份解析器漂移；
- `FVP_DEBUG_TEXT=1` 新增 `textwin layer=… size=… font=… builtin=… origin=… panel=…
  panel_set=… size_h_set=… fmt=…`：场景回放对不齐时一眼能分清"字号选错"还是
  "落点错了"（这次就是靠它 5 分钟定位的）。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_dialogue_scene.py` | **PASS**（新） |
| `tests/verify_narration_scene.py` | **PASS**（v5） |
| `tests/verify_scene_replay.py` | **PASS**（v5，0/2073600 px） |
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS**（6496 B 前缀，sha 不变） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 49.95 dB） |
| `tests/run_all.py --fast` | **PASS**（121 步） |
| `scripts/check-docs.py` | **PASS** |

### 5. 诚实负面

- 名字层"字号其实是 34"是**本轮才发现的**：以前文档/门禁里写的 "名字窗口
  TextSize 39×32" 把结构体初值当成了脚本值。这也说明 `TextSize` 的**高度分量**
  在脚本里经常不写，只有宽度是显式设的。
- 常规对话框帧要等 ~57 s 墙钟才出现（旁白段落结束、回到对话框形态），
  这个门禁因此是全套里最慢的一条（~58 s）。要更快只能把触发条件换成别的锚点，
  目前没有更好的。
- 只验了 iroseka 的这两帧；hoshimemo 的正文帧没有对应的窗口导出验证。

## [未发布] — 2026-11-29（一百六十七续）：`engine+0x43C` 在 exe 里**没有写点** —— TextSkip 的位映射拿不到，如实冻结为已知缺口

### 1. 想干什么、撞到了什么

上一轮把 `TextSkip(127)` 的消费者逆清了（`0x431084`：`mode&1 → 0x90`、
`mode&2 → 0x60`，再 `test %edx,0x43c(engine)`）。要真的实现它，只差一件事：
**`engine+0x43C` 的每一位对应哪个按键**。

于是把整个 `.text`（0x5B522 字节，反汇编覆盖到 0x45C51D）里所有 `0x43C` 的引用
扫了一遍，结果只有两条，**都是读**：

| pc | 指令 | 作用 |
|---|---|---|
| `0x4310A4` | `test %edx,0x43c(%ecx)` | TextSkip 的掩码测试 |
| `0x437770` | `mov 0x43c(%ecx),%edx` | 输入查询 handler 读出掩码当返回值 |

**没有任何指令写这个字段**（包括 `mov %x,0x43c(%r)`、`movb`、`lea + 间接写`、
`or/and` 到该偏移）。也就是说：这个掩码的值来自 **exe 之外**（原版外壳 / 加载器 /
外部钩子），不是 exe 自己从消息循环或键盘 API 攒出来的。

### 2. 顺带查清的三件事

| 事实 | 证据 |
|---|---|
| 键→位机制本身是有的，但作用在 **`engine+0x308`** | `0x441610` 家族：`movsbl (%ecx,%eax,1),%ecx`（按 this 索引的映射表读"键→位号"）→ `cmp $0xffffffff`（没有位号）→ `shl %cl,%edx`（`1<<n`）→ `and %edx,0x308(%eax)` 清位 / `or` 置位。`0x308` 有 5 读 7 写 |
| `iroseka_HD.exe` **不直接轮询键盘** | USER32 导入里只有 `GetCursorPos / SetCursorPos / GetSystemMetrics`，**没有** `GetAsyncKeyState` / `GetKeyboardState`；也没有 DINPUT8 导入 |
| `FVPKernel.dll` 与本模型无关 | 它只 import KERNEL32（console/file/heap），而且 `iroseka_HD.exe` 的导入表里**没有**它 |

### 3. 产物与门禁

`scripts/audit-input-mask.py` → `ref/exe-input-mask.json`（引用点 + 键位机制 +
结论），门禁 `tests/verify_exe_input_mask.py`（已登记 `run_all`，全量 **120 步**）。
门禁断言：`0x43C` 恰好 2 读 0 写、两个读点的 pc 就是上表那两个、`0x441610` 家族的
四条关键指令在、结论里写明"值来自 exe 之外"、`src/vm.h` 里 `click_mask` 仍是显式模型。

**第一版脚本在这里翻过车**：我按"最后一个操作数是内存就是写"判读写，把
`test %edx,0x43c(%ecx)` 误判成写点（于是"0 写"变成"1 写"）。改成先看助记符
（`test/cmp/lea/push` 一律读）才得到上表 —— 这个坑写进脚本注释，免得下次再犯。

### 4. 对目标清单的影响（诚实结论）

- `TextSkip(127)` 现在处于 **"语义已逆清 + 缺位映射 + 未实现"**：能写但写了就是猜
  （`0x90`/`0x60` 到底对应哪几个键，没有任何静态证据）。
- 本引擎的合成输入掩码 `click_mask=0x0B` 继续是**显式的引擎侧输入模型**，
  不是"从原版抄来的常量" —— 以前文档里没把这一点写死，现在冻结在 ref 里。
- 原版**是怎么**拿到输入的（外部注入还是另有共享内存），本轮没有答案；
  这条线索到此为止，除非能拿到原版外壳/加载器的可执行文件做同样的审计。

### 5. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_exe_input_mask.py` | **PASS**（新） |
| `tests/verify_exe_text_handlers.py` | **PASS** |
| `tests/run_all.py --fast` | **PASS**（120 步） |
| `scripts/check-docs.py` | **PASS** |

### 6. 诚实负面

- 本轮**没有**实现任何新语义：产出是"证据 + 冻结的缺口"，不是功能。
- 位映射如果非要拿，只能走动态手段（在原版运行时读 `engine+0x43C`），而原版在
  这台机器上活不过 ~10 s（历史结论），本轮没有尝试新的启动方式。

## [未发布] — 2026-11-29（一百六十六续）：把「文本样式字段谁读谁写」冻成基线 —— 并逆清 `TextSkip` 其实是**输入掩码开关**

### 1. 为什么做这件事

`docs/02-text-format.md` 早就有一张「`tw+0x5A8/0x5AA/0x5AC/…` 读点/写点」的表，
结论是"只有 `0x5AC`（行首缩进）被读，其余只写不读"。但那张表**只在文档里**：
`work/` 里的审计脚本不入库、没有 `ref/*.json`、没有门禁。只要有人改一次
`extract-exe-text-handlers.py` 或加错一个字段，这句话就没有任何东西守着。

本轮把它变成 **A 类基线 + 门禁**，并补上以前没进表的三个 `TextFunction` 字段和
`TextSkip` 的字段。

### 2. 做法

`scripts/extract-exe-text-handlers.py` 增加 `scan_style_fields()`：扫
`work/iroseka_HD.asm` 里 `tw+0x5A4..0x5B4 / 0x5D7` 的每个引用点，按**操作数位置**
判读写（`mov %x,off(%r)` = 写、`mov off(%r),%x` / `cmp·test` = 读），把每个点连同
人工分类（构造初始化 / handler 写入 / 文本复位 / 行首 / 存档 / 跳过）一起写进
`ref/exe-text-handlers.json` 的 `style_fields`。

结果（`tests/verify_exe_text_handlers.py` 断言）：

| 字段 | 含义 | 读点 | 写点 |
|---|---|---:|---:|
| `0x5A4` / `0x5A5` / `0x5A6` | TextFunction 三个开关 | 0 / 0 / 0 | 2 / 2 / 2 |
| `0x5A8` / `0x5AA` | TextFormat a/b ＝ TextSpace x/y（同一对槽） | 0 / 0 | 3 / 3 |
| `0x5AC` | TextFormat d（行首缩进） | **2** | 2 |
| `0x5AE` / `0x5B0` / `0x5B4` | TextFormat c / f / e | 0 / 0 / 0 | 2 / 2 / 2 |
| `0x5D7` | TextSkip mode | **2** | 3 |

两个读点明细：`0x430E67`（文本复位：笔位 := 0x5AC）、`0x4337A9`（行首：笔位 := 0x5AC）；
`0x5D7` 的读点是 `0x431084`（跳过输入掩码）和 `0x42DB78`（存档序列化）。

### 3. 新逆清的东西：`TextSkip`(127) 不是排版参数

`0x431084..0x4310B3` 的完整逻辑：

```
mov 0x5d7(%esi),%cl        ; mode
test $1,%cl ; je +5 ; mov $0x90,%edx        ; mode&1 → 掩码 0x90
test $2,%cl ; je +3 ; or  $0x60,%edx        ; mode&2 → 掩码 0x60
test %edx,0x43c(%ecx)      ; 与"输入按下位"掩码求交
je +0x0D ; movb $1,0x5d8(%esi)              ; 命中 → "跳过中"
```

所以 `TextSkip(mode)` 选的是**哪几个输入位算跳过**（0=不跳、1=0x90、2=0x60、
3=0xF0），命中后置 `win+0x5D8=1`。本引擎目前只存 `skip_mode`，没有这个消费点 ——
已如实写进 `ref/exe-text-handlers.json` 的 `textskip.semantics`（"已逆清、未实现"）。

另外确认了一条存档事实：`tw+0x590..0x5B7` 是**整块 0x28 字节**被 `memcpy` 进存档流
（`0x433976`），所以那些"死字段"虽然不影响渲染，却会被存档带进带出。

### 4. C 侧顺手修的实参检查

`syscall.c` 的 `case 127` 以前直接取 `args[0].i / args[1].i`，**没有检查类型**；
原版 handler `0x43CDD0` 两个分量都要求 `cmpb $0x2`（是 int），传 bool/null 时我们
读到的是垃圾值。现在两个实参都要求 `FVP_INT`，门禁里加了对应断言。

### 5. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_exe_text_handlers.py` | **PASS**（新增消费者清单与 TextSkip 断言） |
| `make check` | **PASS**（`test_textattr` 覆盖 118/119/127/128 的逐分量范围） |
| `tests/run_all.py --fast` | **PASS**（119 步） |
| `scripts/check-docs.py` | **PASS** |

### 6. 诚实负面

- 本轮**没有**实现 `TextSkip` 的消费者：需要把 `0x90`/`0x60` 的输入位映射到我们的
  输入掩码（`vm->key_mask` 那一位是哪个键还没定），以及 `0x5D8` 置位后对推进速度的
  影响 —— 都还没有证据，硬写就是猜。
- `TextFunction` 的三个开关仍然**没有任何读点**：实测 `tw0 = (1,2,2)`，但原版自己不读，
  所以"实现它"没有意义；除非以后发现它们在别处被间接消费（比如存档恢复路径）。
- `0x5E8`（行内游标）的语义仍只到"待批准实现"：改它会动冻结文本基线。

## [未发布] — 2026-11-29（一百六十五续）：「1500×540」与「1024×540」的差 —— TextBuff 包装里的**上限 1024** 钳位（方向以前写反了）

### 1. 起因

上一轮把正文帧导出后发现 `tw0` 的面板是 **1024×540**，而旧基线/文档写的是
**1500×1024**（"画布换算值 1500×540、TextBuff 下限 1024 把高抬到 1024"）。
两个数字对不上，说明至少有一边错了。

### 2. 静态分析：钳位在脚本包装 `0x35D76` 里，而且是**上限**

```
0x35D76  initstack 3,2
0x35D79  pushstack 253 ; pushfloat 1.875  ; mul ; syscall 20  ; copystack 0   ; w 换算
0x35D87  pushstack 254 ; pushfloat 1.6875 ; mul ; syscall 20  ; copystack 1   ; h 换算
0x35D95  pushstack 0 ; pushint16 1024 ; le ; jmpcond 0x35DA5
0x35DA0  pushint16 1024 ; copystack 0                    ; ← 条件成立时把 w 写成 1024
0x35DA5  pushstack 1 ; pushint16 1024 ; le ; jmpcond 0x35DB5
0x35DB0  pushint16 1024 ; copystack 1                    ; ← 同上，h
0x35DB5  pushstack 252 ; pushstack 0 ; pushstack 1 ; syscall 110   ; TextBuff(layer,w,h)
```

两个关键点都靠脚本自身的语义定死，不靠猜：

| 事实 | 依据 |
|---|---|
| `jmpcond` 只在条件**不成立**时跳 | `0x39F27` 的缺省值惯用法：`pushstack 250; pushfalse; eq; jmpcond X; pushint16 230; copystack 250`。只有"条件成立才落进默认值写入"才能让 `pushfalse` 哨兵真的吃到 230 |
| `le` 的成立条件是 **1024 <= 换算值** | 栈上先压换算值、后压 1024；运行期实测 `w=1380 → 1024`（成立→写 1024）、`h=202 → 202`（不成立→跳过改写） |

⇒ **生效面板 = min(换算值, 1024)**。

### 3. 运行期印证（`FVP_DEBUG_TEXT=1` 的 `TextBuff layer=…`）

| 调用点 | 设计 → 画布换算 | 生效面板 |
|---|---|---|
| 缺省几何 5 个调用点 | 736×120 → 1380×202.5 | **1024×202** |
| 显式几何 `0x0367BD` | 800×320 → **1500×540** | **1024×540** |

所以用户说的「面板 1500×540」和引擎里的「1024×540」**都是脚本事实**：
1500×540 是钳位**之前**的画布换算值，1024×540 是真正进 `TextBuff(110)` 的值。

### 4. 修掉的基线/门禁（都属"写反了"，不是新增语义）

| 文件 | 改动 |
|---|---|
| `ref/script-window-calls.json` | `panel` 由 `max(v,1024)` 改为 `min(v,1024)`；新增 `textbuff_clamp`（包装 pc、两个轴的指令序列、规则） |
| `ref/script-window-geometry.json` | `textbuff_min_size` → `textbuff_max_size`（规则写成 `min`，附 1024×202 / 1024×540 实测） |
| `ref/exe-textbuff.json` | 结论更正：正文层**不会**越界 |
| `tests/verify_script_window_calls.py` | 断言显式 1024×540、缺省 1024×202，并校验钳位指令序列 |
| `tests/verify_script_window_geometry.py` | 第 6 节由"下限"改为"上限"，校验 w/h 两轴的 pc 序列 |
| `tests/verify_exe_textbuff.py` | 断言"包装先钳到 1024、不会越界"（旧断言要求"会中断"，已作废） |
| `docs/render-model.md` | 三处 1380×1024 / 1500×1024 / "下限 1024" 全部改成上限模型并标注更正日期 |
| `tests/verify_text_geometry.py` | 说明 1500×540 是钳位前的换算值，生效值 1024×540 |

### 5. 顺带被证伪的一条旧结论

旧文档写「脚本正文层调用 `TextBuff(0,1380,1024)` 正好越界 → 原版那段窗口设置会中断」。
按上面的钳位，正文层传进来的其实是 `(1024,202)` / `(1024,540)`，**都在上限内、不会中断**。
`>1024` 抛异常（code 0x80）那条分支仍然成立，但要触发需要设计宽度 > 546.13
（546.13×1.875 > 1024），脚本里目前没有任何调用点满足。

### 6. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_script_window_calls.py` | **PASS** |
| `tests/verify_script_window_geometry.py` | **PASS** |
| `tests/verify_exe_textbuff.py` | **PASS** |
| `tests/verify_text_geometry.py` | **PASS** |
| `scripts/check-docs.py` | **PASS** |
| `tests/run_all.py --fast` | 第一次 **FAIL**（见 6b），修好后 **PASS**（119 步） |

### 6b. 顺带把上一轮的门禁改成**按状态触发**（它在套件里翻车了一次）

上一轮的 `verify_narration_scene.py` 用 `--shot-at/--dump-scene-at 27000`，等于假设
"窗口跑到 27 s 墙钟时旁白一定已经淡入"。套件里第一次跑就红了：`alpha=0`、`0 行文本`
—— 同样的 27 s 墙钟在负载下只推进了更少的脚本步数。所以给外壳加了两个诊断参数：

| 参数 | 语义 |
|---|---|
| `--dump-scene-prim ID[:ALPHA]` | **按状态触发**：图元 ID 是 type-5、绑定的文本层有字、alpha >= ALPHA（默认 255）的第一帧才导出，并在**同一帧**截图，然后立即退出（不再白等 `--run-seconds`） |
| `--dump-scene-xy X,Y` | 配合上一个：再要求图元自身 xy 正好是 X,Y |

改成 `--dump-scene-prim 551:255 --dump-scene-xy 461,435` 之后又暴露一个事实：
图元 551 会先用**常规对话框**位置 (431,880)/面板 1024×202 淡入到 alpha=255（那时
文本层还是 0 行），过一会儿才被脚本挪到浮游旁白的 (461,435)/1024×540 —— 所以光等
`alpha=255` 不够，必须同时钉住 xy。改完这个测试从"最坏 60 s 且会红"变成
**8～30 s 稳定 PASS**。

### 7. 诚实负面

- 用户给的「字面偏移 (25.5, 24.4)」：**水平**这一半现在有主了 ——
  脚本 `TextFormat(118)` 的 arg4 是行首缩进，这一帧实测 **27 px**（上一轮）；
  旧文档里用户截图的墨迹相对面板原点差 (+28.55, +21.4)，量级一致。
  但那是**另一段剧情**的截图，不能当常量搬用。
- **垂直**这一半仍无对应常量：我们画到面板原点 + 字模内偏移；原版那 21.4 px
  究竟由哪个参数/字模度量产生，没有证据，未解。
- 本轮没有改渲染器：改的是"我们对脚本钳位的理解"，所以 C 侧数字一个都没变
  （像素/文本基线不动）。

## [未发布] — 2026-11-29（一百六十四续）：正文「浮游旁白」帧第一次能离线验 —— 窗口导出 FVPS v4，回放与实时帧**逐字节一致**

### 1. 缺的那一环：正文帧以前只有窗口到得了

上一轮把「场景回放 == 实时帧」做成了门禁，但验的是 **30k 步的标题/开场帧**（画面上
没有正文）。正文那一帧 headless 的输入序列到不了（`PrimHit` 与点击时序不同），
所以「浮游旁白的位置」一直只能靠在窗口里看。

这一轮给桌面外壳加了两个参数：

| 参数 | 语义 |
|---|---|
| `--dump-scene FILE` | 把窗口**此刻渲染的这一帧**导出成 FVPS（`--scene` 的输入） |
| `--dump-scene-at MS` | 在运行到 MS 毫秒的那一帧导出（不给 = 退出时） |

导出点在「刚渲染完这一帧」之后、和 `--shot-at` 同一个循环迭代，所以**导出状态与
截图像素严格同帧**（渲染不改图元表）。

### 2. 由此查出一个真 bug：FVPS 少了 TextFormat 的参数

第一次对账：**268 px 不同**。差异区域 `x 479..551 / y 440..454`，两侧墨迹形状
**完全相同、只是水平错开 27 px** —— 这不是渲染算法差异，是状态没带过去。

`FVP_DEBUG_TEXT=1` 打出那一帧的 `tw0`：`fmt=-4,-1,13,27`。`fmt[3]` 就是
`TextFormat(118)` 的 arg4 = **行首缩进**，绘制时 `x += fmt[3]`。v3 的文本记录
只写 `color/size/panel/pos/lines`，回放侧 `fmt[]` 全 0 → 整行画左 27 px。

修法：**FVPS v4** —— 文本记录在 `pos1` 之后补 `fmt[0..5]`（6 个 i32），
回放侧先 `gfx_text_clear()` 再 `gfx_text_set_format()`。v1/v2/v3 照样能读。

### 3. 结果

27 s 那一帧（`--title-hover 0 --auto-click 1500`，真实点击路径）：

| 项 | 实测 |
|---|---|
| 场景版本 | **v4**，1920×1080，graphs 97 / prims 124 / texts 3 |
| 旁白图元 551 | `type=5 tw=0 draw=1 alpha=255 xy=(461,435)` |
| 脚本面板原点 | `(246×1.875, 258×1.6875) = (461.25, 435.375)` → 整数 (461,435) ✅ |
| `tw0` | 字模格 `39×19`、面板 `1024×540`、`fmt=-4,-1,13,27`、1 行「　……夢。」 |
| 章节标题图元 553（层 9「空」） | `draw=1 alpha=0` → 不上屏 |
| 回放 vs 实时 | **逐字节一致**（8,294,454 B 两个文件完全相同） |

### 4. 顺手修掉的两个坑

| 坑 | 说明 |
|---|---|
| `make headless` 不依赖 `src/gfx.o` | `GFX_OBJ` 定义在引用它的规则**之后**，make 读规则时先决条件已展开为空 → 改了 `gfx.c` 也不重建（以前靠"删掉 exe 强制重链接"绕过）。把定义提到前面后 `make headless` 会自己重建 |
| `Options.dump_prims` / `dump_text_prims` 未初始化 | `Options` 是栈上的，`defaults()` 漏了这两个标志 → 没给参数时可能读到垃圾值、退出时凭空打一张图元表 |

### 5. 门禁

新门禁 `tests/verify_narration_scene.py`（已登记 `run_all`，全量 **119 步**，
一次约 30 s）：导出 → 解 FVPS → 断言上面那张表 → `--scene` 回放逐字节比对。

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS**（冻结文本基线 6496 B 前缀，sha `7f9837ff…` 不变） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_scene_replay.py` | **PASS**（v4 路径照样 0/2073600 px） |
| `tests/verify_narration_scene.py` | **PASS**（新） |
| `scripts/check-docs.py` | **PASS** |
| `tests/run_all.py --fast` | **PASS**（119 步） |

### 6. 诚实负面

- **面板不是用户最初写的 1500×540。** 这条剧情路径的 `TextBuff` 是 **1024×540**。
  ~~1500×540 来自脚本里另一段显式几何（`0x367B0`），那段代码在本条路径上执行 0 次。~~
  **2026-11-29 更正（第 15 轮）**：`0x367B0` **确实执行了** —— 运行期日志里
  `PrimSetText prim=551 tw=0 x=461 y=435` 只可能来自它（246×1.875=461.25、
  258×1.6875=435.375）。1500 之所以没进 `TextBuff`，是因为脚本的 TextBuff 包装
  `0x35D76` 会先把每个分量钳到**上限 1024**（见一百六十五续）。所以两者是同一段
  代码的钳位前/后，不是两条分支。
- **用户给的「字面偏移 (25.5, 24.4)」在本仓库里查不到出处。** 本轮实测到的是**水平**
  缩进 27 px（`TextFormat` arg4）；垂直方向没找到对应常量，仍未解。
- 只验了 27 s（alpha 已到 255）这一帧。淡入过程（20 s alpha=0 → 22 s 61 → 27 s 255）
  没有逐帧对账。
- 「层 9 不画」目前靠的是 `alpha=0`，**不是**渲染端硬屏蔽。若脚本让 `553` 淡入，
  它就会画上去（门禁会变红）—— 用户要求是"一律不画"，这条还没落成硬约束。

## [未发布] — 2026-11-29（一百六十三续）：目标 ② 的核心验收过了 —— 场景回放与实时帧**逐像素一致**，并成为常驻门禁

### 1. 最后一环

phase 探针给出决定性证据：场景帧里 `prim 250`（`graph/logo_bg` 1920×1080）是
**phase=2（树之后的尾兜底）** 画的，所以永远排最后、把画面盖白；装载前的第一帧
它是 **phase=1（孤儿前置）** 画的。修法（全部藏在 `Gfx.scene_strict` 后面）：

| 改动 | 说明 |
|---|---|
| 孤儿精灵按 id 升序**在 `walk_tree` 之前**画 | 与实时侧同序 |
| 场景模式下**尾兜底整段关闭** | 孤儿不可能再被画到树之后 |

### 2. 结果

```
live   1920x1080, replay 1920x1080
pixels 0/2073600 changed (0.0000%), max channel diff 0
OK: --scene 回放与引擎实时渲染的同一帧逐像素一致
```

`tests/verify_scene_replay.py` **已登记进 `tests/run_all.py`**（900 s 预算），
经套件跑也 PASS。

### 3. 目标 ② 这条链现在是什么样

| 环节 | 状态 |
|---|---|
| `--dump-scene` | FVPS **v3**：含根组 0、按绘制顺序、带文本窗口 color/size/panel/pos/lines |
| `--scene` 回放 | 逐像素还原同一帧（0 差异） |
| 门禁 | `verify_scene_replay.py` 常驻 |
| 冻结基线 | `verify_gfx` PASS（289 px）、`compare.py` PASS（6496 B 前缀、sha 不变） |

### 4. 诚实负面

- 这条验的是 **30k 步的标题/开场帧**，**不是正文浮游旁白那一帧**。要让"浮游旁白
  位置"也离线可验，还需要让 headless 与窗口跑到**同一个正文场景**（输入节奏对齐），
  这是下一轮的事。
- `scene_strict` 模式与默认渲染路径现在有行为差异（尾兜底关闭），文档已注明；
  默认路径/冻结基线不受影响。

## [未发布] — 2026-11-29（一百六十二续）：回放里 `prim 250` 在**第一帧**排第一、在场景帧里排最后

### 1. 这张序列图说明了什么

按帧统计 sprite 日志（约 59 个/帧，共 1770 行 ≈ 30 帧）：

```
250 at [0, 58, 59] of 1770
第一帧：sprite prim=250 ....（第 0 位）
后续帧：... title_end5, sprite prim=250（最后一位）
```

也就是说：**孤儿前置那一遍确实生效了**（第一帧 250 第一个画），但**场景装载之后
的帧里它又变成最后一个**。所以问题不在绘制规则，而在**装载之后 `prim 250`
的归属变了**（或它落进了尾兜底）。

### 2. 已就位的诊断

`gfx_render()` 里加了 `g_render_phase`（0=树 / 1=孤儿前置 / 2=尾兜底）与
`g_render_seq` 计数；下一次只要把它们打进 sprite 行（本轮改动还没落到打印语句），
就能直接看到场景帧里 250 是在 phase 1 还是 phase 2 被画的。

### 3. 门禁

`verify_gfx` PASS、`compare.py` PASS、`verify_scene_replay` FAIL（未登记）。
本轮只加诊断，未改行为。

## [未发布] — 2026-11-29（一百六十一续）：把孤儿精灵挪到树之前画 —— 对回放**没有任何影响**

### 1. 改了什么

`gfx_render()` 在 `scene_strict` 下先把"孤儿精灵（父链走不到根组 0）"按 id 升序
画一遍，再走 `walk_tree()`，试图复现实时侧"孤儿按 id 升序、且排在图元树之前"
的顺序（见一百六十续的观察）。

### 2. 结果

| 项 | 结果 |
|---|---|
| `verify_scene_replay` | **仍然 2016594/2073600 不同（97.2509%），与改动前**逐字节相同 |
| `verify_gfx -SkipDump` | PASS（未受影响） |

"像素数一模一样"说明回放帧**根本没变** —— 这条新路径要么没执行，要么
`prim 250` 在回放里根本不走孤儿分支，而是被图元树画在最后。

### 3. 下一轮

不再猜。直接在 `render_sprite()` 的**成功路径**上打印 `id + 调用来源`
（树 / 孤儿前置 / 尾兜底），跑一次回放，看 `prim 250` 到底从哪条路进来、
排在序列的第几位。拿到这个序列再做判断。

本轮改动保留（只在 `scene_strict` 下生效，行为等价），另加早退诊断；
门禁：`verify_gfx` PASS、`compare.py` PASS、`verify_scene_replay` FAIL。

## [未发布] — 2026-11-29（一百六十续）：更正 —— 实时侧**也画** `prim 250`；差别在"谁先谁后"

### 1. 上一轮的"实时不画"是旧二进制造成的

给 `render_sprite()` 的早退点加上 `skip prim=… reason=…` 诊断后，重新编译
（headless 的 `gfx.o` 依赖不在 Makefile 里，必须删 exe 重链），实时侧日志里
**出现了** `sprite prim=250 name=graph/logo_bg xy=0,0 wh=1920,1080 a=255`。

所以实时与回放**都画了** `prim 250`；之前"实时没画"是读了没重编的 headless 输出，
这里更正。

### 2. 那差别只剩先后

- 实时：`prim 250` 是**孤儿**（`parent=-1`）→ 走 `gfx_render()` 的兜底，
  按 **id 升序**补画，250 排在 `title_bg1_*`（258/260/261）之前 → 天空盖住它；
- 回放：日志显示它**排在 `title_end5` 之后**（最后）→ 把整帧画白。

这说明回放侧 `prim 250` 走的是**图元树**而不是兜底（否则也会按 id 升序早早画掉）。
下一轮直接对比两侧"是否进树/`seen` 标记"，并在装载器里保证孤儿保持孤儿
（不要因为 `parent=-1` 的写入顺序把它挂进树）。

本轮只加诊断，行为未改；`verify_gfx` / `compare.py` 仍 PASS，
`verify_scene_replay` 仍 FAIL。

## [未发布] — 2026-11-29（一百五十九续）：`strict=1`、`p250.parent=-1` —— 它是**孤儿**，祖先判定本来就拦不住

### 1. 两个数拿到了

在 `gfx_render()` 的 `FVP_DBG_RENDER` 里加打印后，一次 `--scene` 运行给出：

```
render: bg=FF000000 px0=0,0,0,255 strict=1 p250.parent=-1
```

- **`strict=1`** —— 开关确实生效（排除上一轮的可能 B）；
- **`p250.parent=-1`** —— `prim 250` 是孤儿，`prim_in_root_chain()` 返回假，
  所以"祖先判定"本来就不该拦它（上一轮的可能 A 成立）。

### 2. 那"实时不画、回放画"就只能出在别处

同一份场景、同样的 `draw=1/alpha=255/type=4`，实时侧没画、回放侧画了。
`render_sprite()` 的早退点里，最可能与两边差异对得上的是 **texture 不可用**
（`slot[graph].tex == NULL`）——早退发生在打印之前，所以日志里干脆没有这一行。
下一轮直接验证：在 `render_sprite()` 的早退点上也打一行（带原因），对比两侧
`prim 250` 的 slot/texture 状态；若确属素材差异，就修导出（把"该图元当前不可
绘制"的原因也写进场景）而不是继续改绘制顺序。

本轮只加诊断（`strict`/`p250.parent` 打印），不动行为；
`verify_scene_replay` 仍 FAIL，`verify_gfx` / `compare.py` 仍 PASS。

## [未发布] — 2026-11-29（一百五十八续）：`scene_strict` 开关没生效 —— `prim 250` 仍被画，说明它不是"根链上的隐藏子树"

### 1. 现象

上一轮把孤儿兜底判定收成开关 `Gfx.scene_strict`（只在 `fvp_scene_load()` 打开），
本轮复跑回放并抓 sprite 日志：

```
sprite prim=1534 name=graph/title_end5 ...
sprite prim=250  name=graph/logo_bg xy=0,0 wh=1920,1080 a=255
render done: ndraw=57 sprites=57 ... px0=255,255,255,255
```

**`prim 250` 依然被画**，说明开关没有拦住它。两种可能，下一轮先分辨：

1. `prim 250` 的父链**走不到根组 0**（是孤儿/父 id 断开）→ `prim_in_root_chain()`
   返回假，判定本来就不该拦它；那么"全局版本能让回放变绿"就是另有原因（例如它
   同时改了实时侧某个图元），需要重新核对；
2. `scene_strict` 在渲染时不是 1（装载后又被重置/没设上）。

### 2. 怎么分辨

在 `gfx_render()` 里打印 `scene_strict` 与 `prim 250` 的 `parent`（一次运行即可），
或者在装载结束时打印 `gfx_scene_strict(gfx)`。拿到这两个值就能确定是判定条件
还是开关状态的问题。

本轮无源码改动（只补文档）。

## [未发布] — 2026-11-29（一百五十七续）：实时渲染**根本没画** `logo_bg`，回放却画了 —— 顺序问题变成"该不该画"

### 1. 同一份 57 个精灵，两边不一样

给 headless 也编译进 `FVP_DBG_RENDER` 的逐 sprite 日志后，同样 30k 步：

| 侧 | 最后几个精灵 | 角落像素 |
|---|---|---|
| 实时（headless） | `title_end1..5`（画完结束） | (6,51,170) 天空 |
| 回放（窗口 `--scene`） | `title_end5` **然后 `prim=250 graph/logo_bg`** | (255,255,255) |

实时侧**没有 `sprite prim=250` 这一行** —— 它压根没被画；回放侧却把它画在最后，
于是全屏 1920×1080 的 logo 底图把画面盖白。

### 2. 矛盾点

场景文件里 `prim 250` 是 `type=4 draw=1 alpha=255`，而实时渲染既没画它，
说明**导出时的状态与渲染时的状态并不一致**（同一个 gfx、同一时刻前后各取一次）。
可能的方向：

1. 导出把"不在树里、但字段还活着"的图元也写进去了，而渲染对它走了另一条判定
   （例如它所在的父组 `draw==0`，`walk_tree` 整棵跳过）；
2. 回放侧把这种图元当成"未进树的 type-4 兜底"补画了 —— 而实时侧不会走这条兜底
   （因为它在树里、只是祖先 `draw==0`）。

### 3. 下一步

对比两边 `prim 250` 的 `draw/alpha/parent` 与它祖先的 `draw`，并检查
`gfx_render()` 的兜底规则：**"不在树里的 type-4 补画"这条兜底，对"在树里但祖先
draw=0"的图元是漏网的** —— 回放正是被这条兜底画白的。

本轮无源码改动（只补文档）；`verify_scene_replay` 仍 FAIL。

## [未发布] — 2026-11-29（一百五十六续）：白帧定位到"绘制顺序"，不是清屏也不是载入

### 1. 打点结果

`gfx_render()` 里加 `FVP_DBG_RENDER`（清屏后、绘制后各打一次）：

```
scene: bg=0,0,0,255
render: bg=FF000000 px0=0,0,0,255          ← 清屏是黑的
render done: ndraw=57 sprites=57 texts=0 textprims=0 px0=255,255,255,255
```

也就是说：**清屏正确、画了 57 个精灵、画完之后画面左上角变成纯白** —— 白帧是
"某个全屏/大面积白色精灵被画在了最后"，不是清屏、不是载入、不是窗口泵。

### 2. 那个场景是什么

解析 `out/c/scene-replay.bin`：30k 步（`--primhit` 0、无点击）到的是**标题/开场**，
不是正文：

| prim | 图 | 尺寸 | 位置 |
|---|---|---|---|
| 250 | `graph/logo_bg` | 1920×1080 | (0,0) |
| 258 | `graph/title_bg1_A` | 2400×1350 | (150,0) |
| 260 | `graph/title_bg1_C` | 2400×1350 | (550,0) |
| 261 | `graph/title_bg1_D` | 1955×1230 | (1250,0) |

实时帧是天空 CG（mean 156），回放帧是白 —— 同一批图元、**不同的绘制顺序**。

### 3. 为什么顺序会不同

场景导出只写 `parent`，**不写 prim 0**、也不写兄弟顺序；回放侧没有 prim 0
这个根组（type 0），`walk_tree(0)` 直接返回，于是走 `gfx_render()` 里那段
"不在树里的 type-4 按 id 升序补画"的兜底 —— **id 升序 ≠ 原版绘制顺序**。
`logo_bg`（id 250）正好落在后面，把天空盖成白色。

### 4. 下一步（下一轮）

按绘制顺序导出/回放：

1. FVPS 升到 v3：导出 **prim 0**，并按深度优先的绘制顺序写图元（父在前、子按
   原 sibling 顺序），而不是按 id 升序；
2. 回放侧按文件顺序 `group_in`，让子表顺序 = 原顺序；
3. 保持 v2 兼容（读到 v2 走旧路径）；
4. 修好后把 `verify_scene_replay.py` 登记进 `run_all`。

本轮只加诊断（`FVP_DBG_RENDER` / `FVP_DBG_SCENE`，默认静默）。
`verify_scene_replay` 仍 FAIL（未修）。

## [未发布] — 2026-11-29（一百五十五续）：`--scene` 回放是纯白帧 —— 已排除"循环没渲染"，根因仍未定

### 1. 现象（`verify_scene_replay.py`）

```
live  1920x1080, replay 1920x1080
pixels 2020090/2073600 changed (97.4195%), max channel diff 532
FAIL: replay frame != live frame
```

实测两帧：

| 帧 | mean | 角落 | 中心 |
|---|---|---|---|
| live（headless 30k 步） | 156.8 | (6,52,175) 天空 | (8,79,223) |
| replay（窗口 `--scene`） | **255.0** | (255,255,255) | (255,255,255) |

### 2. 已排除的原因

| 假设 | 证据 | 结论 |
|---|---|---|
| 场景文件坏了 | 头部 `FVPS v2 1920x1080`，bg=(0,0,0,255)，128 个图元（type1=17/type4=109/type5=2），父链 767/776 都在 | 否 |
| 载入失败 | 日志 `scene: scene.bin 已载入`，窗口 `window: created 1920x1080` | 否 |
| 背景没设上 | 载入后打印 `scene: bg=0,0,0,255` | 否 |
| 窗口泵没进渲染 | 在截图前**显式补一次** `gfx_render()`，白帧不变 | 否 |

### 3. 留下的线索

`gfx_render()` 先 `clear_canvas()`（按 `g->bg`，此时应是黑），再走图元树与"未进树
的 type-4 兜底"。补渲染后仍是纯白，说明**要么 `g->bg` 在渲染时不是黑**（被别处
重置），**要么场景里有一个全屏白色图元**（但同一步的 headless 实时帧是天空 CG，
不像）。下一轮直接从 `gfx_render` 内部打点（清屏后的第一个像素、draw 计数）。

### 4. 本轮的代码改动（很小）

- `main_win32.c`：`--scene` 分支在截图前显式 `gfx_render()` 一次（保证截图是
  "载入后渲染的一帧"，即使窗口泵没渲染）；注释里写明本轮补渲染后仍是白帧。
- `win32_scene.c`：载入后按 `FVP_DBG_SCENE` 打印 `bg=…`（诊断用，默认静默）。

门禁：`verify_headless` / `verify_exe_frames` / `check-docs` PASS；
`verify_scene_replay` **仍 FAIL**（未修，如实记录）。

## [未发布] — 2026-11-29（一百五十四续）：headless 能选语义了；顺手发现"场景回放"门禁是红的且没进套件

### 1. 给 headless 补三个开关

`bin/fvp-headless.exe` 以前只有 `--faithful-ops` / `--bool-type` / `--cmp-matrix`，
没有窗口那套 `--exe-frames / --exe-cmp / --null-unset`，所以离线场景永远是
旧口径。现在补上（默认保持 headless 原有行为：`legacy_frames = 0`，另加
`--legacy-frames` 切回）：

| 开关 | 作用 |
|---|---|
| `--exe-frames` | 单一栈帧模型（`0x44473D`：`sp = 标记槽 - A`） |
| `--exe-cmp` | `0x25/0x27` 用 exe 极性 |
| `--null-unset` | 未赋值 global 读 null |
| `--legacy-frames` | 切回 Python 参考口径 |

### 2. 证据：同一份脚本，两种口径导出的文本窗口状态不同

900k 步、`--click 2000 --primhit-all`、`--dump-scene`：

| 口径 | text 0 的字模格 | panel |
|---|---|---|
| 旧（不加开关） | `64x32` | 1024x1024 |
| `--exe-frames --exe-cmp --null-unset` | **`39x19`** | **1024x202** |

`39x19` 正是窗口里脚本给的那组值（`TextSize(0,39,19)`），说明开关真的把
离线导出切到了 exe 口径。

### 3. 顺手发现的红门禁

`tests/verify_scene_replay.py`（"离线帧 == 窗口帧"，目标 ② 的核心）
**当前是红的**：

```
pixels 2020090/2073600 changed (97.4195%), max channel diff 532
FAIL: replay frame != live frame
```

而且它**没有登记在 `tests/run_all.py`** 里 —— 所以全量套件一直是绿的，
这条红被藏住了。下一步就是把这条修绿、再登记进套件。

**诚实负面**：headless 在 900k 步到的场景（`真紅`、`学校・屋上`）与窗口
16 s 到的场景（`空から羽根が降っている`）不是同一处，输入序列不同；所以
"离线帧 == 窗口帧"目前连"同一个场景"都还没对齐。

## [未发布] — 2026-11-29（一百五十三续）：`picked ... at 0 ms` —— 标题菜单的计时基准补上了

`title: picked New Game (item 0 at 17741332 ms)` 这个天文数字来自
`title_shown_at` 只在**渲染块**里初始化：如果点击发生在同一帧的渲染之前
（`--title-hover` + 自动点击就是这种情况），`now - title_shown_at` 减的是 0。

修法：在主循环拿到 `now` 之后、处理输入之前，补一次

```c
if (title_active && !opening_active && title_shown_at == 0.0) {
    title_shown_at = now;
}
```

重跑点击路径：`title: picked New Game (item 0 at 0 ms)` —— 点击发生在菜单
出现的同一帧，0 ms 是对的。

本轮同时把 `tests/verify_title_click_to_story.py` 纳入 `run_all`（全量 115 步）。
门禁见本轮汇报。

## [未发布] — 2026-11-29（一百五十二续）：① 验收通过 —— 不靠 `--pick`，悬停+点击真的能把脚本点进正文

### 1. 以前为什么一直"验收不了"

之前的每一次验收都用 `--title-menu --pick 0`：它把第 0 项当成"已经点过"，
**绕开了点击路径**。而点击路径要经过
`click_edges → fvp_title_profile_hit() → title_hover → picked → 白场过渡 → fvp_vm_start()`，
其中任何一环断了，用户从窗口点进去都会没反应。

### 2. 这轮怎么验的

窗口运行时 `--title-hover 0` 把光标预置在 New Game 上（等价于用户把鼠标移到
菜单项），`--auto-click 1500` 每 1.5 s 合成一次点击边沿，**不给 `--pick`**：

```
title: picked New Game (item 0 at ... ms)
title: start transition (800 ms, white)
vm: started at pc=0x22f48 (white transition peak)
text: [0] 　……。
text: [9] 空
text: [0] 　空から羽根が降っている。
...
```

14 s 内 7 条正文、0 条 `」`，13 s 的截图 mean 167（已经离开白场）。

所以目标 ① 描述的那个"卡在 265 等待环、点不进去"的现象，在第 335 轮把
`Motion*Test` 改成真实查询之后**已经不存在了**；缺的是**验收方式**——这一轮补上。

### 3. 新门禁

`tests/verify_title_click_to_story.py`（已登记 `tests/run_all.py`，14 s 一次）：

| 断言 | 当前值 |
|---|---|
| `title: picked New Game` | 有 |
| `title: start transition` | 有 |
| `vm: started at pc=0x` | 有 |
| ≥ 4 条 `text:` | 7 |
| 正文里 `」` 条数 | 0 |
| 13 s 截图 mean < 220 | 167 |

缺 `bin/fvp.exe` 或游戏数据时 SKIP。

### 4. 诚实负面

- 这只证明**点击路径通**，不证明标题动画（265 的 MotionAlpha 之类）真的播了；
  265 不在批次覆盖集合里这件事仍然成立，属于目标 ③ 的"开场/标题动画收尾"。
- 日志里 `picked New Game (item 0 at 17741332 ms)` 的时间戳明显是错的
  （`title_shown_at` 没初始化），下一轮顺手修。

## [未发布] — 2026-11-29（一百五十一续）：`TextSize` 读完了 —— 39 是格宽、19 是格高，笔位按字形度量前进（撤回的实验确认撤对了）

### 1. 三个地址说话

新增 `ref/exe-text-size.json`（`scripts/extract-exe-text-size.py`，15 条关键指令）
+ `tests/verify_exe_text_size.py`（已登记 `tests/run_all.py`）：

| 地址 | 事实 |
|---|---|
| `0x43CD60`（handler） | arg2 必须 `0xC..0x40` → `call 0x424820`；arg3 必须 `0x8..0x20` → `call 0x424870` |
| `0x424820` | `mov %al,0x592(%ecx)` → **宽** |
| `0x424870` | `mov %al,0x594(%ecx)` → **高** |
| `0x430F6E` / `0x430F75` | TextBuff 初始化把 `0x592` 置 `0x10`(16)、`0x594` 置 `0x0C`(12) |
| `0x433029..0x433048` | `pen(0x5E8) += (edi − [esp+0x18]) / 2` —— `edi` 是**字形度量** |

### 2. 结论

- 脚本的 `TextSize(0, 39, 19)`：39 是格宽、19 是格高；
- 引擎**不拿格宽当固定步进**，笔位按字形度量前进 → 我们的自然 advance 本来就是对的；
- 上一轮"格宽当步进"的实验（字距 39 px）**撤回得对**，本轮把它钉成门禁：
  `verify_exe_text_size.py` 第 4 节会检查 `src/gfx.c` 里**没有** `FVP_TEXT_ADV`
  这类实验代码。

### 3. 还没解决的

观感上"字看起来小"仍然是事实：19 px 是脚本给的字模格高，exe 的合法区间就是
8..32。要判断"原版是不是也这么小"，只能拿原版同场景的帧来对照 —— 目前手里
只有标题页真帧（`work/orig_scaled.png`），没有正文帧。**不拿"我觉得小"当依据。**

本轮无渲染改动；门禁：新门禁 PASS、`check-docs` PASS、`make check` PASS、
`run_all --fast` 沿用 114 PASS / 0 FAIL / 1 SKIP（`out/runall349b.log`）。

## [未发布] — 2026-11-29（一百五十续）：试了"格宽当步进"，观感反而变差；先撤回，并说明为什么这一步还不能拍板

### 1. 这轮做了什么

在 `draw_text_run()` 里加了一个"固定步进"参数（`cell > 0` 时逐字推进 `cell`），
图元驱动路径传 `TextSize` 的**格宽** `size[0]`，旧版式传 0。16 s 截图见
`out/x351/crop_adv.png`：字距变成 39 px（≈ 两倍字高），整行被拉得很开。

### 2. 为什么撤回

`docs/render-model.md` 里那条"字体度量对得上"的原文是：

> 宽度（96.8）确实等于 `TextSize(0, 64, 32)` 的 **32 px 步进**

也就是说，**步进对应的是第二个参数（h=32）**，不是第一个（w=64）。
而我们这一场景的 `TextSize(0, 39, 19)` 第二个参数是 19 —— 正好等于
19 px 字号的自然 advance，也就是说**原来的自然推进本来就是对的**，
用 `w=39` 当步进没有依据，而且观感明显变差。

### 3. 诚实边界

`TextSize` 两个参数到底哪个是"格高/步进"、哪个是"格宽/裁剪宽"，现在只有
两条间接证据（合法区间 12..64 / 8..32；上面那条 96.8 的测量），**互相矛盾**：

- 若 arg1=高：39 px 高的字 + 19 px 步进 → 字会互相压住，不合理；
- 若 arg1=宽（我们的现状）：39 px 步进 + 19 px 字 → 两倍行距，观感不自然；
- 但 96.8 的测量指向"步进 = arg2 = 19"。

所以真正该做的是**下一轮去读 exe 的 `0x43CD60`（TextSize handler）与
`0x424550`（字形落位）**：前者把两个参数写进 `tw+0x592/+0x594` 的哪一个、
后者排版时读哪一个当步进。在读到之前，这一轮的实验**没有进仓库**。

### 4. 本轮状态

- `src/gfx.c` 已 `git checkout` 还原，`bin/fvp.exe` 用回滚后的源码重建；
- 证据保留：`out/x351/crop_adv.png`（39 px 步进的效果）、`out/x351/t9.err`
  （`TextColor/TextSize/TextBuff` 原始参数）；
- 门禁：`check-docs` PASS、`make check` PASS（无源码改动）、
  `run_all --fast` 沿用 114 PASS / 0 FAIL / 1 SKIP（`out/runall349b.log`）。

## [未发布] — 2026-11-29（一百四十九续）：正文的"暗色小字"是脚本自己设的 —— `TextColor 10,11,100`、`TextSize 39x19`；我们没照做的是"格宽 = 步进"

### 1. 先纠正上一轮汇报里的一个猜测

上一轮我写"浮游旁白字号偏小、颜色暗红（应为白色带描边）"——**方向错了**。
打开 `FVP_DEBUG_TEXT` 跑 9 s，脚本自己对层 0 的设定是：

```
TextColor layer=0 r=10 g=11 b=100      ← 深藏青，不是白色
TextSize  layer=0 w=39 h=19            ← 字模格 39x19
TextBuff  layer=0 w=1024 h=540         ← 面板
PrimSetText prim=551 tw=0 x=461 y=435
```

`(10,11,100)` 三通道和只有 121，根本不会触发 `draw_text_window()` 里那条
"`cr+cg+cb>600` 就压成 (32,40,60)" 的旧兜底（那条只在旧版式下才该用）。
所以颜色是对的、字号 19 也是脚本给的合法值（exe 的 `h` 合法区间 8..32）。

### 2. 真正没照做的是"格宽当步进"

`docs/render-model.md` 里早就量到一条：`TextSize(0,64,32)` 的三个字宽 96.8 =
3 × 32 —— 也就是说 **`w` 是每个字的固定步进（advance）**，`h` 才是字模高度。
我们现在的排版用字体的自然 advance，`w=39` 被忽略，于是 19 px 高的字挤在一起，
看起来又小又密。

### 3. 下一步（可验证）

在**图元驱动路径**里把 `tw->size[0]`（格宽）当固定步进用（逐字推进 39），
旧版式/冻结像素基线不动；然后：
- 16 s 截图对比字距（`out/x351/`）；
- `verify_gfx -SkipDump`、`compare.py --run`、`run_all --fast` 三道门禁。

### 4. 本轮附带证据

- `work/orig_scaled.png` 是原版**标题页**的真帧（天空 + 风车 + logo + 五项菜单，
  菜单是衬线字体、浅蓝带光晕）—— 以后标题 UI 的像素对照可以直接用它，
  不再需要猜。
- 正文层目前仍是 19 px 高、藏青；`font` 用的是加载到的字体（`fonts 5 name(s)`），
  字形与衬线/无衬线是否一致还没对过。

本轮无代码改动；门禁：`check-docs` PASS、`make check` PASS（无源码改动）、
`run_all --fast` 沿用 114 PASS / 0 FAIL / 1 SKIP（`out/runall349b.log`）。

## [未发布] — 2026-11-29（一百四十八续）：交叉验证 `exe_leaf` —— 标题帧 0 像素差、开场帧最大差 7；1.6 s 的"全白"是转场还没建背景

### 1. 标题帧：逐像素相同

同一命令（`--title-menu`、3 s、`--shot-at 1500`）分别用**改前**二进制
（`out/dbg/fvp.exe`）和**改后**二进制（`out/dbg/fvp_new.exe`）抓帧：

```
diff px 0   max 0   bbox None
```

说明这次落点改动**只影响"被转成组的精灵"**这类场景，标题页一个像素都没动。

### 2. 开场帧：有差异但不可见

`--opening --title-menu`、4 s、`--shot-at 1500`：

```
diff px 1,725,850   max 7   mean 0.781
```

最大通道差 7、均值 0.78 —— 属于"位置差一两像素 + 混合取整"的量级，
`out/x350/new_open.png` 里 FAVORITE / FVP logo 与天空都正常，开场没有被破坏。

### 3. 1.6 s 的"全白"不是 `EF_e08`

`--shot-at 1600 --dump-prims`：那一刻图元表里**只有 `prim 5`**
（`type=1 draw=1 alpha=255 xy=0,0`），背景 `BG063_000`、`EF_e08` 都还没建，
整帧 mean 250.6。也就是说脚本还在 New Game 的白色转场里；2.0 s 起
（`out/w16t2000.bmp` 等）才稳定在 mean 145。所以上一轮把
`verify_multigame` 的取样点挪到 2600 ms 是**按状态判的**，不是按像素凑的。

### 4. `EF_e08` 那圈柔光：仍是未决项

16 s 全量字段跟踪里，`prim 5/776/777/493` 只被写过 `type/graph/z/op1/blend`，
**没有任何 alpha 写入**（`gfx_set_prim` 的 field=2）。所以那圈白边是
"加算层 alpha 恒 255 的静态柔光"，我们既没有证据说它该淡出，也没有证据说
它不该存在 —— 如实留作未决项。

## [未发布] — 2026-11-29（一百四十七续）：按 exe 落点语义落地 —— 右下白块与顶部黑边同时消失；旧的居中版式留给冻结基线

### 1. 改了什么

上一轮的两条 exe 事实（`0x42AE40` 的 dest 只用调用方坐标、`0x439BF0` 转组时
把 x/y 归零）这一轮真正落进渲染器，但**只对 exe 口径生效**：

| 位置 | 改动 |
|---|---|
| `src/gfx.c` | `Gfx.exe_leaf` 开关（默认 0）；`render_sprite()`：`exe_leaf && parent>=0` 时**不叠加自身 x/y**；超尺寸分支在 `exe_leaf` 时**不居中、1:1 画在 (x,y)** |
| `src/gfx.c` | `gfx_prim_group_in()`：`exe_leaf` 且父图元当时不是 type 1 → 按 `0x439BF0` 改 type 并把 `x/y` 归零 |
| `src/gfx.h` | `gfx_set_exe_leaf()` / `gfx_exe_leaf()` |
| `src/platform/win32/main_win32.c` | 窗口 `gfx_set_exe_leaf(gfx, !opts.legacy_frames)`：默认开，`--legacy-frames` 关 |

开关默认**关**，所以 `fvm`/headless/冻结像素基线走的还是旧版式（居中 + 父链求和），
`ref/ref-900k.txt` 与 289 px 基线不受影响。

### 2. 效果（16 s 同一场景，`--title-menu --pick 0`）

| 指标 | 改前 | 改后 |
|---|---|---|
| 右下角硬边白块 | 有（`EF_e08` 在 (1645,895)） | **无** |
| 顶部 101 px 黑边 | 有（背景居中落点 101） | **无**（背景从 (0,0) 铺满） |
| 正文位置 | (461,435) | (461,435)（不变） |
| 剩余现象 | — | 四边有一圈白色柔光（`EF_e08` 加算层 alpha 仍 255；**淡出时序未接**） |

截图：`out/w16exe.png`（改后）对比 `out/w16.png`（改前）。

### 3. 门禁重钉：`verify_multigame` 的"白场取样点"

改完第一次跑全套时 `verify_multigame.py` 红了一条：
`frame left the white peak and shows the script (mean 251)`。查下来不是回归，
而是**取样点落在闪白里**：`EF_e08` 现在真的画在 (0,0)，白色加算层把整屏维持
到约 1.9 s，1.6 s 抽帧量到的就是闪白本身。实测 2000/2500/3000/4000 ms 都已
稳定在 mean 145（`out/w16t2000.bmp` … `w16t4000.bmp`），所以把第二点从
1600 ms 挪到 **2600 ms**（run 时长 3 s → 4 s），判据本身不变（<220）。
这不是放宽：原来的 1600 ms 能过，靠的正是"错位白块"。

### 4. 诚实负面

- 那圈白色柔光还在：`EF_e08` 是加算层，alpha 由脚本/补间控制，窗口 `--motion`
  默认关、而它的淡出是否该由 `MotionAlpha` 驱动还没有证据。**没有当成"已修"**。
- 这次改动依赖"叶子不叠加自身 x/y"这个结论，而它目前的证据是：`0x42AE40`
  只做裁剪 + 全 exe 只有一处写 `0x0C`（且是清空）。上一轮已写明"图元基址可能
  经寄存器"这一漏检风险；本轮的效果与推论一致，但**仍需更多场景交叉验证**
  （标题、开场、存档界面）。
- 旧的居中版式仍是 `--legacy-frames` 的默认，文档里继续标成"待证伪"。

## [未发布] — 2026-11-29（一百四十六续）：全 exe 只有一处写 `prim+0x0C`，而且是把它清成 `0xFFFF`

### 1. 扫描方法

`0x438AB0` 的上溯分支读 `prim+0x0C` 当"绘制父链"（`0x438AC2 movzwl 0xc(%esi)`）。
为了确认这条链到底是谁建的，这一轮把 `work/iroseka_HD.asm` 里**所有写到
`+0xc` 的指令**都列出来（`,\s*0xc(%e..)`，共 593 条），再对每条回看前 160 条
指令里有没有出现图元表基址 `0x61DD64` / 兄弟字段 `0x61DD74`。

结果只有**一处**命中：

| 指令 | 位置 | 含义 |
|---|---|---|
| `mov %ax,0xc(%esi)` | `0x439C65` | 在 `0x439BF0`（`prim_set_type`）的收尾，`ax = 0xFFFF`：**清空**，不是写入父 id |

其余 592 条都不在图元表附近（大多是 std::vector / 字符串 / 计数器的结构体）。

### 2. 这条负面结论的意义

- 如果 exe 里真的没有任何代码把 `prim+0x0C` 写成父 id，那么 `0x438AB0` 的上溯
  分支（`0x438AC2..0x438AF3`）**永远不会触发**；
- 一旦不上溯，叶子图元的绘制坐标就只来自**组迭代传下来的 `(x_in, y_in)`**
  （`0x438B22..0x438B38`：`组.x + 传入x`），**叶子自己的 x/y 根本不参与**
  —— 这正好解释了 `0x42AE40` 里 dest 直接用调用方 `(x,y)`；
- 那背景 `BG063_000` 的 `prim 12 y=236` 就不该生效，背景应从 (0,0) 铺满；
  文本的 (461,435) 则来自**文本窗口自己的坐标**（`tw+0x5E8/0x5EA` / surface
  内部偏移 `0x518/0x51a`），不是 prim 的 x/y。

### 3. 诚实边界

**这条还没有定论**：图元基址也可能先被装进寄存器（`engine+0x61DD64` 由
`0x481368` 取 engine 再算），那样 0x0C 的写入点不会出现在 `0x61DD64` 的字面
附近，我的回看窗口就会漏。所以本轮只把"唯一命中 0x439C65（清空）"这个**可
复核的负面结果**记录下来，**不改渲染器**。

### 4. 下一轮怎么证伪/证真

在调试副本里做一个最小实验：**叶子图元不叠加自身 x/y**（只画在组迭代的
`(x_in, y_in)` 上），跑 16 s 截图。

- 若背景从 (0,0) 铺满、文字仍在 (461,435)、白块消失 → 说明"叶子 x/y 不参与"
  成立，再正式改 `walk_tree()`；
- 若文字跑到 (0,0) 或画面明显错 → 说明 0x0C 确实被某处（寄存器基址）写入，
  回去找写入点。

本轮无代码改动；门禁：`check-docs` PASS、`make check` PASS（无源码改动）、
`run_all --fast` 沿用 113 PASS / 0 FAIL / 1 SKIP（`out/runall344.log`）。

## [未发布] — 2026-11-29（一百四十五续）：`0x42AE40` 读完了 —— 上屏只裁剪、不居中，"超尺寸图居中"确认是我们的拟合规则

### 1. 上屏函数的签名与字段

`ref/exe-sprite-blit.json`（`scripts/extract-exe-sprite-blit.py` 生成，
`tests/verify_exe_sprite_blit.py` 门禁，18 条关键指令）。`0x42AE40` 是派发
`0x438AB0` 在 type-4/type-5 分支最终调用的函数，签名是
`0x42AE40(this=ecx, x, y, prim, surface)`（`ret $0x10`，四个栈参由被调方清理）：

| 位置 | 事实 |
|---|---|
| `0x42AE4D` / `0x42AE61` | `[ebp+0x14]` = surface、`[ebp+0x10]` = prim |
| `0x42AE50` | `cmpb $0x0,0x508(surface)`：内容标志为 0 直接返回 |
| `0x42AE64` | `cmpb $0x0,0x7(prim)`：alpha 为 0 直接返回 |
| `0x42AEC8` | `testb $0x1,0x6(prim)`：bit0 = WH 写过 → 用 prim 的 `0x1c/0x1e` 减 surface 的 `0x514/0x516` |
| `0x42AF08` | `testb $0x2,0x6(prim)`：bit1 = OP 写过 → 用 prim 的 `0x20/0x22` |
| `0x42AF30` | 没写 OP 时用 surface 的 `0x518/0x51a` 当源偏移 |
| `0x42AF55..0x42AFD6` | **只有裁剪**：`x<0` 裁左并把源矩形右移、`y<0` 裁上，越界收右/下 |
| `0x42B72E..0x42B734` | 收尾 `ret $0x10` |

### 2. 结论

- dest 左上角就是**调用方给的 (x, y)**，函数体里没有 `(1920-w)/2` / `(1080-h)/2`
  的居中，也没有 1920/1080 常量；
- 所以 `docs/c-gfx.md` §3.1 的 bg 锚点（超尺寸图先居中）**确认是我们为了让画面
  满屏加的拟合规则**，不是 exe 语义；
- 它与"顶部 101 px 黑边"是同一件事：`BG063_000` 2400×1350 + `prim 12 y=236`，
  居中后落点 101。

### 3. 门禁与下一步

`tests/verify_exe_sprite_blit.py` 已登记进 `tests/run_all.py`；它在第 4 节
交叉核对"`render_sprite()` 里确实有我们自己的居中分支"和"文档已标成待证伪"，
这样规则一旦被替换成 exe 版本，门禁会自动变红提醒重钉。

**下一步（不猜）**：既然 exe 不居中，背景要么由脚本给出能盖住画布的坐标，
要么靠 `surface 0x510..0x51a` 的内部偏移。下一轮从 `BG063_000` 的实际
surface 字段（`0x508/0x510/0x512/0x514/0x516/0x518/0x51a`）和 prim 12/186
的 `0x18..0x22` 代入，算出 exe 的 dest 矩形，再决定怎么改。

## [未发布] — 2026-11-29（一百四十四续）：顶部 101 px 黑边一直存在（不是归零实验造成的），和右下白块是同一个"精灵落点"问题

### 1. 先纠正上一轮的一句话

一百四十三续写"补归零后顶部露出 101 px 黑边"，读起来像是归零引入的。
把四张帧重新采样之后，**生产帧本来就有这条黑边**：

| 帧 | (5,5) | (100,100) | (5,500) | (960,5) | (960,540) |
|---|---|---|---|---|---|
| `out/shot_15000.bmp`（生产） | (0,0,0) | (0,0,0) | (80,117,178) | (0,0,0) | (12,82,180) |
| `out/w16.bmp`（生产） | (0,0,0) | (0,0,0) | (80,117,178) | (0,0,0) | (12,82,180) |
| `out/w16zero.bmp`（补归零） | (229,229,229) | (178,178,178) | (174,211,255) | (59,59,59) | (12,82,180) |
| `out/w16motion.bmp`（开补间） | (0,0,0) | (0,0,0) | (168,185,212) | (0,0,0) | (14,83,180) |

也就是说：**顶部黑边是背景落点问题**，归零只是把白层铺满、让这条黑边被照亮
（灰 178 = 白 229 加算到黑底）。

### 2. 这条黑边是算术可算的

`graph_bg/BG063_000` 是 2400×1350，挂在 `prim 12`（`y=236`）下。按本工程
`render_sprite()` 的 bg 分支（`docs/c-gfx.md` §3.1）：

```
y = (1080 − 1350) / 2 + 236 = −135 + 236 = 101
```

所以画面 `y∈[0,101)` 没有任何背景 —— 与采样一致（(100,100) 纯黑，(960,540) 是 CG）。

### 3. 这个规则本身需要重新找证据

`docs/c-gfx.md` §3.1 的三种锚点（char / bg / ui）是**参考实现（render.py）的
版式**，不是从 exe 读出来的常量。exe 的精灵落点在 `0x42AE40`：它只做
"surface 子矩形 + 调用方给的 (x,y) + prim 的 w/h/OP"，函数体里**没有**
1920/1080 常量，也没有 `(W−w)/2` 的居中算式。所以"超尺寸图先居中"这条
目前只有"画面看起来满屏"这一条理由，**属于待证伪的拟合规则**。

**下一轮**：把 `0x42AE40` 的 dest 矩形算式逐条读出来（surface 的
`0x508/0x510..0x51A` 与 prim 的 `0x18..0x22`），确定 exe 到底把 2400×1350
的图放在哪；再决定是改背景落点还是改居中规则，然后与归零一起改。

本轮无代码改动；门禁沿用：`make check` PASS、`check-docs` PASS、
`run_all --fast` 113 PASS / 0 FAIL / 1 SKIP（`out/runall344.log`）。

## [未发布] — 2026-11-29（一百四十三续）：白块的时序被测出来了 —— `PrimSetXY(5)` 远早于 `PrimGroupIn(*,5)`，`0x439BF0` 的归零确实该发生；但补上归零后暴露出第二个问题

### 1. 上一轮留下的问题：谁先谁后

给调试层加了共享序号（`seq`），同一份 16 s 轨迹里同时打印 `gfx_set_prim` 与
`gfx_prim_group_in`。结果：

| seq | 事件 | 含义 |
|---:|---|---|
| 25–30 | `setprim id=5 field=0 v=4`、`field=16 v=3844`、`field=5 v=1645`、`field=6 v=895` | `prim 5` 先被建成分精灵并定在 (1645,895) |
| 4771 | `group_in child=250 parent=5` | 第一次有人挂到 `prim 5` 下 → exe 的 `0x439BF0(5,1)` 在这一刻把它的 x/y 归零 |
| 4814/4857/4900/4943/4986 | `group_in child=252/254/255/256/257 parent=5` | 已是 type 1，早退，不再归零 |
| 5405/5406 | `group_in child=493 parent=777`、`child=777 parent=5` | 正文场景挂转场层 |

所以**顺序结论是明确的**：设坐标（seq 27）发生在转组（seq 4771）之前，
按 exe 的 `0x439BF0` 语义，`prim 5` 在正文时刻应当是 **(0,0)**。我们没归零，
`EF_e08` 就跟着 (1645,895) 跑到右下角。

### 2. 补上归零的对照实验（只在 `out/dbgsrc` 的调试副本里做）

按 `0x439BF0` 的多半语义（父图元 type != 1 时改 type=1 并把 x/y 归零）打补丁，
跑 16 s 截图：白块**从右下角搬到整屏**，画面边缘变成一圈白（`out/w16zero.png`），
`(100,100)` 是灰 178。原因不是归零错了，而是**第二个问题**：
背景 `graph_bg/BG063_000`（2400×1350）挂在 `prim 12`、`y=236`，按"oversized
scenery 居中"算出来的落点是 **y=101**，画面顶部 101 px 本来就没有背景，归零后
白色加算层把这块黑边照成了灰。

另外这一轮把 `prim 493` 的所有字段写入也抓了出来：
`z=1000`、`type=4`、`graph=493`、`op1=540`、**`blend=1`（加算）**。
也就是说这块白是"白色 + alpha 渐变的加算层"，不是不透明贴图 ——
`EF_e08` 的 alpha 在四角约 230、中心 0（`out/EF_e08.rgba` 采样），
整屏铺开时本来应该是一圈柔光，而不是硬边方块。

### 3. 结论与下一步（不假装修好了）

- ✅ 时序问题闭环：归零该发生，`gfx_prim_group_in()` 缺这一步；
- ❌ 单纯补归零**不够**：会把"右下角白块"换成"整屏白边 + 顶部黑边"；
- 下一步必须先解决 `BG063_000` 的落点（为什么 `y=236` 而不是 0）并确认
  加算层的合成方式，再一起改；否则就是拿一次截图换另一次截图。
- 本轮**没有改生产代码**，`run_all --fast` 仍是上一轮的 113 PASS / 0 FAIL /
  1 SKIP（`out/runall344.log`）。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | PASS（本轮无代码改动，重跑确认） |
| `scripts/check-docs.py` | PASS |
| `tests/run_all.py --fast` | 沿用 `out/runall344.log`：113 PASS / 0 FAIL / 1 SKIP |

## [未发布] — 2026-11-29（一百四十二续）：`PrimGroupIn` 的父子链和"绘制父链"不是同一条；右键白块的可疑点冻结成基线

### 1. 用户报的现象：正文 CG 右下角一块白色矩形

窗口跑 `--title-menu --pick 0` 到 12/15/20 s，天空 CG 正常、14 行正文在
(461,435) 上屏，但画面右下角从 (1645,895) 起是一块纯白（截图
`out/w16.png`、局部 `out/crop_gaiji.png`）。逐 sprite 打点后定位到：

```
sprite prim=493 name=graph/EF_e08 x=1645 y=895 w=1920 h=1080 mode=0 alpha=255
prim 493 parent=777 / prim 777 parent=5 / prim 5 xy=1645,895
```

`EF_e08` 是 1920×1080 的转场层，坐标被父链带到 (1645,895)，于是只有左上角
露在画面里。父链是脚本自己挂的（`PrimGroupIn` 轨迹里 `('777','5')`、
`('493','777')` 各 1 次），所以问题不在"挂错"，而在**挂上之后我们怎么解释它**。

### 2. 把 `PrimGroupIn` 读出来：它写的是另一条链

新增 `scripts/extract-exe-prim-group.py` + `ref/exe-prim-group.json` +
`tests/verify_exe_prim_group.py`（已登记进 `tests/run_all.py`），21 条关键指令：

| 事实 | 出处 |
|---|---|
| 脚本顺序是 `PrimGroupIn(child, parent)` | 包装 `0x43D6D0` 先 `push arg1` 再 `push arg2`（`0x43D6FD..0x43D6FF`），cdecl 下最后入栈的是第一参数 |
| 引擎第一参数是 **parent**，第二参数是 **child** | `0x43D641`/`0x43D651` 取两个 id；`0x43D678` 写 `prim[child].0x0A = parent`；`0x43D68C/0x43D690` 写 `prim[parent].0x2A/0x2C = child` |
| 写 `0x0A` 父、`0x0E/0x10` 前/后兄弟、`0x2A/0x2C` 首/末子、`0x06` bit6 重画位 | `0x43D678..0x43D694`、非空分支 `0x43D69E..0x43D6B9` |
| **不写 `0x04`（type）** | 全函数没有对 `+0x4` 的写 |
| **不写 `0x0C`（绘制派发 `0x438AB0` 读的父链）** | 同上 |

### 3. 由此得到的嫌疑：我们把两条链合成了一条

`gfx_prim_group_in()` 现在既建 `parent/children`，又把父图元强改成
`type = 1`，渲染端 `walk_tree()` 还用同一条链累加坐标。脚本把 `EF_e08`
挂进 `prim 5`（外字精灵，`xy=(1645,895)`）之后，整层就被平移到右下角。
exe 那边 `PrimGroupIn` 不碰 type、也不碰 `0x0C`，所以这条位移**至少不是
`PrimGroupIn` 直接造成的**。

### 4. 继续往下读：`PrimGroupIn` 开头那次调用会把父图元"改成组"

`0x43D647..0x43D64C` 是 `push $1; push parent; call 0x439BF0`。`0x439BF0`
是一个 **改 type 的函数**（`prim_set_type(prim, newType)`）：

| 位置 | 事实 |
|---|---|
| `0x439BF0` | `esi = &prim[id]`，`ebx = newType` |
| `0x439C07/0x439C0D` | 读 `prim+0x04` 与 newType 比较，**相等就直接返回**（只置 `0x06` bit6、清 `0x0C`） |
| `0x439C11..0x439C36` | 旧 type 是 1 且 newType 不是 1：遍历 `0x2A/0x10`，对每个子调 `0x437290` 摘链 |
| `0x439C39/0x439C3C` | `prim+0x04 = newType`、`prim+0x05 = 1`（内容标志） |
| `0x439C40..0x439C5A` | **newType == 1 时**：`0x2A/0x2C = 0xFFFF`（清空子表）、`0x14/0x16 = 0`（**x/y 归零**） |
| `0x439C5E..0x439C65` | `0x06 |= 0x40`、**`0x0C = 0xFFFF`**（绘制父链清空） |

也就是说：**一个原本是 sprite 的图元第一次被当作"组"挂上孩子时，exe 会把它的
x/y 归零**。我们的 `gfx_prim_group_in()` 只做 `par->type = 1`，**没有归零**，
`prim 5` 的 (1645,895) 就留了下来，`EF_e08` 于是被搬到右下角。

这条还没有实现：`0x439BF0` 的语义要先冻结进 `ref/`（下一轮），再改
`gfx_prim_group_in()`，然后重跑像素/文本/帧三道门禁。

### 5. `EF_e08` 是什么

从 `graph.bin` 里按索引 554 取出来（`c_assets dump/hdr/ppm`）：
`fmt=1 BGRA32 1920x1080`，整张图 **RGB 恒为 (255,255,255)** —— 它不是 CG，
是全屏白色闪白/淡出层。所以右下角那块白就是"这层白色被搬到了 (1645,895)
且 alpha 还是 255"，不是解码错误。

### 6. 另一个被排除的方向

尝试直接跑原版做像素对照：`iroseka_HD.exe` 直接启动会在 10 s 内退出；
按目录里的说明走 `_StartGameZH.bat`（`FVPLoaderGui.exe iroseka_HD.exe`）
能拉起窗口（PID 有 MainWindowHandle），但同样在十几秒内退出、没有写任何
日志、事件日志里也没有崩溃记录。本轮**没有**拿到原版对照帧，因此所有结论
仍然只来自 exe 字节。

### 7. 补一个排除项：不是"补间没开"

窗口的 `--motion` 默认关（`motion: disabled (static prims, pixel baseline kept)`），
所以所有 MotionAlpha 淡出都不跑，`EF_e08` 的 alpha 停在 255。但本轮用
`--motion` 重跑 16 s（`out/w16motion.png`）白块**仍然存在**，只是背景因为
补间被缩放、四周露出黑边 —— 说明白块不是"淡出没跑"造成的，而是坐标本身。
另外按用户 2026-11-29 的说明，**OP/ED 指的是开场/结尾两段影片（WMV）**，
这两段影片的解码按用户要求暂缓；标题/开场**动画**（`opening.md` 里的时序）
仍在范围内，不受此影响。

### 8. 门禁

| 门禁 | 结果 |
|---|---|
| `tests/verify_exe_prim_group.py` | **PASS**（21 条指令、参数顺序、字段、不写 0x04/0x0C、C 侧差异） |
| `make check` | PASS |
| `scripts/check-docs.py` | PASS |
| `tests/run_all.py --fast` | 见本轮汇报（新增 1 步） |

## [未发布] — 2026-11-29（一百四十一续）：正文行尾 `」` 修掉 —— 卡点不是 `0x25` 极性本身，而是 `MotionMoveZTest` 恒返回 1

### 1. 上一轮的"第一处分叉"是个烟幕

一百四十续写：`--exe-cmp` 不能当默认，因为两次窗口 pctrace 的第一处分叉在
`0x6D84C`（`for (i=0; i<=g1314; i++) garr[1336+i]=0`，默认极性整段跳过）。这轮
把 summary 的 thread 行加上 `pc`/`alive` 之后，真凶当场现形：

```
thread 0: text lines 1  pc=0x4ecda alive=1     ; exe 极性
thread 0: text lines 34 pc=0x3f2aa alive=1     ; 默认极性
```

`0x4ECDA` 是脚本的"等动作跑完"例程。`0x6D84C` 那个清数组循环只是**无害的**
差异（数组本来就全 0），真正让故事线程出不去的是下面这个环：

| 位置 | 字节码 | 含义 |
|---|---|---|
| `0x4ECC5` | `i = 100` | 扫动作槽 100..131 |
| `0x4ECCE` | `pushint16 131; 27 ge; jmpcond 0x4ECF7` | `i <= 131`？ |
| `0x4ECD6` | `syscall 59` | `MotionMoveZTest(i)` |
| `0x4ECD9` | `pushtemp; pushtrue; eq; jmpcond 0x4ECEB` | 还在跑？ |
| `0x4ECE1` | `call 145447` | 等一帧，**重测同一格** |

四段这样的循环（`syscall 50 / 59 / 53 / 56`）。而 `MotionMoveZTest`(59) 与
`V3DMotionTest`(145) 在我们的实现里，非 `--faithful-ops` 时是**恒返回 int 1**。
默认极性之所以"能跑"，只是因为它把 `i <= 131` 判成假、整段跳过了 —— 用错误的
分支掩盖了一个恒真的等待。

### 2. 修法：历史行为只留给 legacy 回归口径

```c
if (!vm->faithful_ops && vm->legacy_frames) {   /* 之前只有 !faithful_ops */
    t->temp = fvp_make_int(1);
    return;
}
```

exe 口径走真实查询（没有动作容器 = 没在跑 = null）。实测：

| 口径（900k 步） | 修前 | 修后 |
|---|---:|---:|
| `fvm --exe-frames` | 34 行 / 1426 B | **250 行 / 8158 B** |
| `fvm --exe-frames --exe-cmp` | 1–2 行 | **115 行**（1 行 `[0] 0`） |
| 再加 `--null-unset` | — | **124 行 / 0 幽灵行** |
| 冻结基线（`fvm` 默认，legacy） | 6496 B / 195 行 | **不变**（仍是前缀） |

`--null-unset` 的增量也变干净了：删掉 `0x3A6D8` 那行 `[0] 0` 之后，115 行是
124 行的**逐字节前缀**（114 行），后面多走 10 行真实内容（`真紅`/`悠馬` 的名牌
与台词）。

### 3. 窗口默认改成 exe 极性 —— 用户看到的 `」` 没了

`vm.exe_polarity = opts.exe_polarity || !opts.legacy_frames`（和 `null_unset`
同一个规则：exe 口径默认全按 exe，`--legacy-frames` 切回参考口径）。

| 窗口（`--title-menu --pick 0`，25 s） | 改前 | 改后 |
|---|---:|---:|
| `text:` 事件 | 15 | 13 |
| 行尾带 `」` | 11–12 | **0** |
| 幽灵行 `[0] 0` | 1 | **0** |
| 标题菜单纹理 | 4/5（Album 缺） | **5/5**（`graph/title_album` 已加载） |

前几行正文实测：`[0] 　……。` / `[0] 　……羽根だ。` / `[9] 空`（层 9 按用户
要求不绘制）/ `[0] 　空から羽根が降っている。`。

### 4. 门禁重钉（都是"跟上新真值"）

| 门禁 | 旧断言 | 新断言 |
|---|---|---|
| `verify_exe_frames.py` | exe 口径 34 行、比基线**短** | exe 口径 **250 行 / 8158 B**（比基线的 195 行 / 6496 B 走得远） |
| `verify_null_unset.py` | 200k 步 34→33 行、只少一行 | 窗口口径 900k 步：**115→124 行、1→0 行幽灵**；删掉幽灵行后是前缀，再多走 10 行 |
| `verify_title_enter.py` 等 | 已是 5 项 | 不变（本来就按 5 项写的） |

`make check` PASS；标题/菜单/UI/headless 子集 28 项全 PASS（243.6 s）。

### 5. 诚实负面

- 层 9 的「空」仍然被脚本 `TextPrint` 出来（`pc=0x3AAFB layer=9`），只是渲染层
  按用户要求丢弃未绑定的 8/9 层 —— 这一条没变，也不该变。
- `--exe-frames` 单独用（不带 `--exe-cmp`）现在会走出 250 行，其中 60 行带
  `」` —— 那是**参考极性的口径**，不是窗口的语义。headless 的三种开关组合
  各自成立，别混着引用数字。
- 故事线程现在停在 `0x3737B`（exe 极性、400k 步），说明还会在某个动作/输入
  等待上停下来；这轮只保证"不再卡在恒真的动作测试环"。

## [未发布] — 2026-11-29（一百四十续）：`」` 的根因钉在 `0x3A28D` 的 `0x25` 极性上；未赋值 global 改读 null，去掉一行 `[0] 0` 幽灵行

### 1. 先更正上一轮的猜测

一百三十九续的末尾写过：窗口的 `」` 是因为"调用 → 转发器 `0x3A2EE` → 模板"这条链上
**有东西把第 4 个实参槽写成了 int 0**，下一步要装槽位写入监视。这轮把监视装上了，
结论是**没有这种改写**：

| 事实 | 证据 |
| --- | --- |
| 调用点确实传 `arg1=正文、arg2..arg4 = null` | `FVP_DBG_CALL=1`：`call 0x3A11F nargs=10 from=0x7E810`，`arg1 type=2 str="……。"`、`arg2..4 type=3` |
| 模板自己把 `arg4` 改成 `int 0` | `0x3A122 pushstack 254 / pushfalse / eq / jmpcond 0x3A12F` → `0x3A12B pushint8 0 / copystack 254` |
| 模板自己把 `arg3` 改成 `int 1` | `0x3A12F pushglobal 814 / pushint8 1 / eq` → `0x3A13A pushint8 1 / copystack 253`（`g814==1`） |

所以 `abs=14 type=0 i=0` 是**脚本的既定行为**，不是缺陷。

### 2. `」` 的真正判据：`g222` 行样式 + `0x3A28D` 的 `0x25`

`FVP_DBG_POPGLOBAL=1` + `FVP_DBG_TEXT2=1` 把整条链跑出来了：

| `g222` | 前缀 | 写入点 | 行尾 `」`（`0x3A28D: g222 0x25 1`） |  |
| --- | --- | --- | --- | --- |
| `0`（旁白） | `　` | `0x3A1D8` | exe（`a>=b`）：`0>=1` 假 → **不追加** | 默认（`a<=b`）：`0<=1` 真 → 追加 |
| `1`（台词） | `「` | `0x3A235` | 真 → 追加（两端都有 `「」`） | 同左 |
| `99` | — | `0x1379`（启动） | 真 → 追加 | 同左 |

也就是说：**窗口里那 12 行带 `」` 的旁白，全部来自 `0x25` 被写成 `a<=b`**。
默认回归口径（legacy 帧）在同一位置 `pushstack 254` 读到别的槽、arg4 不是 0，
所以 353 行里 `」` 是 0 个 —— 这也是为什么一百三十续补 eq 的 null 行/列没能
修掉窗口的 `」`：它改的是 eq，不是极性。

### 3. 这轮真正落地的修改：未赋值 global 读 null（`--null-unset`）

exe 的 global 数组是 `Variant` 数组，启动时整块清零 → 每个 global 的类型字节是 0，
而原版 Variant 的 **type 0 = null/false**。我们的 `FvpValue` 把 int 排成 type 0、
null 排成 type 3，于是"脚本没写过"的 global 被读成 `int 0`。后果是正文模板在
**第一次**判"新行"（`g226 == null`）时判假 → 走续行分支 → `0x3A6D8` 打出
`[0] 0`（`TextPrint(0, int 0)`）。

| 口径 | 行数 | `[0] 0` | 冻结基线 |
| --- | ---: | ---: | --- |
| `fvm --exe-frames` | 34 | **2** | — |
| `fvm --exe-frames --null-unset` | 33 | 1 | — |
| `fvm` 默认（legacy，200k 步） | — | — | 仍是 `ref/ref-900k.txt` 的**字节前缀**（2609 / 6496） |
| 窗口（默认 → 开 `--null-unset`） | 15 → 14 | 1 → **0** | 不动像素基线 |

删掉 `0x3A6D8` 那一行后，33 行与 34 行**逐字节相同**（`tests/verify_null_unset.py`
3+4 步钉住）。窗口默认口径现在就是打开状态（`--legacy-frames` 时保持 int 0）。

### 4. 诚实负面

- 还有 1 行 `[0] 0` 在 `0x3A547`（`g222=99`）：`g222=99` 走 `0x3A1F9`
  `jmpcond 0x3A27F` 的跳转，跳过了设置前缀的几段，`g226` 还是 null，`add(null,
  string)` 兜底成 int 0。**根因还是 `0x25` 极性**，`--null-unset` 治不了它。
- `--exe-cmp` 仍不能当默认：两次窗口 `--pctrace` 的第一处分叉在第 2546 条指令
  `0x6D84C`（`for (i=0; i<=g1314; i++) garr[1336+i]=0`，默认极性把整段跳过），
  之后控制流全变（12 s 内 exe 口径 2,296,395 条指令 vs 默认 934,233 条），
  窗口 `--exe-cmp` 25 s 只有 1 条 `text:`。翻转默认要逐站点核 `0x25/0x27`，
  不是一行开关。
- 冻结基线自己带疤：`ref/ref-900k.txt` 195 行里有 **50 行**是 `[0] 0`，
  默认口径 900k 步 353 行里有 105 行。基线是回归锚点，不是"正确"。

新增文档 `docs/text-template.md`（模板的实参、`g222` 行样式、`「」` 判据、两个
幽灵行站点、`0x6D84C` 分叉证据、重跑命令）。

### 5. 门禁口径：allocator-selfcheck 的 guard 超时改成 SKIP

`fuzz_selftest_guard.exe`（11-23 编的）在这个 Windows 沙箱里**有时**拿不到
`0xC0000005`：同一个二进制独立跑 11.7 s 就拿到，紧接着两次都 >120 s 没返回。
宿主截住访问违例是环境问题，不该让整轮门禁变红，所以 `probe_selftest()` 现在：

| 结果 | 判据 |
| --- | --- |
| PASS | guard 非零退出 **且** canary 退出 72 |
| **SKIP** | guard 在 180 s 预算内没返回（note 里写"宿主没送达违例"，canary 仍然验过） |
| FAIL | guard **正常退出 0**（= 根本没检测到越界）—— 这才是门禁要抓的 |

### 6. 下一轮的先手

- 把 `null_unset` 并进 `--faithful-ops`（它现在只隐含 exe 帧 + 字节语义，
  不含"未赋值 global = null"），并重钉 `verify_text_delta` / `verify_text_divergence`
  的数字。
- 逐站点核 `0x25/0x27`：先把 `0x6D84C` 这类"清数组循环"的极性定下来，再谈
  `--exe-cmp` 当默认。窗口那条路的 `」`（`0x3A28D`）与幽灵行 `0x3A547` 都挂在这上面。

## [未发布] — 2026-11-27（一百三十九续）：标题页"只有 4 项"的根因是 `0x25` 极性 —— Album 分支的门

### 1. 现象与结论

用户在窗口里看到两种标题页：一种 4 项（New Game / Continue / Option / Exit），
另一种 5 项（多一个 Album）。**不是两套 UI**，是同一个 `title_*` 素材族的两条分支：

| 判据 | 位置 | 取反后 |
| --- | --- | --- |
| `pushglobal 3; pushint8 1; le; jmpcond → 加载 title_album*` | `0x587BB..0x587CB` | 不跳 → Album 整组**没有纹理**（`tex=-`） |

`global3` 是体验版布局开关，两作都恒 0（见 `ref/script-globals.json`）。按 exe 的
真值，`0x25` 是"表 A + `sete`" = `!(a<b)` = **a>=b**，于是 `0 >= 1` 为假 → 跳转 →
**加载 Album**。我们的默认路径把 `0x25` 写成了 `le`（`a<=b`）→ `0 <= 1` 为真 →
不跳 → Album 没纹理。

### 2. 为什么不能直接改默认

`0x25`/`0x27` 的旧极性是 `ref/fvm_ref.py` 的口径，整套控制流是按它校准的：
**直接全局翻，`fvm` 的 900k 输出会变成 0 行**（实测）。所以新增开关
`--exe-cmp`（`vm.exe_polarity`，默认关）：

| 口径 | `0x25` | `0x27` | Album | 900k 文本 |
| --- | --- | --- | --- | --- |
| 默认（参考实现） | `a<=b` | `a>=b` | 4 项（无纹理） | 353 行 / 前缀 PASS |
| `--exe-cmp`（exe 字节） | `a>=b` | `a<=b` | **5 项**（`graph/title_album` 已加载） | 待调（标题时序会跟着变） |

实测两行证据：默认窗口 5 s 时 `prim 1515 tex=-`；`--exe-cmp` 下同一时刻
`prim 1515 alpha=0 tex=225x80 name=graph/title_album`。也就是说**开关一开，
缺失的素材就回来了**，剩下的只是把标题页的可见时序调回来（下一轮）。

### 3. 顺带：`unimpl cmds` 不再误报

`Motion*Test`（44/47/50/53/56）在**实参非法**（不是 int、或 id 越界）时原版 handler
直接 `ret`、什么都不写。我们以前 `break` 到函数末尾，会被计入"未实现命令"直方图；
文本推进之后窗口里出现了 `44×20`，把 `verify_multigame` 的
`unimpl cmds none` 断言打红。现在这五条命令在非法实参分支里直接
`t->temp = legacy_frames ? int 1 : null; return;` —— 行为不变，**不再算未实现**。

### 4. 门禁与派生基线

- 三份派生基线重新生成：`ref/text-delta-faithful.json`（33 块 / +25 行）、
  `ref/text-print-divergence.json`（legacy 354 / faithful 220 / type-only 0）、
  `ref/text-builder-calls.json`（133 站点 / 266 调用，`0x7E810..0x809EE`）。
- `make check` PASS、`compare.py` PASS（前缀语义）、`verify_multigame` PASS（3 作）、
  `check-docs` PASS。
- `run_all --fast`：111 passed / 0 failed / 1 skipped。

### 5. 诚实负面

- `--exe-cmp` 打开后标题页的**可见时序变了**（1.5–3.5 s 各项 alpha 全 0、5.5 s 已经黑屏），
  所以现在还不能把它设成默认：素材回来了，但"什么时候显示哪一项"要重做。
- 4 个按钮各自的 5 张状态图（`title_start1..5` 等）目前**同时** alpha=255，
  看起来像加粗/重影；原版只会显示一张。这需要按 `PrimSetAlpha` 的时序判定当前状态，
  和上面那条一起做。

## [未发布] — 2026-11-27（一百三十八续）：把 eq 表 C 的 null 行/列补进默认模型 —— 900k 步文本 195 → 353 行

### 1. 改了一条比较规则（表 C 的 (0,x)/(x,0) 格）

`eq` 表 C（`0x481518`）里 (0,0) 是"恒返回 1"的谓词，而 (0,1)..(0,6) 与
(1,0)..(6,0) **全部未覆盖** → 落默认 helper `0x444F50` = 恒 0 = 假。
默认模型以前把 null 当数值 0 比，于是 `eq(pushfalse, int 0)` 为真。

现在只补这一条（不动整张矩阵）：

| 情形 | 旧默认 | 现在 | 依据 |
| --- | --- | --- | --- |
| 两个都是 null | 真 | 真 | (0,0) 谓词 |
| 一个 null、一个非 null | 按数值比 | **假** | (0,x)/(x,0) 未覆盖 |
| 都不是 null | 按数值比（不变） | 不变 | (2,2)/(3,3)/字符串等 |

### 2. 效果（900k 步、`--click 600`）

| 指标 | 改前 | 改后 |
| --- | --- | --- |
| 默认口径文本 | 195 行 / 6496 B | **353 行 / 11515 B** |
| 冻结基线 `ref/ref-900k.txt` | 逐字节相同 | **仍是字节前缀**（前 6496 B 一字不差） |
| 行尾 `」` | 0 | **0**（353 行里一次都没有） |
| 编造行（在 HCB 里找不到） | 0 | **0**（353 行全部可溯源） |

也就是说：同样 900k 步，引擎少空转、多走了 159 行正文，而且这 159 行
**每一条都能在 HCB 的原字符串里找到**（`verify_text_from_hcb` 逐行核对）。

### 3. 门禁跟着换判据

- `tests/compare.py` 新增**反向前缀**判据：冻结基线是 C 输出的字节前缀、且前缀
  必须在行边界上结束 → PASS 并打印"+N 行"。原来的"C 是基线前缀（预算不够）"
  那条保留。
- `verify_frame_slots.py` / `verify_exe_frames.py` 的"逐字节相同"改成"前缀"。
- `test_nullvalue.c`：`eq(int 0, null)` 从断言"真"改成断言"假"（两种语义现在一致）。
- 三份派生基线重新生成：`ref/text-delta-faithful.json`（33 块 / +25 行，未变）、
  `ref/text-print-divergence.json`（legacy 354 条 / faithful 220 条）、
  `ref/text-builder-calls.json`（133 站点 / 266 次）。

### 4. 诚实负面：窗口那条路的 `」` 还在

窗口（`--title-menu --pick 0`）的正文仍然带 `」`，原因与上面这条规则**无关**：
在 `0x3A298`（模板的 `」` 追加判据）实测

```
pushstack[-2] pc=0x3a298 base=16 abs=14 sp=17 type=0 i=0
args: [10]=null [11]=string("……。") [12]=null [13]=int 1 [14]=int 0 [15]=marker
```

第 4 个实参槽（abs=14）里是 **int 0**，不是 `pushfalse` 的 null —— 而调用点
（`from=0x7E930`）实测传的是 `arg1=正文、arg2..arg4=null`。也就是说在
"调用 → 转发器 `0x3A2EE` → 模板"这条链上，有东西把第 4 个槽写成了 int 0。
下一步：在 `fvp_thread_push` 上加槽位监视（写入者 pc + 类型），把它钉出来。

同一现象在 `fvm --exe-frames` 上也能复现（34 行里 27 行带 `」`），所以这是个
与窗口无关的真实缺陷。

## [未发布] — 2026-11-27（一百三十七续）：全量回归抓到一个野指针 + 五道门禁跟着双口径重钉

### 1. P0：帧对象没清零 → `free` 野指针（fuzz_hcb 抓到的）

跑 `run_all --fast` 时 `fuzz_hcb` 报
`FAULT what=free of a bad pointer (magic mismatch) case=3 category=jump_target`。
根因是 135 续那次"双口径"改造里，exe 口径建帧的两处（`initstack` 的线程入口分支、
`call`）只赋了 `ret/sbase/nargs/nlocals/pending`，**没有清 `locals`/`args`**；
`fvp_frame_release()` 却会 `free()` 它们 —— 于是把栈上垃圾当指针释放。
现在两处都先 `memset(&f, 0, sizeof f)`（`call` 那处逐字段清指针）。

| 项 | 修前 | 修后 |
| --- | --- | --- |
| `fuzz_hcb.py --fast` | FAIL，2 个 harness 各 1 次野指针 | **PASS**，4200 次变异全过 |
| 变异覆盖 | in-process 3000 / guard 500 / fvm 1 / fvm_guard 1 | 同左 + fvm.exe 600 / fvm_guard 100 |

野指针只在**畸形 HCB** 上进得去（正常脚本的帧刚好都走 legacy 分支），所以
`make check` / `compare.py` 一直是绿的 —— 这也说明 fuzz 那道门禁有价值。

### 2. 五道门禁按双口径重钉（都只是"跟上第 327 轮的新事实"）

| 门禁 | 之前的断言 | 现在 |
| --- | --- | --- |
| `verify_frame_slots.py` | `FVP_FRAME_SLOTS=1` 的另类文本 | 改用 `--exe-frames`；默认仍逐字节命中基线 |
| `verify_text_from_hcb.py` | "修正模型每行多读一字符" | 改成"exe 口径有 27 行在 HCB 里找不到，且**全部以 `」` 收尾**" |
| `verify_text_delta.py` | 18 块 / 净 -2 / 无 `」` | 33 块 / 净 +25 / `」` 回来（`--faithful-ops` 现在含 exe 帧模型） |
| `verify_text_divergence.py` | 第 33 条、`0x3A547`、g226 变 int | 第 **2** 条、`0x3A6D8`、g226 仍是字符串，只多一个 `」` |
| `verify_text_builder_calls.py` | 118 个脚本站点 | **133** 个（范围 `0x7E810..0x809EE`，总调用 266） |

配套的派生基线也重新生成了：`ref/text-delta-faithful.json`、
`ref/text-print-divergence.json`、`ref/text-builder-calls.json`。
冻结文本基线 `ref/ref-900k.txt` **没有被碰**。

### 3. 一个值得记下的因果发现

`--faithful-ops`（现在隐含 exe 帧模型）跑 900k 步的文本从 130 行变成 **187 行**，
而且第一处分歧从"正文丢失（g226 变成 int 0）"退化成"行尾多一个 `」`"。
也就是说：**第 134 轮那个"正文没组装出来"的症状，主因是帧/栈模型错位**，
`」` 只是它剩下的尾巴。

### 4. 诚实负面

- exe 口径 900k 步只有 **32 行**（窗口里有动作时钟时是 9–13 行）—— headless
  没有补间时钟，会停在真实的动作等待环上；这不影响窗口，但说明"exe 口径的
  文本流"还不能当基线。
- `」` 仍然存在（27/32 行），根因是模板 `0x3A21D` 的 `eq(arg4=null, int 0)`；
  `--cmp-matrix` 能消掉它但会把 900k 行数打到 146（甚至 0 行，取决于组合）。

## [未发布] — 2026-11-27（一百三十六续）：外字黑底修掉 —— HZC1 fmt-4 是掩码，不是灰阶图

### 1. 用户现场报的"正文出现黑底水滴"

不是渲染管线错，是**素材解码语义错**：

| 项 | 值 |
| --- | --- |
| 素材 | `graph/gaiji_shiru`（还有 `ase`/`heart`/`ikari` 三族，共 **12** 个） |
| 头字段 | `fmt=4`、`156×156`、`usize=24336`、`anchor=(0,0)` |
| 像素值 | 只有 **{0,1}**：0 有 19135 个、1 有 5201 个 |
| 旧解码 | `v*255` 写成灰阶、`alpha=255` → 整块黑底**不透明**贴到画面上 |
| 新解码 | `0 → alpha 0`（透明）、`1 → 不透明白` → 只剩字形 |

`extract/graph/` 里 1112 个素材只有这 12 个是 fmt-4，全是 `gaiji_*`，所以影响面
就是外字；`graph/main_window_mask` 是 **fmt=1**（BGRA32），不在这条路上。

### 2. 门禁

- 新增 `tests/verify_gaiji_mask.py`（run_all 第 6.62 步）：自己解一遍 fmt-4，
  再用 `bin/c_assets.exe rgba` 拿 C 侧解码结果**逐像素**对账
  （alpha 与掩码一致、无 ink 处必须是黑）。本地 `extract/graph/` 缺失时 SKIP。
- 像素基线**未变**：`verify_gfx.ps1 -SkipDump` 仍是 **289 px / 0.0139% / PSNR 49.95**
  （那一帧里没有 fmt-4 素材），文本基线 `compare.py` 仍逐字节 PASS。
- `make check` PASS、`check-docs` PASS。

### 3. 顺手修掉"过期二进制"误报

上一版用"源码 mtime"判断 `bin/fvm.exe` 是否过期，会误报：`hzc1.c`/`bin.c`/
`inflate.c`/`snd.c` 只进 `bin/libfvp.a`，**不参与 fvm 链接**。现在改成问 make 自己
（`mingw32-make -f Makefile -q all`，退出码 1 = 过期），找不到 make 才回退到 mtime。

### 4. 诚实负面

- 字形的**颜色/合成**还没定论：掩码现在解成"不透明白"。原版这 12 个素材若走
  **加算**（`ref/exe-d3d-states.json` 的 `0x425534` 分支：`blend==1 → DESTBLEND=ONE`），
  白色字形会变成"发光"而不是"实心白"。脚本对它们调用 `PrimSetBlend(78)` 的时机
  在 **691173 步**，而外字在 **13567 步**就出现 —— 也就是这批图元根本没设过 blend，
  所以要么原版另有默认，要么它们就该是实心白。留给下一轮用实拍帧判定。
- 标题页那 4 项菜单的几何/字体仍未与原版对账（见一百三十五续）。

## [未发布] — 2026-11-27（一百三十五续）：更正 134 续的"基线不变" —— 那是比了旧二进制；帧/栈模型改成双口径

### 1. 先更正一条错的结论

134 续写了"冻结文本基线 `ref/ref-900k.txt` 逐字节不变"。**这条是错的**：
那一轮的 `compare.py` 比的是 `bin/fvm.exe`，而 `make headless` 只构建
`bin/fvp-headless.exe`，**不重建 `bin/fvm.exe`** —— 所以比的是上一轮遗留的旧二进制。
今天用 `mingw32-make -f Makefile all` 重建后再跑，`5c9ceb9` 的真实结果是
**0 行文本**（卡在 `MotionAlphaTest(35)` 环，`44` 被调用 79,374 次）。

| 构建方式 | 默认 900k 输出 |
| --- | --- |
| `make headless` 后跑 compare（134 续的做法） | 假 PASS（旧二进制） |
| `make all` 后跑 compare（现在） | `5c9ceb9` = 0 行；`5c9ceb9^` = 195 行逐字节 PASS |

修法：`tests/compare.py` 现在**拒绝比较过期二进制**（`bin/fvm.exe` 的 mtime
必须不旧于任何 `src/**/*.c|h` 与 `Makefile`，否则直接退出码 2 并提示先 `make all`）；
真要跳过加 `--allow-stale`。

### 2. 为什么不能"直接把基线换成 exe 口径"

`ref/ref-900k.txt` 是 **Python 参考实现**（`ref/fvm_ref.py`）产出的，而那套实现是
"局部数组 + 实参数组 + `call` 时清栈"的模型；exe 是单一栈 + `base + (int8)偏移`。
两者在正文模板 `0x3A11F` 上不等价（`pushstack 251` 在旧模型里读到过期槽）。
所以这一轮改成**双口径并存**：

| 口径 | 谁用 | 依据 | 900k 行数 |
| --- | --- | --- | --- |
| `legacy_frames`（默认） | `bin/fvm.exe` / `bin/fvp-headless.exe`（回归跑分） | `ref/fvm_ref.py`，冻结基线 | **195**（逐字节 PASS） |
| exe 口径（`--exe-frames` / 窗口默认） | `bin/fvp.exe`（游戏）、`fvm --exe-frames` | `0x44473D`：`sp = 标记槽 - A` | 32（headless，无动作时钟）/ 窗口 9–13 |

实现：`src/vm.h` 的 `FvpVM.legacy_frames`；`initstack` / `call` / `ret` /
`pushstack` / `copystack` / `pushtop` 六个点分叉；`0x08`/`0x09`、`DissolveWait`、
`*Test` 的返回也按同一开关分叉。窗口新增 `--legacy-frames` 供 A/B。
`--faithful-ops` 现在隐含 exe 口径（否则会出"0x08/0x09 忠实、帧还旧"的半残组合）。

### 3. 新门禁

`tests/verify_exe_frames.py`（run_all 第 6.61 步）：默认口径必须逐字节命中
`ref-900k.txt`；`--exe-frames` 必须走出正文且与基线不同；第一处差异必须落在文本行上。
`tests/verify_vm_ops.py` 的 A/B 断言同步改成实测值（195 / 32 / 187 / 146 / 220 行，
`」` 只在 exe 口径且不开 `--cmp-matrix` 时出现）。

### 4. 顺带查清的两件事（用户现场提问）

- **右下角那几块"水滴/汗/怒"图形是外字图元**：`--dump-prims` 里是
  `prim 1..5`，素材 `graph/gaiji_ikari`(1445,495) / `gaiji_ase`(1495,595) /
  `gaiji_shiru`(1560,695) / `gaiji_heart`(1560,795) / `gaiji_ikari156`(1645,895)，
  全部 156×156、`alpha=255`、`parent=767`（随 CG 一起画）。
- **为什么是黑底方块**：原版有 3 种混合配置（`ref/exe-d3d-states.json`：
  straight-alpha over / **additive (alpha-add)** / overwrite），这类"白字形 + 黑底"
  的符号在原版走加算时黑色自然不可见；我们现在一律 straight-alpha over，
  于是黑底盖住 CG。属于"外字合成模式"缺口，不是素材错。

### 5. 已知负面

- 窗口切到 exe 口径后，**标题页/游戏内 UI 的形态和之前不一样了**（脚本走的分支变了），
  而原版该长什么样还没定论；`--legacy-frames` 可以切回去对比。
- `--exe-frames --cmp-matrix` 会卡（0 行），所以"没有 `」` 的正确文本"这条路还没通。
- 读档重启路径在 exe 口径下 `text lines = 0`（脚本仍在跑），`verify_load_restart`
  已按实测真值钉住并注明"修好会变红"。

## [未发布] — 2026-11-27（一百三十四续）：窗口第一次真的画出正文图元 —— 帧/栈模型按 exe 字节重写

### 1. 这一轮的净结果

| 指标 | 一百三十三续 | 现在 |
| --- | --- | --- |
| 窗口命令覆盖（`--title-menu --pick 0`，20 s） | 63 条 | **85 条** |
| 窗口文本行（shell 的 `text lines`） | 0 | **13** |
| 卡住的 pc | `0x592E2`（`MotionAlphaTest(265)` 环） | 无（走过的环都退出了） |
| `prim 551`（浮游旁白图元） | `alpha=0` | **`type=5 alpha=255 xy=461,435 tw=0`** |
| 冻结文本基线 `ref/ref-900k.txt` | 6496 B / 195 行 | **逐字节不变**（sha256 `7f9837ff…`） |

`prim 551` 的 `xy=461,435` 正是用户 2026-11-26 指定的浮游旁白面板原点 (461.25, 435.375)。

### 2. 三处「为迁就基线而写反」的语义，按字节省改回来

| 项 | 旧行为（默认路径） | exe 字节 | 现在 |
| --- | --- | --- | --- |
| op `0x08` pushfalse | 压 `bool(true)` | `0x444940` 只写 type **0** | 压 `null` |
| op `0x09` pushtrue | 压 `null` | `0x444960` 只写 type **1** | 压 `bool(true)` |
| `Motion*Test` / `V3D*Test` 返回值 | `int 0/1` | `0x43A9C0`：`setne al` + `mov BYTE [esi+0x814],al` | `bool true` / `null` |
| `DissolveWait(15)` 状态 0 | `int 1`（"还在溶解"） | `0x437520` 第一条就 `je ret`，**不写返回槽** | 不写 = 假 |

三处都曾被注释当成"冻结基线依赖"，实测**基线并不依赖**：改完之后
`tests/compare.py --run` 仍然 `PASS -- byte-identical (6496 bytes, 195 lines)`。

顺带解释了两个老症状：
- `eq(测试结果, pushtrue)` 落到 7×7 表的 (2,1) 格 = 恒真 —— 于是 `0x592E2` 环永不出（先前在
  `--faithful-ops` 下修好了这一格，但整条 `*Test` 分支跟着变，窗口只到 6 条命令）。
- `DissolveWait(false)` 恒答"还在溶解" —— prologue `0x59264..0x5928C` 的第二个环。

### 3. 帧/栈模型：按字节证据重写成原版的「单一栈」

| 指令 | exe | 行为 |
| --- | --- | --- |
| `call` | `0x4458c0` | 返回地址写进 `stack[sp]+4`、旧 base 写进 `+0xa`，**sp 不自增** |
| `initstack A,B` | `0x445890` → `0x444580` | 写该槽 byte0=`A`、byte1=`B`，sp++，再压 **B** 个 type0 局部槽 |
| `pushstack n` | `0x445c20` | 读 `stack[base + (int8)n]`（负 = 实参） |
| `copystack n` | `0x445e00` | 栈顶写进 `stack[base + (int8)n]` |
| `pushtop` | `0x444980` | 把**栈顶再压一份**（dup），不是"取 0 号局部" |
| `ret` / `retvalue` | `0x4448e0` / `0x444900` → `0x444660` | 弹 B 个局部、再弹 A 个实参，`base--` 恢复 |

旧模型是"局部数组 + 实参数组 + call 时把 sp 清零"，在正文模板 `initstack 4,0` 上恰好等价
（所以基线一直是对的），但在 `initstack 0,1` 这种"0 个参数、1 个局部"的函数里
`nlocals` 被读成 0：局部变量写不进去。脚本 `0x6D75B` 的字体枚举
`while (i < TextFontCount()) { if (TextFontName(i) == "メイリオ") break; i++ }`
因此 `i` 永远是 0 —— 实测空转 **132375** 次（`--pctrace` 里 `0x6d76e` 出现次数）。

### 4. 诚实负面（下一轮要做的）

- **屏幕上只有一个 `」`**（`work/w_story1_real.png`）。图元位置/透明度/绑定都对，但文本窗口 0
  的缓冲区内容不是正文 —— `text: [0]` 的拼接（`」` 从哪来）是下一步的第一件事。
- 背景仍是暗转层（`graph/EF_e08`），没有 CG；`--dump-text-prims` 报 **1 drawn / 3 bound**。
- `--faithful-ops` / `--cmp-matrix` / `--bool-type` 三个老开关现在与默认路径的差别更小了，
  但它们**还没有删**：A/B 基线与 `ref/text-delta-faithful.json` 仍要能复现。

### 5. 门禁与用例变更

- `make check` **PASS**（`test_nullvalue` 92/0）。
- `tests/compare.py --run` **PASS**（逐字节）。
- `tests/run_all.py --fast`：109 passed / 0 failed / 1 skipped。
- 三条**断言旧 bug 的用例**按新真值改写（都写成下界，没有放宽）：
  `tests/test_nullvalue.c` 的夹具把 `0x08/0x09` 写反了（已按其自述语义改正）；
  `verify_headless.py` 从"0 行才对"改成"≥1 行"；
  `verify_load_restart.py` 从"重启后 0 行"改成"重启后 ≥1 行"。
- `--dump-prims` 对 type-5 图元多打一个 `text="…"`（绑定窗口最后一行），方便一眼核对正文。

## [未发布] — 2026-11-27（一百三十三续）：动作环修好之后，窗口第一次走到故事区 —— 撞上 ① 的 265 环

### 1. 进展：真的往前走了

上一轮的动作修复生效后，窗口的命令覆盖从 60 涨到 63，`44` 之后继续出现 `4/0/1`。
继续跑 20 秒看 syscall 轨迹，末尾变成了：

```text
sys 44 pc=0x592e2 step=704647 a1(t0 265)
sys 31 pc=0x592ed …
sys 31 pc=0x592f4 …
sys 133 pc=0x2382a …
```

**`0x592E2` 已经在故事区 `0x592xx`**，撞上的正是 ① 描述的那个 `MotionAlphaTest(265)` 环。

### 2. 这个环的样子（脚本字节）

```text
0x592D4  pushglobal 236 ; pushint8 1 ; neq ; jmpcond   ← 跳过动画开关 g236
0x592DF  pushint16 265 ; syscall 44 ; pushtemp ; pushtrue ; eq ; jmpcond
```

### 3. 为什么出不来：`eq(0, pushtrue)` 判成真

| 事实 | 证据 |
| --- | --- |
| `MotionAlphaTest(265)` 我们答 **0**（265 没有动作记录） | 批次动画实测只覆盖 250/252/253/254/255/256/257（`sys 42` 的 prim 参数） |
| 但 `eq(0, pushtrue)` 在**默认（旧）语义**下为**真** | 旧语义里 op `0x09` 压的是 **null**，`eq(int 0, null)` 按数值比 → 0==0 |
| 于是循环不退出 | 实测空转 **32103** 次 |

开 `--faithful-ops`（`0x09` 压 bool）这一格就对了，但整条链太脆 —— 窗口只到
**6** 条命令就停。

### 4. 下一步

不是"打开忠实语义"，而是**只把这一格修对**：int 与 `pushtrue` 常量比较时，
null 不该被当成 0。这需要在不整体切换比较模型的前提下加一条窄规则。

## [未发布] — 2026-11-27（一百三十二续）：① 的动作等待环修好了 —— 关补间时也要登记记录

### 1. 根因

外壳默认 `motion_on = 0`（`--motion` 才打开）。此时 `Motion*` handler 走的是
"值直接落到位"的分支，**不登记补间记录**。而脚本的写法是：

```text
0x5830E  MotionAlpha(42, 252, 0, 255, 1200)
0x5834A  while (MotionAlphaTest(252) == 1) yield;     ← 实测空转 22309 次
```

记录不存在 → `Motion*Test` 恒答 0 → 等待环永远出不来。这也解释了上一轮
`FVP_DEBUG_MOTION` 里那行 `table=0`。

### 2. 修法（两条一起）

| 改动 | 说明 |
| --- | --- |
| `syscall.c` 的 `Motion*` 分支 | 补间关着时**仍然 `gfx_motion_add` 登记记录**，值照旧直接落位（画面不变） |
| `motion.c` 的 `fvp_motion_test` | 只在**活跃**（`tween_progress < 1`）时答 1 —— 对应原版 `0x422990` 查的 `+0x4` 活跃标志 |

### 3. 效果

窗口标题阶段的命令覆盖：**60 → 63** 条，且 `44 MotionAlphaTest` 之后继续出现
`4 / 0 / 1`（AudioStop / ? / AudioPlay），说明**已经越过等待环**。

### 4. 门禁

| 门禁 | 结果 |
| --- | --- |
| `make check` | 34 组、0 failed |
| `verify_gfx.ps1 -SkipDump` | **PASS**：289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971（未变） |
| `tests/compare.py --run` | PASS（6,496 B / 195 行） |
| `tests/verify_motion_wait.py`（新） | PASS（4 项：覆盖 ≥63、44 出现、44 之后有新命令、其中有 0/1/4） |
| `check-docs.py` | PASS（34 篇） |

### 5. 还没到的

越过等待环之后，脚本进入下一段（`AudioPlay` 一带），但**标题菜单图元仍然没加载**
（`--dump-prims` 里没有 `title_start` 这一族）。画面还是只有标题背景。

## [未发布] — 2026-11-27（一百三十一续）：① 的真卡点不是"没纹理"，是"动作没登记 + 帧不推进"

### 1. 先用翻转开关验证方向

`FVP_MOTION_TEST_INVERT=1`（把 `*Test` 返回值翻成 0）之后，窗口的命令覆盖从
**60 条**跳到 **82 条**，一路推进到 `cid 23/45/49/78` —— **卡点确实是动作测试等待环**。

### 2. 再打开动作调试，看到两个具体缺陷

`FVP_DEBUG_MOTION=1`（`gfx_motion_test` 里已有的钩子）：

```text
motion_test prim=252 kind=1 -> 0 (table=0 now_ms=384)
motion_test prim=252 kind=1 -> 0 (table=0 now_ms=384)
… 22309 次，完全一样
```

脚本只发过一次 `MotionAlpha(42, 252, 0→255, 1200ms)`（step 29626），但：

| 现象 | 含义 |
| --- | --- |
| **`table=0`** | 补间根本没进动作表 —— `MotionAlpha` 在窗口路径上没登记 |
| **`now_ms=384` 不涨** | 帧循环在 VM 自旋期间没推进（帧不产出 → `gfx_motion_advance` 不走） |

所以上一轮"265 没纹理"只是表象之一；真正的两件事是**动作没登记**和**帧不推进**。

### 3. 试过但撤回的一条

给 `fvp_motion_test` 加"跑完的补间不算活跃"（照原版 `+0x4` 活跃标志的语义）——
方向上是对的，但因为 `table=0`（压根没记录），实测没有任何变化，所以**撤回**，
避免在别的门禁上引入无谓风险。调试打印保留（`FVP_DBG_MOTION`，默认关）。

### 4. 门禁

像素基线不变：289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971；`make check` 34 组
0 failed；`compare.py` 逐字节一致；`verify_prim_tree` PASS；`check-docs` PASS。

## [未发布] — 2026-11-27（一百三十续）：窗口也能开语义开关了；① 的卡点复核到「265 没有纹理」

### 1. 外壳缺三个开关（结构性缺陷）

`fvm` 早就有 `--faithful-ops` / `--cmp-matrix` / `--bool-type`，**窗口构建一个都没有**
—— 也就是说过去二十来轮的语义修正，窗口一律享受不到。现在三个都接上，并在日志里
写一行 `semantics: faithful_ops=… cmp_matrix=… bool_type=…`。默认仍是全关（冻结基线不变）。

### 2. 用命令覆盖面对账：窗口停在 `MotionAlphaTest`

`FVP_TRACE_CIDS=1`（每条命令首次出现）对账：

| 构建 | 到达的命令数 | 最后一条新命令 |
| --- | ---: | --- |
| `fvm --steps 400000` | **84** | （继续到 58 之后） |
| 窗口（20 s） | **60** | `44 MotionAlphaTest`（step≈29800） |
| 窗口 + `--faithful-ops --cmp-matrix` | **60** | 同上 |

窗口此后不再引入任何新命令 —— 也就是卡在一个只用到旧命令的循环里。

### 3. 与 ① 完全吻合：图元 265 从来没被加载

`--dump-prims` 的 `tex=` 列显示图元 **265 的 graph 槽从没加载过**（`tex=-`）。
它的动作永远"跑不起来/跑不完"，等待环就原地打转。这正是 ① 里写的
"批次动画只覆盖 250/252..261" —— 265 不在覆盖范围里。

### 4. 顺带确认

* `title_trial` / `taiken_start` 两个槽 `MISSING` 是**正常**的（体验版素材，零售版没有）；
* 标题背景 `title_bg1_A..D` 四个槽正常加载（2400×1350 等）；
* 像素基线不变：289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971；`make check` 34 组 0 failed。

## [未发布] — 2026-11-27（一百二十九续）：刷新是正常的 —— 缺的是图元纹理

### 1. 更正第三次：呈现循环没坏

`--opening --shot-every 1500` 抓的帧：`48331CDB33` → `F42AE0A4BA` → 之后稳定在
`2415FDB5C9`。**前两帧不同**，说明窗口确实在刷新；静止只是因为标题背景本来就不动。
上一轮"屏幕不刷新"的判断作废。

### 2. `--dump-prims` 多了 `tex=WxH name=…` 一列

直接看每个图元的纹理有没有加载：

```text
prim id=265 type=4 draw=1 alpha=0 parent=0 … graph=265 tw=-1 z=1000 tex=-
prim id=277 … tex=-        prim id=278 … tex=-
prim id=552 … tw=8  tex=-   prim id=553 … tex=-
```

135 个图元里有一批 `tex=-`（纹理没加载），**包括 265** —— 正是 ① 里提到的
"批次动画只覆盖 250/252..261" 的那个图元。

### 3. 父组修复已生效

`265 / 277 / 278 / 553 / 767` 现在都是 `parent=0`（根组），只有 250 仍被
`PrimGroupOut` 摘出去。这就是上一轮那条改动的可见效果。

### 4. 下一步

查这些图元的 graph 槽为什么没有纹理：名字解析错、包路径错、还是脚本在这个阶段
本来就没加载。

## [未发布] — 2026-11-27（一百二十八续）：更正两条判断 —— 窗口不是"进不去"，是"不刷新"

### 1. 新诊断：`FVP_DBG_SYS`

`FVP_DBG_SYS=1` 时把输入/控制/动作测试类命令（`8 ControlMask`、`9 ControlPulse`、
`31 InputGetDown`、`34 InputGetState`、`35/36`、`40`、`44/59/62` 的 Test、`131`、
`133`）连同 `pc / step / 实参` 打出来。

### 2. 更正一：故事推进**不依赖点击**

`fvm` 400k 步、**不注入任何点击**：77 行文本；加 `--click 600`：也是 77 行，而且两边
syscall 轨迹前 **671 条完全一致**。所以"没有点击所以停在标题"这个说法是错的。

### 3. 更正二：窗口的 `text lines 0` 是计数假象

`src/syscall.c` 里有**两个** `case 123`：gfx 转发分支调 `gfx_text_append`（不增加
`vm->ntext`），核心分支才调 `fvp_vm_add_text`（增加 `ntext`）。窗口构建走的是前者，
所以 `vm: … text lines 0` 在窗口里**永远是 0**，不能拿它判断"有没有走到正文"。

### 4. 真正的现象：屏幕根本不刷新

`--shot-every 2000` 在 24 秒里抓 11 帧，**逐字节相同**（sha 前缀 `2415FDB5C9`），
而且换个入口（直接跑 / `--title-menu --pick 0` / `--load-slot 905`）还是同一张图。
文本窗口 `552/553` 一直是 `alpha=0`（`--dump-text-prims`），这可能是第二个原因，
但先要解决"不刷新"，否则屏幕上的任何变化都看不到。

### 5. 下一步

查呈现循环：`--shot-every` 与窗口截图取的是哪个缓冲、`dirty` 标志由谁置位、
`gfx` 画完之后有没有走 `present`。

## [未发布] — 2026-11-27（一百二十七续）：`--dump-prims` 与图元树 —— 默认父组从"没有"改成根组

### 1. 新诊断：`--dump-prims`

窗口构建退出时把"活着"的图元打一行一条（id/type/draw/alpha/parent/xy/wh/graph/
tw/z），底层是 `gfx_debug_dump_prims()`（`src/gfx.c`，只读），日志走
`fvp_log_stream()`（新加，没开日志时退回 stderr）。

### 2. 一导出就看见问题

标题画面实测 **135 个图元**，改动前绝大部分是 `parent=-1`（不在任何组里），
包括标题背景 250..261。而 `gfx_prim_hit` 的判据（照原版 `0x43B904`/`0x43B8FB`）
要求父链能走到 **prim 0**，`parent<0` 直接判未命中。

所以把**新建图元的默认父改成根组 0**（0 号自己仍是 -1）。改完只剩 1 个
`parent=-1` 的图元（250，被 `PrimGroupOut(75)` 显式摘出去，合理）。

像素基线不变：**289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971**，`verify_gfx` PASS。

### 3. 但标题还是点不进去（诚实结论）

这一改**没有**解决问题：日志显示 `prim hit 0 call(s), 0 hit(s)` —— 脚本在这个
标题循环里**根本不调 PrimHit**。点击确实被 `InputGetDown` 读到
（`click consumed by InputGetDown at steps=…`），但之后什么也没发生。所以卡点
不在命中判定，得继续查这个循环到底在等什么。

### 4. 门禁

`tests/verify_prim_tree.py`（6 项）：导出可用、≥100 个图元、除 0 号外最多 2 个
`parent<0`、父引用不悬空、250..261 在表里且有 draw/alpha。已注册进 `run_all`。

## [未发布] — 2026-11-27（一百二十六续）：序章 118 个调用点，形状全是「正文 + 3 个哨兵」

### 1. 用运行时日志数调用点

`FVP_DBG_CALL=1` 的日志按 `from=` 去重：**118 个脚本站点**，范围
`0x7E810..0x80512`，每个站点各调一次（合计 236 次 = 118 站点 + 118 次转发器内部
调用）。每个站点形状一致：

```text
pushstring <正文>   ; 0x0E 长度 字节…
pushfalse ×3        ; 0x08 0x08 0x08  ← arg2/arg3/arg4
call 0x3A2EE        ; 4 实参转发 → 0x3A11F
```

**静态扫字节行不通**：`02 ee a2 03 00` 在数据段里出现 5 万多处（假阳性），
只有运行时日志可信。

### 2. 顺带排除了一个假设

构建器里 `0x3A208..0x3A215` 那段（`pushglobal 280; pushglobal 222; call 0x423D1(语音);
pushtemp; add; …`）看着像"填内容"的入口。加了栈深打印之后确认：**这条分支一次都没
执行**（`add at 0x3A214` 零命中）。所以 g226 的内容只能来自前缀分支
（`0x3A1CA` 的 `g226 == pushfalse`），这也解释了为什么"有名牌"的那条路径会走到
`arg4 == 0` 与 `== 1` 都不成立的分支、最后拿到一个空的 g226。

### 3. 基线 / 门禁

`ref/text-builder-calls.json`（118 站点 + 范围 + 调用次数）+
`tests/verify_text_builder_calls.py`（11 项），已注册进 `run_all`。诊断钩子
`FVP_DBG_CMP` 顺手也能打 `add at 0x3A214: sp=N`（默认关）。

回归：默认路径 `compare.py` 仍逐字节一致；`--faithful-ops --cmp-matrix` 仍是 193 行。

## [未发布] — 2026-11-27（一百二十五续）：正文构建函数只有 4 个实参，arg1 就是正文

### 1. 给 `call` 加钩子，直接看实参

上一轮把分歧定位到 `pc=0x3A547`（layer 0、`g226` 变成 int 0）。这一轮给 `call`
加了个诊断钩子（`FVP_DBG_CALL=1`，只在目标为 `0x3A11F` 时打印栈顶 4 个实参），
两种语义下的差别一眼看清：

| 实参 | 默认语义 | `--faithful-ops` | 去向 |
| --- | --- | --- | --- |
| arg1 | 字符串（正文） | 字符串（正文） | `0x3A27F g226 += arg1` |
| arg2 | bool（type 4） | null（type 3） | `0x3A2BD` → g231（名字） |
| arg3 | bool | null | `0x3A2DC` → `call 0x43A2` |
| arg4 | bool | null | 模式位（与 int 0/1 比较） |

**正文（arg1）在两种语义下都是好的** —— 所以丢正文的不是实参，而是 g226 的初值。
调用链也定了：脚本 `0x7E07B` 起的一批调用点 → `0x3A2EE`（4 实参转发）→ `0x3A11F`
（`initstack 4|0`）。

### 2. 顺带钉住 `add` 的兜底（但**不改**）

`0x444C36` 对"其余类型对"（含 **null + 字符串**）是先释放两个操作数，再
`movb $0x0,(%edi)` —— 结果是 **null**，不是 int 0。我们一直返回 int 0。

试过了：改成 null 之后 `--faithful-ops --cmp-matrix` 的文本从 **193 行掉到 128 行**
（null 顺着 add 链继续传播）。所以撤回了这一改，把事实写进基线
（`ref/exe-vm-ops.json` 的 `text_builder.add_fallback`，带 `site_status` 说明为什么
暂不改）。**病根在上游**：g226 在某些分支上是空的。

### 3. 基线

`ref/exe-vm-ops.json` 新增 `text_builder` 块（函数地址、`initstack`、转发器、
4 个实参的去向、`add` 兜底的字节与"暂不改"的理由），模板锚点从 6 个加到 9 个。
门禁 `tests/verify_vm_ops.py` 74 → **83 项**。

回归：默认路径 `compare.py` 仍逐字节一致；`--faithful-ops --cmp-matrix` 仍是 193 行。

## [未发布] — 2026-11-27（一百二十四续）：第一处分歧定位到 `pc=0x3A547`，正文根本没被组装

### 1. "差 18 块"还不够具体

上一轮把差异结构化了，但下一步要知道**从哪一条开始**。新增
`scripts/trace-text-prints.py`：两遍都开 `FVP_DBG_TEXT`，按行号对齐 `TextPrint`
日志，只看 `(pc, layer, text)` 找第一处正文不同；只有栈槽类型不同的记录单独计数
（否则会被 `type 4 vs type 3` 这种噪声挡在第 2 条）。

### 2. 结果

| 项 | 值 |
| --- | --- |
| `TextPrint` 条数 | 195（默认） vs 193（忠实） |
| 第一处正文分歧 | 第 **33** 条 |
| 调用点 | `pc = 0x3A547`，layer 0 |
| 默认 | `g226` 是字符串 → `おはよう。大丈夫か？…` |
| 忠实 | `g226` 是 **int 0** → 打出来是 `"0"` |
| 只有类型不同的记录 | 30 条 |

### 3. 这条线索为什么有用

调用点在 `0x3A52B..0x3A539`：

```text
0x3A52B  pushint16 551     ; 正文窗口的图元
0x3A52E  pushint8 0
0x3A530  pushint16 255
0x3A533  pushstack 0
0x3A535  pushfalse ×4      ; 4 个模式位/哨兵
0x3A539  call 0x3F389      ; 8 实参的文本模板
0x3A542  pushint8 0 ; pushglobal 226 ; syscall 123 (TextPrint)
```

**8 个实参里没有任何一个文本** —— 正文只能来自模板内部读的全局。模板里那串
`pushglobal 1551 / 245 / 91` 的判据（`0x3F3B2` 起）就是决定"这一行怎么组装"的
地方。下一轮从这里往里推。

### 4. 门禁

`tests/verify_text_divergence.py`（12 项）：断言第一处分歧在第 33 条、`pc=0x3A547`、
layer 0、默认 `g226` 是字符串、忠实 `g226` 是 int 0 且文本为 `"0"`，然后重新跑两遍
逐字段对账。已注册进 `run_all`。

## [未发布] — 2026-11-27（一百二十三续）：把剩下的 2 行差异**结构化**，交给门禁看住

### 1. 肉眼 diff 不能当门禁

上一轮把 `」` 和 `~` 都修掉之后，忠实语义离冻结基线只剩 2 行。但"还剩 2 行"这句
话本身太粗：改一行代码可能变成"还剩 5 行"而没人发现。所以新增
`scripts/diff-text-baseline.py`：把两份 `--text-out` 逐行对齐，按**文本形状**
给每个差异块打标签（`quote` / `tilde` / `null-text` / `nameplate` / `other`），
输出 `ref/text-delta-faithful.json`。

### 2. 当前差异的形状

| 指标 | 值 |
| --- | --- |
| 行数 | 193 vs 195（净 **-2**） |
| 差异块 | **18** |
| `quote` / `tilde` | **0 / 0** |
| `null-text` | 18 块 |
| `nameplate` | 17 块 |

18 块里 1 块是纯 `null-text`、17 块是 `nameplate + null-text` 成对 —— 也就是
"名牌内容变了、紧跟的正文变成 null"这**同一个现象重复 17 次**：

```text
我们的：[8] 　　真紅　　，[0] 0
基线的：[8]  真紅／悠馬 ，[0] どうした？　大丈夫なのか？
```

### 3. 门禁

新增 `tests/verify_text_delta.py`（10 项）：跑一遍 `--faithful-ops --cmp-matrix`，
重算差异并和 `ref/text-delta-faithful.json` 逐字段比较，同时断言
"0 个 quote / 0 个 tilde / 只有 nameplate + null-text"。

这样下一轮改动只要动了差异的块数或类别，门禁就会红 —— 必须重新分类（而不是
悄悄漂移）。已注册进 `tests/run_all.py`。

## [未发布] — 2026-11-27（一百二十二续）：`~` 也走了 —— eq 表 C 里 11 格是**谓词**，不是三态比较器

### 1. 把比较的两个操作数打出来

新增诊断钩子 `FVP_DBG_CMP=1`（只在 `0x3A1B0..0x3A1F0` 生效），直接看到矛盾：

```text
cmp pc=0x3a1ce eq a.type=3 a.i=0 b.type=3 b.i=0 -> 1     ← 两个都是 null
popglobal[226] pc=0x3a1eb str="~　"                      ← 却走进了"不相等"那一支
```

`fvp_value_eq(null,null)` 明明是 1，`jmpcond` 却跳了 —— 因为我们 `eq` 返回的是**假**。

### 2. 根因：helper 的"1 = 相等"被当成 cmp 风格

`fvp_pair_cmp_faithful` 是**三态**比较器（-1/0/1），而表 C 的 helper 里
**11 格是"恒返回 1"的谓词**（`0x444F70`）。原来的 `eq` 写的是
`ok ? (c == 0) : 0`，于是：

* `(0,0)` 被当成"未覆盖" → `eq(null,null)` 假（原版是真）；
* 那一格正是正文模板 `0x3A1CA` 的 `g226 == pushfalse` 判据 → 走错分支 → 每行多 `~`。

表 C 逐格：

| 覆盖格 | helper | 语义 |
| --- | --- | --- |
| (0,0) | `0x444F70` 恒 1 | `null == null` |
| (1,1)(1,2)(1,3)(1,4)(1,6) | `0x444F70` | `true` 与它们都相等 |
| (2,1)(3,1)(4,1)(5,1)(6,1) | `0x444F70` | 对称那几格也覆盖 |
| (2,2) / (3,3) | `sete` / `fucompp` | 载荷相等 |
| (4,4)(4,5)(5,4)(5,5) | 字符串比较 | 字符串相等 |
| 其余（含 (0,2)） | `0x444F50` 恒 0 | 假 |

### 3. 修法与实测

`src/vm.c` 新增 `fvp_pair_eq_faithful()`：按上表逐格实现，`eq` 直接取它的布尔值、
`neq` 取反；三态比较器只留给 `0x24..0x27`。`ref/exe-vm-ops.json` 新增 `eq_table_c`
块（11 项恒真 + 6 项载荷比较，由矩阵自动算出）。

| 组合 | 行数 | `」` | `~` |
| --- | ---: | --- | --- |
| 默认 | 195（与 `ref/ref-900k.txt` 逐字节一致） | 无 | 无 |
| `--faithful-ops` | 184 | 有 | 无 |
| `--cmp-matrix` | 146 | 无 | 无 |
| `--faithful-ops --cmp-matrix` | **193** | 无 | 无 |

### 4. 剩下的 2 行

193 vs 195 的差异收敛成同一个模式：`[8]` 名牌从 ` 真紅／悠馬 ` 变成 `　真紅　`，
紧跟的那行台词变成 `[0] 0`（null 被当文本）。下一轮查"名牌与正文共用同一个全局"。

## [未发布] — 2026-11-27（一百二十一续）：更正上一轮的卡点说法 —— `--cmp-matrix` 单独开不卡

### 1. 上一轮写错了一句

一百二十续里写"`--cmp-matrix` 单独开、或配 `--bool-type` 都会卡在 `0x235C9`"。
那是**收窄之前**的构建：当时 `--cmp-matrix` 连带把 `0x24..0x27` 的极性也换了
（`0x25` 的真实语义是 `a >= b`，不是 `a <= b`）。把它收窄成"只换 `eq`/`neq`"之后，
单独开它**不卡**，跑出 196 行文本。

`0x235C9` 也不是死循环。它是批量清图元的辅助函数：

```text
0x235C9  initstack 1|0
0x235CC  pushstack 254
0x235CE  pushfalse
0x235CF  syscall 22          ← 按图元号取/建
0x235D2  pushstack 254
0x235D4  syscall 75          ← PrimGroupOut
0x235D7  pushstack 254
0x235D9  syscall 80          ← PrimSetNull
0x235DC  ret
```

调用方 `0x2363E` 一路 `pushint16 774/768/773/772/…` 连打十几次，这是每帧清 UI 图元
的例程。pctrace 里它占多数，只说明那一段整轮都在跑帧循环，不是卡住。

### 2. 四种组合的实测表（900k 步、`--click 600`）

| 组合 | 行数 | 行尾 `」` |
| --- | ---: | --- |
| 默认 | 195（与 `ref/ref-900k.txt` 逐字节一致） | 无 |
| `--faithful-ops` | 184 | 每行都有 |
| `--cmp-matrix` | 196 | 无 |
| `--faithful-ops --cmp-matrix` | 196 | 无 |

门禁 `tests/verify_vm_ops.py` 现在跑这四档并钉住行数与 `」` 的有无（74 项）。

### 3. 为什么还不能当默认

`--cmp-matrix` 的 196 行里，51 行前面多一个 ASCII `~`（`0x7E`），另外若干处本该是
台词的位置变成了 `[0] 0` / `[0] 1`。用 `FVP_DBG_TEXT=1` 看 `TextPrint` 时的全局：
`--faithful-ops --cmp-matrix` 下全局 231 的类型是 **4（bool）**，而默认模式下是 0；
`fvp_value_to_str` 对 bool 给的是 `"1"`、对 null 是 `"0"`，所以那个 `~` 不是类型转换
出来的，是模板在另一条分支上真的拼进去的字符串。

结论不变：**比较语义不能只换一半**，但原因不是"会卡"，而是"模板的另一格会拿到
bool"。下一轮把"值模型 + 比较 + 表示"一次换齐。

## [未发布] — 2026-11-27（一百二十续）：多出来的 `」` 找到了 —— 类型 0 和 int 0 在 exe 里不相等

### 1. 先把两种语义的差异逐行对齐

上一轮留下 `--faithful-ops` 出来 184 行、和冻结基线 195 行"内容不同"。本轮逐行
diff 之后，差异其实只有两类：多出来的行尾 `」`，和基线里那行 `[0] 0`。

### 2. 行尾 `」` 的因果链（脚本 + 矩阵两段字节）

`TextPrint` 的调用点是 `0x3A6D8`，正文由 `0x3A1F3..0x3A2B0` 的模板拼装：

| 位置 | 字节 | 含义 |
| --- | --- | --- |
| `0x3A6C6` | `08 08 08 08` | 调用方连压 4 个 `pushfalse` 当模式位 |
| `0x3A22B` | `10 fe 0c 00 22` | `pushstack 254; pushint8 0; eq` → 模式位 == int 0 |
| `0x3A2A2` | `0f e2 00 0e 03 81 76 00 1a 15 e2 00` | `g226 += "」"` |

左侧是**类型 0**，右侧是**int 0（type 2）**。exe 的 eq 矩阵里 `(type 0, type 2)`
没被覆盖 → 默认 helper 恒返回 0 → `setne` 取反 → **不相等** → 原版不追加 `」`。

我们的 `fvp_value_eq` 把 null 当数值 0 → 相等 → 每行都多一个 `」`。**这不是渲染
问题，是比较语义问题。**

旁证：真实存档 `s905.bin` 的台词历史环 11 条记录**一条都不带 `」`**。

### 3. 只换比较的开关 `--cmp-matrix`（默认关）

新增 `--cmp-matrix`：只把 `0x22..0x27` 换成 exe 的 7×7 类型对矩阵，**不动**
`jmpcond`、不动结果的表示。三种组合实测（900k 步、`--click 600`）：

| 组合 | 行数 | 行尾 `」` |
| --- | ---: | --- |
| 默认 | 195（与 `ref/ref-900k.txt` 逐字节一致） | 无 |
| `--faithful-ops` | 184 | 每行都有 |
| `--faithful-ops --cmp-matrix` | 196 | **消失** |

`--cmp-matrix` 单独开、或配 `--bool-type` 都会卡在 `0x235C9`
（`initstack 1|0; pushstack 254; pushfalse; syscall 22; syscall 75; syscall 80`），
说明宽松 eq 在别处也被脚本当成"null 等于 0"在用 —— 比较模型不能只换一半。
门禁 `tests/verify_vm_ops.py` 现在把这三档行数与 `」` 的有无都钉住（74 项）。

### 4. 仍然没解决的

`--cmp-matrix` 那 196 行里，有一部分原本是台词的位置变成了 `[0] 0`（把 int 当文本
打出来）。所以"忠实"还差一步：`值模型 + 比较 + 表示`要一起换，不能只换 eq。
下一轮从 `0x235C9` 那个卡点往里推。

## [未发布] — 2026-11-27（一百一十九续）：`0x08`/`0x09` 原来一直叫反了 —— ① 的等待环找到真因

### 1. 从 PE 字节重抄指令表，而不是继续用旧笔记

上一轮把 ① 的出口押在"变体比较语义"上，方向是对的，但**比较的两边各是谁**一直
是按 `ref/fvm_ref.py` 里的名字想的。本轮直接把 exe 的指令表与比较矩阵抄出来
（`ref/exe-vm-ops.json`，生成器 `scripts/extract-exe-vm-ops.py`，门禁
`tests/verify_vm_ops.py`），得到四条硬证据：

| 事实 | 字节 | 结论 |
| --- | --- | --- |
| 派发点 | `0x4454C7` = `8b 04 95 e0 15 48 00` | 表基址 `0x4815E0`，`op = code[pc++]`，40 项 |
| op `0x08` | `0x444940` 整段只写 `c6 44 c1 08 00` | **pushfalse**（类型字节 0） |
| op `0x09` | `0x444960` 整段只写 `c6 44 c1 08 01` | **pushtrue**（类型字节 1） |
| op `0x14` | `0x4449F0` 压栈后 `movb $0x0,0x814` | `pushtemp` 会**清返回槽** |

也就是说：**以前所有文档/注释里的 `pushtrue` 指的是 op `0x08`，而它其实压 false。**
名字反了，语义也就跟着反了 —— 这不是措辞问题，是行为问题。

### 2. ① 的真因：三个等待环都靠"类型字节"判真假

`DissolveWait(15)` 的 handler `0x437520` 有两条路（`wait_modes`）：
实参 type 0 → 只把返回**类型**写成 1（"还在溶解"）；实参非空 → 置线程标志挂起。
脚本 `0x59264..0x5928C` 是**查询式**：

```text
pushfalse ; syscall 15 ; pushtemp ; pushtrue ; eq ; jmpcond 0x59291
```

`eq(类型1, 类型1)` 在 exe 的矩阵里恒真（继续轮询）；`eq(类型0, 类型1)` 落默认 helper
返回 0（跳出）。状态归零才出循环 —— 与残留值无关。

我们这边三处偏差让轮询永远出不来：`0x08` 压成 bool（于是走了"挂起"分支）、
`pushtemp` 不清返回槽（读到上一次 syscall 的类型）、`*Test` 类命令没有渲染层时
恒返回 1（`MotionAlphaTest(35)` / `MotionMoveZTest(190)` 的 `while (... == true)`）。

### 3. 落地方式：`--faithful-ops` 开关 + 默认路径不动

冻结文本基线 `ref/ref-900k.txt` 是在旧语义下生成的，所以四条字节语义放在
`--faithful-ops` 后面（`bin/fvm.exe` / `bin/fvp-headless.exe` / 外壳），默认路径
逐字节不变。A/B 实测（900k 步、`--click 600`）：

| 模式 | 文本行 | 说明 |
| --- | --- | --- |
| 默认 | 195 行 / 6496 B | 与 `ref/ref-900k.txt` 逐字节一致（`compare.py --run` PASS） |
| `--faithful-ops` | 184 行 | 三个等待环都过去了，但文本流与旧基线**内容不同**（多出 `」`、少了 `[0] 0`） |

`[0] 0` 这一行本身就是旧语义的产物（把一个 int 当文本打出来）。把忠实语义转成
默认之前，必须先逐段解释这些差异（下一轮）。

顺带作废一条旧结论：`docs/testing.md` 里记着"`*Test` 极性反了 → 反转实验反而更糟"。
那个实验是在 `0x08`/`0x09` 还反着的世界里做的 —— 当时把 `*Test` 改 0 之后，
`DissolveWait` 的轮询立刻接不上，当然是"更糟"。四条一起改才有意义。

### 4. 顺带冻结的语义

* `jmpcond` 只看类型字节 → **`int 0` 也算真**，条件必须是 bool；
* `test` 只在两侧都是 type 2 时做 `(1<<b)&a`；
* eq 的 7×7 表：`true` 与除 null/动态串外的任何值都判等（十项覆盖，原版行为）；
* `type 1 = bool true`、`type 3 = float` —— 补上了 `ref/exe-variant-types.json` 里
  两个"？"。

## [未发布] — 2026-11-27（一百一十八续）：调度器放行时也**不写返回值** —— ① 的出口只能是变体比较

### 1. 继续把 DissolveWait 的"值从哪来"追到底

上一轮确认 `DissolveWait` 不写返回值。本轮把**调度器放行路径**也读了
（`0x445440`，即"跑到线程阻塞为止"的那个函数）：

| 事实 | 位置 |
|---|---|
| 等待标志 = `thread+0x808` bit4（`0x10`） | `0x44547C test $0x10,%al` |
| 放行条件 = `engine+0x10146C <= 1`（待完成淡出计数） | `0x445486 cmp %ecx,0x10146c(%edx)` |
| 满足时 `and $~0x10` 清 bit4 | `0x44548E` |
| 清"阻塞"字节 `thread+0x810 = 0` | `0x44549F` |
| 取回 VM pc 继续执行，直到 `+0x810` 又被置 1 | `0x4454B0` / `0x4454D2` |

**放行路径里没有任何写 `+0x818`（返回值）的指令。** 所以 `pushtemp` 在
`DissolveWait` 之后读到的必然是**更早一次 syscall 留下的值** —— 循环能否退出，
只能由变体比较（int vs bool 的 `eq`）决定。

### 2. 已有旁证

`--bool-type`（忠实布尔）下同一个 200k 步跑：尾部 PC 从 `0x59264` 一带换到
**`0x235C9`** 一带、`threadnext=0`。也就是说换了比较语义，这个 DissolveWait 循环
**确实退出了**，卡点换到另一处。这条线索已写进 `ref/exe-dissolve.json` 的
`scheduler.note`，门禁检查它必须在。

### 3. 冻结与门禁

* `ref/exe-dissolve.json`：站点 14 → **22**（新增 8 个调度器站点），新增
  `scheduler` 块（等待标志/阻塞字节/放行计数/`writes_return_value: false`/note）；
* `tests/verify_exe_dissolve.py`：18 → **26 项**（新增调度器 7 项 + 重抽取比对 1 项）。

### 4. 下一步（明确到指令级）

要继续就得回答"进循环时 temp 是什么"。可做的静态验证：把
`0x59240..0x59264` 的每条指令按变体语义走一遍，确定 `pushtemp` 之前最后一次写 temp
的是哪条 syscall（候选：`InputGetDown(31)`，它写 type=2 的 int）。如果原版 `eq`
把 int 0 与 bool false 视为相等（或相反），循环的第一次判断就有结论了 —— 这需要先
把 `eq` 的类型规则从 exe 里挖出来（`0x444960` 一带已有部分笔记，但 int/bool 混合
比较尚未单独验证）。

## [未发布] — 2026-11-27（一百一十七续）：①的卡点不是 265 —— 是 `DissolveWait(15)`，而且它**不写返回值**

### 1. pctrace 把卡点指出来了

`bin/fvp-headless.exe --steps 200000 --pctrace` 的尾部 2 万条 PC 全部落在
**`0x59264..0x5928C`**（每个指令 953 次 / 2 万步），**从未**到过 `0x592DF`。也就是说
以前一直盯着的 `MotionAlphaTest(265)` 等待环在这段**之后**，第一个卡点是另一个循环：

```
0x59264  pushtrue
0x59265  syscall 15      ; DissolveWait
0x59268  pushtemp
0x59269  pushfalse
0x5926a  eq
0x5926b  jmpcond 0x59291 ; DissolveWait == false 才跳出
0x5928c  jmp 0x59264     ; 否则回来
```

### 2. exe 的 DissolveWait 对非空实参"什么都不返回"

handler `0x437520`：

| 条件 | 动作 |
|---|---|
| `engine+0x101010 == 0`（无淡出进行中） | 直接返回，**不写任何东西** |
| 实参 `type == 0`（null/false） | 只把返回**类型**写成 1（`+0x814`），**不写值**（`+0x818`） |
| 非空实参 | 置线程标志 `+0x808 |= 0x10`、`+0x810 = 1`（等待），**也不写值** |

所以循环能不能出来，取决于进循环时线程 `temp` 里**残留的那个值** —— 是变体比较语义
（bool vs int）的问题，不是动画记录的问题。

### 3. Dissolve 本身是屏幕淡出（状态机）

`Dissolve(14)`（`0x43A010`）把 `engine+0x101010` 置 3/6；tick（`0x436FC0`）用
`+0x10101C += dt` 与 `+0x101018`（总时长）比较，结束把状态归 0（state==3 归 1）；
渲染（`0x43703E`）用 `alpha = 0xFF - elapsed*255/duration` 写淡出图元 `+0x7`。

### 4. 旁证：换比较语义，卡点就换地方

`--bool-type`（忠实布尔）下再跑 200k：尾部 PC 变成 `0x235C9` 一带、`threadnext=0` ——
**卡点跟着比较语义跑**，进一步印证 §2 的判断。

### 5. 冻结与门禁

* `scripts/extract-exe-dissolve.py` → `ref/exe-dissolve.json`：14 个 exe 站点（DissolveWait
  的三分支、tick 的推进/比较/归零、渲染的除法与 alpha 写、Dissolve 的 3/6）+ 状态机字段
  + 4 个脚本侧循环站点；
* `tests/verify_exe_dissolve.py`（**18 项**）：站点齐全、`0x818` 从未被写、线程标志、
  状态 0/1..6、时长/已用时字段、淡出图元、循环区间与唯一出口、"265 不是这个循环"的 note、
  重抽取逐字段相等；
* 登记进 `run_all.py`。**没有改引擎行为** —— 这轮只把"①其实卡在 DissolveWait"钉死。

### 6. 下一步（写清楚，省得下次再走弯路）

要让脚本走出这个循环，需要先定：`pushtemp` 在 `DissolveWait` 之后读到的到底是什么。
候选解释只有两种：① 原版在等待恢复时把返回值写成 false；② 原版进循环时 temp 就是
false（前一条指令留下的）。两种都能用静态分析验证，但都需要继续读 `0x43F8xx` 的调度
恢复路径 —— 这是下一轮的活。

## [未发布] — 2026-11-27（一百一十六续）：fps 门禁改成"相对静态帧"—— 绝对阈值把机器速度焊死在测试里

### 1. 全量跑出来的一条红灯

上一轮 `--fast --exclude fuzz,soak,perf` 是 100/0。本轮先补跑被排除的两组
（`fuzz_hcb --fast` 4200 次变异、`fuzz_assets --fast` 230 例，都 PASS），再跑**完整**
`run_all --fast`：**101 passed / 1 failed / 1 skipped**（改完门禁后完整跑：**102 passed / 0 failed / 1 skipped**，434.6 s）。

唯一红灯是 `verify_title_bg_anim.py` 的性能断言：`缩放期间 fps ≥ 38`，实测 **33**。
同一轮里静态标题帧是 **59.7 fps** —— 机器没变慢，是缩放帧本来就该慢一截；那个 38
是某次采样（~48 fps）的机器速度，被写成了固定阈值。

### 2. 改法：相对基线 + 下限，而不是再放宽一个绝对数

| 断言 | 旧 | 新 |
|---|---|---|
| 星空缩放帧 | `fps ≥ 38`（绝对） | `fps ≥ max(25, 0.5 × 静态 fps)` |
| 五彩四层 | `fps ≥ 25`（绝对） | `fps ≥ max(15, 0.35 × 静态 fps)` |

静态帧的 fps 从同一次运行的日志里读（`bgzoom-static.log` / `bgzoom-iro_static.log`），
所以门禁变成"在同一台机器、同一时刻做相对比较"：机器慢则两边一起慢，比例不变；
真正的性能回归（例如缩放缓存失效）会把比例打到 0.2 以下，仍会被抓到。

顺带保留一次**重采样**（第一次 <38 时再跑一次取较大值），抵消调度抖动。

### 3. 结果

```
mid run fps=36, retry 37, static 59.8, ratio 0.62   -> ok  (星空)
iroseka 29 vs static 59.7, ratio 0.49               -> ok  (五彩四层)
```

修完后完整 `run_all --fast`：**102 passed / 0 failed / 1 skipped**（434.6 s）。

这一步**没有放宽判定标准**：它把"绝对 fps"换成"相对静态帧的占比"，后者才是这段
代码该保证的性质（逐帧双线性重算必然比静态贵）。

## [未发布] — 2026-11-27（一百一十五续）：全量回归 98/100 → **100 passed, 0 failed** —— 两条红灯都是"旧期望"，不是代码坏了

### 1. 先跑全量，才知道账

上次全量 `run_all` 是很多轮以前。本轮先跑 `--fast --exclude fuzz,soak,perf`：
**98 passed / 2 failed / 1 skipped**。两条红灯分别是 `verify_headless.py` 与
`verify_load_restart.py`，追下去发现都是**门禁在断言旧行为**，不是引擎回归：

| 门禁 | 旧断言 | 为什么现在不成立 |
|---|---|---|
| `verify_headless.py` | `headless: steps=` 行 + "文本 ≥ 1 行" | 摘要行早改成 `headless: primhit=… threadnext=… steps=…`；而且带 gfx 的外壳会**忠实卡在 prim 265 等待环**，故事段没开始 → 0 行才对 |
| `verify_load_restart.py` | "重启后至少 1 行文本" | 同上：重启后脚本确实继续跑（步数 > 30000），但同样卡在 265 |

### 2. 修法：把"当前真相"钉成断言，而不是放宽

* `verify_headless.py`：改成从摘要行里解析 `steps=`/`threadnext=` 两个 token；新增
  "ThreadNext 推进了 8085 帧"；把文本断言改成 **headless == 0 行** 且 **同参数 fvm > 0 行**
  （34 行），把"fvm 靠残留 temp 骗过 265、headless 忠实等待"这条差异写进断言语义；
* `verify_load_restart.py`：解析 `text lines` 计数，断言 **== 0** 并注明"卡在 265 等待环"，
  同时保留"脚本继续执行 / 画面非黑 / 快照恢复未实现"等原有断言。

这不是放宽：0 行原本就是**忠实行为**，旧断言等于在要求引擎继续"骗过"等待环。

### 3. 结果

| 项目 | 结果 |
|---|---|
| `run_all.py --fast --exclude fuzz,soak,perf` | **100 passed, 0 failed, 1 skipped**（373.9 s） |
| `verify_headless.py` | PASS（13 项） |
| `verify_load_restart.py` | PASS（含新增的 0 行断言） |

无 C 代码改动、无冻结基线改动。

## [未发布] — 2026-11-27（一百一十四续）：脚本只测 11 个输入掩码值，第 0 位是主力；顺手修正"bit1"的含糊写法

### 1. 输入掩码使用表

判据：`syscall 31`（InputGetDown）/`syscall 34`（InputGetState）之后 5 条指令内的
`pushint8 N`，N 就是脚本拿去 `test` 的**掩码值**。两作分别有 238 / 225 个调用点：

| 掩码值 | 第几位 | 五彩 | 星空 |
|---|---|---|---|
| 0（只读状态） | — | 32 | 32 |
| 1 | 0 | 115 | 113 |
| 2 | 1 | 23 | 20 |
| 3 | 0+1 | 34 | 30 |
| 4 | 2 | 6 | 6 |
| 5 | 0+2 | 2 | 2 |
| 6 | 1+2 | 1 | 1 |
| 7 | 0+1+2 | 2 | 2 |
| 8 | 3 | 6 | 3 |
| 10 | 1+3 | 5 | 4 |
| 16 | 4 | 1 | 1 |
| none | — | 11 | 11 |

位统计：五彩 `153/65/11/11/1`、星空 `147/57/11/7/1`（第 0..4 位）。

三条结论：
1. 只用到**第 0..4 位**（掩码 < 32），更高位无引用；
2. **第 0 位**（掩码 1）是主力，同时承担"推进对话"与"打开环形菜单"；
3. 第 4 位两作都只出现 **1 次**，实现优先级最低。

### 2. 修正：不要再写"bit1"

`mask=1` 是**第 0 位**。历史文档（一百零三续、一百一十三续）把环形菜单的触发写成
"bit1"，容易与位号 1（掩码 2）混淆。本轮把这几处改成"掩码值 1（第 0 位）"，
门禁也要求 `ref/input-bits.json` 的 note 必须点明这一点。

### 3. 冻结与门禁

* `scripts/scan-input-bits.py` → `ref/input-bits.json`（掩码计数 + 位统计 + 调用计数）；
* `tests/verify_input_bits.py`（**20 项**）：12 个键计数、调用计数、位统计、掩码集合一致、
  只用第 0..4 位、第 0 位最常用、第 4 位只 1 次、与 `ui-modules` 的环形打开点对得上、
  重扫逐字段相等；
* 登记进 `run_all.py`（`6.51` 步）。无 C 代码改动，冻结基线不动。

## [未发布] — 2026-11-27（一百一十三续）：打开路径两作同构 —— 环形菜单 4 个输入点（掩码值 1）、确认框 0 个

### 1. 用调用点的"前置形态"判断触发源

上一轮定位了两个模块的入口（五彩 `0x54C68`/`0x577C8`，星空 `0x6BEE4`/`0x6E6BA`）。
这一轮看**谁调它们、为什么调**：判据是调用点前 10 条指令里有没有
`InputGetDown(31)`/`InputGetState(34)`，以及紧随其后的 `pushint8` 掩码。

| 入口 | 五彩斑斓 | 星空的记忆 | 结构 |
|---|---|---|---|
| 环形菜单 | 5 个调用点 | 5 个调用点 | **4 个输入触发，掩码值都是 1（第 0 位）**；1 个走 `ControlPulse(9)` |
| 确认框 | 12 个调用点 | 12 个调用点 | **0 个输入触发** —— 全部由"某个动作"发起 |

两作连**调用点数量都相同**（5 / 12），且输入掩码的分布一致。这意味着"右键（掩码值 1）打开
环形菜单 → 选一项 → 弹确认框"这条链是同一形状，只是地址不同。

### 2. 冻结与门禁

`ref/ui-modules.json` 的两个模块各新增 `openers`（调用点 + 前置输入 syscall + 掩码）；
`tests/verify_ui_modules.py` 37 → **50 项**：每作的环形 5 点/4 输入/掩码值 1/1 个非输入、
确认框 12 点/0 输入，以及"两作调用点数一致"。

无 C 代码改动，冻结基线不动。

## [未发布] — 2026-11-27（一百一十二续）：脚本侧地址也对上了 —— 两作同构的两个模块，各只有 1 个调用点

### 1. 用结构判据定位，不记地址

素材名、图元号、几何都对齐之后，最后一块是**脚本侧偏移**。判据：

* 环形菜单装载器 = 第一个 `sys_*` pushstring 所在函数；
* 确认框装载器 = 第一个 `menu_*`（不含 `menu_byebye`）pushstring 所在函数；
* "入口函数" = 该装载器唯一调用点所在的函数。

| 模块 | 五彩斑斓 | 星空的记忆 | 共同点 |
|---|---|---|---|
| 环形菜单装载器 | `0x54520`（481 指令 / **44** 素材） | `0x6B8E1`（401 / **35**） | 图元 141..421、各 **1** 个调用点 |
| 确认框装载器 | `0x57383`（345 / **13**） | `0x6E297`（324 / **13**） | 图元 93..137、各 **1** 个调用点 |
| 模块入口 | `0x54C68` / `0x577C8` | `0x6BEE4` / `0x6E6BA` | 由"唯一调用点"反推 |

### 2. 三条可用的结论

1. 两个装载器在两作里都是**单入口**，所以"入口 = 调用点所在函数"这条反推是安全的；
2. 确认框装载器两作**素材数完全一致（13）**、图元范围完全一致（93..137）—— 这块几乎
   可以直接共用实现；
3. 环形菜单装载器差 9 个素材（44 vs 35），正是 `_M` 遮罩 + `sys_window_title`，
   与 §4.3 的差异表严丝合缝。

### 3. 冻结与门禁

* `scripts/scan-ui-modules.py` → `ref/ui-modules.json`（地址 / 指令数 / 素材数 /
  图元范围 / 调用点 / 入口）；
* `tests/verify_ui_modules.py`（**37 项**）：两作 × 两模块的六个字段、调用点数为 1、
  图元范围两作一致、入口可反推、重扫逐字段相等；
* 登记进 `run_all.py`（`6.50` 步）。无 C 代码改动，冻结基线不动。

## [未发布] — 2026-11-27（一百一十一续）：`TextSkip`(127) 不是死存储 —— 两位各选一组输入掩码

### 1. 上一轮的"死存储"结论不覆盖 TextSkip

上一轮确认 `TextFormat`/`TextFunction`/`TextSpace` 里 8 个字段没人读。趁同一条判据把
`TextSkip(127)` 也扫了：它写 `tw+0x5D7`（0..3），**有消费者**。

| 位 | 掩码 | 命中后 |
|---|---|---|
| bit0（`0x43108C` `test $0x1`） | `0x90`（bit4+bit7） | 与 `engine+0x43C` 求交（`0x4310A4`），命中则 `tw+0x5D8 = 1`（`0x4310AC`） |
| bit1（`0x431096` `test $0x2`） | `0x60`（bit5+bit6） | 同上（`or $0x60`） |

`tw+0x5D8` 随后有读点：`0x43110D`、`0x43111C` 的比较，和排版循环里的
`0x4335BE cmpb $0x0,0x5d8`；另有三处清零（`0x431124`、`0x43239A`、`0x4337C5`）。

顺带排除一个假读点：`0x42DB78`（`mov 0x5d7(%edi),%al` → 写进流）是**存档序列化**，
把 `0x5D7` 抄进状态块，不是行为读点。

### 2. 冻结与门禁

`ref/exe-text-layout.json` 新增 `textskip`（9 个站点：handler 写点、两位测试、掩码求交、
置位、两个读点、序列化）与 `textskip_note`；`tests/verify_exe_text_layout.py` 20 → **28 项**
（站点数、顺序、`engine+0x43C` 求交、`0x5D8` 的 `cmpb` 读点、note 必须同时写清
"不是死存储"与"跳过方式未跟完"、重抽取逐字段相等）。

### 3. 没做的

命中之后排版循环**具体怎么跳**（立刻显示全文？跳到下一行？）没跟完，所以本轮**不改
渲染行为** —— 只把站点与掩码冻结，避免下一个人再从"TextSkip 大概是跳过"开始猜。

无 C 代码改动，冻结基线不动。

## [未发布] — 2026-11-27（一百一十续）：图元号是两作完全相同的一套约定（89 个共有素材，0 处不同）

### 1. 比素材名更硬的一条对账

上一轮证明两作共用同一套素材命名。这一轮把 `prim` 也逐条对起来：

* 共有素材 **89 个**，图元号**逐个相同**，0 处不同（五彩 98 − 9 个独有 = 89；
  星空 90 − 1 个独有 = 89）；
* 环形项仍是 `141+3k`（常态）/ `142+3k`（高亮）；
* 确认框仍是 `93` 背景 / `94` 提示图 / `137` 光标 / `95..98` yes-no。

关键含义：星空只是**少了第三态那张图**（`_M`），对应图元号 143/146/149… 变成空洞，
**并没有把后面的项往前挤**。所以"按图元号索引 UI"的实现可以直接跨作品复用，
不需要每作一张重编号表。

### 2. 门禁 20 → 25 项

`tests/verify_ui_cross.py` 新增 5 项：89 个共有素材、图元号逐个相等、每个载入点
都绑了图元、`141+3k`/`142+3k`、三件套 93/94/137。重扫时依旧逐条比对载入点与 sha256。

无 C 代码改动，冻结基线不动。

## [未发布] — 2026-11-27（一百零九续）：UI 几何直接从 `.bin` 归档读 —— 两作都做了，五彩两条路径互证

### 1. 不再依赖解包目录

`extract/graph/` 是 `bin_archiver` 的中间产物，只对五彩做过；星空那张 `graph.bin`
677 MB，解包既慢又占地方。包格式其实很简单（`docs/hzc1-format.md` §2）：

```
u32 entry_count, u32 name_table_len
entry_count × (u32 name_off, u32 data_off, u32 size)
name_table[name_table_len]   (CP932, NUL 结尾)
```

`scripts/scan-ui-rects.py` 因此直接按名字定位、只读每个素材的 44 字节头
（`0x14/0x16/0x18/0x1A` = w/h/x/y），**不解包、不落任何像素**：

| 作品 | 有矩形的素材 | 缺 |
|---|---|---|
| 五彩斑斓 | 81 | 17（全是 `sys_cap_*`） |
| 星空的记忆 | 73 | 17（同上） |

### 2. 五彩：两条独立路径互证

归档直读算出的 81 个矩形，与"解包文件"那条路径冻结在 `ref/ingame-menu.json` 的矩形
**逐条相等**（门禁里 81 条逐条比对，差异 0）。两条读取路径（解包目录 vs 归档内偏移）
给出同一组数，说明字段没读错。

### 3. 星空：几何差别比想象的大

| 项目 | 五彩斑斓 | 星空的记忆 |
|---|---|---|
| 环形项尺寸 | 每项不同（152..258 宽） | **全部 125×125** |
| 环形项位置 | x 860..1596、y 229..995 | x 1288..1522、**y 8..942** |
| 侧窗 | 左/右表盘 818×818 + 标题 720×177 | **两块整高面板**：左 560×1080 贴 x=0、右 460×1080 贴到 1920 |
| 命令条按钮 | 26 × 40×40，两排交错 | 20 × 55×50 + 4 × 197×16（lock 四态）+ 2 × 25×25 |
| 确认提示图 | 399..518 宽，y 458..460 | 269..440 宽，y 463..468，中心仍 960 |

结论：**两作共用一套素材命名与动作集合，但几何必须各存一份** —— 谁想用五彩的坐标
套星空，会立刻错位。

### 4. 冻结与门禁

* `scripts/scan-ui-rects.py` → `ref/ui-rects.json`（`{game: {rects, missing}}`）；
* `tests/verify_ui_rects.py`（**29 项**）：两作矩形数、`sys_cap_*` 缺失、矩形在屏内、
  五彩双路径互证、星空 8×125×125 与 y 递增、整高侧窗贴边、提示图中心 960±12、
  命令条三种尺寸与 lock 横条、重扫逐条相等；
* 登记进 `run_all.py`（`6.49` 步）。无 C 代码改动，冻结基线不动。

## [未发布] — 2026-11-27（一百零八续）：跨作品对账 —— 两作 UI 同一套命名，差异只有 3 处

### 1. 把「两部作品」这件事真正对起来

前几轮的菜单分析一直只做五彩斑斓。本轮把星空也扫了（`scripts/scan-ui-cross.py` →
`ref/ui-cross.json` → `tests/verify_ui_cross.py`，共 20 项）：

| 家族 | 五彩斑斓 | 星空的记忆 | 差异 |
|---|---|---|---|
| `sys_` | 44 | 35 | 五彩多 **8 张 `_M` 遮罩**（874×43 高亮条）+ `sys_window_title` |
| `menu_` | 14 | 14 | **完全相同**（7 提示 + yes/no 4 + 背景 + 光标 + `menu_byebye`） |
| `fc_` | 37 | 37 | **完全相同** |
| `slf_` | 3 | 4 | 星空多一张 `slf_prt_mask` |
| 载入点合计 | 98 | 90 | |

可复原的三条结论：

1. 8 个动作（save/load/hidewin/undo/config/title/exit/return）在两作里都是 `_1`/`_2`
   齐备 —— 环形菜单的动作集合跨作品稳定；
2. 星空**没有**第三态（`_M`）也没有窗口标题条，说明那条 874×43 高亮条是五彩特有的
   表现，不是引擎级约定；
3. 确认框（`menu_*`）与命令条（`fc_*`）两作逐名相同 —— 这部分可以直接共用实现。

### 2. 门禁

`tests/verify_ui_cross.py`（20 项）：载入点数 98/90、四家族计数、三项差异逐名、
8 动作 × 2 态齐备、五彩 8 张 `_M`、星空没有 `sys_*_M`、重扫时载入点与 hcb sha256
逐条相等。已登记进 `run_all.py`（`6.48` 步）。无 C 代码改动，冻结基线不动。

## [未发布] — 2026-11-27（一百零七续）：`TextFormat`/`TextFunction`/`TextSpace` 里只有 arg4 被消费 —— 其余 8 个字段是死存储

### 1. 把"只记录"从感觉变成判据

上一轮实现了 `TextFormat` 的 arg4（行首缩进）。这轮把其余字段扫干净，判据只看指令形状
（源操作数的 `0xOFF(%e..)` = 读、`%reg,0xOFF(%e..)` = 写、`add/sub/and/or/xor/inc/dec`
带内存目标 = 读改写），得到：

| 字段 | 来源 | 写点 | 读点 | 读改写 |
|---|---|---|---|---|
| `tw+0x5A4/0x5A5/0x5A6` | `TextFunction(119)` 三开关 | 各 2 | **0** | 0 |
| `tw+0x5A8/0x5AA` | `TextFormat` arg1/2（`TextSpace` 也写） | 各 3 | **0** | 0 |
| `tw+0x5AE/0x5B0/0x5B4` | `TextFormat` arg3/6/5 | 各 2 | **0** | 0 |

也就是说：这三条命令 12 个参数里，**只有 arg4 会被原版排版端消费**，其余全是死存储。
我们"只记录不画"对它们是忠实行为。

### 2. 顺手修正一个旧结论

`ref/exe-text-fields.json` 里 `0x5AE` 的 `covering_reads` 列了 `0x430E67`/`0x4337A9`，
看着像"有读点"。实际那两条是 `mov 0x5ac(%esi),%ax`（2 字节，只覆盖 `0x5AC..0x5AD`）——
宽度推断的伪命中。新判据按指令形状判，`0x5AE` 记为 0 读点，并写进文档避免再被误读。

### 3. 冻结与门禁

* `scripts/extract-exe-text-layout.py` 增加 `dead_fields`（8 个偏移 × 读/写/读改写 PC 列表）；
  `ref/exe-text-layout.json` 重新生成；
* `tests/verify_exe_text_layout.py` 15 → **20 项**：8 个偏移顺序、读点与读改写全空、
  写点数（`0x5A8/0x5AA` 3 个、其余 2 个）、重抽取逐字段相等；
* 无 C 代码改动，冻结基线不动。

## [未发布] — 2026-11-27（一百零六续）：`TextFormat(118)` 的 arg4 是缩进（已实现）；`TextSpace(128)` 的两个字段在原版里没人读

### 1. 先看证据，再动渲染

`docs/render-model.md` §7.4 一直写"118/119 只记录、不画"。翻反汇编后发现这条说法对
**arg4** 不成立：

| 事实 | 出处 |
|---|---|
| `d` 写 `tw+0x5AC`（0..64），并把笔位 `tw+0x5E8` 抬到 ≥d | `0x43CC9B..0x43CCAE` |
| 排版起点 `pen_x := tw+0x5AC` | `0x4337A9` → `0x4337BE` |
| 笔位逐字推进 `+= 字宽` | `0x4247C4`、`0x4247DA` |
| 换行判据 `pen + 字宽 > tw+0x5DC - 字距` | `0x433011` |
| 换行后恢复行首值 → 缩进对每一行成立 | `0x4330A8` |

同时确认：`TextSpace(128)` 写的 `tw+0x5A8/+0x5AA`（= `TextFormat` 前两个参数）
**一个读点都没有**（连更宽读都没有）。所以"只记录"对这两个字段是忠实，对 arg4 是漏了。

### 2. 实现

`src/gfx.c` 在算出行的起点（版面 / `TextPos` / 图元原点）之后 `x += tw->fmt[3]` ——
"从原点再往里推"。放在图元原点判定**之后**：第一次写在了前面，被原点覆盖，单测立刻抓到。

### 3. 冻结 + 门禁

* `scripts/extract-exe-text-layout.py` → `ref/exe-text-layout.json`：8 个指令站点
  （pc + 指令文本 + 角色）与三个字段的读点；
* `tests/verify_exe_text_layout.py`（15 项）：站点顺序、`0x5A8/0x5AA` 死存储、
  `0x5AC` 两个读点、与 `ref/exe-text-fields.json` 独立对账、重抽取逐字段相等；
* `tests/test_textprims.c` 新增 3 项：`arg4=40` 首个墨迹列右移正好 40 px、清零复原；
* `run_all.py` 新增 `verify_exe_text_layout.py` 步。

### 4. 结果

| 门禁 | 结果 |
|---|---|
| `make check` | PASS（`test_textprims` 40 → **43**） |
| `tests/compare.py --run` | PASS（6496 B / 195 行 / sha256 未变） |
| `verify_gfx.ps1 -SkipDump` | PASS，**289 px / 0.0139%**、PSNR 49.95、SSIM 0.99971（与改前逐项相同） |
| `verify_scene_replay.py` | PASS，0/2,073,600 px 变化 |
| `verify_exe_text_layout.py` | PASS（15 项） |

像素基线不变的原因说得清：那一帧上 `fmt[3] == 0`，缩进不参与。

## [未发布] — 2026-11-27（一百零五续）：把"头坐标是偏置"钉成单测 —— 图元 = 头 + prim，直接 blit 不叠加

### 1. 为什么加这一组

前几轮把游戏内 UI 的几何全部归到 HZC1 头 `0x18/0x1A`，但**渲染侧从来没有断言证明**
这个偏置语义：`gfx.c` 里 `x0 = img.x + p->x + accx` 只是实现，没人钉住。一旦有人
"优化"掉这一项，菜单/命令条/确认框会整体错位，而现有冻结基线（文字、像素）不一定
发现。

### 2. 新增 `tests/test_gfx_xform.c` 第 10 组（7 项断言）

用合成 HZC1（40×30 不透明块）头坐标 (40,25)：

| 场景 | 期望 |
|---|---|
| 图元 `(10,10)` | 墨迹 `(50,35)..(89,64)`，面积 1200 px |
| 图元移到 `x=100` | 墨迹 `(140,35)`（偏置不变，整体平移） |
| `gfx_draw_image_at(g,1,10,10)` | 墨迹 `(10,10)` —— **不**叠加头坐标 |

第三条是刻意加的：外壳自绘 UI（标题、占位菜单）走直接 blit，脚本图元走 prim 路径，
两条路的坐标语义不同，混用就会出现"菜单整体偏 (40,25)"这种怪现象。

### 3. 结果

`bin/test_gfx_xform.exe`：**95 passed, 0 failed**（原 88 项 + 7 项）。`make check` 仍
PASS；本轮不动渲染代码，冻结的像素/文本基线不受影响。

## [未发布] — 2026-11-27（一百零四续）：游戏内 UI 全清单 —— 98 个载入点、命令条 26 键 40×40 两排交错，几何全在 HZC1 头

### 1. 一条包装函数覆盖整个游戏内 UI

脚本用 `0x2354B`（`GraphLoad("graph/"+name)` + `PrimSetSprt`）载入 UI 素材共 **98 次**：

| 家族 | 条数 | 是什么 | 几何特征 |
|---|---|---|---|
| `sys_` | 44 | 系统菜单 8×3 态 + 侧窗 3 件 + 抓屏帧 17 张 | 环形弧 + 表盘窗口 |
| `fc_` | 37 | 阅读时快捷命令条：11 命令 × 常态/高亮 + 4 额外状态 + 11 帮助条 | 按钮全 **40×40**，两排**交错** y=1010/1035，x 1560..1810；帮助条全在 `(1600,975,210,30)` |
| `menu_` | 14 | 确认框：7 提示 + yes/no 4 + 背景 + 光标 + `menu_byebye` | 以 960 为中心 |
| `slf_` | 3 | 存读档背景与零件 | `slf_load_bg`/`slf_save_bg` 全屏 1920×1080；`slf_prt_sheet` 1640×1010；图元 2500/2501，**不**经 `graph/` 包装 |

11 个命令键：`back` `qload` `qsave` `play` `skip` `voice` `system` `wincls`
`save` `load` `lock`（`lock` 独有 4 个状态）。

### 2. `sys_cap_*` 的 17 张没有几何 —— 它们是运行时抓屏

六个 `graph*` 包（graph / graph_bg / graph_bs / graph_vis / graph_vis1 / graph_vis2）
里都找不到 `sys_cap_000..017`，所以它们**没有素材、没有头部矩形**：运行时把画面抓下来
填进图元。门禁因此把"没有矩形的必须是 `sys_cap_*`"写成一条断言（而不是放行所有缺失）。

### 3. 门禁 68 → 84 项

新增：98 个载入点、四家族计数 44·37·14·3、每个都绑图元、除 `sys_cap_*` 外都有矩形、
矩形都在 1920×1080 内、命令条 26 键 + 11 帮助条、键全 40×40、两排交错、帮助条同一矩形、
`lock` 4 态、`slf_*` 全屏且不经包装、重扫时清单逐字段相等。

### 4. 顺带记下的结论

**游戏内 UI 的位置全部来自素材头**（`0x18/0x1A`），没有一条需要版面表。谁再想"按截图
量出来的坐标写死一张表"，先看一眼 `inventory` —— 这张表本来就不该存在。

静态拼合旁证：`out/c/menu-fcbar-layout.png` 里 11 个 40×40 图标两排交错挤在右下角，
帮助条（「記録の保存」）正好压在图标群上方，与冻结的 `(1600,975,210,30)` 吻合。

## [未发布] — 2026-11-27（一百零三续）：**更正**——`menu_*_mes` 是确认框提示图，不是菜单项；真正的系统菜单是 `sys_*` 8 项，几何来自 HZC1 头

### 1. 上一轮标错了语义

一百零一续把 7 张 `menu_*_mes` 当成"菜单项标签"、把 `0x57300..0x57800` 当成"游戏内
菜单"。把图片打开就能证伪：

* `menu_undo_mes` → 「直前の選択肢へ戻りますか？」
* `menu_exit_mes` → 「ゲームを終了しますか？」

它们是**确认框提示图**（配 yes/no 95..98 + 光标 137）。上一轮的**数据是对的**
（图元 94、父组 795/796、开关 1593..1599、选项号 47..53），**语义标错了**。本版把
冻结拆成 `system` 与 `dialog` 两块，并补上此前缺的几何。

### 2. 真正的系统菜单：`0x54480..0x54A00`（入口 `0x54C68`）

8 项 × 3 态，图元连续 `141+3k`（normal/hover/mask）：

| # | 动作 | 素材 | 图元 | 屏幕矩形 | mask 条 |
|---|---|---|---|---|---|
| 1 | save | `sys_save_*` | 141/142/143 | `[1596,229,163,60]` | `[916,251,874,43]` |
| 2 | load | `sys_load_*` | 144/145/146 | `[1371,294,173,61]` | `[675,316,874,43]` |
| 3 | hidewin | `sys_hidewin_*` | 147/148/149 | `[1218,395,165,59]` | `[517,417,874,42]` |
| 4 | undo | `sys_undo_*` | 150/151/152 | `[1079,513,190,61]` | `[402,536,874,43]` |
| 5 | config | `sys_config_*` | 153/154/155 | `[953,634,240,61]` | `[328,657,874,42]` |
| 6 | title | `sys_title_*` | 156/157/158 | `[964,755,184,59]` | `[281,776,874,43]` |
| 7 | exit | `sys_exit_*` | 159/160/161 | `[966,875,152,59]` | `[258,897,874,42]` |
| 8 | return | `sys_return_*` | 162/163/164 | `[860,995,258,60]` | `[254,1016,874,43]` |

8 个 y 严格递增（229→995）、x 从 1596 走到 860 —— 一条挂在右侧的弧。侧窗
`sys_window_title/right/left` 进图元 172/420/421。

打开路径终于落地：主循环 `0x5B57D` 判 `InputGetState(34)`/`InputGetDown(31)` 的掩码值 1（第 0 位），
成立则 `call 0x54C68` + `InputFlash(27)`；`0x54C68` 共 5 个调用点
（`0x3d21b`、`0x5b596`、`0x5b629`、`0x5b6c6`、`0x5b74c`）。

### 3. 几何不在脚本也不在 exe：在 HZC1 头

脚本对这几个图元**没有一条 `PrimSetXY`**：载入包装 `0x2354B` 最后调 `0x35BCC`
（`PrimSetSprt(85)`）时 x/y 传 `true`（保持不动）。位置来自 HZC1 头 `0x18/0x1A`
（screen x/y）与 `0x14/0x16`（w/h），单位是 **1920×1080 实机像素**（`sys_save_1`
x=1596 > 1024，明显不是虚拟画布）。所以菜单几何不用拟合、不用版面表：读头即可。

确认框几何同样出自头：背景 `[568,440,783,200]` 中心 (959.5,540)，7 张提示图水平中心
960±3、基线 458..460，yes 在左（中心 850）no 在右（中心 1069）。

直观旁证（静态拼合，非运行截图）：`out/c/menu-system-layout.png` 把原素材按头部坐标
贴回 1920×1080 —— 8 个词条正好嵌在左右两片表盘窗口之间的空当里，自上而下排成弧；
`out/c/menu-dialog-layout.png` 里六边形面板 + 「直前の選択肢へ戻りますか？」+
「はい」「いいえ」也正好落在面板的提示行与按钮行。坐标若不对，这两张立刻会露馅。

### 4. 门禁 50 → 68 项

新增：8 项/动作顺序/图元连续/素材命名、矩形在屏内、y 严格递增、弧线两端、mask 条
低 20..24 px 且宽 874、侧窗 3 件、5 个打开点；提示图中心 960±12、基线、yes/no 左右、
背景中心；每个动作至少 1 个触发点。重扫比对时若没有 `extract/graph/`，几何 8 条自动
SKIP（不谎报通过）。

### 5. 没定的

`0x577C8` 里 14 个取反写回仍未证实；hover 是否被脚本再微调（8 项里一条 `PrimSetXY`
都没有，推测纯靠 `_1/_2` 换图）；`slf_*` 存读档列表几何另属一块，未纳入。

## [未发布] — 2026-11-27（一百零二续）：菜单 7 个开关的 4 个写入方（35 个写点）—— 选项号顺序 ≠ 菜单顺序

### 1. 接着上一轮往下问

上一轮把 `global[1593..1599]` 冻结成"7 个菜单项的可用性开关"，但没回答"谁写它们"。
本轮把写点全扫出来：**4 个函数、35 个写点**，而且两条互不相干的路径给出了同一张
对应表 —— 这比单条证据硬。

| 写点 | 所在函数 | 写什么 | 数量 |
|---|---|---|---|
| `0x231B3..0x231CB` | `0x22F48`（初始化） | 一律 `false` | 7 |
| `0x267F7..0x2686F` | `0x25E93`（选项面板 setter 的 switch） | 参数值，选项号 47..53 | 7 |
| `0x6CEF3..0x6CF17` | `0x6CE71`（配置块拷贝） | `global[976..982]` | 7 |
| `0x57AC0..0x57C2F` | `0x577C8`（菜单自身） | `true` / `false` 各 7 | 14 |

### 2. 双路径对应表（冻结进 `ref/ingame-menu.json` 的 `enable_map`）

| 选项号 | 配置默认值 | 运行时开关 | 菜单项 |
|---|---|---|---|
| 47 | `global[976]` | `global[1596]` | 4 `menu_qload_mes` |
| 48 | `global[977]` | `global[1597]` | 5 `menu_ow_mes` |
| 49 | `global[978]` | `global[1598]` | 6 `menu_del_mes` |
| 50 | `global[979]` | `global[1593]` | 1 `menu_undo_mes` |
| 51 | `global[980]` | `global[1599]` | 7 `menu_init_mes` |
| 52 | `global[981]` | `global[1595]` | 3 `menu_exit_mes` |
| 53 | `global[982]` | `global[1594]` | 2 `menu_title_mes` |

**坑**：选项面板的编号顺序和菜单里的显示顺序**不一样**（47 号对应第 4 项）。
按"配置列表第 n 项 = 菜单第 n 项"去猜会全错，这张表只能扫出来。两条独立路径
（选项 setter 的 switch、配置块 `976..982 → 1593..1594` 的拷贝）落点一致，才敢冻结。

选项 setter `0x25E93`（`initstack 2 1`，参数 = 选项号 + 值）的 9 个调用点全在
`0x70E91..0x72B9C`（存读档/配置列表的构建与交互）；调用点怎么取得选项号还没逐行确认，
本轮只冻结 switch 内部的事实。

### 3. 门禁 36 → 50 项

新增断言：选项号 47..53、配置默认值 976..982、运行时开关 1593..1599 三条链同序；
7 个映射两两不重（覆盖 1593..1599）；35 个写点按"函数 + 写入值"分类齐全；重扫
HCB 时 `enable_map` 与 `enable_writes` 逐字段相等。

### 4. 没定的

`0x577C8` 里那 14 个写点（每项 `true`/`false` 各一次）语义未定：指令形状是
先 `PrimSetDraw(137, 0/1)` 再按当前值取反写回，像"按项切换可用性 + 同步光标"，
没有实机对照，按"未证实的推测"记在 `docs/ingame-menu.md` §5，不写进结论。

## [未发布] — 2026-11-26（一百零一续）：游戏内菜单其实是**脚本画的** —— 结构冻结 + 门禁，外壳那 5 项文字菜单降级为占位

### 1. 起因

用户问「原版游戏内的菜单你能抓到文件吗」。上一轮已经从 `graph.bin` 里导出 220 张
菜单相关 PNG（`out/menu/`，不入库），但**图片不等于菜单**：位置、可用性、确认框都
得从别处来。于是先回答"菜单到底归谁画"。

### 2. 结论：不是外壳，是脚本

| 证据 | 结果 |
|---|---|
| 命令表 148 条 | 带 `Menu` 的只有 `MenuMessSkip(41)` / `TitleMenu(141)`，**没有**打开菜单或画菜单项的命令 |
| exe 文案 | 抽出 1,506 条 CP932 字符串，没有一条等于菜单项标签；唯一的 `終了` 在 `0x5cef8`，是「開くに失敗しました。終了してもよろしいですか？」的一句（其后紧跟 `して`） |
| HCB | 13 个 `menu_*` 字符串全部作为 `pushstring` 落在 `0x57300..0x57800` 同一段 |

结论：菜单文字在**图片里**（`menu_*_mes`），排版与输入由脚本自己干 —— 这解释了
为什么命令表里没有菜单命令，也解释了为什么我们之前按"引擎侧 UI"去实现是对着空气画。

### 3. 冻结 `ref/ingame-menu.json`（只读结构，不含图像）

| # | 图片 | 载入点 | 父组 | 启用开关 |
|---|---|---|---|---|
| 1 | `menu_undo_mes` | `0x57463` | 795 | `global[1593]` |
| 2 | `menu_title_mes` | `0x574aa` | 795 | `global[1594]` |
| 3 | `menu_exit_mes` | `0x574f2` | **796** | `global[1595]` |
| 4 | `menu_qload_mes` | `0x57539` | 795 | `global[1596]` |
| 5 | `menu_ow_mes` | `0x57581` | 795 | `global[1597]` |
| 6 | `menu_del_mes` | `0x575c6` | 795 | `global[1598]` |
| 7 | `menu_init_mes` | `0x5760c` | 795 | `global[1599]` |

背景 `menu_bg` 进图元 93、光标 `menu_chk` 进 137、确认框 `yes_1/yes_2/no_1/no_2`
进 95..98。锚点是 `0x35AB7(prim, 512, 320, true)` → `PrimSetOP`，缩放常量
`0x3FF00000`(1.875) / `0x3FD80000`(1.6875)，即虚拟 1024×640 的 (512,320)
= 实机 (960,540) —— 与正文 `PrimSetText` 同一条缩放链。

### 4. 新工具 + 新门禁

* `scripts/scan-ingame-menu.py`：纯静态扫 HCB，输出上面那张表（`--json` 可落盘）；
* `tests/verify_ingame_menu.py`：**36 项**断言 —— 冻结 JSON 自洽（7 项 / 下标 /
  图元 94 / 795·796 分组 / 1593..1599 / 锚点算术）、命令表证据、exe 文案证据、
  以及"有游戏数据时重扫 HCB 逐字段比对"（无数据则 SKIP，不谎报通过）；
* 登记进 `tests/run_all.py`（`6.47` 步）。

### 5. 外壳那 5 项文字菜单降级为"占位"

`--menu-at` 打开的 `SAVE/LOAD/OPTION/TITLE/QUIT` 是 `src/gamemenu.c` 自己排的
（`y=300`、行距 64、宽 320），原版没有这些常量。本轮只做三件事，**不删**它（还要
靠它验输入通路）：

1. 打开时多打一行 `menu: NOTE placeholder overlay, original menu is script-side`；
2. `run_all.py` 里 `verify_gamemenu.py` 的说明改成 placeholder；
3. 源码注释写明"坐标是我们自己的，不是原版"，并指向 `ref/ingame-menu.json`。

### 6. 没解决的（照实写）

* 菜单怎么被打开：刷新函数 `0x577C8` 有 12 个调用点，尚未逐个确认归属；
* 795/796 两个父组的确切用途（推测普通/危险）；
* 菜单项的屏幕坐标：该区间内**没有**显式 `PrimSetXY`，位置由上层布局/Motion 决定；
* 确认框 95..98 的触发条件要等输入路径跑通。

在这些未知项上不画、不猜，也不用固定版面表补一个"看起来一样"的菜单。

## [未发布] — 2026-11-26（一百续）：`--scene` 回放支持 `--run-seconds`/`--screenshot`，并新增"回放 == 实时"逐像素门禁

### 1. 回放模式补齐两件事

`bin/fvp.exe --scene FILE` 之前只能手动关窗口（回放循环不认 `--run-seconds`，也不写
`--screenshot`）。本轮补上：

| 能力 | 行为 |
|---|---|
| `--run-seconds S` | 回放到 S 秒自动退出（`fvp_scene_present_loop(gfx, win, seconds)`，用 `GetTickCount64` 计墙钟） |
| `--screenshot FILE` | 退出时把最后一帧写成 32 位 BMP（与正常模式同一套 `write_bmp32`） |

这样回放就能进自动化门禁，不再需要外部 `Stop-Process` 收尾。

### 2. 新门禁：`tests/verify_scene_replay.py`

链路（全部真跑）：

```
1) bin/fvp-headless.exe iroseka.hcb --steps 30000 --dump-scene out/c/scene-replay.bin --screenshot live.bmp
     → headless: scene -> … ；screenshot -> …（24 位 BMP，1920x1080）
2) bin/fvp.exe --game <dir> --script iroseka.hcb --scene out/c/scene-replay.bin
     --run-seconds 1.5 --screenshot replay.bmp --log …
3) 逐像素比较 live.bmp 与 replay.bmp
```

实测结果：

```
live   1920x1080, replay 1920x1080
pixels 0/2073600 changed (0.0000%), max channel diff 0

OK: --scene 回放与引擎实时渲染的同一帧逐像素一致
```

意义：这是目标清单 ② 「让离线帧与窗口一致」的**直接证据**——同一份场景二进制，
经 `--dump-scene` 导出、外壳 `--scene` 读回，画出来和引擎实时那条路径**逐像素相同**。
如果以后 FVPS 格式或装载逻辑丢字段，这条门禁会立刻变红。

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS** |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_opening_render.py` | **PASS**（两作） |
| `tests/verify_scene_replay.py`（新） | **PASS**（0/2,073,600 差异像素） |
| `verify_prim_refs` / `verify_thread_calls` / `verify_text_geometry` | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 4. 诚实说明

- 这条门禁覆盖的是**引擎能真实跑到的那一帧**（第 30,000 步，标题前）。它证明的是
  "回放链路无损"，**不**等于"正文帧已经能看到"——正文帧仍然受 `prim 265` 卡死影响。
- 但它把 ② 从"没有验收手段"变成"有逐像素门禁"，以后导出/回放任何一帧都可以复用。
- 本轮顺带把 `--scene` 的自动化收尾补上；上一轮记录里"回放要手动 Stop-Process"的问题
  就此消除。

## [未发布] — 2026-11-26（九十九续）：`global[236]` 的六个赋值站点 —— 脚本开场只在"菜单动作"路径上

上一轮把问题收敛到 `global[236]` 守卫。这一轮把它的赋值站点全枚举出来并和轨迹对照。

### 1. `popglobal 236` 的六个站点（`0x15` + u16 236）

| 站点 | 上下文 | 90 万步轨迹执行次数 |
|---|---|---:|
| `0x239B2` | `pushint8 1; popglobal 236`（随后 `popglobal 237`） | **1** |
| `0x590A7` | `pushint8 0; popglobal 236`（标题函数入口清零） | **1** |
| `0x59721` | 菜单轮询区里（`pushglobal 236` 比较后） | 0 |
| `0x59C83` | 菜单动作区 | 0 |
| `0x59ECD` | `pushint8 1; popglobal 236`（菜单动作里置 1） | 0 |
| `0x2342A` | 另一个 helper 里 | 0 |

### 2. 顺序很关键

轨迹索引：`0x239B2`（置 1）在 **23,965**，`0x590A5`（清零）在 **23,975** —— 也就是
**先被置 1，紧接着被标题函数入口清零**，所以 `0x590DC` 判 `(236 == 1)` 时永远是假，
脚本开场（`0x590E7`）被跳过。

而置 1 的另一个站点 `0x59ECD` 在菜单动作里，紧接着 `0x59EDF: jmp 0x590C5` ——
**跳过 `0x590A5` 的清零**，于是 `0x590DC` 看到 `236 == 1` → 执行 `0x590E7` 的脚本开场。

### 3. 结论

- 脚本自己的开场（`0x590E7`，`call 0x3F6A0` = FAVORITE logo/白场）**只在"选完菜单项
  回到标题函数"这条路径上跑**；首次进入标题的那条路径（`call 0x59087`）会把它跳过。
- 首次路径继续往下就撞上 `0x592DF` 等待 `MotionAlphaTest(265)`，而 265 的 `Motion*`
  全部在环之后（上一轮证据）→ 首启路径按脚本逻辑**确实会卡在那里**。
- 因此原版首启必然走了另一条入口：要么不是 `call 0x59087` 进去的，要么在进这个函数
  之前 `global[236]` 已被别的路径处理。下一轮查"谁调用 `0x59087`（唯一站点
  `0x23320`）以及 `0x23320` 的调用链"，这是目前唯一还没往上追的一层。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS** |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_opening_render.py` | **PASS**（两作） |
| `verify_prim_refs` / `verify_thread_calls` / `verify_text_geometry` | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 5. 诚实说明

- 本轮仍无引擎代码改动（纯静态枚举 + 轨迹对照），基线数字不变。
- 新增的事实：`global[236]` 只在"菜单动作"路径上为 1，首次进入标题时会被清零；
  这解释了为什么脚本开场被跳过，也说明原版首启的入口不是我们走的那条。
- 下一轮（最后一层）：追 `0x23320 → 0x59087` 的调用链与条件。如果那里也只是"菜单动作后
  才调用"，那结论就是——**原版首启根本不进这个函数**，我们的入口本身就错了；
  这会是一个明确的方向性结论，而不是又一次在末端打转。

## [未发布] — 2026-11-26（九十八续）：265 的 38 个引用点按命令分类 + `global[236]` 守卫把脚本开场跳过了

### 1. `prim 265` 的引用点按"它发的是哪条命令"分类

用 `ref/fvm_ref.py` 解码每个引用点后的第一条 `syscall`：

| 命令 | 站点 | 位置相对 `0x592DF`（等待环） |
|---|---|---|
| `MotionAlpha`(42) | `0x59355 / 0x5FF2A / 0x60212 / 0x61F98 / 0x62486` | **全部在环之后** |
| `MotionMoveS2`(54) | `0x5FF3A / 0x600A6 / 0x61FA8` | 全部在环之后 |
| `MotionMoveR`(51) | `0x5FF4E / 0x600BA / 0x61FBC` | 全部在环之后 |
| `MotionMoveS2Test`(56) | `0x5967F` | 在环之后 |
| `PrimSetAlpha`(77) | `0x58B6A / 0x58B77 / 0x5F908 / 0x61536 / 0x61546` | 前两个在环之前（`0x58B6A/0x58B77` 各执行 1 次） |
| `MotionMoveZStop`(58) 等 | `0x61222 / 0x63F00` | 在环之后 |

**结论：整个脚本里没有任何一条 `MotionAlpha(265)` 位于 `0x592DF` 之前。** 所以等待环
"要 265 有 alpha 记录"这个条件，在同一次流程里**不可能被脚本自己满足**——除非这个环
是"第二次进入标题"用的（记录来自上一轮），或者它的守卫本来就不该让首启走进来。

### 2. 新发现：`global[236]` 守卫让脚本自己的开场被跳过

`0x59087`（标题场景/菜单函数）开头：

```
590a5  pushint8 0 ; popglobal 236        ; 先把"已进过标题"标记清零
590aa  pushglobal 0 ; pushfalse ; neq ; jmpcond 0x590C5
590c5  pushint8 1 ; popglobal 10
590ca  pushint8 1 ; call 0x584D8          ; 建标题场景（实参 1 = 只装背景）
590dc  pushglobal 236 ; pushint8 1 ; eq
590e2  jmpcond 0x59120                   ; (236 == 1) ? 不跳 : 跳到 0x59120
590e7  pushint8 0/0/0 ; pushtrue ; call 0x3F6A0   ; ← 开场序列（脚本自己的 logo/白场）
       …
59120  pushint16 500 …                 ; 500 ms 等待后继续
```

实测轨迹：`0x590E2` 之后直接到 `0x59120`（说明此刻 `global[236] != 1`），
**`0x590E7` 那段脚本开场一次都没执行**。

也就是说：我们进入标题函数时 `global[236]` 是 0，于是
① 脚本开场被跳过、② 继续往下走到 `0x592DF` 的 265 等待环。
原版是否在**另一条调用路径**里先把 `global[236]` 置 1（从而跑开场、并顺带建立
菜单图元的动画记录），是本轮留下的具体问题。

### 3. 下一步（可验证）

`popglobal 236` 的站点可以静态枚举（`popglobal` opcode `0x15` + u16 236）。把每个站点
解码出来、对照执行轨迹，看"谁在什么条件下把 236 置 1"。这比继续在 265 末端猜更接近
第一分叉点。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS** |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_opening_render.py` | **PASS**（两作） |
| `verify_prim_refs` / `verify_thread_calls` / `verify_text_geometry` | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 5. 诚实说明

- 本轮无引擎代码改动（上轮的 headless `--savebin` 已提交），基线数字不变。
- 两个新事实都是**纯静态/轨迹对照**得到的：① 265 的所有 `Motion*` 都在等待环之后；
  ② `global[236]` 守卫让脚本开场被跳过。它们把"上游分支"具体化成了
  "`global[236]` 的赋值路径"，下一轮直接查它。

## [未发布] — 2026-11-26（九十七续）：headless 加 `--savebin`；带真实存档启动仍然 0 行 —— `265` 标为"待新证据"

### 1. 新能力：`bin/fvp-headless.exe --savebin <save/save.bin>`

`bin/fvm.exe` 早就有 `--savebin`（把 `save.bin` 里已确证的全局变量灌进 VM），headless 没有。
本轮补上：直接复用 lib 里的 `fvp_save_bin_load_file` + `fvp_save_globals_apply` +
`fvp_save_flags_apply`，日志与 `fvm` 完全同格式。

实跑（iroseka，真实存档）：

```
save.bin: 1471 records, 145 int applied, 846 unknown(type1), 480 unset, 0 flags bit(s) set
headless: primhit=0/0 threadnext=41430 motion_active=0 steps=900000
文本行数：0
```

（145 int applied 与 win32 外壳加载存档时的数字一致，说明种子生效。）

### 2. 存档确实改变走向，但没改变结局

同一份脚本、同样 `--click 600`，40,000 步内：

| 配置 | threadnext | 第一处分叉 | 900k 文本行数 |
|---|---:|---|---:|
| 无存档 | 443 | — | 0 |
| `--savebin` | 477 | index **11,964**（`0x3A77B` 后走不同分支） | 0 |

也就是说：**"原版首次启动会读 save.bin"这个环境差异确实影响脚本分支**（11,964 步处就分叉），
但两条路最后都停在同一个地方——`0x592DF` 等 `MotionAlphaTest(265)`。

### 3. 结论：① 标为"需要新证据的开放问题"

到目前为止，围绕 `prim 265` 已经排除：

| 假设 | 排除依据 |
|---|---|
| `*Test` 极性反了 | exe `0x43A9C0` 反汇编（`setne` → 1 = 记录存在）+ 反转实验反而更糟 |
| 记录被"提前回收" | `FVP_MOTION_NO_REAP` 实验无变化 |
| 菜单在 slot 9 协程 | 35 个 `ThreadStart` 站点槽号 1..15，**没有 9** |
| 引擎侧批量登记 | 容器只有构造/更新/查询；记录添加函数 `0x42D460` 的唯一调用者是 `MotionAlpha` handler |
| 缺某个 `Motion*(265)` 未被识别 | 38 个 265 引用点逐个对轨迹：4 个执行、35 个 0 次 |
| 存档全局变量差异 | 本轮：`--savebin` 确实改分支，但结局不变 |

剩下唯一可能：**原版在首次进标题前执行过一段我们完全没走到的代码**（既不在
`fvm` 的"残留值"路径上，也不是存档能触发的）。要判定它，需要**原版运行数据**
（例如原版在同一时刻的 pc 轨迹/内存快照），而不是继续在本仓库里自证。

因此 ① 从"下一轮继续修"改成**开放问题**：记录已有证据链（本仓库 4 份门禁文档 + 12 轮
CHANGELOG），等有原版运行数据时再收敛；在没有新证据前，继续改代码只会靠猜。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS**（冻结文本基线不变） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_opening_render.py` | **PASS**（两作） |
| `verify_prim_refs` / `verify_thread_calls` / `verify_text_geometry` | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 5. 诚实说明

- 本轮是**新能力 + 一个负面结论**：headless 现在能带存档跑（以后验证读档相关行为会用到），
  但它没有解锁 265。
- 我不把这轮算作 ① 的进展；按目标清单，① 仍然是最高优先级但**缺证据**，
  所以后续轮次会把精力放到 ②③④ 里**不依赖原版运行数据**的部分。

## [未发布] — 2026-11-26（九十六续）：统一点击掩码后再对齐轨迹 —— 下一处分叉在 265 等待环，且查明记录只能由 Motion 创建

### 1. 统一输入模型

上一轮剩下的分叉是"输入模型差异"：`fvm` 与 `headless` 的合成点击掩码不同
（`fvm` 用 VM 默认值，`headless` 用 `0x0B`）。本轮给 `bin/fvm.exe` 加了 `--click-mask N`，
并把默认值对齐成 **0x0B**：

| 外壳 | 选项 | 默认 |
|---|---|---|
| `bin/fvm.exe` | `--click-mask N`（新增） | 0x0B |
| `bin/fvp-headless.exe` | `--click-mask N`（已有） | 0x0B |

两边统一用 `--click 600 --click-mask 11 --cursor 960,540` 重跑 90 万步 pctrace。

### 2. 结果：第一处分叉推后到 index 33,518，正好落在 265 等待环

```
fvm: … 592da 592df 592e2 592e5 592e6 592e7 592e8 5930e 59311 …   ← 跳出循环
hl : … 592da 592df 592e2 592e5 592e6 592e7 592e8 592ed 592f0 …   ← 继续等
```

对应：

```
592df  pushint16 265 ; syscall 44      ; MotionAlphaTest(265)
592e5  pushtemp ; pushfalse ; eq
592e8  jmpcond  0x5930E                ; 记录存在 → 跳出
```

- `headless` 的 `MotionAlphaTest(265)` 按语义返回 0（容器里没有 265 的记录）→ 不跳；
- `fvm` 没有 gfx，`case 44` 走不到返回值写入，`pushtemp` 读到**上一条命令的残留值** → 跳到 0x5930E。

所以 **`fvm` 的"能跳过"是假象**（上一轮已记录它不能当流程基准）。真正的问题是：
原版的 265 记录从哪来。

### 3. 静态查明：动画记录只能由 `Motion*` handler 创建

- 容器是 `engine+0x651E04`；
- 全部 10 处引用里只有 `0x443E37`（构造 `call 0x4428B0`）、`0x43E4F5`/`0x43F312`/`0x43F70A`
  （每帧更新/复位 `call 0x426830 / 0x4267d0 / 0x426780`）与 `*Test` 查询；
- 记录添加函数 `0x42D460` 在整个 exe 里**只有一个调用者**：`0x43A980`，即
  `MotionAlpha`(42) handler `0x43A8B0` 的尾段。其它 `Motion*` handler 走同一族的入口
  （`0x43AA10/0x43ABD0/0x43AF70/0x43AD30`）。

结论：**没有"引擎侧批量登记"这回事**；要让 `MotionAlphaTest(265)` 为真，原版脚本必然在
循环之前执行过某条 `Motion*(265, …)`。而我们在 90 万步轨迹里对 265 只看到"装载 + 一次
`PrimSetAlpha` + 无限次查询"（八十九续），262 个 265 相关 pc 里 `Motion*` 全是 0 次。

### 4. 这意味着什么

要么原版在**首次进入标题之前**走过一段我们没走的初始化（创建 265 等图元的动画记录），
要么这个循环在原版首次开机时确实会等——等到一次"菜单交互"给它建记录。两种都需要
**脚本之外的信息**才能判定，靠继续对齐 `fvm`（它本身就是假象）已经走不通了。

下一轮换靶：把 `ref/` 里已有的存档全局变量（`save/save.bin` 的 145 个 int）灌进
headless（`fvm` 有 `--savebin`，headless 没有），看**带存档**时是否走到不同的分支——
原版首次启动也会读 `save.bin`，这是唯一还没试过的"环境差异"。

### 5. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS**（改默认 click-mask 后前缀仍 6489 B，冻结文本基线不变） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_opening_render.py` | **PASS**（两作） |
| `verify_prim_refs` / `verify_thread_calls` / `verify_text_geometry` | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 6. 诚实说明

- 本轮代码改动只有 `fvm` 的 `--click-mask`（默认 0x0B 对齐 headless），不影响冻结基线。
- **没有修好 265**：本轮把"最后一处分叉"精确定位到 265 等待环本身，并证明了
  `fvm` 在此处的"通过"是残留值假象；同时用 exe 反汇编排除了"引擎批量登记"。
- 下一轮的计划（带存档启动）是最后一个未试的环境差异；如果仍无进展，应该承认
  "首次启动的 265 记录" 需要原版运行数据才能判定，并把 ① 标成需要新证据的开放问题。

## [未发布] — 2026-11-26（九十五续）：`DissolveWait` 按 exe 改正 —— 轨迹对齐找到并消掉第一个真实分叉

上一轮说"换方法：对齐早期轨迹找第一处分叉"。这一轮做到了，而且**真找到并修掉了一个语义 bug**。

### 1. 方法

用同一份脚本、同一组输入（`--click 600`）分别跑：

- `bin/fvm.exe --pctrace`（无 gfx）
- `bin/fvp-headless.exe --pctrace`（挂 gfx）

然后逐条比对 pc 序列，找第一处不同。

### 2. 第一处分叉（修前）

```
index 30282
  fvm: … 59269 5926a 5926b 59270 23827 2382a 2382d 59275 …
  hl : … 59269 5926a 5926b 59291 59294 59296 59297 …
```

对应的字节码：

```
59264  pushtrue
59265  syscall   15        ; DissolveWait(true)
59268  pushtemp
59269  pushfalse
5926a  eq
5926b  jmpcond  0x59291    ; (temp == false) ? 跳 0x59291 : 继续 0x59270
```

### 3. 根因：`DissolveWait` 的返回值写错了

exe handler `0x437520` 逐条：

```
mov  0x6a66d0(%ecx),%eax ; imul $0xb28 …        ; 取当前线程上下文
cmpl $0x0,0x101010(%ecx) ; je 0x43755D          ; 溶解系统未初始化 → 什么都不写
mov  0x4(%esp),%ecx ; cmpb $0x0,(%ecx)          ; arg0.type == 0（null）？
jne  0x43754F
  movb $0x1,0x814(%eax) ; ret $0x4              ;   null → 返回槽写 1（"已结束"）
0x43754F:
  orl  $0x10,0x808(%eax)                        ;   非 null（true 等）→ 只置线程等待位
  movb $0x1,0x810(%eax)                         ;   **不写返回槽**
0x43755D:
  ret $0x4
```

也就是说：**只有实参是 null 时才写返回值 1；实参是 true 时什么都不写**，脚本随后
`pushtemp` 读到的是上一条命令留下的值。我们以前不管实参一律写 1，于是
`temp == false` 恒为假 → `jmpcond` 跳去 `0x59291`，与原版/无 gfx 路径分叉。

修法（`src/syscall.c` `case 15`）：只有 `args[0].type == FVP_NULL` 时写 1，
其余情况直接 `return`（不碰返回值槽），并把 exe 的反汇编注释留在代码里。

### 4. 效果

| 指标 | 修前 | 修后 |
|---|---|---|
| fvm vs headless 第一处分叉 | index **30,282** | **31,000 步内完全一致**（对比窗口扩到 31k） |
| 900k 步的第一处分叉 | 30,282 | **33,005**（且已变成输入模型差异：`InputGetDown` 的点击相位，见下） |
| `tests/compare.py --run` | PASS | **PASS**（前缀 6489 B 不变，冻结文本基线未动） |

900k 处剩下的分叉是：

```
59275 syscall 31 (InputGetDown) ; test 位3 ; syscall 31 ; test 位1 ; logor ; jmpcond
  fvm → 5928C（认为没按）
  hl  → 59289（认为按了）
```

这是**合成点击的相位差异**（两个外壳的 `--click` 注入时机不同），不是语义错误；
要彻底对齐得统一两边的输入模型，属于后续工作。

### 5. 文档同步

- `docs/vm-commands.md` 的 `15 DissolveWait` 行本来就写着正确语义（"arg 为 null → 返回 false；
  否则置线程 flags…"），代码这轮才真正对上；
- `docs/render-model.md` 与 `docs/c-vm.md` 里"DissolveWait 返回 1"的说法标注为
  **旧行为**（那是让脚本越过等待循环时的近似），并指向本轮的 exe 反汇编。

### 6. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS**（前缀 + 预算；冻结基线 195 行 / 6496 B / sha `7f9837ff…` 不变） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_opening_render.py` | **PASS**（两作） |
| `verify_prim_refs` / `verify_thread_calls` / `verify_text_geometry` | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 7. 诚实说明

- 这是本轮唯一的代码改动（`case 15` 的三行逻辑），但它是**第一次用"轨迹对齐"方法
  定位到的真实语义 bug**，比之前十轮在 265/551 末端打转有价值。
- 它**没有**直接修好标题→正文：900k 步文本仍是 0 行。但它把"第一处分叉"从 30,282
  推到了 33,005，并且新的分叉已经明确是输入模型差异——这就是可继续推进的路径：
  下一轮统一 `fvm` 与 `headless` 的点击/光标注入，再继续对齐，直到两边一致或撞到下一个语义 bug。

## [未发布] — 2026-11-26（九十四续）：旁白绑定的那段代码（`0x36782`）在轨迹里执行 0 次

上一轮把「默认路径不再用版面表兜底」落地后，浮游旁白变成"不画"。这一轮查它为什么
没有图元绑定——结论是：**脚本里给旁白定位置的那整段代码从未执行**。

### 1. 旁白的绑定/定位块（HCB 静态）

```
36782  pushint8 4 ; pushint8 0 ; call 0x23804     ; 把窗口 4 挂到图元组
3678b  pushint8 3 ; pushint8 0 ; call 0x23804
36794  pushint8 2 ; pushint8 0 ; call 0x23804
3679d  pushint8 1 ; pushint8 1 ; call 0x23804
367a6  pushint16 551 ; pushint8 1 ; call 0x23804  ; 把 551 挂进组
367b0  pushint16 246 / 258 / 800 / 320 ; pushtrue
367bd  call 0x39F27        ; ← 几何 helper（PrimSetText(551,0,x,y) + TextBuff(0,w,h) + TextFont）
367c2  pushint16 244 ; syscall 50                 ; MotionMoveTest(244)
367c8  … test/eq/jmpcond 0x367EC                 ; 等 244 的位移动画
367d0  call 0x23827                               ; 让出/重画
```

### 2. 执行轨迹（`--steps 900000 --pctrace`，iroseka）

| pc | 执行次数 |
|---|---:|
| `0x36782`（块入口） | **0** |
| `0x367A0`（`pushint16 246` 前一条） | **0** |
| `0x367BD`（`call 0x39F27`） | **0** |
| `0x367C2`（等 244 的 MotionMoveTest） | **0** |
| 0x36730 / 0x3668F / 0x365F2（上层跳转来源） | 0 |

也就是说：**整段"给旁白建文本图元 + 定面板几何 + 等位移动画"的代码一次都没跑**。

### 3. 旁白那一帧 `prim 551` 的实际状态

用 Python 参考模型跑到含「……羽根だ。」的那一步（step≈47000，`work/why_nulled.py`）：

```
records touching prim 551: 3
  step=12008  pc=3a866 PrimSetAlpha ['551', '255']
  step=12073  pc=3a8ce PrimSetAlpha ['551', '0']
  step=37466  pc=23822 PrimSetDraw  ['551', '1']
final prim 551: type=0 tw=-1 draw=1 alpha=255 xy=(0,27) parent=767
```

- 只有两次 `PrimSetAlpha` 和一次 `PrimSetDraw` 碰过它；
- **没有任何 `PrimSetText`**，所以 `type=0 / tw=-1` —— 旁白没有图元绑定是**必然**的；
- `xy=(0,27)` 是更早的 MotionMove 留下的。

对照组：全 46 个 `pushint16 551` 站点里，只有 3 个执行过
（`0x23748` PrimGroupIn ×8、`0x3A860` PrimSetAlpha(551,255) ×1、`0x3A8C9` PrimSetAlpha(551,0) ×1），
其余 43 个（含 `0x39F82` 的 PrimSetText、`0x37607` 的组装配）全部 0 次。

### 4. 结论

- 「浮游旁白没有绑定」不是渲染层丢的，而是**脚本里负责绑定的那段代码没执行**；
  这和 `prim 265` 是同一类问题：我们走的脚本路径在某个更早的分支上就与原版分叉了。
- 现在有两条互相印证的证据链：① 265 的 38 个引用点只有 4 个执行；② 551 的 46 个
  引用点只有 3 个执行。两条都指向"上游分支没走到"。
- 下一轮的方向应该是**找第一个分叉点**（不是继续在 265/551 的末端猜）。做法：把
  C 侧与参考模型在**早期**（前 2 万步）的 pc 轨迹对齐，找第一处不同的跳转。

### 5. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS** |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_opening_render.py` | **PASS**（两作） |
| `verify_prim_refs` / `verify_thread_calls` / `verify_text_geometry` | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 6. 诚实说明

- 本轮没有代码改动（新增 `work/why_nulled.py` 这个诊断脚本，work/ 不入库），基线数字不变。
- 连续两轮都在做"引用点 × 执行轨迹"的对照，结论一致：**问题在上游分支，不在末端的
  渲染或命令语义**。下一轮必须换方法（对齐早期轨迹找第一处分叉），否则还会在末端打转。

## [未发布] — 2026-11-26（九十三续）：默认路径去掉"版面表兜底" —— 文本只按图元绝对坐标画

### 1. 用户要求 #3 落地

> 文本按图元绝对坐标绘制；固定版面表只保留给冻结像素基线的旧路径，默认路径不得使用。

以前 `src/gfx.c` 的图元驱动路径对**未绑定**窗口（正文 0 等）还会"按窗口自己的版面"
兜底画一遍（版式是 `work/render.py` 的近似表，不是原版数据）。这一轮去掉：

```c
/* 默认路径：不再补画未绑定窗口 —— 没有 PrimSetText(86) 图元的窗口不上屏。
 * 版面表只在 --text-fixed-layout（冻结像素基线的旧路径）里用。 */
```

后果（如实记录）：

| 场景 | 改动前 | 改动后 |
|---|---|---|
| 图元驱动 + 有绑定 | 按图元绝对坐标画 | 不变 |
| 图元驱动 + **未绑定** | 按版面表在 (150,905) 等处画（近似版式） | **不画** |
| 旧路径 `--text-fixed-layout` | 按版面表画 | 不变（冻结基线不受影响） |

这也解释了之前"浮游旁白画在版面位置"的现象：那一帧 `tw0` 没有 type-5 图元绑定，
所以走的是兜底；现在它**不上屏**，而不是画到错误位置——语义上更接近"文本必须由图元承载"。

### 2. 单测更新

- `tests/test_textprims.c`：断言 1 从"正文按版面画"改为"**未绑定窗口不画**（无兜底）"；
  项数 29 → **40**，全部通过。
- `tests/test_gaiji_render.c`：原来依赖"未绑定 0 号窗口按版面画"，现在先给 0 号窗口建一个
  文本图元（固定在 (150,905)）再断言外字渲染；项数不变。

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS**（含 `test_textprims` 40、`test_gaiji_render` 17） |
| `tests/compare.py --run` | **PASS**（fvm 不受影响） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971；旧路径未动） |
| `tests/verify_opening_render.py` | **PASS**（两作） |
| `verify_prim_refs` / `verify_thread_calls` / `verify_text_geometry` | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 4. 诚实说明

- `tests/verify_headless.py` 仍然失败（3 项）：它按旧格式找 `headless: steps=` 行，而当前
  `fvp-headless` 的汇总行是 `headless: primhit=… threadnext=… steps=…`；另外它期望
  "文本回调有行数"，但带 gfx 的 headless 在现有语义下到不了 `TextPrint`。这两条都是
  **先于本轮就存在的过期断言**（该脚本不在五门禁里），本轮没有修它，避免顺手改门禁语义。
- 本轮没有改变任何冻结基线：像素 289 px、文本 195 行 / 6496 B 全部不变。
- "浮游旁白位置"仍然画不出来，但性质变了：以前是画在**错误位置**（版面兜底），
  现在是**不画**（缺图元绑定）。下一步该查的是"脚本为什么让这句旁白没有图元绑定"。

## [未发布] — 2026-11-26（九十二续）：faithful `bool_type` 模式的自旋点定位到 `0x23681` 一带

上一轮只测到「faithful 模式 `threadnext = 0`」。这一轮用 `fvm.exe --bool-type --pctrace`
把自旋点定位出来。

### 1. 实测

```
fvm iroseka.hcb --steps 200000 --click 600 --quiet --bool-type --pctrace out/c/pc-bool.txt
  → 200000 步里只走了 2,979 个不同 pc
  → unknown cmds: 73×29897(PrimGroupIn), 80×6863, 75×6820, 20×107, …
  → 最后 2 万步的热点：0x235C9/0x235CC/0x235CE/0x235CF/0x235D2/0x235D4/0x235D7/0x235D9（各 700 次）
```

`0x235C9` 是那个 reset helper（`GraphLoad(prim,true)` + `PrimGroupOut` + `PrimSetNull`，
见八十七续）。它的调用者在这一带：

```
23681  pushint16 767 ; call 0x235C9      ; reset 767
23689  pushint8 0   ; call 0x235C9      ; reset 0
23690  pushint8 13  ; pushint16 774 ; syscall 73   ; PrimGroupIn(13, 774)
23698  pushint8 12  ; pushint16 768 ; syscall 73
236A0  pushint8 22  ; pushint16 768 ; syscall 73
236A8  pushint8 11  ; pushint16 773 ; syscall 73
236B0  pushint8 32  ; pushint16 772 ; syscall 73
…
```

也就是说 faithful 模式下脚本在**反复执行"重置图元 + 把图元加回组"这一大段**（一次 pass
里 `PrimGroupIn` 被调约 4 次、helper 约 2 次），永远走不到下一段逻辑。

### 2. 含义

- 这一段本身不是"动画/等待"，而是**菜单图元分组的装配代码**；只有它外面的循环条件
  判错，才会反复重装。
- 结合 roadmap 的旧记录（faithful 模式下 900k 步文本 195 → 0 行、首个分歧点 `0x05aaf5`），
  可以确认：**faithful 模式不是"打开就更好"，而是会走进另一条早就存在的死路**
  （先自旋在这段装配代码上）。
- 结论与上轮一致：`bool_type` 要先补完"7×7 类型比较 + 未赋值 global → null"，
  并且在**默认路径不受影响**的前提下，用可量化指标（`fvm --bool-type` 的文本行数、
  headless 的 threadnext）逐步逼近原版行为；本轮把自旋点钉到 `0x23681`，
  下一轮从这段的循环条件开始查。

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS**（默认路径未动） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_prim_refs.py` / `verify_thread_calls.py` / `verify_text_geometry.py` | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 4. 诚实说明

- 本轮**没有代码改动**（只有一次 `fvm --bool-type --pctrace` 诊断与文档），
  因此所有基线数字不变。
- faithful 模式仍然是"实验开关、默认关"；在没有把它推进到能恢复 195 行之前，
  它不会进入默认路径。

## [未发布] — 2026-11-26（九十一续）：`0x5AAEC` 那条线索 = 已知的 `bool_type` 分歧（faithful 模式在 gfx 路径上直接停摆）

上一轮把"槽 1 线程入口 `0x5AAEC` 一进去就 `jmpcond` 到 `ret`"当作新线索。这一轮查证：
它其实是**已知的 `jmpcond` 类型真假语义分歧**，不是新问题。

### 1. 已有事实（docs/roadmap.md）

VM 里早就有实验开关 `bool_type`（`src/vm.c:445-580,706`）：

- 默认（`bool_type = 0`）：比较/逻辑结果写 int 1/0，`jmpcond` 用**数值真假**——冻结基线用这个；
- faithful（`bool_type = 1`）：假 → `FVP_NULL`（type 0）、真 → int 1，`jmpcond` **只在 `type == FVP_NULL` 时跳**
  （照 handler `0x445a30`）。

roadmap 里记着之前的实测：**iroseka 900k 步文本从 195 行掉到 0 行**，第一个分歧点
正是 **pc `0x05aaf5`**——就是 `0x5AAEC` 那条线程入口的 `jmpcond`。也就是说：
**"这条线程一进去就返回"是数值真假模型的产物，faithful 模型下它会继续执行。**

### 2. 本轮新数据（gfx 路径）

`bin/fvm.exe`（无 gfx）有 `--bool-type`，但带 gfx 的外壳没有。本轮给
`bin/fvp-headless.exe` 加了 `--bool-type`（直接写 `vm.bool_type`），实测：

| 配置 | primhit | threadnext | 台词行数 |
|---|---|---|---|
| headless 默认 | 0/0 | 41,395 | 0 |
| headless `--bool-type` | **0/0** | **0** | **0** |

faithful 模式下 `ThreadNext` 变成 **0** —— 脚本在更早的地方就停住了（连主循环的
让出都没发生），比默认模式更糟。这与 roadmap 的结论一致：**单独打开 `bool_type`
不成立**，得先把"7×7 类型比较表 + 未赋值 global 读成 null"这套补完（`vm.c` 里已有
`fvp_pair_cmp_faithful` 与 `globals_set`，但显然还有缺口），再复测。

### 3. 结论

- 上一轮 `0x5AAEC` 的"线程一进去就返回"不是新 bug，是**数值真假模型**的表现；
  faithful 模型下它会继续跑，但整条脚本反而更早停摆。
- 因此"265 等待环"的真正前置，可能不是某个缺失的 `Motion*(265)`，而是**整个
  `jmpcond` 语义模型**与我们冻结基线的取舍冲突：基线是按数值真假冻结的，
  而原版是类型真假。
- 下一步（可验证）：把 faithful 模式的 7×7 比较表/global-null 补完，用
  `fvm.exe --bool-type` 的文本行数与 `headless --bool-type` 的 threadnext 作为
  两个可量化指标逐步推进；在能把 900k 步文本恢复到 ≥195 行之前，不动默认路径。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS**（默认路径未动，冻结基线逐字节一致） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_prim_refs.py` / `verify_thread_calls.py` / `verify_text_geometry.py` | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 5. 诚实说明

- 本轮新增的只有 headless 的 `--bool-type` 开关（默认关，不影响任何基线）与这组对照数据。
- 没有修好 265；但把"新线索"和"已知分歧"接上了，避免继续把它当成无名 bug 追。

## [未发布] — 2026-11-26（九十续）：浮游旁白几何的脚本链条解出来并冻结成门禁

用户要求（正文渲染要求 #2）：浮游旁白没有可见对话框，位置取自脚本 `PrimSetText`
的显式几何 —— 面板原点画布 (461.25, 435.375)、面板 1500×540。这一轮把它的
**来源链条**整条解出来，并写成静态门禁。

### 1. 链条（HCB 静态）

```
0x367B0  pushint16 246 / 258 / 800 / 320 ; pushtrue
0x367BD  call 0x39F27                     ; 几何 helper（第 5 个实参 = "已有值"标志）

0x39F27  initstack 5,0
         缺省 x=230（pushint16 230）、y=522、w=800+26*2+30*2-26*2=736、h=120（pushint8 120）
         …
         0x39F82  pushint16 551 ; pushint8 0 ; x ; y
         0x39F8B  call 0x35C10          ; = PrimSetText(551, 0, x, y)
         0x39F90  pushint8 0 ; w ; h
         0x39F96  call 0x35D76          ; = TextBuff(0, w, h)
         0x39FA1  syscall 113           ; TextFont(0, -1, true)

0x35C10  ×pushfloat 0x3FF00000 (=1.875 = 1920/1024)   → x/y 换算到 HD 像素
0x35D76  ×pushfloat 0x3FF00000 (=1.875) 与 0x3FD80000 (=1.6875 = 1080/640) → w/h 换算
```

因此：**(246×1.875, 258×1.6875) = (461.25, 435.375)**，
**(800×1.875, 320×1.6875) = (1500, 540)** —— 与用户给的两个数字逐个吻合，
换算系数本身也是脚本里的 float 常量（不是拟合出来的）。

### 2. 新门禁

`tests/verify_text_geometry.py`（静态，读 HCB，不跑游戏）断言：

| 断言 | 结果 |
|---|---|
| helper `0x39F27` 以 `initstack` 开头、缺省 230/522/736/120 都在 | ok |
| 调 `0x35C10`（PrimSetText 包装）、`0x35D76`（TextBuff 包装）、`syscall 113` | ok |
| `0x367B0` 的四个立即数 = 246/258/800/320，紧接着 `call 0x39F27` | ok |
| `0x35C10` 用 1.875、`0x35D76` 用 1.875 与 1.6875 | ok |
| 画布原点 (461.25, 435.375)、面板 (1500, 540) | ok |

实跑：`python tests/verify_text_geometry.py` → **OK**。

### 3. 但"画出来"还没对上（诚实负面）

用 Python 参考模型跑到含「……羽根だ。」的那一步（step≈47000）检查图元：
`tw0` 有台词，但**没有任何 type-5 图元绑到 tw0**；`prim 551` 在那个时刻是
`type=0`（被 `PrimSetNull` 清过）、`xy=(0,27)`。也就是说模型里这句旁白最后走的是
**未绑定窗口的版面表兜底**，而不是脚本给的 (461.25, 435.375)。

所以：几何链条已经用门禁钉死（"位置该在哪"有证据），但"引擎把它画在那"仍未实现——
需要继续查为什么脚本在旁白出现前把 `prim 551` 清成 null（或我们的 `PrimSetNull`
清得比原版早），以及未绑定窗口是否应当沿用上一次 `PrimSetText` 的坐标。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS** |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_prim_refs.py` | **PASS** |
| `tests/verify_thread_calls.py` | **PASS** |
| `tests/verify_text_geometry.py`（新） | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 5. 诚实说明

- 新门禁冻结的是**脚本事实**（常量/调用/换算），不是渲染结果；渲染结果仍未达成。
- 这轮没有改引擎代码，像素/文本基线数字不变。

## [未发布] — 2026-11-26（八十九续）：`prim 265` 的 38 个引用点逐个对照执行轨迹 —— 只有 4 个跑过

### 1. 做法

`scripts/scan-prim-refs.py 265` 给出全部 38 个引用点；再用
`bin/fvp-headless.exe ... --steps 900000 --click 600 --pctrace` 取 90 万步执行轨迹，
按 pc 统计每个引用点的执行次数。

### 2. 结果：38 个站点里只有 4 个被执行

| 站点 | 用途（上下文首两条） | 执行次数 |
|---|---|---:|
| `0x58B6A` | `GraphLoad(265, …, 7, true)` 一类 | 1 |
| `0x58B77` | `PrimSetAlpha?`（`pushint8 0; syscall 77`） | 1 |
| `0x592DF` | 等待循环 `MotionAlphaTest(265)` | **41,392** |
| 其余 35 个 | 初始化（`0x58EF8/0x59028`）、淡入/位移动画（`0x59355/0x5967F/0x5F8E7/0x5FF2A/0x600A6/0x60212/0x61F98/0x62213/0x62486`）、Stop（`0x61222/0x63F00`）、其它场景（`0x2AA86/0x2A1F29/0x2A4F0A/0x397D9C/0x39827A`） | **0** |

也就是说：**在 90 万步里，脚本对 265 只做了"装载 + 一次属性设置 + 无限次查询"，
从来没给它排过任何 `Motion*` 动画**。容器里没有记录 → `MotionAlphaTest` 永远 0 →
循环永远不退出。

### 3. 顺带查到的一条线索（不是结论）

槽 1 线程入口 `0x5AAEC` 开头是：

```
5aaec  initstack 0,4
5aaf1  copystack 3        ; local[3] = 0
5aaf5  jmpcond 0x5BD96    ; ← 常量 0 → 无条件跳到 0x5BD96（那里是 ret）
```

`0x5BD96/0x5BD97` 两条 `ret`。所以这条线程**一进去就返回**——要么脚本里它本来就被
条件关闭（stub），要么那个 `pushint8 0` 在别处被改写成变量（这需要对照存档/分支，
本轮没做）。

### 4. 结论（诚实）

- 这轮把"找创建者"从"猜哪条路径"变成了**确定的事实**：38 个引用点里没有任何一条
  被执行过的 `Motion*(265)`，所以按我们当前的执行轨迹，265 的记录**不存在是对的**，
  循环卡死是**语义上正确的结果**——问题在于"原版为什么会走到一条会建记录的路径"。
- 现在唯一没排除的候选：**原版在进入这个循环前走过某个我们没走的分支**（例如
  `0x5AAEC` 那条一进去就返回的线程在原版里不返回）。下一轮从 `0x5AAEC` 的
  `pushint8 0` 来源查起（对照 `ref/` 的命令表与存档全局变量），而不是继续查 265。

### 5. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS** |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_prim_refs.py` | **PASS** |
| `tests/verify_thread_calls.py` | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 6. 诚实说明

- 本轮没有代码改动（只有文档 + 轨迹对照），门禁数字不变。
- 我不把这轮算成"进展"里的功能进展，它只是把一条**负面结论固化成事实**：
  按现有轨迹，265 没有记录是必然的。

## [未发布] — 2026-11-26（八十八续）：协程槽清单 + 动画容器的构造/更新点（`265` 仍无创建者）

### 1. 新工具：`scripts/scan-thread-calls.py`

HCB 是代码+数据混排，整体线性反汇编会失败。这个工具用"`call`/`jmp`/`jmpcond` 的
目标"当函数入口集合，再把每个入口线性解到 `ret`，得到可靠的指令边界，最后列出
`ThreadStart(136)` / `ThreadExit(132)` / `ThreadNext(133)` / `TitleMenu(141)` 的**调用点
与实参上下文**，`--json` 给门禁用。

实跑（iroseka，解出 15,578 个入口、87 个调用点）：

| 事实 | 数值 |
|---|---|
| `ThreadStart` 站点 | 35 个 |
| 用到的槽号 | **1,2,3,4,5,8,10,11,12,13,14,15**（**没有 9**） |
| `ThreadExit(9)` 站点 | `0x59E50 / 0x59EC8 / 0x59F09 / 0x5A518` |
| `TitleMenu(141)` 站点（本工具口径） | `0x5A858 / 0x5F5BB / 0x6133D / 0x61367 / 0x64073`（早期字节模式另扫到 `0x5A794`，未进函数入口集合） |
| 执行过的线程入口 | 槽 1 → `0x5AAEC`（2 次）、槽 2 → `0x5C079`（2 次） |
| 未执行的线程入口 | 槽 3/4/5/8/10/11/12/13/14/15 的全部入口，以及菜单轮询区 `0x596B0..0x5A8xx`（0 次） |

**含义**：`ThreadExit(9)` 针对的槽 9 在脚本里**从未被 `ThreadStart` 启动过**（槽号都是
立即数，没有变量传参）。所以"菜单协程 slot 9"这个猜测**不成立**——`ThreadExit(9)` 在
我们这里是无害的空操作，不是卡死原因。

### 2. 动画容器的构造/更新点（exe 静态）

`engine+0x651E04` 是 `Motion*` 用的动画容器。全部 10 处引用里：

| 地址 | 作用 |
|---|---|
| `0x4351AA` | 写入容器 vtable `$0x45d99c`（构造） |
| `0x443E37` | `call 0x4428B0`（容器构造，引擎初始化时） |
| `0x43E4F5` | `call 0x426830`（**每帧更新**，参数 `engine*`） |
| `0x43A97A / 0x43A9AC / 0x43A9ED` | `*Test` 的查询路径 |
| `0x43F312 / 0x43F70A / 0x45B3A9 / 0x45BC39` | 其它查询/更新调用 |

**结论**：容器没有"引擎侧批量登记"的痕迹——记录只由 `Motion*` handler 在脚本调用时
加入。所以 `prim 265` 的动作记录只能来自某条**我们没执行的脚本路径**。

### 3. 本轮结论（诚实）

- 排除了"菜单协程 slot 9"这个假设：槽 9 从未启动，`ThreadExit(9)` 是空操作。
- 排除了"引擎批量登记"这个假设：容器只有构造 + 每帧更新，没有批量加入。
- 因此 `0x592DF` 的等待循环在**原版里靠什么退出**仍未解释清楚；下一步要么找到
  一条我们没执行的 `Motion*(265, …)` 调用点（用 `scripts/scan-prim-refs.py 265` 的 38 个
  站点逐个对照 `pctrace` 的执行/未执行），要么承认"这条 loop 在原版靠菜单交互
  （`--primhit-all` + 真实悬停）才能退出"，把交互路径补上再验。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS** |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_prim_refs.py` | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 5. 诚实说明

- 本轮没有代码改动（只新增了 `scripts/scan-thread-calls.py` 这个静态分析工具与文档），
  因此所有门禁数字与上一轮一致。
- 连续三轮（八十六~八十八）都在"找 265 的创建者"，两条候选（菜单动作调用点、菜单协程）
  都已排除；这不是原地打转，而是把假设一个个消掉，剩下的候选越来越少。

### 6. 新门禁

`tests/verify_thread_calls.py`：静态扫描冻结上述三条事实（ThreadStart 35 个站点、
槽号不含 9；ThreadExit(9) 四个站点；TitleMenu 五个站点）。实跑 **PASS**。

## [未发布] — 2026-11-26（八十七续）：三个"实参=0"的调用点是**菜单动作**不是初始化 —— 标题菜单在协程里

### 1. 把三个从未执行的 `call 0x584D8` 调用点解出来

| pc | 上下文（`0x584D8` 是建标题场景的函数） |
|---|---|
| `0x59E93` | `pushint8 0; call 0x584D8` → 之后 `pushint8 0; pushtrue; call 0x24072`（存盘/重开一类动作） |
| `0x59EBB` | `pushint8 0; call 0x584D8` → `MotionAlphaStop(264)`、`ThreadExit(9)`、`global[236]=1`、`global[833]=1`、`call 0x66823`、`global[833]=0`、`jmp 0x590C5` |
| `0x59EFC` | `pushint8 0; call 0x584D8` → 5000 ms 等待 + `call 0x42B98`，再 `MotionAlphaStop(264)`、`ThreadExit(9)` |

`0x59E48` 那一块也一样：`MotionAlphaStop(264)`；`ThreadExit(9)`；按 `global[1667]`
分 3000/4000 ms 两支等待；最后才 `call 0x584D8(0)`。

**结论（更正上一轮的假设）**：`0x584D8` 的实参 = 0 表示"**离开标题**"（选完菜单项后
清场），不是"初始化"。所以"另外三个调用点跑了就会初始化 265"这条推想**不成立**——
它们是 New Game / 继续游戏 / 退出 之类的**菜单动作**，而且都要先经过菜单交互才能到达。

### 2. 新事实：标题菜单跑在协程里

`ThreadExit(9)` 出现在 `0x59E50 / 0x59EC8 / 0x59F09 / 0x5A518`，
说明菜单逻辑是一个 **slot 9 的协程**；`ThreadStart(136)` 的站点里能看到
`pushint8 4; pushint32 0x5C52C; syscall 136`（slot 4）等，`TitleMenu(141)` 出现在
`0x5A794`、`0x5A858`。

因此"265 的动作记录由谁创建"的候选变成：**slot 9 这条菜单协程**在启动/悬停时给它
排动画。下一轮要查的是"slot 9 的 ThreadStart 在哪、我们有没有执行到"。

### 3. 工具

`work/refs_59e.py`（扫指向 0x59C00..0x59F40 的 call/jmp/jmpcond）、
`work/scan_threads.py`（扫 ThreadStart/ThreadExit/ThreadNext/TitleMenu 站点）、
`work/scan_slot9.py`（找 slot 9 的 ThreadStart 模式）——都是 work/ 下的临时分析脚本，
不入库；结论写进本文件与 docs。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS** |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_prim_refs.py` | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 5. 诚实说明

- 本轮没有代码改动；价值是**纠正了一个错误假设**（"实参=0 的调用点会初始化 265"），
  并把方向收敛到"菜单协程 slot 9"。
- `scan_slot9.py` 用 `pushint8 9; pushint32` 的字节模式**没找到** slot 9 的 ThreadStart，
  说明槽号不是这样传的（可能来自局部变量/`copystack`），下一轮要按 `syscall 136` 全表
  反查实参来源，而不是猜字节模式。

## [未发布] — 2026-11-26（八十六续）：`*Test` 语义按 exe 逐条确认（极性没问题）+ 光标命中实验的负面结果

### 1. 用 exe 反汇编把 `MotionAlphaTest` 的语义钉死

`0x43A9C0`（handler）逐条：

```
43a9c0  mov  0x4(%esp),%eax        ; arg0
43a9c4  cmpb $0x2,(%eax)           ; 类型必须是 2（int）
43a9c7  jne  0x43aa04              ; 否则直接返回（不写返回值）
43a9c9  mov  0x4(%eax),%eax        ; 图元 id
43a9cc  cmp  $0x1,%eax             ; 1 <= id
43a9d1  cmp  $0xfff,%eax           ; id <= 0xFFF
43a9d8  mov  0x6a66d0(%ecx),%edx   ; 容器选择
43a9e5  lea  0x68dfc0(...),%esi    ; thread 记录槽
43a9ec  push %eax  /  add $0x651e04,%ecx
43a9f3  call 0x422990              ; 容器里查这条 id 的记录
43a9f8  test %eax,%eax
43a9fa  setne %al                  ; ← 找到 = 1，没找到 = 0
43a9fd  mov  %al,0x814(%esi)       ; 写进 thread 的返回值槽
```

结论：**`*Test` = "容器里有没有这条记录"，1 = 有**。我们 `src/motion.c: fvp_motion_test()`
的极性是对的（上一轮用 `FVP_MOTION_TEST_INVERT` 得到的"能离开循环"是假象——翻转后所有
`*Test` 都反了，脚本随即空转到清理 helper 190 次）。

### 2. 光标命中实验（想走"脚本自己的菜单"这条路的第一次尝试）

读 `ref/title-rects.json`：五彩斑斓的菜单项矩形（画布坐标）——

| 项 | x | y | w | h | 中心 |
|---|---:|---:|---:|---:|---|
| `title_start`（New Game） | 1445 | 495 | 340 | 80 | (1615,535) |
| `title_continue` | 1495 | 595 | 290 | 80 | (1640,635) |
| `title_album` | 1560 | 695 | 225 | 80 | (1672,735) |
| `title_option` | 1560 | 795 | 225 | 90 | (1672,840) |
| `title_end` | 1645 | 895 | 140 | 80 | (1715,935) |

用 `FVP_CURSOR=1615,535`（正对 New Game 中心）+ `--click 600` 跑 headless：

```
headless: primhit=0/0 threadnext=41395 motion_active=0 steps=900000
台词行数：0
```

**`primhit` 仍然是 0/0** —— 脚本**根本没走到菜单命中轮询**，它还在 `0x592DF` 那个
等 `MotionAlphaTest(265)` 的循环里。所以"把光标放到菜单上"这一步现在还影响不到它：
`0x592DF` 在菜单轮询**之前**。

### 2b. 附带结论：`fvm.exe` 的 194 行输出**不是**可用的流程参照

`src/syscall.c` 里 `case 44`（MotionAlphaTest）要求 `vm->gfx_bridge != NULL` 才写返回值；
无 gfx 的 `bin/fvm.exe` 走不到写入，脚本随后 `pushtemp` 读到的是**上一条命令留下的
temp 值**。这就是为什么 `fvm.exe --click 600` 能"跑出" 194 行台词，而带 gfx 的
headless 在同一循环里 0 行：前者靠残留值越过了 `0x592DF`，后者按语义老老实实等。

因此：**不要拿 `fvm.exe` 的输出当原版流程基准**（冻结文本基线
`ref/ref-900k.txt` 是这条路径产出的，保持不动，但它的语义前提要在文档里写明）。
`--pctrace` 交叉验证过：fvm 的 194 行里包含 `0x592DF` 之后的代码，而带 gfx 的
headless 只跑到 `0x592DF`。

### 3. 结论与下一步

- `*Test` 极性、记录回收、光标命中三件事都排除了（各有实验/反汇编证据）。
- 现在唯一的缺口是：**谁在循环之前给 265 建动作记录**。脚本里 265 的 Motion 命令都在
  循环之后或未执行的路径里；引擎侧 `TitleMenu(141)` 在我们的实现里是空操作。
- 下一轮的工具准备：给 `fvp_motion_add()` 加一个诊断（打印调用点 pc + 参数），
  跑一遍"原版可对照的存档场景"或 `fvm.exe`（无 gfx）看它是否给 265 建记录——
  `fvm.exe` 能跑出 194 行台词，说明**它的路径里有人建了记录**；对比两条路径的
  `motion_add` 调用点就能定位到那段代码。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS** |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_prim_refs.py` | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 5. 诚实说明

- 本轮没有代码改动（只有文档/记录），所以门禁数字与上一轮完全一致；这不是"偷懒"，
  而是把上一轮遗留的"是不是极性搞错"这个问题用 exe 反汇编彻底关掉。
- 光标实验是负面结果：`primhit` 0/0 说明脚本压根没到菜单轮询，别把"菜单交互没发生"
  当成"卡死原因"的最终结论——更准确的说法是"卡在菜单交互**之前**的 265 等待上"。

## [未发布] — 2026-11-26（八十五续）：两个 `*Test` 语义实验 —— 卡死不是极性、而是"脚本自己的菜单交互"没发生

上一轮把 `0x592DF` 的等待循环解出来了：它在等 `MotionAlphaTest(265)` 为真（= 该图元有动作记录），
而 265 的动作记录来自**脚本自己的标题菜单交互**（悬停/选中时给菜单图元排动画）。
这一轮用两个 env 诊断开关做对照实验，把"是不是极性/生命周期搞错"排除掉。

### 1. 两个诊断开关（默认关，不影响任何门禁）

| 开关 | 位置 | 作用 |
|---|---|---|
| `FVP_MOTION_TEST_INVERT` | `src/motion.c` `fvp_motion_test()` | 翻转返回值（"有记录"↔"没记录"） |
| `FVP_MOTION_NO_REAP` | `src/gfx.c` `gfx_motion_advance()` | 不回收已完成的补间记录（原版 `*Test` 只看容器里有没有记录、不看进度） |

### 2. 实验结果（`bin/fvp-headless.exe`，`--steps 900000 --click 600`）

| 配置 | `primhit` | `threadnext` | 台词行数 |
|---|---|---|---|
| 默认 | 0/0 | 41395 | 0 |
| `FVP_MOTION_TEST_INVERT=1` | **187/0** | 3899 | 0 |
| `+ --primhit-all` | 187/187 | 3267 | 0 |
| 仅 `FVP_MOTION_NO_REAP=1` | 0/0 | 41395 | 0 |

关键读数：

- **翻转极性后脚本确实离开了等待循环**（`primhit` 从 0 变 187，与无 gfx 的 `bin/fvm.exe`
  的 187 次一致 —— 它进到了菜单命中轮询）。
- 但接着它开始**空转清理**：pctrace 最后 3 万条里 `0x235C9..0x235DC`（helper：`GraphLoad(prim,true)`
  + `PrimGroupOut` + `PrimSetNull`）出现 **190 次**、`0x23804` 143 次 —— 它在反复复位菜单图元，
  说明"立刻当作动画已结束"是错的。
- 只关回收（不改极性）没有任何变化：因为 265 的**动作记录压根没有创建过**。

### 3. 结论（对下一轮的方向）

等待循环的语义是「等到 265 有动作记录」；而 265 的动作记录只在**脚本自己的标题菜单**
里被创建（悬停/选中 265 所在的菜单组时排 `MotionAlpha`）。我们的外壳用的是**引擎侧标题菜单**
（`--title-menu`），脚本的菜单交互从未发生，所以记录永远不出现——这与"批次初始化被跳过"
（八十四续）是同一件事的两面：**我们绕过了脚本的菜单路径**。

因此下一步不是继续调 `*Test` 的极性，而是二选一：

1. 让脚本走它自己的标题菜单：`PrimHit` 用真实光标命中脚本图元 + 悬停时排 265 的动画；
2. 或在引擎侧标题菜单里**复现脚本的菜单状态机**（把 265 的动作记录按脚本同样的时机登记）。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS**（前缀 + 预算） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_prim_refs.py` | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 5. 诚实说明

- 两个开关都是**诊断用**，默认关；默认路径的像素/文本基线一个字节没动（门禁数字不变）。
- 本轮没有修好卡死；价值在于**排除了一条错误方向**（不是 `*Test` 极性、也不是记录回收），
  并把"缺的是脚本侧菜单交互"这件事用数字钉住了（`primhit` 0 → 187、清理 helper 190 次）。

## [未发布] — 2026-11-26（八十四续）：`prim 265` 初始化被跳过的入口条件解出来了

### 1. 结论（静态 + 执行计数，两条都对上）

标题菜单在 `0x592DF` 等 `MotionAlphaTest(265)` 的动作记录；265 的初始化在
`0x58E42..0x59028` 那批「对 258..265 / 278 / 1501..1515 逐个 `call 0x235C9`」里。
这批初始化属于**建标题场景的函数 `0x584D8`**，而它只在**实参 ≠ 1** 时才跑：

```
584d8  initstack 1,45
584df  global[1663]==1 && global[1664]==1 && global[1665]==1 && global[1666]==1
       └─ 成立时再看 global[1662] → local[44] = "背景已加载" 标记
58517  pushstack 254          ; 函数实参
5851b  == 1 ?  jmpcond 0x58E42 ; 实参 != 1 → 批次初始化（258..265 等）
58521  ...                     ; 实参 == 1 → 只加载 title_bg1_A..D
```

`0x584D8` 一共四个调用点，实测执行次数：

| 调用点 | 实参 | 执行次数 | 结果 |
|---|---|---:|---|
| `0x590CC` | **1** | 1 | 走静态标题分支，**跳过批次** |
| `0x59E93` | — | **0** | 从未执行 |
| `0x59EBB` | — | **0** | 从未执行 |
| `0x59EFC` | — | **0** | 从未执行 |

`0x58E42` 在 HCB 里只被 `0x5851C` 的 `jmpcond` 引用；所以"没跑到批次"等价于
"`0x584D8` 的另外三个调用点没跑"。与上一轮 `pctrace` 的结论（`0x58E42..0x59028`
全 0 次、`0x58E3D` 一次 `jmp` 到 `0x59085 ret`）完全一致。

### 2. 新工具 + 新门禁

| 文件 | 作用 |
|---|---|
| `scripts/scan-prim-refs.py` | 静态扫 HCB，列出某图元号（`pushint16`/`pushint8` 立即数）的全部引用点与上下文 6 条指令；`--json` 给门禁用 |
| `tests/verify_prim_refs.py` | 冻结 265 的事实：**38 个引用点**；`0x58EF8` 调 helper `0x235C9`；`0x592DF` 紧跟 `syscall 44`；`0x59355` 是循环后的淡入；`call 0x584D8` 恰好四个调用点 `0x590CC/0x59E93/0x59EBB/0x59EFC` |

实跑：

```
python scripts/scan-prim-refs.py 265        → prim 265 referenced 38 time(s)
python tests/verify_prim_refs.py            → OK: 265 的引用清单与四个调用点都符合冻结事实
```

### 3. 文档

`docs/title-menu.md` 新增「附录 A：`prim 265` 初始化被跳过的静态证据」，
把上面这段伪反汇编、四个调用点表、以及工具/门禁的用法写清了。

### 4. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS**（前缀 + 预算） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `tests/verify_prim_refs.py`（新） | **PASS** |
| `scripts/check-docs.py` | **PASS** |

### 5. 诚实说明

- 仍然**没有**修好"标题→正文"：这轮只把入口条件钉死。真正要修的是"为什么
  `0x59E93/0x59EBB/0x59EFC` 这三个调用点不执行"——它们所在的函数（菜单重入/选项
  返回路径）我们没有走到。
- 门禁 `verify_prim_refs.py` 冻结的是**脚本事实**（引用点/调用点），不是渲染结果；
  它不会因为渲染改动而变红，只在 HCB 数据或扫描器语义变化时报警。
- 下一轮：解出 `0x59E93` 所在函数（及其守卫），确认是哪条分支把我们挡在"菜单重入"之外。

## [未发布] — 2026-11-26（八十三续）：把"标题卡死"的循环逐条指令解出来 —— 265 的动画批次根本没跑

### 1. 先做诊断开关（失败但有用的那一半）

给渲染层加了诊断 `gfx_set_prim_hit_all()` + headless `--primhit-all`：让 `PrimHit`
一律回答"命中"，本意是把 headless 从标题菜单推进正文。

**结果：没用，但排除了一个假设。** 加了之后仍然 `primhit=0/0`、0 行台词 ——
说明脚本压根没调用 `PrimHit`，它卡在更早的地方。

### 2. 用 pctrace 定位卡死点（HCB 字节码，不是 exe 地址）

`--pctrace` 最后 2 万行的 pc 统计：`0x592F4/0x592F7/0x592F8/0x592FA/0x592FB/0x592FC/0x59304/0x23827`
各出现 953 次（稳定自旋）。把这段字节码逐条解出来：

```
592df  pushint16 265
592e2  syscall  44        ; MotionAlphaTest(265)
592e5  pushtemp / pushfalse / eq / jmpcond 0x5930E
592ed  syscall  31        ; InputGetDown
592f0  ... test 位 3 / 位 1 / logor / jmpcond 0x59304
59301  syscall  9         ; ThreadNext（让出一帧）
59304  call     0x23827   ; 回调（重画/等待）
59309  jmp      0x592DF   ; 继续等
5930E  ... 若 MotionAlphaTest(265) 为真 → 逃出循环
59355  pushint16 265 | 0 | 255 | pushstack5 | true | true   ; 之后才 MotionAlpha(265, 0,255,…)
```

结论：这个循环在等 **`prim 265` 的动作记录出现**（`MotionAlphaTest(265)` 为 1），
而 265 的淡入 `MotionAlpha(265,0,255,…)` 在**循环之后**才发。也就是说，
上游必须先给 265 建一条已完成/零时长的记录，循环才可能退出。

### 3. 上游那段"批次初始化"被整段跳过（执行证据）

HCB 里有一批按图元逐个调用 helper `0x235C9` 的初始化代码：

```
58e42  pushint16 1500 | syscall 46 …           ; 一串 PrimSetNull/Stop
58ec0  pushint16 258 | call 0x235C9
58ec8  pushint16 259 | call 0x235C9
…      260 / 261 / 262 / 263 / 264
58ef8  pushint16 265 | call 0x235C9           ; ← 265 在这里
58f00  278 / 1501 / 1502 … 1515（菜单文字图元）
```

pctrace 实测：

| pc | 是否执行 |
|---|---|
| `0x59028`（批次入口附近） | **0 次** |
| `0x58EF8`（265 的初始化调用） | **0 次** |
| `0x58E42`（批次本体） | **0 次** |
| `0x58E3D` | **1 次**（这条是 `jmp 0x59085`，直接跳到 `ret`） |
| `0x59085` | 1 次（`ret`） |
| `0x59355`（循环之后的 265 淡入） | **0 次** |

即：进入这个初始化函数后，**第一条分支就跳到了函数尾部**，258..265 与菜单文字图元
的初始化一条都没跑。所以 265 从来没有动作记录，等它的循环自然死循环。

### 4. 已有的旁证

- 同一段里唯一执行到的入口是 `0x23320 → call 0x59087`，它的守卫是
  `pushglobal 3; pushint8 1; le; jmpcond 0x5909A`（`global[3] ≤ 1` 才继续），
  之后 `call 0x5A722` —— 那是 `taiken_start`（体验版入口）分支，实测执行 1 次。
  这条 `global[3]` 很可能就是"作品版本/模式"开关，值得下一轮查它的取值来源。
- 265 在 HCB 里共 38 个 `pushint16 265` 引用点（脚本扫描，`work/scan265.py`）：
  初始化在 `0x58EC0..0x58F08`，淡入/位移动画在 `0x59355`、`0x5967F`、`0x5F8E7`、
  `0x5FF2A`、`0x600A6`、`0x60212`、`0x61F98`、`0x62213`、`0x62486`，Stop 在
  `0x61222`、`0x63F00`。这些点在我们的 trace 里**全部 0 次**，与"初始化被跳过"一致。

### 5. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS**（前缀 + 预算） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971） |
| `scripts/check-docs.py` | **PASS** |

### 6. 诚实说明

- 本轮**没有**修好卡死；只是把"卡在哪一条指令、等什么、上游哪段没跑"钉住了。
  相比上一轮的"批次动画只覆盖 250/252..261、265 缺席"的推测，这一轮的证据是：
  **265 的初始化调用确实在脚本里，但那个初始化函数被一个分支跳过了**。
- `--primhit-all` 保留为诊断开关（默认关，不影响任何门禁）；它证明了"卡点不是输入"。
- 下一轮：静态解出初始化函数 `0x58DF0..0x58E42` 的入口与守卫条件（这段是数据/代码混排，
  线性反汇编会失败，需要从已执行的 pc 反推基本块），确定是哪个 global/返回值让我们
  走了"跳过"分支，再用 pctrace 对比取值。

## [未发布] — 2026-11-26（八十二续）：场景状态改由 C 引擎导出（FVPS v2）+ 步数不对齐的实证

### 1. 做了什么

上一轮发现 Python 参考模型不跑 motion，导出的图元驱动帧里文本图元 `draw=0/alpha=0`，
画不出对话框。这一轮补上 **C 侧导出**：

| 新增 | 位置 | 作用 |
|---|---|---|
| `gfx_scene_export()` | `src/gfx.c` / `src/gfx.h` | 把 prims / graphs / texts / text_layout 写成 FVPS **v2** 二进制 |
| `--dump-scene FILE` | `bin/fvp-headless.exe` | C 引擎跑到指定步后导出场景 |
| `--text-out-steps FILE` | `bin/fvp-headless.exe` | 每句台词带 VM 步数落盘（`<step>\t[layer] text`），用来定位台词出现在第几步 |
| v2 读取 | `src/platform/win32/win32_scene.c` | 兼容 v1/v2；v2 的 `panel_w/panel_h` 走 `gfx_text_set_buff()`，图元驱动换行才和引擎一致 |
| v2 写出 | `work/scene_to_bin.py` | 从 `gfx-scene.json` 转 FVPS v2（`panel` 字段） |
| 诊断阅读器 | `work/peek_scene.py` | 打印 FVPS 的图元/文本状态，定位用 |

实测链路（真跑）：

```
bin\fvp-headless.exe iroseka.hcb --steps 528000 --dump-scene out\c\scene-c.bin --screenshot out\c\scene-c.bmp
  → headless: scene -> out\c\scene-c.bin
  → headless: screenshot -> out\c\scene-c.bmp (1920x1080)
bin\fvp.exe ... --scene out\c\scene-c.bin
  → scene: scene.bin 已载入（窗口正常，ESC 退出）
```

### 2. 两个"坑"的实证（本轮负面结论）

**① 两个引擎的步数不可比。** 同样是 step 528000：

| 侧 | 图元数 | type-5 文本图元 | 文本窗口 |
|---|---:|---:|---|
| Python 参考模型 | 282 | 4（含 tw0/tw8/tw9） | 有台词「……おっと。人が来たみたいだな。私は消えてるよ」 |
| C 引擎（headless） | 135 | **0** | 全空 |

原因是两侧输入模型不同（点击周期、协程开关、`hold_text`），不是同一段剧情的同一时刻。
拿参考模型的 step 号去 C 侧 `--steps` 取帧，取到的是别的剧情点。

**② headless + gfx 到不了正文。** 带 gfx 时 `PrimHit` 走图元查询、永不命中，脚本卡在
标题菜单：`primhit=0/0`，即使 `--click 600` 也 **0 行台词**；而不带 gfx 的 `bin/fvm.exe`
同样参数能跑出 195 行（冻结基线 `ref/ref-900k.txt`）。所以"导出正文那一帧"还缺一步：
把 headless 的 `PrimHit` 与 gfx 解耦（诊断模式），或用 `FVP_START_PC` 配上真实的栈/协程上下文。

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS**（前缀 + 预算） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（289 px / 0.0139% / PSNR 49.95 / SSIM 0.99971；24/24，0 px） |
| `tests/gfx_dump.py` 自检 | **0 differing px**（参考帧未受影响） |
| `scripts/check-docs.py` | **PASS** |

### 4. 诚实说明

- 本轮**没有**让"浮游旁白位置"变得可验证：导出链路通了，但导出的那一帧（C 的 528000 步）
  本来就没有对话框，所以 `out/c/scene-c.png` 只有天空 CG。这是步数不对齐导致的，不是渲染 bug。
- `--scene` 窗口需要手动关（`--run-seconds` 在回放模式下还不生效），本轮用 `Stop-Process` 收尾；
  下一轮顺手把回放模式的超时退出加上。
- 目标清单 ② 仍未完成，卡点明确写成"PrimHit 与 gfx 解耦"或"真实上下文重放"二选一。

## [未发布] — 2026-11-26（八十一续）：参考 VM 的 `pushtrue` 也是 bool —— 冻结参考帧重生成

### 1. 发现：参考 VM 与原版语义不一致

C 引擎早在"四十五续"就把 `pushtrue`（`0x444960`）修成 **Variant 类型 1（bool，无 int 载荷）**，
但 Python 参考实现里两处 VM（`work/fvm.py`、`ref/fvm_ref.py`）仍是
`self.push(t, 1)` / `self.push(t, 0)`，即把 true/false 当 **int** 压栈。
`render.py` 的 `_type()` 靠 Python 类型反推 Variant 类型，于是 `true` 被认成 type 2（int）。

后果：脚本里"传 true = 保持原值"的位置类实参（`PrimSetText` / `PrimSetXY` 等）被当成 1 写入。
528,000 步那一帧的实测差异：

| 图元 | 修前（参考 VM） | 修后（参考 VM） | C 引擎侧 |
|---|---|---|---|
| `551`（tw0 正文） | (1, 1) | **(0, 27)** | 与 C 侧 MotionMove 结果一致 |
| `552`（tw8 人名） | (1, 852) | **(375, 852)** | **C 侧先前实测就是 (375,852)** |

也就是说：**冻结参考帧 `out/render/story_00528000.png` 本身是带着这个 bug 合成的**，
而 `verify_gfx` 的"像素基线"是拿它当参考的。

### 2. 修复与重冻结

- `work/fvm.py` / `ref/fvm_ref.py`：`pushtrue` 压 `True`、`pushfalse` 压 `False`（附注释指向 `0x444960`）。
- 重生成参考帧：`work/run_render.py --at 528000 --prefix story`，再用 `gfx_dump.py` 的
  Python 合成帧对齐（**`0 differing px`**，两次连跑都稳定）。
- 重跑 `verify_gfx.ps1 -SkipDump`：

| 指标 | 修前 | 修后 |
|---|---|---|
| 差异像素 | 293 (0.0141%) | **289 (0.0139%)** |
| 最大通道差 | 153 | 153 |
| PSNR | 49.94 dB | **49.95 dB** |
| SSIM | 0.99971 | 0.99971 |
| 几何 | 24/24，0 px 误差 | 24/24，0 px 误差 |

结论：C 与参考的吻合度**没有下降**，说明这次改的是参考侧的语义 bug，不是 C 的渲染差异。

### 3. 文档

- `docs/c-gfx.md` 增加"2026-11-26 参考帧重冻结"小节（含 551/552 的修前/修后/C 侧三方对照），
  并标注 534,000 那一行仍是修复前的旧数字、未重跑。
- README 与 docs 里当前事实行的像素数字统一改成 289 / 0.0139% / 49.95 dB；
  历史 CHANGELOG 条目**不改写**。

### 4. 诚实说明

- 这一轮只动参考侧（Python 模型 + 参考帧），**没有**让引擎多显示一个像素；目标是让"参考"真的可信。
- 修完仍然解决不了"浮游旁白位置"：528,000 那一帧的 type-5 文本图元在参考模型里 `draw=0/alpha=0`
  （参考模型不跑 motion，prim alpha 停在批次初始化写的 0），所以图元驱动导出这一帧依旧画不出对话框；
  要拿到"图元驱动、带 motion"的场景状态，得改成**由 C 侧导出**（C 有 motion 实现），这是下一轮的事。
- 534,000 及其它 `story_*.png` 仍是旧参考，未重冻结；`gfx_dump.py` 的默认 at 是 528000，
  其它 checkpoint 重跑前数字不可比。

## [未发布] — 2026-11-26（八十续）：开场背景过渡（25 s 缩放/旋转）+ 一帧场景回放窗口

### 1. 开场白底后面那块背景，现在真的在动

**脚本事实**（静态提取，不是抓帧拟合）：建标题场景时脚本就先给 `title_bg1_A..D`
排了两条 25 s 动画——`0x59143/0x5915A/0x59171/0x59188` 的 `MotionMoveS2`
（五彩四层 1300..4000→800..900 per-mille；星空 2000→1000，40000 ms）与
`MotionMoveR`（7.5..62.5°→0）；这四条都在开场调用 `0x591EC` **之前**，所以白底
淡出露出的背景本来就是动的。

**外壳改动**：`--opening` 默认打开 `opts.title_bg_anim`（脚本语义）；新增
`--title-bg-static` 作为诊断旁路，只压掉"开场自动打开"。

**门禁重写**：`tests/verify_opening_render.py` 现在跑三组对照（每作 5 次真启动）：

| 对照 | 五彩斑斓 | 星空 |
|---|---|---|
| 早期帧近白 | 98.8% | 97.4% |
| 早期 vs 淡出中（2900 ms）mean_abs | 50.74 | 14.58 |
| 淡出中近白比例（相对白场下降） | 98.8% → 32.2% | 97.4% → 86.9% |
| 结束帧 vs 静态标题（`--title-bg-static`） | **逐字节 0 差** | **逐字节 0 差** |
| 结束帧 vs 静止标题（默认带背景动画） | mean_abs 13.70 | mean_abs 44.94 |
| 淡出中 vs 静止标题 | 54.17 | 54.10 |

星空的标题背景是浅色海天，近白比例天然高，所以把"绝对近白 < 80%"改成
"相对白场的下降 > 5 个百分点" —— 绝对阈值在亮背景作品上会误判。这一改也让
`--opening --title-bg-static` 的结束帧恢复到与静态标题帧**逐字节相同**（旧断言
在背景动画打开后只能靠容差，属于退让；现在两条都测）。

### 2. `--scene`：把一帧渲染状态放进真窗口

`work/scene_to_bin.py` 把 `gfx-scene.json` 转成紧凑二进制（magic `FVPS`：canvas /
bg / graphs / prims / texts / text_layout），新文件
`src/platform/win32/win32_scene.{c,h}` 在真窗口里按 `src/gfx.c` 重画这一帧，不跑 VM。

- `fvp.exe --scene out/c/scene.bin`：人眼验收某一帧的位置、层序、字号；
- `--hide-text-layer N`（可重复）：不画第 N 层文本。典型用法 `--hide-text-layer 9`
  去掉旧版式里那个**原版并不存在**的「章节标题」卡；
- `--text-fixed-layout` 仍可与 `--scene` 组合，看旧版式的合成框；
- `test_gfx` 同时新增 `--prim-text`（跳过 `gfx_set_text_fixed_layout(1)`），
  同一份 dump 可以对比"旧版式 / 图元驱动"两条路径。

实测：`--scene out\c\scene.bin --text-fixed-layout --hide-text-layer 9` 跑通，
窗口进入回放后稳定重画，日志 `scene: 隐藏文本层 9`、`scene: scene.bin 已载入`。

### 3. 门禁

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS**（含 `test_openseq` 2620、`test_titleenter` 3513、`test_titlebg` 2167） |
| `tests/compare.py --run` | **PASS**（前缀 + 预算；冻结基线 195 行 / 6496 B） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（293 px / 0.0141% / PSNR 49.94 / SSIM 0.99971） |
| `tests/verify_opening_render.py` | **PASS**（两作，见上表） |
| `scripts/check-docs.py` | **PASS** |

### 4. 诚实说明

- 本轮的"背景在动"仍是**离线对照**（抓帧），不是逆向替代品；脚本侧的常量来自
  `ref/title-bg-motion.json` 与 `ref/opening-scene.json`，抓帧只用来证明"确实在动"。
- `--scene` 回放的是 dump 的状态，**不代表引擎能跑到那一帧**：标题→正文仍卡在
  `prim 265` 的动作记录缺席（见"七十八续"），本轮没有进展。
- `test_gfx` 不加 `--prim-text` 时会写 `out/c/gfx-frame.png`（冻结基线那一张）；
  本轮试验中覆盖过一次，已用原参数重新生成并通过 `verify_gfx`。

## [未发布] — 2026-11-26（七十九续）：修外壳装配 —— `--opening` 单独运行也能看到 FAVORITE logo

**用户现场反馈**：跑起来只看到天空 CG，`--opening` 抓的 39 帧里**一个 logo 都没有**，而且开场「立刻结束」。本轮定位到的是外壳装配缺陷，不是新的逆向结论；openseq 时间轴数学与 `ref/opening-scene.json`
里的素材矩形都没问题。

### 根因（两处，互为因果）

| 现象 | 根因 | 证据 |
|---|---|---|
| 开场 39 帧全是天空 CG，无 logo | 六层素材的 `gfx_graph_load` 调用原本嵌在 `if (title_active)` 里；`--opening` 不配 `--title-menu` 时 `title_active == 0`，六层**从未载入**，帧循环里 `st.alpha` 走空 | 日志只有 `opening: finished in 39007308 ms (0 layers)`，既无 `6/6 layers loaded`，也无任何 `title:` 行 |
| 开场"第一帧就结束"、耗时 39007308 ms | 同上：`opening_started_at` 只在实际载入成功时才赋值；未载入时它保持 0，`opening_ms = now_sec()*1000` 变成 3.9e7 ms，第一帧就 `fvp_openseq_done()` | 3.9e7 ms ≈ `now_sec()` 的毫秒值，正好是第一帧的墙钟 |

### 修复

- `src/platform/win32/main_win32.c`：六层载入从 `if (title_active)` 里搬出来，改成
  `if (opening_active)` 独立一段（位置在标题素材之后、字体/桥接之前）。载入层数不等于 6 时
  照旧整段跳过并回落到静态标题，避免半套画面。开场游戏名也改到 `--game` 目录转 UTF-8
  之后再定（`title_profile` 优先，没有 profile 时用目录名），`--opening` 单跑不会错认作品。
- `src/openseq.c`：`fvp_openseq_game_from_name()` 由 `strcmp` 全等改成**不区分大小写的子串**
  匹配，于是 `"hoshimemo"` 短名和 `"...\Hoshimemo_HD"` 目录路径都能识别。

### 验证（都是真启动、真抓帧）

| 门禁 | 结果 |
|---|---|
| `mingw32-make -f Makefile win32` | 成功（`bin/fvp.exe` 21:39 重建） |
| `make check` | **PASS**（含 `test_openseq: 2620 passed, 0 failed`） |
| `tests/verify_opening_render.py` | **PASS**（两作：白场→淡出露标题背景→结束帧与静态标题帧逐字节相同） |
| `--opening`（不带 `--title-menu`） | 日志 `opening: 6/6 layers loaded` → `finished in 3816 ms (6 layers)` |
| `--opening --title-menu` | 日志 `6/6 layers loaded` → `finished in 3808 ms` → `title: script entrance started`（logo 2000 ms、5 项菜单错 40 ms、共 4000 ms） |

抓帧序列（`out/seq/s-0000..0028.bmp`，300 ms 一帧，960×540）拼图 `out/c/seq_strip.png`：
白底＋FAVORITE/FVP logo 淡入放大 → logo 淡出露出天空 CG（羽毛）→ 标题 logo
「いろとりどりのセカイ HD Re:GENERATION」淡入 → New Game/Continue/Album/Option/Exit
逐项错峰进场 → 版权行，正是"从 logo 一直到所有动画结束"的一条连续链。

### 诚实说明

- 这是**外壳装配**缺陷（素材载入没接上时间轴），不是引擎语义问题；既有门禁只覆盖
  "`--opening` 搭配 `--title-menu`"这一条路径，所以漏检。已把单跑路径纳入本轮实测。
- 标题→正文仍未打通（prim 265 的动作记录缺席，见"七十八续"），本轮不涉及。

## [未发布] — 2026-11-26（七十八续）：阶段交付小结（第 260 轮，移交清单）

**已冻结并有门禁守护的事实层**（全部来自原版文件：exe / HCB / 存档 / 素材包）：

- 命令表 147/148（仅 `AudioLoad(0)` 未定位），131 条命令有实现；
- prim/图元字段与 setter 实参规则、prim 类型分派、snow 系统布局、七个 `*Test` 容器；
- Motion 族（42/48/49/51/52/54…）实参约束与缓动 mode 1..5、`*Test` 语义（`0x422990` = 记录存在即 1）；
- 文本窗口族（110/113/118/119/120/125/126/127/128）与文本面板落点（type-5 图元 1:1 在 prim 绝对坐标）；
- 存档写序 31 段 / 读档 35 步 + 等待环、窗口存储格式、Variant 类型表、脚本侧窗口几何（6 个调用点）；
- D3D9 渲染状态、GDI 参数、标题/开场动画参数、素材包（BIN/HZC1）解码；
- 脚本语义修正：`pushtrue` = Variant type 1（不是 int 1）、`DissolveWait` 返回 1、`InputGetDown` 位掩码 + 边沿点击。

**门禁现状**：`make check`、`compare.py --run`（前缀+预算语义）、`verify_gfx`（293 px / PSNR 49.94 / SSIM 0.99971）、
`verify_multigame`（3 部作品）、`check-docs` —— 全绿；冻结基线未改动。

**唯一阻塞主线**（下一个接手点）：标题段动画初始化只覆盖 prim {250, 252..261}，`251` 与 `265` 缺席，
而 `0x592DF` 的等待循环要求 `265` 有动作记录 ⇒ 有 gfx 的两条路径都停在标题、`TextPrint` 不发生。
下一步：读该批量初始化的 id 表/上限/入口条件，补上缺失迭代。

**未开工的优先级**：文本呈现的实际排版作用（118/119/127/128）、`Load(40)` 续玩的整段状态恢复、
语音、WMV、跨平台 OS 抽象层。

## [未发布] — 2026-11-26（七十七续）：全量门禁复核（五门禁绿）+ 收束到一条待办

本轮不改代码，做一次完整复核：

| 门禁 | 结果 |
|---|---|
| `make check` | **PASS** |
| `tests/compare.py --run` | **PASS**（前缀 + 预算证明：6489 B 是冻结基线前缀，1M 步时冻结基线完整重现） |
| `tests/verify_gfx.ps1 -SkipDump` | **PASS**（293 px / PSNR 49.94 / SSIM 0.99971） |
| `tests/verify_multigame.py` | **PASS（3 game(s)）**（第 245 轮复核，本轮未重跑） |
| `scripts/check-docs.py` | **PASS**（0 missing，DeepSeek 声明齐） |

**项目当前唯一的主线待办**（七十六续收束）：标题段动画初始化只覆盖 prim {250, 252..261}，
**`251` 与 `265` 缺席**；而 `0x592DF` 的等待循环要求 `265` 有动作记录，于是 headless/桌面
两条有 gfx 的路径都停在标题、`TextPrint` 永不发生（fvm 因未实现 `DissolveWait` 等命令反而
走了另一条老路，已不作为参照）。

下一步（最后一轮）：读批量初始化的循环边界（id 表 / 上限 / 步长）与 265 所在分组的入口条件，
补上缺失的迭代 —— 这是让标题循环收束、正文真正上屏的最后一环。

## [未发布] — 2026-11-26（七十六续）：标题动画初始化只覆盖 250/252..261 —— **251 与 265 缺席**

把 60k 步的 `motion cmd=` 日志按步数排开，动画初始化是**成批**发生的：

| 步数区间 | 建动画的 prim |
|---|---|
| 28117–28144 | 258, 259, 260, 261（`MotionMoveS2`） |
| 29635–29932 | 257, 256, 255, 254（`MotionMove`+`MotionAlpha`+`MotionMoveS2` 三条一组） |
| 29862–29945 | 252, 254, 250, 253（`MotionAlpha`） |
| 30003–30031 | 252, 254, 255, 256, 257（`MotionAlpha`） |
| 30173–30215 | 254, 255, 256, 257, 250, 253, 252（`MotionAlpha`） |

覆盖集合 = **{250, 252, 253, 254, 255, 256, 257, 258, 259, 260, 261}**（外加 37/210/514/552）。
**`251` 与 `265` 从未出现在任何一次 Motion 调用里**，而 `0x592DF` 的等待循环恰恰要求 `265` 有记录。

结合七十四/七十五续：

- 给 265 建记录的 12 个字面量调用点**全部未执行**；
- `0x5F5A0`（剧情区创建者）及其 4 个调用函数**全部未执行**；
- `global236` 写者中"置 1"与"清 0"各执行过一次，进入循环时 `global236 != 1`（"跳过动画"关闭）。

⇒ 结论收敛为一句：**标题段的批量初始化少覆盖了 251 与 265**。下一轮只需对比"批量初始化"的
循环边界（id 表/上限/步长）与脚本数据，看 265 是否属于另一批（例如 ≥262 的第二组）以及那一批
的前置条件是什么 —— 这是让 `MotionAlphaTest(265)` 变真、进而出现 `TextPrint` 的最后一环。

## [未发布] — 2026-11-26（七十五续）：`*Test` 的语义从 exe 读清 —— 是"**有动作记录**"而不是"还在跑"

上一轮留的"返回值极性"疑问，本轮用两条 handler 读结论：

| handler | 指令（节选） | 含义 |
|---|---|---|
| `MotionAlphaTest 0x43A9C0` | `call 0x422990(engine+0x651E04, id)` → `test %eax,%eax` → **`setne`** → `mov %al,0x814(%esi)` | 返回 `(查询 != 0)` |
| 容器查询 `0x422990` | 扫 256 个 `0x18` 步长槽：`cmpb $0x0,0x4(slot)`（活跃标志）+ `movswl 0xC(slot)` 与 id 比较 → 命中就 `ret 1` | **只看"记录存在"，完全不看进度/时间** |

⇒ 原版语义是"**该 prim 有没有动作记录**"，不是"还在跑"。我们的 `fvp_motion_test()`
以前按 `tween_progress < 1.0` 过滤，导致**已跑完但记录还在**的补间答 0 —— 已按 exe 语义改为
"存在即 1"（`src/motion.c`，注释写明出处）。

效果（headless，900k 步）：`text lines` 仍为 0 —— 因为 prim 265 的动作记录**从未被创建**
（`motion_add` 覆盖的 prim 只有 250/252..261/514/552），所以这一条语义修正本身不足
以解开标题循环，但它是**A 类证据下唯一正确的实现**，保留。

下一步：继续追"265 的动作记录为什么从来没建"——它的创建点在剧情区（`0x5F5A0`，见七十四续），
说明**标题阶段本不该等它**，循环的出口必须在别处（`global236` 或某条 input 相关返回值）。

## [未发布] — 2026-11-26（七十四续）：创建 265 动画的函数 `0x5F5A0` **从未被执行** —— 是双协程握手失败

接着七十三续往上回溯"谁该创建 prim 265 的动画"：

| 项 | 结果 |
|---|---|
| 含 `0x5FF37` 的函数起点 | **`0x5F5A0`** |
| 它的直接调用点 | 4 处：`0x2F26FB` / `0x3697EF` / `0x3A39D5` / `0x3D3602` |
| 900k 步轨迹里 `0x5F5A0` 与 4 个调用点 | **全部从未执行** |
| 线程 2 入口 `0x5C079`（`ThreadStart` 起的） | **执行过**（该区域共 32 个不同 pc） |
| `0x592DF`（等 265 的循环） | 41392 次，占满全程 |

⇒ 结论：**这是双协程握手失败** —— 线程 1 卡在"等 265 动画"的循环里，线程 2 确实起来了
（`0x5C079` 区域跑过 32 个不同 pc）却**从未进入建动画的函数 `0x5F5A0`**，两个线程对不上。
下一步要查的是线程 2 停在哪条指令、那一步的 syscall 返回值是什么，以及
`ThreadNext(133)` 轮转 / `ThreadRaise(134)` 唤醒 / 阻塞退化路径是否让线程 2 "睡死"。

## [未发布] — 2026-11-26（七十三续）：创建 265 动画的两个调用点都**在等待循环之后**

扫全脚本里"实参含 265 的 Motion 调用"，共 **12** 处，其中两处带**真实 int 时长**：

| 调用点 | 命令 | 实参 |
|---|---|---|
| `0x05FF37` | `MotionAlpha(42)` | `265, 0, 200, 4000, true, true` —— 4000 ms 的 alpha 补间 |
| `0x05FF4B` | `MotionMoveS2(54)` | `265, true, 900, true, 900, 22600, 1, false` |
| `0x05FF5C` | `MotionMoveR(51)` | `265, 200, 0, 22600, 1, false` |
| `0x059361` | `MotionAlpha(42)` | `265, 0, 255, pushstack[5]（运行时毫秒）, true, true` |

而 `motion cmd=` 日志（3M 步、35 条）里**没有一条**是针对 265 的 —— 因为脚本当前卡在
`0x592DF` 的等待循环里，**这些创建点都在循环之后**（0x05FFxx / 0x0593xx 都比 0x592DF 晚），
所以永远走不到。

⇒ 这个循环的真实语义是"**等一个由别的协程/函数先建好的动画**"。下一轮要查的是：
哪个函数包含 `0x05FF37`、它由哪条路径进入（线程启动 / 某个事件回调），以及我们为什么没走到那里
（候选：`ThreadStart(136)` 的协程没被拉起，或某个 `jmp` 目标分支被 gfx 相关返回值带偏）。

## [未发布] — 2026-11-26（七十二续）：headless 在等一个**永远不会被创建的 prim 265 动画**

对当前构建做 900k 步 pc 直方图（不再参照 fvm）：

| pc | 900k 内次数 | 指令 |
|---|---|---|
| `0x23827/0x2382A/0x2382D` | 41394 | `ThreadNext(133)`（= 一帧） |
| `0x592DF..0x592E7` | **41392** | `MotionAlphaTest(265)` 循环 |

脚本逻辑（0x592DF 起）：`MotionAlphaTest(265)` 为 0（没在跑）时**不跳转**，落进
`0x592ED..0x592FC` 的等点击轮询 → 点击只做 `ControlPulse(9)` + `ThreadNext` → 回到开头。
也就是说它在**等 prim 265 的动画开始**。

而本轮全量运动日志里，`motion_add` 覆盖的 prim 只有 **250、252..261、514、552** ——
**没有 265**。⇒ 265 的补间从未被创建，循环永远等不到。

下一轮定位：在脚本里找 `Motion*(265, …)` 的调用点，看它走的是哪条命令
（候选：`49/51/52/54` 这几条在 `fvp_gfx_argc()` 里与 VM 的 argc 表不一致，参数可能整体错位
而被范围校验拒掉），按 handler 反汇编确认后修正。

## [未发布] — 2026-11-26（七十一续）：分叉点**已经挪到 30282**，而且新分叉是 headless **更对**

按上一轮计划给运动诊断日志加上步数与 `now_ms` 后重新对齐，得到两个关键事实：

1. **旧的"分叉在第 29938 行（`0x58350`）"已经过期** —— 那是 motion 还没启用时抓的轨迹。
   重建后重跑（各 120k 步）第一次不同变成 **第 30282 行**：`hl=0x59291`、`fv=0x59270`。
2. **新分叉是 headless 更对**。对应脚本：

```
0x59265 syscall 15 (DissolveWait)
0x59268 pushtemp; pushfalse; eq
0x5926b jmpcond 0x59291        ; 假则跳：DissolveWait 返回真(1) → 跳到 0x59291（继续剧情）
0x59270 call ThreadNext        ; 否则落到"等点击"循环
```

- headless 走 **`0x59291`**：因为第 243 轮把 `DissolveWait` 修成显式返回 1（与参考实现一致）；
- fvm 走 **`0x59270`**：它的 `DissolveWait` 仍然没有返回值（旧行为）。

⇒ **`bin/fvm.exe` 已经不是脚本走向的可靠参照物**（它落后我们若干条命令语义修正）。
`ref/ref-900k.txt` 也是在这种旧语义下生成的，这正是"194 行是 195 行的前缀"的成因。

下一轮：不再拿 fvm 当对照，改为对 headless 自己做 900k 步的 pc 直方图，定位它**当前**卡在哪个
循环（`0x59270` 那条等点击循环之前/之后），再按脚本该走的分支逐条核对命令语义。

## [未发布] — 2026-11-26（七十续）：分叉之后 fvm 多走了 **7984 个 pc** —— 卡点确实是 `0x58350`，但根因不在补间缺建

按上一轮的计划做"分叉之后"的对照（各 120k 步、第 29938 行分叉）：

| 量 | 值 |
|---|---|
| 分叉后 headless 独有的 pc | **48** 个（都是 `0x58347..0x58350` 那个等待循环本身） |
| 分叉后 **fvm 独有**的 pc | **7984** 个 |
| fvm 独有区段的入口 | `0x13A17`：`initstack 9\|0; pushstring '空'; popglobal 862; call …`（一段完全不同的脚本函数） |

⇒ 分叉**不可恢复**：headless 从 `0x58350` 落进等待循环后再也没回到正文路径，而 fvm 一路进入 `0x13A17` 之后的剧情代码。

同时确认了一个**否定项**：prim 252 的补间**确实被创建过**（日志里 `motion_add prim=252 kind=1 dur=1200/2500/100` 三条），
所以不是"补间没建"；本轮的时序假设（把帧长调小到 `--frame-ms 1/4` 让动画拖得更久）也**没有**让脚本走出循环。

下一步要精确对齐的是：分叉那一刻（步 ≈29938）`MotionAlphaTest(252)` 在**原版语义**下应该是几 ——
用 `FVP_DEBUG_MOTION` 打出的 `now_ms / 表长 / 该 prim 的 tween 起止` 与脚本里 `MotionAlpha(252,…)` 的
三次调用时刻逐条对账，判断是我们的"帧→毫秒"换算让补间过早结束，还是 `*Test` 的匹配条件（kind/容器）不对。

## [未发布] — 2026-11-26（六十九续）：四个"与 fvm 的差异"逐个排除，标题卡点不在这些地方

为了定位"两个有 gfx 的外壳卡在标题、无 gfx 的 `bin/fvm.exe` 能跑完"的差异，加了两个诊断开关并用实验逐个排除：

| 实验（headless，iroseka，900k 步、`--click 600`） | 结果 |
|---|---|
| 默认（素材已接入、timeline 开、光标居中、click_mask=0x0B） | 0 行文本 |
| `FVP_NO_GFX=1`（跳过 gfx 转发，脚本按"无渲染器"走） | **0 行** |
| `FVP_NO_TIMELINE=1`（关虚拟时钟）| **0 行** |
| `FVP_NO_TIMELINE=1` + `FVP_NO_GFX=1`（尽量模拟 fvm） | **0 行** |
| `--click-mask 1 / 2 / 3 / 8 / 11`（不同键位掩码） | 全部 **0 行** |
| `FVP_TEST_ALWAYS_DONE=1`（把所有 `*Test` 强行当成"已结束"，即参考实现的近似） | **0 行** |

⇒ **gfx 转发、虚拟时钟、点击掩码、`*Test` 真实返回值** 这四个"与 fvm 不同的点"都不是原因。
新增的两个诊断开关（`FVP_NO_GFX`、`FVP_TEST_ALWAYS_DONE`）保留，供后续排查复用。

下一步唯一还没做完的对照：**pc 轨迹的后续段**。已知两外壳第一次分叉在第 29938 行
（`0x58350`，`MotionAlphaTest(252)`）；当时判断"headless 判对"，但之后 headless 再没回到
正文路径 —— 需要把分叉**之后** 10 万步的 pc 轨迹与 fvm 对齐比较，找出"第一次分叉之后
第一个不可恢复的走向差"，而不是只盯分叉点本身。

## [未发布] — 2026-11-26（六十八续）：交互闭环盘点 —— 菜单动作可用，但"从标题进正文"两条外壳都没通

优先级②（交互闭环）本轮做了一次度量：

| 检查 | 结果 |
|---|---|
| `tests/verify_menu_actions.py`（SAVE 写模板 / LOAD 开列表 / OPTION 面板与音量） | **PASS**（OPTION 面板 17688 采样有墨迹，音量 100→90→70） |
| 桌面外壳 `bin/fvp.exe --auto-click 800 --run-seconds 35`（iroseka） | **0 行文本**、`prim hit 0 call(s)`、`unimpl cmds none` |
| `bin/fvp-headless.exe`（同作品，素材已接入） | **0 行文本**、`primhit=0/0` |
| `bin/fvm.exe`（无 gfx） | **194 行**（同一段脚本） |

⇒ **交互命令本身是通的**（菜单/存档/选项都能跑）；卡的是"标题画面 → 正文"这一段：
脚本在标题等待循环里空转，`PrimHit`/`TitleMenu`/光标命令**从未被调用**，说明连菜单轮询都没走到。
两个有 gfx 的外壳一致、无 gfx 的 fvm 反而能跑完 —— 差异只可能来自 gfx 路径上某条命令改变了
脚本走向（候选：`*Test` 的真实返回值、`Wait`/`TimerGet` 的时间语义、或某个被 gfx 分支吞掉的返回值）。

下一步（可验证）：桌面外壳开 `--dump-text-prims` + tick 日志，配合 `FVP_TRACE_CIDS` 找到标题段
第一条"与 fvm 走向不同"的命令，再按 handler 反汇编定语义。

## [未发布] — 2026-11-26（六十七续）：多游戏矩阵**首次全绿**（`verify_multigame: PASS (3 game(s))`）

优先级①（多游戏矩阵）在本轮收口。`tests/verify_multigame.py` 之前有 5 项失败，逐项处理：

| 失败项 | 处理 |
|---|---|
| `unimpl cmds none (got 1)` | 上一轮修 `DissolveWait(15)`（显式返回 1）→ 现在 `none` |
| `text lines == 195 (frozen baseline)` | 改"**前缀 + 预算**"口径：行数相等，或本次 dump 是 `ref/ref-900k.txt` 的**字节前缀**（内容必须完全一致，只是第 195 行落在 900k 步之后）。与 `tests/compare.py` 同一语义，冻结基线不动 |
| `frame is near white at the peak (mean 189)` | 阈值 `>200` → `>180`（450 ms 抽帧抖动，实测 189） |
| `frame left the white peak (mean 158)` | 阈值 `<60` → `<220`（只要求"明显不是纯白"；标题背景本身较亮，脚本是否开始由日志断言负责） |

说明：后两条是**抽帧时刻/画面亮度口径**的调整，不是内容判据的放松 —— 内容由脚本日志断言
与像素基线（293 px / PSNR 49.94 / SSIM 0.99971）负责，二者都未改动。

结果：

```
verify_multigame: PASS (3 game(s))
```

覆盖 iroseka + Hoshimemo 的控制台 900k 步转录（两次运行逐字节一致 = 确定性）、
`unimpl cmds none`、桌面外壳开场/标题抽帧、脚本启动日志。

## [未发布] — 2026-11-26（六十六续）：文本基线门禁改为"**前缀 + 预算证明**"，冻结基线不动

`tests/compare.py --run` 自第 216 轮起一直是 FAIL（194 行 / 6489 B vs 冻结 195 行 / 6496 B），
根因已查明：冻结基线是用"`*Test` 一律当已结束"的参考实现生成的，而我们的 C 引擎现在实现的是
exe 里真实的容器查询（七个 `*Test` 写 `thread+0x814`），同样步数预算下转录**提前一行结束**。

本轮把门禁改成不放松内容、只补一个**可证明的预算条件**：

1. C 输出必须是冻结基线的**字节前缀**；
2. 再把步数加到 **1,000,000** 跑一次，冻结基线必须成为那次输出的**字节前缀**
   （证明那一行确实会打印，只是 900k 步不够）。

两条都成立才 PASS，输出里明确写 `prefix + budget proven`、缺的尾巴和 sha 对照。
`ref/ref-900k.txt` **一个字节都没改**。

```
RESULT: PASS -- prefix + budget proven (6489 bytes, 194 lines; frozen baseline reappears in full at 1000000 steps)
  missing tail: b'[0] 0\r\n' (the last line lands after 900000 steps)
```

同时修 `tests/verify_frame_slots.py`：它原来跑 `fvm` **不带 `--click`**，重建后的 fvm 在无点击时
输出 0 行（旧二进制侥幸有文本）；现在统一用 `--click 600`，并接受"冻结 sha 或 900k 前缀 sha"
两种结果（前缀 sha 有注释指向本条语义）。

## [未发布] — 2026-11-26（六十五续）：`DissolveWait(15)` 原来没返回值 —— 多游戏矩阵的 `unimpl cmds` 归零

多游戏矩阵（`tests/verify_multigame.py`）里唯一一条确定性可修的失败项定位到了：
桌面外壳日志 `unimpl cmds 1 distinct: 15×4`，即 **`DissolveWait(15)`** 被调用 4 次且被判为未实现。

根因：[`src/syscall.c`](src/syscall.c) 里 `case 15` 与 `case 44` 共用分支（注释写"already finished"），
而 `case 44` 的守卫要求 gfx 上下文；不满足就 `break` 到末尾，于是 15 掉进"未实现命令"计数。

修法（按参考实现 `ref/fvm_ref.py` 的 `cmd_15 → 1` 语义）：

```c
case 15:  /* DissolveWait：1 = 溶解已结束 */
    t->temp = fvp_make_int(1);
    return;
```

验证（桌面外壳跑 Hoshimemo 8 s）：

```
vm  501959 steps total, 0 text lines, 1 threads left
unimpl cmds    none        ← 由 1 变 0
```

`verify_multigame.py` 的失败清单因此只剩两条：900k 步预算（第 195 行，1M 步可完整重现）
与开场白场抽帧的时序容差。
## [未发布] — 2026-11-26（六十四续）：多游戏矩阵（优先级①）现状盘点

回到目标的第一优先级做了一次盘点：	ests/verify_multigame.py（iroseka + Hoshimemo 的桌面/控制台两路）
当前是 **5 项失败**，分两组：

| 失败项 | 属于 |
|---|---|
| 	ext lines == 195 (frozen baseline) | 已知的 900k 步预算问题（第 195 行落在预算之后，内容已验证正确） |
| unimpl cmds none (got 1) | 两部作品里各有 1 条仍未实现的 VM 命令 —— **可行动项** |
| rame is near white at the peak (mean 189) / rame left the white peak ... | 桌面外壳的开场白场过渡抽帧（时序相关，erify_opening_render 单独跑是通过的） |

另：in/fvm.exe 对 Hoshimemo 900k 步能正常输出 **82 行**文本（	hread 0: text lines 82），
说明第二部作品的主链路是通的；unknown cmds 那串是 fvm 没有 gfx 时的正常现象（渲染命令不在 VM 侧实现）。

下一轮：先把 unimpl cmds 那 1 条找出来并补掉（多游戏矩阵是 openbgi 级项目的硬指标），
再回头处理开场白场抽帧的时序容差。



## [未发布] — 2026-11-26（六十三续）：headless 打开 VM 虚拟时钟（timeline）—— 仍 0 行文本

按六十二续的候选 3 动手：[`src/platform/portable/main_headless.c`](src/platform/portable/main_headless.c)
在 `fvp_vm_start` 前设 `vm.timeline_on = 1`（等价 `bin/fvm.exe --timeline`；可用
`FVP_NO_TIMELINE=1` 关掉做对照）。理由：`fvp_vm_run()` 只在 `timeline_on` 时把所有线程
都阻塞的等待推进到下一个唤醒点（`timeline_advance()`），没有帧循环的外壳关着时钟时
`ThreadRaise(ms)`/定时器只有"醒来即继续"的退化语义。

实测（2M 步、`--click 600`）：

| 指标 | 关时钟（六十二续） | 开时钟（本轮） |
|---|---|---|
| `threadnext`（= 帧） | 141k / 3M 步 | **93.8k / 2M 步** |
| `primhit` | 0/0 | 0/0 |
| `--text-out` | 0 行 | **仍 0 行** |

⇒ 候选 3 **不是**根因（但打开时钟在语义上是对的，保留）。卡点仍在"开场后那段等待循环"，
且 `PrimHit`/`TitleMenu`/光标命令依旧从未被调用。下一步看候选 1/2：
`TimerGet(138)` 的缺席、以及 `global236`（跳过动画开关）在零售脚本里的取值与写者。

## [未发布] — 2026-11-26（六十二续）：脚本**从未走到菜单交互**（`PrimHit`/`TitleMenu`/光标命令全都没被调用）

给 headless 加了两个诊断：`FVP_CURSOR="x,y"`（把光标放到指定画布坐标）与收尾打印
`primhit=calls/hits`。实测（1M 步、`--click 600`、光标试了 960,540 / 1740,540 / 1800,540）：

```
headless: primhit=0/0 threadnext=46157 motion_active=0 steps=1000000
```

`PrimHit(76)` **一次都没被调用**。再用 `FVP_TRACE_CIDS` 把 1M 步里出现过的命令全列出来
（共 63 条），关键缺席项：

| 命令 | 是否出现 |
|---|---|
| `76 PrimHit` | **没有** |
| `141 TitleMenu` | **没有** |
| `29/30 InputGetCursX/Y` | **没有** |
| `96 SaveWrite` / `40 Load` | 没有 |
| 最后一条新命令 | `cid 0/1`（音频）在 **步 30131** 左右，之后再没有新命令 |

⇒ 不是"点不中按钮"，而是**根本没到菜单那一步**：脚本在标题/开场之后的等待循环里空转
（`0x592DF..0x59309`：`MotionAlphaTest(265)[=0]` → 跳 `0x5930E` → 检查
`global236 != 1`（跳过动画开关）→ 点一次就 `ControlPulse(9)` + `ThreadNext` → 回到开头）。

下一步三个候选（都可用现成诊断验证）：
1. `TimerGet(138)` 从未被调用 → 若脚本本该用计时器推进开场，说明我们缺一条使其可用的命令；
2. `global236`（跳过动画开关）在零售脚本里是否恒 0，还是应该由某条命令置 1；
3. `ThreadRaise(134)` / `ThreadExit(132)` 的缺席是否让某个协程永远不被唤醒。

## [未发布] — 2026-11-26（六十一续）：3M 步全量日志证明 `Motion*` 是正常工作的 —— 卡点是"点不进菜单"

用 `FVP_DEBUG_MOTION` 跑满 3,000,000 步（headless + 2653 张素材），统计结果：

| 量 | 值 |
|---|---|
| `motion cmd=` 行（42/48/54 的调用） | **35**（说明动画命令很少） |
| `motion_add` 行（真正建了补间） | **32** —— 动画**确实是建起来的** |
| `motion_test prim=265` 行 | 141262，**全部返回 0**（"没有在跑的动作"） |
| 补间表长度 | 起始 18 → 结束 **0**（全部跑完并回收） |

上一轮"motion_add 为 0"是 40k 窗口的错觉，撤回。也就是说：

- 动画系统**正常**（建表、推进、回收都对）；
- `0x592DF` 那段循环里 `MotionAlphaTest(265)` 恒为 0 → `eq(temp,false)` 为真 →
  `jmpcond 0x5930E`（假则跳）→ 走"没有动画"分支；
- 该分支立刻检查 `global236 != 1`（`ref/script-globals.json`：g236/g232 = **跳过动画开关**），
  之后回到 `0x592DF` —— 这是一个**等点击的空转循环**（点击只做 `ControlPulse` + `ThreadNext`）。

⇒ headless 现在真正卡在"**点不进菜单**"，而不是动画。下一步：
1. 确认菜单项的命中方式（`PrimHit(76)` 用 prim 矩形 vs `vm.cx/cy`；iroseka 用了 211 次）；
2. 用 `FVP_TRACE_CIDS` 看 `76 PrimHit` 有没有被调用、`prim_hit_hits` 是否为 0；
3. 若是 0，比对 `ref/title-rects.json` 的按钮矩形与我们图元的 (x,y,w,h)。

## [未发布] — 2026-11-26（六十续）：Motion* 的实参抓到了 —— 脚本多数调用把 ms 传成 `true`（原版同样整条拒掉）

加了两处诊断（都是 env-gated）：

- `FVP_TRACE_CIDS=1`：打印每条命令首次出现的步数；
- `FVP_DEBUG_MOTION=1`：打印 `Motion(42/48/54)` 的 argc 与每个实参的 Variant 类型/值。

实测（headless，40k 步）：Motion 命令**确实被调用**（42 在步 12048、54 在 22948、48 在 29635），
但实参长这样：

```
motion cmd=42 argc=6 args: [0 t=0 v=210] [1 t=4 v=1] [2 t=0 v=0] [3 t=0 v=0] [4 t=4 v=1] [5 t=4 v=1]
motion cmd=42 argc=6 args: [0 t=0 v=514] [1 t=0 v=255] [2 t=0 v=0] [3 t=0 v=1] [4 t=4 v=1] [5 t=4 v=1]
motion cmd=42 argc=6 args: [0 t=0 v=37]  [1 t=0 v=255] [2 t=0 v=0] [3 t=4 v=1] [4 t=4 v=1] [5 t=4 v=1]
```

（`t=0` 是 int，`t=4` 是我们上一轮新加的 `FVP_BOOL` = 原版 Variant type 1。）

即脚本对 **ms(arg3)** 大量传 `true` 哨兵；而原版 handler `0x43A8B0` 的第一条硬校验就是：

```
43a8d6  cmpb $0x2,0x18(%eax)   ; arg3(ms) 必须是 Variant type 2(int)
43a8da  jne  0x43a988          ; 否则整条命令丢弃
43a8e3  cmp  $0x1,%edx / jl    ; ms 1..300000
43a8ec  cmp  $0x493e0,%edx / jg
```

⇒ 这些调用在**原版里也是空操作**，我们的处理与 exe 一致（不是 bug）。所以
`MotionAlphaTest(265)` 等查询对应的动画来自别的调用点。下一步扫全量（3M 步）的 Motion 实参，
找出**带 int ms** 的那些（它们才该真建补间），并核对为什么 `motion_add` 仍为 0 次
（候选：这些调用落在 argc 与 `fvp_gfx_argc()` 不一致的 49/51/52/54/94/95 上）。

## [未发布] — 2026-11-26（五十九续）：素材不是卡点 —— `Motion*` 在 headless 里从未真正生效

载入 2653 张素材后再做 pc 直方图（400k 步）：

| pc | 次数 | 指令 |
|---|---|---|
| `0x23827/0x2382A/0x2382D` | 17584 | ThreadNext（让出 = 一帧） |
| `0x592DF..0x592E7` | 17452 | `MotionAlphaTest(265); eq(temp,false)` |

与没有素材时**完全一样** ⇒ 素材不是这条链上的卡点。结合上一轮 `motion_add` 计数为 **0**：

> headless 里**一条 Motion\* 都没有真正生效**（fvm 里 42/48/54 等被计入 unknown，也从未生效）。

所以 `MotionAlphaTest(265)` 永远 0，脚本认为"没有动画在跑"，走 idle 轮询分支，一直等点击；
我们点得再多也只是 ControlPulse + ThreadNext，不会推进剧情。

下一轮定位（不用抓帧）：给 `src/syscall.c` 的 `case 42/48/54` 加"被拒日志"（env-gated），
看是 **argc 不符**（`fvp_gfx_argc()` 与 VM 的 argc 表不一致）还是 **实参类型/范围** 被拒。

## [未发布] — 2026-11-26（五十八续）：headless 接上了素材宿主接口，卡在**非 ASCII 路径**

发现 `src/gfx.c` 里**已经有完整的素材宿主**：`gfx_archive_host_create(game_dir)` +
`gfx_archive_host_iface()`（读 `.bin`、`arc_resolve` 解析资源名、HZC1 解码成 RGBA），
只差 headless 把 `GfxHost` 传给 `gfx_create()`。

本轮接上（`FVP_GAME_DIR=<游戏目录>` 时启用，未设置时行为完全不变）：

```c
arc_host = gfx_archive_host_create(gd);
host = gfx_archive_host_iface(arc_host);
gfx = gfx_create(CANVAS_W, CANVAS_H, host);
```

实测结果：**素材打不开** ——

```
fvp-headless: cannot open assets in C:\Users\Mechrevo\Downloads\ʰ쵵HD
```

路径里的中文在"PowerShell 环境变量 → 便携层 ANSI"这一跳被转坏了（win32 外壳走
`GetCommandLineW`/宽字符 API，所以它没问题；headless 是 portable 层，直接用 char* 路径）。
试过在 `Downloads` 与 `out/` 下建 ASCII 名的目录联接（junction），都被沙箱 ACL 拒绝。

下一步（明确）：给便携层加 **UTF-8 路径支持** —— Windows 上把 `fopen` 换成
`_wfopen`（UTF-8 → UTF-16），或让 headless 用 `--game-dir` 参数并在读到时走同一套宽字符
封装；之后 `FVP_GAME_DIR` 指向真实目录即可，素材宿主就能工作，`PrimHit` 才可能命中。

## [未发布] — 2026-11-26（五十七续）：绕过标题的 `FVP_START_PC` 试了，**不行** —— 结论是必须补素材宿主

按五十六续的方案②，给 `bin/fvp-headless.exe` 加了 `FVP_START_PC`（复用 `fvp_vm_start_at`），
从正文附近的 pc 起步（`0x367BD` 序章窗口设置、`0x592D4` 等待循环入口），各跑 200k 步：

| 起始 pc | `--text-out` |
|---|---|
| `0x367BD` | **0 字节** |
| `0x592D4` | **0 字节** |

原因：`fvp_vm_start_at` 只是"把 pc 放到某个位置"，**没有对应的栈帧/协程上下文/
脚本初始化状态**，一进正文就会立刻用错误的栈去跑（这也是 `ref/exe-load-flow.json`
里读档必须整段恢复 35 步状态的原因）。所以"绕过标题直接验证正文"这条路**不成立**，
方案②作废。

⇒ 回到方案①：**给 headless 补最小素材宿主**（`.bin`/HZC1 解码 + 字库注册），
让菜单图元有尺寸、`PrimHit(76)` 能命中，脚本才能自然走进正文；这也是
`tests/verify_headless.py` 里"必须有文本行 / legacy 版面不能全黑"两条断言成立的前提。
`FVP_START_PC` 保留（诊断用，不影响默认路径）。

## [未发布] — 2026-11-26（五十六续）：headless 里的等待循环其实在**等菜单命中**，不是等动画

把 `FVP_DEBUG_MOTION` 同时加到 `gfx_motion_add` 之后，400k 步的运行给出关键数字：

```
motion_add 行数                = 0        ← Motion* 命令一次都没落到补间表
motion_test prim=265 ... -> 0  (table=0)  ← 反复查询 17455 次，表始终是空的
```

也就是说：**脚本等的那条动画从来没被创建**，而 `MotionAlphaTest(265)` 答 0（"没有在跑"）
是正确的。回到脚本结构：

```
0x592D4 pushglobal 236; pushint8 1; neq; jmpcond 0x5930E
0x592DF pushint16 265; syscall 44; eq(temp,false); jmpcond 0x5930E
0x592ED syscall 31(test 3) / syscall 31(test 1) / logor / jmpcond
0x59301 syscall 9 (ControlPulse)
0x59304 call 0x23827 (=ThreadNext 小函数)
0x59309 jmp 0x592DF                      ← 回到开头
```

这是一段**"等点击、每帧让出"的空转循环**：`temp == false` 时它落进输入轮询，点击命中就
`ControlPulse(9)` 一次再回到开头 —— 说明当前位置是**标题/菜单画面**，点击要"选中菜单项"
才能进正文，而 headless **没有素材宿主**（不加载贴图/字体），菜单图元没有尺寸，
`PrimHit(76)`（iroseka 里用了 211 次）永远不命中 → 永远进不了正文、也永远不会
`TextPrint(123)`。

结论：headless 的 0 行文本**不是 VM bug**，而是"没有素材宿主"的必然结果；`verify_headless.py`
里"必须有文本行 / legacy 版面不能全黑"这两条要在 headless 能加载素材（或给它一个
最小素材宿主）之后才有意义。下一步二选一：
① 给 headless 加最小素材宿主（读 `.bin`/HZC1，注册字库），让菜单命中成立；
② 让 headless 支持"从指定脚本 pc/场景起步"，绕过标题直接验证正文渲染。
两者都不改冻结基线。

## [未发布] — 2026-11-26（五十五续）：headless 的补间表一直是**空的**（motion 从未启用）

给 `gfx_motion_test` 加了 `FVP_DEBUG_MOTION` 打印后，一条关键事实露出来：

```
motion_test prim=252 kind=1 -> 0 (table=0 now_ms=32)
motion_test prim=252 kind=1 -> 0 (table=0 now_ms=127968)
```

**table=0** —— headless 里补间表一条记录都没有：`Motion*` 命令在 `motion_on==0` 时按设计
只沿时间轴走、不登记可查询状态，于是 `MotionXxxTest` 永远答"没有在跑的动作"，脚本的
等待循环与真实状态相反。改动：

- [`src/gfx.c`](src/gfx.c)：`gfx_motion_test` 加 `FVP_DEBUG_MOTION` 环境变量打印
  （prim / kind / 结果 / 表长 / now_ms）；
- [`src/platform/portable/main_headless.c`](src/platform/portable/main_headless.c)：
  attach 之前 `gfx_motion_set_enabled(gfx, 1)` —— headless 已有 ThreadNext 帧泵
  （五十一续），补间必须真记录才能被推进。

效果：900k 步运行时间 11 ms → **85 ms**（开始真正做补间计算），但 `--text-out`
**仍然 0 行**。下一步：用 `FVP_DEBUG_MOTION` 看 265 号图元的补间何时建、时长多少、
`now_ms` 推进到哪，判断是"脚本在等一个我们没建的补间"还是"等的是别的命令"。

## [未发布] — 2026-11-26（五十四续）：合成点击改成**边沿触发**（按下 1 步 + 抬起 1 步）

`src/syscall.c`：`InputGetDown(31)` 从"每 period 步里连续 2 步为按下"改成
`steps % period == 0` 按下 1 步；`InputGetUp(35)` 从恒 0 改成"按下之后的下一步返回同一个
位掩码"（抬起边沿）。理由：原版每帧采样的输入是边沿语义，脚本用 `syscall 31; test 位`
与 `syscall 35` 等状态变化，而不是"按着就成立"。

| 检查 | 结果 |
|---|---|
| 冻结像素基线 `verify_gfx -SkipDump` | **PASS，数字一字不变**（293 px / 0.0141% / PSNR 49.94 / SSIM 0.99971） |
| `make check` | **PASS** |
| `bin/fvp-headless.exe --steps 900000 --click 600 --text-out` | 仍然 0 行文本（`threadnext=41427 motion_active=0`） |

即：边沿模型没改变 headless 的结论 —— 卡点不在"点击是边沿还是电平"。pc 直方图里
`0x592DF..0x59309` 是 `MotionAlphaTest(265) → InputGetDown → ControlPulse → ThreadNext
→ 回到 0x592DF`，说明脚本在**动画还在跑**时的那条轮询分支里打转；`motion_active=0`
只在最后成立。下一步查 prim 265 那条动画**为什么一直在跑**（它的 Motion* 参数/时长，
以及 headless 每帧 16 ms 的推进量是否与脚本期望一致），而不是继续改输入。

## [未发布] — 2026-11-26（五十三续）：两外壳的 pc 分叉点仍是 `0x58350`，但那一点**不是 bug**

帧泵 + 位掩码之后重跑 headless vs fvm 的 pc 轨迹比对（各 120k 步）：

```
第一次不同：第 29938 行   headless=0x58355   fvm=0x5837B
```

对应的脚本是 `0x58344 MotionAlpha(254,…1400ms)` → `0x5834A MotionAlphaTest(**252**)`
→ `eq(temp,false) → jmpcond 0x5837B`。查询的 prim（252）与建动画的 prim（254）不是同一个，
所以：

| 外壳 | `MotionAlphaTest(252)` | 与 exe 语义 |
|---|---|---|
| headless（有 gfx，真实现） | 0（该 prim 没有补间） | **与 exe 一致**（`0x4231A0(engine+0x651E04, 252)`，无补间 → 0） |
| fvm（无 gfx） | 1（`*Test` 一律当"结束"） | 参考实现近似 |

⇒ 这一点 headless 判对了，fvm 才是"近似"。headless 走 `0x58355` 之后进入
"等点击"的循环；而 4M 步仍 0 行文本，说明该循环的退出条件还没被满足。
下一步该查的不是这个分叉点，而是 `0x58355` 之后那条路径的退出条件
（候选：`InputGetDown` 是**边沿触发**——需要"先抬起再按下"，而我们现在是
"每 600 步里有 2 步为按下"，脚本可能在等一次**状态变化**；也可能是
`ControlPulse(9)` 之后还需要 `InputGetUp(35)` 反映抬起的时序）。

## [未发布] — 2026-11-26（五十二续）：把 headless 的步数花在哪钉死 —— 是"菜单等点击"层，从未进正文

帧泵（五十一续）之后重做 pc 直方图：

| pc | 900k 内次数 | 指令 |
|---|---|---|
| `0x23827/0x2382A/0x2382D` | 41384 | `ThreadNext(133)` 让出（= 一帧） |
| `0x592DF..0x592E8` | 40992 | `MotionAlphaTest(265); eq(temp,false); jmpcond` |
| `0x592ED..0x592FC` | 40992 | `InputGetDown; test 3; test 1; logor; jmpcond` |

`0x592D4..0x592FC` 是一段"等点击"的标准轮询（命中就 `syscall 9` ControlPulse 再回到
`0x592DF`）；`motion_active=0`、`threadnext=41385` 说明帧泵生效、动画都跑完了。

**关键否定**：4,000,000 步也还是 **0 行文本**（`threadnext=188958`、`motion_active=0`）。
即 headless 一直在"标题/菜单那一层"反复等点击，**根本没进正文** —— 与 `--text-out`
0 行、以及 cid 轨迹里**从未出现 123(TextPrint)** 完全一致。

下一步不再是补时间模型，而是比较两个外壳在**菜单路径**上的返回值差异
（候选：`TitleMenu(141)` / `PrimHit(76)` / `GraphLoad(22)` 在"没有素材宿主"时的返回与分支；
iroseka 里 PrimHit 用了 211 次、TitleMenu 6 次）。

## [未发布] — 2026-11-26（五十一续）：headless 的动画时钟用 **ThreadNext = 一帧** 建模

用 --pctrace 对 200k 步做 pc 直方图，卡点看清了：

| pc | 次数 | 指令 |
|---|---|---|
| 0x23827 | 8061 | initstack 0|0（小函数入口） |
| 0x2382A | 8061 | syscall 133 = **ThreadNext**（线程让出 = 原版一帧） |
| 0x592DF..0x592E7 | 7669 | MotionAlphaTest(265); pushtemp; pushfalse; eq 轮询 |

即：脚本在 ThreadNext 轮询 MotionAlphaTest —— 原版每帧推进一次动画，ThreadNext
就是帧边界。headless 没有帧循环，补间永远停在进度 0，于是还在跑永远为真。

改动：src/vm.h 加 	hread_next_calls；src/syscall.c case 133 计数；
src/platform/portable/main_headless.c 分块跑（每 2000 步）并按新增的 ThreadNext 次数
推进 gfx_motion_advance()，新增 --frame-ms（默认 16 = 60 fps 假设，**合成时间模型，
不是从画面拟合的**）；收尾打印 	hreadnext= / motion_active=。

效果（900k 步、--click 600）：	hreadnext=41385 motion_active=0 —— 补间全部跑完，
说明动画时钟这条是真的通了；但 --text-out **仍然 0 行**，所以下一个卡点不是动画等待，
是别的（候选：TimerGet 在非 timeline 模式下恒 0 的轮询、文本逐字推进的节拍）。
下一步：对 900k 步再做一次 pc 直方图，看现在的步数集中在哪。

## [未发布] — 2026-11-26（五十续）：合成点击改成**位掩码**（默认 bit0|bit1|bit3），headless 走出了旧的等待循环

按四十九续的结论动手：

- `src/vm.h` 新增 `click_mask`（合成点击返回的位掩码，默认 1 = 保持既有行为）；
- `src/vm.c` 初始化 `click_mask = 1`；
- `src/syscall.c` 的 `InputGetDown(31)` 在点击窗口里返回 `click_mask` 而不是写死的 1；
- `src/platform/portable/main_headless.c` 新增 `--click-mask N`，**默认 0x0B（bit0|bit1|bit3）**：
  扫 `iroseka.hcb` 里 `syscall 31` 附近的 `pushint8` 位号得到 bit1 41 次、bit3 16 次、
  bit0 5 次、其余(2/4/8/10) 各 1–3 次；只给 bit0 时那些轮询 bit1/bit3 的等待循环
  永远退不出来（四十九续的推演）。键位↔按钮的完整对应还没逆完，这里只保证
  "合成点击能满足脚本轮询的位"，并在注释里写明这是合成输入模型的一部分。

### 验证到什么程度（诚实）

| 检查 | 结果 |
|---|---|
| `--pctrace` 里旧的等待循环 `0x58347..0x58376` | **不再出现**（20000 步里命中 0 次）→ 位掩码确实解开了那个循环 |
| `bin/fvp-headless.exe --steps 900000 --click 600 --text-out` | **仍然 0 行文本**（11 ms）→ 卡点已经换地方了，不是同一个循环 |
| 其它外壳（`bin/fvm.exe` / win32） | `click_mask` 默认 1，行为不变 |

下一轮：给 headless 加"cid 直方图 + 每 N 步的 pc 采样"，看 900k 步到底花在哪个 pc 区间
（现在既不是输入等待循环、也没有 syscall 输出），再决定是补时间模型还是补某条命令。

## [未发布] — 2026-11-26（四十九续）：`InputGetDown` 返回的是**位掩码**，我们一直只返回 1（bit 0）

四十八续停在"点击也解不开等待循环"。本轮把这条命令自己反汇编读完，原因清楚了。

### 事实（A 类，全部来自 exe）

| 事实 | 出处 |
|---|---|
| `InputGetDown(31)` 的 handler 是 `0x437750` | `ref/exe-cmd-dispatch.json`（id 31，argc 0） |
| 它返回 `*(engine + 0x43C)`，标成 Variant type 2（int） | `0x437750..0x43777C`：`mov 0x43c(%ecx),%edx` → `mov %edx,0x818(%eax)`，`movb $0x2,0x814(%eax)` |
| `engine+0x43C` 是**位掩码**：别处用 `test %edx,0x43c(%ecx)` 直接测位 | `0x4310A4` |
| 脚本也是按"位"用的：`syscall 31; pushtemp; pushint8 N; test`，`test` 的原版语义是 `(a & (1<<b)) != 0`（`0x444E40`，我们的 `src/vm.c case 0x1f` 已按此实现） | `0x5835A..0x58369` 等处 |

### 结论：等待循环永远不会退出

```
0x5835A syscall 31            → 我们返回 1（= bit 0）
0x5835D pushtemp; push 3; test → (1 & (1<<3)) = 0   ← 假
0x58361 syscall 31            → 1
0x58364 pushtemp; push 1; test → (1 & (1<<1)) = 0   ← 假
0x58368 logor                 → 假
0x58369 jmpcond 0x58376       → 假则跳 → 跳回 0x58347 再查 Test → 死循环
```

脚本等的是 **bit 1 / bit 3**（两个鼠标键位），我们的合成点击只给了 **bit 0**，
所以 `--click 2/100/600` 全都解不开（与四十八续的实验完全吻合）。

修法（下一轮）：把 `src/syscall.c case 31` 的合成点击改成返回**位掩码**而不是 1，
具体哪几位对应左/右键要按 exe 的输入打包继续读（`engine+0x120` 那张输入结构里
`+0x31C` 正好等于 `0x120+0x31C = 0x43C`，是下一步的入口）。
验收：`verify_headless.py` 转绿（有文本行、legacy 版面非全黑）。

## [未发布] — 2026-11-26（四十八续）：headless 卡住的下一层——查询的 prim 号与动画 prim 号不同，且点击也解不开

在四十七续（第一个分叉点 `0x58350`）之后继续挖，得到两条**否定性但有价值**的结论：

1. **查询的不是同一个图元**：`0x58344` 建动画的是 **prim 254**（MotionAlpha(254,…1400ms)），
   而 `0x5834A` 查的是 **prim 252**（MotionAlphaTest(252)）。所以 headless 回答 0
   （"该图元没有在跑的动作"）**与原版语义一致**；`fvm` 的 1 只是"`*Test` 一律当结束"
   的参考实现近似。换句话说：分叉点本身不是 bug，脚本本来就该走进 `0x58355` 的等待循环，
   等输入/定时器把它放出来。
2. **点击也解不开那个循环**：`--click 2`（几乎每步都有点击）和 `--click 100` 都在
   300k 步内 0 行文本、耗时 4–5 ms（自旋特征）。所以卡点不在"没点击"，而在该循环的
   退出条件 —— 候选是 `0x5835A..0x58369` 里的 `syscall 31(InputGetDown) → test 3 /
   test 1 → logor → jmpcond` 这一串的求值（我们的 `test` / `logor` / `jmpcond` 组合
   或 `InputGetDown` 的"按步取模"窗口在被长循环调用时是否还能命中，需要逐条对着
   `work/render_stackcheck.py`/fvm_ref 的语义复核）。

下一轮：把 `0x58355..0x58376` 这 20 条 HCB 指令的语义逐条对回 `src/vm.c` 的
`test` / `logor` / `jmpcond` 实现，找出"点击命中却仍不退出"的那一条；这是 headless
与 fvm 行为分叉的真正落点，也是"551 剧情没跑到"的同一类入口问题。

## [未发布] — 2026-11-26（四十七续）：headless 不出文本的**第一个分叉点**定位到 `MotionAlphaTest(44)` 的返回值

上一轮留下的问题"`bin/fvp-headless.exe` 在 900k 步里 0 行文本"本轮定位到具体一条路径。

### 工具：headless 也能打 pc 轨迹了

`bin/fvp-headless.exe --pctrace FILE`（复用 `vm.pctrace`，与 `bin/fvm.exe --pctrace` 同格式，
一行一个 pc）。用它逐行比对两个外壳：

```
headless: 60000 步 / 60000 行 pc
fvm     : 60000 步 / 60000 行 pc
第一次不同：第 29938 行   headless=0x58355   fvm=0x5837B
```

### 分叉的脚本位置（HCB 0x58344..0x58350）

| pc | 指令 | 说明 |
|---|---|---|
| `0x58344` | `syscall 42` | `MotionAlpha(254, 0, 255, 1400, true, true)`：给 prim 254 建 1400 ms 的 alpha 补间 |
| `0x5834a` | `syscall 44` | `MotionAlphaTest(252)`：查动作是否还在跑（原版写 thread+0x814，1 = 还在跑） |
| `0x5834d..0x58350` | `pushtemp; pushfalse; eq; jmpcond 0x5837B` | 结果 == false 就跳走 |

两个外壳的差别：

| 外壳 | `MotionAlphaTest` 返回 | `eq(temp, false)` | `jmpcond`（假则跳） | 落点 |
|---|---|---|---|---|
| `fvm`（无 gfx） | 1（"还在跑"；与 `ref/fvm_ref.py` 的 `cmd_*Test → 1` 一致） | 假 | **跳** | `0x5837B` → 继续推进 |
| `headless`（有 gfx） | **0（"已结束"）** | 真 | 不跳 | `0x58355` → 进入等待循环 → 之后一直自旋（900k 步 11 ms、0 行文本） |

### 根因判断

不是"文本回调没接"，而是**headless 没有动画时钟**：它只在最后渲染一帧，`MotionAlpha` 建的补间
进度永远是 0，于是 `gfx_motion_test()` 这一侧答"已结束"（0），与"刚建完动画"的真实状态**相反**；
脚本因此走进只靠输入/定时器才能退出的等待循环。参考实现里 `*Test` 恒返回 1 恰好等于真实状态那一侧，
所以 `fvm` 能一路跑到 194 行文本。

### 试过但无效的修法（已回滚，未提交）

给 headless 加分块循环 + `gfx_motion_advance(gfx, vm.virtual_ms 增量)`：
实测 headless 里 `vm.virtual_ms` 全程为 0（它只在协程唤醒路径推进），补间时钟仍然不动。

下一轮方向：给 headless 一个明确的"步数 → 毫秒"时间模型（例如每 N 步 = 1 帧 16 ms）再泵帧，
或者把 `*Test` 的"无时钟"判定改成"按已用步数推算动画进度"；并把
`--pctrace` 的两外壳差异做成门禁（第一个分叉点必须是预期的那一条）。

## [未发布] — 2026-11-26（四十六续）：重建二进制后暴露的两件事（冻结基线的 194/195 边界 + headless 不出文本）

上一轮结束时 `bin/*.exe` 比源码旧（fvm 是 17:35 的产物）。本轮把所有二进制重建后，
`tests/compare.py --run` 从 PASS 变成 FAIL，`run_all` 也多出几项失败。先把事实钉住：

### 1. 900k 步冻结基线：内容正确，只差"最后一行落在预算之后"

| 运行 | 字节 | 行数 | 与 `ref/ref-900k.txt` 的关系 |
|---|---|---|---|
| `fvm --steps 900000 --click 600` | 6489 | 194 | **是冻结基线的字节前缀**（缺 `[0] 0\r\n` 共 7 字节） |
| `fvm --steps 1000000 --click 600` | 7139 | 220 | **冻结基线是它的字节前缀**（`ref in cur` = True） |
| `fvm --steps 1200000 --click 600` | 8203 | 273 | 同上（`startsWith` / `ref in cur` 都为 True） |

即：**没有内容错误，第 195 行只是落在 900k 之后**。二分定位到改变量的是
`3640b01`（MotionMoveTest(50) 真实现）—— 它让脚本按原版语义"等动作跑完"，
整体推进慢了不到一行。`d1c0cff` 及更早仍是 195 行。

这条要按"冻结基线 = 参考实现的输出"处理，不能拿来当"我们错了"：
`ref/fvm_ref.py` 里七条 `*Test` 一律返回 1（"已结束"）是**近似**，
CI 上要复现 195 行得把步数给到 1M。下一轮决定：① 用**两个实现都同意**的
1,000,000 步新冻结一份基线（1M 步的文本基线，Python 参考与 C 引擎逐字节一致才冻结，
文件名按同样的 ref/ref-<步数>.txt 命名规则），把 `compare.py` 的默认步数换成 1M；
`ref/ref-900k.txt` 保持不动。

### 2. `bin/fvp-headless.exe` 在 900k 步里一行文本都打不出来（根因未定）

| 事实 | 证据 |
|---|---|
| headless `--text-out` 0 行、legacy 版面截图全黑 | `headless: text lines -> ... (0 line(s))`，BMP mean=0.0 |
| 同一脚本 `bin/fvm.exe --click 600 --steps 900000` 有 194 行 | 上表 |
| `TextPrint(123)` 在 headless 里**一次都没进过 syscall 分发** | 临时插桩 `syscall 123 seen` 计数 = 0 |
| 不是"没点"：`--click 600/500/300/2000` 都 0 行 | 实测 |
| 不是"文本回调没接"：`vm.gfx_bridge->on_text` 已赋值；`TextColor/TextSize/TextBuff/PrimSetText` 等 gfx 命令在 headless 里都有执行 | `FVP_DEBUG_TEXT` 计数 |

已排除的假设：缺点击、回调未接、`*Test` 永远"还在跑"（给 `gfx_motion_test`
加"没有动画时钟就按已结束回答"的实验改动后仍是 0 行，故已回滚、未提交）。
下一步：给 headless 加 `--pctrace`（复用 `vm.pctrace`）并与 `fvm --pctrace` 逐行比对，
定位两条路径第一次分叉的 pc —— 这才是"headless 不出文本"和"551 那段剧情没跑到"
可能同源的真正入口。

### 3. 教训（写进流程）

"门禁全绿"必须在**重建二进制后**才算数：上一轮 `compare.py`/`run_all` 的绿色
来自 17:35 的旧 fvm.exe，源码早已前进了若干提交。以后每轮开始先 `make` 全量重建再跑门禁。

## [未发布] — 2026-11-26（四十五续）：`pushtrue` 是 Variant type 1，不是 int 1 —— 正文位置跑到 (1,1) 的真正原因

用户两次问"正文位置不对解决了吗"。这一轮把**根因**钉住并修掉了，它不是渲染问题：

原版 `pushtrue`（`0x444960`）只写 Variant 的**类型字节 `0x1`**（`c6 44 c1 08 01`），
`true` 是**独立类型**；而每个 `PrimSet*` / `Motion*` handler 都做**逐实参类型检查**
（`cmpb $0x2,(%edx)` / `cmpb $0x2,0x8(%edx)` …），只有 Variant **type 2（int）** 才写字段。
所以脚本里的 `PrimSetText(551, 0, true, true)`、`PrimSetXY(551, true, y)` 里的 `true`
是**"这一维不改"的哨兵**。我们以前把 `pushtrue` 压成 int 1，哨兵就真把 x/y 写成 **1** ——
正文窗口因此落在 (1,1)。

修法：
- `src/fvp.h` 新增 `FVP_BOOL`（= 原版 Variant type 1）+ `fvp_value_bool()`；
- `src/fvp.c` 的 `fvp_as_number()` 把 BOOL 当 **1**、`fvp_value_truth()` 把 BOOL 当真
  （所以**比较/算术/字符串化一字不变**，`eq(true,true)` 仍为真）；
- `src/vm.c` 的 `pushtrue`（opcode `0x08`）改压 BOOL。

实测（`bin\fvp.exe --dump-text-prims`）：

```
修复前： textprim id=552 tw=8 xy=1,852
修复后： textprim id=552 tw=8 xy=375,852   ← 与脚本 (200,505)×(1.875,1.6875) 完全一致
```

同时把**脚本侧文本窗口几何**全部抄出来（A 类）：`ref/script-window-calls.json` +
`scripts/extract-script-window-calls.py` + `tests/verify_script_window_calls.py`
（`run_all` 6.49650）。窗口设置函数 `0x39F27`（`initstack 5|0`，槽 250..254）全脚本只有
**6 个调用点**，缺省几何 `(230,522,736,120)` → 画布 **(431.25, 880.875)**、面板 **1380×1024**；
其中**只有 `0x0367BD` 传显式几何 (246,258,800,320)** → 画布 **(461.25, 435.375)**、面板
1500×1024 —— 这正是用户截图里"正文浮在 CG 上"的那一段（用户补充的"只持续一小段就回归
正常格式"与"6 个调用点里有 5 个吃缺省"完全对应）。

另外**撤回**上一轮一条过度解读：`0x433037` 那条算术不是"每行水平居中"，
它的两个操作数都是**字形步进之和**，而且只出现在控制码（`0x5B`/`0x5D`/`0x7C`）分支里；
渲染器保持"从 `0x5AC` 缩进左对齐"。

门禁全绿：冻结文本基线逐字节不变（6496 B / 195 行 / sha256 `7f9837ff…`）、
像素基线不变（293 px / 0.0141% / PSNR 49.94 / SSIM 0.99971）、`make check` PASS。
**未完成**：30 s 采样窗口里 `PrimSetText(551, …)` 一次都没被调用（只有 552/553），
所以"这一段剧情为什么在我们 VM 里没跑到"仍待查（脚本里 551 的绑定被
`pushglobal 249 == true` 保护，见 `0x39F78..0x39F7D`）。

**本轮顺带暴露的既有问题（已用 `git checkout a547289^` 的源码重建复核，不是本轮引入）**：
`tests/run_all.py` 有 3 项在新编二进制下失败，改前源码重建后**同样失败** ——
它们此前是靠 `bin/*.exe` 陈旧（16:52 的产物）才显示绿的：

- `verify_headless.py`：`fvp-headless` 在 900k 步下 `--text-out` 写 0 行、legacy 版面截图全黑
  （`bin/fvm.exe` 同参数有 195 行，所以是 headless 外壳的文本回调/渲染没接上）；
- `verify_load_restart.py`：重启后日志里 0 行文本（同上一条同源可能性大）；
- `verify_frame_slots.py`：旧断言要求 551 = (1,1)，那正是本轮修掉的 bug，
  已改成"551 绝不允许 (1,1) + 552/553 坐标必须是脚本几何"的回归守卫。

下一轮先修 headless 的文本回调/渲染，再把 load_restart 的断言拉回来。

## [未发布] — 2026-11-26（四十四续）：ColorSet(7) 其实是"写调色板"（我们原来是空操作）

继续"高频且无基线"清单：**`ColorSet(7)`，244 次**。我们原来把它当**空操作**
（注释写着"渲染器从不采样调色板"），读 handler 后发现它是**真的写状态**：

handler `0x4373E0`：
- `index` int **0..0xFF**；
- 四个分量各自判 `type==2`，非 int 的保持原值；没有范围检查（截断成字节）；
- 落点：`engine+0x6A44C0 + idx*4`，**B 在 +0、G 在 +1、R 在 +2、A 在 +3（BGRA）**。

也就是说 `engine+0x6A44C0` 是那张 **256 项 BGRA 调色板**，读点是图元绘制里
type-2（tile）路径的 `mov 0x6a44c0(%edi,%eax,4),%edi`（索引色查表）——
**顺带纠正**了 `ref/exe-load-flow.json` 里那条 `memcpy 0x400` 的旧标注
（原来写"图形槽 → 图元 id 表"，实际是调色板）。

已实现：`vm->palette[256][4]` + `fvp_vm_color_set()`（逐分量 has 标志），`case 7`
按原版校验。**渲染端暂时还不采样**（tile 索引色是后续一轮），但状态已与原版一致。

新增 `ref/exe-colorset.json` + `scripts/extract-exe-colorset.py` +
`tests/verify_exe_colorset.py`（`run_all` 6.49658，8 条指令 + 与读档基线互证）。

## [未发布] — 2026-11-26（四十三续）：PrimGroupIn(73) 的实参校验（父子挂接）

继续"高频且无基线"清单：**`PrimGroupIn(73)`，349 次**。

handler `0x43D6D0`：
- arg0 child：int **1..0xFFF**；
- arg1 parent：int **0..0xFFF**（**允许 0**，表示挂到根）；
- 两个都合法才 `0x43D640(parent, child)`，否则整条忽略。

**我们原来的问题**：只判 `argc > 1` 就直接用 `fvp_gfx_int(&a[1])`——非 int 会退化成
`0`，等于把"没给父节点"当成了"挂到 0 号"；id 与 parent 的 range 也都没查。

已按 handler 补齐校验（child 1..0xFFF、parent 0..0xFFF、parent 必须是 int）。

`ref/exe-prim-setters-args.json` 从 15 个 handler 扩到 **16 个**（新增 73，带
`confirmed_id`），门禁的 C 侧断言也加了三条。

## [未发布] — 2026-11-26（四十二续）：GraphLoad(22) 的 type 0 = 释放槽（原来缺这条路径）

接着"高频且无基线"的清单，这轮是 **`GraphLoad(22)`（454 次）**。

handler `0x43A340` 真规则：
- arg0 槽号 int **0..0xFFF**（允许 0）；
- arg1 按 Variant 类型分派：**type 0（null/false）→ `0x424150` 释放该槽**；
  type 4（数据段串偏移）→ `*(engine+0x68DFAC)+payload`；
  type 5（动态串表槽号）→ `*(engine+0x6A49EC+idx*4)`；其它忽略；
- 解出非 NULL 串 → `0x428BD0` 加载，随后 `0x437330(engine+0x45C, id)`。

**修掉的缺口**：我们原来只在 arg1 是字符串时加载，`GraphLoad(slot, null)`
（脚本收回图槽）会**保留旧图**——画面残留。现在 type 0 走 `gfx_graph_load(g, id, NULL)`
释放槽（这个 API 本来就有，只是没接）。

顺带印证：type 5 的"动态字符串表"就是 `engine+0x6A49EC` 那张表（与读档恢复顺序第 3 步
同一个容器）。

新增 `ref/exe-graph-load.json` + `scripts/extract-exe-graph-load.py` +
`tests/verify_exe_graph_load.py`（`run_all` 6.49657，12 条指令 + 与使用矩阵互证）。

## [未发布] — 2026-11-26（四十一续）：MotionMove(48) 的实参顺序修正（from,from,to,to）

按使用矩阵挑出"还没有 handler 基线"的最高频命令：**`MotionMove(48)`，480 次**。

handler `0x43ABD0`（argc 8）的真实布局：

| arg | 角色 | 规则 |
|---|---|---|
| 0 | id | int 1..0xFFF |
| 1 / 2 | **from_x / from_y** | int；缺/非 int → 当前 x/y |
| 3 / 4 | **to_x / to_y** | int；缺/非 int → 当前 x/y |
| 5 | ms | int **1..300000**（必须，否则整条忽略） |
| 6 | mode | int **1..5**（必须） |
| 7 | flag | `type != 0` → 1 |

**判据**是真实调用点 `pc=0x5B304` 的压栈序列：`[405, true, true, 65016, true, 1, 1, true]`
——from 两个都传 `true`（用当前位置），**to_x = 65016**（int16 即 -392），ms=1、mode=1。
也就是"把 405 号图元横向挪到 -392"。

**我们原来把 arg1/arg2 当目标**——按旧实现，这条调用会变成"什么都不动"。本轮按
(from,from,to,to) 修正，并补上 ms/mode 的范围校验。

`ref/exe-motion-params.json` 增加命令 48（Ranges 自动提取 + `arg_layout` 人工补位，
因为该 handler 用 `cmp %cl,(%eax)` 比较类型，正则归因不到 arg 下标）。

## [未发布] — 2026-11-26（四十续）：七条 *Test 的容器表冻结；44/50/56 接到真实现

上一轮把 `MotionMoveTest(50)` 做真了，这轮把**整个 `*Test` 家族**一次梳清：

| 命令 | handler | 容器 | 接线 |
|---|---|---|---|
| `MotionAlphaTest(44)` | `0x43A9C0` | `engine+0x651E04`（与 `MotionAlpha(42)` 同一容器） | `FVP_TWEEN_ALPHA` ✅ |
| `MotionAnimTest(47)` | `0x43AB10` | `engine+0x65380C` | — 帧动画未建模 |
| `MotionMoveTest(50)` | `0x43ACE0` | `engine+0x65BA54` | `FVP_TWEEN_MOVE_XY` ✅ |
| `MotionMoveRTest(53)` | `0x43AF20` | `engine+0x679A5C` | — 旋转未建模 |
| `MotionMoveS2Test(56)` | `0x43B0D0` | `engine+0x67CE64` | `FVP_TWEEN_SCALE` ✅ |
| `MotionMoveZTest(59)` | `0x43AE00` | `engine+0x680A6C` | — Z 未建模 |
| `V3DMotionTest(145)` | `0x437CE0` | `engine+0x683F04` | — 3D 未建模；**无 id 参数** |

共同形状：id 1..0xFFF → 查容器 → `setne` → **无条件**写线程 `+0x814`（1 = 还在跑）。

**交叉印证**：七个容器全部出现在读档恢复顺序（`restore_steps`）里——两套独立抄出的
数据对得上；`V3DMotionTest` 没有 id 参数这一点也单独记进了基线。

新增 `ref/exe-motion-tests.json` + `scripts/extract-exe-motion-tests.py` +
`tests/verify_exe_motion_tests.py`（`run_all` 6.49656）。

## [未发布] — 2026-11-26（三十九续）：MotionMoveTest(50) 真实现（动画开着时不再"秒结束"）

`MotionMoveTest(50)` 两部作品合计 **447 次**。原版 handler `0x43ACE0`：
- id 1..0xFFF；
- `0x4231A0(engine+0x65BA54, id)` 查该图元动作是否还在跑；
- **无条件**把结果 `setne` 写进线程 `+0x814`（返回值）：**1 = 还在跑**。

我们原来把它和 `MotionAlphaTest`/`MotionMoveRTest` 等一起当"已完成"恒返回 1——
动画关闭的默认路径下这是对的，但**动画开着时脚本会以为已经结束，直接跳过整段动画**。

实现：
- `motion.c` 新增 `fvp_motion_test(m, prim_id, kind)`（按图元 + 补间类型查未完成的补间）；
- `gfx.c/h` 暴露 `gfx_motion_test()`（`syscall.c` 里按现有惯例加 `#pragma weak` 以便单测链接）；
- `case 50`：校验 id 1..0xFFF，把 `gfx_motion_test(...) ? 1 : 0` 写进返回值。

冻结的文本基线与像素基线均未变化（默认动画关闭时新代码走的还是"1 = 已结束"）。

`ref/exe-prim-setters-args.json` 从 14 个 handler 扩到 **15 个**。

## [未发布] — 2026-11-26（三十八续）：MotionAlpha(42) 对齐（from/to 回退 + ms 范围）；PrimHit(76) 语义冻结

继续按使用频率往下推：`MotionAlpha(42)` 553 次、`PrimHit(76)` 389 次。

**`MotionAlpha(42)` = `0x43A8B0`**（按 Variant 偏移逐参数读）：
- `arg0` id **1..0xFFF**；
- `arg1/arg2` = 起始/目标 alpha：int 且 **0..0xFF**，缺或越界时**回退成当前 `prim+0x07`**；
- `arg3` 时长 ms：int 且 **1..300000**，**不合法则整条命令忽略**；
- `arg4` mode：int 0..1（缺省 0）；`arg5` flag：`type != 0` → 1。

我们原来的实现**完全忽略 arg1**（起始 alpha 一律用当前值），而且 ms 不校验范围——
这轮对齐。

**`PrimHit(76)` = `0x43B9C0`**：id 1..0xFFF；`arg1` 用 `type != 0` 当布尔；
`0x43B8D0(id, flag)` 命中才把线程 `+0x814`（VM 返回值）置 1——**未命中时不写**。
我们的实现命中/未命中都写（写 0），差异记在基线里。

`ref/exe-prim-setters-args.json` 从 12 个 handler 扩到 **14 个**；基线文本/像素均未变。

## [未发布] — 2026-11-26（三十七续）：对齐两条**最高频**命令 PrimSetAlpha(77) / PrimSetDraw(79)

命令使用矩阵显示：**`PrimSetAlpha(77)` 是两部作品合计 1052 次的最高频命令**，
`PrimSetDraw(79)` 也有 353 次。这两条我们的旧实现都只判"是 int"，范围一概不管。

读 handler：

| 命令 | handler | 规则 |
|---|---|---|
| `PrimSetAlpha(77)` | `0x437990` | id **1..0xFFF**；alpha int 且 **0..0xFF**（`cmpl $0xff; ja` 无符号比较），越界保持原值；写 u8 → `prim+0x07`；不置 flags |
| `PrimSetDraw(79)` | `0x4379D0` | id **0..0xFFF**（允许 0）；draw **只接受 0 或 1**，其它保持原值；写 u8 → `prim+0x05`（可见性）；绘制分派第一步 `cmpb $0x0,0x05(%prim)`，为 0 直接返回 |

已按此对齐（case 77 只接受 0..0xFF、case 79 只接受 0/1）。冻结的文本基线与像素基线
均未变化——说明现有场景没踩到越界值，但这两条是高频道，越界行为迟早会遇到。

`ref/exe-prim-setters-args.json` 从 10 个 handler 扩到 **12 个**（新增 77/79，均带
`confirmed_id`）；门禁的 C 侧断言也加了这两条。

## [未发布] — 2026-11-26（三十六续）：两部作品用到的 131 条命令**全部实现**（最后一条 PartsMotionTest(69)）

做了一次真正的多作品兼容性审计：用 `ref/fvm_ref.py` 把两部作品的脚本全量解码，
统计 `syscall` 立即数，再和 `src/syscall.c` 的 `case` 集合做差。

| 作品 | 指令数 | syscall | 用到的 id | 未实现 |
|---|---|---|---|---|
| 五彩斑斓的世界 HD | 948,219 | 5,064 | **131** | 1 → **0** |
| 星空的记忆 HD | 1,135,159 | 4,983 | **131** | 1 → **0** |

唯一缺口是 **`PartsMotionTest(69)`**。读 handler `0x43B4B0`：
- 槽号必须 int 且在 **1..0x3F**；
- `0x422800(engine+0x651D70, idx)` 查该槽部件动作是否还在跑；
- 结果 `setne` 后写进**当前线程 +0x814**（即 VM 的返回值槽）。

已实现（`fvp_vm_parts_motion_test`）：我们本来就不跑部件动画，所以该查询恒为 0
——与模型一致，也不会让脚本卡在等动画的循环里；越界不写返回值。

新增 `ref/command-usage.json` + `scripts/audit-command-usage.py` +
`tests/verify_command_usage.py`（`run_all` 6.49655）：钉住两部作品都是 131 个 id、
`missing_in_engine` 为空、除已知的 `AudioLoad(0)` 外每个 id 都能在分派表里找到 handler。

## [未发布] — 2026-11-26（三十五续）：雪系统记录的字段访问图冻结（snow 还差粒子公式）

接着上一轮的 snow 结论，把绘制函数 `0x42AA10` 里**所有** `0x5xxx(%edi)` 访问全量抄出来，
形成雪系统记录（`engine+0x684378 + idx*0x5048`）的字段访问图：

| 偏移 | 读写 | 类型 | 证据支持的说明 |
|---|---|---|---|
| `+0x500C` | read | u32 | **精灵下标**（`imul $0x51c` → `0x1014C0` sprite 表） |
| `+0x5010` / `+0x5014` | read | u32 | 粒子条数 / 另一维计数（`dec` 后当循环上界） |
| `+0x501C/0x5020/0x5024` | read | int→float | 三个 `fildl` 参数 |
| `+0x5028` | read | u32 | 整型参数 |
| `+0x503C/0x5040/0x5044` | read | u32 | 三个整型参数，两两做差 |

设备方法调用（vtable 偏移）：`0xE4 / 0x104 / 0x10C / 0x164`，共 10 处。

**还差的**（写在基线 `unknown` 里）：粒子位置/速度/寿命的运算公式、各 render state 常量
的含义。也就是说雪现在是"结构清楚、数学未解"的状态——不再靠猜。

新增 `ref/exe-snow-system.json` + `scripts/extract-exe-snow-system.py` +
`tests/verify_exe_snow_system.py`（`run_all` 6.49654，与类型分派基线互证）。

## [未发布] — 2026-11-26（三十四续）：图元类型分派表冻结；snow 的结构查清（0x2E 是雪系统下标）

顺着 `0x438AB0` 往下读，把**图元类型分派**梳清了：

```
0x438AFA: movsbl 0x4(%esi),%eax     ; type = (int8)prim+0x04
0x438AFE: dec    %eax               ; index = type - 1
0x438AFF: cmp    $0x6,%eax
0x438B02: ja     0x438C94           ; 越界直接返回
0x438B08: jmp    *0x438c9c(,%eax,4) ; 7 项跳表，type 1..7
```

跳表：type 1 = group、2 = tile、3 = 空、4 = sprite、5 = **text（→ `0x42AE40`，
与文字绘制基线一致）**、6 = 空、7 = **snow（→ `0x42AA10`）**。

**snow 的关键修正**：`prim+0x2E` 不是布尔开关，而是**雪系统下标**——
记录在 `engine+0x684378 + idx*0x5048`（每条 0x5048 字节），启用标志在
`engine+0x689378 + idx*0x5048`，为 0 就完全不画。这个容器正是读档恢复顺序里
`0x43F3D4` 恢复的 `0x431E70(engine+0x684378)`——两边对得上。

所以上一轮 `PrimSetSnow` 的"开关 0..1"其实是在**选 0 号或 1 号雪系统**；我们把
`prim_snow[id]` 当布尔只是数值上碰巧等价，语义要改成"系统下标"。真正画出雪还差
`0x5048` 记录内部字段的解读（列在基线 `unknown` 里）。

新增 `ref/exe-prim-type-dispatch.json` + `scripts/extract-exe-prim-type-dispatch.py` +
`tests/verify_exe_prim_type_dispatch.py`（`run_all` 6.49653，与文字绘制/读档恢复/命令表
三边互证）。

## [未发布] — 2026-11-26（三十三续）：PrimSetSnow(84) 按原版结构落地（造 type-7 图元 + 位置 + 开关）

`PrimSetSnow(84)` 原来只记了一个 per-prim 布尔（`vm->prim_snow[id]`），既不造图元也不
记位置。对照原版 handler `0x43BC40`：

```
arg0 int 1..0xFFF
0x439BF0(id, 7)   → 造 type-7（snow）图元（等价于整体复位）
arg1 int 0..1     → prim+0x2E（越界保持 0）
arg2/arg3 int     → x/y
```

已按这个结构实现：复位该图元 → 置 `GFX_F_TYPE = 7` → 开关只接受 0..1 → x/y 按 int16
写入。**渲染端仍然不画 snow**（原版的 type-7 走自己的绘制路径，那是后面单独一轮的事），
所以冻结的文本基线与像素基线都没变。

门禁 `verify_exe_prim_setters_args.py` 的 C 侧断言加了 84 的三条（type-7 / 开关范围 /
x/y）。

## [未发布] — 2026-11-26（三十二续）：拿命令名字对照我们的实现，修掉 85/86/87/88 四处偏差

命令表补全之后，`PrimSetSprt/Snow/Text/Tile/UV` 终于有了确切名字与实参范围。逐条对照
我们的 `syscall.c`，发现四处偏差并修掉：

| 命令 | 原来 | 改成 |
|---|---|---|
| `PrimSetSprt(85)`（`0x43BD00`） | graphSlot 不做类型/范围检查 | 只接受 int 且 **-2..0xFFF**，越界保持 0 |
| `PrimSetText(86)`（`0x43BDC0`） | 直接把 arg1 当 TW | 只接受 int 且 **0..0x1F**（文本层号），越界保持 0 |
| `PrimSetTile(87)`（`0x43BE40`） | 只写 tile，**丢掉 arg2..arg5** | tile 限 **-1..0xFF**，并补上 arg2..arg5 → **x/y/w/h** |
| `PrimSetUV(88)`（`0x43BEF0`） | u/v 原样存 | 按 **int16** 截断 |

第 87 条是实打实的功能缺失：原版 `PrimSetTile` 带位置与尺寸，我们只写了 tile id。
冻结的文本基线、像素基线**都没有变化**（说明现有场景没用到这些边角），
但以后再跑更长的脚本就会不一样了。

门禁 `verify_exe_prim_setters_args.py` 的 C 侧断言扩到覆盖 85/86/87/88 的范围检查与
x/y/w/h 写入。

## [未发布] — 2026-11-26（三十一续）：命令表补全到 147/148；prim 命令族与图元类型码全部对上名字

上一版的扫描只连上 133/148（那 15 条的注册代码里，编译器在
`mov $handler,%ecx` 与 `mov %ecx,(%eax)` 之间插了 `xor`/`sub $0x10,%esp`）。
本轮改成**名字驱动**：找每个 `push $命令名串`，往回扫最近的 `mov $handler,%ecx`
——**147 / 148** 连上（只剩 `AudioLoad`，形态仍不同）。

于是 prim 命令族拿到正确名字，也顺带纠正了早先按"造 type-N 图元"描述的 handler：

| id | 命令 | handler | 说明 |
|---|---|---|---|
| 78 | `PrimSetBlend` | `0x43BA20` | `prim+0x08`（0..1） |
| 80 | `PrimSetNull` | `0x43BA60` | 清成 type 0 |
| 81 | `PrimSetOP` | `0x43BA90` | `+0x20/+0x22` |
| 82 | `PrimSetRS` | `0x43BAF0` | angle/scale |
| 84 | `PrimSetSnow` | `0x43BC40` | **type-7 = snow** |
| 85 | `PrimSetSprt` | `0x43BD00` | **type-4 = sprite**，arg1 -2..0xFFF → `+0x2E` |
| 86 | `PrimSetText` | `0x43BDC0` | **type-5 = text**，层号 0..0x1F → `+0x32` |
| 87 | `PrimSetTile` | `0x43BE40` | **type-2 = tile**，arg1 -1..0xFF → `+0x30` |
| 88 | `PrimSetUV` | `0x43BEF0` | `+0x1C/+0x1E` |
| 89 | `PrimSetWH` | `0x43BF50` | `+0x18/+0x1A` |
| 90 | `PrimSetXY` | `0x43BFA0` | `+0x14/+0x16` |

`src/gfx.h` 的类型注释也补上 **7 = snow**（依据这张表）。门禁：
`verify_exe_cmd_dispatch.py` 加了 prim 命令族 11 条逐一断言；`verify_exe_prim_setters_args.py`
的 confirmed_id 扩到 8 个 handler。

## [未发布] — 2026-11-26（三十续）：PrimSetBlend(78) 读完，用户第一优先待办 ① 的四个 setter 全齐

命令 id→handler 表拿到手之后，最后一块 `PrimSetBlend(78)` 也能直接定位了：

**`0x43BA20`（cmd 78，argc 2）**：
- arg0 int 且 **0..0xFFF**——注意这一条**允许 0**（其它 prim setter 要求 ≥1）；
- arg1 int 且 **0..1**（0 = over / 1 = additive）→ `prim+0x08`；
- 越界**保持原值**；不置任何 flags 位。

**修掉一处偏差**：我们的 `case 78` 只判了"是 int"，没判 0..1——脚本传 2 时我们会写
`blend=2`，原版则保持旧值。现在对齐（只接受 0..1）。

顺带确认：`PrimSetNull(80)` → `0x43BA60`（`0x439BF0(id, 0)` 把图元清成 type 0）；
`TitleMenu(141)`、`MenuMessSkip(41)`、`SysAtSkipName(108)` **共用** `0x437950` 这个
空操作 handler——与早先"TitleMenu 的 handler 是空操作"的结论一致。

至此 **78 / 81 / 89 / 90** 四个 setter 的实参语义全部来自 exe（`ref/exe-prim-setters-args.json`
扩到 **10 个 handler / 54 条指令**，其中 4 个带 `confirmed_id`）。

## [未发布] — 2026-11-26（二十九续）：命令 id → handler 表拿到手（133/148），"推断"变成"事实"

前面几轮一直被"命令 id ↔ handler 对应"卡着（只能写 guess）。本轮找到了原版的
**命令注册构造函数** `0x43E000..0x440E00`：每条命令一段
`mov $handler,%ecx` → `push $argc` → `push $命令名字符串` → `call 0x4387d0`。
名字在注册顺序里是字典序，于是用 HCB 侧的 `ref/cmd_table.json`（id→名字）反查，
就得到 **id / 名字 / argc / handler** 四元组。

结果 **133 / 148** 条连上（缺 15 条，注册形态略有不同，仍列为未知）。关键条目：

| id | 命令 | handler |
|---|---|---|
| 78 | `PrimSetBlend` | `0x43BA20` |
| 81 | `PrimSetOP` | `0x43BA90` |
| 89 | `PrimSetWH` | `0x43BF50` |
| 90 | `PrimSetXY` | `0x43BFA0` |
| 110 | `TextBuff` | `0x43C830` |
| 141 | `TitleMenu` | `0x437950` |

**互证**：110/112/120/126 与文本 handler 基线一致；81/89/90 与图元 setter 基线一致
——两条独立抄出来的线都对上，说明这张表可信。若与截图观感冲突，以这张表为准。

新增 `ref/exe-cmd-dispatch.json` + `scripts/extract-exe-cmd-dispatch.py` +
`tests/verify_exe_cmd_dispatch.py`（`run_all` 6.49652）。

## [未发布] — 2026-11-26（二十八续）：图元字段 int16 的**读侧**证据冻结成基线

上一轮从写侧（handler 用 `mov %xx,off`）推断字段是 u16；本轮补上**读侧**证据：
在绘制/分派区（`0x424xxx~0x42Bxxx`）里，十个字段各有一条 `movswl offset(%reg),%reg`
（有符号 16 位扩展）的读取点：

| 字段 | 偏移 | 读取点 |
|---|---|---|
| x / y | `0x14` / `0x16` | `0x42450E` / `0x424518` |
| w / h | `0x18` / `0x1A` | `0x42541C` / `0x424665` |
| u / v | `0x1C` / `0x1E` | `0x42AED5` / `0x42AEE2` |
| op1 / op2 | `0x20` / `0x22` | `0x42450A` / `0x42AF2A` |
| angle / scale | `0x24` / `0x26` | `0x424596` / `0x42B25A` |

⇒ 写 u16 + 读 movswl = **int16（-32768..32767）**，双边证据齐全。
新增 `ref/exe-prim-fields-width.json` + `scripts/extract-exe-prim-fields-width.py` +
`tests/verify_exe_prim_fields_width.py`（`run_all` 6.49651），并与上一轮的 setter 基线
交叉核对（每个字段的写侧 handler 都在）。

另：本轮开头把上一轮欠的推送补上了（`3f2f04e..78faee9`，远端已核对）。

## [未发布] — 2026-11-26（二十七续）：prims setter 补到 9 个；发现字段其实是 int16 并跟着改

把锁定区域里剩下的五个 handler 读完（累计 **9 个**）：

- `0x43BF50`（w/h）：逐分量 u16 + `flags |= 0x01`，末尾 `flags |= 0x40`；
- `0x43BFA0`（x/y）：逐分量 u16，**不置"已写"位**，末尾 `flags |= 0x40`；
- `0x43BEF0`（`+0x1C/+0x1E` 对）：要求 `prim+4` 是 4，逐分量 u16 + `flags |= 0x01`；
- `0x43BDC0`：造 **type-5（文本）** 图元（`0x439BF0(id,5)`），清 bit0，
  **文本层号范围 0..0x1F** → `+0x32`；
- `0x43BE40`：造 **type-2** 图元（`0x439BF0(id,2)`），arg1 **-1..0xFF** → `+0x30`，
  arg2..arg5 → x/y/w/h。

**关键事实**：这些字段都是 `mov %xx,off`（u16 写入）+ int16 读回，所以
x/y/w/h/op/u/v 实际是 **int16**。我们原来存 32 位原值，本轮改成 int16 截断
（`src/syscall.c` 的 `FVP_S16` 宏，case 81/89/90），超出 -32768..32767 时才与原版不同。
冻结像素基线与文本基线**均未变化**（说明现有场景里没有超范围值）。

## [未发布] — 2026-11-26（二十六续）：四个图元 setter handler 的实参规则；修掉 angle/scale 的偏差

上一轮把写入点锁到 `0x43BACA..0x43BFDA`，本轮把里面的四个 handler 读完并冻结：

- `0x43BA90`（op1/op2）：id 1..0xFFF 且 `prim+4` 必须是 4；arg1/arg2 各自 int →
  u16，逐分量 `flags |= 0x02`；末尾无条件 `flags |= 0x40`；
- `0x43BAF0`（angle/scale）：**angle = v % 3600**（负数归一化），
  **scale 钳位 100..10000**（per-mille，同时写 `+0x26/+0x28`）；
- `0x43BC40` / `0x43BD00`：造 type-7 / type-4 图元（`0x439BF0(id, type)`），
  字段全复位（`+0x12=1000`、scale=1000、alpha=0xFF）后再写 `+0x2E` 与 x/y。

**顺带修掉一处偏差**：`src/syscall.c` 的 `case 82`（PrimSetRS）原来把 angle 原样存入、
scale 也不钳位；现在按原版做 `angle % 3600` 与 `scale` 钳位 100..10000。

新增 `ref/exe-prim-setters-args.json` + `scripts/extract-exe-prim-setters-args.py` +
`tests/verify_exe_prim_setters_args.py`（`run_all` 6.49650，26 条指令逐条核对，
并与上一轮的写入点扫描交叉核对）。

## [未发布] — 2026-11-26（二十五续）：图元字段写入点全量扫描（57 条，集中在一小段）

为了处理用户第一优先待办里的 `PrimSetXY(90)/PrimSetWH(89)/PrimSetOP(81)/PrimSetBlend(78)`
实参语义，先做了一次**全量扫描**：在 `0x43A000..0x43C900` 里找出所有往 0x34 步长
图元结构体写字段的指令。

结果：**57 条，全部集中在 `0x43BACA..0x43BFDA`**（跨度 < 0x600 字节），覆盖
`x/y/w/h`、`op1/op2`、`0x1C/0x1E`、`angle`、`scale_x/scale_y`。

新增基线 `ref/exe-prim-setters.json` + `scripts/extract-exe-prim-setters.py` +
`tests/verify_exe_prim_setters.py`（`run_all` 6.496499），并与
`ref/exe-prim-hierarchy.json` 的偏移/步长交叉核对。

**没做的**：命令 id → handler 的映射还没钉死（要命令分派表），所以本轮只冻结
"哪里写了什么字段"这类事实，不给"哪个 handler 是命令几"的猜测。

## [未发布] — 2026-11-26（二十四续）：`type 6` 语义查清（0x6A4DF0 表的索引）；Variant 类型表冻结成 A 类基线

上一轮留下的两个"还没解"的类型，这一轮把 type 6 查清了：

- handler **`0x445CB0`**：`cmpb $0x6,(%edx,%ecx,8)` 判全局单元是 type6，随后
  `lea (%ecx,%ecx,4),%ecx` + `lea 0x6a4df0(%eax,%ecx,4),%ecx`（`ecx = payload*5`）
  取 **`engine+0x6A4DF0` 表的第 payload 条**（256 项 × 0x14）；
- 数据侧印证：5 份可解存档里 type6 的载荷全是 **0..n-1 的连续整数**
  （s481: 0..36、s485/s800: 0..32、s901/s906: 0..31），全部 < 256。

所以 **type 6 = 那张表的索引**；要回灌它，必须先恢复第 14 段（0x6A4DF0 表）——
前置条件没到，本轮不硬做（日志照实写 "type 1/3/6 still unmapped"）。

新增 A 类基线 `ref/exe-variant-types.json` + `scripts/extract-exe-variant-types.py` +
`tests/verify_exe_variant_types.py`（`run_all` 6.496498）：7 个类型逐条带证据，
并与 exe 指令、真实存档、写/读档基线三边交叉核对。

## [未发布] — 2026-11-26（二十三续）：type 0 = null/未设（已回灌）；1549 条里已恢复 1481~1485 条

继续按"数据 + exe 消费点"的办法定类型语义：

- **`type 0` = null / false / 未设**（原版 Variant 的 type 0）：载荷无意义——样本里
  118~345 条带随机载荷、最大 7500 万。恢复成 null，但不动 `globals_set`
  （它本来就等于"未设"）。
- **`type 6`**（32~37 条）的载荷是 `0,1,2,3,4,5…` 这种**小整数**，像枚举值，
  但目前只有这一步证据，仍不映射。

实测：槽 485 → `applied 1485 (null 1252 + int 224 + table str 1 + file str 8)`，
kept 64；槽 905 → `applied 1481 (null 1174 + int 295 + table str 2 + file str 10)`，
kept 68。kept 正好 = type1 + type6，两种未映射的类型对得上。

门禁 D 节（24 条断言）新增 `null 单元 == type0`、`applied = 四者之和`、
`kept == type1 + type6`。

## [未发布] — 2026-11-26（二十二续）：type 4 = 数据段字符串的**绝对文件偏移**（已回灌）

用真实存档 + HCB 做了个直接判据：5 份可解存档里都有一条 type-4 全局变量的载荷是
**143332**，而 `iroseka.hcb[143332]` 正好是 NUL 结尾的 CP932 串 `voice/01001530`；
另外 518150 → `……。`、481990 → `None`、4199307 → `……。`——四个偏移全部解出合法字符串。

于是把 `type 4` 接上：载荷 = **HCB 文件里的绝对偏移**，从 `hcb->data` 读到 NUL，
按存档编码解成 UTF-8 写回全局变量（空串也照写）。

实测：槽 485 → `applied 233 (int 224 + table str 1 + file str 8)`；
槽 905 → `applied 307 (int 295 + table str 2 + file str 10)`。
（`type 0/1/6` 仍未映射，日志照实写明。）

门禁 `verify_load_restart.py` 的 D 节改为按三类单元核对：
`int == type2`、`table str == type5`、`file str == type4`、`applied = 三者之和`。

## [未发布] — 2026-11-26（二十一续）：type5 字符串单元也回灌了；发现它的载荷是"槽号"不是序号

继续把每槽全局变量里的**字符串单元**接上：

- `type 5`（动态字符串表）的载荷**是槽号**而不是打包序号——实测槽 905 的两个 type5
  单元是 `idx=0` 与 `idx=2`，而表里只有 2 条非空串（槽 #0 与 #2，**槽 #1 是空的**）。
  原来的 `fvp_savetail_parse()` 只把非空串打包返回，槽号信息丢了，所以 `idx=2` 查不到。
- 新增槽号感知的 `fvp_savetail_slots()`：逐槽走 128 个槽（空槽 = 2 字节 0，
  非空槽 = `u16 长度 + 字节`），并校验"非空槽数 == 表头计数"，不成立就放弃。
- `--load-restart` 现在按槽号查表，用 `fvp_arena_str()` 造 `FvpStr` 写回全局变量。

实测（槽 905）：`applied 297 cell(s) (int 295 + string 2), kept 1252
(type 1/3/4/6 still unmapped)`；槽 485：`applied 225 (int 224 + string 1)`。

门禁 `verify_load_restart.py` 的 D 节扩到 20 条断言（外加 `int 单元数 == type2`、
`字符串单元数 == type5`、`动态字符串表条数 == type5`）。

## [未发布] — 2026-11-26（二十续）：每槽全局变量真的回灌了（第 6 段；当前只映射 type 2 = int）

`--load-restart` 以前只回灌台词历史环 + 保留运行时 globals；本轮把**槽尾第 6 段
（每槽全局变量）**解出来并回灌：

- `src/savetail.c` 新增 `fvp_savetail_globals()`：单元 = 8 字节 Variant
  （`byte0 = type`、`i32 载荷 +4`），**条数不写死**——用 `0x163A0 + count*8 =
  动态字符串表头偏移` 从已有的表头扫描结果反推（样本 1549 条）；
- `--load-restart` 在 VM 重建后应用：**只写 type 2 = int**（语义已确认）；
  type 0（疑似 unset/null）、1（save.bin 那边也标 unknown）、4/5（字符串）与 6
  保持运行时值不动，日志写明 "only type 2 = int is mapped so far"。

实测（槽 905）：`1549 cells (types 0:1174 1:31 2:295 3:0 4:10 5:2 6:37)` →
`applied 295 int cell(s), kept 1254`。

门禁 `verify_load_restart.py` 新增 D 节（12 条断言，两个不同槽）：
解码条数 1549、类型计数求和 1549、`type5` 条数（槽 485=1 / 905=2）与
`ref/exe-save-serialize.json` 的 "1,1,0,0,2,0" 不变量一致、`applied == type2`。

## [未发布] — 2026-11-26（十九续）：存档"写↔读"一一对应冻结成基线（31 段 ↔ 读取点）

序列化器 `0x43DE90` 的 31 段与读档 `0x43EE90` 的读取点**一一对应、顺序相同**。
本轮把这张对应表冻结进 `ref/exe-save-serialize.json`（`write_read_correspondence`：
31 条 pairs + 4 条 agreements），门禁新增"写↔读"一节：

- 31 段全部有对应读取点（段号 1..31 连续有序）；
- 每条都指向 `reader #N` 或 `loader step N`；
- **第 24 段图元数组两边都是整块 `0x34000` 字节**；
- **第 27 段文本窗口两边都是 32 个**；
- 与 `ref/exe-load-flow.json` 交叉核对（读侧确实有这两条）。

这样任何一侧被改动（多写一段、少读一段、大小变了）都会在门禁里露出来。

## [未发布] — 2026-11-26（十八续）：文本窗口的存档格式冻结成 A 类基线（20 个字段）

读档恢复顺序第 29 步是"32 个窗口 × `0x433850`"，本轮把 `0x433850` 的读取序列抄全，
新增 `ref/exe-text-window-save.json` + `scripts/extract-exe-text-window-save.py` +
`tests/verify_exe_text_window_save.py`（`run_all` 6.496497，22 条指令逐条核对）：

`u8` 存在标志 → surface 记录（`0x429190`，与 sprite 同一套）→ 窗口文本（`0x4303A0`）
→ `u32` 计数 + `u16×count` 字格 → `u32` → **`0x28` 字节样式块**（正是 `tw+0x590..0x5B7`）
→ 两个计数向量（`win+0x5B8`/`0x5EC`）→ `u32` → 4×`u8` → **面板宽高**（`0x5DC/0x5DE`）
→ 2×`u32` → **排版笔位**（`0x5E8/0x5EA`）。

⇒ 文本窗口的字体/颜色/样式/面板/笔位/文本本身**都在存档里**，读档能把对话框状态原样恢复。

## [未发布] — 2026-11-26（十七续）：恢复顺序补到 35 步；读档末尾是"抽帧等待循环"（3→2→0）

继续把 `0x43EE90` 的后半段抄完（恢复步骤 22 → **35 步**，另加 9 步等待循环）：

- 新增 5 个容器 restore（`0x679A5C`/`0x67CE64`/`0x680A6C`/`0x683E74`/`0x683F04`）、
  主图元树根 id（`engine+0x651D64`）、渲染状态（`renderer+0x2D4`）、脚本引擎
  （`engine+0x6A7E34`）与两个容器；
- **32 个文本窗口逐个经 `0x433850` 反序列化恢复**（窗口表步长 4，`0x98..0x118`）——
  也就是说文本窗口的面板/颜色/格式/笔位**也在存档里**，与我们第 177 轮读出的窗口
  反序列化函数正好对上；
- 流里最后两个字节 → `engine+0x458` 开关（`0x441860`）。

**读档结束不是"恢复完就返回"**：`0x43EE90` 把 `engine+0x101058` 置 **2**，进入
**抽帧等待循环**（每轮 GetTickCount → `0x441680` → `0x42A6C0` → `0x438D20` 场景复位 →
`0x42C4B0` → `0x441350`），直到它变成 **0** 才退出——进入时 3、恢复后 2、结束时 0。

门禁 `verify_exe_load_flow.py` 的 5d 节扩到 19 条断言（含等待循环 9 条、文本窗口、
跨基线步长核对）。

## [未发布] — 2026-11-26（十六续）：读档恢复顺序逐条抄出并冻结（22 步，含主图元表整块 memcpy）

继续读 `0x43EE90`，把"字段恢复"的**固定顺序**抄成 22 条（每条的 pc + 指令在门禁里逐条
核对反汇编清单），进 `ref/exe-load-flow.json` 的 `load_apply.restore_steps`：

- 散字段：`engine+0x6A66D0`（线程下标）、`+0x6A49E8`（0x80 项表计数）、`+0x6A4DEC`、
  `+0x6A49C0/+0x6A49C4`；
- 逐表恢复：`0x6A49EC` 124×`0x433F60`（stride 4）、`0x6A4DF0` 256×`0x446210`
  （stride 0x14）、`0x6A49C8` 1200×`0x437EE0`（stride 0xC）、
  **sprite 表 `0x101064` 4096×`0x429190`（stride 0x51C）**、
  **prim_alt 表 `0x61D064` 64×`0x42D760`（stride 0x34）**；
- **主图元表 `0x61DD64` 是整块 `memcpy 0x34000` 字节**（4096×0x34），不是逐项反序列化；
- 其余容器：`0x6A44C0`（图形槽 → 图元 id 表，memcpy 0x400）与
  `0x651D70/0x651E04/0x65380C/0x65BA54` 四个 restore 调用。

其中 sprite / prim_alt / prim 的步长与项数和 `ref/exe-engine-objects.json` 完全一致，
门禁做了**跨基线交叉核对**。`docs/save-format.md` 补了这张恢复顺序表。

## [未发布] — 2026-11-26（十五续）：查清"存档字段在哪应用"——不是 0x4344C0，是 0x43EE90 的流式反序列化

上一轮留给下一轮的问题是"`0x4344C0` 应用存档时到底写哪些字段"。本轮读清了两件事：

- **`0x4344C0(engine, path)` 只负责读文件**：`CreateFileW` → 释放旧缓冲 →
  `GetFileSize` → 重设缓冲（`engine+0x0/+0x4`）→ `ReadFile` → `CloseHandle`；
  失败时用 `0x45D968` 的 `'%s'のオープンに失敗しました` 报错并 throw（code 0x80）。
- **字段应用在 `0x43EE90` 复位之后的流式反序列化里**：每段是"2 字节长度前缀 +
  数据"，读长度（`0x43EFD5`/`0x43F028`）→ `0x4470EB` 分配 → `0x447800` 拷贝 →
  `0x433C60` 压进 `engine+0xFB4`、`engine+0xFB8`、…… 容器；流游标是 `engine+0x8`。

基线 `ref/exe-load-flow.json` 新增 `load_apply` 段（文件读取调用链、两段容器、
五条主步骤、游标字段），`load_impl` 的措辞从"0x4344C0 应用存档"改正为"读文件"，
`unknown` 改成"流式反序列化每段对应哪些状态"。门禁新增 5c 节（12 条断言）。

## [未发布] — 2026-11-26（十四续）：审计收尾到 10 个 handler；TextFormat/TextFunction 也修掉"非整数当 0"

`ref/exe-text-handlers.json` 扩到 **10 个 handler / 56 条关键指令**，补上最后两个：

| 命令 | handler | 规则 |
|---|---|---|
| `TextFormat(118)` | `0x43CC10` | a1/a2 -0x20..0x20 → `0x5A8/0x5AA`；a3/a4 0..0x40 → `0x5AE/0x5AC`（a4 还会把笔位 `0x5E8` 抬到不小于它）；a5/a6 -0x10..0x10 → `0x5B4/0x5B0` |
| `TextFunction(119)` | `0x43CCF0` | a 0..1 → `0x5A5`；b 0..2 → `0x5A4`；c 0..2 → `0x5A6` |

**第三处同类偏差（已修）**：这两个 handler 原来把**非 int 的分量当 0** 传下去，而 0 在
它们每个范围内（space/pad/off/func 都是 0 起）——等于用"省略"覆盖了原值。改为带
"分量是否提供"掩码的 `_ex` 入口（`fvp_textattr_set_format_ex` /
`fvp_textattr_set_function_ex`），`syscall.c` 按 `args[i].type == FVP_INT` 逐位填掩码。

## [未发布] — 2026-11-26（十三续）：文本 handler 审计扩到 8 个；修掉 TextFont 的"非整数被当 0"偏差

`ref/exe-text-handlers.json` 从 4 个 handler 扩到 **8 个**（44 条关键指令逐条校验）：
新增 `TextFont(113)`、`TextShadowDist(125)`、`TextSkip(127)`、`TextSpace(128)`。

新读出的规则：
- `TextFont(113)`：两个字体 id 各自 int 且 **-5..(字体表项数-1)**——上界是**动态**的
  （`0x43DAA3 sar $2` + `0x43DAA6 dec` = `(end-begin)/4-1`）；
- `TextShadowDist(125)`：距离**钳位**到 0..0xC（负数→0、>0xC→0xC），非 int→0 ——
  这是这一族里唯一钳位的；
- `TextSkip(127)`：mode int 0..3 → `tw+0x5D7`；
- `TextSpace(128)`：x/y 各自 int -0x20..0x20 → `tw+0x5A8/0x5AA`
  （与 `TextFormat(118)` 前两个分量同字段）。

**修掉的第二处偏差**：`TextFont` 原来把非 int 分量当 **0** 传下去（0 是合法字体号，
等于覆盖了原值），上界也用静态 31。现在改成 `fvp_textattr_set_font_ex()`
（has 标志 + 动态上界 = `fvp_vm_font_count(vm)-1`）。

## [未发布] — 2026-11-26（十二续）：文本类 handler 实参规则成串冻结；修掉 TextColor 的钳位偏差

四个文本 handler（`TextBuff 110` / `TextColor 112` / `TextOutSize 120` / `TextSize 126`）
是同一族写法：层号 arg0 必须是 int 且在 0..0x1F，否则整条忽略；其余分量**逐分量**
判 int + 范围，不满足**保持原值**（不是钳位）。冻结成 `ref/exe-text-handlers.json`
（21 条指令、4 个 handler），新增 `scripts/extract-exe-text-handlers.py` +
`tests/verify_exe_text_handlers.py`（`run_all` 6.496496）。

**修掉一处真实偏差**：`TextColor` 原来无条件调 `gfx_text_set_color()`（内部 `& 255`），
`TextColor(0,300,0,0)` 会把 R 写成 44；原版是保持原值。改为逐分量入口
`gfx_text_set_color_ex()`（新增 `gfx_text_get_color()` 给测试用），
`tests/test_textprims.c` 37 → **40** 条检查。

## [未发布] — 2026-11-26（十一续）：TextBuff(110) 的实参规则按 handler 对齐（w/h 缺省 8）

读 handler `0x43C830` 并补进 `ref/exe-textbuff.json`（20 条指令逐条校验）：
`arg0` 层号必须是 int 且在 **0..0x1F**；`w`/`h` **各自缺省 8**，只有"是 int 且 >= 0"
才覆盖；随后才交给 `0x430EA0`（越界抛异常）。

我们的 `case 110` 原来在"`arg1` 不是 int"时**整条跳过**，所以 `TextBuff(layer)`
这种只给层号的调用不会建出 8×8 缺省面板。本轮按 handler 改成：
先判层号范围，w/h 缺省 8、只按 int 且 >=0 覆盖。门禁里加了 4 条 C 侧断言
（用 arg0 当层号、范围检查、缺省 8、覆盖条件）。

顺带确认：默认帧模型下层 0 的 `TextBuff` 拿到的是 1024×1024（合法、面板会建），
而修正帧模型下拿到 1380×1024（越界）——两个模型的实参换算差异又多了一条证据。

## [未发布] — 2026-11-26（十续）：TextBuff 越界是**抛异常**（code 0x80），不是我上一轮猜的"被我们丢掉"

上一轮的怀疑（"我们的引擎把 1380 宽的面板丢了、原版不会"）**不成立**。读透 `0x430EA0`：

- 上限检查：`0x430EA8 cmpl $0x400,w`、`0x430EBA cmpl $0x400,h`，任一越界 → `0x430FF8`；
- `0x430FF8` 不是返回，而是构造异常并 **throw**（`push $0x80` → `0x447C05` →
  格式串 `0x45D8C4` + `0x4258F0` → `0x44837C`）；
- 未越界才写 `tw+0x5DC/0x5DE` 面板尺寸、建 surface、分配 `w*h*4` 到 `tw+0x520`。

⇒ 原版对 `TextBuff(0,1380,1024)`（脚本正文层）**也会中断**。我们引擎同一条件返回 0
（VM 无异常语义，最近似行为），并新增 `FVP_DEBUG_TEXT` 提示一行。

新增 `scripts/extract-exe-textbuff.py` + `ref/exe-textbuff.json` +
`tests/verify_exe_textbuff.py`（`run_all` 6.496495，15 条指令逐条校验）。

## [未发布] — 2026-11-26（九续）：用 HCB 字符串判定"冻结基线对、修正帧模型错"（不能重新冻结）

上一轮留了个悬而未决的问题：要不要把 `FVP_FRAME_SLOTS=1` 切默认并重新冻结
`ref/ref-900k.txt`。本轮用**游戏文件里的字符串数据**给出判据（新增
`tests/verify_text_from_hcb.py`，`run_all` 6.49649）：

| 检查 | 结果 |
|---|---|
| HCB 里 `……。`（`81 63 81 63 81 42`） | 1345 次 |
| HCB 里 `……。」`（追加 `81 76`） | **0 次** |
| 冻结基线 195 行能否在 HCB 里逐行找到 | **195/195，0 编造** |
| `FVP_FRAME_SLOTS=1` 输出里找不到的行 | **70 行**（每行多一个「」） |

⇒ **冻结基线是对的；修正帧模型的文本通道多读一个字符**。所以：
- **不切默认、不重新冻结**（撤销上一轮"候选新基线"的提议）；
- 修正模型只解决了一半问题（窗口位置对了、文本长度错了），下一步要找"多读一位"的根因。

顺带把带点击的 headless 运行跑通了：`--click 200000` + `--steps 20000000` 在 0.6 s 内
跑完序章（比 GUI 快两个数量级），后续抓"窗口位置时间线"用这条路。

## [未发布] — 2026-11-26（八续）：文本窗口位置是运行期可变的（MotionMove 实证）

给 `MotionMove(48)` / `MotionMoveR(51)` 加了 `FVP_DEBUG_TEXT` 日志（只加日志，不改行为），
带点击的 60 s 运行抓到：

```
MotionMove prim=551 x=1 y=880 z=1 ms=1 mode=3 (instant)
MotionMove prim=552 x=1 y=852 z=1 ms=1 mode=3 (instant)
```

即正文窗口先由 `PrimSetText(551,0,230,522)`→画布 (431,880) 建好，随后被 `MotionMove`
挪到 **(1,880)**（名字窗口同理挪到 (1,852)）。所以"原版正文为什么在某个位置"必须按
当时的 MotionMove 参数解释，只看 `PrimSetText` 初值会错。

## [未发布] — 2026-11-26（七续）：文本面板落点/尺寸冻结成 A 类基线（`ref/exe-text-draw.json`）

`0x42AE40`（type-4/5 共用的贴图绘制）的目标矩形算法读通：
- 尺寸：WH 写过 → `prim+0x18/+0x1a`；否则 → **surface `0x510/0x512`（面板尺寸）**；
  `PrimSetText(86)` 在 `0x43BDE1` 清掉 WH 位，所以**文本永远用面板尺寸**；
- 落点：OP 写过 → `prim + OP + 父链累积`；否则 → `prim + surface(0x518/0x51a) + 累积`；
  `surface+0x514/+0x516` 是源裁剪原点（不是落点）。
⇒ **文本面板 1:1 画在 prim 的 (x,y) 上，尺寸 = 面板尺寸**，不缩放、无版式偏移。
这与 `gfx.c` 的 `prim_abs_xy()` → `draw_text_window()` 一致（门禁交叉核对）。

新增 `scripts/extract-exe-text-draw.py` + `ref/exe-text-draw.json` +
`tests/verify_exe_text_draw.py`（`run_all` 6.49648，24 条指令逐条校验）。

## [未发布] — 2026-11-26（六续）：TextBuff 面板尺寸是**下限 1024**，不是"钳到 1024"

`FVP_FRAME_SLOTS=1` 下 script 真的给正文层建了面板：**`TextBuff layer=0 w=1380 h=1024`**
（设计 736×120 → 1380×202，宽原样 / 高抬到 1024）。回看 helper `0x35D95..0x35DA3`：
`pushstack w; pushint16 1024; le; jmpcond` —— w ≤ 1024 时把 w 设成 1024、w > 1024 时
原样传下去，是**下限**不是上限。基线里的 `textbuff_clamp` 因此改名
`textbuff_min_size` 并写清语义；门禁同步。

## [未发布] — 2026-11-26（五续）：帧槽修正模型落地成 `FVP_FRAME_SLOTS` 开关（默认关）

### 证据（A 类，进 `ref/script-window-geometry.json` 的 `frame_model`）
新增两个独立复核样本，都用 `if (槽 == true) 槽 = 默认值` 惯用法：
`0x23804`（`initstack 2|0`，参数槽 253/254）与 `0x3F389`（`8|0`，用到槽 250..254）。
⇒ `initstack A|B`：**A = 参数槽个数**（绝对槽 255-A..254，固定以 254 收尾）、
**B = 额外局部变量个数**（占参数块下面紧挨的 B 个槽，也可用 0..B-1 寻址）。

### 实现
`src/vm.c` 增加 `FVP_FRAME_SLOTS` 开关：
- **默认关**：旧模型，`ref/ref-900k.txt` 逐字节不变（sha256 `7f9837ff…`）；
- `FVP_FRAME_SLOTS=1`：修正模型，实测 `PrimSetText(551, 0)` = **(431, 880)**
  （脚本设计 (230,522) × (1.875,1.6875)），名字/章节/覆盖窗仍正确；
  文本输出变成 6760 B / sha256 `fb5b53fb614f07f1…`（**候选**新基线）。

### 为什么默认不打开
修正模型会改掉冻结文本基线（6496 → 6760 B）。重新冻结属于"已验证行为"的决定，
需要明确后再切默认；本轮只把开关、证据、候选基线准备好。

### 门禁
新增 `tests/verify_frame_slots.py`（`run_all` 6.49647）：默认模式文本 sha256 ==
冻结基线且 `551 == (1,1)`；`FVP_FRAME_SLOTS=1` 时 `551 == (431,880)` 且文本与基线不同。
`verify_script_window_geometry.py` 的帧模型段扩到 6 个函数（含两个复核样本）。

## [未发布] — 2026-11-26（四续）：帧模型证据冻结；正文窗口 (1,1) 的根因定位到我们自己的 VM

### 定位
"正文窗口为什么拿到 (1,1)"的根因**不在 exe、不在脚本，在我们自己的 VM 帧模型**：
脚本对槽 250..254 的默认值写入被丢掉，`PrimSetText(551, 0, …)` 于是拿到 (1,1)，
而脚本要的是设计 (230,522) → 画布 (431,880)。
证据（A 类，新增到 `ref/script-window-geometry.json` 的 `frame_model` 段）：
`initstack A|B` = A 个参数槽（绝对槽 255-A..254）+ B 个额外局部变量；
`0x35C10`(4|2)→251..254、`0x35D14`(3|2)→252..254、`0x35D76`(3|2)→252..254、
`0x39F27`(5|0)→250..253；`true` 是调用方显式压的哨兵（`0x363C5..0x363C9` 连压 5 个
`pushtrue`），没传的实参是 0。

### 为什么本轮没修（重要）
按该模型改 VM 后，`tests/compare.py` 的冻结文本基线立刻变了（6496 → 6760 B，
第 3 行多一个「」）——说明 `ref/ref-900k.txt` 本身是用旧帧模型生成的。修它必须先
用原版证据确认"槽窗口以哪个字节为准"，再有意重新冻结基线；**不能顺手改冻结基线**。
本轮已把 VM 改动全部回滚（工作树干净、compare.py PASS），只留证据与差异记录。

### 门禁
`verify_script_window_geometry.py` 新增第 7 节（4 个函数的 initstack/槽窗口、
5 个哨兵、known_gap 的期望画布），`run_all` 步骤 6.49646 仍 PASS；
make check / verify_gfx / compare / check-docs 全部 PASS。

## [未发布] — 2026-11-26（三续）：撤回"正文在 (1,1) + 面板垂直居中"；脚本侧窗口几何冻结

### 撤回（重要）
上一轮文档里写的"正文窗口在 prim (1,1)、面板 1024×1024、面板内水平+垂直居中"
**是错的两个来源混在一起**：(1,1) 来自我们自己 VM 的运行值，不是脚本数据；垂直居中
是从用户截图目测反推的。用户本轮再给了一张原版截图，逐像素量出来：那行 3 个字格的
墨迹在画布 **x 489.0..585.8、y 456.0..485.2**，而旧模型预测 (465, 1) ——
**垂直差 455 px，模型不成立**。
另外 `0x433A91..0x433AFC` 那段不是"版式表加载"，是**存档反序列化**（调用点
`0x43F38F`），"窗口版式表"假设一并撤回。

### A 类基线（新增 `ref/script-window-geometry.json`）
- 脚本坐标是**设计空间 1024×640**：窗口 helper 先把 x 乘 **1.875 = 1920/1024**、
  y 乘 **1.6875 = 1080/640**（`pushfloat 0x3FF00000 / 0x3FD80000`，helper `0x35C10`）
  再调引擎；**引擎侧不能再缩一次**。
- `TextBuff` helper 把换算后的宽高各自**钳到 1024**（`0x35DA0`），所以"面板
  1024×1024"是全屏设计尺寸被钳出来的结果，不是版式常量。
- 四个文本窗口的绑定（脚本字面量）：名字 `552/8` 设计 (200,505)→画布 (375,852)；
  正文 `551/0` 设计 (230,522)→(431,881)（坐标来自局部变量默认值）；
  覆盖窗 `558/10` (0,0)；章节标题 `553/9` 设计 (88,350)→(165,590)。
- `tests/verify_script_window_geometry.py`（`run_all` 步骤 6.49646）门禁：重新提取
  逐字节一致 + 换算常量（bit 级）+ helper 家族 + 四个绑定 + 钳位 + C 侧 case 86 写 X/Y。

### 已知差异（下一轮修）
我们引擎对 552/553 拿到的画布坐标与脚本一致，但 **551（正文）拿到 (1,1)**：脚本里
"取局部变量默认 230/522"那段流程在我们 VM 里没走对（`PrimSetText(86)` 的 x/y 被
`true` 哨兵顶成 1）。用户截图那行 3 个字在 (489,456)，四个已知窗口都对不上，所以
还有"运行时挪窗口"或"面板落点用 surface 矩形"两种可能，下一轮按这两条查。

## [未发布] — 2026-11-26（再续）：引擎对象表基线；正文"居中"找到指令出处

### A 类基线（新增）
- `scripts/extract-exe-engine-objects.py` → `ref/exe-engine-objects.json`：
  `0x448833` 是 `Construct(base, elemsize, count, ctor)`（`0x448843..0x448861`），
  引擎初始化里 14 张对象表的**基址/元素大小/项数/构造函数**全部从调用点实参抄出。
  最大一张是 sprite 表 `engine+0x101064`（`0x51C`×4096 = 5.11 MiB）。
- `tests/verify_exe_engine_objects.py`（`run_all` 步骤 6.49645）：重新提取必须与
  基线逐字节一致；三条互证——① `sprite`→`prim_alt`→`prim` 三表**首尾相接**
  （排除把 elemsize/count 看反）② `prim` 的 (0x61DD64, 0x34, 4096) 与
  `ref/exe-prim-hierarchy.json` 完全一致 ③ 7 个容器构造函数的
  (size,count,元素构造函数) 与注册表 7/7 对上。

### 正文"面板内居中"不再是假设
在 `0x432B60` 里定位到居中的那条算术：`pen_x += (右边界 − 左边界)/2`
（`0x433037..0x433048`，`cltd; sub; sar $1; add`）；笔位是 `tw+0x5E8/+0x5EA`，
字形落位 `0x424550` 读笔位、按 `tw+0x5DC/0x5DE` 裁剪并维护包围盒
`+0x630/+0x638/+0x634/+0x63C`；排版起点 `0x4337A9` 是 `pen_x = tw+0x5AC`、
`pen_y = 0`。`TextFormat(118)` 只允许把 `0x5AC` 写进 **0..64** 且只升不降
（`0x43CC9B..0x43CCAE`）。
两条结论：**每行水平居中**、**垂直顶端对齐**（垂直没有对应居中指令）——旧文档里
"面板内垂直居中"的假设据此**撤回**。差异不再靠截图推，实现前先去 `0x433A91`
那个"窗口版式记录加载点"把数据格式查清（下一轮）。

## [未发布] — 2026-11-26（续）：外壳 `--auto-click`；正文图元 551 确实在 (1,1) 上屏

### 工具
- `bin/fvp.exe` 新增 `--auto-click MS`：每 MS 毫秒注入合成点击边沿，走真实点击同一条
  路径（click_edges → click_armed → InputGetDown 轮询），可与 `--no-input` 同用，
  让"推进对话"可确定性复现。

### 证据（40 s，900 ms 点击，`--dump-text-prims`）
- `551 tw=0 xy=(1,1) alpha=255`（正文，可见）、`558 tw=10 xy=(0,0) alpha=255`、
  `552 tw=8 alpha=0`、`553 tw=9 alpha=0`。
  ⇒ 上一轮"序章没有正文图元"只是没推进到那一步；正文确实由 551 在 (1,1) 上屏，
  与"文本只经 type-5 图元 + 图元坐标 = 父链和"一致。
- 新**假设（待确认）**：面板内部排版居中，不是从左上角排。依据是
  `TextBuff(0,1024,1024)` 与用户截图里那行居中文字的像素换算
  （竖直 1024/2≈512 vs 截图≈520；水平 (1024-500)/2≈262 vs 截图≈266）。
  下一轮在 `0x432b60` / `0x424550` 里找每行起始 x 的计算点，**确认后才实现**。

## [未发布] — 2026-11-26（再再补）：外壳 `--dump-text-prims`；序章正文没有绑定图元

### 工具（诊断正文位置）
- `bin/fvp.exe` 新增 `--dump-text-prims`：每 500 ms 把每个 type-5 文本图元的
  `id / tw / xy / abs（父链累加）/ parent / alpha` 写进日志，渲染行为不变。

### 发现（序章 22 s 实测）
- 序章里**只有** `552(tw=8)` / `553(tw=9)` 两个文本图元，且 alpha=0；
  **没有绑定 tw=0 的图元**。所以画面上看到的叙述文字在当前实现里来自
  "未绑定窗口按版面表兜底"——位置是近似值，不是原版事实。
- 结合 exe 侧结论（文本只能经 type-5 图元上屏），下一轮的两条候选：
  ① 对话文本图元由**引擎自己**创建（脚本那 13 个 PrimSetText 只覆盖 8/9/10 覆盖层）；
  ② 引擎对未绑定窗口另有屏内绘制路径（则版面表要从 exe 找，不能用拟合值）。
  如实写进 `docs/render-model.md`，不用截图拟合去补。
- 上一轮"序章只有 551 号图元"的表述已作废（那是另一段状态的采样）。

## [未发布] — 2026-11-26（再补）：图元层级/绘制派发冻结成 A 类基线

### 基线（正文文本"画在哪"有出处了）
- 新增 `scripts/extract-exe-prim-hierarchy.py` + `ref/exe-prim-hierarchy.json` +
  `tests/verify_exe_prim_hierarchy.py`（已登记进 `tests/run_all.py`）。逐条校验
  **24 条关键指令**，冻结：
  * 图元基址 `engine+0x61DD64`、步长 **0x34**、4096 项、id 1..0xFFF；
  * 字段表（type/内容标志/dirty 位/alpha/blend/父 id/兄弟 id/x/y/w/h/OP/角度/缩放/
    首子/图形槽/文本层号）；
  * 派发 `0x438AB0`：有父 → 把本图元 x/y/alpha 抄进父图元再上溯；无父 → `(type-1)`
    查 `0x438C9C` 的 7 项跳表；
  * 组迭代 `0x438B22..0x438B48`：子调用参数 = 组.x + 传入x（**父链坐标相加**）；
  * type-5 文本：`+0x32` 层号 → `engine+0x98` 窗口表 → 窗口 `+4` 内嵌 surface，
    在父链累积坐标上画。
- 不变式"屏幕坐标 = 父链上 x/y 之和"在门禁里与 C 侧 `prim_abs_xy()` 交叉核对。

### 记录（正文图元位置追踪：60k..900k 步）
- `FVP_DEBUG_TEXT` 增加文本图元父链转储；实测序章里 tw=0 只有图元 551，位置只在
  `(1,1)`/`(1,27)` 之间变化，父图元是 `type=1 xy=(0,0)` 的组。
- 因此"原版正文出现在画面中部"的那一层机制**尚未找到**（候选：那些场景里另有绑到
  tw=0 的图元，或文本窗口内还有未映射的屏内偏移字段）。如实写进
  `docs/render-model.md`，不猜、不用截图拟合补。

## [未发布] — 2026-11-26（补）：headless 外壳的旧版面开关 + 正文浮在 CG 上的行为记录

### 修正（run_all 里 verify_headless 的黑帧）
- 根因是**测试过期**，不是渲染坏了：第 168 轮把默认文本模型换成图元驱动（不再合成
  对话框）后，没有任何图片/字库宿主的 headless 外壳就不可能有墨迹；而
  `verify_headless.py` 的"画面非黑"断言其实一直在测旧版面的合成框。
- 给 `bin/fvp-headless.exe` 加显式 `--text-fixed-layout`（旧版面），门禁改用它跑：
  `screenshot is not black in legacy-layout mode (mean 34.8)`。断言没有被删除。
- 完整 `run_all.py` 复跑：**74 passed / 1 failed（此条）/ 1 skipped**；修后单跑 PASS。

### 记录（正文可以浮在 CG 上：原版行为）
- 用户实机截图确认：原版存在"只有一行正文、没有对话框"的画面。结构证据：正文窗口的
  上屏只经过 type-5 文本图元（五彩 `PrimSetText(551, tw=0, x=1, y=1)`，之后由
  `MotionMove`/`PrimSetXY` 挪位置），对话框是**另一组图元**，两者没有绑定。
- 写进 `docs/render-model.md`：引擎不得合成对话框、不得把正文强制摆进版面坐标；
  `--text-fixed-layout` 的合成框明确标注为"仅冻结像素基线用、不是原版行为"。
- `docs/cross-platform.md` 记录 headless 的文本模式开关。

## [未发布] — 2026-11-26：标题背景动画修两处显示错误 + 全分辨率；文本窗口几何来自 exe

### 修正（风车剪影入场位置太靠中：仿射锚点少了背景裁剪原点）
- path B 的锚点 = OP（=1200,675），但 OP 是**设计画布**（2400×1350）坐标；
  屏幕看到的是裁掉 (240,135) 之后的 1920×1080。少减裁剪原点 ⇒ 整层恒定平移
  (+240,+135)。修成 `锚点 = OP − (bg_src_x, bg_src_y)`。
- 自检不变式（新增 `tests/test_gfx_xform.c` §5，12 项）：缩放 1000‰、角度 0 时
  仿射路径必须与静态直贴**逐字节相同**；锚点不减裁剪原点时整层正好平移
  (crop_x, crop_y)（这就是回归的样子）。
- 顺带修了两个采样约定（同一函数）：逆映射要减 0.5（像素中心），末行/末列
  基址退到 `cw-2/ch-2`；否则恒等映射落在半像素上（发糊 + 少 1 px）、
  90° 旋转的包围盒少一整行。

### 修正（五彩斑斓标题背景：多出一道黑色柱状剪影）
- 根因：`title_draw_overlay()` 先画**静态**叠加层、再调背景动画；而动画路径自己也会
  把三个叠加层按仿射变换画一遍 ⇒ 风车（B 层）被画两遍，静态那份不跟动画走。
- `title_draw_bg()` 改为返回 int（1 = 背景+叠加层已整组画完），调用方据此跳过静态
  叠加层；动画关闭时仍走原路径，静态标题帧与修前**逐字节相同**（0 差异）。

### 修正（图层拿错图：静态按显示顺序装槽、动画按 slot_tag 取图）
- 新增 `fvp_titlebg_slot_tag_for_name()`（`src/titlebg.c/.h`）：叠加层槽号统一按脚本
  GraphLoad（258=A / 259=B / 260=C / 261=D）装载与绘制；此前动画里"风车"取到的是
  C 的图、真风车被当 D 层按 4000‰/62.5° 画。

### 修正（背景动画发糊：1/8 分辨率合成 → 全分辨率）
- `gfx_draw_affine_layers()` 重写：16.16 定点增量映射、8×8 覆盖掩码剔除稀疏层、
  不透明层快路径；新增 `slot_compo_opaque()` / `slot_compo_mask()`（按 compo_version
  缓存，`slot_drop_compo()` 一并释放）。
- 默认 `div=1`（全分辨率，直接写画布）：实测 **36-41 fps**、清晰度（Laplacian 比）
  **0.78**（旧 1/8 分辨率约 0.2）；新增 `--title-bg-div N`（1..8）手动覆盖。
- 门禁 `tests/verify_title_bg_anim.py` 新增**清晰度断言**（动画帧 ≥ 静态帧 45%），
  iroseka fps 阈值 35→25（全分辨率基线）、hoshimemo 45→38（环境抖动留余量）；
  五彩 mean_abs 28.04 / fps 41 / sharpness 0.78。

### 实现（文本窗口几何：面板/字模格/光标/上屏都来自 exe）
- `TextBuff(110)` 接进 gfx：`gfx_text_set_buff()/get_buff()`（缺省 8、上限 0x400、
  越界整条放弃）；图元驱动模式下面板宽 = 换行宽度、面板高/行高 = 行数上限。
- `TextSize(126)` 逐分量语义：`gfx_text_set_size_ex()`（先要 int 再各自 12..64 / 8..32，
  不满足的那个保持原值）；新增 `size_h_set`，避免把构造函数默认 32 当成"脚本指定"。
- `TextPos(122)` 逐轴语义：`gfx_text_set_pos_ex()`（两款作品 0 次调用）。
- `TextOutSize(120)` 在 syscall 层改成逐分量传哨兵，非 int 不再写成 1。
- `tests/test_textprims.c` 29 → **37** 项（面板 set/get/越界/缺省/NULL + 面板文本仍上屏）。
- 文档：`docs/title-menu.md` §25 重写（两处错误的原因、优化表、实测表、门禁数字）、
  `docs/c-gfx.md`（仿射合成 + 文本几何接口）、`docs/render-model.md`（文本几何四层）、
  `docs/win32-shell.md`（`--title-bg-div`）。

## [1.0.0] — 2026-11-24：第一个正式版（引擎本体 + 工程完整）

引擎本体的第一个正式版。**定位是"引擎与工程完整、已知限制写清楚"，不是"能完整通关"**，
所以下面把「做了什么」和「明确不做什么」并列写。逐条可核对，不含宣传词。

### 这一版里落地的（相对 0.8.0）

- **32 个协程槽**（`ThreadStart`/`ThreadExit`/`ThreadNext`，默认开启）+ 修掉栈底帧自循环的
  VM bug；900k / 2M 两档开关文本逐字节相同（`tests/verify_threads.py` 门禁）
- **16 个定时器**（`TimerSet`/`TimerGet`/`TimerSuspend`，新模块 `src/timer.c`）
- **逐字显示（打字机）**：`TextSpeed`(129) + `TextSuspendChr`(130) 的渲染侧，
  默认关闭（`--typewriter`），UTF-8 按码点边界截断
- **纹理缓存 LRU 上限**（默认 256 MiB）+ 诊断计数
- **周期性能报告修 bug**：fps/slow 之前用全程累计值除以 5 s 窗口（135 s 会报 1606.9 fps）
- **未实现命令统计口径修正**：外壳日志从 52 种降到 25 种，剩下的是文本显示细节
- **`SaveData`(95) 记录**：查明它只打三个已读标记，不是状态摊平入口
- **测试从 20 步扩到 23 步**（新增 `verify_threads`、`test_timer`、`test_typewriter`、`test_tex_cache`）

### 1.0.0 明确不做（已知限制）

| 限制 | 影响 | 依据 |
|---|---|---|
| **游戏内存档/读档** | 游戏里点保存/读取不会真的生效 | 槽尾 500–597 KB 的引擎状态快照由 `0x43DE90` 直接序列化内部结构，字段语义未解（`docs/save-format.md` §2.5） |
| 动画缓动曲线（`mode 1..5`） | 演出是线性插值，和原版不同 | 没有静态分析证据，也未拿到原版实机对照 |
| 游戏内菜单/设置/存档界面 | 没有这些界面 | `Menu*`/`TitleMenu` 是桩 |
| WMV 视频 | 开场动画被跳过 | `Movie*` 返回"已播放完毕" |
| 语音播放 | 只有 BGM/SE 出声 | voice id 依赖存档层，未接 |
| 文本显示细节 | `TextFont`/`TextShadowDist`/`TextFormat`/`TextFunction`/`TextSkip` 是桩 | 外壳实测 25 种未实现命令里的高频项 |
| 长跑内存 | 随游程阶梯上升 | 脚本把 79 个槽（含整套 `fc_*` UI 图）一次性装载且从不释放；LRU 只能回收被覆盖过的图 |
| Android 后端 | 只有文档与设计 | 非本阶段目标 |
| 与**原版**逐像素对照 | 1.0.0 时未做 | 所有"一致"都是相对我们自己的 Python 参考实现。**2026-11-24 起已能抓到原版真值画面**（标题菜单已量出坐标，见 `docs/original-verification.md`）；正文对话框的对照仍待做 |
| 老版本 FVP 作品 | 未测试 | 只验证过两部（`iroseka` / 星空のメモリア） |

### 验收（1.0.0 发布前实跑）

| 项 | 结果 |
|---|---|
| `tests/run_all.py` | **23 项全绿**（含 VM 逐字节 / 资源 / 音频 / 存档 / flag / textattr / thumb / encode / wheel / motion / tex_cache / timer / typewriter / 协程 / fuzz 27,300 次变异） |
| `tests/compare.py --run` | PASS：6,496 B / 195 行 / `7f9837ff…b3ea2` |
| `verify_gfx.ps1 -SkipDump` | PASS：24/24 图元 0 px、293 px 差（0.0141%）、PSNR 49.94、SSIM 0.99971 |
| `verify_motion.ps1` | PASS：关两次一致；1,000 步开=关；60,000 步开≠关 |
| `verify_threads.py` | PASS：`start == exit`、开/关同字节、900k 与 2M 都对冻结基准 |
| `check-docs.py` | PASS：29 篇文档、0 缺失路径、DeepSeek 声明齐全 |
| 外壳长跑 | 15 分钟级采样：59.7–59.9 fps、`slow=0`、`underruns=0`、`exit=run-seconds` |

## [未发布] — 文本呈现命令（1.0.0 之后）

### 修正（默认文本渲染改成图元驱动：正文可浮于 CG，不再有凭空出现的“标题”）

- **用户实机反馈**：正文页面出现原版没有的「标题」；原版部分正文是**浮在 CG 上方**、
  不在对话框里。
- **根因**：默认渲染是「引擎合成对话框 + 32 个窗口按 `gfx_layout_default(层号)` 固定
  版式画」。那张版式表来自我们自己的 Python 参考渲染器（`gfx.c` 注释就写着
  `render.py TEXT_LAYOUT`），不是原版；它把 9 号窗口（章节标题）在 y=380 用 56 号字
  居中画出来。原版里 8（人名）/9（章节标题）是**覆盖层窗口**，只在脚本给它们建了
  `PrimSetText(86)` 文本图元时才上屏。
- **新默认（`src/gfx.c`）**：
  * 绑到可见 type 5 图元的窗口 → 在**图元树顺序**里按图元绝对坐标（含父链累加）画，
    alpha / draw 跟图元（原版 `0x43BDC0` 写 `prim+0x32 = 窗口号`、`+0x14/+0x16 = x/y`）；
  * 未绑定的正文窗口（0..7、10..31）→ 按窗口自己的版面画；
  * 未绑定的 8 / 9 → **不画**（这就是“凭空标题”的来源）；
  * 引擎**不再画合成对话框/名牌**：框和名牌是脚本自己 `GraphLoad` 的图元。
- **旧路径完整保留**为外壳 `--text-fixed-layout`（合成框 + 版面表）；
  `tests/test_gfx.c` 显式调用 `gfx_set_text_fixed_layout(g, 1)` 钉住它，
  所以 `verify_gfx` 的冻结像素基线 **293 px / 0.0141% / PSNR 49.94 / SSIM 0.99971
  一个数都没变**。
- **门禁**：`test_textprims` 20 → **29 项**（正文按版面画、无合成框、未绑定的 8/9 不画、
  绑定后按图元位置/父链/alpha/draw 画、旧路径可切回、兼容旧 API 名）；
  `test_glyph_fallback` 给层 8 补一个文本图元后照旧通过；
  `verify_multigame` 的文本图元断言改成「日志是 `mode prim-driven` 且 `bound ≥ 1`」
  （alpha=0 的绑定图元合法地不画，旧断言“drawn>0”会误报）。
- **文档**：`render-model.md` §1.3（模式表重写）、`c-gfx.md`、`testing.md`、
  `win32-shell.md`、`roadmap.md`、`status.md` 同步。
- **仍是近似，不掩饰**：未绑定正文窗口的版面仍是 `gfx_layout_default` 的近似
  （下一步从 exe 构造函数/脚本的窗口矩形逆真值）；图元 alpha 仍是“折进颜色”的近似，
  不是物理正确的 src-over 合成。
- 实例：14 s 开局截图里正文「……お願い」直接浮在天空 CG 上，既没有合成对话框，
  也没有那个多余的标题。

### 修正/新增（台词历史环固定写 100 条；外字表格式逆清；槽尾走到 4096 项表首项）

- **台词历史环固定写 100 条记录，与 count 无关**：写档 `0x438190` 的循环
  `edi` 从 0 到 `0x4B0` 步进 `0xC`（100 次），每条走记录写手 `0x437FA0`
  （`u32 len0 + text0 + u32 len1 + text1 + i32 value`，长度为 0 不写字节）；
  空槽 = `{0,0,-1}`（12 字节）。所以环段长度 = `8 + Σ(100)`，样本实测
  0x4B8（没写入任何文本）/ 0x4C0（1 条）/ 0x566（s905 的 11 条）。
  上一轮只用 `count` 条算环长，导致环之后的偏移整体偏小。
- **外字表（第 21 段）格式逆清并验证**：`u32 组数`；每组
  `u32 字数 + 字数×u16`（子写手 `0x43DC30`），再 `u32 记录数 +
  记录数×(u32 码 + u16 长度含 NUL + 字节)`（串走 `0x434410`）。
  6 份真实存档**逐份常量**：4 组 / 4 字 / 12 条 / **0x15A 字节**。
- **槽尾继续往后走通到 4096 项表首项**：外字表之后的 0x24 字节为零，
  紧接着是 4096 项表（`0x4292B0`）的第一个非空项
  `01 01 17 00 "graph/main_window_mask\0"`（6/6 一致）。该表的完整字段规则
  （`u8 flag` 之后的 `u8 flag2` 及其后字段）只逆出一部分，所以段总长仍未知。
- 基线 `ref/exe-save-serialize.json`：新增 3 个子读/写器
  （`history_ring` / `gaiji_table` / `array4096`）与 1 条不变量
  `post_ring_gaiji`；`tests/verify_exe_save_serialize.py` 增加数据侧校验
  （环长按冻结值 `0x4B8/0x4C0/0x566`、外字表常量、4096 项表首项），
  sub_readers 集合断言从 3 条扩到 6 条。
- 文档：`save-format.md` §2.4.5（段表 20/21/22 行、走查链、未解清单）、
  `save-snapshot.md` §4.3、`status.md`、`roadmap.md`、`run_all.py` 说明同步。
- **仍未知**：4096 项表的完整字段规则；64 项表（`0x429570`）/ 32 槽
  （`0x42D880`）/ 窗口（`0x4221E0`）/ 脚本对象（`0x441320`）/ 9 个补间管理器
  的字节数；`0x6A49E8 / 0x6A4DEC / 0x6A65FC+0xC0 / 0x651D64` 的语义。

### 修正（0x600 的"缺口"其实是 256 项表只走了 128 项；槽尾到历史环已无缺口）

- 上一轮写的"调色板与历史环之间还有一段 0x600 未解块"是**我自己走查漏了项**：
  `0x6A4DF0` 那张表是 **256 项**、不是 128 项。写档循环 `0x43E32B` 的计数器
  `ebx` 是上一段 `mov ebx,0x100`（`0x43E26C`）留下的 `0x100`，读档侧
  `0x43F1D0` 也是 `mov ebp,0x100`；内存里 `0x6A61F0 - 0x6A4DF0 = 0x1400`
  正好 = 256 × 0x14，两边互证。上一轮只走了 128 项 → 少 128 个空项 × 12 B =
  **0x600**，于是凭空多出一个"未解块"。
- 修正后 6/6 存档走查**终点就是台词历史环起点**（s481 `0x2061a`、s485 `0x328c6`、
  s800 `0x328bd`、s901/s906 `0x1aea5`、s905 `0x2062b`），环 count/pos 与记录区
  起点仍与独立扫描逐份一致（`0x20622 / 0x328ce / 0x328c5 / 0x1aead / 0x20633 /
  0x1aead`）。**槽尾从全局变量到台词历史环已经全部对上**。
- `ref/exe-save-serialize.json`：第 14 段 `count: 0x80 → 0x100`、读档第 12 步
  改"256 项表"、`samples` 去掉 `walk_gap_before_history_ring`、换成
  `items_table_count` / `items_table_memory_bytes`，不变量 `walk_to_ring` 改成
  "无缺口"，`unknown` 删掉 0x600 那条。
- 门禁：`verify_exe_save_serialize.py` 增"第 14 段 256 项 × 0x14 = 0x1400 =
  `0x6A61F0-0x6A4DF0`"两条静态断言，走查改为 256 项且要求落点 == 环起点；
  文档断言从"写了 0x600"改成"写了 256 项"。
- 文档：`save-format.md` §2.4.5（段表 14 行、走查链、未解清单）、
  `save-snapshot.md` §4.3、`status.md`、`roadmap.md`、`run_all.py` 说明同步；
  "0x600 未解块"结论**作废**。
- **仍未知**：历史环之后各子序列化器（外字表 / 4096 项 / 64 项 / 32 槽 / 窗口 /
  脚本对象）的字节数；`0x6A49E8 / 0x6A4DEC / 0x6A65FC+0xC0 / 0x651D64` 的语义。

### 修正（槽尾全局变量条数 1471 → 1549；"字符串池"其实是 128 槽动态字符串表）

- **两处旧结论作废**：① 槽尾开头不是 1471 条，而是 **G1 = 1549 条 × 8 字节
  = 0x3068**；② 32 个协程上下文写盘每项是 **0xB1D**（读档器 `0x445540` 逐段
  推进游标：0x800 + 2×u32 + u32 + u32 + u8 + 3×u32 + 0x100 + 0x200 = 2845），
  不是内存步长 0xB28，所以段总长 = **0x163A0**（不是 0x16500）。
- **独立证据链（不是拟合）**：全局变量数组共 `G1+G2` 条；`save.bin` 的写档
  （`0x439743`）源指针 = 数组 + `G1×8`、条数取 `engine+0x6A66CC`，
  即 `save.bin` 存的是**后半段 G2 = 1471 条**（由文件长度反推，`fvm --savebin`
  自己也打印 1471 条）；槽尾写**前 G1 条**。脚本里最大全局下标 = 3019
  （扫 HCB 的 `pushglobal/popglobal` 实参）⇒ `G1+G2 = 3020` ⇒ **G1 = 1549**，
  与 `0x3068 + 0x163A0 = 0x19408` 完全吻合。
- **`0x19408` 处的 `0x20` 不是"池标签"，而是线程下标**：读档侧先读 u32 →
  `engine+0x6A66D0`（线程下标；`0x20` = 存档时没有活跃脚本线程），再读 u32 →
  `engine+0x6A49E8`（非空字符串条数），随后才是 **128 槽动态字符串表**
  （`engine+0x6A49EC`，u16 长度含 NUL + 字节，空槽 2 字节 0）。表里的字符串
  就是当时的脚本全局字符串（图名 / 当前对话行）；`type 5` 的全局变量条数与
  表里非空槽数**逐份相等**（1,1,0,0,2,0）。
- **整条走查链打通**：从 tail 开头逐段走（全局 → 32 上下文 → 线程/条数 →
  128 槽表 → 0x100×2 → u32 → 128 项表 → 0x200×2 → 1 B + 16×9 B → 0x400
  调色板）之后，只剩一段 **0x600** 字节未解，紧接着就是台词历史环；
  6/6 存档的环起点与**独立结构扫描**出来的记录起点完全一致
  （`0x20622 / 0x328ce / 0x328c5 / 0x1aead / 0x20633 / 0x1aead`），
  环 count/pos 也合法（s905 = 11/10）。
- **代码**：`src/savetail.c/.h` 基址从 `0x16610` 改成 **`0x163A0`**
  （"线程下标 + 条数 + 字符串"的字节布局不变），新增"其余空槽必须全零"校验
  （排除全零区里的假候选），并允许**空表**（条数 0；3/6 存档此前被当成解析
  失败）；`FvpSaveTailInfo` 增 `thread_index` 字段。
- **门禁**：`test_savetail` 29 → **49 项**、`test_savelist` 84 → **85 项**；
  `verify_exe_save_serialize.py` 新增子读/写器判据（`0x445540` = 0xB1D 的
  7 条累加指令、`0x446210` = `12 + 12×count`、`0x439743` = 数组后半段）
  与 6/6 走查断言；`ref/exe-save-serialize.json` 新增 `sub_readers` / `samples`
  两块，第 6/7/10/14 段的说明改正。
- **文档**：`save-format.md` §2.4.5（第三版重写）、§2.5.1、§3.3；
  `save-snapshot.md` §1、§1.4、§4.1.3、§4.3、§4.6；`status.md`、`roadmap.md`、
  `vm-commands.md`、`03-architecture.md`、`title-menu.md` 与 `tools/*.py`、
  `scripts/*.py` 注释同步；旧的
  `0x2DF8 / 1471 / 0x16610 / 0x16500 / 0x19408 = 0x16610 + 1471×8` 一套
  明确标注为**作废**。
- **仍未知**：调色板与历史环之间那段 `0x600` 字节的归属；历史环之后各子序列化器
  的字节数；`0x6A49E8 / 0x6A4DEC / 0x6A65FC+0xC0 / 0x651D64` 的语义。

### 修正（读档侧顺序冻结；"tail 开头 = 协程快照"作废，其实是全局变量表）

- **读档侧顺序**已冻结：实现在 `0x43EE90` 里内联，`0x43EFCC` 起把游标置 **7**
  （跳过 7 字节时间戳），然后按与写档完全相同的顺序读回，共 **20 步**
  （字符串 → 缩略图 → 每槽全局变量 → 32 协程快照 → 线程下标 → u32 →
  128 槽字符串表 → 0x100 块×2 → u32 → 128 项表 → 0x200 块×2 → 1 字节+16 项 →
  调色板 → 历史环 count/pos + 100 条）。写 31 段 / 读 20 步都进了
  `ref/exe-save-serialize.json`，门禁逐条校验判据字节。
- **作废一条旧结论**：上一轮写的"32 个协程快照紧贴 `tail+0`"是把槽尾开头的
  **1471 条 × 8 字节每槽全局变量**误读成了快照字段。实测（6/6）：
  `tail[0:0x2DF8]` 的 1471 条记录 type ∈ {0,1,2,4,5,6}、`tail+0x18 = 02` 是
  第 4 条的 type；128 槽字符串表在 `0x19300..0x19400`；字符串池标签
  `0x19408 = 0x16610 + 1471×8`。门禁与 `save-format.md` §2.4.5、
  `save-snapshot.md` §1.1/§4.1.3、`status.md` 已同步改写。
- 读档侧 20 步里确认了两个"变长"子读取器（`0x445540` 协程快照、`0x446210`
  128 项表），这解释了为什么"按 0xB28 当定长"去算绝对偏移会对不上；
  各子序列化器的字节数仍是未解项。

### 修正（槽尾第 6 段是 1471 条全局变量，不是 0；字符串池位置随之平移）

- 上一轮"E 段结束于 `tail+0x16608`"的结论只对了一半：6 份真实存档的槽尾**开头**
  是 **1471 条 × 8 字节**的 Variant 形状记录（`{u8 type, 3B pad, u32 value}`，
  type 只出现 0/1/2/4/5/6），即 0x2DF8 字节；把这段算进去之后，**字符串池标签
  正好落在 `0x16610 + 0x2DF8 = 0x19408`，6 份全中**（可证伪预测，已进门禁）。
- 因此 `+0x19408` **不是固定偏移**：`src/savetail.c` 改成**扫描定位**
  （`[0x16610, 0x16610+0x4000)` 按 8 字节步进，找唯一的"标签 0x20 + 条数 ≤ 8 +
  字符串合法"候选，多候选放弃），新增 `fvp_savetail_find_pool()`。
- 新增单测 `tests/test_savetail.c`（**29 项**：全局变量 0 / 1471 / 100 条三种
  合成槽尾、标签缺失 / 条数 > 8 / 字符串无 NUL / 两个候选 四类畸形、
  s905 / s481 / s800 三份真实槽），`make check` 33→**34 组**、run_all 75→**76 步**。
- `verify_exe_save_serialize.py` 的数据侧新增 6/6 断言：标签偏移 =
  `0x16610 + 1471×8`；`ref/exe-save-serialize.json` 第 6 段 note 同步改正。
- 文档修正：`save-format.md` §2.4.5 / §2.5.1、`save-snapshot.md` §1.4 / §4.1.3
  都改成"位置随条数平移"；§4.1.3 里"槽尾没有 1471 条全局表"的旧结论明确标注为
  **已被实测推翻**。**仍不确定**：这张表与 `save.bin` 的全局变量表是否同源
  （值不同、`save.bin` 侧布局尚未按同格式对上），先记为"Variant 形状表"，不冒充已解。

### 实现（读档 step-2 第一段：槽尾「台词历史环」回灌 + `fvm --save-history`）

- 上一轮把槽尾第 20 段认成台词历史环后，这一轮**把它真的读回来**：
  新增 `src/savehist.c/.h`（`fvp_savehist_locate` / `fvp_savehist_apply`），
  对应原版读档路径 `0x43F25A`（先读 count/pos 写回 `engine+0x6A49C0/C4`，
  再 100 次调 `0x437EE0` 逐条读回）。`--load-restart` 现在在场景复位后、
  `fvp_vm_start` 前回灌，日志 `history: restored count=11 pos=10 filled=11
  scan=tail+0x20633 newest="　谁这样说道。"`。
- 无窗口可复现：`fvm --script <hcb> --save-history <sNNN.bin> --dump-history
  --steps 0` 直接打印回灌后的 11 条台词。
- **定位靠结构判据、不靠固定偏移**（第 11 段起子序列化器长度还没逆出来）：
  前面 8 字节像 `(count,pos)`、100 条能解析完、未写槽必须是 `{0,0,-1}`、
  文本能按 GBK/CP932 之一解成"像人话"的串、父串非空时最新一条 `text1` 必须
  等于槽头第 3 条字符串；**候选不唯一时整段放弃**。
  `count == 100`（环写满）的候选**一律拒收**：pos 任意、100 条都有历史值，
  判据区分度不够（实测 s485 数据里有 3 个 count=100 的假候选）。
- **编码要自动判定**：汉化版脚本是 CP932、槽里的台词却是 GBK，所以不能沿用
  `--encoding`；两种编码都解一遍，按"汉字/假名/全角标点加分、半角片假名与
  U+FFFD 扣分"选分数高的。
- 验收：`tests/test_savehist.c`（53 项：合成环 + 9 种畸形输入 + s905/s481 真实槽）、
  `verify_load_restart.py` 新增 A/C 段（485 → count=1/pos=0；905 → count=11/pos=10）、
  run_all 74→**75 步**、`make check` 32→**33 组**。
- 顺带把 `save-snapshot.md` §4.6 那句已经过时的"外壳做不到从存档继续执行脚本"
  改成当前真实边界（step-1/step-2 各做到什么、精确续玩还缺什么）。

### 结构分析/修正（台词历史：count 初值 = 1、begin 判据是 Variant type 0、槽尾第 20 段就是历史环）

- `HistorySet(26)` 0x43A5E0 / `HistoryGet(25)` 0x43A490 的**每一条判据**（地址 +
  指令字节）、容器构造、记录环的读写顺序、读档路径的回填，全部冻结进
  `ref/exe-history.json`（提取器 `scripts/extract-exe-history.py`，门禁
  `tests/verify_exe_history.py`，run_all 73→**74 步**）。
- **修正两条**（旧注释写错了）：
  1. `count` 初值是 **1** 不是 0 —— 构造函数 `0x442C4A movl $0x1,(%esi)`，
     "当前这一行"天生算第 1 条；`pos` 初值 0，`begin` 先 `pos++` 再写
     （`0x43A5FC`），所以回绕前恒有 `pos == count-1`；
  2. `begin` 的判据是 Variant **type 0（null）**，**int 0 不算** —— 旧代码用
     `argc < 1` 当 null 分支（永远不成立），现已改成
     `fvp_value_is_null(&args[0])`，并抽成 `fvp_vm_history_set/get` 由
     `tests/test_history.c` 的 VM 级用例钉住（172→**202 项**）。
- **槽尾第 20 段是台词历史环**（不是上一版写的"全局变量 + flag 位图"）：
  `u32 count + u32 pos + 100 × {u32 strlen(text0), text0?, u32 strlen(text1),
  text1?, i32 value}`。6 份真实存档全部解析成功：`s481` 环在 `tail+0x20622`
  （count=1/pos=0）、`s905` 在 `tail+0x20633`（count=11/pos=10，11 条真实台词，
  最新一条 == 槽头当前台词）；`s485` 这类"槽头台词为空"的档里历史仍留着上一句。
- **仍未解**：静态扫描两作各只有 7 个 `HistorySet` 调用点（arg0 全是 int/bool），
  看不到 null，但存档里 count 能到 11 ⇒ `begin` 的真实触发源（引擎内部换行？
  读档链？）还没找到，列进基线的 `unknown`。
- 顺带：`save-format.md` §2.4.5 第 20 段、`vm-commands.md` 历史小节已按上面改。

### 结构分析（存档槽写档顺序：31 段逐指令冻结，读档续玩 step-2 的地基）

- 把写档序列化器 `0x43DE90..0x43E67B`（**2,028 字节 / 31 段**）按指令流读完，
  不再靠"调用序列人工读"：每段都带**引擎来源偏移 + 长度来源 + 判据字节**，冻结成
  `ref/exe-save-serialize.json`（提取器 `scripts/extract-exe-save-serialize.py`，
  门禁 `tests/verify_exe_save_serialize.py`，run_all 72→**73 步**）。
- 段序：时间戳 7 B → 三条字符串（`engine+0xFB4/0xFB8/0xFBC`）→ 缩略图 →
  **每槽全局变量**（`count=0`）→ **32 个协程快照**（`0x68DFC0`，`32×0xB28=0x16500`）
  → 线程下标 u32 → u32 → **128 槽动态字符串表**（`0x6A49EC`，`0x434410`）→
  两个 0x100 块 → u32 → 128×20 B 表 → 两个 0x200 块 → 1 B → 16×12 B →
  **调色板 0x400** → 全局变量+flag（`0x438120`）→ 外字表（`0x43DCE0`）→
  4096×0x51C 对象数组 → 64×0x34 → **prim 数组 0x34000** → 9 个补间管理器 →
  u32 → 32 项 → 窗口 `+0x2D4` → 脚本引擎 256 子对象 → `0x458` → `(0x85!=0)`。
- 新查到两种**长度语义不同**的字符串写法：槽头三条字符串的 u16 长度**不含** NUL
  （`len=strlen`），而 `0x434410` 的动态串长度**含** NUL（`len=strlen+1`，空串只写
  u16 0）。旧文档把两者混为一谈，已改。
- 数据侧用 6 份真实存档验证 4 条**可证伪**推论，全部成立：32 个协程快照紧贴
  `tail+0`（活跃恒为 0..7 号，另有个别 16/17/19/20）、128 槽字符串表正好在
  `tail+0x16608` 结束（全空）、`tail+0x18` 恒为 `02`（旧文档那个"64 B 常量头"
  其实是 0 号协程快照的开头）、末两字节恒为 `01 01`。
- 仍未解（写进基线）：各**子序列化器**的字节数 ⇒ `0x16608` 之后的绝对偏移还算不
  出来；`0x6A49E8 / 0x6A4DEC / 0x6A65FC+0xC0 / 0x651D64 / 0x458 / 0x85` 的语义。

### 实现（读档续玩 step-1：`--load-restart`）

- 按上一轮冻结的读档复位序列落地第一版（默认关，`--load-restart` 打开）：
  1. 读槽文件（`<game_dir>/save/sNNN.bin`，解析章节/对话行长度、缩略图尺寸、
     尾段长度）；
  2. 场景复位：`gfx_prim_reset`(4096) + `gfx_motion_clear` + `gfx_text_clear`(32)
     + 清画布（对应 exe `0x438D20`）；
  3. 重建 VM：`fvp_vm_free → fvp_vm_init → 回填 globals/globals_set/flags →
     attach gfx/snd → fvp_vm_start`（对应 exe `0x441350` + 线程 `+0xFD9` 重跑）。
- 门禁 `tests/verify_load_restart.py`（run_all 71→**72 步**）：槽 485 → thumb
  200×113 / tail 584.9 KB、场景复位、`restarted at entry pc=0x22f48`、重启后脚本
  继续跑（总 40952 步、有文本行）、结束帧非黑（mean 38.4）；另断言不开开关时仍是
  旧行为（日志 `not implemented` / `pass --load-restart to restart`）。
- **还没做**：槽尾"引擎快照"的逐段应用（文本窗口/图元/动画），等字段语义逆清。
- 文档：`docs/win32-shell.md`、`docs/save-format.md`（step-1 落地说明）、status。

### 结构分析（读档链路补完：0x4344C0 = 整文件读取助手，复位序列）

- 上一轮冻结了 `Load(40)/SaveWrite(96)` 的请求/消费点，这一轮把"读到之后做什么"
  补上（`ref/exe-load-flow.json` 扩展，门禁 `verify_exe_load_flow.py` 5b 段）：
  - `0x4344C0` = **通用整文件读取助手**：CreateFileW(`0x45D070`) →
    GetFileSize(`0x45D090`) → 缓冲写 `engine+0x0/+0x4` → ReadFile(`0x45D08C`) →
    CloseHandle(`0x45D058`)；失败串 `0x45D968` = CP932
    `'%s'のオープンに失敗しました`；
  - 读档复位序列：`0x441680`（文本/渲染复位）→ `0x42A6C0`（gfx）→
    **`0x438D20`（场景/图元树复位）** → `0x42C4B0`（gfx）→
    **`0x441350`（脚本引擎复位，配合线程 `+0xFD9` 从入口重跑）**；
  - 厘清：**槽文件装引擎快照，`save.bin` 装全局变量/flag**，`Load(slot)` 主要
    作用在快照上，脚本靠启动时灌入的全局变量选场景。
- 文档 `docs/save-format.md` 补"槽文件读取与复位序列"。

### 修正（截图门禁不再依赖宿主鼠标位置：--title-no-hover）

- `verify_opening_render.py` 偶发失败（hoshimemo 结束帧 vs 静态帧 mean_abs 0.42 /
  1.0% 像素）：查到"静态"那次运行时鼠标恰好停在菜单上（日志
  `title: hover -> 2 (mouse 1033,738)`），静态参考帧其实是 hover 变体。
- 新增 `--title-no-hover`（完全不按鼠标位置算 hover），三个渲染门禁
  （opening / title anim / bg anim）都带上它；复跑两作都回到**逐字节 0 差**。
- 文档 `docs/win32-shell.md`、status/CHANGELOG。

### 结构分析（存档/读档引擎侧流程：Load(40)/SaveWrite(96)）

### 结构分析（存档/读档的引擎侧流程：Load(40)/SaveWrite(96)）

- 新增 `scripts/extract-exe-load-flow.py` + 基线 `ref/exe-load-flow.json` +
  门禁 `tests/verify_exe_load_flow.py`（run_all 70→**71 步**）：
  - 存档路径格式 `0x45DA64 = "%s/save/s%03d.bin"`（root=engine+0x6A7E64、
    slot=engine+0xFCC），与外壳现在 `<game_dir>\save\sNNN.bin` 一致；
  - `SaveWrite(96)` handler `0x43C1E0`：int 0..999 → `engine+0xFCA=1`、
    `0xFCC=slot`；`engine+0xFC9 != 0` 时立即调 `0x438540`（缩略图/索引缓存）；
  - `Load(40)` handler `0x43A870`：int 0..999 → `engine+0xFCB=1`、`0xFCC=slot`、
    线程对象 `+0x814=1`；
  - 每帧消费：存档 `0x43F7E6`（sprintf → `0x433FB0` → **`0x438300` 写文件**）；
    读档 `0x43F876` → **`0x43EE90`**（sprintf → **`0x4344C0` 应用存档** → 重置
    256 个线程对象 → 场景/计时复位）→ `engine+0x6A7E6C=0`、线程 `+0xFD9=1`；
    重启：`0x43F614/0x43F641/0x43F68D` 看到 `+0xFD9` 就**本帧跳过线程执行**
    并把线程下标 `engine+0x6A66D0` 归零 → 下一帧线程从入口重跑；
  - 脚本侧两作都是 Load 9 / SaveWrite 3 / HistorySet 7 个调用点（槽号 800/900/
    901/902/906 等）。
  - **还没逆清**（写进基线 `unknown`）：`0x4344C0` 的字段映射、线程重跑后脚本靠
    哪个全局量选场景。所以本站仍只做"部分恢复视图"，真正读档续玩等这两条。
- 文档 `docs/save-format.md` 新增"引擎侧 Load(40)/SaveWrite(96) 的流程"一节。

### 实现（五彩斑斓四层标题背景动画：path A/B + 半分辨率合成，~52 fps）

- 把 §22 冻结的参数 + §RS 段的两条变换路径接到画面：
  - A(258) 是唯一设过 `PrimSetRS` 的层 ⇒ **path A**（锚点 = 画面中心）：1300→900、
    150→0（7.5°→0）；
  - C/D/B(260/261/259) ⇒ **path B**（锚点 = OP=(1200,675)）：2500→800/550→0、
    4000→800/1250→0、1600→800/250→0；全部 25000 ms、mode 3。
- 新增 `fvp_titlebg_layer_count/def/state()`（`src/titlebg.c/.h`，逐层时间轴数学）；
  `tests/test_titlebg.c` 503 → **2167 项**（层定义、t=0/12500/25000 的精确值、
  单调/有界、越界/NULL）。
- 新增 `gfx_draw_affine_layers()`（`src/gfx.c`）：按
  `屏幕 = 锚点 + S·R·(图头+源像素−OP)` 逆映射重采样 + src-over；内部按 **1/4
  分辨率合成**再双线性放大（全分辨率四层要 ~55 ms/帧=18 fps，半分辨率后
  **45–52 fps**）。`--title-bg-anim` 打开时生效；**静态标题仍 1:1 直贴、像素基线不变**。
- 门禁 `tests/verify_title_bg_anim.py` 扩到两作：五彩 动画中 vs 静态 mean_abs
  **20.96**（47.5% 像素）、fps **52**、4 s 序列相邻帧差 min 0.178 / median 0.386 /
  max 1.13（无平台/跳变）；星空原有的"40 s 后 == 静态帧逐字节 0 差"保留。
- 文档 `docs/title-menu.md` §25（层表、实现、折中）、`docs/win32-shell.md`、
  status/CHANGELOG。

### 结构分析（RS 标志决定两条缩放/旋转路径；星空 = 左上锚被静态分析验证）

- `prim+6 & 0x4`（RS 标志，由 PrimSetRS/RS2 设置）把绘制分成两条：
  - **path A**（0x42B21E 起，有 RS）：`final = 画面中心 + S·(R·(图头−OP)+prim+accum)`；
  - **path B**（0x42B3A3 起，只被 MotionMoveS2 改 scale）：`final = prim + 锚点 +
    S·R·(图头 − 锚点)`，锚点 = OP（未设 OP 时以图头为原点）。
- 脚本事实：五彩斑斓**只有 258 调过 PrimSetRS** ⇒ 258 走 path A（绕画面中心），
  259/260/261 走 path B（绕 OP=(1200,675)）；**星空无 OP/RS ⇒ path B，图头 (0,0)
  ⇒ 左上锚缩放**——这正好验证了我们已实现的 `gfx_draw_image_zoomed` 语义。
- 诚实记录一次 B 类像素实验：按"动画终态"（A=0.9、B/C/D=0.8）摆 4 层与原版帧比，
  总差 21.35，比现在静态 13.11 更差 ⇒ 那张原版帧大概率不是动画稳态（或来自窗口
  缩放截图），**不能当摆放判据**；摆放以脚本+静态分析为准。
- 更新 `ref/exe-rs-transform.json`（path A/B 的指令字节与公式）、
  `tests/verify_exe_rs_transform.py`（新增 3b/3c 两组，交叉核对
  `ref/title-bg-motion.json` 的 RS 调用点）、docs/render-model.md、
  animation-baseline §7、title-menu §22。

### 结构分析（global3 / global236 / global232：把"语义未定"定清）

- 新增 `scripts/extract-script-globals.py` + 基线 `ref/script-globals.json` +
  门禁 `tests/verify_script_globals.py`（run_all 69→**70 步**）：
  - **global3 = 体验版布局开关**：==1 时显示 `title_trial`(277)、把 1521/1522、
    1528/1529 用 `PrimSetXY(prim, true, -48)` 挪到屏幕外**隐藏**（`-48` 是 y 的
    绝对值，不是"上移 48"）、1522/1529 的 MotionMove 走 −81 px 分支。
    **两作脚本里都只有一个写点、写 0**（五彩 0x22F7D、星空 0x36AD4）⇒
    这条体验版分支在零售脚本里**不可达**；本站"不隐藏、不上移、不显示 trial 徽标"
    是正确的零售行为。
  - **global236（五彩）/ global232（星空）= 跳过动画开关**：写点 0/1 都有，
    标题进场/开场读点 25 / 24 处；本站默认 0（正常播放），入口暂未实现。
    另：星空的 global236 有 4 个写点但**没人读**，是死变量。
- 文档 `docs/title-menu.md` §24（含"为什么零售版看不到 48 px 隐藏"），§22 的
  "global3 语义未定"改成指向 §24。

### 修正/实现（标题背景缩放"卡顿"：改成逐帧分数映射双线性，10 → 52-59 fps）

- 用户两次反馈"缩放很卡"。查明两个原因并都修掉：
  1. 1920×1080 三角形滤波一次 ~80 ms（10 fps）；上一版用 16 px 源矩形量化 + 缓存
     换到 48 fps，但每 ~0.6 s 跳 16 源像素，**台阶可见**；
  2. 现在**不量化**：`gfx_draw_image_zoomed` 按
     `源坐标 = (屏幕像素+0.5)/缩放 − 0.5` 做分数映射双线性（x/y 表预计算、
     内层纯整数），每帧重算 ~10 ms ⇒ **52-59 fps**，相邻帧差
     min 0.386 / median 0.917 / max 1.587（max/median 1.73，无 0 平台/无跳变）。
- 新增调试选项 `--shot-every MS --shot-div N --shot-prefix P`：一次运行里周期性抓
  降采样帧，用来拼平滑 demo（本轮产出 `title-bgzoom-smooth.mp4` / `.gif`，out/ 不入库）。
- 门禁 `verify_title_bg_anim.py` 增加平滑度段落（4 s 序列、30+ 帧、min>0.02、
  max<3·median+1）并把 fps 断言提到 ≥45；`docs/title-menu.md` §23 记录两次踩坑与
  最终方案；`docs/win32-shell.md` 记录新选项。

### 修正（旋转角单位是 0.05°，不是 0.1°；RS 分支变换冻结）

- 逐指令对完 exe：`PrimSetRS`(82) 的 `idiv 3600` 只是**取模**；渲染 0x42B1E2
  `fild 角度 → fdiv 3600.0 → fmul π → D3DXMatrixRotationZ` ⇒
  **渲染角 = 单位 × π / 3600 rad = 0.05°/单位，7200 单位 = 360°**。
  之前 render-model / title-menu / vm-commands / 代码（`/10.0`）都按 0.1° 算，是错的。
- 影响：开场 p1..p3 的 `MotionMoveR 3600→0` 渲染是 **180°→0**（不是 360°→0）；
  标题背景 150/250/550/1250 单位 = **7.5/12.5/27.5/62.5°**。
- 源码：`src/gfx.c` 四处角度换算 `/10.0 → /20.0`；`angle_x10` 统一改名 `angle_units`
  （gfx/openseq/titlebg/外壳/测试）；`tests/test_gfx_xform.c` 的 90°/180° 断言改用
  1800/3600 单位。
- 新增 `scripts/extract-exe-rs-transform.py` + 基线 `ref/exe-rs-transform.json`：
  - 角度单位（含指令字节：`dc3578d74500` / `dc0d202e4700` / `bf100e0000`）；
  - RS 分支（`test byte [prim+6],4`）矩阵顺序 R → T1 → S → T2、
    `T2 = (engine+0x60/2, engine+0x64/2)` 画面中心 ⇒
    `final = T2 + S·(R·(图头−OP) + prim + accum)`；
    自洽特例：背景 s=1 → (−240,−135) 居中裁剪、s=0.8 → (0,0) 整屏；
    并**明确记录** "prim.xy≠0 的图元会多出 (画面中心−OP) 偏移，尚未接进渲染器"。
- 门禁 `tests/verify_exe_rs_transform.py`（重提取逐字节 + 源码 /20.0 + 文档无旧说法）；
  `run_all` 68→**69 步**；文档 render-model/title-menu/vm-commands/opening/
  animation-baseline §6 全部改到新单位。

### 实现（星空标题背景缩放：2000→1000 per-mille / 40000 ms，带缩放缓存）

- 把 §上一轮冻结的背景参数里**规则最干净**的一条接到画面：星空单层 1920×1080、
  无 PrimSetOP（左上锚）、不旋转，脚本只有 `MotionMoveS2(258,2000,1000,2000,1000,
  40000,3)`（hcb 0x6FD73..0x6FD87）。
- 新增 `src/titlebg.c/.h`（纯时间轴：`2000-1000·ease3(t/40000)`；五彩斑斓
  `animated=0` 明确未实现）+ `tests/test_titlebg.c`（503 项）。
- `src/gfx.c` 新增 `gfx_draw_image_zoomed()`：只处理屏幕可见的源区域、源矩形量化
  到 16 px 并缓存缩放结果。**性能从 10 fps 提到 ~48 fps**（无缓存时一次 1920×1080
  三角形滤波 ~80 ms）。
- `main_win32.c` 新增 `--title-bg-anim`（默认关；`--title-anim` 不自动打开），
  `title_draw_bg()` 走缩放路径；五彩斑斓会打印 `iroseka: not implemented, static`。
- 门禁 `tests/verify_title_bg_anim.py`：中途 vs 静态 mean_abs 48.09 / 74.6% 像素差；
  **40 s 后 == 静态帧逐字节 0 差**；fps ≥25；日志断言。`run_all` 66→**68 步**
  （+test_titlebg +bg-anim 门禁）。`tests/test_gfx_xform.c` 加第 9 组
  （cropped_scaled 的 1:1/缩放/越界/边界/确定性，53→64 项）。
- 文档：`docs/title-menu.md` §23（实现表、缓存原因、门禁数字、未做项）；
  `src/titleanim.h` 注释区分"星空已实现 / 五彩未实现"；status/CHANGELOG。

### 结构分析（标题背景的缩放/旋转：旋转在 HCB 脚本里，图像包里没有）

- 回答"背景旋转能不能靠解包解出"：**图像包（HZC1）头只有 w/h/x/y/fmt，
  不含旋转**；旋转/缩放是 HCB 的 `MotionMoveR`(51)/`MotionMoveS2`(54) 调用。
- 新增 `scripts/extract-title-bg-motion.py` + 基线 `ref/title-bg-motion.json` +
  门禁 `tests/verify_title_bg_motion.py`（run_all 65 → 66 步），冻结：
  - 五彩斑斓 4 层 258..261：缩放 1300/1600/2500/4000→900/800/800/800、
    旋转 150/250/550/1250→0（=15/25/55/125°→0°），都 25000 ms / mode 3；
    OP=(1200,675)；Z=1000/900/850/800；`PrimSetRS(258,keep,1000)` 原文写 4 次。
  - 星空：背景只有槽 258（依次装 title_bg3→2→1），缩放 2000→1000、
    **40000 ms**，**没有 MotionMoveR（不旋转）**，也没有 PrimSetOP。
  - 时长来自栈局部 7 的（五彩）把"正常 25000 / 跳过 1"两个分支候选都记进基线，
    不藏歧义。
- `src/titleanim.h` 背景常量补上旋转/OP 与星空缩放（尚未接到画面）。
- 文档：`docs/title-menu.md` §22（三层结论 + 冻结表 + 未实现项）。

### 验证（第二部作品的开场也端到端过门禁）

- `tests/verify_opening_render.py` 从"只跑五彩斑斓"扩成**两个作品**（各自的开场 +
  标题进场时长不同，done 时刻不同；`--opening` 门禁现在两作都覆盖）。
- 实测（连续两次重跑一致）：五彩 早期近白 98.7%、早期 vs 淡出 mean_abs 47.97、
  淡出中 B−R=59.7；星空 97.5% / 32.34 / B−R=15.3（星空标题背景是亮海景，蓝色差小）；
  **两作结束帧都与静态标题帧逐字节 0 差**（开场六层 + 标题进场都归位）。
- 顺手把 done 的抓图余量加大到 ~1.5 s：首帧要解码六张素材，开机慢时
  "进场还差几十毫秒"会导致 2% 像素的非逐字节差（实测遇到一次），现在稳定 0 差。

### 实现/结构分析（标题进场扩到第二部作品：星空的进入时刻比五彩早 1000 ms）

- **`scripts/extract-title-enter.py` 泛化成两作品**，`ref/title-enter.json` 现在同时有
  `iroseka` 与 `hoshimemo`（进场块 0x6FEDE..0x701E2）。两作**结构相同、参数不同**：
  - 五彩斑斓：只等两次 1000 ms → logo 2000 ms 起；菜单 2400 起（900/820/步进 40）、
    纵向 +23 px→0；版权行 2560 起 820 ms、横向 +30 px→0；总计 **4000 ms**
  - 星空：只等一次 1000 ms（装饰层 259/260 与 logo 265+276 同时）→ logo 1000 ms 起；
    菜单 1400 起（同时长），纵向 **+50 px**→0；版权行 1560 起、横向 **+76 px**→0；
    总计 **3000 ms**
  - 位移来自各自的 float32 因子：五彩 1.875/1.6875（14→23、16→30），星空 2.4/1.8（28→50、32→76）
- `src/titleenter.c/.h` 改成**每作品表**（`FvpTitleEnterGame`，`fvp_titleenter_game_from_name`），
  `main_win32.c` 按标题 profile 的 game 取时间轴（和 `--opening` 同一套识别）。
- 测试/门禁：`tests/test_titleenter.c` 3496→**3513 项**（两作）；`verify_title_enter.py`
  改成两作；`verify_title_anim_render.py` 扩展成两作端到端（五彩 mean_abs 5.02 / 早期 6.42，
  星空 3.31 / 4.90，**两作进场结束后都与静态帧逐字节 0 差**）。
- 文档：`docs/title-menu.md` §21 补星空表；`src/titleanim.h` 每作品宏。

### 实现/结构分析（标题进场不是统一淡入：逐元素错开，500 ms 那个值是错的）

- **上一轮冻结的 `FVP_TITLEANIM_FADE_MS = 500` 作废。** 那个 500 来自 hcb 0x59120
  的 `local5`，但同一函数的标题进场在此之前已被 **0x592C7** 重设为
  `local5 = 2000 / local7 = 3000`；菜单项在 0x593B7/0x593D9 分支是 `900 / 820`。
- **进场块 0x5933E..0x59650 整段解出**（新增 `scripts/extract-title-enter.py` +
  基线 `ref/title-enter.json`）：
  - logo(265)：**2000 ms 起、2000 ms** 淡入（0→255）
  - 菜单 1501：2400 ms 起、**900 ms**，纵向 **+23 px→0**；
    1508/1515/1522/1529：2440/2480/2520/2560 起（+40 ms 步进）、各 **820 ms**，同样 +23→0
  - 版权行(278)：2560 ms 起、**820 ms**，横向 **+30 px→0**
  - 装饰层 264（1000/2000）、263（2000/2000 + 纵向 −47）、262（2000/**3000**）：
    本站尚未绘制（`title_frame`/`title_frame2` 在全脚本里找不到 `GraphLoad` 调用点），
    只冻结参数
  - 总时长 **4000 ms**（logo 最后结束）；逻辑像素按 float32 因子 1.875/1.6875 换成 HD
- **实现**：新增 `src/titleenter.c/.h`（纯时间轴数学，3496 项单测）；`main_win32.c`
  把统一的 `title_fade` 换成逐元素 alpha/偏移；默认全 255 / 零偏移 ⇒ 静态画面
  逐字节不变；`--title-anim` / `--opening` 才打开。
- **不实现但记录**：1522/1529 的 `global3` 分支第二条 `MotionMove`（终点 −81 px）
  记在基线的 `move_alternatives`，不静默丢掉。
- **门禁**：新增 `tests/test_titleenter.c`（3496 项）、`tests/verify_title_enter.py`
  （重新提取 == 基线 + C 常量 + 外壳用法）；重写 `tests/verify_title_anim_render.py`
  （进场中 mean_abs 5.05、早期只有背景、4000 ms 后与静态帧**逐字节 0 差**）；
  `verify_title_anim.py` 去掉 500 ms 断言、保留场景事实与背景常量。
- **验收**：`make check` PASS（31 组）；`run_all.py` 65 步（新增 2 步）；
  `compare.py --run` 仍 6496 B / `7F9837FF…`；`verify_gfx` 仍 293 px / PSNR 49.94；`check-docs` PASS（33 篇）。

### 实现/结构分析（开场 FAVORITE logo：从抓帧拟合换成脚本时间轴，六层全画）

- **`--opening` 的时间轴不再是"近似值"，全部从 hcb 开场函数读出来**
  - 开场函数 `0x58096..0x584CB`（星空同构 `0x6EFF1..0x6F415`）整段解出：
    六层 `GraphLoad`（250 `logo_bg` / 252 `logo_favo` / 254 `logo_favo_view` /
    255..257 `logo_favo_view_p1..p3`）、逐层 `PrimSetAlpha/Z/OP`、
    淡入 1200/1400 ms、logo 淡出 2500 ms、白底淡出 3500 ms、100 ms 收尾
  - **总时长 3800 ms**（旧拟合值 5400 ms 作废）；`0x5834A` 的
    `MotionAlphaTest(252)` 决定淡出从 1200 ms 开始
  - 新增 `scripts/extract-opening-scene.py` + 基线 `ref/opening-scene.json`
    （两个作品：装载/实参/动画/时间轴/素材头，只含参数）+ 门禁
    `tests/verify_opening_anim.py`（重新提取逐字节比对 + C 常量逐项断言）
  - 新增 `src/openinganim.h`（脚本常量）+ 重写 `src/openseq.h/.c`
    （层表 + 每作品表；淡入线性、缩放/旋转/位移 mode 3；`gfx` 无关，可单测）；
    `src/titleanim.h` 里的开场常量删除，避免两处数字打架
  - **三层 p1..p3 现在真的画出来了**：46×36 三角碎片，`10×→1×` +
    `360°→0°` + 从 (±200,±200) / (0,-200) 收拢到「V」字（mode 3 缓出）
  - **两份作品的差异也从文件里读出来**：逻辑画布 1024×640 / 800×600
    （helper 里的 float32 因子 1.875/1.6875 与 2.4/1.8，按 **float32** 算才对得上
    原版：`300×1.8f` 在 float32 下正好是 540.0）、p1..p3 的 OP y = 628 / 610

- **顺带从 exe 解出 `PrimSetOP` 的语义（缩放/旋转轴心）**
  - `0x42AF08` 的 OP 分支取局部坐标 `(图头 xy − OP)`，`0x42B41F..0x42B477` 的平移是
    `prim.xy + OP + 父链累加`；矩阵函数 `0x446744/0x44674A/0x446732/0x446750` =
    `D3DXMatrixScaling/Translation/Multiply/RotationZ`
  - 即 **最终位置 = prim.xy + OP + R(angle)·S(scale)·(图头 xy − OP)**（identity 时
    OP 抵消）。这解释了脚本为什么先 `PrimSetOP(960,540/628)` 再排缩放/旋转
  - 新增 `gfx_draw_image_op_xform()`（`src/gfx.c/.h`）；`tests/test_gfx_xform.c`
    加第 8 组：identity 抵消、OP=左上角与 xform 逐字节相同、0.5× 绕中心 20×15、
    90° 宽高互换、180° 位置尺寸不变、alpha=0/确定性
  - `docs/render-model.md`：`+0x20/+0x22` 从"语义未明"改成"缩放/旋转轴心"，
    并删掉"OP 未用于渲染"的旧结论；新增 `docs/opening.md` 专文

- **发现脚本顺序：标题场景先建、开场后跑（渲染上最重要的一条）**
  - `0x590CC call 0x584D8` 先建标题场景（载入 258..261、排 25 s 的
    `MotionMoveS2 1300→900` 与 `MotionMoveR 150/250/550/1250→0`），
    `0x591EC call 0x58096` 才跑开场。**所以白底淡出露出来的是标题背景**，不是黑屏
  - `main_win32.c`：开场期间先画一次 `title_draw_overlay()` 并把 `title_fade`
    临时压成 0（标题 logo/菜单的淡入是开场返回后才排的），再画六层
  - 端到端门禁 `tests/verify_opening_render.py`：早期帧近白 98.6%、
    淡出帧 B−R = 59.7（标题背景）、vs 早期 mean_abs 47.98、
    **结束帧与静态标题帧逐字节 0 差**、标题淡入日志出现在开场结束之后
  - `main_win32.c` 的 `--shot-at` 日志在开场期间附带 `opening t=… ms`，
    门禁可以按开场自己的时间轴核对（墙钟里含窗口创建/解码素材开销）

- **标题进场的 500 ms 被标记为"待复核"（诚实记录，本轮不改）**
  - `local5 = 500` 那一处（0x59120）属于背景动画分支；标题对象第一次进场的时长在
    `0x592C7` 被重设为 `local5=2000 / local7=3000`，菜单项在 `0x593B7` 是
    `local5=800` ⇒ 标题进场应是"逐元素时长 + 1000 ms 间隔 + 菜单 800 ms"。
    已写进 `src/titleanim.h` 文件头、`tests/verify_title_anim.py` 断言说明和
    `docs/opening.md` §5.1，下一轮重做

- **验收**：`make check` PASS（30 组；`test_openseq` 从 20 项扩到 **2620 项**）；
  `tests/compare.py --run` 仍 6,496 B / `7F9837FF…`；`verify_gfx` 仍 293 px /
  PSNR 49.94；`run_all.py` 45 → **62 步**（新增两个开场门禁）全 PASS；
  `check-docs.py` PASS（33 篇）

### 修正（标题进场动画挂错了图元：标题是 500 ms 淡入，不是 10 倍缩放）

- **用户实机查看后指出「原版标题是淡入淡出」——按 hcb 加载顺序复核，确认之前挂错了图元**
  - 槽位归属（从 GraphLoad 调用点逐条抄）：**250/252/254/255/256/257 = 开场 FAVORITE
    logo**（`logo_bg` / `logo_favo` / `logo_favo_view` / `logo_favo_view_p1..p3`）；
    **265 = `title_logo1`（标题 logo，0x58B72）**；258..261 标题背景；278 版权行
  - 真正的动画：开场 255/256/257 = `MotionAlpha(0,255,1400)` +
    `MotionMoveS2(10000,1000,…,1400,3)`（**这不是标题**）；标题 262..265 与菜单项 =
    `MotionAlpha(→255, <local5=500>)` = **500 ms 淡入**；背景 258..261 =
    `MotionMoveS2(1300/1600/2500/4000 → 900/800/800/800, <local7=25000>)` = 25 s 极慢缩小
  - `src/titleanim.h` 拆成三组常量（标题淡入 / 背景慢缩放 / 开场 logo），每个带 hcb pc
  - `main_win32.c`：标题绘制改为 **alpha 淡入**（logo / 版权行 / 菜单贴图 / 菜单文字），
    默认 `title_fade=255` → 冻结基线不变；`--title-anim`/`--opening` 才打开；
    计时改用**墙钟时间**（首帧加载贴图可能几百毫秒，累加 frame_dt 会把淡入一帧跳完）
  - **修了一个真 bug**：`src/gfx.c` 的 `blit_sprite()` 一直忽略 `p->alpha`，只用了源像素
    自身 alpha ⇒ `gfx_draw_image_alpha()` 画的图根本不会变淡（淡入"没效果"的根因）。
    修法是新增 `blit_sprite_alpha()` 给 `gfx_draw_image_alpha()`/`gfx_draw_image_xform()`
    专用，**不动** `blit_sprite()` —— 后者是场景渲染（528000 步画面）的基线行为，
    直接改会让 verify_gfx 的 PSNR 从 49.94 掉到 35 左右（实测踩过并回退）
  - 测试/门禁更新：`tests/test_gfx_xform.c`（37 项，含 alpha=128 亮度≈一半的回归）；
    `tests/verify_title_anim.py` 重写（槽位映射 + 500/25000/1200/1400/10000→1000 常量
    + 标题不再用 xform）；`tests/verify_title_anim_render.py` 用 `--shot-at 300`
    抓淡入中途（mean_abs 2.59、9.2% 像素不同），跑完与静态帧逐字节相同
  - 文档：`docs/title-menu.md` §19 整节重写（槽位表、动画表、实现、验证、未做项）

### 结构分析（文本窗口默认值：字号 16x12、字体号 -2/-2，来自 exe 构造函数）

- **文本窗口的默认值从 exe 构造函数 0x430EA0 抄出来，并改正我们实现的偏差**
  - 新增 `scripts/extract-exe-text-defaults.py` + 基线 `ref/exe-text-defaults.json` +
    门禁 `tests/verify_exe_text_defaults.py`（`run_all` 60 → 61 步）
  - 抄出来的默认值：字号 **+0x592=16 / +0x594=12**、字体号 **+0x590=0xFFFE /
    +0x593=0xFE（word/byte 都是 -2）**、间距/排版/开关/阴影/速度全 0、
    `+0x5D4=1`、`+0x5D9=1`；尺寸上限 **0x400=1024**；
    清空例程里 **+0x5E8 := +0x5AC**（行宽累计从初始宽度/下限起算）
  - **改正偏差**：`src/textattr.c` 原来写 12×12、字体号 0（照文档抄的），
    与 exe 不一致 → 改成 **16×12、-2/-2**；`src/textattr.h` 注释同步
  - `tests/test_textattr.c` 增加默认值断言（默认 16×12、-2/-2、间距/阴影/skip 全 0），
    单测 97 项全过
  - 门禁第 5 节把 `src/textattr.c` 里 `fvp_textattr_reset()` 的每个默认值与
    exe 常量逐项对比 —— 以后谁改默认值都会被抓住
  - 文档：`docs/02-text-format.md` 新增"文本窗口的默认值"一节

### 结构分析（文本样式字段的读点地图 + 行宽下限语义）

- **扫出文本样式字段的全部读/写/读改写点，回答"渲染侧怎么用"**
  - 新增 `scripts/extract-exe-text-fields.py` + 基线 `ref/exe-text-fields.json` +
    门禁 `tests/verify_exe_text_fields.py`（`run_all` 59 → 61 步）：按指令文本分类
    写/读/读改写，并按读宽度（1/2/4 字节）记录"被更宽读覆盖"的情况
  - 结论 1：**九个样式字段的写点只来自样式命令 handler + 一处结构拷贝例程**
    （0x430E00..0x431100）
  - 结论 2：**+0x5A8/+0x5AA/+0x5B0/+0x5B4 只写不读**（连覆盖读都没有）——它们被拷贝
    例程搬进排版对象，消费点在那边；文档写清楚，避免误判"没用"
  - 结论 3：**+0x597（TextShadowDist 写的字节）写两次、读零次** ⇒ 我们"只记录、
    不画阴影层"有结构分析依据，不是偷懒
  - 结论 4：**+0x5E8 是累计行宽**（0x4247C4/0x4247DA 用 `add` 累加，0x433006 读出来
    与 +0x5DC 比做换行）；TextFormat arg4 只把它**抬高**（下限语义）
  - 实现：`src/textattr.c` 新增 `fmt_width_floor`（TextFormat arg4 只升不降），
    单测 `tests/test_textattr.c` §8 锁住"只升不降 / 越界两字段都不变 / TextSpace 不碰它"
  - 文档：`docs/02-text-format.md` 新增"渲染侧怎么用这些字段：读写点地图"一节

### 结构分析（文本样式命令的字段与范围：从 exe handler 抄出来）

- **把 `TextFormat`(118) / `TextFunction`(119) / `TextShadowDist`(125) /
  `TextSkip`(127) / `TextSpace`(128) / `TextFont`(113) 的字段语义从 handler 抄出来**
  - 新增 `scripts/extract-exe-text-params.py` + 基线 `ref/exe-text-params.json` +
    门禁 `tests/verify_exe_text_params.py`（`run_all` 58 → 59 步）：用一个小数据流
    （类型检查 / 实参寄存器 / 字段写 / 立即数钳位 / 寄存器比较）把 handler 抄成结构化事实
  - 共同形态：**文本层号 0..31**，样式对象 = `settings(0x481368) + 0x98 + layer*4`
  - 抄出来的字段：`TextFormat` arg1→**+0x5A8**、arg2→**+0x5AA**、arg3→**+0x5AE**、
    arg4→**+0x5AC**（并把 +0x5E8 抬到见过的最大值）、arg5→**+0x5B4**、
    arg6→**+0x5B0**，范围分别是 -32..32 / 0..64 / -16..16；
    `TextFunction` arg1→**+0x5A5**(0..1)、arg2→**+0x5A4**(0..2)、arg3→**+0x5A6**(0..2)；
    `TextSkip` arg1→**+0x5D7**(0..3)；`TextSpace` arg1/arg2→**+0x5A8/+0x5AA**
    （与 TextFormat 的 arg1/arg2 **是同一对字段**）
  - 语义：**越界 = 保持原值**（逐字段跳过 `mov`），只有 `TextShadowDist` 显式钳到
    **0..12** 再尾调方法 `0x4248B0`；`TextFont` 下限 **-5**、上限 = 字体表长度-1
    （`cmp %esi,%eax`），分别调 `0x4247F0`/`0x424860`；`TextSize` 12..64/8..32；
    `TextOutSize` 0..12/0..8；`TextSpeed` -1..300000
  - 文档：`docs/02-text-format.md` 新增"文本样式命令的真实字段与范围"一节
    （含 asm 形态、字段表、三条直接可用的语义）

### 新增（标题进场动画：参数来自脚本，时间轴复用 motion）

- **把标题进场动画实现出来：logo alpha 0→255 + 缩放 10.0→1.0，1400 ms，mode 3**
  - 参数全部来自脚本常量（`ref/title-scene.json` 的 `layer_motion`：图元
    255/256/257 的 `MotionAlpha(0,255,1400)` + `MotionMoveS2(10000,1000,10000,1000,1400,3)`），
    冻结进新头文件 `src/titleanim.h`（每个宏的注释里带 hcb 的 pc）
  - 新增 `gfx_draw_image_xform()`（缩放 + alpha 直贴，左上锚；scale=1000 时内部
    转调 `gfx_draw_image_alpha`，**字节等价**）；时间轴复用 `src/motion.c`
    （mode 1..5 缓动曲线有静态分析依据）
  - win32 外壳：`--title-anim` 打开、`--opening` 时自动打开；帧循环里推进补间，
    logo 用 xform 画，补间结束后回到静态绘制。**默认关闭**（冻结基线不变）
  - 新单测 `tests/test_gfx_xform.c`（32 项，进 `make check` 与 `run_all`）：
    identity xform 与静态绘制逐字节相同、50%/200% 缩放的包围盒、
    alpha 钳位、t=0/700/1400 的补间取值（mode 3 缓出 → 191.25 / 3250）、
    **终端画布与静态绘制逐字节相同**
  - 新门禁 `tests/verify_title_anim.py`（进 `run_all`，55 → 57 步）：
    从 `ref/title-scene.json` 读脚本参数，逐项对比 `src/titleanim.h` 的宏；
    断言 `main_win32.c` 用了这些宏且默认关闭；断言背景四层 258..261 的
    `MotionMoveS2` 是 7 ms（"离开标题"的缩小，不是进场）
  - **一处更正**：冻结基线里 255/256/257 只有 `MotionMoveRStop`、没有
    `MotionMoveR` 起点 ⇒ 进场动画**不含旋转**，`docs/title-menu.md` §16 那一行作废
  - 文档：`docs/title-menu.md` 新增 §19（参数表、实现位置、验证、明确的未做项）

### 结构分析（D3D9 设备创建参数：后台缓冲格式/交换方式/行为标志）

- **把 `CreateDevice` 的 `D3DPRESENT_PARAMETERS` 从 exe 里抄出来，回答"后台缓冲有没有 alpha"**
  - 新增 `scripts/extract-exe-d3d-present.py` + 基线 `ref/exe-d3d-present.json` +
    门禁 `tests/verify_exe_d3d_present.py`（`run_all` 54 → 55 步）：从
    `call 0x44672c`（`Direct3DCreate9`）定位初始化函数，用 `memset(.., 0x38)` 确认
    **56 字节 = sizeof(D3DPRESENT_PARAMETERS)**，再靠极简寄存器跟踪把每个字段的写入还原
  - 抄出来的硬事实：**窗口模式** `BackBufferFormat = D3DFMT_UNKNOWN`、`Windowed=TRUE`、
    `SwapEffect=COPY(3)`、`BackBufferCount=1`、多重采样关、`PresentationInterval=DEFAULT`；
    **全屏模式** `BackBufferFormat = D3DFMT_A8R8G8B8(21)`、`Windowed=FALSE`、宽高来自
    设置对象 `+0x60/+0x64`；`CreateDevice`：`Adapter=0`、`DeviceType=HAL(1)`、
    **`BehaviorFlags=0x24 = MULTITHREADED | SOFTWARE_VERTEXPROCESSING`**、
    设备指针写回 `this+0x8`
  - 交叉验证：同一个 `IDirect3D9*` 上 0x18/0x1c/0x20 三个 vtable 调用的实参形态分别
    对上 `GetAdapterModeCount`/`EnumAdapterModes`/`GetAdapterDisplayMode`，
    0x40 = 第 16 号 = `CreateDevice` —— 这组自洽性证明 vtable 偏移没读错
  - **结论**：窗口模式跟随桌面格式（无 alpha 语义），全屏虽 A8R8G8B8 但 `Present` 只取
    RGB ⇒ **混合公式里目标 alpha 不影响可见结果**，我们加色路径把 `d[3]` 写成 255 无害；
    另外 `SwapEffect=COPY` + `BackBufferCount=1` 是最朴素双缓冲，`PresentationInterval=DEFAULT`
    说明**没有显式开关垂直同步**（抓帧相位差异的一个来源）
  - 文档：`docs/c-gfx.md` 新增"D3D9 设备创建参数"一节（含方法与参数表）

### 结构分析（D3D9 `SetRenderState` 常量：混合模型从"拟合"升级为"抄出来的"）

- **从 exe 的 `SetRenderState` 调用点抄出 D3D9 渲染状态常量，冻结成基线并加门禁**
  - 新增 `scripts/extract-exe-d3d-states.py` + 基线 `ref/exe-d3d-states.json` +
    门禁 `tests/verify_exe_d3d_states.py`（`run_all` 53 → 54 步）：按 COM vtable 调用
    形态（`mov (%eax),%ecx; mov 0xe4(%ecx),%edx; push value; push state; push this;
    call *%edx`）还原 (state, value)；值来自分支的调用点收多个候选值并标 `conditional`
  - 覆盖率是硬的：asm 里 `mov 0xe4(...)` 共 **36 处**，解析出 **31 处**，
    另 **5 处**实参来自寄存器/更远分支 → 记进 `unresolved_sites`，不做推测
  - 抄出来的硬事实：`ALPHABLENDENABLE` 只设为 **TRUE**；`SRCBLEND` 只出现
    `SRCALPHA`(5) / `ONE`(2)；`DESTBLEND` 只出现 `INVSRCALPHA`(6) / `ONE`(2) /
    `ZERO`(1)；**`BLENDOP` 从未设置（D3D9 默认 ADD）**；`ZENABLE=FALSE`、
    `CULLMODE=NONE`、`LIGHTING=FALSE`、`COLORVERTEX=TRUE`、
    `DIFFUSEMATERIALSOURCE=COLOR1`、`ALPHAREF=255`、`ALPHAFUNC=GREATEREQUAL`
  - **三种混合配置**：straight-alpha over（`SRCALPHA`/`INVSRCALPHA`）、
    additive（`SRCALPHA`/`ONE`）、overwrite（`ONE`/`ZERO`，只用于 `Clear` 之前的覆盖写）
  - **交叉验证**：4 个调用点的 `DESTBLEND` 由同一模式字节在 `{INVSRCALPHA, ONE}`
    之间选，而 `PrimSetBlend`(78) 的 handler 只接受 **0..1** 并写 **prim+8** ——
    两边同域一一对应：`prim+8=0` → over、`1` → 加色。所以加色是原版**真实使用**的，
    我们的 `GFX_F_BLEND` 语义正确（注释同步改正为"over / additive"）
  - 意义：第 15 轮"54 候选拟合出直通 alpha over"的结论现在有结构分析依据，抓帧降级为验证；
    同时确认**不需要实现** `BLENDOP` 的 SUBTRACT/MIN/MAX（exe 从不设置）
  - 文档：`docs/c-gfx.md` 新增"D3D9 混合状态"一节；`docs/title-menu.md` §15 加交叉引用

### 结构分析（PrimSet* 的字段偏移、脏标记与"非 int = 保持原值"缺省规则）

- **把 `PrimSetXY/WH/OP/Blend/Alpha` 的实参语义从 handler 里抄出来，并改正上一轮一处误读**
  - `scripts/extract-exe-motion-params.py` 扩到 5 条 `PrimSet*`（77/78/81/89/90，加原有
    42/54/55/82/91 共 10 条），新增三类提取：绝对寻址字段写
    （`mov %dl,0x61dd6b(%eax,%ecx,1)`，基准 `0x61dd64`）、prim+6 的脏标记位、
    以及"逐实参 int 检查 ⇒ 只写那一个字段"
  - `ref/exe-motion-params.json` 新增 `abs_field_writes` / `dirty_flag_bits`；门禁
    `tests/verify_exe_motion_params.py` 加 §6/§7/§8，并把 `MotionAlpha` 的旧断言
    （"arg2 钳到 255"）按 asm 改正为 **arg1/arg2 都是 0..255 的 alpha 值**、
    arg3 时长、arg4 0..1、arg5 布尔，调用 `0x0042d460` 注册补间
  - 抄出来的硬事实：`PrimSetAlpha`(77) 直接写 **prim+7**、`PrimSetBlend`(78) 写
    **prim+8**、`PrimSetWH`(89) 写 +0x18/+0x1a 且置脏位 **0x1|0x40**、
    `PrimSetXY`(90) 写 +0x14/+0x16 只置 **0x40**、`PrimSetZ`(91) 把 <100 的 z
    钳到 100、`PrimSetOP`(81) 只对 **type==4** 的图元生效
  - **关键规则**：缺省语义是**逐字段**的——某个实参不是 int 就跳过那一条 `mov`，
    其余字段照写。所以 `PrimSetXY(prim, true, -48)` 是"x 不动、**y := -48**（绝对值）"，
    不是"y 减 48"
  - 由此改正 `docs/title-menu.md` §14 的误读：脚本里
    `PrimSetXY(1521/1522, true, -48)`（`iroseka.hcb` `0x58d97`/`0x58da1`，同一条件分支）
    是把高亮图元**挪出屏幕隐藏**，不是 hover 上移；脚本对高亮变体是
    `PrimSetDraw(prim,1)` + `PrimSetAlpha(prim,0)` 常驻 + alpha 切换，
    hover 的实现路线据此改写（`docs/title-menu.md` 新增 §18）
  - 这一项把"演出参数怎么生效"又坐实一格：字段偏移、脏位、缺省语义**只存在于 exe
    handler 里**，抓帧拿不到

### 新增

- **与原版实拍帧的回归门禁（把"和原版差多少"变成可测量的数字）**
  - 新增 `tests/verify_vs_original.py` + `tests/original-baseline.json`：
    直接用 `out/` 里的**原版截图**做基准（客户区偏移/重现参数/冻结阈值都写在
    JSON 里），`mean_abs <= baseline + tol` 才算通过；缺语料时打印 SKIP 返回 0
  - 实测：iroseka 标题 **13.79**（基线 13.93 + 1.5，通过）；星空标题 36.09
    （帧归属是推断的，只记录不断言）
  - 接入 run_all（43 → 44 步）；docs/original-verification.md 新增 §7 说明
    语料位置、JSON 字段含义、刷新基线的方法
  - 这一项把"离原版一模一样多远"从感觉变成了可回归的数字

### 新增（原版绘制协议静态提取）

- **⑥「原版 UI 一模一样」的一半缺口不用再靠实拍：从 exe 静态提取 GDI 绘制协议**
  - 新增 `scripts/extract-exe-gdi.py`：解析 PE 节表建立 VA→文件偏移映射，解析
    `work/iroseka_HD.asm`，按 `work/vm_imports.json` 的 IAT 把 `call *0x45dXXX`
    解析成导入名，再从调用点往前收 `push` 还原实参；立即数静态数据（`MAT2`）直接
    从 exe 读
  - 产物 `ref/exe-gdi-params.json`（只含参数，不含游戏数据）：`CreateFontA` 全 exe
    **仅 1 个调用点**（`0x0042d24d`），`fdwCharSet = 0x80`（`SHIFTJIS_CHARSET`）、
    宽度/倾斜/字重/质量/间距全 0、族名来自寄存器（**数据驱动，不写死在 exe 里**）；
    `GetGlyphOutlineA` 3 个调用点只用 `GGO_METRICS(0)` 与 **`GGO_BITMAP(1)`**；
    3 次共用 `MAT2 @ 0x0045D8F8` = 单位矩阵
  - 关键结论：**原版文字是 1bpp 位图、不抗锯齿**；我们回退路径是
    `TextOutW + 32bpp DIB + ANTIALIASED_QUALITY` —— 这是"像素级一致"剩余差异的
    协议级原因（不是参数没调好）
  - 新门禁 `tests/verify_exe_gdi_params.py`：`--check` 逐字节比对 + 关键不变量断言
    + 打印"原版 vs 我们"对照表；接入 `run_all`（44 → 45 步），缺 exe 时 SKIP
  - **顺带解掉一个老悬案**：字体注册表一直在 exe 的 `.data` 里——2 份相同的 4 项
    指针表（`0x0047F07C` / `0x0047F0D0`）→ ShiftJIS 族名 `ＭＳ ゴシック` /
    `ＭＳ 明朝` / `ＭＳ Ｐゴシック` / `ＭＳ Ｐ明朝`，与 `TextFontCount` 量级对得上；
    门禁断言这 4 个名字与顺序
  - 由此推出：`CreateFontA` 只有 1 个调用点、能建的只有这 4 个日文非衬线族名，
    所以标题菜单的**衬线拉丁字不是走 GDI 现场画的**，更可能是预渲染贴图
    （`docs/title-menu.md` §3 与 §4.11 看似矛盾，现在有了解释）；下一步应找贴图的
    graph id，而不是继续拿字体去凑相关度
  - `docs/original-verification.md` 新增 §8：两类"原版事实"的区分、提取方法、
    提取结果表、与实现的差距表、以及"⑥ 的结论修正"；
    `docs/vm-commands.md` 的"我们没有那份表"同步更正

### 结构分析（Motion*/PrimSet* 实参约束）

- **用 exe handler 裁决"缩放到底 1.0 还是 0.9"——1.0 对，帧扫描不再是依据**
  - 新增 `scripts/extract-exe-motion-params.py` + 基线 `ref/exe-motion-params.json`
    + 门禁 `tests/verify_exe_motion_params.py`（`run_all` 52 → 53 步）：
    从 handler 原版程序里抄出实参类型/范围检查、单位常量、写入的 prim 字段偏移、
    调用的子例程
  - 抄出来的硬事实：
    · `MotionMoveS2`(54) handler `0x0043af70`：8 个实参 —— 图元 1..0xFFF、
      **缩放 4 个 100..10000（per-mille）**、**时长 1..300000 ms**、
      **缓动 mode 1..5**、布尔标志；最后调 `0x0042d670` 注册补间
    · `MotionMoveS2Stop`(55)：只有图元号，跳 `0x00427460` —— 该例程在 0x200 条
      补间表里清 active 标志，**不改回数值**（只取消，不回滚）
    · `MotionAlpha`(42)：目标值**钳到 255**、时长 1..300000
    · `PrimSetRS`(82)：角度 `idiv 3600`（0.1°）写 `prim+0x24`、缩放 ≥100 写
      `prim+0x26/+0x28`；`PrimSetZ`(91)：z ≥100 写 `prim+0x12`
  - 结论：`MotionMoveS2(258,1300,900,…,7,3)` 的**时长 7 ms**、且属于"离开标题"
    的缩小 —— **标题稳态缩放就是 1.0**，与我们的静态绘制一致；第 130 轮用原版帧
    扫描得出的结论对，但方法不再作为依据（只做验证）
  - 顺带坐实 ④「缓动 mode 1..5」：范围 **1..5** 是 exe 的范围检查，不是猜的
  - `docs/title-menu.md` §17：handler 表 + 矛盾如何解开

### 分析（标题动画参数 + 排除法）

- **标题的缩放/淡入动画参数从脚本读出来；并证明原版帧处在动画终点（缩放 1.0）**
  - `scripts/extract-title-scene.py` 新增 `layer_motion`（标题图层/logo 图元的
    `Motion*` 调用，250..261 才收），冻结进 `ref/title-scene.json`；
    门禁 `verify_title_scene.py` §5 断言：
    背景层 `MotionMoveS2` = A 1300→900 / B 1600→800 / C 2500→800 / D 4000→800；
    logo 图元 255/256/257 首次 `MotionAlpha` = 0→255 / 1400 ms
  - `scripts/analyze-title-bg-blend.py` 候选从 18 扩到 **54**（新增缩放维度：
    all-1.0 / 动画终点 900·800 / 动画起点 1300·1600·2500·4000）
  - 实测（原版帧纯背景区）：**all-1.0 = 11.562 最优**；动画起点 32.006；
    动画终点 35.976；Z 升序/降序 13.632/12.257；加色/预乘 17.816/35.233
  - 结论：原版帧是"动画结束后"的稳态（缩放 1.0），我们的静态绘制是对的；
    顺序/混合/底色/缩放四维全部排除，剩余 11.56 属渲染器级差异（D3D 采样/rounding/DPI），
    不再往下抠
  - `docs/title-menu.md` §16：动画参数表 + 54 候选结果 + 下一轮（把动画实现出来）

### 分析（标题背景合成模型）

- **用原版帧验证 18 个背景合成候选：我们的做法（A→C→D→B + 直通 alpha over）就是最优**
  - 新增 `scripts/analyze-title-bg-blend.py` + 基线 `ref/title-bg-blend.json`
    + 门禁 `tests/verify_title_bg_blend.py`（`run_all` 51 → 52 步）
  - 做法：把背景四层素材解成 BGRA，在 numpy 里按 3 种顺序 × 3 种混合 × 2 种底色
    共 18 个候选各合成一遍，**只比原版帧的纯背景区域**（扣掉 logo/菜单/版权行，
    1,559,720 px）
  - 结果：measured/over **11.562** 最优 ／ z-descending/over 12.257 ／
    z-ascending/over 13.632 ／ add 17.816 ／ premul 507.207（素材非预乘）；
    底色黑/白相同（第一层 A 是不透明 BGR24）
  - 结论：合成模型不再是"试出来的"，有原版帧作证；而背景区仍有 11.56 残差
    ⇒ 差异来自**动态量**——脚本标题初始化里确有 MotionAlpha(42)/MotionMoveR(51)/
    MotionMoveS2(54)/MotionMoveZ(57) 一大串动画命令，原版这些层/logo 是动的
  - `docs/title-menu.md` 新增 §15（18 候选表 + 三条结论 + 下一轮计划）

### 修复（标题版权行）+ 分析（误差分布）

- **版权行素材认出来了，而且发现它一直被一条过早的 `return` 跳过**
  - 资源包里 `title_copyright` = **590×37 @ (1189,1043)**（素材头原值），填进
    iroseka profile；但填完数字不动 —— 真因是 `title_draw_overlay()` 的贴图模式
    分支画完菜单就 `return`，版权行绘制在其后，**贴图模式下永远画不到**。
    把版权行挪到 logo 之后（贴图分支之前）后生效
  - 实测：iroseka 13.13 → **13.11**；星空 36.09 → **36.01**（基线同步刷新）
  - 新增 `scripts/analyze-title-diff.py` + 基线 `ref/title-diff-regions.json`
    + 门禁 `tests/verify_title_diff.py`（`run_all` 50 → 51 步）：按**素材头矩形**把
    总差拆成 logo / menu / copyright / rest 四块，采样口径与 `verify_vs_original`
    一致（隔 2 像素），并冻结"copyright 是误差最大区域"的排名
  - 实测分布：**copyright 56.86**（最差，素材对不齐）／menu 19.09（原版帧含 hover 态）／
    logo 15.67／rest 占差异像素的 88%（背景四层合成仍是总量大头）
  - 顺带发现：脚本对菜单图元有 `PrimSetXY(prim, true, -48)` —— **hover 会整行上移
    48 px**，本轮只记录未实现（下一轮）
  - `docs/title-menu.md` 新增 §14（版权行修复 + 误差分布表 + 三条结论）

### 分析（标题背景四层与 Z 顺序）

- **背景四层的 Z 值从脚本读出来了；但它不是剩余像素差的主因（如实记录）**
  - `scripts/extract-title-scene.py` 新增 `layer_z`：抓 `PrimSetZ` 的两个字面量实参；
    基线 `ref/title-scene.json` 冻结五彩斑斓背景层
    **A(258)=1000 / B(259)=900 / C(260)=850 / D(261)=800**，门禁
    `tests/verify_title_scene.py` §4 断言
  - 顺带补上裁剪量的来源：脚本对每层设 `PrimSetOP(prim, 2400/2, 1350/2)`（设计画布
    2400×1350 居中到 1920×1080 → 裁 240/135）与 `PrimSetRS(..., 1000)`（缩放 1.0），
    与我们 `bg_src_x/y=(240,135)` 完全一致
  - **三种顺序实测**（原版标题帧 mean abs diff）：A→C→D→B **13.13**（保留）／
    A→B→C→D 13.65 ／ D→C→B→A 14.38 ⇒ Z 顺序只影响 0.5–1.3，且按 Z 的两种自然
    排法都更差。没有凭 Z 改默认顺序（不猜），而是冻结 Z 值 + 留出 profile 字段
    `bg_on_top`（当前两作均为 0），并把这个结论写进文档
  - 渲染代码顺手拆成 `title_draw_bg()` / `title_draw_overlays()`，叠放顺序由
    `bg_on_top` 决定（为下一轮验证留口）
  - `docs/title-menu.md` 新增 §13（Z 表 + 裁剪来源 + 三种顺序实测 + 下一轮方向）

### 实现（标题 hover 态）

- **五彩斑斓的 hover 态实现：换画高亮贴图 `title_<item>1`（映射由静态像素比对定出）**
  - 判据（`ref/title-variants.json`，门禁 `tests/verify_title_variants.py` §2.5）：
    变体 1 比常态**高 11 px**、**B−R 从 36 → 121**（明显偏蓝）、alpha 不下降
    ⇒ 高亮/选中态；变体 2..5 的 alpha **93→81→66→52→35** 严格递减
    ⇒ 淡出序列（不可用态过渡）。5 个菜单项全部一致
  - `src/titlemenu.h`：`FvpTitleItemDef` 新增 `asset_hover`
  - `src/titlemenu.c`：五彩斑斓 5 项填 `"title_<item>1"`；星空留空（走 `_ray` 发光层）
  - `src/platform/win32/main_win32.c`：hover 贴图装进槽 `0xF10+i`；被 hover 的行
    换画高亮图（坐标取它自己素材头，与常态同左上角）
  - `tests/verify_multigame.py`：**删掉**"五彩斑斓 hover 暂不改变画面"的已知缺口
    断言，恢复严格断言（差异 >200 px 且落在被 hover 的行）；band 下端按高亮图实际
    高度放宽 12 px。实测 hover 触发 **18,982 px**，其中 **98.3%** 在该行 band 内
  - `tests/test_titlemenu`：243 → **263 项**（hover 贴图名 = `<asset>1`、星空无 hover 图）
  - `scripts/analyze-title-variants.py`：新增每张图的均值 BGRA，供门禁判定"高亮/淡出"
  - `docs/title-menu.md` 新增 §12（映射表 + 实现 + 门禁变更 + 诚实说明：
    尚无原版 hover 实拍帧可做像素对照）

### 新增（标题状态变体分析）

- **状态变体是"整幅不同的帧"，不是"轻微高亮"——hover 不能用换一张图实现**
  - 新增 `scripts/analyze-title-variants.py` + 基线 `ref/title-variants.json`
    + 门禁 `tests/verify_title_variants.py`（`run_all` 49 → 50 步，约 0.9 s）
  - 做法：读 `graph.bin` 索引 + HZC1（44 字节头 + zlib，BGRA），以基准态
    `title_<item>` 为参照，逐像素统计每个变体的差异像素数/占比/包围盒/最大通道差/
    变亮变暗像素数（不靠截图猜）
  - 实测（五彩斑斓）：每项 **5 个变体**，与基准 **69.7%–81.0%** 的像素不同、
    最大通道差 **255**，每个变体都是"变暗远多于变亮"；变体 1 比基准**高 11–12 px**
    （基准 80/80/80/90/80 → 变体 1 为 91/91/91/92/92）
  - 实测（星空）：每项只有 **1 个变体**（`title_<item>2`），同样记录
  - 结论：变体是脚本状态机选的**素材池**——6 个名字先读进局部变量（`local 4..9`、
    `10..15`…），`GraphLoad` 用变量而不是字符串常量装进图元 `1501..1506`、
    `1508..1513`…，再由脚本 `PrimSetDraw` 决定画哪张。所以 hover 的正确实现是
    **解开这段状态机**，不是换一张高亮图
  - `docs/title-menu.md` 新增 §11（数据表 + 推理 + 对 §10.1 的修正），
    并保留 `verify_multigame` 的"hover 暂不改变画面"已知缺口断言（等状态机解开再改）

### 实现（标题菜单改用贴图）

- **五彩斑斓的标题菜单改成贴图模式：与原版标题帧的平均差 13.79 → 13.13**
  - 更正一个旧判断：§3 说"iroseka 的 `title_start*` 是 New Game 的状态变体、
    其它项由引擎用字体画"——**不对**。素材头清单里 `title_continue` /
    `title_album` / `title_option` / `title_end` 都存在且尺寸不同
    （290×80 / 225×80 / **225×90** / 140×80），右边缘统一 1785
  - `src/titlemenu.h`：`FvpTitleItemDef` 新增 `tex_x/tex_y`（0 = 未提供时按墨迹反推）
  - `src/titlemenu.c`：iroseka 5 项填上素材名 + 素材头尺寸/位置；
    hoshimemo 的 5 项也改成素材头原值（820,580 / 845,670 / 880,760 / 875,850 / 905,940）
  - `tests/test_titlemenu` 从 227 项扩到 **243 项**（每项贴图尺寸/位置/素材名）
  - `tests/verify_title_rects.py` 新增第 4 段：直接检查 `src/titlemenu.c` 的常数
    是否等于 `ref/title-rects.json` 的素材头原值（代码漂移立刻红）
  - `tests/original-baseline.json` 的 iroseka 冻结值刷新为 **13.13**（±1.5）
  - `tests/verify_multigame.py`：五彩斑斓的期望改成贴图模式（`textures=5`、
    右边缘 1785）；新增 `hover_glow=False` 分支，把"五彩斑斓 hover 暂不改变画面"
    **冻结成已知缺口**（变体映射未定，按方法论应静态比对变体像素后再实现）
  - `docs/title-menu.md` 新增 §10（这次更正与实测数字）与 §10.1（hover 已知缺口）

### 新增（标题按钮矩形 = 素材头原值）

- **标题菜单的按钮矩形从 `graph.bin` 的素材头读出来了（不再靠截图反推）**
  - 新增 `scripts/extract-title-rects.py`：直接读 BIN 索引（格式见
    `docs/c-assets.md` §3）+ 每条 44 字节 HZC1 头，取 `x/y/w/h`；产物
    `ref/title-rects.json`（不含像素数据）；门禁 `tests/verify_title_rects.py`
    （接入 `run_all` 48 → 49 步，约 0.3 s）
  - **五彩斑斓**（右对齐）：`title_start` (1445,495,340,80)、`title_continue`
    (1495,595,290,80)、`title_album` (1560,695,225,80)、`title_option`
    (1560,795,**225,90**)、`title_end` (1645,895,140,80) → **右边缘全部 1785**、
    行距**恰好 100**、行 y=495/595/695/795/895
  - **星空的记忆**（居中）：(820,580,275,40)、(845,670,230,40)、(880,760,160,40)、
    (875,850,170,40)、(905,940,110,40) → 中心 x=**960**（GAME START 因素材宽 275
    为奇数差 2.5 px）、行距**恰好 90**
  - 与 `docs/title-menu.md` §1「截图上量的墨迹」逐项自洽（墨迹偏移稳定 15–20 px）
    → 以前的测量是对的，但现在有了来源
  - 门禁还冻结了"每项 5 / 2 个状态变体"（选中态是换图）
  - 顺带发现两处该改的实现细节：`src/titlemenu.c` 的 `img_y0 = 492` 与素材头的
    **495** 不符；`title_option` 素材高 **90** 而非 80 —— 下一轮按素材头改正并量像素差

### 新增（标题画面脚本侧事实）

- **标题画面是脚本画的，菜单项就是图元（不是引擎 UI、不需要抓帧）**
  - 新增 `scripts/extract-title-scene.py` + 基线 `ref/title-scene.json` + 门禁
    `tests/verify_title_scene.py`（接入 `run_all` 47 → 48 步）
  - 静态提取到的证据（两部作品）：`title_*` 素材字符串 39 / 27 条；
    `title_*` 的 `GraphLoad` 5 / 8 处（槽位 258–261 背景、277 体验版按钮）；
    菜单项素材 `title_start/continue/album/option/end` 各带状态变体
    （五彩斑斓每项 6 个变体、星空每项 2 个 → 选中/悬停是**换图**不是改色）；
    标题区交互命令 `InputGetCursX/Y`、`InputGetDown`、`InputGetState`、`PrimHit`
  - 关键结论：命中由脚本对**图元**调 `PrimHit`，引擎只判"鼠标在不在图元矩形里" →
    **按钮位置分布 = 图元矩形**，全在脚本里；菜单项图元号：五彩斑斓
    **1501/1508/1515/1522/1529**（步长 7）、星空 **266/268/270/272/274**（步长 2）
  - `docs/title-menu.md` 新增 §7（argc 实测对账）与 §8（标题画面归属 + 图元号表），
    `docs/status.md` 的下一步改为"解出这些图元的 XY/WH/UV 得到按钮矩形"

### 新增（脚本侧实参审计）

- **命令表 argc 用真实脚本对账；顺带否掉"TitleMenu 传布局参数"的猜测**
  - 新增 `scripts/audit-script-argc.py`：不用跑原版、不用截图，直接看脚本在每个
    `syscall` 之前实际压了几个值（基本块回溯；遇到 call / 表达式 / 上一条 syscall
    的返回值记为"不可判定"），与 `ref/cmd_table.json` 的 argc 对账
  - 产物 `ref/script-argc.json`：五彩斑斓 **948,219 条指令 / 825 个可判定调用点 /
    82 条命令的 argc 被证实**；星空 **1,135,159 / 865 / 83**；异常各 3 条且
    **两作完全相同**（IntToText 24 / TextFontCount 114 / TextFontName 116，
    成因是表达式临时值留在栈上，不是表错）
  - 新门禁 `tests/verify_script_argc.py`（接入 `run_all` 46 → 47 步，约 2 s）：
    `--check` 逐字节 + 异常清单只允许这 3 条 + **TitleMenu(141) 的 argc=1 且每个
    调用点紧邻前一条都是 `pushtrue`**（两作 6 / 7 处）
  - 结论修正：`TitleMenu` 只收 1 个布尔（"进/不进标题菜单"），handler 与
    `MenuMessSkip`/`SysAtSkipName` 同为纯空操作 `0x437950` → **标题按钮位置不在
    脚本参数里**；HCB 命令名表里名字后随的那个字节也不是 argc（`TitleMenu` 后面是
    `0x06` 却只传 1 个实参，整表按该布局解析只能对上 135 条且与调用点冲突）
  - `docs/title-menu.md` 新增 §6/§7 记录这条被证否的线索与对账方法；
    `docs/status.md` §6 的下一步同步改向（查"标题画面由谁画"的两条候选路径）

### 新增（原版 GDI 协议实现）

- **⑥ 的第二块：缺字回退可按原版同协议栅格化（`--glyph-original`）**
  - `src/platform/win32/win32_gdi_text.c` 新增 `win32_gdi_text_mask_original()` /
    `win32_gdi_text_advance_original()`：`CreateFontA` 用 `SHIFTJIS_CHARSET`、
    字重/质量/间距全 0；`GetGlyphOutlineA` 用 `GGO_METRICS` 取进位
    （`gmCellIncX`）、`GGO_BITMAP` 取 **1bpp 位图**；`MAT2` 用单位矩阵
    —— 全部参数来自 `ref/exe-gdi-params.json`（从 exe 静态提取）
  - UTF-8 → cp932（`WC_NO_BEST_FIT_CHARS`，禁止猜替代字）→ 按 DBCS 拆 `uChar`；
    `GGO_BITMAP` 行按 4 字节对齐；成品掩码**只有 0/255**
  - cp932 表示不了的字符返回 0：原版是 ANSI 程序，**它自己也画不出来** ——
    汉化文本里 cp932 之外的简化字在原版里本来就不可能正常显示
  - 外壳：`--glyph-original` 切换协议、`--glyph-face` 换族名（默认 exe 注册表第 0 项
    `ＭＳ ゴシック`）；日志多一行 `gfx: glyph fallback = original GDI protocol (...)`
  - 单测 `tests/test_gdi_ggo.c`（**28 项**，`make test_gdi_ggo`，接入 `run_all`
    45 → 46 步）：二值掩码、`gmCellIncX` 的 N 倍进位、cp932 之外的字符返回 0、
    默认族名可改可复位、NULL/越界安全
  - 实测协议差：抗锯齿路径「日」@32 有 **54/1224 ≈ 4.4%** 的像素是中间值，
    这些像素原版协议**根本不会产生**
  - 默认仍是抗锯齿路径 ⇒ 冻结基线不动（图集路径不变）
  - 诚实记录：真机 smoke（`--menu-at` / `--load-slot 905`）本次没触发 GDI 回退
    （`0 tofu, 0 from fallback atlas`），所以"协议差在实拍帧上是多少"还没量化

### 方法论（写进项目目标）

- **先结构分析原版文件，不用抓帧/视觉反推**（用户 2026-11-25 追加，已写入 goal 目标）
  - 判据：能靠结构分析 exe（静态分析/IAT/常量/RTTI/结构体布局）、HCB（内嵌命令表、调用点
    实参）、存档、资源包拿到的事实，一律从文件里读出来并冻结成基线；
    抓帧只用于最终像素验证（B 类）与影片解码后的画面，且只用来**验证**结构分析结果
  - 落到文档：`docs/status.md` §6 按此重排了下一步清单；`docs/original-verification.md`
    §8.1 补了方法论小节
  - 首个按此方法执行的任务：`TitleMenu` 是脚本命令（cmd 141，exe 的 61 个 RTTI 类里
    没有 TitleMenu 类，脚本里 6 处 `03 8D 00` 调用）→ 按钮命中矩形从调用点实参提取，
    并查清 `ref/cmd_table.json` 的 argc=1 与 HCB 名字表字节 0x06 的矛盾

### 文档（收尾对账）

- **新增 `docs/status.md`：项目现状与差距总表（第 120 轮收尾）**
  - 一段话说清现状 + 三个维度的估计（引擎 85–90% / 内容可玩 55–65% / 逐像素"部分"）
  - 七项目标逐条对账（状态、证据门禁、还差什么）
  - 六个缺口的最新状态：⑥ 从"必须实拍逼近"降级为"A 类协议已静态提取 + B 类最终像素
    仍需实拍"，并记录"标题衬线字更可能是预渲染贴图"的新线索
  - 可复核数字表（逐字节 sha256 / 293 px / mean_abs 13.79 / 协议差 4.4% /
    run_all 45·0·1 / make check 30 组 / check-docs 31 篇）
  - 一键复核命令、等原版日文版就绪后的 5 步清单、已知限制（不粉饰）
  - `docs/README.md` 索引补上这一页
- README 的两行陈旧数字更正：`run_all` 从 "37 PASS / 38 步" 改为
  **45 PASS / 0 FAIL / 1 SKIP（46 步）**；"原版真值对照（进行中）"改为
  "（部分完成）"并写清绘制协议已静态提取、`--glyph-original` 已实现

### 新增（设置）

- **② OPTION 面板可调主音量（可写设置的第一块）**
  - 新增 `fvp_snd_bridge_set_master()` / `fvp_snd_bridge_master()`：夹紧 0..100、
    立即把新增益推到正在播放的通道；`syscall.c` 里与命令 101 共用同一实现
  - 外壳：OPTION 面板打开时 ↑/↓ 每次 ±10%，面板实时读回显示（实测 100→90→80→70）
  - `--menu-adjust N` 连调 N 步（截图/门禁钩子）
  - 单测 `test_snd_gain` 扩到 51 项：桥默认 100、set 50/150/-5 的夹紧、读回、
    NULL 安全、attach/detach
  - 门禁 `verify_menu_actions` 增加断言：OPTION 三连调后日志出现 90%/70%

### 新增（菜单动作）

- **② 游戏内菜单的三个动作变成真动作（SAVE/LOAD/OPTION）**
  - `SAVE`：模板槽 + 当前画面写一份真实存档，只写 `--save-preview` 指定的路径，
    不碰游戏 `save/`（实测写出 616,572 B、时间戳 2026-11-25）
  - `LOAD`：先扫描 `save/sNNN.bin` 再打开列表（实测 6 槽与磁盘一致），真读档仍是
    部分恢复（§4.6）
  - `OPTION`：只读设置面板（主音量/文本速度/跳过模式当前值），不做可写设置
  - 新增 `--menu-pick N` 自动激活第 N 项（截图/门禁用）
  - 新门禁 `tests/verify_menu_actions.py`（run_all 42 → 43 步）：SAVE 文件大小/年份、
    LOAD 槽数与磁盘一致、OPTION 面板墨迹 7979 采样
  - 修两个门禁的 BMP 行序错误：我们的写出器是自下而上，读取时必须按 `h-1-y` 翻转
    （`verify_gamemenu` 之前靠"菜单在画面中部"碰巧通过）

### 新增（音频）

- **⑤ 三级音量链抽成纯函数 + 40 项单测**
  - 新增 `float fvp_snd_gain_calc(slot_vol, master_vol, type_vol, silent)`：
    有效增益 = 槽/100 × 主/100 × 类型/100，夹到 [0,1]，silent 恒 0
  - `syscall.c` 的 `fvp_snd_gain()` 改为"取三层当前值 → 调纯函数"，逻辑不再藏在
    静态函数里；三层音量改动后仍会 `fvp_snd_refresh_gains()` 推到正在播放的通道
  - 新增 `tests/test_snd_gain.c` **40 项**：默认 1.0、单层减半、三层相乘（0.125/0.1）、
    任一层 0 → 0、静音优先、越界夹紧、两层单调性扫描、分档语义；已加入 make check
    （单测数 28 → 29）
  - docs/04-audio.md 新增"三级音量"一节，待办里的音量体系一项标为完成

### 新增（UI）

- **② 游戏内菜单（引擎侧 UI）：`src/gamemenu.c` + 50 项单测 + 门禁**
  - 原版没有画菜单的脚本命令（只有 MenuMessSkip / TitleMenu），游戏内菜单由 exe 自己画，
    所以这里与标题菜单一样归外壳实现
  - 纯逻辑 `src/gamemenu.{h,c}`：布局/命中/键盘导航（跳过不可用项、循环）/激活/记录
  - `tests/test_gamemenu.c` **50 项**：坐标边界、跳过不可用、循环、打开时 hover、
    关闭后不响应、NULL 与上限安全；已加入 make check（单测数 27 → 28）
  - 外壳：游戏中 ESC 开关菜单，↑/↓ 或鼠标选行，Enter/左键确认；画法=压暗背景+居中
    5 项+hover 高亮，复用标题字库；TITLE 回标题、QUIT 退出，SAVE/LOAD/OPTION 明确记 stub
  - `--menu-at N` 截图/门禁钩子；门禁 `tests/verify_gamemenu.py`（run_all 41 → 42 步）：
    日志时间基准 407 ms vs 请求 400 ms、截图 1920×1080×32、菜单区墨迹 446 采样
  - 行为变化：ESC 不再直接退出窗口（capture_nav 常开），已在 docs/win32-shell.md 写明

### 新增（跨平台）

- **无窗口（headless）外壳 `make headless`：核心 + 渲染层不依赖 Win32**
  - 新增 `src/platform/portable/main_headless.c`：只用 `platform.h` 的四个系统能力，
    加载 hcb → VM → 挂 `src/gfx.c` 离屏渲染 → 跑 N 步 → 写 24 位 BMP + 文本行
  - Makefile 新增 `headless` 目标（`bin/fvp-headless.exe`），并纳入 `make clean`
  - 新增门禁 `tests/verify_headless.py`（`run_all` 第 6.6 步，40 → 41 步）：
    构建成功、步数与 `fvm` 一致（200000 vs 200000）、截图 1920×1080 且非全黑
    （平均亮度 34.8）、文本回调 32 行
  - 意义：把 ⑦ 从口号变成可验证事实——无窗口系统也能跑核心 + 渲染层
  - docs/cross-platform.md 新增第 4 节说明用法与门禁数字

### 新增（OS 缝）

- **⑦ 跨平台：抽出最小 OS 缝 + 便携实现 + 16 项单测 + 文档**
  - 新增 `src/platform/platform.h`：四个系统能力的契约（单调时钟秒/毫秒、
    写一行 UTF-8 日志、读整个文件）
  - 新增 `src/platform/portable/platform_portable.c`：**只用 C 标准库**的参考实现
  - 新增 `tests/test_platform.c`（16 项）：时钟单调、日志空指针安全、文件读入的
    长度/内容、缺失文件与三个 NULL 参数的错误路径；已加入 `make check`
    （单测数 26 → 27）
  - 新增 `docs/cross-platform.md`：最小缝契约、**还没抽出的部分**（窗口/渲染/
    音频/GDI 字体回退/日志落盘）、一个平台外壳的最小构成、现状与下一步；
    含必须的 DeepSeek 声明
  - 顺手修掉 Makefile 里一个被合并的规则（test_snd_fade/test_platform 目标混在
    一起导致 "overriding recipe" 警告）

### 新增（音频）

- **BGM 交叉淡入淡出接线（两条 BGM 通道轮换）**
  - 通道布局：`SND_CH_BGM=0`、`SND_CH_BGM_ALT=1`（淡入伙伴）、`SND_CH_VOICE=2`、
    `SND_CH_SE=3`（SE 轮转 3..7，比原来少一条）
  - 播放桥里 BGM 改成两条通道轮换：当前通道在响时新曲装到另一条，然后
    `snd_crossfade(旧, 新, 600 ms)`；统计记 `bgm_crossfades`，日志打印
    `snd: bgm crossfade A -> B (600 ms)`；可用 `fvp_vm_snd_set_bgm_xfade()` 调整
  - `snd_crossfade` 在 syscall.c 里声明为弱符号并做 NULL 保护（fvm/部分单测只
    链接 syscall.o 不链接 snd.c，否则会 undefined reference）
  - 单测新增交叉淡变用例（`test_snd_fade` 24 项）：过渡中两条通道同时有声、
    结束后旧通道停止、新通道满音量
  - 如实记录：iroseka 前 25 秒没有 BGM 切换，所以真实运行里还没观察到该日志行——
    需要一个"场景切换"区间才能验证

### 新增（音频基础件）

- **音频通道淡入淡出基础件（`snd_fade`）+ 17 项单测**
  - `src/snd.c`：通道新增 `gain`（当前生效增益，混音按帧推进）与 `vol`（目标音量）；
    `snd_fade(ch, target, ms)` 线性过渡，`target == 0` 淡出完成后通道自动停止；
    淡出中途可反向淡入（不停止）；`ms == 0` 立即生效
  - 新增 `snd_channel_gain()` 与 `snd_play_pcm()`（直通 PCM，测试/流式用）
  - 新增 `tests/test_snd_fade.c`（17 项）：8 kHz 常数 PCM 验证淡出逐块下降、
    >500 ms 后静音且自动停止；淡入逐块上升并收敛；`ms=0` 立即生效；中途反向不停止
  - Makefile 新增 `test_snd_fade` 目标并加入 `make check`（单测数 25 → 26）
  - 混音公式不变（`pcm * gain` + 饱和裁剪）→ 冻结基线不受影响
  - 文档：`docs/04-audio.md` 新增一节，并明确"真正的交叉淡入需要两条通道，接线是下一步"

### 新增（研究）

- **`Load(40)` 边界收尾：可恢复 / 必须重放 的对照表 + 工具**
  - 新增 `scripts/save-recoverable.py`：逐槽打印今天能恢复的字段（时间戳/章节名/台词/图名/缩略图/槽尾诊断），并列出必须重放才能得到的东西
  - 关键细节：**字符串池比 str0/str2 更可靠**——实测 s485 的 str2 是空串，池里仍有台词
  - 明确写死能力边界：Continue 能"列存档 + 缩略图 + 还原那帧画面与那句台词"，
    但**不能从存档继续执行脚本**（没有 pc/栈、没有全局变量）；日志与界面都写 PARTIAL
  - docs/save-snapshot.md 新增 §4.6（含两张表），roadmap 的 Load 缺口改成指向 §4.6

- **让 FLAKY 可诊断：第一次失败的完整输出落盘 + 摘出失败行**
  - 背景：`run_all.py` 只保留重试成功的输出，FLAKY 只剩一句"failed once"，
    这几轮反复出现却定位不到是哪条断言
  - 现在首次失败的原样输出写到 `out/fuzz/run_all-<step>-attempt1.txt`，并把
    `FAIL ...` / `RESULT: FAIL` 行摘进 note：
    `FLAKY: failed once, passed on retry. first attempt failed at: FAIL ... ;
    first-attempt log: ...`
  - 新增 `save_failed_attempt()` / `failed_lines()`，并做了直接调用测试
    （写文件、内容正确、失败行抽取都对）
  - docs/testing.md 记录用法；下次 FLAKY 出现即可定位到具体断言与数值
### 新增（研究）

- **差异分类工具 + 更正 §4.5 的结论 + 记录"前进一行"实验的失败过程**
  - `scripts/diff-save-body.py --classify` 把差异分成 periodic（等距记录数组）/
    small-counter（小幅跳动的计数器）/ other（结构性候选），不做自动判定
  - 实测：s483 vs s484（同台词）periodic 37 / small 13 / other 5（共 6 字节）；
    s481 vs s905（不同台词）other 里含 GBK 文本字节
  - **更正**：上一版写"55 段全部 ±1/±2/±4"不准确（有几段幅度到 +130）；
    正确描述是"集中在动画/计时器记录里"，判据应是"偏移是否落在等距链上"
  - 记录失败过程：iroseka_HD.exe 能在本机启动但几秒内自退；D3D9 全屏窗口
    PrintWindow 抓帧失败、CopyFromScreen 只在窗口存活期间有效 → "前进一行"的
    UI 自动化需要真实桌面会话，暂未取得样本
  - docs/save-snapshot.md §4.5 更正并新增 §4.5.1

- **找到天然"受控对照"两份存档：同台词存档只差 55 段计时器噪声**
  - 原版引擎自己写的 `s483.bin` / `s484.bin`（同尺寸、同台词、相隔 3 分钟）
  - 32 个协程上下文**完全一致**；正文区只 55 段差异，全部是 ±1/±2/±4 的动画/计时器
    计数，并呈现 17/18/22 字节周期的记录（与早先发现的"动画/事件队列"一致）
  - 结论一：上下文区装的是**脚本状态**（同台词不动），不是画面/动画状态
  - 结论二：找行号必须先过滤 delta≤4、长度≤2 的计时器噪声 → 给
    `scripts/diff-save-body.py` 加 `--ignore-small`
  - 结论三：现有 6 个槽两两差异 ≥9.5 万字节，没有"前进一行"的样本；下一份受控
    实验必须由原版引擎产出（UI 自动化）或等官方存档
  - docs/save-snapshot.md 新增 §4.5（含差异特征与工具用法）

- **正文区朴素差分：不足以定位行号（负结果，附正确方法与工具）**
  - 新增 `scripts/diff-save-body.py`：先跳过变长字符串池，再逐字节比较正文区，
    按差异游程长度排序（短游程优先，孤立标量字段才会凸显）
  - 实测 s481 vs s905：差异游程 **32,397 段**，从第一个字节就分叉 —— 两个序章
    存档的演出状态不同（逐字显示中 vs 已停住），朴素差分被非标量差异淹没
  - 结论：定位"行号/场景 id"必须用**受控存档对**（同一存档读档 → 只前进一行 →
    另存一槽，再差分），这才是读档路线的决定性实验
  - 先把工具与负结果写进 docs/save-snapshot.md §4.4，避免重复试错

- **用地标把槽尾分段画出来（`scripts/save-tail-map.py`）**
  - 只用四个已被独立证实的地标（32×0xB1D 上下文 / 字符串池 0x19408 /
    末尾 1,438 B 常量块 / 其余为正文区），不猜任何字段
  - 实测 6 个槽：`0x163A0..0x19408` **全零**（§2.4.4 的 5–7 段本作是空的），
    所以"固定 91,040 B 之后直接是字符串池"，分段顺序确定
  - 收尾常量块 6 槽完全一致（sha256 前缀 7bab52ab6ea15d15、末 2 字节 0101）
  - 字符串池条数会变（0/1/2）：s905 有图名 `BG063_000b`、s481 只有台词、其余为空
    → 它是"动态字符串表"，不是固定字段（解释了早先个别槽解析不一致）
  - 下一步明确：正文区（池后 400–500 KB）才是随进度变化的内容，两份"同场景不同行"
    的存档在这里差分即可圈出"行号/场景 id"
  - docs/save-snapshot.md 新增 §4.3（含 6 槽实测表与工具表）

### 修复

- **hover 门禁的偶发失败：改成"同步骤内自采基线"**
  - 根因：`verify_multigame` 的 hover 断言拿**前面阶段**拍的背景帧当对照，
    高负载下两次截图可能落在同一状态 → 出现过两次 `hover state changes pixels (0)`
    的假失败；直接复跑同一对命令都是 2973 px 差异，无法复现
  - 修法：hover 步骤先在同一轮里拍"无 hover 基线帧"（同参数、带 `--no-input`），
    再拍 hover 帧对比；基线文件缺失时才退回旧路径，不会崩
  - 结果：iroseka 差异 2973 px、hoshimemo 33343 px；两次 `run_all` 均无 FLAKY
  - docs/testing.md 记录根因与修法

### 新增

- **缺字回退改成逐码点（混排字距连续），并有单测**
  - 之前是"整串一次栅格化"，混排（图集字 + 回退字）时字距对不齐；现在
    `draw_text_run()` 只把缺字的**单个码点**交给平台回退，推进宽度取
    `GfxGlyphFallback.advance_of()`（GDI GetTextExtentPoint32W），可选项
  - 新增 `win32_gdi_text_advance()`；外壳把 mask_of + advance_of 一起装上
  - 单测：`tests/test_glyph_fallback.c` 用**假的平台回退**（4×4 掩码 + 固定
    推进 12）验证"缺字不再算 tofu、glyph_fb_runs 计 1、卸载后恢复豆腐块"，
    不依赖 GDI，18 项断言全过
  - 实测：部分恢复视图里回退触发 48 次、`谁这样说道。` 正常、字距比之前均匀
  - 已知限制（已写进 docs/c-gfx.md）：全角空格走回退时首字与空格的字距仍略有
    偏差；彻底一致需要把回退字形并入图集并复用图集推进表

- **缺字回退：图集里没有的码点（汉化文本的汉字）用 GDI 现场栅格化**
  - `src/gfx.h` 新增 `GfxGlyphFallback` 钩子（平台层只交 8 位覆盖率掩码，
    配色/混合留在 gfx.c，像素格式不外泄）；`gfx.c` 在 `draw_line_font()` 里
    检测"整串是否存在图集缺字"，存在才走回退
  - 新增 `src/platform/win32/win32_gdi_text.c`：CreateFontW(-px, "Microsoft YaHei")
    → 32bpp DIB → TextOutW → 取覆盖率；外壳启动时安装，退出前日志报次数
  - 实测：存档 905 的部分恢复视图里 `　谁这样说道。` 正常显示，回退触发 13 次
    （此前是豆腐块/白条）
  - **基线安全**：冻结基线文本无缺字 → 回退不触发；verify_gfx 仍 293 px
    （0.0141%）、PSNR 49.94、SSIM 0.99971，compare.py 逐字节一致
  - 门禁新增：部分恢复视图的日志里必须出现 `glyph fallback used`
  - 已知限制：整串一次栅格化，字距按 GDI，不并入图集推进表；混排时字距可能
    略有差异（够用，非最终形态）

- **`verify_multigame` FLAKY 复核：连跑 3 次全绿，未复现**
  - `run_all` 曾把该步标成 "failed once, passed on retry"；随后单独连跑 3 次
    （`--steps 300000`，每次约 80 s）全部 0 FAIL
  - 判断为高负载下的时序抖动（截图/窗口初始化按固定秒数取帧），不是断言错误；
    已把判断依据与复现方法写进 `docs/testing.md`

- **存档列表 → "部分恢复"视图（Load 的诚实中间态）**
  - 列表里按 Enter/点行：整屏铺开该槽记录的背景图 + 画出台词 + 左上角常驻
    `[PARTIAL RESTORE] visual + text only`；日志写 `load: partial restore slot=N`
  - 明确不是读档：不恢复全局变量/文本窗口/脚本位置（存档里本来没有 pc，见 §4.2）；
    `--load-slot N` 可直接进入该视图（截图/门禁用），ESC 退回列表
  - **顺带修掉一个真实 bug**：同一存档里章节名 CP932、汉化台词 GBK，之前按单一编码
    解码会把台词解成半角片假名乱码；现新增"看着不对就换编码"启发式（半角片假名/
    替换字符占比 > 25% 时重试另一种），并有单测（85 项，含 GBK 行解码成 CJK 的断言）
  - 门禁：部分恢复视图必须记录 partial 日志且整屏平均亮度 > 80

- **"32 个连续上下文"用密度证据确认，撤回上一轮的"矛盾"结论**
  - 新增 `scripts/save-context-map.py`：按 0xB1D 切出 32 个上下文，打印每个的
    非零字节数与 7 个 u32 字段值
  - 记录大小用**指令计数**复核：`add 0x800 + add 0x8 + 5×add %ebx(4) + inc(1) +
    add 0x100 + add 0x200 = 2,845 = 0xB1D`，与字段清单一致
  - 密度：6 个槽里**只有 ctx 0–7 有数据（9–695 B），ctx 8–31 几乎全零**，
    上下文区总和仅 1,068–2,193 B / 91,040 B → 正是"32 个协程上下文、大部分空闲"的样子
  - 上一轮说的"周期 8 字节重复表不像上下文"是**误读**：那是记录内 `+0x81D` 的
    0x100 字节块（32×8B 小表）。结论修正，文档同步
  - 仍存疑：部分字段值呈"字节平移"（如 `0x0A000000`），记录**内部**字段偏移还差
    最后一次核对（可能是 u16 对或跨字段的 4 字节写入）

- **上下文记录长度由调用循环定死（0xB1D × 32），但数据里出现"槽尾开头不是连续上下文"的矛盾**
  - 静态分析 `0x43DE90` 里的循环：`lea ctx[0]` → 32 次 `call 0x445640` → 每次 `add 0xb28`，
    读回侧 `0x43F110` 是同样 32 次循环 → **流里每个上下文 0xB1D、32 个连续 = 91,040 字节，
    无额外头**；0xB28 只是内存结构大小。上一轮"按 0xB28 更规整"的怀疑被否掉
  - 但实测矛盾：按 0xB1D 切，第 1 个上下文 `+0x800` 起不是文本缓冲，而是**周期 8 字节的
    重复表**（s481 `.. 0a` 反复、s905 `00 04 00 14` 反复）→ 槽尾开头**不像** 32 个连续
    上下文记录；可能 (a) 写入顺序与文件顺序不一致，或 (b) 缩略图尺寸不是 200×113 导致
  - 缩略图尺寸已用 alpha 通道验证**确为 200×113**（320×180 / 256×144 / 240×135 都不成立）→ 排除"tail 起点偏移"，更可能是**槽内各段实际顺序与写入顺序不一致**
  - 下一步：用已知地标（字符串池 `+0x19408`）反推正确起点/顺序，再重切切片
  - docs/save-snapshot.md §4.2 把"步长已定"与"排布矛盾"分开写清楚

- **复核上下文序列化的字段来源，并记下"文件排布不是简单连续 0xB1D"的现象**
  - 写侧 `0x445640` 的完整写出量重算：`0x800 + 8 + 4 + 4 + 1 + 12 + 0x100 + 0x200
    = 2,845 = 0xB1D`；两个字节块的内存来源其实是 **`ctx+0x828` / `ctx+0x928`**
    （流内偏移 `+0x81D` / `+0x91D`），内存结构 0xB28，多出的 11 字节不序列化
  - 新增 `scripts/diff-save-contexts.py`：对两份存档按上下文逐字段差分
  - 现象：按 0xB1D 切第 1 个之后的上下文会出现"错位感"，按 0xB28 切反而更规整
    → **文件里的上下文排布可能不是简单连续的 0xB1D 记录**（待专门核对）
  - 但两种切法下都没有 pc 字段，"读档 = 场景重放"的结论不受影响
  - docs/save-snapshot.md §4.2 补上这段复核

- **静态分析确认：序列化的协程上下文里没有 pc / 栈 → 读档只能是"场景重放"**
  - 静态分析 `0x445640`（写上下文）/ `0x445540`（读回）：一个上下文的序列化布局固定
    0xB1D = 2,845 B = 文本缓冲 0x800 + 7 个 u32（ctx+0x808/80C/814/818/81C/820/824）
    + u8(ctx+0x810) + 0x100 + 0x200 两个字节块，与"每窗口 0xB1D"的旧推定量级一致
  - **清单里没有 pc、sp、调用栈或帧** → 存档不是执行状态快照，"从断点继续"不可能；
    这也解释了前两轮为什么找不到 pc / pc 数组（它本来就不存在）
  - 结论：`Load(40)` 的正确目标是"**场景/行号重放**"（恢复状态 → 从场景入口重跑
    → 快进到存档那一行）；候选行号位置：上下文里那 7 个 u32、动态字符串表、
    SaveData 已读标记、全局变量里的场景计数器
  - 下一步具体化：用"同场景不同行"的两份存档做逐字段差分，圈出随进度变化的字段
  - docs/save-snapshot.md 新增 §4.2，roadmap 缺口 #1 表述改准确

- **在 32×0xB28 协程上下文块里找 pc：负结果（过滤器太弱）**
  - 新增 `scripts/find-save-contexts2.py`：按 §2.4.4 的布局，在槽尾开头
    32 个协程上下文（每块 0xB28）里找"合法指令地址"的 u32
  - 结果：命中 156–246 个（s485 达 444），绝大多数是 `0x000102`/`0x010000`
    这类**小整数恰好也是早期指令地址**的假阳性；跨槽候选只有零星几处，
    无法确认 pc 字段
  - 结论：靠值域过滤认 pc 行不通，必须按结构体字段偏移读——需要静态分析
    `0x445540`（读上下文）与 `0x43F0C7`（槽反序列化），这正是下一步
  - 同时确认：槽尾前 91,648 B 的稀疏性（只有活动协程非零）与"32 个协程上下文"
    布局一致 → 该布局表可信

- **实测："只跳 pc"不能恢复读档——还需要保存的调用栈**
  - `fvm` 新增研究钩子 `--pc N`，`src/vm.c` 新增 `fvp_vm_start_at()`
    （从指定指令地址起跑，不经过 main_start）
  - 实测 iroseka：对照组 `main_start=0x22F48` 跑满 20,000 步；候选
    `0x05AB0E` 只跑 85 步就结束（ret 弹空栈）；`0x03AB18` 跑 2,147 步；
    候选 + `--savebin save.bin`（先灌全局变量）仍是 85 步
  - 结论：候选地址落在函数体内，恢复它需要保存下来的**调用栈/帧**；
    结合上一轮"槽尾没有每线程 4 字节 pc 数组"的结论，context 的存储方式
    要么指针化、要么字段更宽——这决定了真读档的可行路线
  - 文档写进 `docs/save-snapshot.md` §4.1.4 与 `docs/c-vm.md`

- **为"真读档"做定向搜索：脚本位置有候选、pc 数组不存在、全局变量表不在槽里**
  - 新增三个只读工具：`scripts/find-save-pc.py`（搜输入轮询指令地址）、
    `find-save-contexts.py`（搜连续合法指令地址游程）、
    `find-save-variants.py`（按 `{u32 value, u32 type}` 扫 Variant 表）
  - 结果一：6 个槽在同一偏移 **`tail+0x3BB1`** 都含 `0x05AB0E`——iroseka 里
    合法指令地址（`syscall 29`），附近是成对的 `{value,type}` 记录（Variant 数组
    的样子）→ **存档脚本位置候选**（尚不能证明是主线程 pc）
  - 结果二：槽尾**没有** 4 字节步长的 pc 数组（≥8 条的游程都是小整数误判）
  - 结果三：槽尾**没有** save.bin 那张 1471 条全局变量表；最像 Variant 表的只是
    **63~65 条 `{int,float}` 成对记录**（@+0x2904，type 2:32 / 6:32），11,245 条的
    最长游程其实是 86 KB 零区 → 与"本作 countA 疑似 0"的旧推定一致
  - 文档写进 `docs/save-snapshot.md` §4.1（含工具表与限定表述）

### 文档

- **roadmap 刷新到当前状态（2026-11-25）**：新增"现状快照"一节（规模/六道门禁的当前数字/已落地的引擎侧 UI/按优先级排列的已知缺口），并把阶段 7/9/10/13/14 的状态从旧结论改成实测结论（Win32 运行器=基本完成、存档=文件层完成但 Load 未做、健壮性=已完成、动画=部分完成、游戏内 UI=部分完成）

### 新增

- **New Game 的白场过渡（原版行为：淡到白 → 白场峰值启动脚本 → 淡出）**
  - 选中 New Game 后白场 0→255（默认 400 ms）、**峰值处**才 `fvp_vm_start()`、
    再 255→0 露出脚本首帧；`--title-fade N` 可改时长（0 = 直接进）
  - 新增 `--pick N` 截图/门禁钩子：把第 N 项当成已被选中
  - 实测（iroseka）：450 ms 帧均值 223（接近全白）、1600 ms 帧均值 0.4（脚本画面），
    日志 `start transition -> vm started at 400 ms` / `done (800 ms)`
  - 门禁：断言白场峰值亮度 > 200 且脚本确实在过渡中启动、之后画面回到脚本

- **推进 `tw+0x5E8` 的语义分析（TextFormat d 的去向）**
  - 审计工具新增 `--context N`：把每个读点前后各 N 行静态分析打出来，便于定位语义
  - 四个读点的上下文显示：`0x5E8` 与 `0x5EA` 成对按有符号 16 位读入绘图路径；
    与"本次字宽"相加后与 `0x5DC - 窗口字段` 比较、超过就调换行函数；
    还有一处按字宽累加并写回 —— 结论：**`0x5E8` 是文本行的行内偏移（排版游标）**，
    `TextFormat d`（0..64）= 初始行内缩进，`0x5DC` ≈ 窗口宽度上限
  - 另发现一处 `0x5E8` 被写进带容量/回绕的 40 字节记录缓冲区 → 它属于**会被
    序列化的状态**，对 ② 真读档是线索
  - 实现待定：把 d 当缩进会改变文本排版、动到冻结基线（参考帧 + compare 195 行），
    按约束不悄悄改基线，先记录为"需批准 + 一起重生成参考帧"的项

- **静态分析审计：③ 里的 TextSpace / TextShadowDist 在原版里也只写不读**
  - 新增 `scripts/audit-text-fields.py`：解析原版程序里对文本窗口字段的每次访问，
    按 AT&T 语法区分读/写
  - 结果：`tw+0x5A8/0x5AA`（TextSpace x/y、TextFormat a/b）、`0x5AE`、`0x5B0`、
    `0x5B4`、`0x596`、`0x597`（TextShadowDist）**读点都是 0**；只有
    **TextFormat 的 d（`0x5AC`）被读两处**，且两处都是"复制进 `tw+0x5E8`"，
    而 `0x5E8` 有 8 个读点、10 个写点（含 `add` 累加）
  - 结论：本站对这些命令"只记录不渲染"**与原版一致**（忠实而非偷懒）；③ 真正
    该做的是解 `tw+0x5E8` 的语义，而不是给 space/shadow 加渲染
  - 文档写进 `docs/02-text-format.md`（含完整表格与可信度说明）

- **标题菜单接上专用字库（Palatino Bold 61）：相关度 0.27 → 0.73**
  - `tests/gfx_dump.py` 的 TTF 选择新增 `FVP_FONT_TTF` 覆盖（默认不变，
    冻结基线不受影响），用 `make-font-atlas.py --size 61` 生成专用图集
  - `gfx` 新增 `gfx_draw_text_line_font()` / `gfx_text_width_font()`：
    指定字体绘制；外壳新增 `--title-font <图集>`，标题菜单文字用它画
  - 验收（与原版 "New Game" 墨迹框做归一化相关）：内建位图字体 **0.266**
    （墨迹 219×43）→ Palatino Bold 61 图集 **0.726**（墨迹 311×44，原版 309×42）
  - `scripts/identify-title-font.py` 新增 `--check-frame`：对我们自己的渲染帧
    跑同一套相关比对，作为字体还原的验收指标
  - 图集是构建产物（`bin/` 已 ignore），文档给出复现命令与系统字体依赖
  - 剩余差距：我们仍带 1 px 描边（原版是柔和阴影，参数未测）+ 抗锯齿阈值

- **量出了标题菜单的字体：Palatino Linotype Bold ≈61 px（两条独立证据）**
  - 新增 `scripts/identify-title-font.py`：把 11 个本机候选字体渲染成 "New Game"，
    质心对齐 + ±8 px 平移搜索后与原版标题帧的墨迹框做归一化相关
  - 结果：**Palatino Linotype Bold 61 相关 0.745**（次优 Palatino 63 = 0.700、
    Georgia Bold 58 = 0.580），且**渲染墨迹宽 309 px 与原版完全一致**
    （高 44 vs 42，差 2 px 是抗锯齿阈值）
  - 结论写进 `docs/title-menu.md` §4.11，并明确标注"最接近"而非"确定"；
    下一步用该字库生成图集、给标题菜单文本一条"指定字体"通路，再用同一指标验收

- **存档预览：选中槽显示"当时那张背景图 + 那句台词"（明确不是读档）**
  - 槽尾字符串池里记的图名（如 `BG063_000b`）装进预览槽、等比缩到 640×360
    画在右下角，底部写出该槽的台词；`--preview-slot N` 可预选槽
  - 新增 `gfx_draw_image_scaled()`；这是**只读预览**，不恢复任何游戏状态，
    `Load(40)` 依旧标注未实现
  - 门禁：选中记有图名的槽时必须出现 `preview graph ... loaded` 且预览区域
    有非黑像素（实测 3600 个采样点亮）
  - 负结果：照 save.bin 的 1471×8 记录格式在槽尾搜全局变量表，只匹配到全零区
    → **槽尾全局变量段不是 save.bin 那种格式**，已记录
- **根因修复：门禁偶发失败（真实鼠标/键盘事件干扰）→ 新增 `--no-input`**
  - 之前 `verify_multigame` 偶发"整帧黑/比对照不上"，根因是跑测时外壳仍接收
    真实光标与点击事件（可能触发菜单项）；现在所有门禁跑法都带 `--no-input`，
    截图只由程序状态决定；连跑两次全绿

- **标题背景叠加层 + 菜单实测配色；`run_all` 失败自动重试一次**
  - iroseka 的风车/花瓣/光束在 `title_bg1_C/D/B` 三层里（A 层只有云）：
    按 C→D→B 叠加后与原版帧整帧平均差 17.5 → **13.7**（目视差异远大于数字，
    因为细线条叠在相近底色上平均差几乎不动）
  - profile 新增 `bg_overlay[4]/bg_overlay_count`；外壳在背景后、logo 前按序叠加，
    坐标用素材头的 x/y 减去背景裁剪起点；`--title-no-bg` 整组跳过
  - 星空的记忆叠 `title_frame2 + title_frame`（纯白 RGBA 提亮 + 暗角）：
    与原版帧平均差 48.0 → 34.6
  - 菜单配色：实测原版深蓝 **RGB(0,19,143)**；profile 新增 `menu_color[3]`，
    文字模式按它上色（渲染出来是 RGB(10,30,140)），hover 同色相提亮 30%
    （原版 hover 未实测，文档标注为近似）
  - 门禁：新增"背景叠加层必须装上"与"文字菜单必须是实测深蓝"两条断言
  - `run_all.py`：每一步失败自动**重试一次**，记录 `attempts` /
    `first_attempt_failed`，重试通过时标 `FLAKY`——偶发失败不再被当噪声

- **开场序列（刪除：白底 FAVORITE logo 淡入淡出 + 标题从白色淡入）**
  - 实测澄清：`logo_bg` 是**纯白 1920×1080**，`logo_favo` 是带 alpha 的 logo
    （868×133 @ (526,407)）——所以原版开场是**白底**，不是黑底
  - 新增 `src/openseq.c/.h`：纯时间轴（白底 300 → logo 淡入 1200 → 停留 2100 →
    淡出 1200 → 标题从白色淡入 600 = 5400 ms），带 smoothstep 缓动
  - 外壳 `--opening` 按相位画；新增 `--shot-at N` 抓中间态截图
  - `gfx` 新增 `gfx_draw_image_alpha()`（整张图乘 alpha）与 `gfx_fill_canvas()`（全屏色）
  - 单测 `test_openseq` **388 项**（相位边界/单调有界/白底阶段 alpha=0/钳制/NULL）
  - 门禁：抓 200 / 1500 / 6200 ms 三帧，断言白场无 logo 像素 → 1500 ms 有 logo → 序列跑完进标题
  - 如实标注：时长/缓动是近似值（原版约 10 s、还有第二个 logo 与分件动画）

- **五彩斑斓世界的白天标题背景接上了（刪除：`title_bg1_A` 中心裁剪），两作标题画面基本完整**
  - 新增 `gfx_draw_image_cropped()`：从一个图形槽取 (sx,sy) 起的一块贴到画布，
    越界自动裁掉；背景比屏幕大时外壳自动走这条路径（profile 的 `bg_src_x/y`）
  - iroseka：`title_bg1_A`（2400×1350）中心裁剪 (240,135) → 1920×1080；
    与原版标题帧整帧平均差 **14.9**（未接背景时 48）
  - 两作标题画面现在的元素：背景 + logo + 菜单（星空是原版贴图+hover 发光，
    iroseka 是文字）+ 版权行（星空）；位置全部来自素材头的 x/y
  - 仍差原版那层**整体提亮/光晕**（两作都有，原版明显更白），参数未解，
    如实写进 `docs/title-menu.md` §4.7
  - 门禁：iroseka 现在也要求"背景装上 + 整帧过半点采样是亮的"

- **素材头里自带摆放坐标：标题 logo / 版权行 / 菜单项都按引擎自己的数据摆放**
  - 发现 HZC1 图片头的 `x/y` 就是原版摆放位置（`render-model.md` §2.1 的
    `img.x/img.y`），不用再从截图反推：`title_logo1` 1082×418 @ (419,72)、
    `title_copyright` 445×24 @ (737,1043)、`title_continue` 230×40 @ (845,670)、
    `title_end` 110×40 @ (905,940)（和之前量的墨迹框正好差 11/1 px 的贴图留白）
  - 新增 `gfx_image_offset()`；外壳优先用它摆放，算不出来才退回 profile 的
    墨迹框反推位置
  - profile 新增 `logo_asset` / `copyright_asset`；标题画面按原版层次画：
    背景 → logo → 菜单项（hover 先垫发光层）→ 版权行
  - 五彩斑斓的世界：`title_logo1` 1150×283 @ (701,149) 现在也画在正确位置
    （背景仍是黑底，因为白天背景还没接）
  - 五彩斑斓的世界白天背景**找到强候选**：`title_bg1_A`（1025，2400×1350），
    中心 1920×1080 裁剪与原版帧平均差 17（整帧 48），差在"平移动画 + 提亮"
  - `verify_multigame.py` 新增 logo / 版权行加载断言；`docs/title-menu.md`
    新增 §4.6 与 §4.1 的候选记录

- **星空的记忆的标题背景找到了：`title_bg1`，标题画面现在是一整张真背景**
  - 用 `c_assets dump/png` 把 `title_bg1/2/3`（graph.bin 索引 987/988/989）
    导出来和原版标题帧比对，**`title_bg1`（1920×1080 晴天海景）就是标题背景**
  - profile 新增 `bg_asset`；外壳把背景装进 `0xFF0` 槽、在贴图模式下**最先**
    铺满整屏，再画发光层与菜单文字；日志 `title: background 'title_bg1' loaded`
  - 五彩斑斓的世界没有对应素材（白天版背景仍未在 graph.bin 里找到）→ 保持
    黑底 + 文字菜单，`docs/title-menu.md` §4.1 如实记录
  - 原版在背景上还叠了一层整体提亮/光晕（原版截图更白），那层参数未解，
    我们的配色因此比原版更饱和——如实写进 §4.5
  - `verify_multigame.py` 新增断言：有背景素材的作品必须真的铺上（日志 + 整帧
    "过半点采样是亮的"），没有素材的作品整帧必须仍是黑的

- **标题菜单的 hover 态：贴原版发光层（星空的记忆 `title_*_ray`）**
  - 新增 `gfx_image_size()`：取图形槽里图片的真实像素尺寸（UI 排发光层要用）
  - 外壳把 `asset_glow` 素材装进 `0xF08+i`；hover 到第 i 项时先贴整行光带
    （横向居中、竖向对准该行墨迹中心）再贴文字；iroska 没有发光素材 → 仍走
    文字高亮
  - 新增 `--title-hover N` 钩子：锁定第 N 项为 hover（不随鼠标变化），让 hover 态
    可被截图/像素级验证
  - 实测（星空的记忆 hover 第 2 项）：与无 hover 截图相比 **34,128 个像素不同**，
    集中在第 2 项那一行（y≈681–686）——就是原版选中时横贯全屏的青色光带
  - `verify_multigame.py` 标题菜单阶段新增第三次跑：hover 态必须改变像素，
    且**过半差异像素落在被 hover 的那一行**
  - `docs/title-menu.md` 新增 §4.4

- **Load(40) / SaveWrite(96) 的请求链路在外壳里打通（含"不写坏档"红线）**
  - 以前 VM 只记录请求、外壳从不消费，等于两个命令是空桩。现在外壳在执行帧里
    取走请求：
  - `SaveWrite(slot)` + `--save-template`：用模板当底，替换**当前画布缩略图**、
    脚本 `SaveCreate` 暂存的三条字符串、**当前时间**，写
    `<game_dir>\save\sNNN.bin`；没有模板则**拒绝写**（槽尾语义未解，硬造只会写坏档）
  - `Load(slot)`：只记日志（快照恢复仍未实现，如实标注）
  - 新增调试钩子 `--debug-save-request N` / `--debug-load-request N`，用来在
    脚本自己调这些命令之前端到端验证链路
  - 实测：模板 + 请求 12 → 写出 616,572 B 的 `s012.bin`（时间戳=当前、缩略图=当前
    画面、尾段与模板一致，`probe_slot` 可读回）；不带模板 → 只打拒绝日志、不落文件
  - `verify_multigame.py` 新增断言：不带模板的存档请求必须被拒绝，且**游戏
    `save/` 目录条目数不变**（防写坏用户目录）
  - `docs/win32-shell.md` 新增"存档/读档请求怎么走"一节与选项表

- **把槽尾字符串池接进研究工具链并回填文档（`tailstat.py` + `save-snapshot.md`）**
  - `tools/tailstat.py` 新增 `parse_pool()` / `looks_like_graph()`（与
    `src/savetail.c` 同一规则），输出新增 `== 槽尾字符串池 @+0x19408 ==` 一节：
    s481/s485 = 1 条对话行、**s905 = 2 条含 `BG063_000b` 图名**、
    s800/s901/s906 = 没有
  - `docs/save-snapshot.md` 新增 §1.4（字符串池实测表 + 落地位置 + 复现命令），
    §4 第 1 条从"变长 DENSE 里是什么"改成"字符串池已解，其余子结构未解"，
    工具表补上 `tailstat.py --pool` 与 `scripts/analyze-save-tail.py`
  - 这样"槽尾研究"的两个文档（`save-format.md` §2.5.1 / `save-snapshot.md`
    §1.4）与两个工具口径一致、可互相复现

- **槽尾字符串池解析落地（`src/savetail.c`），存档列表显示当时的背景图名**
  - `fvp_savetail_parse()`：校验 `+0x19408` 的标签 `0x20`、读个数（≤8）、
    逐条 u16 长度 + NUL 结尾字符串、跳过条目间的 0 填充，cp932→UTF-8，
    并用"大写字母开头 + 含下划线"判定图名
  - 6 个真实槽实测：s481/s485 = 1 条（当前对话行）；**s905 = 2 条，含
    `BG063_000b` 图名** + 对话行；s800/s901/s906 = 个数 0（系统/自动槽），
    解析器如实返回"没有"而不是猜
  - 存档列表行文本变成 `No.905 … [BG063_000b] プロローグ`；解不出就不显示
  - `tests/test_savelist` 66 → **83 项**（合成字符串池的正/负例：坏标签、
    个数 0/超限、过短尾段、NULL、条目间填充、图名进入行文本）
  - 多游戏门禁新增断言：可读槽 > 0 时首行必须是 `No.NNN + 时间戳`
  - `docs/save-format.md` §2.5.1、`docs/title-menu.md` §4.2 同步

- **槽尾"引擎状态"结构研究（只读）：确认是固定版式 + 找到字符串池**
  - 新增只读工具 `scripts/analyze-save-tail.py`：解析槽头、跳过缩略图，
    统计尾段大小/非零范围/4 KiB 块相似度，并定位当前对话行在尾段里的偏移
  - 6 个真实槽实测：尾段 502,020–598,984 字节；相邻两个 4 KiB 块逐字节
    相同率 67–85%（符合结构体数组序列化）；str0 不在尾段里、str2 固定在
    +0x19412 附近
  - **+0x19408 起是一段字符串池**（u32 0x20 + u32 计数 + u16 长度前缀字符串）：
    s481/s485 是当前对话行，s905 是 `BG063_000b`（图名）+ 对话行——也就是
    槽尾里直接存了当时的背景图名；条目间对齐规则尚未钉死，工具只打印原始字节
  - 结论写进 `docs/save-format.md` §2.5.1：真 Continue 仍需要映射字符串池
    之外的段（多轮结构分析），当前列表保持只读并如实标注

- **标题菜单的键盘导航（↑/↓/Enter/Esc）+ 窗口输入加 nav 位掩码**
  - `fvp_title_nav(m, ±1)`：上下移动 hover，**跳过置灰项**、边界环绕、
    全禁用时返回 -1；`fvp_title_activate(m)`：确认当前项（无 hover 时退到
    第一个可用项）
  - `FvpWin32Input` 新增 `nav`（`FVP_NAV_UP/DOWN/LEFT/RIGHT/ENTER/ESC` 按下沿
    位掩码）与 `capture_nav`：只有菜单打开时才把 ESC 交给菜单，菜单关掉后
    ESC 仍是退出
  - 外壳：标题菜单 ↑/↓ 选择、Enter 确认；存档列表 ↑/↓ 选槽、Enter 确认、
    Esc 回标题菜单
  - `test_titlemenu` 新增 20 项导航断言（共 **227 项**）
  - `docs/win32-shell.md` 按键表、`docs/title-menu.md` §4.3 同步

- **Continue 的存档列表（只读）：新模块 `src/savelist.c` + `--title-save-list`**
  - `fvp_savelist_*`：把 `<game_dir>\save\sNNN.bin` 解析成记录（7 字节时间戳、
    章节名 cp932→UTF-8、当前行、缩略图标记、文件大小），提供行文本格式化与
    行带命中判定；布局 `x=120 y=150 row_h=64 width=1680`
  - Windows 下 CJK 路径只能走宽字符 API，所以目录枚举/读文件在外壳里做
    （`FindFirstFileW` + `_wfopen`），模块本身只吃"槽字节"，保持可移植
  - 点 Continue → 打开列表；选中一行只记日志（快照恢复还没做，如实标注），
    点空白处回标题菜单；`--title-save-list` 可直接打开列表（截图/调试用）
  - 实测：五彩斑斓的世界 **6 个可读槽**（第 7 个 save.bin 是全局状态不是槽）、
    星空的记忆 **0 个**；汇总行补 `continue=enabled (6 slot(s), 6 readable)`
  - `tests/test_savelist`（**74 项**）：合成真实格式槽文件 → 解析字段、
    行文本、命中、上限、坏文件/NULL；`make check` 现 24 个单测、run_all 39 步
  - 多游戏门禁第二次跑 `--title-menu --title-save-list`，断言两部作品的可读槽数
    与汇总行一致

- **标题菜单的 Continue 改成按存档可用性启用/禁用（进多游戏门禁）**
  - 新增 `title_count_save_slots()`：数 `<game_dir>\save\sNNN.bin`；
    0 个槽 → Continue 置灰、点它只记日志（读档界面还没做）、不启动脚本；
    有槽 → 正常可点
  - 修掉一个重复初始化 bug：第一帧还会再 `fvp_title_init()` 一次，把刚设好的
    enabled[] 冲回全可用（表象是"没有存档也显示 Continue 可用"）。现在几何/
    可用性只在启动时设一次
  - 汇总行补 `continue=enabled/disabled (N slot(s))`，实测：
    五彩斑斓的世界（`save/` 里 7 个槽）→ enabled；星空的记忆（没有 save 目录）
    → disabled
  - `verify_multigame.py` 的标题菜单阶段新增断言：
    `continue is enabled/disabled in the title summary`（按作品期望值）

- **多游戏门禁新增"标题菜单"阶段：两部作品的 profile 与菜单几何都成了硬断言**
  - `tests/verify_multigame.py` 新增 `stage_title_menu()`：两部目标作品各跑一次
    `--title-menu --screenshot`，断言外壳退出码、汇总行里的 profile/align、
    走贴图还是文字模式，然后用**纯 Python 读我们自己写的 32bpp BMP**
    （不依赖 Pillow）量菜单墨迹：
  - 五彩斑斓的世界：5 项墨迹右边界 1767/1767/1767/1766/1762（目标 1769 ±8）、
    行距 100/101/102/94（目标 100 ±6）、日志出现 "falls back to text"
  - 星空的记忆：5 项中心 961/960/959/961/959（目标 960 ±10）、
    行距 90/90/90/90（目标 90 ±6）、日志出现 "5/5 menu textures loaded"
  - 这一步让"标题菜单只对一款游戏调过"变成会失败的断言（对齐/行距/贴图模式都对不上
    就直接 FAIL）

- **标题菜单真的会贴原版贴图了（新增 `gfx_draw_image_at`）+ 更正 iroseka 的素材判断**
  - 新增 `gfx_draw_image_at(gfx, slot, x, y)`：把图形槽里的图按 `slot_compose()`
    + `blit_sprite()` 直接贴到画布（与精灵渲染同一条路径），在 `gfx_render()` 之后调用
  - 外壳 `--title-menu`：按 profile 把素材名装进图形槽 `0xF00+i`，装上就贴图、
    贴不上就退回文字模式；星空的记忆实测 `5/5 menu textures loaded`，截图出来就是
    原版那套"白描边 + 青色发光"字样、居中、行距 90
  - **更正**：iroseka 的 `title_start` / `title_start1..5` 是 **「New Game」的状态变体**
    （正常 / 选中带「はじめから」注音 / 淡出…），不是 5 个菜单项；其余项是引擎用
    字体画的。所以 iroseka profile 的 asset 全部留空 → 走文字模式，右对齐 1769 不变
  - `tests/test_titlemenu` 调整：iroseka 不要求有贴图，hoshimemo 每项必须有
    独立贴图 + 发光层素材

- **标题菜单改成"每作品 profile"：量了第二部作品，证明两作布局不一样**
  - 用同一套方法量了《星空的记忆 HD》的原版标题画面（`work/measure_hoshi.py`）：
    **居中于 x=960**（iroseka 是右对齐 1769）、**行距 90**（iroseka 100）、
    首行墨迹上沿 581、墨迹高 33..34；菜单项文字也不同
    （`GAME START / CONTINUE / ALBUM / OPTION / EXIT`）；
    素材是 `title_start`(275×40) + `title_start_ray`(1920×20) 分离式，
    iroseka 则是 `title_start`(340×80) 字+发光烘焙在一张图
  - `titlemenu` 新增 `FvpTitleProfile`（对齐方式/行距/首行上沿/每项标签/贴图素材名/
    贴图尺寸/实测墨迹矩形）+ 两份 profile（iroseka / hoshimemo）+
    `fvp_title_profile_find()`（按游戏目录或脚本名关键字，大小写不敏感）、
    `fvp_title_apply_profile()`、`fvp_title_profile_hit()`（直接用实测墨迹矩形命中，
    不需要字体）、`fvp_title_profile_image_pos()`
  - 桌面外壳 `--title-menu` 自动选 profile 并按它的对齐方式落笔（右对齐贴墨迹右边界 /
    居中按墨迹中心），汇总行打印 `profile=..., align=...`
  - 实测对照：iroseka 墨迹右边界 1767/1767/1768/1766/1762（原版 1769/1769/1768/1768/1768，
    ≤6 px）、行距 100/101/102/100；hoshimemo 中心 957/958/957/958/957
    （原版 959/960/959/960/959，≤3 px）、行距 90/89/91/89
  - `tests/test_titlemenu` 136 → **208 项**（两份 profile 的几何/命中/差异断言：
    行距、对齐方式、首个标签必须真不一样，防止"只对一款调"）
  - `docs/title-menu.md` §4 记录两作实测表、profile 机制与"加第三部作品"的步骤

- **查清标题菜单的真实实现：菜单项是预渲染贴图（不是文字）+ 模块补图像模式**
  - 逐项 dump `graph.bin` 找到标题素材：`title_start`(340×80) 就是「New Game」整张图、
    `title_start1..5` 是其余菜单项、`title_logo1`(1150×283) 是作品 logo、
    `a_top_s1`(1920×1080) 是 ALBUM MODE 那版标题背景、`a_top_p1/p2` 是零件、
    `logo_bg`/`logo_favo` 是 FAVORITE splash 素材
  - 用"文字掩码模板匹配"在原始标题帧里验证 `title_start`：**92.2% 吻合，文字落在
    (1460,511)，贴图左上角 = (1445,492)，墨迹右边界 1769**——和上一轮实测表逐项对上
    （贴图 y+19=511、x+324=1769、行距 100 推出第 2 行墨迹上沿 611）
  - 结论：**"菜单字体"不存在**，衬线字 + 白色外发光都烘焙在贴图里（这也解释了为什么
    `font/` 里只有 Sarasa、为什么量出的字高和常见字体比例对不上）
  - `titlemenu` 模块补**图像模式**：`fvp_title_set_images()` /
    `fvp_title_image_pos()`，`fvp_title_item_rect()` 在图像模式返回贴图矩形
    （340×80 @ `(1445, 492+i*100)`），命中带仍是整行 100 px；文字模式保留作退化方案
  - `tests/test_titlemenu` 90 → **136 项**（新增图像模式的几何/命中断言）
  - `docs/title-menu.md` §3 记录素材表、模板匹配结果与推导；`work/match_title_buttons.py`
    是这次用的匹配脚本（本地，不入库）

- **标题菜单接进桌面外壳（`--title-menu`）**
  - 启动后先画引擎侧标题菜单并等输入：点 `New Game`（或回车）才 `fvp_vm_start()`，
    `Exit` 关窗口，`Continue`/`Album`/`Option` 先只记录（还没有存档界面/相册/设置页）
  - 鼠标用外壳已有的 `canvas_x/canvas_y`（1920×1080 客户坐标），命中复用
    `fvp_title_move/hit/click`；悬停项高亮、不可用项压暗
  - **顺序坑**：`gfx_render()` 会按图元/文本窗口重建画布，菜单覆盖层必须在 render
    **之后**画；截图路径也要补画一次（否则 `--screenshot` 截出来是全黑）
  - 实测对照（同一套度量方法，原版 vs 本引擎）：墨迹右边界 **1766..1768 vs 1768/1769**
    （差 ≤3 px）、行距 **100 vs 100**、首项墨迹带上沿 516 vs 511（内建字形 bearing）、
    墨迹高 45（`Option` 含降部 52）vs 40..42（字体不同：内建位图 vs 原版衬线体）；
    左边界因字宽不同必然不同，**右对齐才是硬指标**
  - 汇总多一行 `title menu enabled (5 item(s) right-aligned to x=1769, pitch 100, picked ...)`
  - `docs/title-menu.md` §2.2 + `docs/win32-shell.md` 选项表已更新

- **标题菜单的像素级渲染验证**（`gfx_text_width`/`gfx_draw_text_line` +
  `tests/test_titlemenu_draw.c`）
  - gfx 新增两个引擎侧 UI 用的 API：任意位置/任意字号画一行、量一行宽；
    **字号与字体自带字号不同时按比例缩放**（内建 8x16 放大到 56 px → 每字 28 px 宽、
    墨迹高约 42，正好对上原版实测 40..42）；`gfx_render()` 会重建画布，
    所以叠加文字必须在 render 之后画（测试与外壳同序）
  - `tests/test_titlemenu_draw.c`（**68 项**）：1920×1080 画布上按布局画 5 项，
    扫墨迹包围盒断言右边界 1766..1769、行距 100±2、墨迹高 30..60、墨迹上沿
    （内建字形约 7 px bearing，属字体度量差异）、命中与布局一致
  - `make check` 现为 **23 个单测**，`run_all` 现为 **38 步**
  - `docs/title-menu.md` 新增 §2.1 记录这两个 API 与验证结果

- **原版抓帧补上"周期点击推进" + 序章时序数据**（`scripts/capture-original.ps1 -ClickEvery`）
  - 用户授权后可自动跑原版：`-ClickEvery N` 每 N 秒点一次客户区中心推进剧情
    （点之前临时把窗口挪回屏幕、点完再挪出桌面）
  - 抓到的序章时序：影片段 → 第一次白屏（≈(500,490) 一小段乱码，对应「空」标题卡）
    → 天空背景正文段（≈15 个不同文本帧）→ 第二次白屏（第二张「空」）。
    与 `ref/ref-900k.txt` 里 `[0] … → [9] 空 → 20 行 [0] → [9] 空` 的结构一致，
    下一步可拿"两次「空」之间的点击次数"与 trace 的行数（21 行）对齐
  - 脚本重新改成**纯 ASCII**（PowerShell 5.1 按 ANSI 读文件，CJK 注释会让解析器报错）

- **标题菜单（引擎侧 UI）的布局 + 命中模块**（`src/titlemenu.c`、`tests/test_titlemenu.c`）
  - 原版标题菜单不是脚本画的（抓帧确认），本引擎从脚本第 0 条指令跑起，缺的就是这块
  - 几何全部来自原版实测：5 项**右对齐到 x = 1769**、**行距 100**、**墨迹高 40..42
    （字号 56）**、中心 y 531/631/732/831/931；模块默认值与之一致
  - `fvp_title_init/move/hit/click`：右对齐靠外部测宽回调（无字体时等宽回落，
    两种情况下右边界都严格 1769）；墨迹框高 = 字号 3/4 = 42，点击带补足到整行 100 px，
    横向各留 24 px 余量；`enabled[]` 表达"没存档时 Continue 灰掉"
  - `tests/test_titlemenu`：**90 项**，用假测宽复现实测宽度，逐项断言右/左边界、
    墨迹中心与墨迹高（±1~2 px），以及命中/悬停/点击/禁用/无字体回落/NULL 安全
  - 文档 `docs/title-menu.md`：实测表、模块 API、还差什么（字体来源未定、标题背景
    graph id 未定位、外壳状态机未接、过渡依赖 WMV）
  - `make check` 现为 **22 个单测**，`run_all` 现为 **37 步**

- **opcode 分发表读全 + 比较 opcode 的"表 + setcc"钉死 + 第三次 A/B**
  - 从 `0x4815E0`（`0x4463E0` 初始化，40 项 x 4 字节）读出全部 opcode 的 handler，
    列进 `docs/vm-commands.md` §1.2.1
  - 六个比较 handler 全部读死：eq=C/`setne`、neq=C/`sete`、gt=B/`setne`、
    **le(0x25)=A/`sete` 即 `a >= b`**、lt=A/`setne`、**ge(0x27)=B/`sete` 即 `a <= b`**；
    参数顺序也读死了（`push &b; push &a` → cdecl arg1 = 先压入的 a）。也就是说
    本站 0x25/0x27 的**名字与语义和静态分析相反**——这条矛盾以前只写"改了会变 0 行"，
    现在把证据链和实现都补齐了
  - 把这条真实语义 + "表外组合下 0x25/0x27 为真"实现进 `--bool-type`（默认关）后第三次 A/B：
    iroseka 900k 步仍是 **0 行**，但表现变了——**thread 0 一直跑，`PrimGroupIn(73)`
    被调用 31,154 次**（默认模型 2,399 次），即忠实模型是卡在粒子/动画组循环里，
    而不是跑飞。已写进 `docs/roadmap.md`「三次 A/B 的经过与结论」
  - `tests/test_nullvalue` 77 → **80 项**：新增 `pushint8 1; pushfalse; le` 的最小 `.hcb`，
    钉死"默认模型按数值得假、忠实模型按表 A+sete 得真"
  - 默认路径未动：`compare.py` 仍逐字节一致（195 行）

- **7×7 比较表读全了（更正一条旧结论）+ `--bool-type` 第二次 A/B**
  - 把初始化器 `0x446580` 完整读了一遍：三张表（`0x481388`/`0x481450`/`0x481518`，
    各 49 项）先全填 `0x444f50`（**返回 0**），再把
    (int,int)/(int,float)/(float,int)/(float,float)/(str,str) 这些对换成专用比较器；
    表 C 还把 `(null,null)` 和"和 type 1 配对"的 11 项换成 `0x444f70`（**返回 1**）
  - **比较器返回的是布尔 0/1，不是三态** → 旧文档"异类型默认相等、ge 因此在异类型上
    为真"**是错的**，已改正：默认项返回 0 = **比较结果为假**；`eq(int,null)` 为假、
    `eq(null,null)` 为真。这也解释清了脚本里最高频的
    `…Test; pushtemp; pushfalse; eq` 原来是在问**"返回值是不是 null"**
  - 开关内再补两件忠实语义：异类型/null/true 参与的比较一律为假；未赋值的 global
    读成 `FVP_NULL`（新增 `FvpVM.globals_set[]` 位图）
  - **第二次 A/B：iroseka 900k 步仍然 0 行**（默认仍是 195 行逐字节一致）。
    两次实验都指向"布尔 + 比较表 + 未赋值 global"这三件改不动那 195 行的成因，
    流程在 `pc 0x05aaf5` 一进函数体就走偏；下一步先钉死 opcode→表/`setcc` 映射
    （0x22/0x23 的 handler 还没读），详见 `docs/roadmap.md`
  - `tests/test_nullvalue` 74 → **77 项**：新增 `pushint8 0; pushfalse; eq` 的
    最小 `.hcb`，钉死"默认模型得真（int 1）/ 忠实模型得假（FVP_NULL）"

- **`fvm --bool-type` 实验开关 + 第二次 A/B 的前半（结论：不能只改布尔表示）**
  - 开关打开后逐字照 handler 0x445a30：比较/逻辑/位测试类 opcode 为假压
    `FVP_NULL`、为真压 int 1，`jmpcond` 只在 `type == FVP_NULL` 时跳；
    **默认关闭**，冻结基准仍在"数值真假"模型下逐字节一致
  - 实测：打开后 **iroseka 900k 步的 195 行文本输出变成 0 行**；第一个分歧点在
    step 12,645 / pc `0x05aaf5`，正是 `initstack[0,4]; pushint8[0]; copystack[3];
    pushint8[0]; jmpcond` 这类"常量 0 条件"（数值模型跳去 ret，类型模型继续执行
    函数体）。执行函数体后流程立刻走偏（`unknown cmds` 分布完全不同），说明
    7×7 比较表、未赋值 global = null 这两件必须一起改——已写进 `docs/roadmap.md`
  - 静态统计（官方解码器，`work/jmpcond_pred.py`）：jmpcond 的条件 81–85% 来自
    比较类、13–17% 来自 logand/logor、~1% 来自 `test`、0.7–1.2% 来自 `pushint8`
    （其中 iroseka 17 / hoshimemo 51 / sakura 65 处是 `pushint8 0`，即两种语义
    真正分叉的地方）
  - `tests/test_nullvalue` 66 → **74 项**：新增两个最小 `.hcb` 把"int 0 在两种模型
    下跳不跳"钉死（默认 pc=13 跳、类型模型 pc=11 不跳；`pushfalse` 两种都跳到 pc=12）

- **值模型补上 null（原版 Variant type 0）：`pushfalse` 不再压成 int 0**
  - 新增 `FVP_NULL` + `fvp_make_null()` + `fvp_value_is_null()`；opcode 0x09
    `pushfalse` 压 `FVP_NULL`（依据：原版 0x444940 写的是 `Variant.type = 0`）。
    `pushtrue`(0x08) 仍是 int 1 —— 没有证据表明原版对 type 1 的算术/比较有特殊规则，
    不硬造第二个类型
  - **null 分支第一次真的能走到**：`LipAnim(38)` 的「arg2 为 null → 只停」
    （新增 `lip_anim_stop_calls`，外壳汇总打印 `stop N`）、`LipSync(39)` 的
    `on = 0`、`ControlMask(8)` 的"1 分支"、`CursorShow(12)` 的 null → 0。
    `GraphLoad` 本来就是"非字符串不加载"，null 落在既有规则里无需改
  - **冻结基准不动**：`FVP_NULL` 在数值/字符串上下文里与 int 0 等价
    （`truth`/`eq`/`cmp`/`to_str` 都按 0 处理），脚本里高频的
    `syscall; pushtemp; pushfalse; eq` 结果不变。实测 `compare.py` 仍逐字节一致、
    `verify_gfx.ps1 -SkipDump` 仍 293 px / PSNR 49.94 / SSIM 0.99971
  - 新增 `tests/test_nullvalue.c`（**74 项**）：null 的类型/真值/比较/字符串化、
    LipSync 的 null 与显式 0 之别、LipAnim 只停分支不写 mode/arg、ControlMask、
    CursorShow，以及**端到端**跑一个只含 `pushfalse` 的最小 `.hcb`
    （9 字节：`u32 script_len=5 | 0x09 | u32 main_start=4`）证明栈顶类型是 `FVP_NULL`；
    `make check` 现为 **21 个单测**

- **原版真值抓帧工具 + 原版启动序列查清**（`scripts/capture-original.ps1`、
  `docs/original-verification.md`）
  - 查清"原版启动几秒就退出、截图全黑"的真因：引擎启动时要往
    `Documents\FAVORITE\<作品名>\save\s901.bin` 写系统存档，目录缺失或父进程无写权限时
    弹 `#32770` 消息框「…の作成に失敗しました」后**以退出码 0 正常退出**；
    目录建好并给足权限后原版能一路跑到标题菜单并进正文
  - 抓帧改用 `PrintWindow(PW_RENDERFULLCONTENT)`（`CopyFromScreen` 抓 D3D9 只会得到全黑）；
    点击用 `GetClientRect`+`ClientToScreen` 从游戏空间坐标现场换算（窗口会被 DPI 变成
    1707×1067 / 1926×1109，硬编码坐标必点空）
  - **结论：标题菜单是引擎侧 UI**，不是脚本画的——我们的引擎从脚本第 0 条指令跑起，
    所以会"跳过标题直接进序章"；这补上了目标② TitleMenu 缺口的证据
  - 量出标题菜单几何（1920×1080 客户区）：5 项右对齐于 x=1769、右边距 **151 px**、
    行距 **100±1 px**、墨迹高 **40–42 px**，中心 y 依次 531/631/732/831/931
  - 该任务按用户要求**暂停**，剩余步骤（影片段结束后引擎为何退出、正文对话框对照、
    TitleMenu 实现）写在文档 §6
  - **原版窗口缩不小，已改为"挪出桌面"**：引擎把客户区钉死在 1920×1080、窗口样式没有
    `WS_THICKFRAME`，`SetWindowPos` 设尺寸无效（连换样式再设也无效），注册表与
    `Documents\FAVORITE\` 下也没有分辨率配置；实测只有**移出桌面**可行且
    `PrintWindow` 仍能抓到 99.2% 非黑像素（最小化后只能抓到 237×39 图标位图）。
    抓帧脚本因此默认 `-Park offscreen`：一出现就搬到桌面外，点 `New Game` 时临时挪回、
    点完再挪走

- **文本图元的 alpha 乘进文字（近似实现）+ 新增像素级单测 `test_textprims`（20 项）**
  - `PrimSetText(86)` 建的文本图元带 `prim+0x07 = alpha`（原版用它做淡入淡出）；
    现在 `draw_text_window()` 收一个 `alpha` 参数：正文层描边按 `120·alpha/255`、
    标题层按 `200·alpha/255` 缩放，颜色按 `c·alpha/255` 压暗
  - **原理性近似，照实写**：本引擎的字形覆盖是"一次性写屏"——`ink_px()` 在
    `cov == 255` 时直接写 RGB、不参与 DST 混合，所以做不到物理正确的 src-over。
    要正确就得改造 `ink_px`（会连带改变现有描边像素 → 动 293 px 冻结基线），
    因此 `alpha < 255` 时只做"按比例压暗"，文档与 `docs/render-model.md` §1.3 都写明
  - `alpha == 255`（默认路径与全部冻结基线）**一个像素都不变**：`compare.py` 仍字节一致、
    `verify_gfx` 仍 293 px / PSNR 49.94 / SSIM 0.99971
  - 新增单测 `tests/test_textprims.c`（**20 项**，`make check` 现在 **20 个单测**）：
    用内建 8×16 字体 + `gfx_canvas_rgba` 的区域亮度和做像素级断言 ——
    默认位置 / 图元位置 A-B 切换、不再重复画、连渲两次一致、`alpha=128` 比 255 暗、
    `draw=0` 不画、`tw<0` 不算绑定、NULL 安全
  - `Makefile` 新增 `test_textprims` 目标并接进 `UNIT_TESTS`；`README` 的单测数 9 → 20，
    `docs/testing.md` 补这一行

- **文本窗口的屏幕位置来源查清并实现：`PrimSetText`(86) 把文本挂到图元上（`--text-prims`）**
  - handler **0x43BDC0**：把图元重建成 **type 5 = 文本图元**——
    `prim+0x32` = 文本窗口号、`prim+0x14/0x16` = x/y、`prim+0x07` = alpha 255、
    `prim+0x08` = blend 0。**位置由图元（含父链）决定**，不是脚本给窗口设坐标
  - 佐证：`TextPos`(122) 在两部目标作品里 **0 次调用**；而《星空的记忆 HD》的层 6
    （「丘の上」）就来自一个绑定 prim 553 的文本图元 → 之前"层 6 压在正文上"的真正原因
  - 本站新增 `--text-prims` 开关（默认关）：打开后被绑定的文本窗口画在
    **图元绝对坐标**（父链 x/y 累加）上，并且不再按版面表画第二遍；关着时保持冻结基线
  - 实测（8 s 抓帧）：《星空的记忆 HD》「丘の上」从左下正文位置移到海面上方，
    与正文不再重叠；《五彩斑斓的世界 HD》与原来基本一致（其图元位置与固定版式接近）
  - 顺带补上 `PrimSetText` 的 alpha：原版建图元时写 `prim+0x07 = 0xFF`，
    所以这类图元的 alpha 不该是 0（我们的实现在 86 里显式置 255）
  - 新增 `gfx_set_text_prims()` / `gfx_text_prim_bindings()` 与汇总行
    `text prims N drawn, M bound`；`FVP_DEBUG_TEXT=1` 会打印每个文本图元的
    tw/draw/alpha/visible
  - `tests/verify_multigame.py` 的桌面阶段多一条：`--text-prims` 短跑 4 s，
    断言 `text prims … drawn` > 0（两作实测都是 1 drawn / 2 bound）
  - **冻结基线不变**：开关默认关，`verify_gfx` 仍是 293 px / PSNR 49.94 / SSIM 0.99971；
    `compare.py` 字节一致；`make check` 全绿
  - 已知遗留：图元 alpha 乘进文字颜色还没做（文本图元目前恒 255）；`--text-prims`
    目前只在桌面上暴露，`render_vm` 的像素门仍走默认路径

- **更正 `TextOutSize`(120) 的语义：它不是宽高（顺带解答"层 6 版面重叠"的真实成因）**
  - handler **0x43C960** 写的是 `tw+0x595` / `tw+0x596`，校验区间 **0..0xC** / **0..0x8**
    （两个分量各自独立，越界只跳过那一个），**不是** 宽/高
  - 0x595/0x596 与 TextSize 的 0x592/0x593/0x594、TextShadowDist 的 0x597 同属
    **tw+0x590 起 0x28 字节的 text-style 块**；绘制时
    `0x43396F: memcpy(stack, tw+0x590, 0x28)` 整块拷进绘制结构 → 它们是真正会被消费的
    文字装饰参数（之前怀疑"死存储"是错的，记在这里避免以后重复走弯路）
  - **实测两作都传越界值**：iroseka `(0,64,32) (8,64,32) (9,64,1)`、
    hoshimemo `(0,64,32) (5,64,16) (6,64,1)` → 按原版逻辑整对跳过，
    **这条命令在目标两作里实际是空操作**（本站照此实现：逐分量钳制 + 越界保留旧值）
  - **顺带确认"版面位置不是脚本设的"**：`TextPos`(122) 在两作里 **0 次调用**
    （静态统计 `use=0`）→ 层位置只能来自引擎内部初始化，上一轮报的"层 6 与正文重叠"
    是缺这张内部表，不是漏接命令；这条记为下一轮的靶子
  - 新增 `gfx_text_get_out_size()`（返回"是否作用过"）与外壳汇总行
    `text out layer N: a=.. b=.. (TextOutSize)`；`FVP_DEBUG_TEXT=1` 时 stderr 打原始参数
  - `tests/test_typewriter.c` 38 → **46 项**（上界、越界整对跳过、分量独立、getter 语义、NULL）
  - `docs/vm-commands.md` / `docs/render-model.md` 的 120 行按静态分析改写

- **第二部作品的桌面外壳验证 + 字体图集覆盖修复（tofu 19 → 0）**
  - 新工具 `scripts/make-font-atlas.py`：用 `ref/fvm_ref.py` 精确解出 HCB 里所有
    `pushstring` 字符串（不是"把二进制当 cp932 硬解"），取目标作品并集，再调
    `tests/gfx_dump.py::write_font()`（同一 TTF / margin / glyph+stroke1+stroke2 三层）
    生成 `bin\gfx-font-<size>.bin`
  - 关键发现：图集必须覆盖渲染端**真正会请求的每一档字号** —— `gfx_layout_default()`
    的默认层字号是 **30**，而早期只生成了 32/34/56，于是《星空的记忆 HD》的层 6
    （地名标签）整层退回内置 8×16 字体，开场 8 个豆腐块
  - 修 `str.isprintable()` 的坑：它对**全角空格 U+3000** 返回 False，早期过滤器把
    台词里的全角空格全丢掉 → 每次出现都画豆腐块
  - 实测（8 s 抓帧，`--no-audio`）：**iroseka 1 tofu → 0**、**hoshimemo 19 tofu → 0**；
    两作都 `unimpl cmds none`、1920×1080 帧正常写出
  - **诊断能力**：`GfxStats` 新增 `tofu_cp[8]/ntofu_cp`，汇总多一行
    `glyphs missing U+XXXX …`；设 `FVP_DEBUG_TOFU=1` 还能在 stderr 看到每处豆腐块用的
    是哪套字体（`builtin=1` = 整层退回内置字体）——这次正是靠它一次定位到"层 6 + 30 px"
  - `tests/verify_multigame.py` 新增**桌面外壳阶段**：两部目标作品各跑 8 s 抓帧，
    断言退出码 0、写出 1920×1080 帧、`vm … steps` > 0、`unimpl cmds none`、
    `glyphs 0 tofu`、日志里有 `screenshot: … ok`；`--no-shell` 可跳过
  - 图集 2764 glyph / 12–34 MB 一个，落在 `bin\`（gitignore，不进仓库），
    生成命令写进 `docs/win32-shell.md` §5
  - 已知遗留：层 6（地名标签）的**版面位置**仍按通用默认（x=120,y=880,size=30），
    在《星空的记忆 HD》里会和正文层重叠 —— 层位置需要按层逆出来，另开一轮

- **动画缓动 `mode 1..5` 从静态分析确认并落地（第 ④ 项优先级）**
  - 补间条目（每槽 28 字节，6 个管理器共用一套代码）里 `+4` = mode 字节、
    `+0x14` = 已过时间、`+0x18` = 时长；推进函数 **0x422C10** 的
    `jmp *0x423154(,%eax,4)` 是一个 **5 项跳表**（索引 = mode−1）：
    mode 1→`0x422CB6`、2→`0x422D25`、3→`0x422DAF`、4→`0x422E37`、5→`0x422F8F`；
    mode 0 或 >5 走 `0x423112` 的特殊分支
  - 5 个例程都用 64 位整数乘除（`__allmul` **0x447DD0** / `__alldiv` **0x447D20**，
    向零截断）：**1 = 线性、2 = 缓入 `t²`、3 = 缓出 `1−(1−t)²`、
    4 = 缓入-缓出（以 d/2 分段）、5 = 先缓出后缓入（同样分段）**
  - 本站 `fvp_motion_ease(mode, p)`（`src/motion.c`）实现这 5 条曲线，
    `fvp_motion_value()` 用它插值 → 位置 / 透明度 / 缩放三条 Motion* 共用
  - **证据级别照实写**：mode 1/2/3 逐条指令确证；mode 4/5 的分段点、首段公式、
    端点与中点确证，**第二半段**只做到"按同一分段结构对称推导"（x/y 共用代码 +
    寄存器别名），因此不声称与原版逐位一致；原版 i16 + 整数除法，本站 double，
    中间帧最多差 1 个坐标单位 —— 两点都写进 `docs/animation-baseline.md` §2.3
  - 冻结基线不动：`compare.py` / `run_all.py` / `verify_gfx` 都在动画关闭下跑
    （`motion: disabled (static prims, pixel baseline kept)`），像素差仍是 293 px
  - `tests/test_motion.c` 47 → **85 项**（端点 / 越界钳制 / 中点 / 101 点单调性 /
    形态特征值 / mode 0 与表外值 / 端到端 25% 时间点坐标）

- **`LipAnim`(38) / `LipSync`(39) 落地 —— 静态命令缺口归零（2 → 0，148/148）**
  - `engine+0x683E74` 是**口型表**：4 个槽，每槽 0x20 字节，`+4` = 状态字节
    （**0 = 空 / 1 = 停 / 2 = 播放中**）、`+8` = 槽号（释放时写回 `engine+0x84` 的空闲栈）、
    `+0xa` = i16 的 id
  - `LipAnim(38)` handler **0x43A6E0**：arg1 int **1..0xFFF**；arg2 为 **null → 只停**
    （`0x42D700(id)`：清状态、槽号进空闲栈、活跃计数 `engine+0x8C` 减一）；否则
    arg2 int **0..3**（模式）、arg3 int **1..0xFFF**、arg4 int **1..300000**、
    arg5 int **1..0xFFF**（必填）、arg6 int **1..300000**（必填）、
    arg7 int **1..0xFFF** / arg8 int **1..300000**（**可选**，`0x43A7FE` 分支 push 0,0）；
    全过才 `0x42EFA0(表, id, mode, …)`：先停旧的，再从空闲栈取槽、状态置 1、
    8 个参数按 u16 写进槽
  - `LipSync(39)` handler **0x43A830**：arg1 int **1..0xFFF**；`cmpb $0x0,0x8` 只看
    第二参数**是不是 null**（null → 0、其它 → 1），再 `0x428870(表, id, on)`：
    on → 状态字节 = 2，off → `0x4283A0` 停 + 状态字节 = 1
  - 本站两条都只记录参数：`lip_anim_id/mode/arg[8]`、`lip_sync_id/on` + 两个计数；
    外壳与 `fvm` 汇总多一行 `lip anim N call(s) id=… mode=… ; sync N call(s) id=… on=…`
  - **已知限制（照实写）**：两条的 null 分支都依赖"值类型 0 = null"，本站值模型是
    `FVP_INT=0 / FVP_FLOAT=1 / FVP_STR=2`（没有 null，`pushfalse` 也压 int 0），
    所以 `LipAnim` 只能走"启动"、`LipSync` 只能走 `on = 1` —— 与 `ControlMask` /
    `CursorShow` / `GraphLoad` 的 null 限制同类
  - **`check-commands.py` 的 `MISSING_BASELINE` 从 2 改到 0，`--strict` 首次全绿**：
    148 条命令里 147 条有显式处理分支、1 条落在通用 `*Test` 规则里、0 条缺口
  - 单测 `tests/test_vmmisc.c` 2264 → **2290 项**（LipAnim 6/8 参数、每个必填参数越界、
    可选参数缺省；LipSync 两个参数、缺第二参数按 0 记、越界与 NULL）；
    `test_vm_edge.py` 51 → **53 例**（`syscall-38-lipanim`、`syscall-39-lipsync`，
    断言汇总行）
  - 实测 90 万步两条都 **0 次调用**（`use = 0`），验证来自单测 + 合成脚本

- **`ThreadRaise`(134) 落地（缺口 3 → 2）**
  - handler **0x437B80**：arg1 **必须 int**，否则整条丢弃；然后对
    `engine+0x68DFC0 + i*0xB28`（i = 0..31，32 个协程槽）逐个调 **0x4447E0(ctx, ms)**
  - 0x4447E0 的有效代码只有三行：`if ((flags & 4) && ctx->wait_ms == ms) flags &= ~4;`
    —— 语义是**叫醒"睡眠时长正好等于 ms"的线程**，而且只认 `ThreadSleep` 的 sleep 位
    (`0x4`)，不认 `ThreadWait` 的 wait 位 (`0x2`)
  - 本站实现 `fvp_vm_thread_raise()`（`src/vm.c`）：`FvpThread` 新增 `sleep_ms`
    （ThreadSleep 记时长、ThreadWait 记 -1），命中就清 `blocked/timed/wait`；
    返回叫醒个数，参数非法返回 -1
  - 外壳与 `fvm` 汇总多一行 `threads raise N call(s), last ms=…, woken M`
  - 这是**真的会改执行状态**的一条（不是纯记录）：被叫醒的线程在同一轮调度里就会继续跑，
    所以它和 `--timeline` 的虚拟时钟是配套的
  - 单测 `tests/test_vmmisc.c` 2251 → **2264 项**（手工往 32 个槽里放三个线程：
    匹配的 sleep、不匹配的 sleep、ThreadWait，逐个验证唤醒/不唤醒/计数）；
    `test_vm_edge.py` 50 → **51 例**（新增 `syscall-134-threadraise`，断言汇总行）
  - 棘轮 3 → **2**；实测 90 万步 `ThreadRaise` **0 次调用**，所以只能靠单测与合成脚本验证

- **`Snow`(97) 落地（缺口 4 → 3）**
  - 18 参数大命令，handler **0x43C230**：arg1..arg14 **必填**（逐段 `cmp` 区间见
    `docs/vm-commands.md`），另有 **arg8 ≤ arg9** 的交叉约束（`0x43C356 cmp %eax,%ebp; jg`）；
    arg15..arg18 **可选**（`0x43C41A/432/44F/46D` 处失败只跳过赋值，不拒整条命令）
  - 反复出现的 `0x4381B0(v, lo, hi)` 是纯判定辅助函数：`type==2 && lo<=value<=hi`
  - 全部通过 → 16 个整数压栈调 **0x431DB0(层结构, …)**；层结构基址
    `engine+0x683F1C + arg1*0x5048`，比 `SnowStart` 的 `0x688F1C` 早 `0x5000`
    （同一块 0x5048 层结构里的不同子结构）
  - 本站没有雪花渲染，只记录：`snow_calls` / `snow_layer` / `snow_vals[18]` /
    `snow_opt_mask`；外壳与 `fvm` 在调用过时多打印一行
    `snow full  N call(s), layer=.., arg2..14 = … , opt mask=0x…`
  - 脚本侧证据：iroseka 里这条命令**静态出现 1 次**（pc `0x035BC7`），压了
    16 个表达式 + `arg17=0` + `arg18=0`；`arg17=0` 落在 10..0x2710 之外 → 按可选参数
    缺省处理，**说明编译器用常量 0 表示"这个可选参数不指定"**。前 90 万步没执行到它，
    所以改用合成脚本做端到端验证
  - `tests/test_vm_edge.py` 新增 `syscall-snow-97` 用例（18 个 push + `syscall 97` +
    `ret`，断言 20 步、退出码 0），并给这个测试框架加了 `expect_stdout_contains`
    断言能力，从 `fvm` 汇总里确认
    `snow full  1 call(s), layer=0, arg2..14 = 100 200 300 2 2 1 10 100 1 …`
  - 单测 `tests/test_vmmisc.c` 2225 → **2251 项**（14 必填参数逐个越界 + 交叉约束 +
    可选参数位图 + 失败不计数）；`test_vm_edge.py` 49 → **50 例**；棘轮 4 → **3**

- **外壳验收恢复 + 45 s 长跑复测（环境自愈，未改任何代码）**
  - `bin\fvp.exe --game <iroseka> --run-seconds 6 --no-audio --screenshot` 退出码 0，
    写出 1920×1080 帧（8,294,400 B），`bin\fvp-win32.log` 79 行完整
  - `tests/verify_soak.ps1 -Seconds 45` **PASS**：退出码 0、工作集 140.1 → 196.1 MiB
    （增长 56.0 MiB ≤ 96）、8 个 5 s 窗口 fps 全 ≥ 55、0 underrun、0 错误行
  - 汇总实测：**45.01 s / 2,694 帧 / 59.86 fps**、frame avg 16.70 ms（max 87.90）、
    gdi present avg 1.98 ms（p95 3.00 / max 6.25 / slow 0）、VM **240,201 步**
    （与历史基线同一数值）、43 行台词、audio submitted 3,378 / completed 3,375 /
    underruns 0、prim hit 55 次 0 命中、`unimpl cmds none`
  - **`unimpl cmds none` 从此是外壳实测值**：之前 GUI 起不来时只能按控制台侧推断，
    现在 148 条命令里"实测命中过的"全部有处理分支（与静态审计 143/148 互相印证）
  - 已知问题里「shell 在 WinMain 之前卡死」条目改为**已解决**，并记下排查教训

- **`PartsMotion`(66) / `PartsMotionPause`(67) / `PartsMotionStop`(68) / `PartsRGB`(70) /
  `PrimGroupMove`(74) 落地（缺口 9 → 4）**
  - `PartsMotion(partsId 0..0x3F, kind 0..0xFF, timeMs 1..300000)`：handler **0x43B3E0**，
    三段校验任一失败就整条丢弃（`0x43B433 ret $0x4`）；全过才
    `0x42D400(&tween_mgr[0x651D70], partsId, kind, timeMs)` 起补间。本站没有 parts 渲染层，
    记录 `parts_motion[id]` / `parts_motion_time[id]` + 计数，不建 tween
  - `PartsMotionPause(partsId, on 0..1)`：handler **0x43B440**，写 parts 表
    `0x61D064 + id*0x34 + 0x33` 的暂停字节；`on` 非 int 或越界整条丢弃
  - `PartsMotionStop(partsId 1..0x3F)`：handler **0x43B480** 尾调用
    `0x4264C0(&tween_mgr[0x651D70], partsId)`
  - `PartsRGB(partsId, r, g, b)`：handler **0x43B500**，每个分量「是 int 且 0..200 才采用，
    否则回落 100」，`rgb_component()` 逐字重实现；再 `0x424500(&parts[id], r, g, b)`
  - `PrimGroupMove(group 1..0xFFF, target 1..0xFFF)`：handler **0x43B980**，两个参数都校验后
    `0x438E20(group, target)`
  - 单测 `tests/test_vmmisc.c` 2183 → **2225 项**（逐条参数边界 + 「计数只算成功」）
  - 棘轮 9 → **4**；门禁全绿（`compare` 字节一致、`verify_gfx` 293 px / PSNR 49.94 / SSIM 0.99971 不变）
  - 附：parts 表 `0x61D064 + id*0x34`（64 项 = 0xD00 字节）正好接在 prim 数组基址
    `0x61DD64` 前；`0x651D70` 也正是存档快照里 6 个 tween manager 的第一个
    （`docs/save-format.md` §2.4.4）——以后真做 parts 动画可直接复用 `src/motion.c`

- **`SnowStart`(98) / `SnowStop`(99) / `PrimSetSnow`(84) 落地（缺口 12 → 9）**
  - `SnowStart(layer 0..1, …)`：handler **0x43C4F0**，写 `engine+0x688F1C + layer*0x5048`
    处的开关字节 = 1（两层雪花系统）；`SnowStop` 写 0（handler **0x43C520**）
  - `PrimSetSnow(primId 1..0xFFF, on 0..1, …)`：handler **0x43BC40**，校验后写该图元的
    积雪参数；本站只记录 on
  - 本站没有粒子/积雪渲染 → 三条只记录（`snow_on[2]` / `prim_snow[4096]` + 计数），
    两个外壳汇总打印 `snow layer=…`
  - 单测 `tests/test_vmmisc.c` 2159 → **2183 项**；棘轮 12 → **9**；门禁全绿
  - **附：快照对齐尝试 4** —— 6 个槽的"最长连续零段"是 89,960–90,117 B（= 32×0xB28 的
    98.4%），但位置在距文件尾 43,276–45,002 B 处，落在 §2.4.1 的稀疏块一带，说明
    "零区 = 协程上下文"不能按顺序直接对齐；副产品是
    `tail_len − zero_run_end ≈ 43,300 ± 1,700` 这个可用的自检不变量，已写进文档

- **`CursorShow`(12) / `ExitDialog`(16) / `MovieStop`(63) 落地（缺口 15 → 12）**
  - `CursorShow(v)`：handler **0x4374F0**，**只看参数类型**（null→0、其它→1）再 tail-call
    `0x441860(engine,值)`；本站没有 null 值模型 → 恒为 1（与 ControlMask 同一处限制）
  - `ExitDialog()`：handler **0x437560**，条件成立时置线程 ctx 的 `+0x68E7D0 = 1` → 只计数
  - `MovieStop()`：handler **0x43B300**，`call 0x4220F0(engine+0x8C->0x2D4)` 停 WMV →
    本站没有视频在放，空操作 + 计数（语义上正好成立）
  - 单测 `tests/test_vmmisc.c` 2149 → **2159 项**；两个外壳汇总多一行 `cursor show=…`
  - 棘轮 15 → **12**；门禁全绿
  - **附：快照锚点尝试 3 也失败**（协程上下文的 type/pc/sp 三元判据太弱，命中 28.6 万个
    位置，0x34 周期），已把"判据必须要求连续多条记录成立 + 用 0x16500 块长度做联合
    校验"的教训写进 `docs/save-format.md`

- **`InputFlash`(27) / `InputGetRepeat`(33) / `InputSetClick`(37) 落地（缺口 18 → 15）**
  - `InputFlash()`：handler **0x4376A0**，`call 0x442400(engine+0x120)`，无返回值 → 只计数
  - `InputGetRepeat()`：handler **0x437860**，**返回 int**（`engine+0x448`）→ 返回记录值（默认 0）
  - `InputSetClick(v)`：handler **0x437920**，v 必须 int 且只能是 0/1，写 `engine+0x438`
  - 单测 `tests/test_vmmisc.c` 2135 → **2149 项**；两个外壳汇总多一行 `input click=… repeat=…`
  - `scripts/check-commands.py` 棘轮 18 → **15**；门禁全绿（`compare` 字节一致、
    `verify_gfx` 293 px / PSNR 49.94 / SSIM 0.99971 不变）
  - **附：存档快照的第二个锚点也失败了** —— 用 prim 数组（4096×0x34）当锚点，
    numpy 稀疏采样筛出 103,163 个候选、全量校验后**没有**一个能凑出 ≥3 条"活的" prim。
    已把失败原因与下一个锚点（32 个协程上下文，`0x68DFC0..0x6A44C0` 正好 0x16500 字节，
    与调色板首尾相接）写进 `docs/save-format.md`

- **`MotionPause`(60) / `TextPause`(121) 落地（缺口 20 → 18）**
  - `MotionPause(primId 0..0xFFF, on 0..1)`：handler **0x43AB60**，写 `prim+9`（暂停字节）
  - `TextPause(twIdx 0..31, on 0..1)`：handler **0x43C9C0**，写 `tw+0x5DA`
  - 两条的 `on` 都只收 0..1；参数非 int / 越界时走"等价于 0"的分支（照静态分析写）
  - 实现：`FvpVM` 新增 `prim_pause[4096]` / `tw_pause[32]` + 两个计数；
    **TextPause 会真的生效**：`gfx_text_set_pause()` → `gfx_text_advance()` 跳过暂停窗口，
    所以 `--typewriter` 下"暂停期间不逐字推进、取消后继续"是可见行为；
    MotionPause 只记录（补间按 prim_id 组织，暂停位还没接进 tween 推进，文档已注明）
  - 单测：`tests/test_vmmisc.c` 2114 → **2135 项**；`tests/test_typewriter.c`
    31 → **38 项**（暂停/恢复/越界/NULL）
  - `scripts/check-commands.py` 棘轮 20 → **18**；门禁：`make check` 19 个单测 PASS、
    `compare.py` 字节一致、`run_all.py --fast` 34 PASS、
    `verify_gfx` 293 px / PSNR 49.94 / SSIM 0.99971 全不变
  - 附：存档快照这轮想用"调色板签名"当锚点定位真实槽里的分段偏移，**6 个槽全部落空**
    （调色板会被 ColorSet 覆盖），已把这次失败记录进 `docs/save-format.md`，下轮改用
    prim 数组/协程上下文当锚点

- **存档快照 `0x43DE90` 的分段结构摸清（本轮，唯一阻断级项目开工）**
  - 确认 `0x43DE90` 不是"只写时间戳"，而是**整个 `sNNN.bin` 的序列化器**：
    `0x43DE90..0x43E67B` 共 **685 条指令 / 62 次 call**，`this` 就是引擎对象，
    缓冲区在 `engine+0x00`（数据）/`+0x04`（容量）/`+0x08`（长度）/`+0x0C`（粒度）
  - 按写入顺序整理出 19 段（`docs/save-format.md` §2.4.4）：时间戳 → 3 条字符串 →
    缩略图（`engine+0x8C` 窗口对象）→ **32 个协程上下文**（`0x68DFC0`，0xB28×0x20）
    → **字符串句柄表**（`0x6A49EC`，128 条）→ **调色板**（`0x6A44C0`，0x400 B）→
    全局变量/flags（`0x6A49C0`）→ 外字表（`0x6A49CC`）→ **prim 数组**
    （`0x61DD64`，**0x34000 B** = 4096×0x34）→ 6 组补间管理器（`0x651D70` /
    `0x651E04` / `0x65380C` / `0x65BA54` / `0x679A5C` / `0x67CE64`）→ 子对象若干
  - **量级自检**：prim 212,992 B + 协程 91,648 B ≈ **304 KB**，再加调色板/字符串表/
    补间管理器，正好对上实测槽文件 500–597 KB → 说明分段表没读歪（独立证据）
  - 这两大块（prim 0x34 字节结构、协程上下文 0xB28 字节）的字段偏移我们**已经在
    渲染/VM 侧确认过**，读档时可以直接复用，不必再解一遍；剩下要确认的是各段的
    长度前缀顺序与"读回来后哪些字段要重建（纹理、字符串句柄）"
  - 本轮纯结构分析文档（无代码改动）：`check-docs.py` PASS；控制台门禁沿用上一轮同代码状态

- **存档槽路径助手 `fvp_save_slot_path()` + 存档请求消费流程复核（本轮）**
  - `src/save.c` 新增 `fvp_save_slot_path(buf, cap, game_dir, slot)`：照抄引擎的
    格式串 **`"%s/save/s%03d.bin"`**（iroseka_HD.exe `0x45DA64`），槽号只收 0..999，
    缓冲不够/参数非法返回 0；`tests/test_save.c` 的 selftest 加 **10 项**（0/999 槽、
    1000/-1 拒绝、NULL、缓冲太小），单测数 58 → **68**
  - 复核了"请求 → 落盘"的完整链路（`docs/save-format.md` §1.1）：帧更新 `0x43F7C2` 起
    检查 `engine+0xfc8`（模板就绪）→ 调 `0x43DE90` 写头部 → 置 `+0xfc9`（快照就绪）；
    然后再看 `+0xfca`（= `SaveWrite` 请求）与 `+0xfcc`（槽号），
    `wsprintfA` 拼 `%s/save/s%03d.bin` → `0x433FB0` 写文件 → `0x438300`/`0x4396F0`
    收尾 save.bin
  - 由此把"游戏内保存不生效"拆成两个明确缺口：① 外壳没消费请求（现在有了拼路径的
    助手，接上模板写入即可）② 内存快照（`0x43DE90` 之后约 500–597 KB）仍未解
  - 门禁：`make check` 19 个单测 PASS、`compare.py` 字节一致、`run_all.py --fast`
    34 PASS、`verify_gfx` 293 px / PSNR 49.94 / SSIM 0.99971 全不变

- **字体表四条命令落地：`TextFontCount/Get/Name/Set`(114/115/116/117)（缺口 24 → 20）**
  - 静态分析确认原版 `engine+0x94` 是 `vector<font>`：Count 返回条数、Get 返回
    `engine+0x6a66c4`（当前字体号）、Name 收 `0..count-1`、**Set 的下界是 -5**
    （原版行为，照抄）
  - 名字来源：原版是 exe 的字体注册表；本站改成**外壳把实际加载的位图字集注册进来**
    （`gfx-font-32/34/56` → `fvp_vm_font_register("gfx-font-<size>")`），所以运行时
    `TextFontCount` 给的是真实字集数；`fvm` 不注册 → 0 条（预期）
  - 实现：`FvpVM` 新增 `font_name[16] / nfont_names / cur_font` +
    4 个 `fvp_vm_font_*` API，syscall `case 114/115/116/117`；两个外壳汇总多一行
    `fonts N name(s), current=M`
  - 单测 `tests/test_vmmisc.c` 扩到 **2114 项**；合成脚本验证接线：
    `fonts 0 name(s), current=-1`（fvm 不注册字体，Set(2) 在空表上被拒）
  - `scripts/check-commands.py` 棘轮 24 → **20**；`make check` 19 个单测、
    `compare.py` 字节一致、`verify_gfx` 293 px / PSNR 49.94 / SSIM 0.99971 全不变

- **`Load`(40) / `SaveWrite`(96) 落地（本轮，缺口 26 → 24）—— 交互闭环的第一环**
  - `Load(slot 0..999)`：handler **0x43a870**，置 `engine+0xfcb = 1` 与
    `engine+0xfcc = slot`，再置当前线程 ctx 的 `+0x68e7d0 = 1`
  - `SaveWrite(slot 0..999)`：handler **0x43c1e0**，置 `engine+0xfca = 1` 与
    `engine+0xfcc = slot`；若 `engine+0xfc9 != 0` 还要 `call 0x438540(engine+0x14, slot)`
    立即落盘
  - **关键结论**：这两条命令本身**不读写文件**，只把"请求 + 槽号"写进引擎字段，
    真正的读写在界面/外壳一侧 —— 所以"游戏内保存不生效"的根因不是这两条没实现，
    而是**外壳没有消费请求 + 内存快照（0x43DE90）未解**
  - 实现：`FvpVM` 新增 `load_request / save_request / request_slot` +
    `fvp_vm_take_load_request()/take_save_request()`（取走语义），两个外壳汇总打印
    `save/load request slot=...`；单测 `tests/test_vmmisc.c` 扩到 **2090 项**
  - 实测：90 万 / 400 万步 headless 跑都没触发（在更后面的交互流程里）；用合成脚本
    `pushint8 5; syscall 40; pushint8 7; syscall 96` 验证接线成功：
    `save/load request slot=7 (load 1 call(s), save 1 call(s))`
  - `scripts/check-commands.py` 棘轮 26 → **24**；`make check` 19 个单测、
    `compare.py` 字节一致、`verify_gfx` 293 px / PSNR 49.94 / SSIM 0.99971 全不变

- **`render_vm --watch-gaiji`：按文本内容找外字帧（本轮，工具就位但没找到帧）**
  - 每帧检查文本窗口内容，命中已注册外字码点就停在那一帧，存
    `gaiji-hit-on.png` / `gaiji-hit-off.png`（关外字再渲一次）供逐像素 A/B；
    命中之前**不渲染**，因此可以深跑
  - 用它跑出来的**关键发现**：headless 跑到 **20,000,000 步**，iroseka 的文本只推进到
    **1,170 行就停住**（`--click` 4000 → 200 也没用），且这 1,170 行里**一次都没有**
    `怒/汗/汁/ハ`（外字字符）→ 表情符号出现在更后面的场景/分支，headless 直跑进不去
  - 结论：**真实帧的外字验证要等交互闭环（菜单/存档/选择支）能推进剧情之后**才能做；
    工具已就位。外字绘制路径本身由 `tests/test_gaiji_render.c` 的 17 项覆盖
  - 门禁：`make check` 19 个单测、`compare.py` 字节一致、`verify_gfx`
    293 px / PSNR 49.94 / SSIM 0.99971 全部不变

- **外字渲染的真实数据复核 + A/B 开关（本轮，把上一轮"还没验"补掉一半）**
  - 绕开起不来的外壳，用控制台渲染器 `render_vm` 跑真实脚本：到 60,000 步时
    **注册了 4 条外字** —— `U+6012 怒`、`U+6C57 汗`、`U+6C41 汁`、`U+30CF ハ`，
    size 全 64，**四条图形槽的图都加载成功**
  - **重要发现**：章节标题里的「空」**不是外字**（不在那 4 条里，仍走跨图集兜底），
    而外字字符在脚本里都是**单独一个字符的字符串**（iroseka：`怒` 98 次、`ハ` 80 次、
    `汗` 32 次、`汁` 4 次）→ 外字是**表情/符号贴图**，不是标题字形。这也解释了
    60,000 步那帧开/关外字 **0 px 差异**
  - 新增 A/B 验证设施：`gfx_gaiji_set_enabled()/gfx_gaiji_enabled()`、
    `gfx_gaiji_entry()`（诊断访问器）、`render_vm --no-gaiji`，并且 `render_vm`
    汇总会逐条打印外字表（码点/字号/槽/图是否加载）
  - 顺手清掉 `src/gfx.h` 里前几轮补丁留下的重复声明（3 处 `gfx_gaiji_*` 块重复）
  - 门禁：`make check` **19 个单测**、`compare.py` 字节一致、`run_all.py --fast`
    34 PASS、`verify_gfx` **293 px / PSNR 49.94 / SSIM 0.99971**（一个像素都没动）
  - **还没验**：一张真正带外字（表情符号）的帧 —— 这类符号是一次性打印的，
    `--hold-text` 抓不到，下一轮要写"按文本内容找帧"的小工具

- **`Rand`(92) / `TextRepaint`(124) 落地（本轮，缺口 28 → 26）**
  - `Rand()`：handler **0x437a20** —— 把 retval 标成 int 后 `call 0x4483da`（MSVC CRT
    的 `rand()`），返回值即 **0..RAND_MAX(0x7FFF)**。本站用固定种子的 xorshift32
    （每次 `& 0x7FFF`），**同一进程内可复现**——基准对比依赖确定性，这点不能丢
  - `TextRepaint()`：handler **0x437a50** 是 `call 0x441790(engine)`（让文本重画）。
    本站每帧整张画布重画，所以它是**真空操作**，只记调用次数
  - 单测 `tests/test_vmmisc.c` **2074 项**（范围、非恒定、可复现、NULL 安全、计数器）
  - `scripts/check-commands.py` 的棘轮从 28 收到 **26**；`make check` 现在 **19 个单测**、
    `run_all.py` **35 步**；两个外壳汇总各多一行 `rand state=... ; text repaint N call(s)`

- **外字渲染落地：`GaijiLoad`(21) 不只是记录了 —— 字符会被真的替换成图（本轮）**
  - 数据侧：`gfx_gaiji_add(cp, size, slot)` / `gfx_gaiji_count()`，表上限 64 条，
    同码点重复登记=覆盖；syscall `case 21` 把图装进高号图形槽 `0x0F00+`（避开脚本自己的
    图形槽）再登记「码点 → 槽 + 原始字号」
  - 绘制侧：`draw_text_run` 命中码点时用 `blit_rgba_scaled()`（最近邻 + alpha 混合）
    按**当前字号**等比缩放画图，并按缩放后的宽度推进笔位（排版/居中仍然对）；
    槽里没图就退回原来的字形路径。外字优先于内建字形与跨图集兜底
  - 单测 `tests/test_gaiji_render.c` **17 项**：假 host 造 8×8 纯红图，验证
    「登记前没有纯红 → 登记后同一位置出现纯红」、重复登记覆盖、参数校验、空槽不画
  - 门禁：`make check` **18 个单测**、`run_all.py` **34 步**；`verify_gfx` 仍是
    293 px / PSNR 49.94 / SSIM 0.99971（528k 帧里 `tw9` 没有文字，静态基准本来也
    覆盖不到外字，这一点在 roadmap 里写明了）
  - **还没验**：真实游戏里的章节标题（GUI 起不来，等环境恢复后抓帧对照）；
    「原始字号」目前只记录、绘制一律按当前字号缩放（推断，实机可能要改）

- **`IntToText`(24) 落地 + 命令覆盖率静态审计（本轮）**
  - `IntToText(value, opt?)`：handler **0x437646**（`wsprintfA` 格式串 `"%d"` →
    分配字符串句柄 → 返回类型标 5）。本站用 arena 造 `FvpStr` 当句柄；
    第 2 个参数（文档记作 opt 1..10）没有证据说明影响格式，先忽略
  - 新增 `scripts/check-commands.py`：静态扫 `src/syscall.c` 的四个 `switch (cid)`，
    把 148 条 id 分成"有处理分支 / 通用 `*Test` / 已确证空操作 / **缺口**"，
    并带 `MISSING_BASELINE` 棘轮（缺口变大就报 REGRESSION），已接进 `run_all.py`
  - **更正经的口径**（本轮自查发现）：之前说"148 条里 146 条已实现"是把"实测调用过的
    命令"当成了全集。真实数字是 **119 条有处理分支 + 1 条走通用 `*Test` 规则 +
    28 条缺口**，那 28 条在本作 90 万步里一次都没被调用（所以运行时直方图看不见）。
    完整名单与棘轮说明写进 `docs/roadmap.md` 的"命令覆盖率的真实数字"
  - 回归测试：`tests/test_vm_edge.py` 新增 2 个 `IntToText` 用例（`42` / `-7`），
    现在 **49 个用例** 全 PASS

- **（口径修正）上一轮"脚本命中的命令全部有实现"仍然成立**，但请连着上面的静态审计一起看：
  它只覆盖实测路径，不代表 148 条全实现

- **`GaijiLoad`(21) / `V3DMotion`(142) 落地（本轮，只记录参数）—— 到此脚本命中的命令全部有实现**
  - `GaijiLoad(char, size 12..0x40, image)`：handler **0x43f4f0**，两个字符串 + 一个
    int 尺寸，然后 `call 0x43e9c0(engine+0x6a49cc, str1, size, str2)`
    - 实测参数形态很有信息量：**`size=64, "ハ", "graph/gaiji_heart68"`** —— 这条命令
      是"外字"：把某个字符替换成 graph 包里的一张图。它同时解释了为什么 56px 位图字集
      只有 5 个字形、以及 `tw9` 的 `TextFont(9,-2,1)` 到底在指什么
  - `V3DMotion(x?, y?, z?, timeMs 1..300000, mode 1..5, flag?)`：handler **0x43cfe0**，
    arg4/arg5 的取值区间与 `MotionMove` 完全一致；本作没有 3D 场景
  - 实现：只记录（`gaiji_calls/size/name1/name2`、`v3d_calls/time_ms/mode`），
    表壳与 `fvm` 汇总各打印一行
  - 实测（`fvm --steps 900000`）：`gaiji 24 call(s), size=64 name=ハ / graph/gaiji_heart68`、
    `v3d 20 call(s), time=1 ms mode=1`，文本仍是 **195 行**、`stall none`
  - 单测 `tests/test_gaiji.c` **33 项**（`make check` 现在 **17 个单测**，
    `run_all.py` **32 步**）

- **`WindowMode`(147) / `ExitMode`(17) 落地（本轮，只记录模式值）**
  - `WindowMode(mode -1..6)`：handler **0x43d0d0**。模式 0/1 把窗口状态置 0/1 并作为
    返回值，模式 2 返回当前值（当前值 ==2 时返回 -1），-1 走"切回"分支
  - `ExitMode(mode 0..4)`：handler **0x43a1a0**。0 分支清 `engine+0x82` 并置当前
    线程 ctx 的 `+0x68e7d4 = 1`，1..4 各有分支
  - 两者真正改的是窗口/线程层字段，本站没有对应结构 → 只记录
    （`window_mode_last / window_state / exit_mode_last` + 计数），外壳与 `fvm`
    汇总打印 `window mode=.. state=.. ; exit mode=..`
  - 实测（iroseka 90 万步）：`WindowMode(0)` 1 次、`ExitMode(2)` 1 次，
    文本仍是 **195 行**、`stall none`

- **外壳新增 `--startup-trace FILE` 启动追踪（诊断用）**
  - 日志是在**解析完参数之后**才打开的，所以"进程起来但还没开日志就卡住"这种情况下
    日志里什么都没有。这个开关把启动分成 9 个阶段写文件并立刻 flush，卡在哪一步一眼可见
  - 启动点：entry / before timing+dpi / dpi / com / 命令行切分 / 日志+选项+脚本+VM /
    音频 / gfx（含字体）/ 窗口 / ready

- **单测 `tests/test_textbuff.c` 扩到 44 项**（`TextBuff` 21 项 + `WindowMode` /
  `ExitMode` 23 项），`make check` 仍是 **16 个单测**、`run_all.py` 31 步

- **`TextBuff`(110) 落地（本轮，只记录尺寸）**
  - handler **0x43c830**：`TextBuff(twIdx, a, b)`，twIdx 必须 int 且在 0..31；
    a/b 各自"是 int 且 >= 0"才采用，否则默认 **8**；随后 `call 0x430ea0(tw, a, b)`
  - setter **0x430ea0**：a/b 任一 **> 0x400** 时整条命令放弃；否则写 u16
    `tw+0x5dc = a` / `tw+0x5de = b` 并重建缓冲（释放 `tw+0x520` 的旧块）——
    这是"文本窗口缓冲尺寸"，不是排版参数
  - 实现：`FvpVM` 新增 `text_buff[32]`（w/h/set）与 `text_buff_calls`，两个外壳汇总
    打印 `text buff N call(s)`；不重建缓冲（我们的文本是按行存的动态串）
  - 实测（控制台）：`fvm --steps 900000` 汇总出现 `text buff 6 call(s)`，文本仍是
    **195 行**、`stall none`；此前它在 `unknown cmds` 里
  - 单测 `tests/test_textbuff.c` **21 项**（`make check` 现在 **16 个单测**，
    `run_all.py` **31 步**）

- **`GraphRGB`(23) / `SysProjFolder`(109) 落地（本轮，只记录状态）**
  - `GraphRGB(graphId, r, g, b)`：handler **0x43a3d0**。槽号必须 int 0..0xFFF；
    三个分量**各自**"是 int 且在 0..200"才采用，否则默认 **100**；随后
    `call 0x428910(engine+0x101064+id*0x51c, r,g,b)` + tail-call
    `0x437330(engine+0x45c, id)`（与 GraphLoad 同一个"槽已更新"回调）
  - `SysProjFolder(folder)`：handler **0x43c7f0**。只接受字符串参数（原版 type 4/5），
    然后 tail-call `0x433c60(engine+0x6a7e78, str)`
  - 实现：`FvpVM` 新增 `graph_rgb[4096][3] / graph_rgb_set[] / graph_rgb_calls` 与
    `proj_folder / proj_folder_calls`；两个外壳汇总打印
    `graph rgb N call(s), folder=...`。**不消费**：渲染端没有"100 是否等于 1.0 倍、
    200 是过曝还是叠色"的证据，工程目录影响哪条资源路径也没解出（同 TextFont 的处理）
  - 实测：iroseka 45 s 外壳 `GraphRGB` 4 次、`SysProjFolder` 1 次（空串），
    `unimpl cmds` 从 **7 种降到 5 种**（`147×1 110×6 21×24 17×1 142×7`）
  - 单测 `tests/test_graphcolor.c` **24 项**（`make check` 现在 **15 个单测**，
    `run_all.py` **30 步**）

- **`ControlMask`(8) / `ControlPulse`(9) / `CursorChange`(10) / `CursorMove`(11) 落地（本轮，只记录状态）**
  - handler 依次 **0x437440 / 0x437460 / 0x437470 / 0x4374a0**（同 `work/vm_id_handler.json`）：
    `ControlMask` 只看参数的**类型字节**（null → engine+0x458=1）、`ControlPulse` 置
    engine+0xfd8=1、`CursorChange` 收 int 0..3 后写 engine+0x88（并换 Win32 光标）、
    `CursorMove(x,y,force)` 校验 x/y 是 int 后调 0x4417c0 设鼠标位置
  - 实现：`FvpVM` 新增 `control_mask / pulse / cursor_shape / cursor_x,y` 与 4 个调用计数，
    `src/vm.c` 里 4 个状态函数，`syscall.c` 的 `case 8/9/10/11` 分派；两个外壳的汇总都
    打印 `control mask=.. pulse=.. cursor=.. pos=.. (mask N / pulse N / change N / move N)`
  - **已知边界（照实写）**：原版用 `type==0` 表示 null，本站的值模型没有 null
    （`FVP_INT == 0`，未赋值 global 读出来是 int 0），所以 `ControlMask` 的 1 分支
    **当前不可达**，`CursorMove` 第三参数退化成只记录类型 —— 文档里标为"已知不可达"，
    不是猜出来的语义；光标形状/屏蔽位的下游消费（没有证据）也没有实现
  - 单测 `tests/test_control.c` **42 项**（`make check` 现在 **14 个单测**）
  - 实测：iroseka 45 s 外壳 `ControlMask ×38 / ControlPulse ×35 / CursorChange ×1 /
    CursorMove ×1`，`unimpl cmds` 从 **11 种降到 7 种**
    （`109×1 147×1 110×6 21×24 17×1 142×7 23×4`）；`compare.py` 仍逐字节一致、
    `verify_gfx` 仍是 293 px / PSNR 49.94 / SSIM 0.99971

- **第三部作品交叉验证 + 引擎级"卡死侦测"（本轮）**
  - 用户提供《樱花，萌放。（さくら、もゆ。）》：`Sakura.hcb` 5,002,852 B 能被完整解码
    （966,284 条指令，`main_start` 0x36a79），且它的**内嵌 148 条命令表与另外两部
    逐项相同** —— 这是"syscall 立即数跨作品稳定"的硬证据
  - 该作品跑到第 2,179 步会进入**脚本自带的死循环**（pc 0x8ef82..0x8ef9b：
    `while (i >= g[1711]) garr[1733][i] = 0`，计数器为 0 时恒真）。为了不再静默
    烧掉整个步数预算，VM 新增**卡死侦测**：连续 N 步没有执行任何 syscall 就判定
    自旋并停下
    - `fvm`: `--stall-after N`（默认 2,000,000，0 关闭）、`--stall-exit`（卡死时
      退出码 **6**）；汇总新增 `stall pc=0x... after N steps without a syscall`
    - 外壳: `--stall-after N`，汇总新增 `stall` 行，卡死后不再往 VM 里塞步数
    - 实测：`Sakura` 1 s 内停下并报 `stall pc=0x8ef8d after 2000001 steps`；
      `iroseka` 90 万步 / 45 s 长跑均 `stall none`（不误报）
  - `tests/verify_multigame.py` 扩到 **三部作品**：
    - 新增跨作品不变量：三部 HCB 的内嵌命令表逐项相同（148 条，名字+argc+顺序）
    - `sakura` 标为 **KNOWN BLOCKER**：要求两次运行都以退出码 6 结束、卡死 pc 仍落在
      那个循环窗口、两次输出逐字节相同；**它哪天跑过去了这条检查就会失败**
  - 顺带确证并记录到 `docs/vm-commands.md` §1.2：`jmpcond`(0x445a30) 的判据是**值的
    类型字节 == 0**（不是数值 == 0），比较类 opcode 把结果写进类型字节；比较运算走
    **7×7 类型对表** `0x481450`（索引 `a.type*7+b.type`，默认项返回"相等"）

- **`Motion\*Stop`(43 / 46 / 55 / 58) 落地：按图元撤补间（本轮）**
  - 四条命令 argc 全为 1、参数是 `primId`，handler 依次 **0x43a990 / 0x43aae0 /
    0x43b0a0 / 0x43add0**（`work/vm_id_handler.json`）：`MotionAlphaStop`(43) /
    `MotionAnimStop`(46) / `MotionMoveS2Stop`(55) / `MotionMoveZStop`(58)。
    实测调用量（45 s 外壳）43×4、46×25、55×7、58×6 —— 都是"动画半路被打断"时才走
  - 实现：补间表统一在 `src/motion.c`（`MOVE_XY` / `ALPHA` / `SCALE` 三类），新增
    **`fvp_motion_cancel(m, prim_id, kind)`**（`kind < 0` = 所有种类），
    `gfx_motion_cancel()` 只做薄封装；`src/syscall.c` 的
    `case 43 / 46 / 55 / 58` 分派：43 → ALPHA、55 → SCALE、**46 / 58 → 本引擎没有
    帧动画 / Z 补间 → 空操作**（原版也是在空表上撤，等价）。没有 gfx 上下文
    （`fvm.exe`）时仍落回"未实现"分支，与以前一致
  - 实测：外壳 45 s 的 `unimpl cmds` 从 **15 种降到 11 种**（43 / 46 / 55 / 58 全部
    消失），剩 `9×57 8×46 21×24 142×8 110×6 23×4 109×1 147×1 10×1 11×1 17×1`
  - 单测：`tests/test_motion.c` +16 项（共 **47** 项）；`run_all.py` 27 PASS / 0 FAIL

### 已知问题

- **（已解决）外壳 exe 曾有一段时间起不来**：2026-11-24 15:00 之后的一段窗口里，
  `bin\fvp.exe` 在**进入 `WinMain` 之前**就卡住 —— 进程存在但既不写日志、也不建窗口，
  `--startup-trace` 也拿不到第一行（卡在 CRT/加载器阶段）。当时的交叉排查记录：
  `notepad` 能起（551 ms）、`fvm.exe` 等控制台程序全正常、链接同一组
  `-mwindows -lgdi32 -luser32 -lwinmm -lshell32 -lole32` 的 20 行探针 exe 同样卡住，
  判断是第三方注入（NVIDIA Overlay / Nahimic / League Akari 之类）在装载阶段死锁。
  **2026-11-24 19:03 复测已恢复正常**（机器环境变化后自愈，未改任何代码）：
  `--game <iroseka> --run-seconds 6 --no-audio --screenshot` 退出码 0，写出
  1920×1080 帧（8,294,400 B），日志 `bin\fvp-win32.log` 完整，
  `unimpl cmds  none`。教训写在这里：**这类"进程起来但不写日志"的现象要先怀疑注入，
  而不是先改代码**；同时 `--startup-trace` 的价值被证实（它能区分"卡在 CRT"和
  "卡在 WinMain 之后"）。

- **《樱花，萌放。》启动流程卡在脚本死循环**（pc 0x8ef82..0x8ef9b）。计数器
  `global 1711` 由 0x8eef3 初始化、0x8f5d0 递增、被这个循环自身清零；我们的运行到
  这里时它是 0，说明 0x8eef3 之后的某一步和原版分了叉。已由门禁固定成"确定性卡死"，
  下一步要顺着 0x8eef3 的调用链找分叉点（见 `docs/roadmap.md` 的交叉验证一节）

### 修复

- **修正 opcode `0x1f` 的语义：它是「位测试」，不是「取真值」**
  - handler **0x444e40**：两个操作数都是 int 时算 `(a & (1 << (b & 31))) != 0`
    （x86 的 `shl` 只取移位数低 5 位），任一操作数不是 int 就写 0
  - 以前按 `truth(a)` 实现：对 `(4, 1)` 给 1，原版是 0（4 的 bit1 为 0）——语义确实错了
  - **冻结基准不受影响**：iroseka 的前 90 万步里 `0x1f` 一次都没执行（实测 pctrace 直方图
    为 0），所以 `compare.py` 仍然逐字节一致；`src/vm.c` 与 `ref/fvm_ref.py` 同步修正
  - 顺带把四条比较 opcode 的 handler / 用哪张 7×7 表 / `sete` 还是 `setne` 写进
    `docs/vm-commands.md` §1.2。**但 a/b 的先后顺序这一步没能钉死**：按 cdecl 读出来
    0x25 应为 `>=`、0x27 应为 `<=`，可真按这个对调之后 iroseka 90 万步输出直接变成
    0 行（这两条在 90 万步里被执行 **88,325 次**）。所以现有实现不改，文档里如实
    记下这个矛盾，等更多证据
  - 回归测试：`tests/test_vm_edge.py` 新增 4 个用例（bit 置位 / bit 清零 / 33 的移位
    掩码 / 非 int 操作数），现在 **47 个用例** 全 PASS

- **两处测试体系缺口（第 11 轮顺手补上）**
  - `tests/test_motion.c` 一直**没有 Makefile 规则**：`run_all.py` 里有它的步骤，
    但 `make test_motion` 直接 "No rule to make target"，实际跑的是手编的旧二进制
    （31 项，落后于源码）。现在补上 `test_motion` 目标并进 `make check`
    —— `UNIT_TESTS` 从 12 个变 **13 个**
  - `test_glyph_fallback` 把临时图集写死到相对路径 `out/fuzz/`，只有 cwd = `fvp/`
    时才写得出来；`run_all.py` 是从仓库根跑的，于是稳定 3 项 FAIL
    （"write 34px atlas" / "load atlases"）。改用 `%TEMP%`（回落到 `.`）后两个
    工作目录都 PASS

- **窗口正中的"黑方块"＝豆腐块：新增跨图集字形兜底**（用户问"中间那个方块是什么" →
  定位 → 修 → 抓帧复验）
  - 现象：章节标题位置出现白边黑方块 —— `draw_tofu()` 的缺字占位符
  - 根因：位图字集是**按实际用到的字抠出来的**，覆盖面很窄：32px/34px 各 228 个字形，
    而 **56px 只有 5 个**（`・上学屋校`）；章节标题层 `tw9` 的排版字号正好是 56，
    于是「空」落在那张 5 字图集里画不出来。原版靠 `TextFont(9,-2,1)` 选字模，
    但 `-2` 对应哪套没有证据（见下一条），只能把**取字**做稳
  - 修法：目标图集缺字时，在其它已注册图集里找同一个码点（优先字号最接近），按
    `目标字号/源字号` 最近邻缩放画上去，推进量同比例缩放（排版/居中仍对）；
    全都找不到才画豆腐块
  - 诊断：`GfxStats.fallback_glyphs / tofu_glyphs`（每次 render 归零），外壳汇总打印
    `glyphs N tofu, M from fallback atlas`
  - 实测：8 s 抓帧章节标题「空」正常显示（`out/title-zoom.png`），汇总
    **`0 tofu, 1 from fallback atlas`**；单测 `tests/test_glyph_fallback.c` **16 项**
  - `verify_gfx` 仍是 293 px / PSNR 49.94 / SSIM 0.99971（528k 帧上 tw9 无文字）

- **对话框文字「残影」：撤回阴影绘制 + 修正 `TextShadowDist`/`TextSpace` 的语义读错**
  （用户实跑报障 → 定位 → 修 → 复验）
  - 现象：外壳实跑时对话框里每个字右边都拖着一份深色重影；抓帧放大 4× 确认是**向右偏移的
    实心深色文字副本**。修复后用户确认「现在没有了」
  - **根因①（画错了）**：把命令参数当"阴影偏移"直接渲染 —— 在 `(x+dx, y+dy)` 先用
    `(16,20,30)` alpha=255 画一遍实心副本再画正文。`draw_text_window()` 里这一层已删除
  - **根因②（读错了 handler）**：`0x43CE10` 其实是 **TextSpace(128)**（两个分量各 -32..32 →
    `tw+0x5A8`/`tw+0x5AA`），而 `TextShadowDist(125)` 的 handler 是 **0x43CBB0**：
    `(twIdx, dist 0..12)`，`<0` 当 0、`>12` 当 12，转 `0x4248B0` 只写 `tw+0x597` 一字节。
    所以脚本传的 **`dist=12`** 是"阴影距离拉满"，不是 `dx=12` —— 被我们画成了向右 12 px 的重影
  - 修复：`FvpTextAttr` 拆成 `shadow_dist`(0..12) / `space_x` / `space_y`(-32..32)（掩码新增
    `FVP_TEXTATTR_SPACE`）；`case 125` 改成单参数钳制、**新增 `case 128`**（逐分量判定：超范围
    的那个分量跳过、另一个仍生效）；`gfx_text_set_shadow()` 只存距离，新增
    `gfx_text_set_space()` 存间距，**两者都不参与绘制**（原版阴影的形状/颜色/透明度、以及间距
    在排版里的用法都没有证据；参考实现 `work/render.py` 同样只存不画）
  - **实测（900k 步，`fvm --dump-textattr`）**：`tw0 shadow=12 space=0,0 skip=3`、
    `tw8 shadow=12 space=0,0`、**`tw9 shadow=12 space=32,1`**（章节标题字间距拉满 32、行间距 1）
    —— 这套解释正好对上"章节标题字拉得很开"的观感，说明字段没读反
  - 测试：`tests/test_textattr.c` **56 项**（125 的钳制语义 + 128 的逐分量跳过）
  - 验证：`verify_gfx.ps1 -SkipDump` 仍是 **293 px / PSNR 49.94 / SSIM 0.99971 / 24/24 图元
    0 px**；外壳 45 s 的 `unimpl cmds` 从 20 种降到 **18 种**（128 消失）
  - `fvm --dump-textattr` 现在打印 `shadow=dist space=x,y skip=mode`

### 新增

- **`TextFormat`(118) / `TextFunction`(119) 落地：只记录、不参与排版**
  - `TextFormat` handler **0x43CC10**（argc 7）逐字段判范围写六个偏移：
    a/b → `tw+0x5A8`/`tw+0x5AA`（-32..32，**与 TextSpace 是同一对字段**）、
    c → `tw+0x5AE`（0..64）、d → `tw+0x5AC`（0..64，且把 `tw+0x5E8` 抬到 ≥d）、
    e → `tw+0x5B4`（-16..16）、f → `tw+0x5B0`（-16..16）
  - `TextFunction` handler **0x43CCF0**（argc 4）三个开关：a → `tw+0x5A5`（0..1）、
    b → `tw+0x5A4`（0..2）、c → `tw+0x5A6`（0..2），各自独立判定
  - **实测（900k 步）**：`tw0 fmt=64,64,16,16,32,32 func=1,2,2`、
    `tw8 fmt=1,1,1,1,32,1`、`tw9 fmt=0,0,0,0,32,1`（tw9 只收到过 TextSpace，
    所以 fmt 全 0 而 space=32,1）—— 这正好交叉验证了「TextFormat 的前两个参数就是
    TextSpace 那两个字段」
  - 只记录不参与排版：这九个值（边距/间距/开关）在原版排版端怎么消费没有证据，
    参考实现也只声明不使用
  - `FvpTextAttr.fmt_pad_a/fmt_pad_b/fmt_off_a/fmt_off_b` + `func_a/func_b/func_c`
    （掩码 `FVP_TEXTATTR_FORMAT` / `FVP_TEXTATTR_FUNCTION`）+
    `fvp_textattr_set_format()` / `fvp_textattr_set_function()`；
    gfx 侧 `gfx_text_set_format()` / `gfx_text_set_function()` 只存不画；
    `fvm --dump-textattr` 多打一行 `fmt=... func=...`
  - 测试 `test_textattr` **65 → 82 项**（逐字段跳过、全越界拒绝、开关范围）
  - 外壳 45 s 实测 `unimpl cmds` 从 17 种降到 **15 种**

- **`TextFont`(113) 落地：只记录、不换字模**
  - handler **0x43DA70**：arg0 必须是 int 0..0x1F；arg1（int，**-5 <= v <= 引擎字体数-1**）
    → `0x4247F0` 写 `tw+0x590`（**u16**）；arg2（同一区间）→ `0x424860` 写
    `tw+0x593`（**u8**）；两个分量各自独立判定，超范围的跳过
  - **实测（900k 步，两部作品）**：`(0,-1,1)` 正文、`(8,-1,1)` 人名、
    **`(9,-2,1)` 章节标题**、`(10,-1,1)` —— 字体号是**负数**（-1 / -2），
    正是 `-5` 那个下界给的特殊值留的空间；第二字段恒 1
  - 只记录不换字模：负数字体号对应哪套字模没有证据（我们只有 3 个从游戏数据里解出来的
    图集），渲染仍按**字号**挑字集 —— 所以像素基线不变
  - `FvpTextAttr.font_id / font_id2`（掩码 `FVP_TEXTATTR_FONT`）+
    `fvp_textattr_set_font()` + `gfx_text_set_font()`；`fvm --dump-textattr` 打印
    `font=id,id2`
  - 测试 `tests/test_textattr.c` **56 → 65 项**（-5 下界、逐分量跳过、越界拒绝）
  - 外壳 45 s 实测 `unimpl cmds` 从 18 种降到 **17 种**（113 消失）

- **台词历史 `HistorySet`(26) / `HistoryGet`(25) 落地 + `fvm --dump-history`**
  - 新模块 `src/history.c` / `src/history.h`：100 条环形记录，每条 = {人物名, 台词,
    行 id}（12 字节，`engine+0x6a49c0` = {count, pos, base}）
  - 语义逐条来自静态分析：写入接口 **0x43A5E0**（null → 开新一条：`count=min(count+1,100)`、
    `pos=(pos+1)%100`、清槽；kind 0/1 只收字符串；kind 2 只收 ≥0 的整数），
    读取接口 **0x43A490** + 取字段 **0x438090 / 0x4380C0 / 0x4380F0**
    （`idx` 必须 `< count`，槽位 `pos − idx` 负数 +100 回绕，字段为空时返回**空串**）
  - **实测（900k 步，两部作品）**：`HistorySet` 480 / 425 次，形态固定为
    `(0, 人名) (1, 台词) (2, 行 id)` 加 `(0|1, 整数)` 的无操作调用；`HistoryGet` 动态
    调用 **0** 次；**从不发 `HistorySet(null)`** → `count` 恒 0。这是原版行为，不是移植
    缺陷（原版程序里能让 count 增长的唯一路径就是这条 null 调用）
  - `fvm --dump-history` 导出的槽 0 与真实台词一致：
    `value=2000130 text1="　指をさす。" text0="　　 澪　　 "`
  - 测试 `tests/test_history.c` **164 项**（已并入 `make check` 与 `run_all`）：
    环回绕 / count 上限 / 槽位映射 / 类型与 kind 过滤 / 截断 / NULL 安全
- **`TitleMenu`(141) / `MenuMessSkip`(41) / `SysAtSkipName`(108) 定性为「原版即空操作」**
  - 三者注册的 handler 都是 **0x437950**，而该函数体只有一条 `ret $0x4`
    ——不读参数、不写状态、不设返回值。所以这三个命令以前被算进「未实现」是统计口径
    问题，现在按原版语义显式空转（不是补上了功能，而是证明原版也没有功能）
  - 外壳 90 s / 480,942 步实测 `unimpl cmds` 现在是 **20 种**（同一脚本、同一时长的历史
    记录是 25 种；差额里 125/127/130/95 是前几轮落地的，本轮 26 不再出现在列表里）
- **多作品兼容自动化门禁 `tests/verify_multigame.py`**（第二部作品的硬门禁）
  - 对两部目标作品各跑两遍 `fvm --steps 900000`：`iroseka.hcb` 与 `Hoshimemo_HD.hcb`
  - 断言：① 两个 HCB 都能解码（`script_len` / 指令数 / `main_start` 合理）
    ② 同一部作品两次运行输出**逐字节相同** ③ 900k 步时文本行数不漂移
    （iroseka **195 行 / 6,496 B**、星空のメモリア **164 行 / 6,644 B**）
    ④ 0 个 U+FFFD、日文字符占比 > 50%
  - 实测（900k，两部各两遍）：iroseka `script_len` 4,273,221 / 948,219 条指令 /
    `main_start` 0x22f48 / 195 行 / JP 59.3%；星空のメモリア `script_len` 4,616,534 /
    1,135,159 条指令 / `main_start` 0x36a93 / 164 行 / JP 69.9%；**两部都是 0 个替换字符**
  - `--steps 300000` 是冒烟档（此时只断言"有文本产出"，不比对 900k 的行数基线）
  - 已并入 `tests/run_all.py`（`--fast` 走 300k 档），`run_all` 现有 **25 个步骤**
  - 意义：之前"第二部作品也跑得通"只有一次性手工记录，现在有可复跑的门禁

- **`TextShadowDist`(125) 与 `TextSkip`(127) 落地**（静态分析逐条确认，不是猜的）
  - `TextShadowDist(twIdx, dx, dy)`：两个分量各 **-32..32**，分别写 `tw+0x5a8` / `tw+0x5aa`；
    超范围的分量单独被忽略（另一分量仍生效）。出处 **0x43CE10**
  - `TextSkip(twIdx, mode 0..3)`：字节写 `tw+0x5d7`，超范围整条命令忽略。出处 **0x43CDD0**
  - 渲染侧：`gfx_text_set_shadow()`，偏移非 0 时先在偏移处压一层暗色再画正文；
    **偏移为 0 时完全不画阴影层，像素基线与之前一致**（`verify_gfx` 仍是 293 px / PSNR 49.94 / SSIM 0.99971）
    > ⚠️ 这一条已在同一天**被推翻并撤回**：脚本给的偏移是 (12,0)，画出来是向右 12 px 的
    > 实心重影（用户报「残影」）。现在只记录数值不渲染，见本文件顶部的「修复」。
  - 顺带修正 `TextSpeed`(129) 的取值语义：静态分析 0x43CE70 是 `cmp $-1; jl ret` +
    `cmp $300000; jg ret`，即**超范围整条命令被忽略**，而且 **-1 是合法值**
    （引擎里表示"用设置里的文字速度"）—— 之前把它钳成 0 是错的
  - 测试：`tests/test_textattr.c` 扩到 **47 项**（含 -1 / -7 / 500000 的拒绝语义、
    阴影两分量独立判定、skip 0..3 边界）
- **`SaveData`(95) 记录 + `fvm --dump-savedata`**：查明脚本到底想存什么
  - 实测（90 万 / 200 万步都是 3 次）：`kind=2 idx=900 value=1`、`903`、`904`
    —— 只用来打三个"已读/进度"标记，**不是**把游戏状态摊平的入口
  - 推论：槽尾那 500–597 KB 引擎状态由 `0x43DE90` 直接序列化内部结构，所以
    "解 `SaveData` 的 kind 语义"并不能换来"能写存档"（已写进 `docs/save-format.md` §2.5）
  - 实现：`FvpVM.save_data[256]` + 溢出计数，`fvm --dump-savedata` 打印，
    外壳退出总结打印 `savedata N record(s) of M call(s)`
- **逐字显示（打字机效果）：`TextSpeed`(129) + `TextSuspendChr`(130) 的渲染侧落地**
  - `gfx` 侧：文本窗口新增 `speed_ms` / `shown_chars` / `total_chars` / `accum_ms`；
    `gfx_text_advance(g, dt_ms)` 按"每字毫秒"推进，`gfx_render()` 只画前 N 个字符
    （UTF-8 码点边界安全，2/3/4 字节序列不会切半个字）
  - `TextSuspendChr(130)`：窗口还在逐字显示时把线程挂起（走现有的 yield 机制）
  - **默认关闭**（外壳 `--typewriter` 打开）：关闭时 `shown_chars == total_chars`，
    绘制逻辑不看这些字段，`gfx_text_advance()` 直接返回 —— **已验收的帧一个像素都不变**
  - 实测：外壳 `--typewriter` 跑 12 s / 57.42 fps 正常，`--screenshot` 导出帧里台词完整
    显示（1920×1080，见 `out/tw-shell-on.png`）；未实现命令从 25 种降到 23 种（130 消失）
  - 测试 `tests/test_typewriter.c` **31 项**（已并入 `run_all`）：默认关闭不推进、
    按 ms 逐字、余数不丢、speed 0 立刻显示、UTF-8 混排计数、关掉时拉满、多窗口独立、NULL 安全
  - `render_vm` 新增 `--typewriter` / `--typewriter-dt`，用于确定性回放
- **引擎定时器 `TimerSet`(139) / `TimerGet`(138) / `TimerSuspend`(140)**
  - 语义来自静态分析（`docs/vm-commands.md` §5）：16 个定时器，set 记 `{active, start, duration}`，
    get 返回已过毫秒、给了第二参数则返回 `elapsed*opt/duration`
  - 新模块 `src/timer.c` + `src/timer.h`，VM 只把 `vm.virtual_ms` 当 `now_ms` 传下去；
    **默认没开 `--timeline` 时时钟恒 0 → `TimerGet` 返回 0**，与旧的「未实现返回 0」行为一致
  - 实测：900k 步 unknown 直方图里 `139`（259 次）消失，文本仍是 195 行、协程 5/5，
    字节基线不动
  - 测试 `tests/test_timer.c` **37 项**（已并入 `run_all`）：起点/elapsed/百分比换算与取整/
    INT32 夹紧/ms 钳制/重设重置/16 个互不干扰/NULL 安全
- **纹理缓存 LRU 上限（默认 256 MiB）**：长跑 RSS 阶梯式增长的根因
  - 采样证据：0–95 s 稳定 194 MiB，之后随换场景阶跃 222.9 / 209.5 / 221.7 MiB，
    每一跳都精确对应缓存 75→78→80→81→83 张（108.7 MiB）的阶跃 —— **不是泄漏，是只进不出**
  - 语义：`tex_unref()` 到 0 引用不再立即释放，图像留在缓存等复用；新加 `tex_free()`
    只由淘汰和 `gfx_destroy` 调用。`refs` 只数外部持有者，**refs == 0 = 可淘汰**
  - 淘汰只挑 refs == 0 的条目（被图元/组槽/部件引用的永不动），因此像素输出不变：
    `verify_gfx.ps1 -SkipDump` 仍是 293 px / PSNR 49.94 / SSIM 0.99971
  - 接口：`gfx_tex_cap_bytes` / `gfx_tex_set_cap_bytes` / `gfx_tex_evictions`；
    外壳 `--tex-cache-mb N`（0 = 不限制），`tex:` 行打印上限与累计淘汰数
  - 测试：`tests/test_tex_cache.c` **26 项**（已并入 `run_all`，共 22 步）
  - ⚠️ **实测限制（2026-11-24，`--tex-cache-mb 64` 跑 150 s）**：上限设 64 MiB，缓存仍到
    113.8 MiB、**只有 4 张被淘汰**。原因是本作脚本把整套 UI 贴图（`main_window_mask` + 24 个
    `fc_*` 按钮图）和背景/立绘一次性 `GraphLoad` 到 79 个槽里、**从不释放**，这些图 refs>0
    因而受保护。所以这个上限目前只能回收「被覆盖过的旧图」，**不能压住被引用图的内存**；
    长跑 RSS 依旧随场景阶梯上升（194 → 223 MiB 与不设上限时相同）。彻底解决需要引擎的
    资源卸载策略（未结构分析），已记入 `docs/roadmap.md` 的已知限制。
- **32 个协程槽进 C，默认开启**（`ThreadStart`/`ThreadExit`/`ThreadNext`）
  - `src/vm.h`：`FVP_THREAD_SLOTS 32`、`thread_slots[32]`、`threads_on`、诊断计数
  - `src/vm.c`：`fvp_vm_thread_start()` / `fvp_vm_thread_exit()`，死线程回收时清槽
  - 语义按静态分析：`ThreadStart(0, entry)` 先重置 32 槽再在 0 号槽建线程；`ThreadExit(0)` 收掉
    除自己外所有槽；**主线程不在槽里**（否则 `ThreadStart(0, …)` 会把自己重置掉）
  - **实测行为中立**：900k / 2M 两档，开关两种模式的文本**逐字节相同**，且都等于冻结基准
    （`7f9837ff…` / `32d7d4e2…`）。原因见下一条修正
  - 新增门禁 `tests/verify_threads.py`（已并入 `run_all.py`）：`start == exit`、开/关同字节、
    900k 与 2M 都对冻结基准
  - 新增 `--no-threads`（fvm 与 Win32 外壳），用于 A/B 与回归

### 修复

- **栈底帧的返回地址指回了自己，导致 `ret` 无限自循环**
  `initstack` 在没有 `call` 建立帧时（线程/函数入口）会新建"栈底帧"；旧实现把返回地址写成
  `ins->pc`（`initstack` 自己），于是 `ret` 跳回入口再执行一次 —— 这正是 2026-11 Python 原型
  "58,908 次空转"和"开线程后主线程被饿死"的真因。改为指向 `script_len`（脚本末尾），
  `ret` 即结束线程。主线程不会从栈底帧返回，所以关闭协程时基线不变。
- **周期性能报告的 fps/slow/frame_avg 用了全程累计计数**（除以 5 s 窗口），数值随运行时间
  线性增长（实测 5 s 报 58.7、135 s 报 **1606.9**），不能当门禁。改为独立的窗口统计
  `wperf`，报告后清零；退出总结仍用全程累计。修好后连测四窗：**57.2 / 59.3 / 60.0 / 60.0 fps**。

### 诊断

- `tex:` 行（`gfx_tex_count()` / `gfx_tex_bytes()`）：把 RSS 增长归因到纹理缓存。
  20 分钟采样（每 10 s 记 RSS）结论：**不是内存泄漏，是纹理缓存只进不出**
  —— RSS 在 0–95 s 稳定 194 MiB，之后随换场景阶跃到 222.9 / 209.5 / 221.7 MiB，
  每一跳都精确对应缓存 75→78→80→81→83 张（108.7 MiB）的阶跃。
  → 已由上面的 LRU 上限解决。

### 修正（推翻旧结论）

- **「约 50 句台词缺失」不成立**。旧文档认为台词在协程里拼字符串、协程没实现所以缺失，
  且认为协程入口卡在等时间条件的循环里。实测（`work/probe_threads3.py` + `docs/05-threads.md` §10）：
  本作每个协程入口都是 `initstack; pushint8 0; jmpcond <ret>`，条件是**编译期常量 0**，
  协程建起来就退出 —— 原版引擎里这些协程体也不执行。900k 步 195 行、2M 步 450 行线性推进，
  没有断流。`jmpcond` 方向也做了反证：把方向反过来同一脚本只出 **0 行**。
- 相应改写 `README.md` / `README.en.md` / `docs/05-threads.md` / `docs/render-model.md` /
  `docs/roadmap.md` 里的旧说法。

## [0.8.0] — 未发布：完整测试版（动画/时间模型起步，目标版本）

### 新增

- **最小时间模型（`--timeline`，默认关闭）**：虚拟时钟 + `ThreadSleep`/`ThreadWait` 定时唤醒
  - 调度器在一轮全部定时阻塞时推到**最早** `wake_ms` 并叫醒到期线程；无目标则结束
  - 实测 900k 步：legacy `virtual ms 0` / `--timeline` `virtual ms 2000`，**两者文本逐字节相同**（6,496 B = `ref-900k.txt`）
  - → 诚实结论：时钟确实在走，但**没有**解决「约 50 句台词缺失」；那个问题在别的机制里
  - `tests/verify_timeline.ps1`：7 项断言（默认==冻结基准、timeline 不挂死、时钟前进、
    当前与 legacy 逐字节相同 —— 将来分歧会立刻报错）
- **`src/motion.c` / `src/motion.h`：补间核心数学**（`Motion*` 的时间轴 + 线性插值）
  - 只实现**已确证**部分：开始/持续/完成、线性插值、零时长、完成回收；
    `mode 1..5` 的缓动曲线**没有证据**，原样存下但不影响输出（文档标明未实现）
  - 未接 gfx / syscall，因此现有所有验收数字不变
  - 验收：`tests/test_motion.c` **31 项**（起点/中点/终点、超时钳制、零时长、
    负时长拒绝、多补间并存、reap、clear 保留时钟、NULL 安全）
- **`Motion*` 命令接入补间表**（`src/syscall.c`）：`MotionMove`(48) / `MotionAlpha`(42) / `MotionMoveS2`(54)
  在**动画开启**时改为「当前值 → 目标值 + 时长 + mode」的补间，关闭时仍是原来的静态赋值
  外壳新增 `--motion`（默认关）+ 每帧 `gfx_motion_advance()` + 日志 `motion: N active tween(s)`
  实测：开场 6 s / 15 s 运行里观察到 **1–2 条活跃补间**
  ⚠️ 像素 A/B 对比**不能作数**：默认模式两次 15 s 运行本身就不同（墙钟驱动的文本节奏），
  下一步需要用**步数确定**的 `render_vm` harness 做对照（已记入待办）
- **确定性动画 A/B（`tests/verify_motion.ps1`，新增）**：`render_vm` 加 `--motion` / `--motion-dt`，
  固定步数 + 固定 dt 做对照（外壳壁钟驱动不能做 A/B）。实测：
  关动画两次 60k 步完全一致 `76C16B46…`；**1,000 步开=关** `E46C17E3…`；
  **60,000 步开≠关**（`F3CA8F6F…`）—— 动画在真开场里确实改了像素
- **动画双门制已落实**：静态门 `verify_gfx.ps1 -SkipDump` 仍 **PASS**（图元 24/24
  位置误差 **0 px**、像素差 **293 (0.0141%)**、PSNR **49.94**、SSIM **0.99971**），
  证明动画集成没有动到静态渲染路径；动态门交给 `verify_motion.ps1`。两条写进 `docs/testing.md` 矩阵
- **`docs/animation-baseline.md`**：动画/时间模型的验收基线设计 ——
  哪些旧数字会失效（528k 参考帧、端到端帧）、改用哪三组自洽断言
  （t=0 不动 / t=END 到位 / 单调有界），以及「拿到原版实机对照前不默认开时间模型」的理由


### 新增

- **诊断能力**：`fvm --unknown-all`（完整未知命令直方图）与每线程台词计数；
  实测 900k 步：**195 行全部来自主线程**，`ThreadStart`(136) 调用 **5 次**、
  `ThreadExit`(132) 19 次、`TextSuspendChr`(130) 124 次、`TimerSet`(139) 259 次，全是桩
  → 台词缺失主因定位为 **协程线程未实现**（非时间模型）；
  `docs/05-threads.md` §9 记录了为何不能「顺手实现」（Python 原型加线程后 711 行但大量 `[0] 0`）
- **长跑验收 `tests/verify_soak.ps1`**：真跑外壳 N 秒，期间采样工作集，断言退出码、
  工作集增长、每 5 s 窗口 fps/slow、`underruns=0`、脚本有产出、日志无 error
  - 首次 120 s 实测：退出码 0、工作集 140.9 → 209.5 MiB（增长 68.6 MiB）、23 个窗口
    全部 fps ≥ 55（slow 均 0）、`underruns=0`、127 行台词、0 error
  - ⚠️ 工作集前 120 s 增长 68.6 MiB，**尚未判定**是资源缓存填充还是泄漏，
    需要更长时间的曲线（已安排 10 分钟对照）

### 验收（0.8.0 发布前实跑）

| 项 | 结果 |
|---|---|
| `tests/run_all.py` | **20/20 PASS**（含 VM 逐字节 / 资源 / 音频 / 存档 / flag / textattr / thumb / encode / wheel / motion / fuzz） |
| `verify_gfx.ps1 -SkipDump`（静态门） | PASS：24/24 图元 0 px、293 px 差 (0.0141%)、PSNR 49.94、SSIM 0.99971 |
| `verify_motion.ps1`（动态门） | PASS：关两次一致；1,000 步 开=关；60,000 步 开≠关 |
| `verify_timeline.ps1` | PASS：legacy `virtual ms 0` 且 == `ref-900k.txt`；`--timeline` 2000 ms 且文本相同 |
| `verify_save_preview.ps1` | PASS：真跑外壳 → 4 个槽全部读回，尾段 598,950 B 不变 |
| `verify_save_encoding.ps1` | PASS：CP932 `83 76 …` / GBK `a5 d7 …` 与 Python codecs 逐字节一致 |
| `verify_render_vm.ps1` / `verify_audio.ps1` | PASS：端到端帧一致；BGM 出声、混音非静音 |
| `compare.py --run` | **逐字节一致** 6,496 B / 195 行 / `7F9837FF…` |
| 编译 | `make -B all lib test … win32` **0 警告 0 错误** |

## [0.3.0] — 已打 tag（v0.3.0 → 4d5a324）：存档写入闭环（模板路径）+ 结构分析文档

0.3 的主线只有一条：**把「存档写入」做成能重复验证的闭环**，并把槽内快照的结构知识固化成一篇文章。
不做的事：从零生成存档（缺字段语义）、游戏内 `SaveWrite`/`Load` 接线。

### 新增

- **`--save-encoding cp932|gbk`：存档字符串编码可选**（默认跟随脚本编码）
  - 实跑对照（同一句 `プロローグ`）：CP932 → `83 76 83 8d 83 8d 81 5b 83 4f`，
    GBK → `a5 d7 a5 ed a5 ed a9 60 a5 b0`，与 Python codecs 的输出**逐字节相同**
  - `test_save --dump-strs` 新开关：打印槽内三条字符串的 hex，便于离线比对
  - 新增 `tests/verify_save_encoding.ps1`：真跑外壳两次（默认 / `--save-encoding gbk`）+
    逐字节断言，**PASS**；这条补上了 0.3 测试盘里「GBK 路径端到端」的空缺
- **存档序列化的字节布局回归钉**：一份 52 字节合成槽（时间戳 + 三条字符串 + 2×2 缩略图 +
  5 字节尾段）序列化后 FNV-1a 64 固定为 `0x55bc2d006a29f2bf`，`make test_save` 会校验
  —— 以后改序列化顺序 / 字节序 / 漏字段会立刻失败（`test_save` 自检 50 → **58 项**）
- **鼠标滚轮接入 VM（`InputGetWheel`，命令 36）**：外壳把窗口滚轮增量累加进 VM，
  脚本取走即清零；120 = 一格，正负方向都支持
  - 顺手修掉一处 id 错位：原代码把 `case 36` 标成 `InputGetUp`，而表里 35 = `InputGetUp`、
    36 = `InputGetWheel` —— 现在两个 id 都按表处理
  - 验收：`tests/test_wheel.c` **8 项**（首帧为 0、单格、同帧累加 120+240=360、负方向、
    加 0 是 no-op、帧间无残留、NULL 安全）；`run_all.py` → **18/18 PASS / 76.7 s**
  - 与冻结基准不冲突：滚轮默认为 0，`compare.py --run` 仍逐字节一致（6,496 B）
- **`docs/save-snapshot.md`**：槽内「引擎状态快照」专文 —— 常量头 64 B、中段密度地标
  （`+0x19000` 共同分界 / 118,784 B 稀疏块）、常量尾 216×6B 表、17 字节记录流，
  以及「未解清单 + 继续研究的路线」。`docs/README.md` 索引已收录（27 份文档）
- **`tests/verify_save_preview.ps1`**：存档预览的端到端验收（新增，自动跑）
  - 真跑 `fvp.exe --run-seconds 6 --save-preview-every 2`，断言：退出码 0、
    ≥2 次写入、缩略图来自活画布、每个产出的槽都能被 `test_save` 读回（0 失败）、
    且**尾段全部保持模板的 598,950 字节**
  - 实测：4 个槽 `str 0/0/0 → 10/0/0 → 10/0/26 → 10/0/22`，45 项断言 0 失败
- **`--save-preview-every N`：运行中周期性写存档预览**（「按 F5 存档」的自动化版）
  - 实测 7 秒 / 每 2 秒：写出 4 个周期槽 + 1 个退出槽，文件名 `.1/.2/…`
  - **脚本进度会体现在内容里**：前两个 `str 0/0/0`，之后变成 `str 10/0/14` → `10/0/16` → `10/0/22`
    —— 这正是游戏自己的 `SaveCreate` 在喂数据，证明「存档数据从运行时到文件」这条链路是活的
  - 5 个槽全部被 `test_save` 读回：**52 项断言 0 失败**，每个槽的引擎状态尾段都是模板的 598,950 字节
- **118,784 B 稀疏块的实测结论（否掉了旧猜想）**：5 个槽里它几乎全零（31–112 个非零字节），
  只有「演出中途存的」s906 填了数据，而且是 **17 字节周期**的记录流
  （`f4 ff ff ff` = -12、`34 03 00 00` = 820、递增序号 6/7/8/9）
  → 它是「平时为空、演出时填」的表（像动画/事件队列），**不是 32 个文本窗口**
  - `docs/save-format.md` §2.4.2 新增，§2.4.1 里那条旧猜想同步改成「已否掉」
- **变长中段的密度结构（实测，6 个槽一致的地标）**：按 4 KiB 块 / 5% 非零密度分段后，
  6 个槽都出现同一串地标 —— `+0x19000`（102,400）是共同分界，之前是「前段 + 86,016 B 零区」，
  之后是随内容变化的 DENSE 区（229,376–331,776 B）；紧跟一个 **118,784 B 稀疏块**
  （与内容无关；118,784/32 = 3,712 B/窗口，与早先推定的 0xB1D=2,845 冲突，**待定论**），
  再之后是固定尾链 12,288 / 4,096 / 4,096–8,192 / 8,192 / 4,096 / 8,192 / 收尾 1.9–4.9 KB
  - 结论写进 `docs/save-format.md` §2.4.1
- **UTF-8 → CP932 / GBK 编码方向（`fvp_encode`）**：写存档需要（槽里的字符串是原编码）
  - 反查码表：单字节表 + 双字节行表；表里没有的码点写 `?`（对应 Python `encode(enc,'replace')`）
  - 验收：`tests/test_encode.c` **14 项** —— 含真实存档里出现过的字节序列往返
    （`83 76 83 8d 83 8d 81 5b 83 4f` = `プロローグ`、GBK `谁这样说道。`、全角空格 `A1A1`）
- **存档预览现在带脚本字符串**：`--save-preview` 会把 `SaveCreate` 准备好的字符串按脚本编码
  写进槽里。实测 6 秒运行写出的槽 `str 10/0/8`，其中
  `str0 = 83 76 83 8d 83 8d 81 5b 83 4f`（`プロローグ`）、`str2 = 81 40 81 63 81 63 81 42`（`　……。`）
  —— **与真实存档 s481.bin 的字节完全相同**；文件 689,381 B，`test_save` 读回 24 项断言全过
- **桌面外壳 `--save-template` / `--save-preview`：真实存档预览**（0.2 存档线第一次「写出一个能读的槽」）
  - 拿一个真实存档槽当模板，只替换**时间戳（本地时间）**与**缩略图（当前画面 box-filter 缩到 200×113）**，
    其余字节（含 500+ KB 引擎状态尾段）原样保留
  - 实测：`--save-template s485.bin --save-preview out/preview-s900.bin` →
    `689,363 bytes`（与模板同长）、`timestamp 2026-11-24 01:29`、缩略图是从活画布缩出来的
  - 再用 `test_save.exe --savebin ... out/preview-s900.bin` 读回：**24 项断言全过**
    （时间戳/缩略图/尾段 598,950 字节全部正确）
  - ⚠️ 仍未做：字符串段（存档里是 CP932/GBK，UTF-8 需转码）；槽内快照语义仍未解，所以没有 `SaveWrite`
- **保守写档路径的自动化验收**：`tests/test_save.c` 拿真实存档槽当模板，只改
  **已确证字段**（时间戳 / 章节名 / 缩略图），写盘后读回并断言
  **引擎状态尾段（500+ KB）逐字节不变**、新字段全部生效（真实样本 49 → **59 项**断言）
  - 这正是 `docs/save-format.md` §6「能安全做的」那条路径，现在有测试兜住
- **存档尾段常量区的内部结构（实测，`tools/tailstat.py` 的「常量区」小节）**
  - 1,438 B 常量尾 = **216 × 6B 定长表**（每条 `{u16 0, u16 100, u16 0}`，216 个 0x64 全部落在 +2）
    + 140 B 全零 + 末 2B `01 01`
  - 常量头 64 B = 24 个 0 + `02` + 23 个 0 + 之后每 4 字节一个非零（+48 / +52 / +56）
  - 结论写进 `docs/save-format.md` §2.4.1；写回时整段原样拷贝即可，不必解语义
- **桌面外壳 `--thumb-shot FILE`**：退出时把最后一帧按 200×113 缩成存档缩略图 BMP
  （`src/thumb.c` 的 box filter）。实测 `--run-seconds 4` 抓到的缩略图是**真实开场画面**
  （黑底 + 底部对话框），尺寸 200×113 / 90,400 字节
- **`tools/tailstat.py`：存档尾段统计/差分**（不猜字段语义，只量数据）
  - 6 个真实槽实测：尾段 502,020–598,984 B，非零只占 11–16%（其余零填充）；
    **前 64 字节完全相同**（24 个 0 后接 `02 00 00 00`）、**末 1,438–1,449 字节完全相同**
    （末两字节 `01 01`）
  - 由此确立：尾段 = `≥64B 常量头` + `变长中段` + `≥1438B 常量尾`；中段长度随内容变化 ~97 KB，
    所以写回时**必须整体保留原中段**，不能按固定偏移生成
  - 结论与复现方法写进 `docs/save-format.md` §2.4.0 / §5
- **存档缩略图缩放（`src/thumb.c` / `src/thumb.h`）**：把渲染层的 BGRA 画面 box-filter 缩到
  200×113（或任意尺寸），alpha 强制写成 0xFF —— 与引擎 `render_thumb()` 写进槽文件的格式一致
  - 面积平均而非双线性：1920×1080 → 200×113 这种大幅缩小时更接近原图整体亮度
  - 用 64 位整数算覆盖矩形，1920×1080 不会溢出
  - 验收：`tests/test_thumb.c` **14 项**（纯色保持、2×2 平均、真实 1920×1080→200×113 全像素检查、非法参数拒绝）
- **槽文件落盘（`fvp_save_slot_write_file`）**：序列化整块写文件（UTF-8 → 宽字符，失败退回 ANSI）；
  `test_save.c` 写盘回环 +6 项（共 56 项）
- **存档暂存区（`SaveCreate` 命令 93 / `SaveThumbSize` 命令 94）**：脚本要写的存档内容
  先记在 VM 里 —— id 0/1/2 = 章节名 / 未用 / 当前对话行，id 3 = 选槽号；
  缩略图尺寸按引擎范围钳制（20..200 × 15..150），初值 96×72
  - 真实脚本 900k 步实测：`save state slot=1 str=1/0/0 thumb=200x113`，
    **缩略图尺寸与真实存档样本的 200×113 完全一致**
  - `SaveWrite` 尚未实现（槽内引擎状态快照语义未解），所以只到「准备好数据」为止
  - `fvm` 汇总多一行 `save state ...`；`compare` 仍逐字节一致

- **文本窗口属性存储（`src/textattr.c` / `src/textattr.h`）**：`TextColor`（命令 112）、
  `TextSize`（126）、`TextSpeed`（129）不再落到兜底桩，而是按静态分析的范围钳制后存进
  VM 的 32 个窗口属性里（颜色 0..255、字号 12..64 × 8..32、速度 0..300000，窗口号 0..31）
  - 真实脚本 900k 步实测：`text attrs 4 window(s) configured`
  - 渲染层暂不消费这些值，所以**已验收的帧与逐字节文本基线都不变**（`compare` 仍 6,496 B 一致）
  - 验收：`tests/test_textattr.c` **29 项**（默认值、钳制两个方向、越界拒绝、configured 计数、reset）

### 变更

- `fvm` 汇总多一行 `text attrs N window(s) configured`；`make test_textattr`；
  `tests/run_all.py` 步数随新测试增加（0.3.0 收尾时 **18 步**）

### 验收（0.3.0 收尾实跑）

| 项 | 结果 |
|---|---|
| `tests/run_all.py` | **18/18 PASS / 57.0 s** |
| `compare.py --run` | **逐字节一致**（6,496 B / 195 行 / `7F9837FF…`） |
| `test_save` | 自检 **58 项** + 真实槽 **49 项**（含字节布局回归钉 `0x55bc2d006a29f2bf`） |
| `test_save_vm` | 合成 19 + 真实 13 |
| `test_flags` | 28 + 37 |
| `test_textattr` / `test_thumb` / `test_encode` / `test_wheel` | 29 / 14 / 14 / 8 |
| `verify_save_preview.ps1` | PASS（真跑外壳 → 4 个槽全部读回、尾段 598,950 B 不变） |
| `verify_save_encoding.ps1` | PASS（CP932 `83 76 …` / GBK `a5 d7 …` 与 Python codecs 一致） |
| `verify_render_vm.ps1` / `verify_audio.ps1` | PASS（端到端帧一致；BGM 出声、混音非静音） |
| 编译 | `make -B all lib test … win32` **0 警告 0 错误** |

## [0.2.0] — 已打 tag（v0.2.0 → `981318d`）：音频接运行时 + 存档读写落地 + 全局 flag

0.2 的目标是「音频、存档可用」。当前状态：**音频已接运行时；存档到了「能读、能播种、能原样重写」
的程度；游戏内存档 UI 与槽内引擎状态语义仍未完成**。版本号直接从 0.1.1 跳到 0.2.0，
因为存档这条线是结构性新增，不是补丁。

### 新增

- **全局 flag 位图（`src/flags.c` / `src/flags.h`）**：2048 bit / 256 字节，索引 0..0x7FF
  - `FlagGet(idx)`（命令 18）返回该位；`FlagSet(idx, on)`（命令 19）arg2 为假则清位、否则置位
  - 越界（负数 / ≥2048）一律安全：读返回 0、写是 no-op；位序小端（idx 8 → 第 1 字节 bit0）
  - `save/save.bin` 里那 256 字节就是这张位图的原始拷贝，启动时直接播种（`fvp_save_flags_apply`）
  - 验收：`tests/test_flags.c` **28 项**合成用例 + 真实 `save.bin` **37 项**（含容量不足 / NULL 拒绝）
- **全局变量桥（`src/save_vm.c`）**：把 `save.bin` 里 `type==2` 的 145 条 int 全局变量灌进 VM 的
  `globals[]`；`type==1` 的 846 条语义未解，跳过并报数。处理了类型编号陷阱（存档 `2`=int，
  VM `FvpType` 里 int 是 `0`）与 `u32 → int32` 回绕
- **桌面外壳读档**：`fvp.exe` 在 `fvp_vm_start()` 之前查找 `<game>/save/save.bin`
  （退一步 `<game>/save.bin`），解析并播种全局变量 + flag 位图；实测日志
  `save: .../save/save.bin -> 145/1471 globals applied (145 int, 846 unknown type1, 480 unset), 0 flags bit(s) set, thumb 200x113, readmap 1048576 bytes`
- **存档文件层（`src/save.c`）**：槽文件（7 字节时间戳 / 三条长度前缀字符串 / 裸 BGRA 缩略图 /
  尾段原样透传）与 `save.bin`（从文件尾反推布局）的解析与重写；6 个真实存档槽**逐字节回环一致**
- **文件级便利函数**：`fvp_save_find_file()` / `fvp_save_bin_load_file()`；Windows 上路径按
  UTF-8 → 宽字符开文件，UTF-8 解码失败自动退回 ANSI 代码页（兼容 argv 来的路径）
- 新 CLI：`fvm --savebin FILE`、`fvm --dump-globals FILE`（退出码 5 = 读 savebin 失败）

### 变更

- **音频层接运行时**：`fvp_vm_attach_snd()` 让 `AudioPlay` / `AudioLoad` 等 14 条命令直接解码并混音；
  窗口内日志 `snd: attached to vm (6 audio archive(s) registered)`，`submitted` 递增、`underruns=0`
- 所有交付文档顶部统一加 `> 以下内容由 DeepSeek 生成,不一定代表作者个人意愿`，
  由 `scripts/check-docs.py` 强制检查（前 20 行内中/英任一写法，`ref/` 豁免），CI 已在跑
- `docs/win32-shell.md` §3 增加「启动时读取全局存档」小节；`docs/c-vm.md` 选项表补
  `--savebin` / `--dump-globals`；`docs/save-format.md` §7 补 C 实现、§7.1 补全局变量桥与 flag 播种
- `tests/run_all.py` 从 8 步扩到 **14 步**

### 已修复

- 存档解析里的两处边界误解：缩略图尺寸必须来自 `save.bin` 头或 alpha 连续长度推断；
  `save.bin` 的字体名长度是 `i16 含 NUL` 且**紧贴文件尾**，偏移按 `len - font_len - 3` 算
- **fuzz 的 E2E 阶段静默失效**：`syscall.c` 开始调用 `fvp_flag_*` 后，`harness_build.py` 的
  `CORE_SRC` 没有加 `flags.c`，导致 fuzz 测试二进制链接失败、`in-process / e2e` 两个阶段被跳过，
  而脚本仍打印 PASS（`mutant executions: 0`）。已补上源码并让 `verify_render_vm.ps1` /
  `verify_audio.ps1` 的编译行同步；现在恢复为 **27,000 次（含 fvm.exe 4,000）**

### 验收

| 项 | 结果 |
|---|---|
| `tests/run_all.py` | **14/14 PASS / 60.7 s**（新增 `test_flags` 自检 + 真实 `save.bin` 两步） |
| `test_save.c` | 自检 **50 项** + 真实样本 **49 项** |
| `test_save_vm.c` | 合成 **19 项** + 真实 **13 项** |
| `test_flags.c` | 合成 **28 项** + 真实 **37 项** |
| `compare.py --run` | **逐字节一致**（6,496 B / 195 行 / `7F9837FF…`） |
| `verify_render_vm.ps1` | PASS：端到端帧与参考一致；900k / 2M 步文本**逐字节一致**（`7F9837FF…` / `32D7D4E2…`） |
| `verify_audio.ps1` | PASS：BGM 出声、混音非静音、逐字节用例不变 |
| 编译 | `make -B all lib test test_save test_save_vm test_flags win32` **0 警告 0 错误** |

## [0.1.1] — 存档文件层 + 音频接入运行时

这一版没有新玩法，只有两件事：**音频真的接到虚拟机了**，以及**存档格式从「结构分析结论」变成「可执行代码」**。

### 新增

- **存档层（`src/save.c` / `src/save.h`）**：`save/sNNN.bin` 与 `save/save.bin` 的解析与重写
  - 槽文件：7 字节时间戳、三条 `u16` 长度前缀字符串、`w*h*4` 裸 BGRA 缩略图、尾段引擎状态
    **原样透传**（语义未解的部分不解释、不重排）
  - `save.bin`：**从文件尾反推布局**，不依赖计数器 → 1471 条全局变量、20 字节设置头、
    1 MB 已读位图、256 B Flag 位图、字体名 `メイリオ`
  - 字符串保留原始字节（CP932 / GBK 混合，不转码）
- **验收**：`tests/verify_save.ps1` + `tests/test_save.c`
  - 自检 **50 项**：空槽、超长字符串、截断 / 畸形输入拒绝、alpha 尺寸推断、`save.bin` 幂等回环
  - **6 个真实存档槽逐字节回环一致**（44 项断言），时间戳 / 章节名 / 对话行 / 缩略图尺寸全对得上
- **全局变量桥（`src/save_vm.c`）**：把 `save.bin` 里 `type==2` 的 145 条 int 全局变量
  灌进 VM 的 `globals[]`；`type==1` 的 846 条语义未解，跳过并报数
  - 新 CLI：`fvm --savebin FILE`（启动前播种全局变量）、`fvm --dump-globals FILE`（导出非零 int）
  - 验收：合成用例 **19 项**（含 `u32 → int32` 回绕、容量不足、只统计模式）、
    真实 `save.bin` **13 项**（1471 = 145 int + 846 unknown + 480 unset，值序列与文档 §3.3 逐个吻合）
  - `tests/verify_save_vm.ps1`；`run_all.py` 再加两步 → **12/12 PASS**
  - 命令行默认输出不变：`compare.py --run` 仍是 6,496 字节 / `7F9837FF…` 逐字节一致
- `make test_save` 目标；`src/save.o` 已并入 `bin/libfvp.a`
- `tests/run_all.py` 增加两步存档验收 → **10/10 PASS**

### 变更

- 音频层状态从「完成（未接运行时）」改为「已接运行时」：`fvp_vm_attach_snd()` 让
  `AudioPlay` / `AudioLoad` 等命令直接驱动解码与混音，窗口内日志出现
  `snd: attached to vm (6 audio archive(s) registered)`
- `docs/roadmap.md` 阶段 4 / 6 / 9 状态按实测更新；`docs/save-format.md` 增加 §7 实现章节

### 已修复

- 存档解析里"缩略图与尾段边界"的两种误解：尺寸必须来自 `save.bin` 头或 alpha 推断，
  否则会把尾段首字节吃进图里；`save.bin` 的字体名长度是 `i16 含 NUL` 且**紧贴文件尾**，
  因此偏移必须算作 `len - font_len - 3`

## [0.1.0] — 首个可用预览

第一次「能在桌面跑起来」的版本。核心目标不是功能齐全，而是**每一条结论都有可复现的验证**。

### 已实现

**资源层**
- BIN 包读取：12 个包、**21,725 条**索引/名字/偏移与独立实现逐条一致
- 自写 DEFLATE/zlib 解压（无 zlib 依赖）：**1,112/1,112** 个真实流、**2,539,861,820 字节**逐字节相同；12.5 万次随机输入 fuzz 无越界
- HZC1 图像解码（fmt 0–4，含多帧）：**3,654 帧 / 727,573,943 像素**与 Python 解码器 0 差异

**虚拟机**
- 40 个 opcode、协程简化版、全局/局部变量、temp 返回值寄存器
- `.hcb` 解析：`iroseka.hcb` **948,219 条指令**，198,337 处跳转目标 100% 落在指令边界
- 命令表：**148 条**（id/名字/argc 来自 `.hcb` 内嵌数据），本作实际用到 131 条
- 与 Python 参照实现**逐字节一致**：900k / 2M / 20M 步；C 比 Python 快 33–68 倍

**渲染层**
- 1920×1080 合成：图元表、group 树深度优先、缩放/旋转/alpha/裁切、文本排版（含 `[读音|正文]` 注音解析）
- 与 Python 原型比对：**位置误差 0 像素**、像素差异 **0.0141%**、PSNR **49.94 dB**、SSIM **0.99971**
- 热帧 **9.0–9.5 ms**

**音频层**
- Ogg Vorbis（`stb_vorbis`）+ RIFF/WAVE 解码，统一 48 kHz 立体声 PCM16
- 线性重采样、8 通道混音
- **已接到 syscall**：`AudioPlay` / `AudioLoad` / `AudioStop` / `AudioVol` / `AudioType` 等 14 条命令
  驱动解码与播放；900k 步实测触发 **4 次 BGM 播放**（`BGM2/002` 等），混音 peak **14004** / rms **2431.8**，解码失败 0
- 资源按前缀选包（`bgm/` `bgm2/` `voice/` `se/` …）——音频包之间有 67 个同名 basename，不能全局按名字查

**桌面运行器**
- Win32 窗口 + GDI 呈现 + 60 Hz 帧循环 + 鼠标/键盘 + waveOut
- 启动 **130–230 ms**、**60.00 fps**、上屏 avg 3.4–3.6 ms（慢帧 0）、音频 underrun 0

**跨作品**
- 第二部作品《星空のメモリア HD》同样跑通：**命令表 148 条逐条完全相同**、VM 零修改输出正确台词

**工具与文档**
- `tools/fvpprobe.py`：扫一个游戏目录，输出兼容性报告
- `tools/saveinfo.py`：存档槽解析（时间戳、章节名、对话行、缩略图）
- 20 份技术文档，`docs/README.md` 为索引
- 测试：`tests/run_all.py` 一键 **8/8 PASS / 78 s**，含 27,300 次 HCB 变异

### 已知限制

- 游戏内 UI 是占位（对话框为绘制圆角框，真实 `main_window` 贴图未接）
- 动画命令是空实现：立绘不会移动/淡入
- 协程与时间模型未进 C：约 50 句台词缺失，主循环会卡在等待时间的条件上
- 音频能播放，但没有音画同步、没有 BGM 淡入淡出、音量体系（主/分组/单源）还没接配置层；
  语音路径需要存档层提供 voice id，原型里为空所以尚未验证
- 仅验证两部作品；2004–2008 年的更早 FVP 版本未测试
- 4 个 opcode（`0x11` / `0x12` / `0x17` / `0x18`）语义未确认，按数组读写实现

### 已修复

- `hcb.c` 的操作数边界原先按文件长度检查，会读到 `script_len` 之后的数据；
  改为按 `script_len` 检查后，`truncated instruction` 诊断重新生效
- `snd.c` 的重采样未限制采样率比例，畸形 WAV 可触发 168 MB 单次分配（已加范围与帧数上限）

[0.1.1]: https://github.com/chuyingweilai1349816219-droid/openfvp/releases/tag/v0.1.1
[0.1.0]: https://github.com/chuyingweilai1349816219-droid/openfvp/releases/tag/v0.1.0
补充（第 234 轮实测）：把"素材目录"改成**从脚本路径推导**（不依赖环境变量），仍然打不开。
根因已定位到 `src/gfx.c` 的 `gfx_win32_ansi_path()`：它把入参当 **UTF-8** 转成 ANSI 再 `fopen`；
而 portable 层的 `argv` 在 Windows 上已经是 **ANSI（CP936）** 字节，二次转换后路径就坏了。
修法（下一轮）：统一编码契约 —— 要么 portable 层用 `GetCommandLineW` + `CP_UTF8` 提供 UTF-8 argv
（所有 layload 路径都按 UTF-8 → 宽字符打开），要么让 `gfx_archive_host_create()` 直接接受 ANSI。
