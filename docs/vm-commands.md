# FVP (FAVORITE VIEW POINT SYSTEM) — VM 分发机制与命令语义

> 以下内容由 DeepSeek 生成,不一定代表作者个人意愿

目标：`iroseka_HD.exe`（PE32 i386，ImageBase 0x400000）+ `iroseka.hcb`（五彩斑斓的世界 HD / いろとりどりのセカイ HD Re:GENERATION）。
本文所有地址均为 VA，静态分析取自 `objdump -d` 输出 `fvp/work/iroseka_HD.asm`。

---

## 0. 结论速览

1. **`syscall` 操作数 = hcb 附加数据段命令表的条目下标（0..147），不是 exe 的注册下标。**
   引擎启动时扫描当前目录 `*.hcb`（`FindFirstFileA("*.hcb")` @0x438ef0），读取文件头：
   `u32 script_len` → 在 `script_len` 处读 `u32 main_start` → `u16 A, u16 B, u8 winmode, u8 pad, u8 title_len` → 标题 →
   `u16 n` → n 条 `{i8 argc, u8 len, name+NUL}`。
   对每条命令名，在“已注册命令表”（按名字排序的 vector，engine+0x6a66d8）里做二分查找（`lstrcmpA`），
   **校验 argc**，然后把该 24 字节 Entry* 依次 `push_back` 到 **engine+0x6a66e8** 这个 vector 里。
   → 因此分发数组的顺序 = hcb 表顺序 = 脚本里的编号；数组首指针存在 **engine+0x6a66f0**。
2. **syscall 分发（0x445940）**：
   `id = *(i16*)(code+pc); pc += 2;`
   `vec = engine->[0x6a66f0]; entry = vec[id];`
   `argv = &ctx->stack[ctx->sp - entry->argc];`
   `engine_arg = engine + entry->[0xc]; call entry->handler(argv)`（ecx = engine_arg，实际为 engine）。
3. **参数顺序**：VM 值栈是 8 字节 Variant 数组（`{i32 type, i32 value}`），**先压的在低地址**；
   `argv[0]` = 最先压入的参数 = 第 1 个参数；handler 里 `0x4(argv)`=arg1、`0xc`=arg2、`0x14`=arg3……
4. **返回值**：handler 往线程上下文的 `ctx+0x814(type)/+0x818(value)` 写返回值；脚本用 opcode `0x14 pushtemp` 把它压栈。
5. **`exe 注册下标 = hcb_id+1` 的规则只在部分区间成立**：exe 注册顺序是字母序，hcb 表是编译器声明序，
   从 id 24 起出现分叉；**必须按名字映射**。13 个 id 会被错配（见 §4），其中 Motion* 一组错得最严重。

---

## 1. VM 主体

### 1.1 线程上下文（thread context，0xb28 字节）

`engine + 0x68dfc0 + threadIndex * 0xb28`，最多 32 个（`0x440f3f` 处初始化 0x20 个）。
字段（由 opcode handler 反推）：

| 偏移 | 含义 |
|---|---|
| +0x000 | engine 指针（构造时写入，0x4454e6 `mov %eax,(%edx)`） |
| +0x004 | 脚本数据基址 = engine->[0x68dfac]（0x4454e8） |
| +0x008 | 值栈起点：Variant[?]，每项 8 字节 |
| +0x808 | 线程状态 flags（bit1=wait, bit2=sleep, bit4=dissolve wait…） |
| +0x80c | 等待/计时剩余（ThreadWait/ThreadSleep 写入） |
| +0x810 | 立即挂起标志（ThreadWait/ThreadSleep 置 1，VM 主循环检查） |
| +0x814 | **syscall 返回值**：type（0=null/false, 2=int, 5=字符串句柄…） |
| +0x818 | 返回值 value |
| +0x81c | **PC**（脚本内字节偏移） |
| +0x820 | **SP**（栈顶下标，单位为 Variant） |
| +0x824 | 帧基址（frame base，供 pushstack 等使用） |
| +0x828 | 字符串句柄引用计数表（0x100 × u16） |
| +0x928 | 另一类字符串句柄引用计数表（0x100 × u16） |

### 1.1.1 栈帧与形参槽位（第 221 轮，A 类；`ref/exe-frame-layout.json`）

帧条目 = **8 字节**（`lea 0x8(...)` 的步长）；`0x820` 是栈顶条目下标，`0x824` 是当前帧基准
（= 第一个 local 的条目下标）。三个 handler 逐条读出来的事实：

| handler | 地址 | 关键指令 → 结论 |
|---|---|---|
| opcode 0x01 `initstack` | `0x445890` | 读两个有符号字节（`movsbl`）→ `call 0x444580` |
| opcode 0x02 `call` | `0x4458c0` | 帧头 `+0xa` 写返回地址、栈深上限 `0x100`；**`0x820` 在 call 里不动**（帧头复用栈顶条目） |
| opcode 0x10 `pushstack` | `0x445c20` | `movsbl` 取下标 → 源条目 = `0x824 + idx`（8 字节步长） |
| 帧初始化 helper | `0x444580` | 操作数1 → 帧头 byte0（**= argc**）；操作数2 = 清零条目数（**= locals**）；`ret $0x8` |

⇒ 对 `initstack[argc, locals]`：栈顶 T 处开始是调用方压的 `argc` 个实参（`T..T+argc−1`），
帧头在 `T+argc`，locals 从 `T+argc+1` 起。

**形参槽位公式（引擎口径）**：

```
args 区槽位 = 255−argc .. 254
arg_i 的槽位 slot(i) = 254 + i − argc     （arg1 = 最先压栈 = 引擎 args[0]）
```

**强验证**：全脚本 **34,427 个 `pushstack` 的槽位 100% 落在「locals 0..N−1」∪「args 区」里，零越界**
（`tests/verify_exe_frame_layout.py` 每次跑都会重算）。四例对照：
`0x235C9`(argc=1) 读 254；`0x23804`(argc=2) 读 253/254；`0x3B220`(argc=8) 读
247/248/249/250/252/253（arg5=251、arg8=254 从不被读）；`0x3E64F`(argc=10) 读满 245..254。

> **编号方向警告（第 221 轮）**：仓库里旧表用的是 **`argN = 255 − slot`（= arg1 是最后压栈）**，
> 与上面的引擎口径**方向相反**。看到旧表（`0x474AD` 的 13 个形参、`0x3E64F` 的 10 个形参）
> 时按 `i_new = argc + 1 − i_old` 换算：例如 `0x474AD` 的「arg13 = 角色 id（槽 242）」按引擎口径
> 是 **arg1**；`0x3E64F` 的「arg1 = 资源包码（槽 254）」按引擎口径是 **arg10**。

### 1.2 opcode 分发表

opcode 分发表在 `.data` 的 **0x4815e0**，40 项（0x00..0x27），由初始化函数 **0x4463e0** 在启动时填：

```
4463e0: movl $0x41a550,0x4815e0     ; 0x00 nop
4463ea: movl $0x445890,0x4815e4     ; 0x01 initstack
4463f4: movl $0x4458c0,0x4815e8     ; 0x02 call (局部函数调用，压返回地址)
4463fe: movl $0x445940,0x4815ec     ; 0x03 syscall  <-- 本任务的入口
...
446566: movl $0x4452e0,0x48167c     ; 0x27 ge
```

（注意：这是**运行期**填表，所以静态扫 PE 找不到 40 项代码指针数组。）

VM 主循环 **0x4454b0**：

```
4454b0: mov  0x81c(%esi),%eax        ; pc
4454b6: mov  0x4(%esi),%ecx          ; code base
4454b9: movzbl (%ecx,%eax,1),%ecx    ; opcode = code[pc]
4454bd: movzbl %cl,%edx
4454c0: inc   %eax
4454c1: mov  %eax,0x81c(%esi)        ; pc++
4454c7: mov  0x4815e0(,%edx,4),%eax  ; opcode_table[opcode]
4454ce: mov  %esi,%ecx               ; this = thread ctx
4454d0: call *%eax                   ; opcode_handler(ctx)
4454d2: cmpb $0x0,0x810(%esi)        ; 线程未挂起则继续
4454d9: je   0x4454b0
```

**`jmpcond`(0x07) 的判据是"类型字节"，不是数值**（handler **0x445a30**）：

```
445a30: decl 0x820(%ecx)      ; sp -= 1
445a36: mov  0x820(%ecx),%eax
445a3c: lea  0x8(%ecx,%eax,8),%edx   ; &stack[sp]  (值结构 8 字节，type 在 +0)
445a40: mov  0x81c(%ecx),%eax        ; pc
445a47: mov  0x4(%ecx),%esi          ; code base
445a4a: mov  (%eax,%esi,1),%esi      ; 目标地址 u32
445a56: cmpb $0x0,(%edx)             ; 值.type == 0 ?
445a59: jne  0x445a63
445a5b: mov  %esi,0x81c(%ecx)        ;   是 → 跳
...
445a63: push %edx; call 0x444600     ;   否 → 释放值后继续
```

