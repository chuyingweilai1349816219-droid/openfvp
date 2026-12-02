# 逆向过程台账（可公开版）：第 219–308 轮

> 以下内容由 DeepSeek 生成,不一定代表作者个人意愿

这一页是**逐轮明细的公开版**，给后续开发/复核用。它只记录「做了什么、结论在哪、下一步读哪里」，
**不含本地路径、不含游戏数据**。更细的原始读数（含我自己推翻自己的过程）在本地
`work/REVERSE-NOTES.md` §85–§98（该目录按 `.gitignore` 不入库）。

## 1. 怎么复现全部数字

```bash
python scripts/extract-script-floats.py       # pushfloat 编码：4 字节单精度（57 站点 / 5 个值）
python scripts/extract-exe-frame-layout.py    # 栈帧布局 + 形参槽位公式（4 个 handler）
python scripts/extract-cmd-stubs.py           # 空实现命令（handler 只有 ret $0x4）
python scripts/scan-script-callgraph.py       # 39 处 ThreadStart / 24 入口 / never_only 1,189
python scripts/scan-script-functions.py       # 2,249 条特征索引
python scripts/scan-script-zero-calls.py      # 零调用桶 1,189 条盘点
python scripts/classify-zero-shapes.py        # 零调用桶两级形状分类
python scripts/scan-script-early-return.py    # 26 个「入口即 ret」的被禁用函数
python scripts/apply-script-purposes.py       # 人工结论 → ref/script-functions.json
python scripts/apply-zero-purposes.py         # 人工+机器 → ref/script-zero-calls.json
```

python scripts/assess-remaining-g.py            # 剩余 G 分布 / 热 G 清单 / 三桶互斥
python scripts/dump-script-fn.py 0x42E9C         # 任意函数的逐条字节码（--json/--limit）
python scripts/scan-bg-family.py                 # BG 切换封装家族（结构判据，68 成员）
python scripts/extract-bg-constants.py           # 家族每成员常量（横幅/g862/素材串/比较对，全带地址）

门禁（全部只依赖字节，不跑游戏）：`tests/verify_script_zero_calls.py`、
`verify_script_early_return.py`、`verify_movie_chain.py`、`verify_script_floats.py`、
`verify_exe_frame_layout.py`、`verify_cmd_stubs.py`、`scripts/check-docs.py`。

## 2. 逐轮明细

