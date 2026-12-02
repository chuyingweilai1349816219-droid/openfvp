# 逆向过程台账（可公开版）：第 219–229 轮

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

## 4. 当前进度

| 指标 | 数值 |
|---|---|
| 第一阶段索引 | **2,246 / 2,246**（2,227 被调用 + 19 线程入口；A 118 / G 2,128），指令 100%（索引文件内 2,249 条，其中 3 条是零调用桶的 `preseen`） |
| 零调用桶 | **1,189 / 1,189 = 100.0%**（指令 100%），A 300 / G 889 |
| 桶内仍待做 | **0 —— 全覆盖达成（3,435 / 3,435 = 100%）** |

## 5. 已知未解（照实写）

- 零调用桶剩 8 个大函数（上面列出），仍是 `?`；
- `0x35CD0`/`0x35D56` 的乘数虽已定死为 float32 的 1.875/1.6875，但「用途 = HD 坐标缩放」仍是**解释**（算术是事实）；
- `g0` 全脚本唯一写点是置 false ⇒ 主循环里 `g0 == true` 分支纯脚本不可达，疑似引擎写 `global[0]`；

  下一步查 exe 侧脚本全局数组 index 0 的写点；
- `g20`/`g22`（同步/异步启动器的两个标志）的全体写点语义未读；
- `local247`（`0x3B220` 的第 9 实参）位名未定（位 0/4/5/6/7/8/10/13 各对应哪个键）。