也就是说这个 VM 用**值的 type 字段**表达真假：比较类 opcode（`eq`/`neq`/`gt`/**0x25 = ge**/`lt`/**0x27 = le**；**第 162 轮订正**：0x25 = `!(a<b)` = `a>=b`、0x27 = `!(a>b)` = `a<=b`，旧笔记把这两个名字写反过，见 `ref/exe-vm-ops.json` 的 `cmp_polarity`）
把结果 `0/1` 写进**类型字节**（`sete %cl; mov %cl,(%esi)`），`jmpcond` 只在 type==0 时跳。

⚠️ 两种表示**并不等价**：对"比较结果"而言（假 = type 0 / 数值 0）行为一致，但对
**直接压进条件的原始值**就不一致——`pushint8 0; jmpcond` 在原版里 type 2 ≠ 0 → **不跳**，
在"数值真值"模型里 int 0 是假 → **跳**。这类"常量 0 条件"在 iroseka 有 17 处、
hoshimemo 51 处、sakura 65 处（`work/jmpcond_pred.py` 静态统计，官方解码器）。
本站默认仍用数值真值（冻结基准是在该模型下生成的），原版语义放在实验开关
`fvm --bool-type` 后面；2026-11-24 的 A/B 结果是**只改布尔表示会让 iroseka 的
195 行输出变成 0 行**，所以必须连同比对表/未赋值 global 一起改，详见 `docs/roadmap.md`
「值模型的第二步」。

### 1.2.1 opcode 分发表（`0x4815E0`，40 项，`0x4463E0` 初始化）

解释器主循环 `0x4454D0` 附近就是 `call *(0x4815E0 + op*4)`。2026-11-24 把整张表读了出来：

```
 0 nop          0x41A550     10 pushint32   0x445A70     20 pushtemp    0x4449F0     30 mod        0x444DF0
 1 initstack    0x445890     11 pushint16   0x445AA0     21 popglobal   0x445DB0     31 test       0x444E40
 2 call         0x4458C0     12 pushint8    0x445AE0     22 copystack   0x445E00     32 logand     0x444E90
 3 syscall      0x445940     13 pushfloat   0x445B10     23 garr_write  0x446280     33 logor      0x444ED0
 4 ret          0x4448E0     14 pushstring  0x445B50     24 larr_write  0x446330     34 eq         0x444F10
 5 ret2         0x444900     15 pushglobal  0x445B90     25 neg         0x444A20     35 neq        0x445020
 6 jmp          0x445A10     16 pushstack   0x445C20     26 add         0x444A60     36 gt         0x445060
 7 jmpcond      0x445A30     17 garr_read   0x445CB0     27 sub         0x444C50     37 le         0x445180
 8 pushfalse    0x444940     18 larr_read   0x445D30     28 mul         0x444CE0     38 lt         0x4451C0
 9 pushtrue     0x444960     19 pushtop     0x444980     29 div         0x444D70     39 ge         0x4452E0
```

（顺序即本站 `ref/fvm_ref.py` 的 `OPDEF`；名字是我们起的，语义以 handler 为准。）

### 0.1 指令表与类型字节：字节级基线（2026-11-27 重抄，`ref/exe-vm-ops.json`）

上面那张表以前是手工誊的，`0x08`/`0x09` 两个名字**写反了**。本轮从 PE 字节重抄
一遍，冻结成 `ref/exe-vm-ops.json`（生成器 `scripts/extract-exe-vm-ops.py`，
门禁 `tests/verify_vm_ops.py`）。四条硬证据：

| 事实 | 字节 | 结论 |
| --- | --- | --- |
| 派发 | `0x4454C7` = `8b 04 95 e0 15 48 00`（`mov 0x4815E0(,%edx,4),%eax`） | 表基址 `0x4815E0`，`op = code[pc++]`，40 项 `0x00..0x27` |
| `0x08` | `0x444940` 整段 21 字节，唯一写内存的指令是 `c6 44 c1 08 00` | **`pushfalse`**：只写类型字节 **0** |
| `0x09` | `0x444960` 同形，只写 `c6 44 c1 08 01` | **`pushtrue`**：只写类型字节 **1** |
| `0x14` | `0x4449F0` 读 `+0x814/+0x818` 压栈后 `movb $0x0,0x814` | `pushtemp` 之后返回槽**清 0**：没写返回 = 类型 0 = false |

于是"类型字节就是布尔值"：`0 = false`（同时是 null）、`1 = true`，载荷不参与。
`jmpcond`（`0x445A30`）判的就是 `cmpb $0x0,(%edx)` —— 所以 **`int 0` 也算真**，
条件必须是 bool 值；`test`（`0x444E40`）只在两侧都是 type 2 时做 `(1<<b)&a`。

比较类 opcode 通过三张 7×7 表分派（`idx = 7*typeA + typeB`，默认项 `0x444F50`
恒返回 0，再逐项覆盖）：

| 表 | 地址 | 用于 | 覆盖项 |
| --- | --- | --- | --- |
| A | `0x481388` | `0x25`（`sete`） | (2,2)(2,3)(3,2)(3,3)(4,4)(4,5)(5,4)(5,5) |
| B | `0x481450` | `0x24`（`setne`） | 同上八项 |
| C | `0x481518` | `0x22` eq（`setne`）/ `0x23` neq（`sete`） | (0,0)、(1,1)…(1,4)、(1,6)、(2,1)、(2,2)、(3,1)、(3,3)、(4,1)、(4,4)、(4,5)、(5,1)、(5,4)、(5,5)、(6,1) |

eq 表里 **`true` 与除 null/动态串以外的任何值都判等**（十项全被改写成"恒返回 1"），
这不是笔误，是原版行为。它正是 ① 那条轮询能工作的原因：

```text
0x59264  pushfalse            ; 查询模式实参（类型 0）
0x59265  syscall 15           ; DissolveWait：状态非 0 → 只写返回类型 1；状态 0 → 什么都不写
0x59268  pushtemp             ; 取回返回，并清 +0x814
0x59269  pushtrue             ; 比较对象：true
0x5926a  eq                   ; (1,1)→恒真（继续轮询）；(0,1)→默认 0（跳出）
0x5926b  jmpcond 0x59291      ; 返回类型 0 才出循环
```

`--faithful-ops` 开关（`bin/fvm.exe` / `bin/fvp-headless.exe` / 外壳）：按上面四条
字节语义执行 `0x08`/`0x09`、`pushtemp` 清槽、`DissolveWait` 查询式返回、`*Test`
返回"没在跑"。默认关着是因为 `ref/ref-900k.txt` 那份冻结文本基线是在旧语义下生成的
（旧语义把 `0x08` 当 true、`0x09` 当 false，等于给每个轮询换了比较对象）。A/B 实测：
默认 195 行 6496 B（与基线逐字节一致），`--faithful-ops` 184 行 —— 两者内容不同，
把忠实语义转成默认之前必须逐段解释差异，见 docs/roadmap.md。

### 0.2 差异一：行尾多出来的 `」` —— 类型 0 和 int 0 到底等不等

`--faithful-ops` 的输出里，**每一行正文结尾都多一个 `」`**。追到脚本侧是
`0x3A1F3..0x3A2B0` 的正文模板（`TextPrint` 的调用点在 `0x3A6D8`）：

| 字节 | 指令 | 作用 |
| --- | --- | --- |
| `0x3A6C6` `08 08 08 08` | `pushfalse` ×4 | 调用方传 4 个 `pushfalse` 当**模式位/哨兵** |
| `0x3A22B` `10 fe 0c 00 22` | `pushstack 254; pushint8 0; eq` | `模式位 == int 0`？ |
| `0x3A235` `0e 03 81 75 00` | `pushstring "「"` | 行首、模式 0：行首加「 |
| `0x3A2A5` `0e 03 81 76 00` | `pushstring "」"` | 行尾追加 `」` |
| `0x3A2A2` `0f e2 00 … 1a 15 e2 00` | `g226 += "」"` | 真正把 `」` 接上去的地方 |

关键是那个比较：**左边是类型 0（`pushfalse`），右边是 int 0（type 2）**。exe 的
eq 矩阵里 `(type 0, type 2)` 这一格**没有被覆盖**，落到默认 helper（恒返回 0）→
按 `setne` 取反 → **不相等** → 原版不进这个分支 → **不追加 `」`**。

我们默认的 `fvp_value_eq` 是宽松比较：`as_number(null) = 0`、`as_number(0) = 0` →
**相等** → 进分支 → 每行都多一个 `」`。所以这不是渲染问题，是比较语义问题。

旁证（原版自己的数据）：真实存档 `s905.bin` 的台词历史环 11 条记录里
**一条都不带 `」`**（最新一条 `　谁这样说道。`）。

验证方式：`--cmp-matrix` 只把 `0x22..0x27` 换成 exe 的类型对矩阵、不动 `jmpcond`。
实测四种组合（900k 步、`--click 600`）：

| 组合 | 行数 | 行尾 `」` | 与冻结基线 |
| --- | ---: | --- | --- |
| 默认 | 195 | 无 | 逐字节一致（6496 B） |
| `--faithful-ops` | 184 | **每行都有** | 不同 |
| `--cmp-matrix` | 196 | 无 | 不同（见下） |
| `--faithful-ops --cmp-matrix` | 196 | 无 | 同上 |

**更正（2026-11-27 第二轮）**：本轮早些时候记过"`--cmp-matrix` 单独开或配
`--bool-type` 会卡在 `0x235C9`"，那是**收窄之前**的构建 —— 当时这个开关连带把
`0x24..0x27` 的极性（`0x25` 实际是 `a >= b`）也一起翻了。收窄成"只换 `eq`/`neq`"
之后，单独开它**不卡**（196 行）。`0x235C9` 本身也不是死循环，它是批量清图元的
辅助函数（`syscall 22` / `75 PrimGroupOut` / `80 PrimSetNull`，图元 768..78x），
被一个每帧跑的例程反复调用；pctrace 里它占多数只是因为整段都在跑帧循环。

`--cmp-matrix` 还不适合当默认：那 196 行里有 51 行前面多一个 ASCII `~`（`0x7E`），
还有若干处本该是台词的位置变成了 `[0] 0` / `[0] 1`。`--faithful-ops --cmp-matrix`
下 `TextPrint` 时全局 231 的类型是 **4（bool）** 而不是字符串 —— 说明模板还有一格
把 bool 当文本用了。下一步是把"值模型 + 比较 + 表示"一次换齐。

### 0.3 差异二的根因：eq 表 C 里有 11 格是**谓词**，不是三态比较器

上面那两行（`~` 与 `[0] 0`）在 2026-11-27 第二轮修掉了。抓法是把比较的两个操作数
直接打出来（`FVP_DBG_CMP=1`，只在 `0x3A1B0..0x3A1F0` 这段生效）：

```text
cmp pc=0x3a1ce eq a.type=3 a.i=0 b.type=3 b.i=0 -> 1     ← 两个都是 null（类型 0）
popglobal[226] pc=0x3a1eb str="~　"                      ← 却走进了"不相等"那一支
```

`eq` 明明返回"相等"，`jmpcond` 却跳了 —— 因为我们的 `eq` 返回的是**假**。
查下去发现 `fvp_pair_cmp_faithful` 把表 C 当成三态比较器用：`ok ? (c == 0) : 0`。
可表 C 里 **11 格是"恒返回 1"的谓词**（`0x444F70`），不是"0 = 相等"的比较器：

| 覆盖格 | helper | 语义 |
| --- | --- | --- |
| (0,0) | `0x444F70` 恒 1 | `null == null` |
| (1,1)(1,2)(1,3)(1,4)(1,6) | `0x444F70` | `true` 与它们都相等 |
| (2,1)(3,1)(4,1)(5,1)(6,1) | `0x444F70` | 对称的几格也覆盖了 |
| (2,2) | `0x444FA0` `cmp`+`sete` | 载荷相等 |
| (3,3) | `0x444FC0` `fucompp` | 浮点相等 |
| (4,4)(4,5)(5,4)(5,5) | `0x444FF0` / `0x445E50` / `0x445E90` / `0x445ED0` | 字符串相等 |
| **其余（含 (0,2)）** | `0x444F50` 恒 0 | 假 |

所以 `eq(null, null)` 在原版里是**真**。我们把它算成假 → 模板走了 `g226 = "~　"`
那一支（`0x3A1E5`）→ 每行多一个 `~`；再叠上前面说的 `」`，就成了两处差异。

修法：`src/vm.c` 新增 `fvp_pair_eq_faithful()`，按上表逐格实现，`eq` 直接取它的
布尔结果、`neq` 取反（不再借道三态比较器）。修完的实测：

| 组合 | 行数 | `」` | `~` |
| --- | ---: | --- | --- |
| 默认 | 195（== 冻结基线） | 无 | 无 |
| `--faithful-ops` | 184 | 有 | 无 |
| `--cmp-matrix` | 146 | 无 | 无 |
| `--faithful-ops --cmp-matrix` | **193** | 无 | 无 |

193 与 195 只差 2 行，而且差异收敛成同一个模式：`[8]` 名牌从 ` 真紅／悠馬 `
变成 `　真紅　`，紧跟的那行台词变成 `[0] 0`（null 被当文本）。那是下一段要查的
"名牌与正文走同一个全局"的问题。

### 0.4 剩下的差异被结构化了（`ref/text-delta-faithful.json`）

肉眼 diff 不适合当门禁，所以加了一个只做对齐和分类的工具
`scripts/diff-text-baseline.py`：把两份 `--text-out` 逐行对齐，按**文本形状**给
每个差异块打标签（不做语义猜测）：

| 分类 | 判据 |
| --- | --- |
| `quote` | 行里含 `」` |
| `tilde` | 行里含 ASCII `~` |
| `null-text` | 行形如 `[层号] 0` / `[层号] 1`（把 null/bool 当文本） |
| `nameplate` | 层号 8（名牌窗口） |
| `other` | 其余 |

当前 `--faithful-ops --cmp-matrix` 对 `ref/ref-900k.txt` 的结果：

| 指标 | 值 |
| --- | --- |
| 行数 | 193 vs 195（净 **-2**） |
| 差异块 | **18** |
| `quote` / `tilde` | **0 / 0** |
| `null-text` | 18 块 |
| `nameplate` | 17 块 |

18 块里 1 块是纯 `null-text`、17 块是 `nameplate + null-text` 成对出现 —— 也就是
"名牌换了内容、紧跟的正文变成 null"这同一个现象重复 17 次。门禁
`tests/verify_text_delta.py` 把这份描述钉住：块数、净行数、分类集合一有变化就红，
必须重新分类后才能过。

### 0.5 第一处分歧点（`ref/text-print-divergence.json`）

"差 18 块"还不够具体，所以再加一个只做对齐的工具
`scripts/trace-text-prints.py`：两遍都开 `FVP_DBG_TEXT`，按行号对齐 `TextPrint`
日志，**只看 `(pc, layer, text)`** 找第一处正文不同（只有栈槽类型不同的记录单独
计数，避免被 `type 4 vs type 3` 这种噪声挡住）。

当前结果：

| 项 | 值 |
| --- | --- |
| `TextPrint` 条数 | 195（默认） vs 193（忠实） |
| 第一处正文分歧 | 第 **33** 条 |
| 调用点 | `pc = 0x3A547`，layer 0 |
| 默认 | `g226` 是字符串 → `おはよう。大丈夫か？…` |
| 忠实 | `g226` 是 **int 0** → 打出来是 `"0"` |
| 只有类型不同的记录 | 30 条 |

也就是：这一段对话的**正文根本没被组装出来**。调用点在 `0x3A52B..0x3A539`
（`pushint16 551; pushint8 0; pushint16 255; pushstack 0; pushfalse ×4;
call 0x3F389`），模板 8 个实参里**没有任何一个文本**，正文只能来自模板内部读的
全局（`g1551` / `g245` / `g91` 那一串判据）。下一轮就从 `0x3F389` 的
`pushglobal 1551 / 245 / 91` 三条判据往里推。

门禁 `tests/verify_text_divergence.py`（12 项）把这条分歧的 pc、layer、两边的
`g226` 类型与文本都钉住。

### 0.6 正文构建函数的实参（`FVP_DBG_CALL=1`）

`call` 处加了一个诊断钩子：当目标函数是 `0x3A11F` 时，把栈顶 4 个实参的类型与
内容打出来。两种语义下的差别一目了然：

| 实参 | 默认语义 | `--faithful-ops` | 去向 |
| --- | --- | --- | --- |
| arg1 | 字符串（正文） | 字符串（正文） | `0x3A27F g226 += arg1` |
| arg2 | bool（type 4） | null（type 3） | `0x3A2BD` → g231（名字） |
| arg3 | bool | null | `0x3A2DC` → `call 0x43A2` |
| arg4 | bool | null | 模式位（`0x3A22B`/`0x3A256` 与 int 0/1 比较） |

调用链：脚本 `0x7E07B` 起的一批调用点 → **`0x3A2EE`（4 实参转发）** → `0x3A11F`
（`initstack 4|0` 的构建函数）。

顺带钉住一条 `add` 的兜底：`0x444C36` 对"其余类型对"（含 **null + 字符串**）是先
释放两个操作数，再 `movb $0x0,(%edi)` —— 结果是 **null**，不是 int 0。本站目前
仍返回 int 0，因为改成 null 之后忠实语义的文本会从 193 行掉到 128 行（null 顺着
add 链继续传播）。这说明病根在**上游**（g226 在某些分支上是空的），不在 add 本身；
等上游修好再一起改，避免用"更忠实的一步"换来"更不忠实的结果"。

### 0.7 序章里到底有多少个调用点：118 个（`ref/text-builder-calls.json`）

`FVP_DBG_CALL=1` 的日志按 `from=` 去重之后：**118 个脚本站点**，范围
`0x7E810..0x80512`，每个站点各调一次（合计 236 次调用 = 118 站点 + 118 次转发器
内部调用）。每个站点的形状都一样：

```text
pushstring <正文>       ; 0x0E 长度 字节…
pushfalse ×3            ; 0x08 0x08 0x08  ← arg2/arg3/arg4
call 0x3A2EE            ; 4 实参转发 → 0x3A11F
```

**静态扫字节行不通**：`02 ee a2 03 00` 这个序列在数据段里出现 5 万多处，只能靠
运行时日志。门禁 `tests/verify_text_builder_calls.py`（11 项）把站点列表、范围、
"每个站点调一次"都钉住。

**比较 opcode 用哪张表、`sete` 还是 `setne`（2026-11-24 钉死）**：六个 handler 除了
"表 + setcc"两点外完全一样：

| opcode | 名字（本站） | handler | 表 | setcc | 等价语义 |
| --- | --- | --- | --- | --- | --- |
| 0x22 | eq | `0x444f10` | C `0x481518` | `setne` | `a == b` |
| 0x23 | neq | `0x445020` | C `0x481518` | `sete` | `a != b` |
| 0x24 | gt | `0x445060` | B `0x481450` | `setne` | `a > b` |
| 0x25 | le | `0x445180` | A `0x481388` | `sete` | **`!(a < b)` = `a >= b`** |
| 0x26 | lt | `0x4451c0` | A `0x481388` | `setne` | `a < b` |
| 0x27 | ge | `0x4452e0` | B `0x481450` | `sete` | **`!(a > b)` = `a <= b`** |

表 A 的 int 比较器是 `0x445200: cmp; setl`（"a < b"），表 B 是
`0x4450a0: cmp; setg`（"a > b"），表 C 是 `0x444fa0: cmp; sete`（"a == b"）。
参数顺序也在 handler 里读死了：`push &b` 然后 `push &a`（cdecl → arg1 = **先压入的 a**、
arg2 = 后压入的 b），所以比较器算的就是 `a OP b`。

⚠️ **结论：按静态分析，opcode 0x25 其实是 `>=`、0x27 其实是 `<=`**，也就是本站在
0x25/0x27 上的**名字/语义与静态分析相反**。旧版本文在这里写"按这个对调后 iroseka 输出
变 0 行，所以不改"，现在把它写清楚：矛盾是真的存在的，不是读错——实测复现
（`--bool-type` 里按上表实现 0x25/0x27）输出仍然是 **0 行**，所以这个矛盾只能靠
**原版实机判据**来裁决，见 `docs/roadmap.md` 与 `docs/original-verification.md`。
默认路径维持现状（195 行基准），不改。

比较运算本身走 **7×7 类型对表**（三张并排：`0x481388` / `0x481450` / `0x481518`，
每张 49 项、`索引 = a.type*7 + b.type`）。2026-11-24 把初始化器 `0x446580` 完整读了一遍：

* 先把三张表的 **49 项全部填成 `0x444f50`**；
* `0x444f50` 是：`call 0x444600`（释放 a）、`call 0x444600`（释放 b）、
  `xor %eax,%eax; ret $8` —— **返回 0**。紧挨着的 `0x444f70` 同样两处释放但
  **返回 1**；
* 随后按表逐项覆盖成"专用比较器"。**专用比较器返回的是布尔 0/1，不是三态**
  （例：`(int,int)` 的 `0x444fa0: mov 0x4(%eax),%ecx; cmp 0x4(%edx),%ecx; sete %al`）。

覆盖的项（十进制索引 = a.type*7+b.type）：

| 表 | 有专用比较器的索引 | 特殊项 |
|---|---|---|
| A `0x481388` | 16 17 23 24 32 33 39 40 → `0x445200`/`0x445220`/`0x445250`/`0x445280`/`0x4452b0`/`0x445ff0`/`0x446030`/`0x446070` | — |
| B `0x481450` | 16 17 23 24 32 33 39 40 → `0x4450a0`/`0x4450c0`/`0x4450f0`/`0x445120`/`0x445150`/`0x445f20`/`0x445f60`/`0x445fa0` | — |
| C `0x481518` | 16 / 24 / 32 33 39 40 → `0x444fa0`（int==int）/ `0x444fc0`（float）/ `0x444ff0` / `0x445e50` / `0x445e90` / `0x445ed0` | **0, 8, 9, 10, 11, 13, 15, 22, 29, 36, 43 被覆盖成 `0x444f70`（返回 1）** |

⚠️ **更正一条旧结论**：本文以前写"异类型比较的默认结果是相等（cmp 返回 0）——
`ge` 因此在异类型上为真"。那是把比较器当成三态（-1/0/1）读的结果；实际上比较器
返回**布尔**，opcode 再按 `sete`/`setne` 组合，所以"默认项返回 0"的含义是
**比较结果为假**。由此：

* `eq(int, null)` = 表 C 索引 14 → 默认项 → **假**；
* `eq(null, null)` = 索引 0 → 表 C 的 `0x444f70` → **真**；
* 表 C 里"和 type 1(true) 配对"的 11 项也返回真。

这正好解释脚本里最高频的 `syscall …Test; pushtemp; pushfalse; eq` 到底在问什么：
**"返回值是不是 null"**（返回 null → 真，返回 int → 假）。本站默认模型把 null 当
int 0 比较，只有在"返回值是 int 0/1"时结论与之一致——所以 900k 步基准能对上；
一旦返回值真的是 null 就会分叉（见 `docs/roadmap.md` 第二步与
`fvm --bool-type` 实验开关）。

具体哪个 opcode 用哪张表、`sete` 还是 `setne`，沿用前面那张表（0x24/A/setne、
0x25/C/sete、0x26/C/setne、0x27/A/sete）——**这张映射仍是未钉死的部分**：
按 cdecl 参数顺序读出来要把 0x25/0x27 对调，而对调后 iroseka 的 90 万步文本
直接变 0 行，所以本站不改语义，只把矛盾记在这里。

### 1.3 syscall 分发（0x445940）—— 核心证据

```
445940: push %ebx
445941: push %ebp
445942: push %esi
445943: push %edi
445944: mov  %ecx,%esi                ; esi = thread ctx
445946: lea  0x814(%esi),%edi         ; &ctx->retval
44594c: push %edi
44594d: call 0x444600                 ; 释放上一次返回值（若是字符串句柄）
445952: mov  0x81c(%esi),%eax         ; pc
445958: mov  0x4(%esi),%ecx           ; code base
44595b: movb $0x0,(%edi)              ; retval.type = 0 (false/null)
44595e: movswl (%ecx,%eax,1),%ecx     ; id = *(i16*)(code+pc)   <-- u16 操作数
445962: add  $0x2,%eax
445965: mov  %eax,0x81c(%esi)         ; pc += 2
44596b: mov  (%esi),%eax              ; eax = engine
44596d: mov  0x6a66f0(%eax),%edx      ; edx = dispatch_vector->buffer
445973: mov  (%edx,%ecx,4),%ebp       ; entry = dispatch[id]        <-- 24B Entry*
445976: mov  0x820(%esi),%ecx         ; sp
44597c: sub  0x4(%ebp),%ecx           ; sp -= entry->argc
44597f: lea  0x8(%esi,%ecx,8),%edx    ; argv = &ctx->stack[sp]      <-- 参数块首地址
445983: mov  0xc(%ebp),%ecx
445986: add  %eax,%ecx                ; ecx = engine + entry->[0xc] (注册时传 0 → engine)
445988: mov  0x8(%ebp),%eax           ; handler = entry->handler
44598b: push %edx                     ; 唯一的栈参数 = argv
44598c: call *%eax                    ; handler(argv)
...
4459a0: decl 0x820(%esi)              ; 逐项弹掉 argc 个参数
4459ac: mov  0x8(%esi,%edi,8),%al     ; v.type
4459b0: cmp  $0x5,%al
4459b2: jl   0x4459fd                ; type<5 无需释放
4459b8: ... 对 type==5/6 的字符串句柄做引用计数减一并释放
```

由此得到两条硬结论：

* **id 是 hcb 命令表的下标**：`dispatch[id]`，该数组由脚本加载器按 hcb 表顺序 push_back 生成，
  不是 exe 注册下标（注册表是按名字排序的另一个 vector，engine+0x6a66d8）。
* **参数顺序**：`argv = &stack[sp - argc]`，而 VM 压栈是 `stack[sp++] = v`（见 §2），
  所以 **`argv[0]` 就是最先压入的那个参数**，即脚本里第一个 push 的值对应命令的第 1 个参数。

### 1.4 Entry 结构与注册函数 0x4387d0

注册块（0x43f8d0 函数体内，共 149 段，形如）：

```
sub  $0x10,%esp
mov  %esp,%eax
mov  $0x439ce0,%ecx      ; handler
mov  %ecx,(%eax)
mov  %edx,0x4(%eax)      ; 0
mov  %edi,0x8(%eax)      ; 0
mov  %ebx,0xc(%eax)      ; 0
push $0x2                ; argc
push $0x45e3e4           ; "AudioPlay"
mov  %esi,%ecx           ; this = engine
call 0x4387d0
```

0x4387d0 分配 24 字节 Entry 并填充、插入名字表：

```
4387d2: push $0x18 ; call 0x447c05        ; operator new(0x18)
4387e8: mov %eax,(%esi)                   ; Entry+0x00 = name ptr
4387e5: mov %ecx,0x4(%esi)                ; Entry+0x04 = argc
4387ee: mov %edx,0x8(%esi)                ; Entry+0x08 = handler
4387f5: mov %eax,0xc(%esi)                ; Entry+0x0c = 0
4387fc / 438809: +0x10, +0x14 = 0
43880c: call 0x4346f0                     ; name→Entry 有序 vector 插入
```

### 1.5 脚本加载器（0x438eb0）与分发数组的构建

```
438eeb: lea  0x1c(%esp),%eax ; push %eax
438ef0: push $0x45dbb4                    ; "*.hcb"
438ef7: call *0x45d0bc                    ; FindFirstFileA
438f38: push %eax ; call *0x45d0b8        ; FindClose
438f3f: lea  0x48(%esp),%edx              ; cFileName
438f43: lea  0x68dfac(%edi),%esi          ; stream {buf,size,offset}
438f4c: call 0x4344c0                     ; CreateFileA/GetFileSize/ReadFile 整个文件
438f51..438f5f: u32 @offset → engine+0x68dfb4（同时就是 stream.offset = script_len）
438f65..438f73: u32 @script_len → engine+0x6a66d4   ; = main_start
438f79..438f88: u16 → engine+0x6a66c8     ; 本例 1549
438f8e..438f9d: u16 → engine+0x6a66cc     ; G2（save.bin 写的后半段条数），本例 1471
（两者相加 ×8 字节 = 0x68dfbc 处的一张数组，与命令分发无关）
438ff3: movsbl ...  ; winmode 索引（查 0x45db50 的 16 项表）
43906f: incl 0x8(%esi)                    ; 跳过 1 字节
439072..4390a2: u8 title_len → 标题字符串 → engine+0x6a7e68
4390a7: u16 → n（本例 148）
4390ba 起每条: argc=movsbl, len=movzbl, name=base+off
4390e6: call 0x434320                     ; 名字二分查找（lstrcmpA）
4390f7: cmp %edx,0x4(%eax)                ; 校验 argc == Entry->argc
439107: call 0x434260                     ; push_back 到 engine+0x6a66e8
```

`0x434260` 是 vector::push_back（buffer=+8, size=+4），因此 **engine+0x6a66e8 = vector<Entry*>，
元素顺序 = hcb 命令表顺序**；`engine+0x6a66f0` = vector.buffer（push_back 增加时可能 realloc，
syscall 每次都重新读 buffer 指针，见 0x44596d）。

> 顺带解释引擎启动顺序（0x440e60 函数）：初始化 1000 个线程槽 → 注册 149 条命令（0x43f8d0）
> → 清零 flag 区 → 清 engine+0x6a66c4=-1 → **调用 0x438eb0 加载 hcb** → 初始化 32 个线程上下文
> (0x68dfc0+i*0xb28) → `0x4453f0(main_thread, main_start)` 建主线程 → 0x439220 启动。

---

## 2. 值栈与参数顺序

opcode handler 直接给出 Variant 布局（0x0a pushint32 / 0x0b pushint16 / 0x0c pushint8 / 0x0d pushfloat / 0x0e pushstring）：

```
445a70 (pushint32):
445a70: mov  0x820(%ecx),%eax       ; sp
445a76: lea  0x1(%eax),%edx
445a79: mov  %edx,0x820(%ecx)       ; sp++
445a7f: movb $0x2,0x8(%ecx,%eax,8)  ; stack[sp].type = 2 (int)
445a84: mov  0x81c(%ecx),%edx       ; pc
445a8e: mov  (%edx,%esi,1),%esi     ; 立即数 (i32)
445a9a: mov  %esi,0xc(%ecx,%eax,8)  ; stack[sp].value
```

即 **栈项 = 8 字节 {i32 type @ +0, i32 value @ +4}，sp 递增方向为高地址**；
handler 里读 `0x4(argv)`、`0xc(argv)`、`0x14(argv)`… 分别对应 arg1、arg2、arg3。

**Variant type 取值**（由各 push opcode 与命令 handler 的类型校验汇总）：

| type | 含义 | 证据 |
|---|---|---|
| 0 | false / null（pushfalse；也用作“可选参数省略”） | 0x444940（op 0x08）整段只写 `movb $0x0,0x8(%ecx,%eax,8)`（`c6 44 c1 08 00`） |
| 1 | true（pushtrue） | 0x444960（op 0x09）整段只写 `movb $0x1,0x8(%ecx,%eax,8)`（`c6 44 c1 08 01`） |
| 2 | int | pushint8/16/32；大量 handler `cmpb $0x2` |
| 3 | float | 0x445b10 `movb $0x3,...` + flds/fstps |
| 4 | 字符串字面量：value = 相对脚本基址的偏移 | 0x445b50 写 type=4、value=pc（字符串内联在脚本里） |
| 5 | 字符串句柄：value = engine->[0x6a49ec + idx*4]（0x4445e0 分配） | TextPrint/GraphLoad `cmp $0x5` 分支 |
| 6 | 字符串变量/数组元素（带引用计数，另一张表 ctx+0x928） | 0x445cb0 / 0x445d30 |

**本站 `FvpType` 与上表的对应**（编号是我们自己的，不要求和原版一致）：

| 原版 type | 含义 | 本站 |
|---|---|---|
| 0 | false / null / 可选参数省略 | `FVP_NULL`（`fvp_make_null()`，`pushfalse` 0x08 压它） |
| 1 | true | `FVP_BOOL`（`fvp_value_bool()`，`pushtrue` 0x09 压它） |
| 2 | int | `FVP_INT` |
| 3 | float | `FVP_FLOAT` |
| 4/5/6 | 字符串三态 | `FVP_STR`（指向 UTF-8 字符串） |

`FVP_NULL` 的规则（`src/fvp.c`）：`truth(null) = 0`；`eq`/`cmp`/算术按 **int 0**
参与（这样 900k 步冻结基准不变）；`str(null) = "0"`；但 handler 用
`fvp_value_is_null()` 能把它和**显式 int 0** 区分开——`ControlMask` / `CursorShow` /
`LipAnim` / `LipSync` 的 null 分支就是靠这个区别，见后文。

**参数顺序实测**（脚本 → handler）：以 `TextColor(112)` 为例，脚本压 4 个值后 syscall，
handler 依次读 `0x4` / `0xc` / `0x14` / `0x1c`，分别 = 先压的第 1/2/3/4 个参数。
脚本侧 `syscall 109 (SysProjFolder)` 之前只压了 1 个 `pushstring ""`，handler 也取 `0x4`，吻合。
**结论：先压 = arg1，不需要反转。**（这也是脚本编译器把参数从左到右依次 push 的直接结果。）

### 2.1 帧与 `base`：`call` / `initstack` / `pushstack` / `ret`（2026-11-27 按字节钉住）

原版只有**一条栈**，函数帧靠「标记槽」记录 `(A, B)`，其余一律是 `base + (int8)偏移`：

| opcode | handler | 字节行为 |
|---|---|---|
| `call T` | `0x4458c0` | 把 `pc+4` 写进 `stack[sp]+4`、旧 `base`（`0x824`）写进 `stack[sp]+0xa`，**sp 不自增**；`pc = *(u32)code` |
| `initstack A,B` | `0x445890` → `0x444580` | 只写这一格的 byte0=`A`、byte1=`B`，`sp++`（这一格成为标记槽），再压 **B** 个 `type 0` 空槽，`base = sp` |
| `pushstack n` | `0x445c20` | `esi = (int8)operand`；`push stack[base + esi]`（`movsx` → 负偏移读实参） |
| `copystack n` | `0x445e00` | `sp--`；`stack[base + (int8)n] = 旧栈顶` |
| `pushtop` | `0x444980` | 把 `stack[sp-1]` 再压一份（**dup**，不是"取 0 号局部"） |
| `ret` | `0x4448e0` → `0x444660` | 返回槽写 `type 0`；`base--` 得标记槽，先弹 **B** 个局部、再弹 **A** 个实参 |
| `retvalue` | `0x444900` → `0x444660` | 先 `sp--`、把栈顶写进返回槽，再同上 |

由此推出的实参位置：标记槽在 `base-1`，最后一个实参在 `base-2`，最前一个在 `base-1-N`。
正文模板 `initstack 4,0` 用 `pushstack 251` 读 arg1 —— `251` 当有符号字节就是 **-5** = `base-1-4`，吻合。

实现（`src/vm.c`，`FvpFrame` 见 `src/vm.h`）就是这一套：`sbase` / `nargs` / `nlocals`，
`fvp_frameslot()` 只做 `sbase + (int8)operand`。
以前那套"局部数组 + 实参数组 + `call` 时把 sp 清零 + 把操作数当绝对槽"的模型在正文模板上
恰好等价（冻结文本基线一直是对的），但在 `initstack 0,1`（0 个参数、1 个局部）里
`nlocals` 会被读成 0，局部写不进去 —— 字体枚举循环 `0x6D75B` 因此永远停在 `i = 0`
（实测 132375 次），见 CHANGELOG 一百三十四续。

---

## 3. 返回值（pushtemp）

命令 handler 通过写线程上下文的返回槽返回值，脚本用 opcode 0x14 取回：

```
0x4449f0 (opcode 0x14 pushtemp):
4449f0: mov  0x814(%ecx),%edx      ; retval.type
4449f6: mov  0x820(%ecx),%eax      ; sp
4449fc: mov  %edx,0x8(%ecx,%eax,8) ; push type
444a00: mov  0x818(%ecx),%edx
444a06: mov  %edx,0xc(%ecx,%eax,8) ; push value
444a0a: incl 0x820(%ecx)
444a10: movb $0x0,0x814(%ecx)      ; 清空返回槽
```

脚本里高频出现的 `syscall X; pushtemp; pushfalse; eq` 就是“取返回值并和 false 比较”，
用于 `...Test` 类命令（MotionMoveTest / PrimHit / InputXXX 等）。**实现解释器时：syscall 后
返回值不会自动入栈，必须实现 `pushtemp`（0x14）并在 handler 里写 ctx+0x814/0x818。**

---

## 4. 编号↔命令 映射的修正（重要）

`fvp/work/cmd_table.json`（hcb 附加数据）给出的 id→name/argc 是**权威**的。
但 **exe 注册下标不能用 `id + (id>=7 ? 1 : 0)` 得到**：exe 的 149 条注册是按 **名字字母序**
（AudioLoad…WindowMode，BREAKPOINT 插在 7），而 hcb 表是**编译器声明序**，二者在 id 24 起分叉：

| 区间 | exe 顺序与 hcb 顺序 |
|---|---|
| 0..23 | 一致 |
| 24..26 | hcb: IntToText, HistoryGet, HistorySet；exe 字母序: HistoryGet, HistorySet, …, IntToText |
| 27..48 | 重新对齐（区间内一致） |
| 49..56 | **严重错位**（见下） |
| 57..93 | 重新对齐 |
| 94..95 | hcb: SaveThumbSize, SaveData；exe: SaveData 在 SaveThumbSize 前 |
| 96..147 | 一致 |

错位的 13 个 id（shift 规则会指向错误 handler）：

| id | name | argc | 正确注册下标(按名字) | shift 规则会错指成 |
|---|---|---|---|---|
| 24 | IntToText | 2 | 27 | HistoryGet |
| 25 | HistoryGet | 2 | 25 | HistorySet |
| 26 | HistorySet | 2 | 26 | IntToText |
| 49 | MotionMoveStop | 1 | 56 | MotionMoveR (argc6) |
| 50 | MotionMoveTest | 1 | 57 | MotionMoveRStop |
| 51 | MotionMoveR | 6 | 50 | MotionMoveRTest (argc1) |
| 52 | MotionMoveRStop | 1 | 51 | MotionMoveS2 (argc8) |
| 53 | MotionMoveRTest | 1 | 52 | MotionMoveS2Stop |
| 54 | MotionMoveS2 | 8 | 53 | MotionMoveS2Test (argc1) |
| 55 | MotionMoveS2Stop | 1 | 54 | MotionMoveStop |
| 56 | MotionMoveS2Test | 1 | 55 | MotionMoveTest |
| 94 | SaveThumbSize | 2 | 96 | SaveData (argc3) |
| 95 | SaveData | 3 | 95 | SaveThumbSize (argc2) |

**验证（脚本“syscall 前连续 push 个数” = argc 的统计）**：131 个实际使用的 id 中，
110 个（84%）的主峰 push 数 == hcb argc；错位区间里 shift 规则会直接矛盾：

| id | hcb argc | 脚本 push 主峰 | 按名字映射 (正确) | shift 规则映射 |
|---|---|---|---|---|
| 49 MotionMoveStop | 1 | 1 ×71 | MotionMoveStop argc1 ✓ | MotionMoveR argc6 ✗ |
| 51 MotionMoveR | 6 | 6 ×18 | MotionMoveR argc6 ✓ | MotionMoveRTest argc1 ✗ |
| 54 MotionMoveS2 | 8 | 8 ×61 | MotionMoveS2 argc8 ✓ | MotionMoveS2Test argc1 ✗ |
| 95 SaveData | 3 | 3 ×41 | SaveData argc3 ✓ | SaveThumbSize argc2 ✗ |

（若引擎真按 shift 下标取 argc，脚本在 id 54 会少弹 7 个参数、栈立即崩塌；
因此引擎分发必然按 **hcb 表顺序**，与 §1.5 的加载器行为一致。）

完整的 id→name→argc→handler 对照已导出：**`fvp/work/vm_id_handler.json`**
（148 条；`vm_mapping.json` 另含 shift/name 两种映射的对照与用量）。

---

## 5. 高频命令语义

约定：`prim[id]` = `engine + 0x61dd64 + id*0x34`（id 有效范围 1..0xFFF；PrimSetAlpha 的越界检查
是 `1 <= id < 0x1000`）。`tw[i]` = `*(engine+0x98+i*4)`（文本窗口对象，i=0..31，取自全局
`g_481368`，实测 == engine）。偏移为 prim 结构内偏移。

| # | id | 命令 | argc | 参数（栈序） | 语义 | 关键证据 |
|---|---|---|---|---|---|---|
| 1 | 77 | PrimSetAlpha | 2 | (primId 1..0xFFF, alpha 0..255) | 设 primitive 透明度，写 `prim.alpha(+7)` | 0x437999-0x4379bd：`cmp $0x1000` / `cmpl $0xff` / `mov %dl,0x61dd6b(%eax,%ecx,1)`（=prim+7） |
| 2 | 48 | MotionMove | 8 | (primId, x, y, z, ?, timeMs 1..300000, **mode 1..5**, flag≠0) | 位置移动动画；未给的坐标沿用 prim 当前 X/Y(+0x14/+0x16)，提交给 motion 管理器 engine+0x65ba54。**mode 1..5 的缓动曲线已解出**：跳表 `0x423154` → 5 个例程（0x422CB6/0x422D25/0x422DAF/0x422E37/0x422F8F），见 `docs/animation-baseline.md` §2.3 | 0x43abfe/0x43ac0a/0x43ac1f 校验 arg6=时间、arg7=模式；0x43ac3b 读 `0x61dd78/0x61dd7a`；0x43ac94 `lea 0x65ba54(%ebp)` + call 0x42d560（条目 28 字节，+4 存 mode） |
| 3 | 42 | MotionAlpha | 6 | (primId, fromAlpha?, toAlpha?, timeMs 1..300000, mode? 0..1, flag≠0) | 透明度补间；from/to 省略则取 prim 当前 alpha(+7) | 0x43a8d6 校验 arg4=time；0x43a919/0x43a93f 读 `0x61dd6b`；0x43a97a `add $0x651e04,%ecx` + call 0x42d460 |
| 4 | 50 | MotionMoveTest | 1 | (primId) | **返回 bool**：该 prim 的位置移动是否仍在进行 | 0x43ad13 call 0x4231a0(engine+0x65ba54,id) → `setne %al; mov %al,0x814(%esi)` |
| 5 | 22 | GraphLoad | 2 | (graphSlot 0..0xFFF, filename 或 null) | 把图片文件读入图形槽 `engine+0x101064+slot*0x51c`；arg2 为 null 时清空/释放槽 | 0x43a358 `cmpb $0x0,0x8` → 0x424150(slot)（无文件名）；否则 type4/5 → 0x428bd0(slot, name, 0)，再 0x437330(engine+0x45c, slot) |
| 6 | 76 | PrimHit | 2 | (primId 1..0xFFF, flag) | **返回 bool**：鼠标/光标是否命中该 primitive 的矩形。**已实现**：`gfx_prim_hit()`（`src/gfx.c`）+ `case 76`（`src/syscall.c`），三层算法（父链累加 / 类型分派矩形 / UV 检查）见 `docs/render-model.md` §8，单测 `tests/test_prim_hit.c` 47 项。⚠️ 矩形之后的逐像素掩码测试未实现（矩形内即算命中）；两部作品实测 0 命中，因为被测试的 11 个图元 `parent == -1`、graph 未加载 —— 原版同样返回 0 | 0x43b9f0 `cmp %dl,0x8` → flag；0x43b9fc call 0x43b8d0(id,flag)；0x43ba05 `movb $0x1,0x814`；父链累加在 0x43b8d0，矩形在 0x43b5f0 |
| 7 | 73 | PrimGroupIn | 2 | (groupId 1..0xFFF, groupId 1..0xFFF) | 把组嵌套/归入另一组（组播放入口） | 0x43d6fd push arg2, push arg1; call 0x43d640 |
| 8 | 79 | PrimSetDraw | 2 | (primId, 0/1) | 开关 primitive 是否绘制，写 `prim.draw(+5)` | 0x4379f4 `imul $0x34` + `mov %dl,0x61dd69(...)`（=prim+5） |
| 9 | 31 | InputGetDown | 0 | — | **返回 int**：当前按下的按键位掩码（engine->[0x43c]） | 0x437763 `movb $0x2,0x814`（ret type=int）；0x437770 `mov 0x43c(%ecx),%edx; mov %edx,0x818` |
| 10 | 45 | MotionAnim | 4 | (primId, animId 1..0xFFF, timeMs 1..300000, loop? 0/1) | 播放贴图/部件动画 | 0x43aa44-0x43aa6b 校验 arg2/arg3/arg4；0x43aa89 `add $0x65380c,%ecx` call 0x42d4e0 / 0x426ba0 |
| 11 | 7 | ColorSet | 5 | (colorIdx 0..255, R, G, B, A) 各 0..255 | 写调色板 `engine+0x6a44c0+idx*4`，字节序为内存 B,G,R,A（即 0xAARRGGBB） | 0x437402 `mov %bl,0x6a44c2`（R）→+2；0x437414 (+1 G)、0x437423 (+0 B)、0x437433 (+3 A)；0x43d520 处 memset 0x400 后 palette[0]=0xFF000000、[1]=0xFFFFFFFF |
| 12 | 90 | PrimSetXY | 3 | (primId, x, y) | 设屏幕坐标，写 u16 `prim+0x14/+0x16`，置 dirty/flags | 0x43bfb8 `lea 0x61dd64(%eax,%ecx,1)`；0x43bfcc `mov %cx,0x14(%eax)`、0x43bfda `0x16(%eax)`、0x43bfde `orb $0x40,0x6(%eax)` |
| 13 | 88 | PrimSetUV | 3 | (primId, u, v) | 设贴图 UV，写 `prim+0x1c/+0x1e`；要求 prim.type==4（贴图类） | 0x43bf0b `cmpb $0x4,0x61dd68`（=prim+4 type）；0x43bf2a `mov %cx,0x1c`；0x43bf3c `0x1e` |
| 14 | 34 | InputGetState | 0 | — | **返回 int**：输入状态位（engine->[0x444]） | 0x4378a3 type=2；0x4378b0 `mov 0x444(%ecx),%edx` → retval.value |
| 15 | 80 | PrimSetNull | 1 | (primId) | 重置/销毁 primitive（type→0 的初始化） | 0x43ba7b call 0x439bf0(id, 0)；0x439bf0 是按 type 初始化 prim 的公共函数 |
| 16 | 91 | PrimSetZ | 2 | (primId, z 100..10000) | 设 Z 值（u16 `prim+0x12`），钳制到 100..10000；arg2 为 bool 时仅重刷 flags；非 int 则清除 Z 标记 | 0x43c01c `cmp $0x64` / 0x43c035 `cmp $0x2710`；0x43c02e/0x43c042 `mov %dx,0x12(%ecx)`；0x43c051 起 bool/其他分支 |
| 17 | 54 | MotionMoveS2 | 8 | (primId, scaleX 100..10000, scaleY, ?, ?, timeMs 1..300000, mode 1..5, flag) | 缩放动画；省略时用 prim 当前缩放(+0x26/+0x28)，提交给 engine+0x67ce64 | 0x43af99 校验 arg6=time、arg7=mode；0x43afe9 读 `0x61dd8a/0x61dd8c`；0x43b07e `add $0x67ce64` + call 0x42d670 |
| 18 | 83 | PrimSetRS2 | 4 | (primId, angle, scaleX 100..10000, scaleY) | 设旋转角（`angle % 3600`，**渲染 1 单位 = 0.05°**）写 `prim+0x24`，X/Y 缩放分别写 `prim+0x26/+0x28` | 0x43bbba `mov $0xe10,%edi; idiv` 取余 → 0x43bbd0 `mov %dx,0x24`；0x43bbf9/0x43bc2d 写 0x26/0x28 |
| 19 | 49 | MotionMoveStop | 1 | (primId) | 停止位置移动动画 | 0x43accc `add $0x65ba54,%ecx; jmp 0x426ff0` |
| 20 | 82 | PrimSetRS | 3 | (primId, angle, scale 100..10000) | 旋转 + 统一缩放（X/Y 都写同一个值） | 0x43bb1e `idiv $0xe10` → +0x24；0x43bb6b、0x43bb4f 都写 0x26/0x28 |
| 21 | 112 | TextColor | 4 | (twIdx 0..31, R, G, B) 各 0..255 | 设文本窗口颜色：三个参数先经 `engine+0x6a491c` 的 dword 表转换，再分别存 `tw+0x598/0x59c/0x5a0`（表内容待运行时确认，见 §6-6） | 0x43c8e6 起分别 `cmpb $0x2`+`cmp $0xff` → 0x424800（R）/0x424830（G）/0x424890（B）；0x42480a `mov 0x6a491c(%edx,%eax,4),%eax`；0x424811 `mov %eax,0x598(%ecx)` |
| 22 | 9 | ControlPulse | 0 | — | 置 engine+0xfd8 = 1（控制脉冲/快进标志） | 0x437460 `movb $0x1,0xfd8(%ecx)` 后直接 ret |
| 23 | 20 | FloatToInt | 1 | (float) | **返回 int**：float 截断取整 | 0x4375b0 `cmpb $0x3,(%eax)`；0x4375bb flds 后 call 0x447c70；0x4375c3 `mov %eax,0x818`（type 已置 2） |
| 24 | 56 | MotionMoveS2Test | 1 | (primId) | **返回 bool**：缩放动画是否进行中 | 0x43b103 call 0x423bd0(engine+0x67ce64,id)；0x43b10c `movb $0x1,0x814` |
| 25 | 111 | TextClear | 1 | (twIdx 0..31) | 清空文本窗口 | 0x43c8af `mov 0x98(%ecx,%eax,4),%ecx`（tw）→ call 0x430d50(tw)（清空）；再 0x437370(engine, idx) |
| 26 | 44 | MotionAlphaTest | 1 | (primId) | **返回 bool**：透明度动画是否进行中 | 0x43a9ed `add $0x651e04,%ecx`; call 0x422990；`setne %al; mov %al,0x814` |
| 27 | 78 | PrimSetBlend | 2 | (primId, blend 0/1) | 设混合模式，写 `prim.blend(+8)`（arg2 必须 int 0/1） | 0x43ba4a `mov %dl,0x61dd6c(%eax,%ecx,1)`（=prim+8） |
| 28 | 123 | TextPrint | 2 | (twIdx 0..31, text) | 向文本窗口追加字符串。text 可为 type4（脚本内联字面量）或 type5（字符串句柄）；追加前用 lstrlenA 检查 <0x200 | 0x43cad4 `mov 0x98(%edx,%eax,4),%ebp`；0x43cadf type==4 → `engine->[0x68dfac]+value`；type==5 → `engine->[0x6a49ec+value*4]`；0x43cb01 lstrlenA；0x43cb51 call 0x433610(tw, str) |
| 29 | 24 | IntToText | 2 | (value, opt 1..10) | **返回字符串句柄**：把整数格式化为十进制文本（wsprintfA），分配字符串句柄并压返回值（type5）。**已实现**：`case 24`（`src/syscall.c`）用 arena 造同内容的 `FvpStr`；`opt` 没有证据说明影响格式，先忽略 | 0x437646 `push engine+0x481374; call wsprintfA`（格式串 0x472c4c="%d"）；0x437669 call 0x4445e0 分配句柄；0x43767a `movb $0x5,0x814` |
| 30 | 139 | TimerSet | 2 | (timerId 0..15, timeMs 1..100000) | 启动 16 个定时器之一：`engine+0x1a997f+id*12` 处 {active=1, elapsed=0, duration=ms} | 0x43cfbc `lea 0x1a997f(%eax,%eax,2),%eax; lea (%ecx,%eax,4)` → `movb $0x1,(%eax); movl $0,0x4; mov %edx,0x8`；**已实现**：`src/timer.c`，ms 钳到 1..100000 |

### 补充（同批分析，非前 30 命中）

| id | 命令 | argc | 语义 / 证据 |
|---|---|---|---|
| 0 | AudioLoad | 2 | 音频资源加载：engine+0x6a7e34 为音频子系统；arg1=0..3 通道。0x439c80 起 |
| 1 | AudioPlay | 2 | arg1 = 通道 0..3；从 `engine->[0x6a7e34]->[0x94+ch*4]` 取通道对象；arg2 为 null(type0) → 0x4410b0(chan,0,0)，否则 (chan,1,0)（播放/停止） |
| 18 | FlagGet | 1 | (flagIdx 0..0x7FF)：**返回 bool**，读全局 flag 位图 `engine+0x6a48c0` 的 bit；`setne → 0x814`。**已实现**：`src/flags.c`，越界返回 0 |
| 19 | FlagSet | 2 | (flagIdx 0..0x7FF, bool)：置/清 `engine+0x6a48c0` 的 bit（arg2 type==0 → 清位，否则置位）。**已实现**：arg2 为 int 0 即清位，越界是 no-op |
| 110 | TextBuff | 3 | (twIdx, buffNo?, buffSize?)：`0x430ea0(tw, arg2(默认8), arg3(默认8))`，文本缓冲配置 |
| 121 | TextPause | 2 | (twIdx, bool)：bool→`tw+0x5da`；arg2 为 null → 返回 int = `tw+0x5da` 并置线程文本状态 2 |
| 120 | TextOutSize | 3 | **名字误导：它不是宽高。** handler **0x43C960**：arg1 int **0..0x1F**（twIdx）；arg2 int **0..0xC** → `0x424850` → `mov %al,0x595(%ecx)`；arg3 int **0..0x8** → `0x424880` → `mov %al,0x596(%ecx)`。两个分量**各自独立**判定，越界只跳过那一个。0x595/0x596 与 TextSize 的 0x592/0x593/0x594、TextShadowDist 的 0x597 同属 **tw+0x590 起 0x28 字节的 text-style 块**，绘制时被 `0x43396F: memcpy(stack, tw+0x590, 0x28)` 整块拷进绘制结构，所以不是死存储。**实测两作都传 (64,32) / (64,16) / (64,1)，全落在这两个区间之外 → 按原版逻辑整对跳过，这条命令在《五彩斑斓的世界 HD》与《星空的记忆 HD》里实际是空操作**（本站照此实现：逐分量钳制，越界保留旧值；外壳汇总打 `text out layer N: a=.. b=..`，`FVP_DEBUG_TEXT=1` 打印原始参数） |
| 122 | TextPos | 3 | (twIdx, x, y)：u16 写 `tw+0x5e8`(x)/`tw+0x5ea`(y)。实测两作 **0 次调用**（`use=0`），所以版面位置不是脚本设的 |
| 124 | TextRepaint | 0 | 强制重绘文本：`0x441790(engine)` |
| 126 | TextSize | 3 | (twIdx, w 12..64, h 8..32)：字节写 `tw+0x592`(w)/`tw+0x594`(h)。**已实现**：存进 `FvpTextAttr`，按范围钳制 |
| 127 | TextSkip | 2 | (twIdx 0..31, mode 0..3)：字节写 `tw+0x5d7`。**已实现**：`fvp_textattr_set_skip()` 存进 `FvpTextAttr.skip_mode`（超范围整条命令忽略）。静态分析出处 **0x43CDD0**：`cmp $2,(%eax)` 校验 arg0 是 int、`test %ecx; jl` / `cmp $0x1f; jg` 校验 twIdx、`test %edx; jl` / `cmp $3,%edx; jg` 校验 mode、`mov %al,0x5d7(%ecx)` 落盘 |
| 113 | TextFont | 3 | (twIdx, fontId, fontId2)：**字体选择**。handler **0x43DA70**：arg0 必须是 int 0..0x1F；arg1 是 int 且 **-5 <= v <= (引擎字体数-1)** → 0x4247F0 写 `tw+0x590`（u16）；arg2 同一区间 → 0x424860 写 `tw+0x593`（u8）；两个分量各自独立判定，超范围的跳过。**已实现：只记录不换字模** —— 引擎字体号 -1/-2 对应哪套字模没有证据（我们只有 4 个图集），渲染仍按字号挑字体。实测 900k 步：`(0,-1,1)` 正文、`(8,-1,1)` 人名、**`(9,-2,1)` 章节标题**、`(10,-1,1)`；两部作品同形 |
| 118 | TextFormat | 7 | (twIdx, a, b, c, d, e, f)：**排版参数**。handler **0x43CC10**，六个字段各自独立判定（逐字段 jl/jg，超范围的字段单独跳过）：a/b → `tw+0x5A8`/`tw+0x5AA`（**-32..32，与 TextSpace 同一对字段**）；c → `tw+0x5AE`（0..64）；d → `tw+0x5AC`（0..64，且会把 `tw+0x5E8` 抬到不小于 d）；e → `tw+0x5B4`（-16..16）；f → `tw+0x5B0`（-16..16）。**已实现：只记录不参与排版**。实测 tw0 = (32,32,64,64,16,16)、tw8 = (32,1,1,1,1,1) |
| 119 | TextFunction | 4 | (twIdx, a, b, c)：**三个开关**。handler **0x43CCF0**：a → `tw+0x5A5`（**0..1**）、b → `tw+0x5A4`（**0..2**）、c → `tw+0x5A6`（**0..2**），各自独立判定（注意写盘顺序与字段号不一致）。**已实现：只记录**（三个开关的语义未知）。实测 tw0 = (1,2,2)，其它窗口都是 (0,0,0) |
| 125 | TextShadowDist | 2 | (twIdx, dist 0..12)：**阴影距离**。handler **0x43CBB0**：arg0 必须是 int 0..0x1F；arg1 不是 int 时按 0 处理，是 int 时 **<0 当 0、>12 当 12**（钳制），然后转 0x4248B0(tw, dist)，那里就是 `mov %al,0x597(%ecx)` —— **只存一字节**。**已实现**：`fvp_textattr_set_shadow()` + `gfx_text_set_shadow()`，**只记录不渲染**（原版阴影的形状/颜色/透明度都还没有证据）。实测脚本给的是 **dist=12**（tw 0 / 8 / 9 都设了）。⚠️ **2026-11-24 修正**：以前把 0x43CE10 当成这条命令，其实 0x43CE10 是 TextSpace(128)，见下一行 |
| 128 | TextSpace | 3 | (twIdx, x, y)：**字间距 / 行间距**。handler **0x43CE10**：arg1 / arg2 各自独立判定，落在 **-32..32** 才写 `tw+0x5A8`（i16）/ `tw+0x5AA`（i16），超范围的那一个分量跳过、另一个仍然生效。**已实现**：`fvp_textattr_set_space()` + `gfx_text_set_space()`，只记录不渲染。实测脚本给的是 **tw9 = (32, 1)**（章节标题：字间距拉满 32、行间距 1），其它窗口 (0,0) |
| 129 | TextSpeed | 2 | (twIdx, speed 0..300000)：dword 写 `tw+0x5e0`（每字毫秒） |
| 134 | ThreadRaise | 1 | (ms)：handler **0x437B80**：arg1 **必须 int**（`cmpb $0x2`），否则整条丢弃；然后对 `engine+0x68DFC0 + i*0xB28`（i = 0..31，32 个协程槽）逐个调 **0x4447E0(ctx, ms)**。0x4447E0 只有三行有效代码：`if ((flags & 4) && ctx->wait_ms == ms) flags &= ~4;` —— **把"睡眠时长正好等于 ms"的线程叫醒**（只认 ThreadSleep 的 sleep 位 0x4，不认 ThreadWait 的 wait 位 0x2）。**已实现**：`fvp_vm_thread_raise()`（`src/vm.c`），`FvpThread.sleep_ms` 记 ThreadSleep 的时长（ThreadWait 记 -1 所以不会被叫醒），命中就清 `blocked/timed/wait`；返回叫醒个数，参数非法返回 -1。外壳与 `fvm` 汇总多一行 `threads raise N call(s), last ms=…, woken M`。实测 90 万步：**0 次调用** |
| 135 | ThreadSleep | 1 | (ms)：线程 flags |=4，`ctx+0x80c = ms`，`ctx+0x810 = 1`（挂起） |
| 136 | ThreadStart | 2 | (threadNo 0..31, entryOffset)：threadNo==0 先重置全部 32 个线程(0x444860)，再 0x4453f0(ctx, offset) 以 offset 为 PC 建线程 |
| 137 | ThreadWait | 1 | (ms)：flags |=2，ctx+0x80c=ms，ctx+0x810=1（等待） |
| 138 | TimerGet | 2 | (timerId 0..15, opt 1..10000)：**返回 int** 定时器已过时间；给了第 2 参数则返回 elapsed*arg2/duration（百分比）。**已实现**：`src/timer.c`，elapsed 由 `vm.virtual_ms` 推导（`--timeline` 关闭时恒 0 → 返回 0，与旧行为一致）；opt 换算用 64 位算再夹到 INT32_MAX |
| 14 | Dissolve | 7 | (timeMs 1..300000, mask 1..255 或遮罩文件名, l,t,r,b)：屏幕溶解/淡入淡出；`engine+0x101018`=时间、`+0x101010`=状态(3/4/5/6)、`+0x100ff0..ff6`=矩形 |
| 17 | ExitMode | 1 | (mode 0..4)：退出/返回相关引擎标志 engine->[0x81]/[0x82]/[0x6a7e72] |
| 75 | PrimGroupOut | 1 | (groupId 1..0xFFF)：组解散/移出 → 0x437290 |
| 15 | DissolveWait | 1 | 若溶解进行中（engine+0x101010≠0）：arg 为 null → 返回 false；否则置线程 flags|=0x10 并挂起（等待溶解结束） |
| 26 | HistorySet | 2 | (kind, value)：**台词历史（回想）写入**。引擎对象 `engine+0x6a49c0` = {count, pos, base}，记录 12 字节 = {人物名, 台词, 行 id}。handler **0x43A5E0**：arg0 为 null → count=min(count+1,100)、pos=(pos+1)%100、该槽清成 {NULL,NULL,-1}；arg0=0/1 → **仅当 arg1 是字符串**时写名字/台词（0x438DF0 取串，0x437E30 / 0x437E80 整串替换）；arg0=2 → **仅当 arg1 是整型且 ≥0** 时写行 id；其余整条忽略。**已实现**：`src/history.c` + `fvm --dump-history` |
| 25 | HistoryGet | 2 | (kind, idx)：**读历史**。arg0 为 null → 返回 count；arg0=0/1 → 返回该条名字/台词的字符串（字段为空时返回**空串**，0x43A518–0x43A540 先建空句柄再按需追加）；arg0=2 → 返回行 id，为 -1 时返回 null。idx 必须 `0 <= idx < count`，否则返回 null；槽位 **slot = pos − idx**（负数 +100 回绕），即 idx 0 是最近一条。证据 **0x43A490** + 0x438090/0x4380C0/0x4380F0。**已实现**：`src/history.c` |
| 41 / 108 / 141 | MenuMessSkip / SysAtSkipName / TitleMenu | 1 / 2 / 1 | **纯空操作**。三者注册的 handler 都是 **0x437950**，而 0x437950 整个函数体只有一条 `ret $0x4`（不读参数、不写状态、不设返回值）。所以这里"空桩"是与原版一致，不是缺口 —— 注意这三个 id 只是"被脚本调用时什么也不会发生"，不代表原版没有菜单（菜单在 exe 原生代码里，不经命令表） |

#### 台词历史（`HistorySet` / `HistoryGet`）实测

`HistorySet` 在两部作品里都只在"打印一句台词"时被调 4 次，形态固定：

| 形态 | iroseka（90 万步） | 星空のメモリア（90 万步） | 作用 |
|---|---|---|---|
| `(0, 字符串)` | 67 | 52 | 写人物名（实测 `"　　 悠馬　　 "` / `"　女の子　"`） |
| `(1, 字符串)` | 70 | 54 | 写台词正文 |
| `(2, 整数)` | 120 | 106 | 写行 id（实测 `2000130` / `600010`，序列 10/20/30/40…） |
| `(0\|1, 整数)` | 53 / 170 | 54 / 159 | **原版忽略**（类型不符），脚本发的是 `pushtrue` 的 1 |
| `HistorySet(null)` | **0**（静态调用点） | **0**（静态调用点） | 静态扫描看不到，但**存档证明运行期发生过**（见下） |
| `HistoryGet` 动态调用 | **0** | **0** | 从不调用 |

**2026-11-26 修正两处**（依据静态分析 + 真实存档，基线 `ref/exe-history.json`、
门禁 `tests/verify_exe_history.py`）：

1. **`count` 的初值是 1，不是 0**：容器构造函数 `0x442BE0` 里
   `0x442C4A movl $0x1,(%esi)`（count=1）、`0x442C0C mov %edi,0x4(%esi)`（pos=0）。
   也就是说"当前这一行"天生算第 1 条，`begin` 只是"再开一条"。
   `begin` 的顺序是**先 `pos++` 再写**（`0x43A5FC`），所以回绕前恒有
   `pos == count-1`。
2. **`begin` 真的会发生**：6 份真实存档的槽尾里能找到历史环的序列化，
   `s481.bin` 是"还没开过新条"的样本（`count=1 / pos=0`，环里只有当前台词
   `"　……。"`），`s905.bin` 是"开过 10 次"的样本（`count=11 / pos=10`，
   环里有 11 条真实台词，例如 `"　从天而降的羽毛。"`、`"　“……求求你”"`）。
   两个样本的 `pos == count-1` 与上面的构造值/自增顺序**完全吻合**。

   但**静态扫描找不到 null 调用点**（两作各 7 个 `HistorySet` 调用点，arg0
   全是 int 或 `pushtrue` 的 bool）—— 所以"谁在换行时开新条"仍是**未解**：
   可能是引擎内部直接调了这个 handler（不经脚本），也可能来自读档链
   （`0x43F25A` 起会把 `count/pos` 写回 container）。这条列在
   `ref/exe-history.json` 的 `unknown` 里，不假装知道。

   环的序列化格式（写 `0x437FA0` / 读 `0x437EE0`）：
   `u32 count` + `u32 pos` + **100 条** `{u32 strlen(text0), text0?,
   u32 strlen(text1), text1?, i32 value}`（长度 0 就不写字节）。
   实测位置：`s481.bin` 在 `tail+0x20622`、`s905.bin` 在 `tail+0x20633`
   （都是"槽尾第 20 段"，紧跟 0x400 调色板之后；段顺序见
   [`save-format.md`](save-format.md) §2.4.5）。

   另外，实测 `fvm --dump-history` 的槽 0：
   `value=2000130 text1="　指をさす。" text0="　　 澪　　 "`。

### PartsMotion(66) / PartsMotionPause(67) / PartsMotionStop(68) / PartsRGB(70) / PrimGroupMove(74)（**已实现：状态记录**）

| id | 命令 | argc | 语义 / 证据 | 本站实现 |
| ---: | --- | ---: | --- | --- |
| 66 | PartsMotion | 3 | handler **0x43B3E0**：arg1 int **0..0x3F**（partsId）、arg2 int **0..0xFF**（动作号）、arg3 int **1..0x493E0**（时长，≤300000）；三者任一不合规就整条丢弃（`0x43B433 ret $0x4`）。通过后 `0x42D400(&tween_mgr[0x651D70], partsId, arg2, arg3)` 起补间 | 记录 `parts_motion[id] = arg2`、`parts_motion_time[id] = arg3` + 计数（本站没有 parts 渲染层，不建 tween） |
| 67 | PartsMotionPause | 2 | handler **0x43B440**：arg1 int 0..0x3F、arg2 int **0..1**，写 parts 表 `0x61D064 + id*0x34 + 0x33` 的暂停字节；`on` 不合法整条丢弃 | 记录 `parts_motion[id]` + 计数 |
| 68 | PartsMotionStop | 1 | handler **0x43B480**：arg1 int **1..0x3F**，`add $0x651D70,%ecx; jmp 0x4264C0`（尾调用，从 0x651D70 补间管理器里杀掉该 parts 的补间） | `parts_motion[id] = 0` + 计数（本站不建 tween，本来就没有东西要杀） |
| 70 | PartsRGB | 4 | handler **0x43B500**：arg1 int 0..0x3F；r/g/b 各自「**是 int 且 0..0xC8(200) 才采用，否则回落到 0x64(100)**」（`mov $0x64,%ebp` 后逐个 `cmp`），最后 `0x424500(&parts[id], r, g, b)` | `rgb_component()` 逐字重实现回落规则；`parts_rgb[id][3]` + `parts_rgb_set[id]` + 计数 |
| 74 | PrimGroupMove | 2 | handler **0x43B980**：arg1 int **1..0xFFF**（组号）、arg2 int **1..0xFFF**（目标号），两个都合规才 `0x438E20(组号, 目标号)` | 记录 `prim_group_move_last[0..1]` + 计数（组平移没有渲染层） |

原文里的 `cmpb $0x2,(%eax)` 是「参数必须是 int」（原版 Variant 的 type 2 = int，
见前文类型表）；本站值模型把 int 记作 `FVP_INT(0)`，所以代码里写成
`type == FVP_INT` —— 语义等价，编码不同。

parts 表与 prim 表在引擎结构里是连着的：`0x61D064 + id*0x34`（64 项 = 0xD00 字节）
正好结束在 prim 数组基址 `0x61DD64`，暂停字节 `0x61D097 = 0x61D064 + 0x33`。
而 0x651D70 也正是存档快照里 6 个 tween manager 的第一个（`docs/save-format.md`
§2.4.4）——以后真做 parts 动画，可以直接复用 `src/motion.c` 的 `FvpTween`。

### LipAnim(38) / LipSync(39)（**已实现：只记录参数**）

`engine+0x683E74` 是**口型（lip sync）表**：**4 个槽**，每槽 `0x20` 字节，字段
`+4` = 状态字节（**0 = 空、1 = 停、2 = 播放中**）、`+8` = 槽号（释放时写回
`engine+0x84` 的空闲栈）、`+0xa` = i16 的 id。

| id | 命令 | argc | 语义 / 证据 | 本站实现 |
| ---: | --- | ---: | --- | --- |
| 38 | LipAnim | 8 | handler **0x43A6E0**：arg1 int **1..0xFFF**；arg2 为 **null → 只停**（`0x42D700(id)`：按 id 找到槽、状态清 0、槽号进空闲栈、活跃计数 `engine+0x8C` 减一）；否则 arg2 int **0..3**（模式）、arg3 int **1..0xFFF**、arg4 int **1..300000**、arg5 int **1..0xFFF**（必填）、arg6 int **1..300000**（必填）、arg7 int **1..0xFFF** / arg8 int **1..300000**（**可选**，`0x43A7FE` 分支直接 push 0,0），全过才 `0x42EFA0(表, id, mode, …)`：先 `0x42D700` 停旧的，再从空闲栈取一个槽、状态置 1、把 8 个参数按 u16 写进槽 | `lip_anim_arg[8]` 记 arg1..arg8（可选缺省记 0）+ 计数；**arg2 是 null 时走"只停"分支**（`lip_anim_stop_calls`，不写 mode/arg） |
| 39 | LipSync | 2 | handler **0x43A830**：arg1 int **1..0xFFF**；`cmpb $0x0,0x8` 只看第二参数**是不是 null**（null → 0、其它 → 1），再 `0x428870(表, id, on)`：在 4 个槽里按 id 匹配，**on → 状态字节 = 2**，**off → `0x4283A0` 停 + 状态字节 = 1** | 记 `lip_sync_id` / `lip_sync_on` + 计数；**第二参数是 null → on=0（停），显式 int 0 也算 on=1** |

两条的 **null 分支**依赖"值类型 0 = null"。本站值模型现在有 `FVP_NULL`（≡ 原版
type 0，`pushfalse` 0x08 压出来的就是它），所以 `LipAnim` 的"只停"和 `LipSync` 的
`on = 0` 都**能走到**；数值/字符串上下文里 `FVP_NULL` 与 int 0 等价（这是保住
`ref/ref-900k.txt` 逐字节基准的前提，见 `tests/test_nullvalue.c` 的说明）。
`ControlMask` / `CursorShow` 的 null 分支也一起打通了；`GraphLoad` 本来就是
"非字符串 → 不加载"，null 落在这条既有规则里，无需改动。

实测 90 万步：两条都 **0 次调用**（`use = 0`），所以验证只能靠单测 + 合成脚本。

### Snow(97) / SnowStart(98) / SnowStop(99) / PrimSetSnow(84)（**已实现：只记录状态**）

| id | 命令 | argc | 语义 / 证据 | 本站实现 |
| ---: | --- | ---: | --- | --- |
| 97 | Snow | 18 | handler **0x43C230**，见下面拆解 | 校验通过后记录 18 个参数原值 + 计数 |
| 98 | SnowStart | 2 | handler **0x43C4F0**：arg1 必须 int 且在 **0..1**（雪花层），然后 `snow[layer]` 表（`engine+0x688F1C + layer*0x5048`）**开关字节 = 1**；arg2 这条命令不用 | `snow_on[layer] = 1` + 计数 |
| 99 | SnowStop | 2 | handler **0x43C520**：同一处写 **0** | `snow_on[layer] = 0` + 计数 |
| 84 | PrimSetSnow | 4 | handler **0x43BC40**：arg1 必须 int 在 **1..0xFFF**（primId）、arg2 必须 int 在 **0..1**，然后往该图元的积雪参数写 | `prim_snow[primId] = on` + 计数 |

**`Snow(97)` 的 18 个参数**（handler 0x43C230，全部靠 `cmpb $0x2` + `cmp lo/hi` 校验）：

| 参数 | 区间 | 备注 |
| --- | --- | --- |
| arg1 | int **0..1** | 层号；后续层表基址 `engine+0x683F1C + arg1*0x5048`（比 SnowStart 的 `0x688F1C` 早 `0x5000`，同一块 0x5048 层结构里的不同子结构） |
| arg2 / arg3 | int **0..0x1000** | 量级像坐标或数量 |
| arg4 | int **0..0xFFF** | 与 `PrimSetSnow` 的 primId 同区间 |
| arg5 / arg6 | int **2..0x40** | |
| arg7 | int **1..0x10** | |
| arg8 / arg9 | int **10..0x2710**，且 **arg8 ≤ arg9** | 交叉约束在 `0x43C356`：`cmp %eax,%ebp; jg` 直接拒绝 |
| arg10 | int **1..0x400** | |
| arg11 / arg12 / arg13 | int **-0x1000..0x1000** | 有符号区间（`push $0xfffff000`） |
| arg14 | int **0..0x400** | |
| arg15 | int **0..0xFF**（可选，缺省 0xFF） | 0x43C41A 处失败只跳过赋值 |
| arg16 | int **0..0xFF**（可选） | 0x43C432 |
| arg17 | int **10..0x2710**（可选） | 0x43C44F |
| arg18 | int **0..0xFF**（可选） | 0x43C46D |

arg1..arg14 **全部必填**：任何一个不是 int 或越界，整条命令被丢弃（`0x43C4DD` 直接返回），
连计数都不进。全部通过后把 16 个整数压栈调 **0x431DB0(层结构, …)**（雪花参数表初始化）。
`0x4381B0(v, lo, hi)` 就是那个纯判定的辅助函数：`type==2 && lo<=value<=hi`。

脚本侧证据：iroseka 里这条命令**静态出现 1 次**（pc `0x035BC7`），脚本压了
**16 个表达式 + arg17=0 + arg18=0**；`arg17=0` 落在 10..0x2710 之外 → 按可选参数缺省处理，
说明编译器就是用常量 0 表示"这个可选参数不指定"。前 90 万步没执行到它（`unknown cmds`
里也没有它），所以只能用合成脚本验证：`tests/test_vm_edge.py` 的 `syscall-snow-97`
用例把 18 个区间内取值压栈后 `syscall 97`，从 `fvm` 汇总里断言
`snow full  1 call(s), layer=0, arg2..14 = 100 200 300 2 2 1 10 100 1 …`。

本站没有粒子/积雪渲染，四条都只记录状态（`snow_on[2]` / `prim_snow[4096]` /
`snow_vals[18]` + 可选参数位图 `snow_opt_mask`），外壳与 `fvm` 汇总打印
`snow layer=..,.. (start N / stop N), prim N call(s)`，Snow(97) 调用过时多一行
`snow full  N call(s), layer=.., arg2..14 = … , opt mask=0x…`。

本站没有粒子/积雪渲染，三条都只记录状态（`snow_on[2]` / `prim_snow[4096]`），
外壳与 `fvm` 汇总打印 `snow layer=..,.. (start N / stop N), prim N call(s)`。

### CursorShow(12) / ExitDialog(16) / MovieStop(63)（**已实现**）

| id | 命令 | argc | 语义 / 证据 | 本站实现 |
| ---: | --- | ---: | --- | --- |
| 12 | CursorShow | 1 | handler **0x4374F0**：**只看参数类型**（`cmpb $0x0,(%eax)`，null → 0、其它 → 1），然后 tail-call `0x441860(engine, 值)` | 存 `cursor_show`；参数是 `FVP_NULL`（`pushfalse`）→ 0，其它（含显式 int 0）→ 1 |
| 16 | ExitDialog | 0 | handler **0x437560**：`if (0x442860(engine))` 时置线程 ctx 的 `+0x68E7D0 = 1`；无返回值 | 只计数（条件依赖的引擎状态未建模） |
| 63 | MovieStop | 0 | handler **0x43B300**：`call 0x4220F0(engine+0x8C->0x2D4)` 停 WMV | 空操作 + 计数（本站没有视频在放，语义上正好成立） |

### InputFlash(27) / InputGetRepeat(33) / InputSetClick(37)（**已实现**）

| id | 命令 | argc | 语义 / 证据 | 本站实现 |
| ---: | --- | ---: | --- | --- |
| 27 | InputFlash | 0 | handler **0x4376A0**：`call 0x442400(engine+0x120)`，无返回值 | 只计数（原版"闪屏"的视觉没有证据） |
| 33 | InputGetRepeat | 0 | handler **0x437860**：**返回 int** = `engine+0x448` | 返回记录的 `input_repeat`（默认 0，与原版初始化值一致） |
| 37 | InputSetClick | 1 | handler **0x437920**：参数必须是 int 且只能是 **0 或 1**，写 `engine+0x438`；其它值整条忽略 | 按 0/1 校验后存 `input_click` |

### MotionPause(60) / TextPause(121)（**已实现：暂停字节，TextPause 会真的停住打字机**）

| id | 命令 | argc | 语义 / 证据 |
| ---: | --- | ---: | --- |
| 60 | MotionPause | 2 | `(primId 0..0xFFF, on 0..1)`。handler **0x43AB60**：arg1 必须 int 且在 0..0xFFF，arg2 必须 int 且在 0..1，然后写 `prim+9 = on`（一个"暂停"字节）；参数非 int 时走"等价于 0"的分支 |
| 121 | TextPause | 2 | `(twIdx 0..31, on 0..1)`。handler **0x43C9C0**：同样的校验，写 `tw+0x5DA = on` |

本站：`FvpVM` 里 `prim_pause[4096]` / `tw_pause[32]` + 两个计数；
**TextPause 会转给渲染层**（`gfx_text_set_pause()`），`gfx_text_advance()` 跳过暂停窗口，
所以 `--typewriter` 下能看到"暂停期间不再逐字推进、取消暂停后继续"的真实效果。
MotionPause 目前只记录（我们的补间按 `prim_id` 组织，暂停位还没接进 tween 推进）。

### TextFontCount(114) / TextFontGet(115) / TextFontName(116) / TextFontSet(117)（**已实现：字体表模型**）

原版 `engine+0x94` 是一个 `vector<font>`：

| id | 命令 | argc | 静态分析结论 | 本站实现 |
| ---: | --- | ---: | --- | --- |
| 114 | TextFontCount | 0 | `(end - begin) / 4` = 条数，写成 int 返回值 | 返回注册条数 |
| 115 | TextFontGet | 0 | 读 `engine+0x6a66c4`（当前字体号），写 int 返回值 | 返回 `cur_font`（默认 -1） |
| 116 | TextFontName | 1 | 要求 idx 在 `0..count-1`，取表里的名字（字符串句柄）；越界返回空串 | 返回注册的名字 |
| 117 | TextFontSet | 1 | 要求 idx 在 **-5 .. count-1**（`-5` 是原版下界，大概是内置字体的负号区间），然后切换当前字体 | 记录 `cur_font` |

**名字从哪来**：原版的名字来自 exe 的字体注册表——**这份表已经找到了**（2026-11-25
静态提取）：`.data` 里两份相同的 4 项指针表（`0x0047F07C` / `0x0047F0D0`），指向
ShiftJIS 编码的 `ＭＳ ゴシック` / `ＭＳ 明朝` / `ＭＳ Ｐゴシック` / `ＭＳ Ｐ明朝`，
与 `TextFontCount` 的量级吻合；提取脚本与基线见 `scripts/extract-exe-gdi.py`、
`ref/exe-gdi-params.json`、`docs/original-verification.md` §8.3。本站改成
「由外壳把**实际加载的位图字集**注册进来」：外壳加载完 `gfx-font-<size>.bin` 之后
调用 `fvp_vm_font_register("gfx-font-<size>")`，所以运行时 `TextFontCount` 返回
真实字集数（`fvm` 不注册 → 0 条，这是预期行为）。汇总里多一行 `fonts N name(s),
current=M`。

### Load(40) / SaveWrite(96)（**已实现：请求标志**）

| id | 命令 | argc | 语义 / 证据 |
| ---: | --- | ---: | --- |
| 40 | Load | 1 | `(slot 0..0x3E7=999)`。handler **0x43a870**：参数必须是 int 且在 0..999，然后 `engine+0xfcb = 1`（读档请求）、`engine+0xfcc = slot`，并把当前线程 ctx 的 `+0x68e7d0 = 1` |
| 96 | SaveWrite | 1 | `(slot 0..999)`。handler **0x43c1e0**：`engine+0xfca = 1`（存档请求）、`engine+0xfcc = slot`；**另外**若 `engine+0xfc9 != 0` 还会 `call 0x438540(engine+0x14, slot)` 立即落盘 |

两条命令**本身不读写文件**，只是把"请求 + 槽号"写进引擎字段，由界面/外壳一侧执行。
本站照这个模型实现：`FvpVM` 里有 `load_request / save_request / request_slot`，
并提供 `fvp_vm_take_load_request()` / `fvp_vm_take_save_request()` 给外壳取走
（取走语义和 `InputGetWheel` 一致）；两个外壳的汇总额外打印
`save/load request slot=... (load N call(s), save N call(s))`。

实测：iroseka 90 万 / 400 万步 headless 跑都没有触发这两条（它们在更后面的
交互流程里）；用合成脚本 `pushint8 5; syscall 40; pushint8 7; syscall 96`
验证接线：汇总显示 `request slot=7 (load 1 call(s), save 1 call(s))`。

### Rand(92) / TextRepaint(124)（**已实现**）

| id | 命令 | argc | 语义 / 证据 |
| ---: | --- | ---: | --- |
| 92 | Rand | 0 | **返回 int**：handler **0x437a20** 把 retval 标成 type 2，`call 0x4483da`（MSVC CRT 的 `rand()`），返回值直接当 retval → **0..RAND_MAX(0x7FFF)**。本站用固定种子 xorshift32（每次 &0x7FFF），保证同一进程内可复现 |
| 124 | TextRepaint | 0 | 无返回值：handler **0x437a50** 是 `call 0x441790(engine)`，让文本重新排版/重画。本站每帧整张画布重画，所以它是**真空操作**（只记次数） |

实测：iroseka 90 万步里两条都没有被调用（所以之前一直在"缺口"名单里但运行时看不见）。

### GaijiLoad(21) / V3DMotion(142)（**已实现：只记录参数**）

| id | 命令 | argc | 语义 / 证据 |
| ---: | --- | ---: | --- |
| 21 | GaijiLoad | 3 | `(char, size, image)`。handler **0x43f4f0**：第 1/3 个参数必须是字符串（原版 type 4/5），第 2 个必须是 int 且在 **12..0x40**；然后 `call 0x43e9c0(engine+0x6a49cc, str1, size, str2)`。实测参数形态：`size=64, "ハ", "graph/gaiji_heart68"` → **这是"外字"：把某个字符替换成 graph 包里的一张图**。**已实现（含渲染）**：图装进高号图形槽 `0x0F00+` 并 `gfx_gaiji_add(cp, size, slot)` 登记，`draw_text_run` 命中码点就按当前字号等比缩放画图、按缩放宽度推进；见 `docs/roadmap.md` 的"外字渲染" |
| 142 | V3DMotion | 6 | `(x?, y?, z?, timeMs, mode, flag?)`。handler **0x43cfe0**：arg4 必须 int 在 **1..0x493e0**（和 MotionMove 同一区间）、arg5 必须 int 在 **1..5**、arg6 当 bool，arg1..arg3 缺省取 `engine+0x6a65f0/f4/f8`。本作没有 3D 场景 |

两者本站都只记录（`gaiji_calls/size/name1/name2`、`v3d_calls/time_ms/mode`），
外壳与 `fvm` 汇总各打印一行。`GaijiLoad` 的渲染侧（字符 → 贴图）还没做，
是文本呈现里最后一块，见 `docs/roadmap.md` 的"下一步"。

### WindowMode(147) / ExitMode(17)（**已实现：只记录模式值**）

| id | 命令 | argc | 语义 / 证据 |
| ---: | --- | ---: | --- |
| 147 | WindowMode | 1 | handler **0x43d0d0**：参数必须 int 且 **-1..6**；模式 0/1 把窗口状态置 0/1（`engine->[0x8c]->[0x1fc]`）并把这个值作为返回值，模式 2 返回当前值（且当前值 ==2 时返回 **-1**），-1 走"切回"分支（还读 `[0x201]`，没读完） |
| 17 | ExitMode | 1 | handler **0x43a1a0**：参数必须 int 且 **0..4**；0 分支清 `engine+0x82` 并置当前线程 ctx 的 `+0x68e7d4 = 1`（"请求退出"一类），1..4 有各自分支 |

两个命令真正改的都是**窗口/线程层**字段，本站没有对应结构，所以只把最后一次的模式值
记进 `FvpVM`（`window_mode_last / window_state / exit_mode_last` + 调用计数），
外壳与 `fvm` 汇总打印 `window mode=.. state=.. ; exit mode=..`。

> **第 340 轮修正（返回值被吞掉）**：上面"只记录"的做法把 `WindowMode` 的**返回值**也丢了
> （`case 147` 里 `(void)fvp_vm_window_mode(...)`，`temp` 一直是 null）。但 handler `0x43d0d0`
> 对模式 0/1/2 是**有返回值**的：
>
> | 入参 | 行为 | 返回值 |
> |---|---|---|
> | 0 / 1 | 置窗口状态并记录 | **该值**（0 / 1） |
> | 2 | 查询当前状态 | **当前值**；当前值 == 2 时返回 **-1** |
> | −1 / 3..6 | 只记录 | 不写（脚本拿到 null） |
> | 其它 / 非 int | 整条忽略（连记录都不做） | 不写 |
>
> 脚本 `0x5BD98` 的窗口模式协商正是靠它：`0x5BDA5 pushglobal g2626; pushint8 2; syscall 147`
> 后 `0x5BDAD pushtemp; neq` 把返回值与 `g2626` 比较 —— 拿到 null 就永远谈不成，
> 于是该函数被反复调用（实测 736 次）。现在改成 `FvpValue *out` 输出参数，
> `case 147` 把值写进 `t->temp`；`tests/test_windowmode.c`（23 项）钉住四种入参的表。
> 默认回归路径的文本基线未受影响（`tests/compare.py --run` 仍 PASS）。

实测（iroseka 90 万步）：`WindowMode(0)` 1 次、`ExitMode(2)` 1 次。

### TextBuff(110)（**已实现：只记录尺寸**）

handler **0x43c830**（argc 3）：

```
43c834  cmpb $0x2,(%eax)        ; twIdx 必须是 int
43c840  cmp  $0x1f,%ecx         ; 且 0..31，否则整条返回
43c845  cmpb $0x2,0x8(%eax)     ; 第 2 个参数是 int?
43c864  test %edx,%edx          ;   且 >= 0 才采用
43c85d  mov  $0x8,%esi/%edi     ; 否则默认 8（第 3 个参数同理）
43c87b  call 0x430ea0(tw, a, b)
```

setter **0x430ea0**：`a`/`b` 任一 **> 0x400** 就整条放弃；否则写 u16
`tw+0x5dc = a`、`tw+0x5de = b`，并释放旧缓冲（`tw+0x520`）后重建。

所以这是"文本窗口的缓冲尺寸"（两个 0..0x400 的数，缺省 8/8），而不是排版参数。
本站只把两个数记进 `FvpVM.text_buff[32]`（我们的文本是按行存的动态串，没有固定缓冲
这一层），外壳/`fvm` 汇总打印 `text buff N call(s)`。

### GraphRGB(23) / SysProjFolder(109)（**已实现：只记录状态**）

| id | 命令 | argc | 语义 / 证据 |
| ---: | --- | ---: | --- |
| 23 | GraphRGB | 4 | `(graphId 0..0xFFF, r, g, b)`。handler **0x43a3d0**：槽号必须 int 且在 0..0xFFF；三个分量**各自**"是 int 且在 0..200"才采用，否则取默认 **100**（= 不调制）；然后 `call 0x428910(engine+0x101064+id*0x51c, r,g,b)` 并 tail-call `0x437330(engine+0x45c, id)` 通知刷新（和 GraphLoad 同一个"槽变了"回调） |
| 109 | SysProjFolder | 1 | `(folder)`。handler **0x43c7f0**：只接受 type 4/5（字符串）参数，其余直接返回；取到字符串后 tail-call `0x433c60(engine+0x6a7e78, str)` |

本站两个都**只记录**：`FvpVM` 里有 `graph_rgb[4096][3] + graph_rgb_set[]`（每个槽的
三通道）与 `proj_folder`（arena 里的字符串拷贝），外壳汇总打印
`graph rgb N call(s), folder=...`。不消费的理由：渲染端没有"100 是不是 1.0 倍、
200 是过曝还是叠色"的证据；工程目录字符串具体影响哪条资源路径也没解出。

实测（iroseka 45 s）：`GraphRGB` 调 4 次、`SysProjFolder` 调 1 次（参数是空串）。

### Control\* / Cursor\*（8 / 9 / 10 / 11，**已实现：只记录状态**）

| id | 命令 | argc | 语义 / 证据 |
| ---: | --- | ---: | --- |
| 8 | ControlMask | 1 | `engine+0x458 = (参数是 null)`。handler **0x437440**：`cmpb $0x0,(%eax)`（只看**类型字节**）+ `sete %cl` + `mov %cl,0x458(%edx)`，参数字面值不参与 |
| 9 | ControlPulse | 0 | `engine+0xfd8 = 1`。handler **0x437460**：`movb $0x1,0xfd8(%ecx)`；消费方在帧更新 0x43f6df 一带 |
| 10 | CursorChange | 1 | 参数必须是 int 且 0..3，否则整条命令无效；合法时 tail-call **0x441810** → `engine+0x88 = id`，并按 `engine+0x85/0x84` 换 Win32 光标（`*0x45d2c4` / `*0x45d250`） |
| 11 | CursorMove | 3 | `(x, y, force)`：x/y 必须是 int；鼠标设备可用时直接做，不可用时要求第三参数的**类型字节非 0**；满足则调 **0x4417c0(engine, x, y)** |

**本站的实现边界（照实写，不猜）**：这四个字段在 `FvpVM` 里都有对应状态
（`control_mask` / `pulse` / `cursor_shape` / `cursor_x, y`）+ 调用计数，外壳汇总
打印 `control mask=.. pulse=.. cursor=.. pos=..`。但：

* 值模型现在有了 null（`FVP_NULL` ≡ 原版 type 0，`pushfalse` 压的就是它），
  所以 **ControlMask 的"1 分支"可以走到了**：参数是 null → `control_mask = 1`，
  其它（包括显式压 `pushint8 0`）→ 0。CursorShow 同理（null → 0，其它 → 1）。
  CursorMove 的第三参数仍然只记录类型（`cursor_force_type`），因为下游没证据。
* 光标/屏蔽位的下游消费（换系统光标、影响动画时间轴、参与输入屏蔽）没有实现：
  没有证据说明"3 张光标位图对应什么形状"，也没有证据说明 0x458 具体屏蔽什么。

实测调用量（iroseka 45 s 外壳）：ControlMask ×38、ControlPulse ×35、
CursorChange ×1、CursorMove ×1；`unimpl cmds` 从 11 种降到 **7 种**。

### Motion\*Stop（43 / 46 / 55 / 58，**已实现**）

| id | 命令 | argc | 语义 / 证据 |
| ---: | --- | ---: | --- |
| 43 | MotionAlphaStop | 1 | (primId) 撤该图元的 alpha 补间。handler **0x43a990**；同组：`MotionAlpha`(42)、`MotionAlphaTest`(44, 0x43a9c0) |
| 46 | MotionAnimStop | 1 | (primId) 撤帧动画。handler **0x43aae0** |
| 55 | MotionMoveS2Stop | 1 | (primId) 撤缩放补间。handler **0x43b0a0** |
| 58 | MotionMoveZStop | 1 | (primId) 撤 Z 补间。handler **0x43add0** |

四条都是"动画被半路打断"时才调用：45 s 外壳实测 43×4、46×25、55×7、58×6。

本引擎的接法：补间表只有三类（`MOVE_XY` / `ALPHA` / `SCALE`，`src/motion.c`），
`fvp_motion_cancel(m, prim_id, kind)` 按"图元 + 种类"精确撤销（`kind < 0` = 全部），
`gfx_motion_cancel()` 只是薄封装，`src/syscall.c` 里 43 → ALPHA、55 → SCALE，
**46 / 58 没有对应种类 → 空操作**（原版同样是在空表上撤）。没有 gfx 上下文时
（`fvm.exe`）仍报未实现。单测 `tests/test_motion.c` 16 项（共 47）。

---

## 6. 尚未完全确证 / 下一步

1. **MotionMove 的 arg4/arg5 语义未定**：8 个参数中 (id, x, y, ?, ?, time, mode, flag) 已确定 6 个，
   arg4/arg5 的取值范围无法从 handler 判断（handler 只做类型检查后原样转发给 0x42d560/0x42d670）。
   验证方法：静态分析 motion 管理器 0x42d560（位置）与 0x42d670（缩放）的参数使用，或对脚本里
   arg4/arg5 的取值分布（vm_stats.py 输出）建模。
2. **PrimSetOP(81) 的 arg2/arg3 含义**（写 prim+0x20/+0x22，仅 type==4 生效）未定，疑为
   “不透明度/优先级”一类，需要看渲染端怎么读 prim+0x20。
3. 少数命令（Parts*/V3D*/Movie*/Snow*/LipSync*、TextFont*/TextFormat/TextFunction/TextOutSize/
   TextSuspendChr、SaveCreate/SaveWrite/Load/TitleMenu/MenuMessSkip、Debmess/BREAKPOINT）本次未展开；
   `fvp/work/vm_cmd_facts.json` 里已有它们的 handler 范围、argv 槽位读写、调用目标、字符串/全局引用，
   可直接接着做。