| 轮 | 主题 | 关键结论 | 落点 |
|---:|---|---|---|
| 219 | 线程入口口径订正 | 入口 **22 → 19**：只认紧邻 `syscall 136` 的字面量；3 例 prim id 巧合（`0x00308`←776、`0x01C52`←7250、`0x1A214`←107028） | `docs/script-map.md` §10、`ref/script-callgraph.json` |
| 219 | `g74` 四值 | `-1/0/1/3`；`-1` 触发式 `g1552 ∈ {0,1,2,3}`；`3` 的唯一读者在系统菜单确认框 | §4.32 |
| 219 | `0x3B220` 返回码 | 9 个 `local12` 写点全定条件（1×4 确认 / 2×5 继续）；预确认链含 `InputGetWheel` | §4.31 |
| 220 | 零调用桶盘点 | 1,189 条；分档 有 syscall 47 / 只写全局 242 / 纯计算 7 / 极小 893 | §11.1–§11.4 |
| 221 | 栈帧与形参槽位 | 帧条目 8B、`byte0 = argc`；**`slot(i) = 254 + i − argc`（arg1 = 最先压栈）**；34,427 个 `pushstack` 零越界 | §2.1、`docs/vm-commands.md` §1.1.1 |
| 221 | 零调用桶开工 | `0x22F48` = **脚本主入口 + 主循环**（`g106` 唯二写点在此） | §11.5 |
| 222 | 形状分类 v1 | `empty` 10 + **`twin_of_live` 891**（骨架同活函数）⇒ 905 条 | §11.6 |
| 222 | 空实现命令 | handler `0x437950` 只有 `ret $0x4`，挂 3 条命令：`MenuMessSkip`(41)、`SysAtSkipName`(108)、**`TitleMenu`(141)** | §4.33 |
| 223 | 入口即 ret | **26 个被禁用函数**（零调用桶内 12 个 / 90 条死指令） | §11.7 |
| 224 | 浮点编码 | `pushfloat` = **float32**（`flds` + `add $0x4`）⇒ 常量 **1.875 / 1.6875**（旧稿 1.0/0.375 是误读） | §4.34 |
| 225 | OP/ED 链路 | `Movie(61)` → `0x43B120` → `0x422430`（打开）/`0x4221c0`（准备）；活播放器 `0x426A7`（`.wmv`），死播放器 `0x4297B`（`.mpg`）；**`.mpg` 回退段不可达** | §4.35 |
| 226 | 形状分类 v2 | **`diff_wrapper` 215**（立绘差分显示语句包装）+ **`pure_init` 6** ⇒ 1,147 | §11.8 |
| 227 | 人工 27 条 | 转发/空调用 5、BGM 播放包装 3、状态赋值 2、`EF_e*` 开关 5、`cut_*` 演出 6、其余 6 ⇒ 1,174 | §11.9 |
| 228 | 人工 5 条 | 名前面板 id 30、`line` 特效启动(`0x43CD4`)/等待(`0x43DA4`)、双图元滑动(`0x4F3B8`)、`EF_e10`(`0x7BE8F`) ⇒ 1,179 | §11.10 |
| 229 | 人工 2 条 | `0x3DFF0`（prim 186/187 组合 Motion + 等待）、`0x3DD61`（prim 188/189 停动画→释放→重装→重配置）⇒ 1,181 | §11.11 |
| 230 | 人工 8 条（**收尾**） | 全屏遮罩档位 `0x3E50B`、BGS 装载器 `0x150EF`、两表搬运 `0x6C6A6`、Debmess 诊断 `0x6EB88`、`mag_ef200/310/300` 三个特效体、地点设置 `0x1191C` ⇒ **1,189/1,189 = 100%** | §11.12 |
| 240–300 | 区间推进（60 轮，主索引 A 1,833 → 1,968） | 主索引 A **81.5% → 91.8%**；新增 17 个冻结数据、35 个门禁；清场链路/四常数/图元分段/三套音频/三套路径/存档槽位定死 | `docs/script-map.md` §4.6x–§4.98、§11.6x–§11.81 |
| 299 | 剩余 G 评估 | 281 条 / 136,250 指令；三桶互斥（引擎接触 196 / 无 syscall 80 / 仅非引擎 5）；热 G 33；**被自己的门禁抓到「口径不互斥」并修正** | `docs/remaining-g-assessment.md` |
| 300 | 区间收尾 | 交接文件（一句话状态 / 三条复算命令 / 已定死语义 / 未解决 / 下一步） | `docs/handoff.md` |
| 301 | 热 G 批 +9 | `0x42E9C`（转场主驱动 698 条 / 3,221 调用点）、`0x3F720`（3D 位移驱动 187 / 2,887）、`0x23890`、`0x3F94E`、`0x42B98`、`0x35955`、`0x36086`、`0x3F8CA`、`0x3DB12`；**订正 `TimerGet` = 进度百分比**（exe `0x43CEC0`） | `docs/script-map.md` §4.99、`docs/05-threads.md` |
| 302–303 | 热 G +2 | `0x4166E`（`se/` 三位 SE 播放器 325 / 1,491）、`0x0E514`（过场封装 221 / 946）；**`eq` 类型矩阵的坑**（int 与 true 恒等、int 0 ≠ false） | §4.100 |
| 304 | 热 G +2 + 家族冻结 | `0x13677`（285）、`0x0E9AA`（118）；**BG 切换封装家族 = 68 个成员**（结构判据）；新增 `scan-bg-family.py` / `ref/script-bg-family.json` / `verify_bg_family.py` | §4.101 |
| 306 | 热 G +2 + 常量表 | `0x147F6`（29）、`0x138A6`（41）；**家族常量表**（68 成员，全部带地址）：`extract-bg-constants.py` / `ref/script-bg-constants.json` | §4.102 |
| 307–308 | 热 G +2 | `0x3DC4A`（prim 187 第二层装载器 118 / 68）、`0x10632`（`商人の町` 98 / 37） | 本页 §6 |

## 3. 五条「给开发的提醒」（踩过的坑）

1. **形参编号有两套方向**：旧表 `argN = 255 − slot`（arg1 = 最后压栈）；引擎口径
   `slot(i) = 254 + i − argc`（arg1 = 最先压栈）。读旧表要换算 `i_new = argc + 1 − i_old`。
