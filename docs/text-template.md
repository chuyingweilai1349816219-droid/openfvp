# 正文模板（`0x3A11F` / `0x3A2EE`）的行样式与引号判据

> 本项目由 **6amm** 辅助 DeepSeek 完成，其中所有代码由 DeepSeek 生成。
> 赞助：<https://afdian.com/a/6ammm>
>
> 以下内容由 DeepSeek 生成,不一定代表作者个人意愿

这一页只讲一件事：脚本里"把一行正文推进文本缓冲 `g226`"的那段字节码，到底按
什么条件加前缀/后缀。它解释了用户看到的 **行尾 `」`**，也解释了正文里那几行
**`[0] 0` 幽灵行**。全部结论都能用 `fvm` 的调试开关重跑出来。

---

## 1. 两个函数、四个实参

| pc | 形状 | 作用 |
|---|---|---|
| `0x3A2EE` | `initstack 4,0` → 依次 `pushstack 251/252/253/254` → `call 0x3A11F` → `ret` | 4 实参**转发器** |
| `0x3A11F` | `initstack 4,0` … `ret` | 真正的构建函数 |

`initstack A=4` 里的 A 是**实参个数**：exe 的返回例程 `0x444660` 在 `0x44473D`
算 `sp = 标记槽 - A`，只丢实参、不丢局部（`B` 个局部本来就在标记槽之上）。
所以在帧里：

| 槽 | 偏移 | 含义 | 调用点实测（`0x7E8D3`） |
|---|---|---|---|
| arg1 | `base-5`（`pushstack 251`） | 正文 | `"雪のように真っ白で、"` |
| arg2 | `base-4`（`252`） | 名牌 | `pushfalse` = null |
| arg3 | `base-3`（`253`） | 状态 | `pushfalse` = null |
| arg4 | `base-2`（`254`） | 引号模式 | `pushfalse` = null |

## 2. 序言里的两处"自己改写"（不是别人覆盖）

`0x3A11F` 一进来就改自己的实参：

| pc | 字节码大意 | 结果 |
|---|---|---|
| `0x3A122..0x3A12D` | `pushstack 254; pushfalse; eq; jmpcond 0x3A12F` → `pushint8 0; copystack 254` | `arg4 == null` → **arg4 = int 0** |
| `0x3A12F..0x3A13C` | `pushglobal 814; pushint8 1; eq; jmpcond 0x3A13E` → `pushint8 1; copystack 253` | `g814 == 1` → **arg3 = int 1** |

所以"调用点传的是 null、模板里读到 `int 0`"**不是实参槽被改写**：第 330 轮末尾
那条"有东西把第 4 个槽写成 int 0"的猜测在 334 轮被推翻 —— 写它的就是模板自己。
（`FVP_DBG_SLOT=254` 看到 `abs=14 type=0 i=0` 时，`int 0` 已经是这条改写之后的
值。）

## 3. `g222` 是行样式，`g226` 是本行缓冲

`g222` 全程只有 `0 / 1 / 99` 三个值（`FVP_DBG_POPGLOBAL=1` 实测；`99` 由
`0x1379` 在启动时写入）。它是**行样式**：

| `g222` | 前缀 | 写入点 |
|---|---|---|
| `0` | `　`（全角空格） | `0x3A1D8` |
| `1` | `「` | `0x3A235` |
| `>= 2` | `~　` | `0x3A1E5` |

`g226` 是这一行的字符串缓冲；`g233` 存"本行正文"；`g231` 是名牌 id。

## 4. 行尾 `」` 的真正判据

`0x3A27F..0x3A2AE`：

```
0x3A27F  pushglobal 226 ; pushstack 251 ; add ; popglobal 226   ; g226 += 正文
0x3A288  pushstack 251 ; popglobal 233                          ; g233 = 正文
0x3A28D  pushglobal 222 ; pushint8 1 ; 0x25 ; jmpcond 0x3A2BD   ; ← 门
0x3A298  pushstack 254 ; pushint8 0 ; eq ; jmpcond 0x3A2B3
0x3A2A2  pushglobal 226 ; pushstring "」" ; add ; popglobal 226  ; g226 += "」"
```