4. `PrimSetText(86)` 的 arg2 写入 prim+0x32（疑似“文本窗口编号”），arg3/arg4 写 X/Y；
   与 TextPrint 的 twIdx 关系还需用脚本样例确认（该命令只用 13 次）。
5. 字符串句柄 type 5/6 的两张表（ctx+0x828 / ctx+0x928）具体分工未明；解释器实现时按
   “syscall 后必须递减引用计数”处理即可与原引擎对齐。
6. **一个未解的数据布局异常**：引擎对象布局中 `engine+0x6a44c0..0x6a48c0` = ColorSet 的 256×4
   调色板（0x43d520 处 `memset(…,0,0x400)`，palette[0]=0xFF000000、palette[1]=0xFFFFFFFF），
   `engine+0x6a48c0..0x6a49c0` = flag 位图（0x440f03 `memset(…,0,0x100)`、FlagGet/Set 按 bit 访问）。
   但 TextColor 的转换表基址 `engine+0x6a491c` 落在 flag 位图内（0x6a48c0+0x5c），若按 256 项×4
   读取会越过 flag 区并覆盖 `engine+0x6a49c0`（字符串表基址）等字段。两种可能：
   (a) 该项实际上是恰好位于该区间的另一张短表（但参数上限 0xff 说明应有 256 项）；
   (b) 该表在运行期另行初始化/映射。**建议用调试器在 0x42480a 下断，dump
   `[g_481368+0x6a491c .. +0x400]` 确认内容与写入者**；解释器实现可先按“256 项 dword LUT”处理，
   或在未确认前直接把 R/G/B 当 0..255 颜色值做近似。