2. **`pushfloat` 立即数是 float32**（handler `0x445b10`：`flds` + `add $0x4`）。
   全脚本只有 5 个值：1.875、1.6875、1.4、1.24、0.75。
3. **「线程入口」只认紧邻 `syscall 136 ThreadStart` 的那条 `pushint32`**，
   不能用「任意 pushint 立即数等于某个入口」——会有 prim id 巧合（3 例已列出）。
4. **判断代码会不会执行要看跳转可达性**，不能看顺序：`.mpg` 回退段就是
   `0x426FF` 无条件 `jmp` 之后紧跟 `0x42704 jmp`，而指向 `0x42704` 的跳转为 **0 处**。
5. **函数入口下一条是 `ret` ⇒ 整个 body 不可达**（26 个，桶内 12 个，90 条死指令）。
6. **`TimerGet(id, k)` 是「进度百分比」不是「已过毫秒」**：exe handler `0x43CEC0` 在计时器运行中返回
   `elapsed × k / target`（`0x43CF39 imul` + `0x43CF3D idiv [ecx+8]`），未运行则返回 `k`。
   ⇒ 脚本里 `TimerGet(0,100) >= 100` 读作「计时器走满超时」。
7. **`jmpcond` 只在条件为 bool false 时跳**：handler `0x445A30` 是 `cmp BYTE PTR [edx],0x0` + `jne`；
   `int 0`（类型字节 2）被当成「真」。⇒ `条件; jmpcond L; 体` = 条件为**真**时执行体。
8. **`ret2` 是带值返回**：`0x444900` 把栈顶拷进 `engine+0x814/+0x818`，`pushtemp`（`0x4449F0`）
   再压回栈 ⇒ `call f; pushtemp` 才是「取函数返回值」。
9. **`eq` 类型矩阵有两个反直觉格**：默认 handler `0x444F50` = `xor eax,eax`（不等）；17 项覆盖里
   11 项恒返回 1（含 `[2,1]`）⇒ **任何 int 与 `true` 比较都判相等**；`[2,0]` 落默认 ⇒
   **`int 0` ≠ `bool false`**。⇒ 不能把 `pushint8 0` 当 `pushfalse` 用。
10. **BG 家族的第二层不是通则**：`g62 += 'b'` → `0x3DC4A`（prim 187）在 `0x13677` 有分支跳过，
    `0x0E9AA` 无条件装；判据也不是「场景名」而是「同时 call `0x3AAEF` 与 `0x3DB1F`/`0x3DC4A` 之一」。

## 4. 当前进度

| 指标 | 数值 |
|---|---|
| 主索引 A / G | **1,983 / 266**（2,249 条） |
| 合计 A / G（含零调用桶） | **3,172 / 266 = 92.3%**（3,438 条） |
| 剩余 G | **266 条 / 133,665 条指令**；其中热 G（调用点 ≥21）**20 条** |
| 零调用桶（第二阶段） | **1,189 / 1,189 = 100%**（A 1,189 / G 0） |
| 「地址+指令名」证据断言 | **15,091 条 / 0 条对不上**（`scripts/check-evidence-addresses.py`） |
| 门禁测试 / 冻结数据 / 分析脚本 | **147 个 / 89 个 / 111 个** |
| 实现代码 | **0 行**（铁律：逆向定死前不改引擎代码） |

## 5. 已知未解（照实写）

- **266 条 G** 仍未抬 A，合计 133,665 条指令；热 G 队首：`0x38B22`（167 调用点，章节过场 eyecatch）、
  `0x1495E`（121，BG 家族）、`0x365AC`（69，MotionMoveTest 大函数）、`0x4E555`（59）…
- 两条「结构级 A」的欠账：`0x5AAEC`（2,046 条主循环）与 `0x5C079`（551 条动画驱动），
  帧头/早退链/全部 syscall 站点已核，但**分支触发条件全文未逐条抄**。
- `g859`/`g860`（背景分派条件）、`g161` 的 0/1/2（场景切换类型）、BG 变体编号
  （`_000/_010/_020/_025/_030/_500`）的语义均未定。
- `0x4F0B9` 的 `arg1 = -1` 特例未读；`0x419B9(660/540, 0, false, false, false)` 的编号在停止支被忽略
  （可能只是形式参数）。