`0x25` 在 exe 里是「表 A + `sete`」= `!(a<b)` = **`a >= b`**（见
`docs/vm-commands.md` §1.2）。所以这条门是 **`g222 >= 1`**：

| `g222` | exe（`>=`） | 我们默认（`<=`，Python 参考口径） |
|---|---|---|
| `0`（旁白） | `0 >= 1` 假 → **跳转，不追加** | `0 <= 1` 真 → 落进去追加 `」` |
| `1`（台词） | `1 >= 1` 真 → 追加 | 同 |
| `99` | 真 → 追加 | 同 |

**旁白的 `」` 完全来自这一处极性差**，与 `arg4`、与 eq 表都无关。旁白该有的
前缀 `　` 由 §3 的第一行给出，`「` 只在 `g222 == 1` 的台词行出现 —— 这正好解释
为什么台词行 `「おはよう。…」` 两端都有、旁白行只有行尾多一个 `」`。

> 口径要说准：这段结论只对 **exe 帧模型**（窗口 / `--exe-frames`）成立。
> 默认回归口径（legacy 帧，冻结基线的产出方）在同一位置 `pushstack 254` 读到的是
> 另一个槽（`sp` 算式不同），arg4 不是 `int 0`，所以 `0x3A298` 判假 → 353 行里
> `」` 是 0 个。也就是说：第 330 轮补 eq 的 null 行/列**并没有**修掉窗口的 `」`
> （它只改了 eq），窗口那条路的门一直是 `0x25` 极性。

## 5. 两行 `[0] 0` 幽灵行

`--exe-frames`（默认极性）200k 步的 34 行里有 2 行是 `[0] 0`（`TextPrint(0,
int 0)` 把 int 转成了字符串），原版不存在。两个站点、两个根因：

| 站点 | 现场 | 根因 | 现在 |
|---|---|---|---|
| `0x3A6D8` | `g222=0`，`g226` 是**未赋值**的 global（我们读成 int 0） | exe 的 global 数组零初始化 = **type 0 = null**；我们读成 int 0 → `eq(g226,null)` 假 → 走续行分支 | `--null-unset` 修掉（窗口默认开） |
| `0x3A547` | `g222=99`，`g226` 被 `0x3A285` 的 `add(null, string)` 写成 int 0 | `g222=99` 走 `0x3A1F9` 的 `jmpcond 0x3A27F` 分支：默认极性（`<=`）下 `99<=1` 假 → **跳转**到追加块，跳过了设置前缀的那几段，于是 `g226` 还是 null | exe 极性下不进这条分支（`99 >= 1` 真），窗口默认已无此行；默认极性下仍在 |

`--null-unset` 的效果（`tests/verify_null_unset.py` 钉住，现在用窗口口径 900k 步）：

| 口径 | 行数 | `[0] 0` | 其余 |
|---|---:|---:|---|
| `--exe-frames --exe-cmp` | 115 | 1（`0x3A547`） | — |
| 再加 `--null-unset` | 124 | **0** | 删掉那行后是上一条的**逐字节前缀**（114 行），再多走 10 行真实内容 |
| 默认（legacy） | — | 有（基线自带 50 行） | 200k 步输出仍是 `ref/ref-900k.txt` 的字节前缀 |

> 冻结基线自己也有这个疤：`ref/ref-900k.txt`（195 行）里有 **50 行**是 `[0] 0`，
> 默认口径 900k 步（353 行）里有 **105 行**。它是 Python 参考实现的模型产物
> （未赋值 global 读 int 0），不是原版行为；基线只当回归锚点用，不当"正确"用。

## 6. `--exe-cmp` 曾经卡在哪：`MotionMoveZTest` 的恒 1（第 335 轮修掉）