---

## 7. 复现脚本

| 文件 | 作用 |
|---|---|
| `fvp/work/vm_re.py` | PE 解析（段/VA↔文件偏移/字符串）、asm 静态分析索引、跳转表扫描、基础子命令 |
| `fvp/work/vm_lib.py` | 注册块解析（149 条 name/argc/handler）、hcb 表读取、注释工具 |
| `fvp/work/vm_map.py` | 验证 `id→handler` 的两种假设（shift vs name），输出 `vm_mapping.json` |
| `fvp/work/vm_stats.py` | 脚本侧逐命令参数统计（每个槽的取值直方图 + 样例点） |
| `fvp/work/vm_cmd.py` | 按 id 输出 handler 注释静态分析 + 自动提取 argv 槽位/调用/字符串/全局 |
| `fvp/work/vm_scan.py` | 静态分析查询小工具（show/near/xref/refs/callers） |
| `fvp/work/vm_imports.json` | IAT(0x45d000+) → dll!函数 对照（用于注释间接 call） |
| `fvp/work/vm_id_handler.json` | **最终 id→{name,argc,handler,use,reg_index,push_hist} 全表** |
| `fvp/work/vm_mapping.json` | shift/name 两套映射对照（含差异与用量） |
| `fvp/work/vm_reg_handlers.json` | 从静态分析重新抽取的 149 条注册记录 |
| `fvp/work/vm_cmd_facts.json` | 148 个 handler 的自动事实（槽位/调用/字符串） |
| `fvp/work/vm_handlers.txt` | 148 个 handler 的完整注释静态分析（441KB） |