- 用户清单里的 7 项：OPTION 余 6 条、系统菜单 `return`/`0x3B220`、`fc_*` 状态机、blit `dest` 最终合成、
  `Load(40)` 行号、`global[864] ↔ sys_cap_NNN`、动画等待跳过门控（`g1551`/`g245`/`g91` 写入端）。
- OP/ED（`movie/01.wmv`）仍为最低优先级；Movie handler `0x43B120` 的最终交给谁只记了一笔。

---

## 6. 第 307–308 轮明细（本轮新增）

### 6.1 `0x3DC4A` — 背景第二层装载器（prim 187，118 条 / 68 调用点）抬 A

BG 家族 68 个成员的「第二层」共用口，读它一条即补齐整个家族的公共语义：

1. `g1575 == true` ⇒ **整段跳过直接返回**（`0x3DC4D`/`0x3DC50`/`0x3DC51`/`0x3DC52`）；
2. `MotionMoveStop(187)`（`0x3DC57`/`0x3DC5A`）、`MotionMoveZStop(187)`（`0x3DC5D`/`0x3DC60`）、
   `0x36C84()`（`0x3DC63`，帧动画停 + alpha）；
3. **9 参缺省化**：`arg2` 缺省 0（`0x3DC6D`..`0x3DC8C`，`arg6 == 600` 与否都写 0，是冗余分支）、
   **`arg3 = (arg3 或 0) + 90`**（`0x3DC8E`..`0x3DCA8`）、`arg4` 缺省 2000（`0x3DCB3`）、
   `arg5` 缺省 0（`0x3DCC1`）、`arg6` 缺省 2100（`0x3DCCE`）、`arg7` 缺省 **640**（`0x3DCDC` 1280/2）、
   `arg8` 缺省 **410**（`0x3DCED` 720/2+50）；
4. `g161 = 0`（`0x3DCF8`/`0x3DCFA`）→ `0x235C9(187)`（图元释放三连）→
   `0x3E0E5(arg1, 2, false×5, arg9)`（`0x3DD05`..`0x3DD10`）；
5. 中间 4 个辅助调用按压栈顺序：`0x3635D(local1, arg7)`（`0x3DD15`..`0x3DD1E`）、
   `0x36364(arg7, arg8)`（`0x3DD1F`..`0x3DD28`）、`0x35AB7(前两个返回值 + false)`（`0x3DD29`/`0x3DD2A`）、
   `0x35D14(local1, arg2, arg3)`（`0x3DD2F`..`0x3DD35`）；
6. 收尾 4 个引擎设置：`PrimSetZ(187, arg4)`（`0x3DD3E`）、`PrimSetRS(187, arg5, arg6)`（`0x3DD47`）、
   `PrimSetAlpha(187, 0)`（`0x3DD4E`）、`GraphRGB(187, g193, g194, g195)`（`0x3DD5C`）。

### 6.2 `0x10632` — `商人の町`／`BG021_*` 背景装载（98 条 / 37 调用点）抬 A

`0x3AAEF('商人の町')` → **`arg6` 缺省 1**（`0x10645`..`0x10650`）→ `g862 = 0`（`0x10654`）→
`0x15486(false,false)`（`0x10659`）→ `arg4` 缺省 640（`0x10667`..`0x1066D`）→ 分派：
`arg8 == -1` ⇒ `BG021_000`；`g859 >= 1` ⇒ `BG021_000`；否则 `arg9 == 1` ⇒
`0x419B9(540,0,false,false,false)` 停环境音 + `BG021_500`；`arg9 == 2` ⇒ `BG021_100`（不停音）；
`arg6 == 1` ⇒ 停音 + `BG021_001`；其余 `BG021_000` → `0x3DB1F` 载 prim 186 → `g62 += 'b'` →
`0x3DC4A` 载 prim 187（**无条件第二层**）。

### 6.3 本轮新工具

- `scripts/dump-script-fn.py`：任意函数的逐条字节码（`--json` / `--limit`），按 `initstack` 边界；
- `scripts/scan-bg-family.py` + `ref/script-bg-family.json`：BG 家族 68 成员（结构判据）；
- `scripts/extract-bg-constants.py` + `ref/script-bg-constants.json`：家族每成员常量（全带地址）；
- `scripts/assess-remaining-g.py` + `ref/remaining-g-assessment.json`：剩余 G 分布与热 G 清单；
- `tests/verify_bg_family.py` / `tests/verify_remaining_g.py` / `tests/verify_reverse_ledger.py`（本页一致性）。