第 334 轮留的结论是"exe 极性下 `」` 不出现，但正文走不动，窗口 25 s 只有 1 条
`text:`"。当时的线索是两条 pctrace 的第一处分叉：

```
0x6D84B  27 ge            ; 默认：i >= g1314 ；exe：i <= g1314
0x6D84C  07 jmpcond 0x6D864
0x6D851  garr_write 1336  ; for (i = 0; i <= g1314; i++) garr[1336+i] = 0
```

那是个**无害的清数组循环**（exe 极性执行它、默认极性跳过它，数组本来就全是 0）。
真正的卡点在后面：加上 `thread ... pc=` 之后，exe 口径的故事线程停在
`0x4ECDA`，也就是脚本的"等动作跑完"例程：

```
0x4ECC5  i = 100
0x4ECCB  pushint16 131 ; 27 ge ; jmpcond 0x4ECF7     ; i <= 131 ?
0x4ECD6  syscall 59                                  ; MotionMoveZTest(i)
0x4ECD9  pushtemp ; pushtrue ; eq ; jmpcond 0x4ECEB   ; 还在跑？
0x4ECE1  call 145447                                 ; 等一帧
0x4ECE6  jmp 0x4ECD4                                 ; 重测同一格
```

四段这样的循环分别测 50 / 59 / 53 / 56。只要某一段的测试恒为"还在跑"，这个
线程就永远出不去。而 `syscall 59`（`MotionMoveZTest`）/ `145`（`V3DMotionTest`）
在我们的实现里，**非 `--faithful-ops` 时是历史行为：恒返回 int 1**。默认极性
之所以"能跑"，只是因为它把 `i <= 131` 判成假、整段跳过了 —— 用错误的分支
掩盖了一个恒真的等待。

第 335 轮把这条历史行为收窄到 `legacy_frames`（回归口径），exe 口径走真实查询
（没有动作容器 = 没在跑 = null）。结果：

| 口径 | 修前 | 修后 |
| --- | ---: | ---: |
| `fvm --exe-frames`（900k 步） | 34 行 | **250 行 / 8158 B** |
| `fvm --exe-frames --exe-cmp` | 1–2 行 | **115 行**（1 行 `[0] 0`） |
| 再加 `--null-unset` | — | **124 行 / 0 幽灵行**，比上一条多走 10 行真实内容 |
| **窗口默认**（`--exe-frames --exe-cmp --null-unset`） | 15 条 `text:` / 12 行带 `」` | **13 条 / 0 行带 `」` / 0 行幽灵 / 5/5 菜单纹理（含 Album）** |

所以窗口现在默认就是 exe 极性（`--legacy-frames` 时切回参考口径）。`--exe-cmp`
不再是"不能设默认"的实验开关，而是窗口的默认语义。

> 诚实边界：headless 的 `fvm` 默认仍是 legacy 口径（冻结基线的产出方），
> `--exe-frames` 也只切帧/栈模型、不隐含极性与 `--null-unset`。要看窗口那套
> 语义，三个开关都要给（或直接看窗口）。

## 7. 怎么重跑

```powershell
# 行样式 / 引号判据（窗口那套语义 = 三个开关都开）
$env:FVP_DBG_TEXT="1"; $env:FVP_DBG_POPGLOBAL="1"
.\bin\fvm.exe "<game>\iroseka.hcb" --steps 900000 --click 600 --enc cp932 `
    --quiet --text-out out\c\text.txt `
    --exe-frames --exe-cmp --null-unset

# 模板内部的比较与跳转（0x3A1A0..0x3A2C0）
$env:FVP_DBG_TEXT2="1"

# 实参（调用 0x3A11F / 0x3A2EE 时打印栈顶 4 个）
$env:FVP_DBG_CALL="1"

# 故事线程停在哪条指令（summary 里的 thread 行）
#   thread 0: text lines N pc=0x... alive=1

# 门禁
python tests\verify_null_unset.py
python tests\verify_exe_frames.py
```