运行示例（Python 用 `C:\Users\Mechrevo\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`）：

```
python fvp/work/vm_map.py            # 重新生成映射并打印差异
python fvp/work/vm_stats.py 48 54 95 # 指定 id 的脚本参数统计
python fvp/work/vm_cmd.py 77 48 42   # 指定 id 的 handler 静态分析
python fvp/work/vm_scan.py show 0x445940 120   # VM syscall 分发
```

### 命令返回值（Variant 类型）审计 —— bool 命令只有 6 条（第 482 轮，A1-4 关闭）

第 473 轮修 `PrimHit` 时只知道它一处。本轮把所有命令的返回类型一次扫清（A 类：
`ref/exe-command-returns.json`）：

* 约定：`thread+0x814` = 返回 Variant 的**类型字节**、`thread+0x818` = 值；
  类型 0 = false/null、1 = true(bool)、2 = int、5 = float、6 = str/其它。
* 三个 `movb $0,0x814` 是**线程状态复位**（伴随 `+0x810 让出` / `+0x808 状态` / `+0x820 计数`），
  不是命令返回值，必须排除：`0x441D7B`、`0x4447BF`、`0x444A10`。

**本作里返回 bool（类型 1）的命令恰好 6 条**：

| 命令 | handler | 证据（写类型 1 的指令） |
|---|---|---|
| `AudioState(3)` | `0x439D60` | `0x439DA8 movb $1,0x814(%esi)`（在播时才写；否则保持类型 0） |
| `DissolveWait(15)` | `0x437520` | `0x437545 movb $1,0x814(%eax)` |
| `FlagGet(18)` | `0x43A280` | `0x43A2C0` 写 1、`0x43A2CC` 写 0 |
| `MotionMoveS2Test(56)` | `0x43B0D0` | `0x43B10C movb $1,0x814(%esi)` |
| `PrimHit(76)` | `0x43B9C0` | `0x43BA05 movb $1,0x814(%edi)` |
| `TextPrint(123)` | `0x43CB60` | `0x43CB96 movb $1,0x814(%eax)` |

本引擎对应修复：

| 命令 | 状态 |
|---|---|
| `PrimHit(76)` | 第 473 轮改 `fvp_vm_make_bool`（原来推 int，`--typed-bool` 下 `eq(0,false)` 恒假） |
| `AudioState(3)` | **第 482 轮改** `fvp_vm_make_bool`（原来 `fvp_make_int`） |
| `FlagGet(18)` | **第 482 轮改** `fvp_vm_make_bool` |
| `DissolveWait(15)` / `MotionMoveS2Test(56)` | 早已按 legacy/faithful 分叉，类型正确 |
| `TextPrint(123)` | 我们没写返回值；本作 48 个调用点里 **0** 个读它（脚本不读）⇒ 已知缺口 |

**为什么这很重要**：`--typed-bool` 下 `int 1` 与 `bool true` 在忠实 eq 矩阵里**不相等**，
所以任何"返回 int 的布尔命令"都会让 `命令; pushtrue; neq` 之类的门控恒真/恒假 ——
第 473 轮的 `PrimHit`、以及本轮的 `AudioState`/`FlagGet` 都是这一类。
冻结基线（`fvm.exe` legacy 口径）不受影响：`tests/compare.py` 仍 PASS。

可复算：`python tests/verify_command_returns.py`；证据 `ref/exe-command-returns.json`（25 条命令的
返回写点表），提取器 `scripts/extract-exe-command-returns.py`（`--check`）。
`?` 遗留：`44/47/59` 等 `*Test` 命令没有写类型 1 的指令，它们要么返回 int 0/1、要么不设返回，
需要逐个 handler 读 `0x814/0x818` 的写法。

