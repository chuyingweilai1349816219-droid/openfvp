/* FVP VM in C -- interpreter state (threads, frames, variables). */
#ifndef FVP_VM_H
#define FVP_VM_H

#include <stdint.h>
#include <stdio.h>

#include "encoding.h"
#include "flags.h"
#include "fvp.h"
#include "hcb.h"
#include "history.h"
#include "snd.h"
#include "textattr.h"
#include "timer.h"

/* 栈帧：照原版 exe 的**单一栈**模型（不再是"局部数组 + 实参数组"）。
 *
 * 字节级证据（work/iroseka_HD.dis，全部由 tests/verify_vm_ops.py 的锚点钉住）：
 *   call     0x4458c0：把"返回地址 = pc+4"写进 stack[sp]+4、"旧 base"写进
 *                      stack[sp]+0xa（sp **不自增**）—— 这条记录就占着
 *                      紧接着要压的那个槽。
 *   initstack 0x445890 → 0x444580(a,b)：只写该槽的 byte0 = a、byte1 = b，
 *                      然后 sp++，再压 b 个 type0 的空槽（局部变量）。
 *   于是 base = 标记槽 + 1；实参在 base-2、base-3 …；局部在 base+0 …
 *   pushstack 0x445c20：读 stack[base + (int8)操作数]（负偏移 = 实参）
 *   copystack 0x445e00：把栈顶写进 stack[base + (int8)操作数]
 *   返回     0x444660：base-- 得标记槽，弹出 b 个局部、再弹出 a 个实参
 *
 * 这解释了 `initstack 4,0` 的正文模板为什么用 pushstack 251（= -5）读 arg1：
 * 4 个实参 + 1 个标记槽，arg1 正好在 base-5。 */
typedef struct FvpFrame {
    uint32_t ret;    /* 返回地址（call 记录里的 pc+5） */
    int32_t sbase;   /* base = 标记槽下标 + 1（initstack 时记录） */
    int32_t nargs;   /* 标记槽 byte0 = A：返回时要丢弃的实参槽数 */
    int32_t nlocals; /* 标记槽 byte1 = B：initstack 压出来的局部槽数 */
    int pending;     /* call 建了帧、还没执行 initstack */
    /* 以下四个字段只给 legacy_frames（Python 参考实现口径）用：
     * 那套模型没有跨调用的值栈，局部与实参各存一个数组。 */
    FvpValue *locals;
    int32_t ndecl;   /* initstack 的 A（legacy 模型把它当"局部变量个数"） */
    FvpValue *args;
    int32_t argn;
} FvpFrame;

/* 旧的"帧槽模型"（参数槽 255-A..254、局部变量块在参数块下面，FVP_FRAME_SLOTS=1）
 * 已由上面的单一栈模型取代 —— 它把参数槽当成绝对槽 255-A..254，而原版是
 * base + (int8)操作数（见 FvpFrame 注释里的字节证据）。2026-11-27 第 326 轮起
 * 只有这一套模型。 */
#define FVP_FRAME_ARG_END 254 /* 保留：老代码/t 诊断里还引用这个上限 */

#define FVP_THREAD_SLOTS 32 /* ThreadStart/ThreadExit 的 threadNo 0..31 */
#define FVP_TIMER_COUNT 16  /* TimerSet/TimerGet 的 timerId 0..15 */

typedef struct FvpThread {
    int id;          /* 诊断用：线程编号 */
    int slot;        /* 协程槽 0..31（ThreadStart 分配）；-1 = 不在槽里（主线程） */
    uint64_t ntext;  /* 诊断用：这个线程打印了多少行台词 */
    uint32_t pc;
    const char *name;
    FvpValue *stack;
    int32_t sp;
    int32_t scap;
    FvpFrame *frames;
    int32_t nframes;
    int32_t fcap;
    int alive;
    int blocked;
    int32_t wait;
    uint64_t wake_ms; /* 时间模型：该线程到这个虚拟时刻醒 */
    int timed;        /* 1 = 按 wake_ms 定时唤醒（非旧的 yield 行为） */
    int sleep_ms;     /* ThreadSleep 请求的时长（原版 ctx+0x80C）；-1 = 不是 sleep */
    FvpValue temp;
} FvpThread;

/* (id, value) keyed dict with Python equality/hash semantics; used by the
 * garr_* / larr_* opcodes (the reference uses a Python dict). */
typedef struct FvpKey {
    uint16_t id;
    uint8_t type;
    int64_t i;
    double f;
    const FvpStr *s;
} FvpKey;

typedef struct FvpMapEntry {
    FvpKey key;
    FvpValue val;
    uint8_t used;
} FvpMapEntry;

typedef struct FvpMap {
    FvpMapEntry *entries;
    size_t cap;
    size_t count;
} FvpMap;

typedef struct FvpTextLine {
    FvpValue layer;
    FvpStr *text;
} FvpTextLine;

/* SaveData(95) 的记录。脚本用它把游戏状态摊平成"可存的数据"；本作实测每个存档
 * 只发几次，所以用一个固定上限的环形表既能全收也能报告溢出。字段含义见
 * docs/save-format.md §4（kind 0..13 的语义仍未解）。 */
#define FVP_SAVE_DATA_MAX 256
typedef struct FvpSaveData {
    int kind;
    int idx;
    int64_t value;
} FvpSaveData;

/* 16 个引擎定时器的状态（TimerSet/TimerGet/TimerSuspend）。语义与换算在
 * src/timer.c；elapsed 由 vm.virtual_ms 推导，默认没开 --timeline 时时钟恒 0
 * → TimerGet 返回 0，与旧的「未实现返回 0」行为一致。 */

/* ------------------------------------------------------------------ */
/* Optional render-layer attachment (src/gfx.c)                        */
/*                                                                     */
/* fvm.exe never attaches one: every rendering command in syscall.c     */
/* then takes the exact same code path as before (no-op / temp value).  */
/* A window shell or fvp/tests/render_vm.c can attach a Gfx context so  */
/* the script paints while it runs.                                     */
/* ------------------------------------------------------------------ */

struct Gfx;

#define FVP_GFX_PRIM_MAX 4096 /* must match GFX_PRIM_MAX in src/gfx.h */

typedef struct FvpGfxBridge {
    struct Gfx *gfx;
    /* Shadow of prim.graph: MotionAnim needs the graph slot of a prim and
     * gfx.h intentionally exposes no primitive getter.  Kept in sync by the
     * syscall layer (PrimSetNull/Sprt/Text/Tile resets, PrimSetSprt). */
    int32_t prim_graph[FVP_GFX_PRIM_MAX];
    /* Optional TextPrint/TextClear observer.  Used by the snapshot test to
     * reproduce render.py's --hold-text convention; NULL in fvm.exe.  The
     * text pointer is only valid for the duration of the call. */
    void (*on_text)(void *ud, int layer, const char *text, int clear);
    void *text_ud;
} FvpGfxBridge;

/* ------------------------------------------------------------------ */
/* Optional audio attachment (src/snd.c + src/bin.c)                   */
/*                                                                     */
/* fvm.exe never attaches one: every audio (Audio/Sound) command in syscall.c */
/* then takes the exact same code path as before (unimplemented/stub).  */
/* A window shell or fvp/tests/audio_vm.c attaches an Snd context so    */
/* AudioLoad/AudioPlay/... really play.  Resource names from the script */
/* ("bgm/001", "voice/01001530", "se/201", ...) are resolved lazily    */
/* from the game's BIN packages (src/bin.c) and decoded at play time   */
/* by src/snd.c -- never at load time, an Ogg BGM is ~22 MB decoded.    */
/* ------------------------------------------------------------------ */

struct Snd;
struct BinArchive;

#define FVP_SND_ARCHIVE_MAX 12     /* 12 packages shipped with the game */
#define FVP_SND_AUDIO_SLOTS 4      /* AudioLoad/AudioPlay channel 0..3  */
#define FVP_SND_SOUND_SLOTS 256    /* SoundLoad/SoundPlay index 0..255  */
#define FVP_SND_TYPES 10           /* AudioType/SoundType value 0..9    */

typedef enum FvpSndCategory {
    FVP_SND_CAT_UNKNOWN = -1,
    FVP_SND_CAT_BGM = 0,
    FVP_SND_CAT_VOICE = 1,
    FVP_SND_CAT_SE = 2
} FvpSndCategory;

typedef struct FvpSndArchive {
    char *path;               /* archive path (malloc'd)                  */
    struct BinArchive *bin;   /* opened lazily; NULL = not tried/failed   */
    int tried;                /* open was attempted (bin may still be NULL) */
} FvpSndArchive;

/* One Audio* channel slot (0..3) or one legacy Sound* slot (0..255). */
typedef struct FvpSndSlot {
    char *name;      /* resource name from the last Load (malloc'd)     */
    int type;        /* AudioType/SoundType raw 0..9, -1 = unset        */
    int volume;      /* 0..100                                          */
    int loop;        /* loop flag of the last play                      */
    int silent;      /* AudioSilentOn                                   */
    int playing;     /* last play succeeded and not stopped             */
    int snd_chan;    /* SND_CH_* it plays on, -1 = none                 */
} FvpSndSlot;

/* Counters the tests / the shell can print.  Pure diagnostics. */
typedef struct FvpSndStats {
    uint32_t loads, plays, stops, vols, types, states, silent_on;
    uint32_t resolved, unresolved, decode_fail;
    uint32_t plays_bgm, plays_voice, plays_se;
    unsigned bgm_crossfades; /* BGM 交叉淡入淡出次数 */
} FvpSndStats;

/* Event kinds for the optional observer hook. */
enum {
    FVP_SND_EV_LOAD = 1,
    FVP_SND_EV_PLAY = 2,
    FVP_SND_EV_STOP = 3,
    FVP_SND_EV_VOL = 4,
    FVP_SND_EV_TYPE = 5,
    FVP_SND_EV_SILENT = 6,
    FVP_SND_EV_STATE = 7
};

/* One observed audio command.  `name`/`archive` point into bridge-owned
 * memory and are only valid for the duration of the callback. */
typedef struct FvpSndEvent {
    int cid;         /* syscall id (0..6, 100..107)                     */
    int kind;        /* FVP_SND_EV_*                                    */
    int slot;        /* Audio channel or legacy Sound index             */
    int chan;        /* SND_CH_* it plays on, -1 = not playing          */
    int category;    /* FvpSndCategory, -1 = unknown                    */
    int ok;          /* resolve+decode succeeded (play/load events)     */
    int loop;
    int volume;      /* 0..100                                          */
    int type;        /* raw AudioType/SoundType argument, -1 = unset    */
    const char *name;    /* requested resource name (may be NULL)       */
    const char *archive; /* archive basename it resolved to, or NULL    */
} FvpSndEvent;

typedef struct FvpSndBridge {
    struct Snd *snd;
    FvpSndArchive archives[FVP_SND_ARCHIVE_MAX];
    int narchives;
    FvpSndSlot audio[FVP_SND_AUDIO_SLOTS];
    FvpSndSlot sound[FVP_SND_SOUND_SLOTS];
    int master_vol;                    /* 0..100, default 100          */
    int master_configured;             /* a non-zero master value arrived */
    int type_vol[FVP_SND_TYPES];       /* 0..100 per mixing group      */
    int type_configured[FVP_SND_TYPES];
    int se_next;                       /* round-robin SE cursor        */
    int bgm_chan;                      /* 当前承载 BGM 的通道（两个 BGM 通道轮换） */
    int bgm_xfade_ms;                  /* BGM 交叉淡入淡出时长（0 = 硬切） */
    FvpSndSlot *chan_owner[SND_CH_COUNT]; /* who plays on each SND chan */
    FvpSndStats stats;
    void (*on_event)(void *ud, const FvpSndEvent *ev);
    void *event_ud;
} FvpSndBridge;

/* GraphRGB 的槽号上限（静态分析 0..0xFFF）。 */
#define FVP_GRAPH_SLOTS 4096

/* prim 数量（engine 里是 0x61DD64 + id*0x34，id 0..0xFFF）。 */
#define FVP_PRIM_COUNT 4096

/* 字体表上限（外壳实际只会注册几套位图字集）。 */
#define FVP_MAX_FONT_NAMES 16

typedef struct FvpVM {
    FvpHcb *hcb;
    FvpValue globals[FVP_GLOBAL_COUNT];
    /* 哪些 global 被脚本写过。忠实模式（bool_type）下"没写过"要读成 FVP_NULL
     * （原版 Variant 默认 type 0），默认模式不看这张表。 */
    unsigned char globals_set[FVP_GLOBAL_COUNT];
    FvpMap garr;
    FvpMap larr;
    FvpThread **threads;
    size_t nthreads;
    size_t thread_cap;
    FvpThread *cur;
    uint64_t steps;
    uint64_t max_steps;
    /* 卡死侦测（脚本自带的死循环）。连续 stall_after 步没有执行任何 syscall
     * 就判定"卡住了"：stall_at = 命中的步数、stall_span = 那段无 syscall 的
     * 步数、stall_pc = 最后执行的那条指令的地址。stall_after == 0 表示关闭。
     * 为什么用"没 syscall"当判据：正常脚本每几十~几千步就有一条命令（画图、
     * 文本、定时器…），连续几百万步一条命令都没有只可能是脚本在自旋。 */
    /* 控制 / 光标组的状态（ControlMask 8 / ControlPulse 9 / CursorChange 10 /
     * CursorMove 11），见 fvp_vm_control_mask 的注释。 */
    unsigned char control_mask; /* engine+0x458：1 = 参数是 null（type 0） */
    unsigned char control_mask_type; /* 最近一次 ControlMask 参数的 type（诊断） */
    unsigned char pulse;        /* engine+0xfd8：置 1 后不会再被这几条命令清零 */
    int cursor_shape;           /* engine+0x88：0..3，-1 = 还没设过 */
    int cursor_x;
    int cursor_y;
    int cursor_moved;           /* CursorMove 是否生效过 */
    unsigned char cursor_force_type; /* CursorMove 第三参数的类型（诊断） */
    uint64_t control_calls[4];  /* 4 条命令各自的调用次数（诊断用） */

    uint64_t last_syscall_step;
    uint64_t stall_after;
    uint64_t stall_at;
    uint64_t stall_span;
    uint32_t stall_pc;
    uint32_t last_pc;
    int64_t click_period;
    /* 合成点击返回的**位掩码**。原版 InputGetDown 返回 *(engine+0x43C)，
     * 那是一位掩码（0x4310A4 处就有人 	est %edx,0x43c(%ecx) 测位），脚本
     * 又用 	est（= (a & (1<<b)) != 0）逐位取，所以只返回 1（bit 0）永远
     * 满足不了 poll bit 1 / bit 3 的等待循环。默认 1 = 保持既有行为。 */
    int click_mask;
    /* 帧级点击掩码：一次点击只在**当前帧**内有效。原版 InputGetDown(31) 返回
     * engine+0x43C，那是输入子系统每帧采样的位掩码——同一帧里脚本调多少次都
     * 是同一个值。我们过去只让"第一条被轮询到的 InputGetDown"看到按下，脚本
     * 那种"先推进对话、再分发快捷命令条（fc_*）"的结构就永远收不到点击，
     * 右下角图标因此点不动。非 0 时 InputGetDown 直接返回它；外层在 VM 时间片
     * 结束时清零。 */
    int frame_click_mask;
    /* 上一帧的点击掩码：InputGetUp(35) 用它算"抬起边沿"（上一帧按下、本帧
     * 没按下）。原版抬起也是输入子系统每帧采样出来的。 */
    int prev_frame_click_mask;
    /* ---- 菜单键位（外壳输入模型，非原版常量）----------------------------
     *
     * 原版打开脚本侧系统菜单/回想界面的入口在 `0x3AB0D`（主输入轮询循环）：
     *   0x3AF5C  g124 != true ?            （忙标志，null/false 才继续）
     *   0x3AF66  g34  != true ?            （另一个忙标志）
     *   0x3AF6B  test 位 9, InputGetDown() （= (1<<9) & mask）
     *   0x3AF70  InputGetWheel() > 0
     *   0x3AF78  两者都假 -> 跳过
     *   0x3AF7D  g158 = true
     *   0x3AF81  call 0x3CD9C              （菜单一次性动作：0x24093 夹 0x68D79）
     * 即**位 9（掩码 0x200）** 是脚本认定的"菜单键"。原版这个位由哪个物理
     * 按键产生**静态不可得**（ref/exe-input-mask.json：engine+0x43C 的写点在
     * exe 之外），所以外壳自己选一个键，并把它标成模型：
     *   - menu_every > 0 时，第 0、menu_every、2×menu_every… 次合成点击把掩码
     *     换成 menu_mask（默认 0x200 = 位 9），其余点击仍用 click_mask；
     *   - menu_every == 0（默认）=> 不注入，保持旧行为（冻结基线不受影响）。
     * 这只影响"外壳怎么按键"，不改变脚本/引擎语义。 */
    int menu_mask;
    /* 合成点击的**持续宽度**（步数）。原版 InputGetDown 返回的是"本帧"的
     * engine+0x43C 掩码 —— 一整帧内所有查询都看得到；而 step 周期模型只在
     * `steps % click_period == 0` 那**一条指令**上为按下，脚本稍晚一步轮询就
     * 完全看不到点击（实测：标题确认体 0x59485 只被测到 1 次且当时无点击）。
     * click_hold > 1 时把"按下"铺开成 `(steps % click_period) < click_hold`，
     * 模拟一帧的宽度；默认 1 = 旧行为（冻结基线不受影响）。 */
    int click_hold;
    /* 交替点击掩码（-1 = 关闭）。原版玩家在不同阶段按不同键：标题的"开始游戏"
     * 要 `InputGetDown` 位 2（0x59C5A）、而正文推进要位 1（0x5BD52）；单一掩码
     * 二者不可兼得（位 1 出现在标题反而像"取消"，实测 0x0F 出 0 行）。这里允许
     * 配第二个掩码：第 2k 次点击用 click_mask、第 2k+1 次用 click_mask_alt，
     * 模拟"玩家换了个键"。属**外壳输入模型**，默认关闭（-1）。 */
    int click_mask_alt;
    /* 让 InputGetState(34) 跟随合成点击（1 = 开）：真实玩家按键是"按下→抬起"，
     * 状态会变；恒定 key_mask 没有边沿，脚本里等边沿的判定永远不会触发。
     * 打开后 34 返回与 31 相同的合成掩码（按下窗口内非 0、窗口外 0），
     * 于是"按住/松开"就都有了。属**外壳输入模型**，默认 0。 */
    int key_follow_click;
    /* 合成点击掩码轮播（外壳输入模型）：脚本主循环会判 `InputGetState` 的
     * 位 0/1/2/5/6/8/9/10/11/12/13/24（0x5AD16..0x5BD54 共 25 处），
     * 单一掩码不可能同时满足；真实玩家是一段时间按不同键。这里允许给一串
     * 掩码，按点击次序轮换：第 k 次点击用 masks[k % n]。默认 n = 0（关）。 */
    /* 阅读停顿（外壳输入模型）：每 pause_every 步里取前 pause_len 步作为
     * "无输入窗口"。真实玩家读字时既不按键也不移动；我们的合成输入一直按着
     * 会驱动 g80（推进/跳过）恒真、文本帧几乎采不到。开这个窗口后脚本会停在
     * 当前文本上，--screenshot-text-dir 才有连续可读帧。默认 0 = 关。 */
    /* 脚本化输入（外壳模型，按 VM 步号触发）：`script_until` 之前一律返回
     * `script_mask`。用途：让"先跑剧情、再按菜单键"这类时序**完全可复现**
     * —— 靠周期轮换掩码时，同一参数两次跑会走不同分支（375/376 轮踩过）。 */
    int script_mask;
    uint64_t script_until;
    /* 按"点击周期"覆盖掩码：第 k 个周期的掩码 = script_period_mask[k]，-1 表示
     * 该周期不覆盖（继续用 click_masks 轮换）。这样脚本化输入**复用**已有的
     * click_hold/释放边沿逻辑（直接铺窗口会丢掉 InputGetUp 的边沿）。 */
    int script_period_mask[4096];
    int script_period_n;
    unsigned dbg_pc; /* FVP_DBG_PC=0xADDR：命中该 pc 时打印局部槽（诊断用，默认 0） */
    int pause_every;
    int pause_len;
    int click_masks[16];
    int click_mask_n;
    int key_follow_click2_unused; /* 占位，保持结构体对齐无忧 */
    int menu_every;
    /* ThreadNext(133) 的调用次数。一次 ThreadNext = 所有线程让出一次 = 原版的一帧；
     * 没有逐帧循环的外壳（headless）用它推算动画时钟该走多少毫秒。 */
    uint64_t thread_next_calls;
    int64_t cx;
    int64_t cy;
    int64_t key_mask;
    int quiet;
    /* 实验开关（默认 0 = 现值模型）：1 = "类型即真假"。
     *
     * 静态分析证据（handler 0x445a30）明确：jmpcond 只看弹出值的**类型字节**
     * （`cmpb $0x0,(%edx)`，type == 0 才跳），比较类 opcode 把结果写进类型字节。
     * 但本项目的冻结基准（ref/ref-900k.txt）是在"数值真假"模型下生成的，
     * 所以默认行为保持不变，把这个语义放在开关后面做 A/B（见 docs/roadmap.md
     * 「值模型的第二步」）。打开后：比较/逻辑/位测试类 opcode 为假时压
     * FVP_NULL（type 0）、为真时压 int 1；jmpcond 只在 type == FVP_NULL 时跳。 */
    int bool_type;
    /* 「类型布尔」模式（默认 0）：把**比较/逻辑/位测试**的结果表示成真正的
     * FVP_BOOL，并让 jmpcond 按原版规则判假 —— 这两件事必须一起做：
     *
     *   - 原版 jmpcond（handler 0x445A30: `cmpb $0x0,(%edx)`）只在**类型字节 == 0**
     *     时跳；而比较类 opcode 把真假写进**类型字节**（0 = 假）。
     *   - 本 VM 的 FVP_NULL(3) 对应原版 type 0，FVP_BOOL(4) 对应原版 type 1。
     *     所以"假" = FVP_NULL 或 FVP_BOOL(i == 0)；int/float/string 一律算真。
     *
     * 为什么不能只改 jmpcond：我们的比较在默认模式下压 int 0/1，如果 jmpcond 把
     * int 当"真"，所有 `eq/le; jmpcond` 条件都会永远成立（实测 900k 文本 0 行）。
     * 反过来只改比较（照 bool_type 压 FVP_NULL）会把 0x25/0x27 的**极性**也翻掉，
     * 脚本 `for (i=52; i<=88; i++)`（0x38AA3 `le`）会永不退出（实测 9721 次空转）。
     *
     * 结论：脚本自身控制流证明 `0x25/0x27` 在**默认极性**下才是 `le/ge`
     * （`for i<=88` 必须终止），所以本模式**只改值表示 + jmpcond**，
     * 不动比较极性。证据：0x3AD0F 的 `pushint8 0; jmpcond` 在原版不跳（int 不是
     * type 0），我们的默认 VM 却跳了，于是整段输入处理（0x3ADE2 InputGetDown、
     * 0x3AF57 菜单门控）被跳过。见 docs/ingame-menu.md 附五。
     *
     * legacy_frames / 冻结基线路径默认关闭本模式。 */
    int typed_bool;
    /* 指令级忠实开关（默认 0 = 历史行为，保住冻结文本基线）。
     *
     * 2026-11-27 的 exe 字节证据（ref/exe-vm-ops.json）：
     *   - `0x444940`（op 0x08）整段只写类型字节 0 → **pushfalse/null**；
     *   - `0x444960`（op 0x09）整段只写类型字节 1 → **pushtrue**；
     *   - `0x4449F0`（op 0x14 pushtemp）压栈后把返回槽 +0x814 **清 0**；
     *   - `Motion*Test` 把"还在跑"写成类型字节 1/0，不写 int。
     * 我们此前把 0x08/0x09 的名字与语义写反、pushtemp 不清槽、`*Test` 恒返回 1，
     * 导致 `DissolveWait` 的查询式轮询与 `MotionAlphaTest/ZTest` 的等待环永远
     * 出不来（① 的卡点）。asm 1 = 按上面的字节语义执行。 */
    int faithful_ops;
    /* 只把比较类 opcode（0x22..0x27）换成 exe 的 7×7 类型对矩阵
     * （`fvp_pair_cmp_faithful`），**不动** jmpcond 的真假判据与结果的表示。
     *
     * 为什么单独一个开关：`0x3A21D` 那段文本模板用 `pushfalse`（类型 0）当
     * 模式位，再做 `模式 == 0`（int）。exe 的矩阵里 (type 0, type 2) 没被覆盖
     * → 恒返回 0 → **不相等**；而我们的宽松 eq 把 null 当数值 0 → 相等，
     * 于是模板多拼了一个「」」（见 CHANGELOG 一百二十续）。`--bool-type` 虽然
     * 也走矩阵，但它同时改 jmpcond 与结果表示，会把别的循环卡住；
     * `--cmp-matrix` 只换比较，用来单独验证这一条。 */
    int cmp_matrix;
    /* 帧/栈模型的旧算式（默认 0 = 按 exe 字节；1 = 复现 Python 参考实现的口径）。
     *
     * exe 的返回例程 `0x444660` 在 `0x44473D` 明确算 `sp = 标记槽 - A`
     * （**不减 B**：B 个局部本来就在标记槽之上）。而 `ref/fvm_ref.py`
     * 用的是"局部数组 + 实参数组"的另一套模型，`ref/ref-900k.txt` 这份
     * 冻结文本基线正是它产出的。两套口径在正文模板上不等价：
     * 旧口径每次从"有局部变量"的函数返回都会让 sp 少 B 格，
     * 实参随之错位 —— 正文模板的 `pushstack 251` 因此读到过期槽。
     *
     * 所以：`bin/fvp.exe`（游戏）默认 0，按 exe 走；
     * `bin/fvm.exe` / `fvp-headless.exe`（回归跑分）默认 1，
     * 保住冻结基线；要跑 exe 口径就加 `--exe-frames`。
     * 差异本身见 CHANGELOG 一百三十五续。 */
    int legacy_frames;
    /* 比较极性开关（默认 0 = 沿用 Python 参考实现的口径）。
     *
     * exe 的 `0x25` = 表 A + `sete` → `!(a<b)` = **a>=b**；`0x27` = 表 B +
     * `sete` → `!(a>b)` = **a<=b**。旧默认把这两条写反（`0x25` 当 le、
     * `0x27` 当 ge）—— 那是 `ref/fvm_ref.py` 的口径，而且整套控制流是按它
     * 校准的：直接全局翻会让 fvm 的 900k 输出变成 **0 行**（实测）。
     *
     * 打开本开关（`--exe-cmp`）就按 exe 极性算。实证收益：标题菜单的
     * album 判据 `0x587BB..0x587CB`（`pushglobal 3; pushint8 1; le;
     * jmpcond → 加载 title_album*`，g3 = 0）在 exe 极性下会真的加载
     * `graph/title_album`（否则整组没有纹理 → 用户看到的"只有 4 项"）。 */
    int exe_polarity;
    /* 未赋值 global 的读出口径（默认 0 = int 0；1 = null）。
     *
     * exe 的 global 数组是 Variant 数组，启动时全 0 = **type 0 = null/false**；
     * `popglobal` 才往里写。所以"脚本没写过"的 global 在原版读出来是 null
     * （type 0），不是 int 0。我们的 FvpValue 把 int 排在 type 0、null 排在
     * type 3，两者恰好错开 —— 不补这一条，`eq(g226, null)` 这类"新行判据"
     * 在**第一次**进文本模板时就判错（g226 是未赋值的 int 0 → 不等于 null），
     * 于是走了"续行"分支：`0x3A6D8 TextPrint(0, g226)` 打出 `[0] 0`，
     * `0x3A28D` 的 `g222 <= 1` 又让 `」` 被追加。
     *
     * 打开本开关（`--null-unset`）后，0x0f 读未写过的 global 压 FVP_NULL，
     * 与 exe 的零初始化完全一致；legacy 回归口径不受影响（它复现的
     * `ref/fvm_ref.py` 本来就是 int 0 语义，冻结基线靠它）。 */
    int null_unset;
    FvpArena arena;         /* runtime strings (concat, int -> str) */
    FvpTextLine *text;
    size_t ntext;
    size_t text_cap;
    uint32_t *unknown_count; /* 65536 counters */
    int thread_ids;          /* 下一个线程编号 */
    uint16_t *unknown_order;
    size_t nunknown;
    size_t ucap;
    FILE *pctrace;
    int warned_neg_str;
    FvpGfxBridge *gfx_bridge; /* NULL = rendering commands are no-ops */
    FvpSndBridge *snd_bridge; /* NULL = audio commands are no-ops */
    /* 全局 flag 位图（FlagGet/FlagSet, id 0..0x7FF）。save/save.bin 里那 256
     * 字节就是它的原始拷贝，见 src/flags.h 与 docs/save-format.md §3.5。 */
    unsigned char flags[FVP_FLAG_BYTES];
    /* 32 个文本窗口的颜色 / 字号 / 速度（TextColor/TextSize/TextSpeed）。 */
    FvpTextAttr textattr[FVP_TEXT_WINDOWS];
    /* parts（部件/角色合成层）与组移动。静态分析：
     *   66 PartsMotion(partsId 0..0x3F, …)      handler 0x43B3E0：arg1 0..0x3F、arg2 int
     *   67 PartsMotionPause(partsId 0..0x3F, …) handler 0x43B440：同上校验
     *   68 PartsMotionStop(partsId **1..0x3F**) handler 0x43B480：tail-call
     *      `0x4264C0(engine+0x651D70, id)`（和位置补间同一个管理器）
     *   70 PartsRGB(partsId 0..0x3F, r, g, b)   handler 0x43B500：分量规则与 GraphRGB
     *      完全相同（int 且 0..200，否则默认 100）
     *   74 PrimGroupMove(id **1..0xFFF**, …)    handler 0x43B980：arg2 也是 int
     * 本站都没有"部件动画/组位移"的渲染语义，按记录处理（值 + 计数）。 */
    /* ColorSet(7) 写的调色板：256 项 BGRA（原版 engine+0x6A44C0）。
 * 渲染端目前还不用它（tile 的索引色查表是后续一轮），但状态要与原版一致。 */
unsigned char palette[256][4];
unsigned char palette_set[256];
uint64_t color_set_calls;
unsigned char parts_rgb[64][3];
    unsigned char parts_rgb_set[64];
    unsigned char parts_motion[64]; /* 最近一次 PartsMotion 的 arg2（诊断） */
    unsigned int parts_motion_time[64]; /* 最近一次 PartsMotion 的 arg3（时长 ms） */
    int prim_group_move_last[2];
    uint64_t parts_motion_calls;
    uint64_t parts_motion_pause_calls;
    uint64_t parts_motion_stop_calls;
uint64_t parts_motion_test_calls; /* PartsMotionTest(69) 调用次数 */
    uint64_t parts_rgb_calls;
    uint64_t prim_group_move_calls;

    /* SnowStart(98) / SnowStop(99) / PrimSetSnow(84)。静态分析：
     *   98 SnowStart(layer 0..1, …) → handler 0x43C4F0：`snow[layer]+0x688F1C 处 = 1`，
     *      层号按 `layer*0x5048` 索引（两层雪花系统的参数表）
     *   99 SnowStop(layer 0..1, …)  → handler 0x43C520：同一处写 0
     *   84 PrimSetSnow(primId 1..0xFFF, on 0..1, …) → handler 0x43BC40：校验后
     *      调 0x43????（每个图元的积雪参数），本站只记录 on
     * 本站没有粒子/积雪渲染，三条都只记录状态 + 计数（写入用位，不猜画面）。 */
    unsigned char snow_on[2];        /* SnowStart/Stop 的开关 */
    unsigned char prim_snow[FVP_PRIM_COUNT]; /* PrimSetSnow 的 on */
    uint64_t snow_start_calls;
    uint64_t snow_stop_calls;
    uint64_t prim_snow_calls;

    /* Snow(97)：18 个参数的大命令（iroseka 实测调用过 1 次，脚本只压了 16 个值）。
     * 静态分析 handler **0x43C230**：
     *   - arg1 int 0..1（层号）→ 后面的层表基址 `engine+0x683F1C + arg1*0x5048`
     *     （比 SnowStart 的 0x688F1C 早 0x5000，同一块 0x5048 层结构的不同子结构）
     *   - arg2/arg3 int 0..0x1000、arg4 int 0..0xFFF（很像 primId 量级）
     *   - arg5/arg6 int 2..0x40、arg7 int 1..0x10、arg8/arg9 int 10..0x2710
     *     且额外要求 **arg8 <= arg9**（`0x43C356` 处 `cmp %eax,%ebp; jg` 拒绝）
     *   - arg10 int 1..0x400、arg11..arg13 int -0x1000..0x1000、arg14 int 0..0x400
     *   - arg1..arg14 **全部必填**（任何一个不是 int 或越界 → 整条命令丢弃）
     *   - arg15..arg18 可选（`0x43C41A/432/44F/46D` 处失败只跳过赋值）：
     *     arg15 0..0xFF（缺省 0xFF）、arg16 0..0xFF、arg17 10..0x2710、
     *     arg18 0..0xFF
     *   - 全部通过后把 16 个整数压栈调 **0x431DB0(层结构, …)**（雪花参数表初始化）
     * 本站没有雪花渲染：只把校验通过的原值记下来（`snow_vals[18]` + 可选位图）。 */
    int snow_calls;
    int snow_layer;                     /* arg1 */
    int snow_vals[18];                  /* 校验通过的参数原值（可选参数缺省记 0） */
    unsigned short snow_opt_mask;       /* bit k = arg(15+k) 给出了合法值 */

    /* CursorShow(12) / ExitDialog(16) / MovieStop(63)。静态分析：
     *   12 CursorShow(v) → handler 0x4374F0：**只看类型**（null → 0、其它 → 1），
     *      然后 tail-call 0x441860(engine, 值)。本站的值模型没有 null，
     *      脚本压出来的都是具体值 → 恒为 1（与 ControlMask 同一处限制，已记录）。
     *   16 ExitDialog()  → handler 0x437560：`if (0x442860(engine))` 时置
     *      线程 ctx 的 +0x68E7D0 = 1（"本帧有事要做"的标记）；没有返回值。
     *   63 MovieStop()   → handler 0x43B300：`call 0x4220F0(engine+0x8C->0x2D4)`
     *      停掉 WMV 播放器。本站没有视频播放，停 = 空操作（语义上正好成立）。 */
    unsigned char cursor_show;   /* 1 = 显示光标（默认 1） */
    uint64_t exit_dialog_calls;
    uint64_t movie_stop_calls;

    /* LipAnim(38) / LipSync(39)：口型（lip sync）系统。静态分析：
     *   `engine+0x683E74` 是 **4 个槽**的口型表（每槽 0x20 字节）：
     *     +4 = 状态字节（0=空、1=停、2=播放中）
     *     +8 = 槽号（0x42D700 释放时写回 engine+0x84 的空闲栈）
     *     +0xa = i16 的 id
     *   38 LipAnim(id 1..0xFFF, mode 0..3 **或 null**, arg3 1..0xFFF,
     *              arg4 1..300000, arg5 1..0xFFF, arg6 1..300000,
     *              [arg7 1..0xFFF, arg8 1..300000])
     *      handler **0x43A6E0**：arg2 为 null → 只调 0x42D700(id) 停掉；
     *      否则 arg1..arg6 必填、arg7/arg8 可选（缺省补 0），全过才
     *      0x42EFA0(表, id, mode, …)：先停旧的，再从空闲栈挑一个槽写入 8 个参数
     *      并置状态 1。
     *   39 LipSync(id 1..0xFFF, on) → handler **0x43A830**：
     *      `arg2.type == 0`（null）→ 0，否则 → 1，再 0x428870(表, id, on)：
     *      在 4 个槽里按 id 找到条目，on → 状态字节 = 2，off → 0x4283A0 停 +
     *      状态字节 = 1。
     * 本站没有口型渲染，两条都只记录参数 + 计数。`pushfalse` 现在压的是
     * FVP_NULL（原版 Variant type 0），所以 LipAnim 的"只停"分支
     * （arg2 为 null → 0x42D700(id)）与 LipSync 的 on=0 分支都**能走到**了。 */
    uint64_t lip_anim_calls;
    uint64_t lip_anim_stop_calls; /* LipAnim(arg1, null)：只停，不启动 */
    uint64_t lip_sync_calls;
    int lip_anim_id;      /* arg1 */
    int lip_anim_mode;    /* arg2（"只停"分支不写） */
    int lip_anim_arg[8];  /* arg1..arg8 原值；可选参数缺省记 0 */
    int lip_sync_id;      /* arg1 */
    int lip_sync_on;      /* 1 = 第二参数不是 null（播），0 = null（停） */

    /* InputFlash(27) / InputGetRepeat(33) / InputSetClick(37)：输入微调。静态分析：
     *   27 InputFlash()        → handler 0x4376A0，`call 0x442400(engine+0x120)`，无返回值
     *   33 InputGetRepeat()    → handler 0x437860，**返回 int**（engine+0x448）
     *   37 InputSetClick(v)    → handler 0x437920，v 必须是 int 0 或 1，写 engine+0x438
     * 本站：Flash 只计数（原版那一下"闪屏"的视觉没有证据）；GetRepeat 返回记录值
     * （默认 0，和原版初始化一致）；SetClick 按 0/1 校验后存值。 */
    unsigned char input_click; /* engine+0x438：0/1 */
    int input_repeat;          /* engine+0x448：默认 0 */
    uint64_t input_flash_calls;
    uint64_t input_setclick_calls;

    /* MotionPause(60) / TextPause(121)：两条都是"暂停字节"。静态分析：
     *   MotionPause(primId 0..0xFFF, on 0..1) → handler 0x43AB60 写 `prim+9`
     *   TextPause(twIdx 0..31, on 0..1)       → handler 0x43C9C0 写 `tw+0x5DA`
     * 参数必须 int 且 0..1，否则走"等价于 0"的分支（本站按 0 处理）。
     * TextPause 的值会转给 gfx：打字机推进（gfx_text_advance）会跳过暂停的窗口。 */
    unsigned char tw_pause[FVP_TEXT_WINDOWS];
    unsigned char prim_pause[FVP_PRIM_COUNT];
    uint64_t motion_pause_calls;
    uint64_t text_pause_calls;

    /* 字体表（TextFontCount 114 / TextFontGet 115 / TextFontName 116 /
     * TextFontSet 117）。静态分析结论：原版 engine+0x94 是一个 vector<font>，
     *   TextFontCount → (end-begin)/4（条数）
     *   TextFontSet(idx) → 要求 idx >= -5 且 idx <= count-1，然后切换当前字体
     *   TextFontGet      → 返回 engine+0x6a66c4（当前字体号）
     *   TextFontName(idx) → 要求 idx 在 0..count-1，返回该字体的名字字符串
     * 名字本身来自 exe 的注册表（我们没有那份表），所以由**外壳**把实际加载的
     * 字集名字注册进来（fvp_vm_font_register）；fvm 不注册 → 表是空的。
     * -5 这个下界是原版行为（大概是"内置字体"的负号区间），照抄。 */
    char *font_name[FVP_MAX_FONT_NAMES];
    int nfont_names;
    int cur_font;

    /* Load(40) / SaveWrite(96)：存档请求。静态分析（handler 0x43a870 / 0x43c1e0）：
     *   两条都要求参数是 int 且 0..0x3E7（999）的槽号，然后
     *     engine+0xfcc = 槽号
     *     Load(40)      → engine+0xfcb = 1（读档请求），再置线程 ctx 的 +0x68e7d0 = 1
     *     SaveWrite(96) → engine+0xfca = 1（存档请求）；若 engine+0xfc9 != 0，
     *                     还额外 call 0x438540(engine+0x14, 槽号) 立即落盘
     * 也就是说这两条命令**本身不读写文件**，只是把"请求 + 槽号"记进引擎字段，
     * 由界面/外壳那一侧去执行。本站照这个模型做：记录请求，由外壳用 take 取走。 */
    unsigned char load_request;   /* engine+0xfcb */
    unsigned char save_request;   /* engine+0xfca */
    int request_slot;             /* engine+0xfcc：最近一次请求的槽号，-1 = 没有 */
    uint64_t load_calls;
    uint64_t save_calls;

    /* Rand(92)：handler 0x437a20 —— 把 retval 标成 int，然后 `call 0x4483da`
     * （MSVC CRT 的 `rand()`），返回值直接当 retval。也就是"返回一个 0..RAND_MAX
     * 的整数"，MSVC 的 RAND_MAX = 0x7FFF。本站用固定种子的 xorshift32 实现，
     * 保证同一次运行可复现（基准对比依赖确定性），每次取值 & 0x7FFF 对齐范围。 */
    uint32_t rand_state;

    /* TextRepaint(124)：handler 0x437a50 —— `call 0x441790(engine)` 让文本重画。
     * 本站每帧整张画布重画，所以这条是**真·空操作**，只记次数。 */
    uint64_t text_repaint_calls;

    /* GaijiLoad(21)：外字（造字）加载。handler 0x43f4f0：
     *   GaijiLoad(str1, size 12..0x40, str2) —— 两个参数都必须是字符串（原版
     *   type 4/5），中间那个必须是 int 且 12..64，然后
     *   call 0x43e9c0(engine+0x6a49cc, str1, size, str2) 把外字登进表里。
     * 本站没有"外字表 + 字形插入"这条链路，只记录最近一次与调用次数。 */
    uint64_t gaiji_calls;
    int gaiji_size;      /* 最近一次的 size（12..64），0 = 还没调用过 */
    char *gaiji_name1;   /* 最近一次的 str1（arena 拷贝） */
    char *gaiji_name2;   /* 最近一次的 str2（arena 拷贝） */

    /* V3DMotion(142)：3D 补间。handler 0x43cfe0：
     *   arg4 必须是 int 在 1..0x493e0（= 时间 ms，和 MotionMove 同一区间），
     *   arg5 必须是 int 在 1..5（缓动模式），arg6 当 bool；arg1..arg3 是可选的
     *   坐标（缺省取 engine+0x6a65f0/f4/f8）。本站没有 3D 场景，只记录。 */
    uint64_t v3d_calls;
    int v3d_time_ms;     /* 最近一次的时长，0 = 还没调用过 */
    int v3d_mode;        /* 最近一次的模式 1..5 */

    /* WindowMode(147) / ExitMode(17)：只记录最后一次设置的值。
     *   WindowMode handler 0x43d0d0：参数必须是 int 且 -1..6；模式 0/1 会把
     *     engine->[0x8c]->[0x1fc] 置成 0/1 并返回该值，模式 2 返回当前值，
     *     -1 是"退出全屏/切回"这类特殊模式（还有别的分支没读完）。
     *   ExitMode handler 0x43a1a0：参数必须是 int 且 0..4；0 分支会清
     *     engine+0x82 并置当前线程 ctx 的 +0x68e7d4 = 1（"请求退出"一类）。
     * 两者真正改的都是窗口/线程层字段，本站没有对应结构，因此只记录。 */
    int window_mode_last;  /* -1 = 还没设置过；否则是最后一次模式 -1..6 */
    int window_state;      /* 模式 0/1 设置的状态值 */
    uint64_t window_mode_calls;
    int exit_mode_last;    /* -1 = 还没设置过；否则是最后一次 0..4 */
    uint64_t exit_mode_calls;

    /* TextBuff(110)：文本窗口的缓冲尺寸。静态分析结论：
     *   handler 0x43c830 入口校验 twIdx 必须是 int 且在 0..31；
     *   第 2/3 个参数各自"是 int 且 >= 0"才采用，否则用默认 **8**；
     *   然后 call 0x430ea0(tw, a, b)：两者都 > 0x400 时整条命令直接放弃，
     *   否则写 u16 `tw+0x5dc = a` / `tw+0x5de = b` 并重建缓冲（释放 tw+0x520 的旧块）。
     * 本站只记录（我们的文本是按行存的动态串，没有"固定缓冲"这层结构）。 */
    struct {
        unsigned short w;
        unsigned short h;
        unsigned char set;
    } text_buff[FVP_TEXT_WINDOWS];
    uint64_t text_buff_calls;

    /* GraphRGB(23)：每个图形槽的颜色调制。静态分析（handler 0x43a3d0）结论：
     * 槽号必须 int 0..0xFFF；三个分量各自"是 int 且在 0..200 内"才采用，否则取
     * 默认 100（= 不调制）；然后 call 0x428910(engine+0x101064+slot*0x51c, r,g,b)
     * 并 tail-call 0x437330(engine+0x45c, slot) 通知刷新。
     * 本站只记录（渲染端没有"颜色调制怎么合成"的证据，见 docs/render-model.md）。 */
    unsigned char graph_rgb[FVP_GRAPH_SLOTS][3];
    unsigned char graph_rgb_set[FVP_GRAPH_SLOTS];
    uint64_t graph_rgb_calls;

    /* SysProjFolder(109)：handler 0x43c7f0 只接受 type 4/5（字符串）参数，然后
     * tail-call 0x433c60(engine+0x6a7e78, str) 设置"工程目录"。本站把字符串存进
     * arena 记下来（档案路径的语义还没解出，不消费）。 */
    char *proj_folder;
    uint64_t proj_folder_calls;

    /* 存档暂存区（SaveCreate / SaveThumbSize 写入，SaveWrite 将来消费）：
     * str[0]=章节名, str[1]=未用, str[2]=当前对话行（docs/save-format.md §2.2）。 */
    FvpStr *save_str[3];
    int save_slot;   /* SaveCreate(3, n) 选的槽号，-1 = 未选 */
    int save_thumb_w;
    int save_thumb_h;
    /* 鼠标滚轮累计量（120 = 一格）。外壳/测试往里加，脚本用 InputGetWheel 取走。 */
    int wheel_delta;
    /* 虚拟时钟（毫秒）。timeline_on = 0 时不会推进，ThreadSleep/Wait 保持旧行为。 */
    uint64_t virtual_ms;
    int timeline_on;
    /* 每帧毫秒数（外壳模型，默认 0 = 关闭）。
     *
     * 原版的时间推进是**真实墙钟**：帧函数里
     *   0x43F633  t0 = timeGetTime()
     *   0x43EF8E  t1 = timeGetTime()
     *   0x43EF94  delta = t1 - t0
     * 然后把 delta 累加进转场（`0x43713E add %eax,0x101060`）与线程等待
     * （`0x445459 sub %edx,0x80C`）。一帧 = 消息泵空一轮调用一次 Frame()
     * （`0x4426C7 call 0x43F570`），没有任何 sleep 或固定帧率。
     *
     * 本引擎没有把渲染循环跑成真实墙钟（headless 是尽量快、桌面壳另有一套
     * 步进），所以这里给外壳一个**显式模型**：每一个"所有线程都让出"的轮次
     * 视为一帧，虚拟时钟前进 frame_ms 毫秒。frame_ms = 0（默认）⇒ 行为与
     * 以前完全一致（冻结基线不受影响）。
     * 这不是原版语义，是外壳模型，差距写在 docs/render-model.md。 */
    uint64_t frame_ms;
    uint64_t frame_every; /* 每多少步算一帧（0 = 关闭；外壳模型） */
    uint64_t clock_last_step; /* 上一次推进时钟时的 steps，防同一步重复推进 */
    uint64_t clock_frames; /* 诊断：推进过多少帧 */
    uint64_t clock_ms_total; /* 诊断：累计推进了多少毫秒 */
    /* 协程槽：ThreadStart(136)/ThreadExit(132) 的 threadNo 0..31 指的就是这 32
     * 个槽（docs/vm-commands.md §5：threadNo==0 先重置全部 32 个槽）。主线程不在
     * 槽里。threads_on == 0（默认）时这两个命令仍是空桩，已验收的基线不变。 */
    FvpThread *thread_slots[FVP_THREAD_SLOTS];
    int threads_on;
    uint64_t thread_starts; /* 诊断：ThreadStart 成功创建过多少次 */
    uint64_t thread_exits;  /* 诊断：ThreadExit 收掉过多少个线程 */
    uint64_t thread_resets; /* 诊断：ThreadStart(0)/(无槽可回收) 触发过多少次 */
    /* ThreadRaise(134)：handler 0x437B80 对 32 个槽逐个调 0x4447E0(ctx, ms)，
     * 后者是 `if ((flags & 4) && ctx->wait_ms == ms) flags &= ~4;`
     * —— 也就是"把睡眠时长正好等于 ms 的线程叫醒"。 */
    uint64_t thread_raise_calls; /* 调用次数 */
    int thread_raise_ms;         /* 最近一次的参数 */
    uint64_t thread_raise_woken; /* 累计叫醒的线程数 */
    /* 16 个定时器（TimerSet 139 / TimerGet 138 / TimerSuspend 140）。 */
    FvpTimer timer[FVP_TIMER_COUNT];
    int timer_suspended;  /* TimerSuspend(1) 置位、(0) 清除 */
    uint64_t timer_sets;  /* 诊断：TimerSet 调用次数 */
    /* 诊断：本次 syscall 是否被 gfx 桥处理过。主 switch 没有 case 的渲染命令
     * 走的是 fvp_sys_gfx()，若不再计一次「已处理」，未实现直方图会把
     * PrimSetNull 这类已经实现的命令报成缺口。 */
    int gfx_handled;
    /* SaveData(95) 的记录（见上面 FvpSaveData）。 */
    FvpSaveData save_data[FVP_SAVE_DATA_MAX];
    int save_data_n;          /* 已记录条数（最多 FVP_SAVE_DATA_MAX） */
    uint64_t save_data_seen;  /* 收到的总次数（用来报告溢出） */
    /* 台词历史记录（HistorySet 26 / HistoryGet 25）。100 条环形记录，语义与
     * 静态分析出处见 src/history.h；记录本身是存档槽尾快照的一部分（原版在
     * 0x43F264 处序列化 count/pos/base）。 */
    FvpHistory history;
    /* PrimHit(76) 诊断计数：只有挂了 gfx 的程序（外壳/render_vm）才会累加，
     * fvm.exe 里这两个值恒 0（它保持"未实现"路径）。 */
    uint64_t prim_hit_calls;
    uint64_t prim_hit_hits;
} FvpVM;

void fvp_vm_init(FvpVM *vm, FvpHcb *hcb, int quiet);
void fvp_vm_free(FvpVM *vm);
void fvp_vm_start(FvpVM *vm);
/* 从指定 pc 起跑（不经过 main_start）。用于验证"存档里的脚本位置候选"：
 * 没有对应的栈/全局变量时只能做冒烟测试，不代表真读档。 */
void fvp_vm_start_at(FvpVM *vm, unsigned int pc);
uint64_t fvp_vm_run(FvpVM *vm, uint64_t max_steps);

/* 打开卡死侦测：连续 n 步没有 syscall 就停下（n == 0 关闭，默认关闭）。
 * 命中后 fvp_vm_stalled() 返回 1，细节看 FvpVM 的 stall_* 字段。 */
void fvp_vm_set_stall_limit(FvpVM *vm, uint64_t n);

/* GraphRGB(23)：记录图形槽的颜色调制，返回 1 = 生效（槽号合法）。 */
int fvp_vm_graph_rgb(FvpVM *vm, const FvpValue *slot, const FvpValue *r,
                     const FvpValue *g, const FvpValue *b);
/* PartsMotion(66) / PartsMotionPause(67) / PartsMotionStop(68)：
 * partsId 0..0x3F（Stop 是 1..0x3F）；返回 1 = 生效。 */
/* ColorSet(7)：index 0..0xFF，四个分量各自 int 才写（BGRA），否则保持原值。 */
/* ColorSet(7) 的调色板取色（TextColor 的三个分量是索引，不是 RGB）。 */
int fvp_vm_color_get(const FvpVM *vm, int index, int *r, int *g, int *b,
                     int *a);

int fvp_vm_color_set(FvpVM *vm, int index, int r, int g, int b, int a,
                     int has_r, int has_g, int has_b, int has_a);

int fvp_vm_parts_motion(FvpVM *vm, const FvpValue *parts, const FvpValue *arg2,
                        const FvpValue *arg3);
int fvp_vm_parts_motion_pause(FvpVM *vm, const FvpValue *parts,
                              const FvpValue *on);
int fvp_vm_parts_motion_stop(FvpVM *vm, const FvpValue *parts);
/* PartsMotionTest(69)：handler 0x43B4B0，槽号 1..0x3F；返回"该槽的动作是否还在跑"。
 * 我们不跑部件动画，所以恒为 0（不会让脚本卡在等动画的循环里）。 */
int fvp_vm_parts_motion_test(FvpVM *vm, const FvpValue *parts);
/* PartsRGB(70)：partsId 0..0x3F + 三个 0..200 分量（缺省 100）。 */
int fvp_vm_parts_rgb(FvpVM *vm, const FvpValue *parts, const FvpValue *r,
                     const FvpValue *g, const FvpValue *b);
/* PrimGroupMove(74)：id 1..0xFFF + 一个 int 参数。 */
int fvp_vm_prim_group_move(FvpVM *vm, const FvpValue *id,
                           const FvpValue *arg2);

/* SnowStart(98) / SnowStop(99)：layer 0..1；返回 1 = 生效。 */
int fvp_vm_snow(FvpVM *vm, const FvpValue *layer, int on);
/* Snow(97)：18 个参数的大命令，arg1..arg14 必填、arg15..arg18 可选；
 * 校验规则见 `FvpVM` 里的注释。返回 1 = 整条命令生效。 */
int fvp_vm_snow_ex(FvpVM *vm, const FvpValue *args, int argc);
/* PrimSetSnow(84)：primId 1..0xFFF + on 0..1；返回 1 = 生效。 */
int fvp_vm_prim_snow(FvpVM *vm, const FvpValue *prim, const FvpValue *on);

/* CursorShow(12)：按"值非空"置显示位（我们的模型里恒为 1）。 */
int fvp_vm_cursor_show(FvpVM *vm, const FvpValue *v);
/* ExitDialog(16)：只计数（原版按 0x442860 的条件置线程标记）。 */
void fvp_vm_exit_dialog(FvpVM *vm);
/* MovieStop(63)：没有视频在放 → 空操作，只计数。 */
void fvp_vm_movie_stop(FvpVM *vm);

/* LipAnim(38)：id 1..0xFFF + mode 0..3 + 四段区间校验（arg7/arg8 可选）。
 * argc >= 6 才可能成立；返回 1 = 整条命令生效。 */
int fvp_vm_lip_anim(FvpVM *vm, const FvpValue *args, int argc);
/* LipSync(39)：id 1..0xFFF；on 为 NULL（第二参数缺失）时按 0 记。
 * 返回 1 = 生效。 */
int fvp_vm_lip_sync(FvpVM *vm, const FvpValue *id, const FvpValue *on);

/* HistorySet(26)：handler 0x43A5E0。
 *   args[0] == null            → 开新的一条（count+1 上限 100、pos 环进）
 *   args[0] 是 int kind 0/1    → 需要 args[1] 是字符串，整串替换 text0/text1
 *   args[0] 是 int kind 2      → 需要 args[1] 是 int 且 >= 0，写 value
 *   其它 kind / 类型不符       → 整条命令被忽略
 * 返回 1 = 命中上述任一分支（诊断用），0 = 被忽略。 */
int fvp_vm_history_set(FvpVM *vm, const FvpValue *args, int argc);

/* HistoryGet(25)：handler 0x43A490。
 *   args[0] == null                     → *out = count（int）
 *   args[0] 是 int kind 0..2 且 idx 合法 → *out = text/kinds/value
 * 返回 1 = 有返回值（*out 有效），0 = 原版不写返回值（越界/类型不符）。 */
int fvp_vm_history_get(FvpVM *vm, const FvpValue *args, int argc,
                       FvpValue *out);

/* InputFlash(27)：只计数（原版 call 0x442400(engine+0x120)）。 */
void fvp_vm_input_flash(FvpVM *vm);
/* InputGetRepeat(33)：返回 engine+0x448 的记录值（默认 0）。 */
int fvp_vm_input_repeat(const FvpVM *vm);
/* InputSetClick(37)：arg 必须是 int 0/1；返回 1 = 生效。 */
int fvp_vm_input_set_click(FvpVM *vm, const FvpValue *v);

/* MotionPause(60)：primId 0..0xFFF + on 0..1；返回 1 = 生效。 */
int fvp_vm_motion_pause(FvpVM *vm, const FvpValue *prim, const FvpValue *on);
/* TextPause(121)：twIdx 0..31 + on 0..1；返回 1 = 生效。 */
int fvp_vm_text_pause(FvpVM *vm, const FvpValue *idx, const FvpValue *on);

/* 字体表：注册一个名字（外壳调用），返回新表长；超过上限返回 -1。 */
int fvp_vm_font_register(FvpVM *vm, const char *name);
int fvp_vm_font_count(const FvpVM *vm);
int fvp_vm_font_set(FvpVM *vm, const FvpValue *idx);
int fvp_vm_font_get(const FvpVM *vm);
const char *fvp_vm_font_name(const FvpVM *vm, const FvpValue *idx);

/* Load(40) / SaveWrite(96)：记下请求（槽号 0..999），返回 1 = 参数合法。
 * fvp_vm_take_load_request / take_save_request 由外壳取走请求并清标志
 * （取走语义和 InputGetWheel 一致）；没有待处理请求时返回 -1。 */
int fvp_vm_request_load(FvpVM *vm, const FvpValue *slot);
int fvp_vm_request_save(FvpVM *vm, const FvpValue *slot);
int fvp_vm_take_load_request(FvpVM *vm);
int fvp_vm_take_save_request(FvpVM *vm);

/* Rand(92)：返回 0..0x7FFF 的伪随机数（固定种子，可复现）。 */
int fvp_vm_rand(FvpVM *vm);
/* GaijiLoad(21)：记录外字加载参数，返回 1 = 生效（两个字符串 + size 12..64）。 */
int fvp_vm_gaiji_load(FvpVM *vm, const FvpValue *s1, const FvpValue *size,
                      const FvpValue *s2);
/* V3DMotion(142)：记录 3D 补间参数，返回 1 = 生效（time 1..300000、mode 1..5）。 */
int fvp_vm_v3d_motion(FvpVM *vm, const FvpValue *time_ms, const FvpValue *mode);
/* WindowMode(147) / ExitMode(17)：记录最后一次模式值，返回 1 = 生效
 * （参数必须是 int，且分别落在 -1..6 / 0..4）。 */
/* WindowMode(147) —— handler 0x43d0d0：
 *   模式 0/1 -> 把窗口状态置 0/1，**并把这个值作为返回值**；
 *   模式 2   -> 返回当前值（当前值 == 2 时返回 -1）；
 *   其它 -1 / 3..6 -> 只记录，不写返回值。
 * 第 340 轮修正：以前这里只记字段、返回值被丢弃，脚本 0x5BDA5 的
 * `WindowMode(2)` 查询永远拿到 null，窗口模式协商循环因此空转。*/
int fvp_vm_window_mode(FvpVM *vm, const FvpValue *mode, FvpValue *out);
int fvp_vm_exit_mode(FvpVM *vm, const FvpValue *mode);
/* TextBuff(110)：记录文本窗口缓冲尺寸，返回 1 = 生效。
 * a / b 为 NULL 时用默认 8；任一分量 > 0x400 时整条命令放弃（返回 0）。 */
int fvp_vm_text_buff(FvpVM *vm, const FvpValue *idx, const FvpValue *a,
                     const FvpValue *b);
/* SysProjFolder(109)：记录工程目录字符串，返回 1 = 生效（参数是字符串）。 */
int fvp_vm_set_proj_folder(FvpVM *vm, const FvpValue *arg);
int fvp_vm_stalled(const FvpVM *vm);

/* 控制 / 光标这一组（静态分析证据见 docs/vm-commands.md §5 补充表）：
 *   ControlMask(8)   → control_mask = (arg.type == 0)
 *   ControlPulse(9)  → pulse = 1
 *   CursorChange(10) → cursor_shape = 0..3（别的值直接忽略）
 *   CursorMove(11)   → cursor_x / cursor_y，第三参数是"强制"标志（type==0 就忽略）
 * 这几条在原版里写的是 engine 的字节字段（+0x458 / +0xfd8 / +0x88）和鼠标坐标，
 * 消费方分别是动画时间轴、帧更新和 Win32 SetCursor/鼠标位置 —— 本站只把这几个
 * 状态记录下来对外可见（与 TextFont 等一样：有证据的部分落库，不猜下游行为）。 */
void fvp_vm_control_mask(FvpVM *vm, const FvpValue *arg);
void fvp_vm_control_pulse(FvpVM *vm);
/* 调试通道：把 pc 落在 [lo,hi) 的线程标记为结束（桌面壳 --start-story 用；
 * ⚠ 外壳模型：模拟脚本 New Game 链里的 ThreadExit(9)，不是原版引擎行为）。 */
int fvp_vm_kill_threads_in_range(FvpVM *vm, uint32_t lo, uint32_t hi);
/* 取用一次 ControlPulse（外壳桥接：pulse → 脚本可见的一次按下边沿），取到返回 1。 */
int fvp_vm_take_pulse_click(FvpVM *vm);
int fvp_vm_cursor_change(FvpVM *vm, const FvpValue *arg);
int fvp_vm_cursor_move(FvpVM *vm, const FvpValue *x, const FvpValue *y,
                       const FvpValue *force);

/* 鼠标滚轮：外壳/测试累加增量（120 = 一格），脚本通过 InputGetWheel(36) 取走。
 * fvp_vm_wheel_take() 返回累计值并把累加器清零（取走语义）。 */
void fvp_vm_wheel_add(FvpVM *vm, int delta);
int fvp_vm_wheel_take(FvpVM *vm);

/* 合成输入掩码（外壳输入模型的唯一出口，供 InputGetDown(31) / InputGetUp(35)
 * 共用，也便于单测直接验证）。
 *   release == 0  -> 「按下」边沿：frame_click_mask 优先，否则按 click_period
 *                    的周期给出 click_mask；
 *   release == 1  -> 「抬起」边沿：上一帧按下本帧没按下，或周期后一位。
 * menu_every > 0 时，第 0 / menu_every / 2×… 次点击改用 menu_mask。
 * 该函数只决定「外壳按了哪个位」，不改变脚本或引擎语义。 */
int fvp_vm_synth_click_mask(FvpVM *vm, int release);

/* ── 输入位归一化（原版 `0x441680` = Input::Update 的别名规则） ─────────────
 *
 * 原版输入对象（= 全局 app[0x481368] + 0x120，见 0x43778A / 0x442F9F / 0x443206）
 * 里有两张量：
 *   输入对象 +0x308 = 原始键位掩码（物理键 / 鼠标键直接置位）
 *   输入对象 +0x324 = 归一化掩码，InputGetState(34) 读的就是它（app+0x444）
 * 归一化是两条别名规则 + 一条门槛，逐条对应指令：
 *   0x44169E `test $0x90,%al` → 0x4416A2 `or $0x4`   ⇒ bit4(鼠标左)|bit7(回车) → bit2(确认)
 *   0x4416B1 `test $0x60,%al` → 0x4416B5 `or $0x8`   ⇒ bit5(鼠标右)|bit6(ESC)  → bit3(取消)
 *   0x4416BE `cmpb $0,0x338`   → 0x4416C7 `andl $0xFFFFFFFD` ⇒ 输入禁用时清 bit1(CTRL)
 *
 * 位号表（22 条 keyboard + 2 鼠标 + 2 派生）见 ref/exe-key-bits.json。
 * 该函数是纯函数：raw 进、归一化后的掩码出，没有状态、不改 vm。 */
#define FVP_IN_BIT_SHIFT     0u   /* VK_SHIFT      */
#define FVP_IN_BIT_CTRL      1u   /* VK_CONTROL    */
#define FVP_IN_BIT_CONFIRM   2u   /* 派生：bit4|bit7 */
#define FVP_IN_BIT_CANCEL    3u   /* 派生：bit5|bit6 */
#define FVP_IN_BIT_MOUSE_L   4u   /* 鼠标左键      */
#define FVP_IN_BIT_MOUSE_R   5u   /* 鼠标右键      */
#define FVP_IN_BIT_ESCAPE    6u   /* VK_ESCAPE     */
#define FVP_IN_BIT_RETURN    7u   /* VK_RETURN     */
#define FVP_IN_BIT_SPACE     8u   /* VK_SPACE      */
#define FVP_IN_BIT_UP        9u
#define FVP_IN_BIT_DOWN     10u
#define FVP_IN_BIT_LEFT     11u
#define FVP_IN_BIT_RIGHT    12u

unsigned fvp_input_normalize(unsigned raw, int enabled);

/* 按下 / 抬起边沿（原版 `0x4416DA..0x4416E4`）：
 *   0x30C = 上一帧 0x324，0x324 = 本帧归一化掩码
 *   down = (prev ^ cur) & cur      → 原版写入输入对象 +0x31C（= InputGetDown 的 app+0x43C）
 *   up   = (prev ^ cur) & ~cur     → 原版写入输入对象 +0x320（= InputGetUp 的 app+0x440）
 * 纯函数：prev/cur 都传归一化掩码（即本文件 fvp_input_normalize 的返回值）。 */
void fvp_input_edges(unsigned prev_norm, unsigned cur_norm, unsigned *down,
                     unsigned *up);

/* 布尔表示与 jmpcond 判假的**唯一实现**（vm.c），单独暴露便于单测覆盖
 * typed_bool 模式（tests/test_typedbool.c）：
 *   fvp_vm_make_bool(vm, b)  -> 比较/逻辑/位测试的结果值
 *   fvp_vm_cond_false(vm, v) -> 1 = jmpcond 该跳（原版"类型字节 == 0"） */
FvpValue fvp_vm_make_bool(FvpVM *vm, int b);
int fvp_vm_cond_false(FvpVM *vm, const FvpValue *v);

/* Attach (or detach, gfx == NULL) a rendering context.  Only the syscall
 * layer uses it; the VM's own semantics (steps, stacks, temp values, text
 * log) are unchanged whether or not a context is attached. */
void fvp_vm_attach_gfx(FvpVM *vm, struct Gfx *gfx);

/* Attach (or detach, snd == NULL) an audio context.  Only the syscall layer
 * uses it; without an attachment every audio command behaves exactly as it
 * did before (unimplemented / unknown-command counting), which is what keeps
 * bin/fvm.exe byte-identical to the reference.
 *
 * fvp_vm_snd_add_archive() / fvp_vm_snd_add_audio_dir() register the BIN
 * packages the bridge resolves resource names against; they are opened and
 * indexed lazily on the first play (a voice.bin index is ~22k names). */
void fvp_vm_attach_snd(FvpVM *vm, struct Snd *snd);

/* 音频三级音量（槽 × 主 × 类型）合成的有效增益，0..1；静音恒为 0。
 * 抽成纯函数便于单测（不依赖音频设备/解码器），syscall 侧按此实现。 */
float fvp_snd_gain_calc(int slot_vol, int master_vol, int type_vol,
                        int silent);

/* 运行中改主音量（0..100，越界夹紧），立即把新增益推到正在播放的通道。
 * 返回夹紧后的值；桥不存在时返回 -1。 */
int fvp_snd_bridge_set_master(FvpSndBridge *b, int vol);
/* 当前主音量（未配置时按 100 算）。 */
int fvp_snd_bridge_master(const FvpSndBridge *b);
/* 按混音组读写音量（type = AudioType/SoundType 的 0..9，越界夹紧 0..100）。
 * 与脚本命令 AudioVol/SoundVol 落在同一组 type_vol[] 上，所以外壳面板与脚本
 * 设的是同一个值。返回夹紧后的值；桥或类型越界时返回 -1。 */
int fvp_snd_bridge_set_type_vol(FvpSndBridge *b, int type, int vol);
int fvp_snd_bridge_type_vol(const FvpSndBridge *b, int type);
/* BGM 交叉淡入淡出时长（ms，0 = 硬切） */
void fvp_vm_snd_set_bgm_xfade(FvpVM *vm, int ms);
int fvp_vm_snd_add_archive(FvpVM *vm, const char *path);
int fvp_vm_snd_add_audio_dir(FvpVM *vm, const char *dir);

/* Resolve a script resource name to a freshly malloc'd copy of the BIN entry
 * ("bgm/001" -> entry "001" of bgm.bin).  Returns 0 on success, -1 when the
 * name is not found, -2 when the package layer is unavailable / unreadable.
 * *archive_out receives the archive's base name when non-NULL. */
int fvp_snd_bank_read(FvpSndBridge *b, const char *name, uint8_t **data,
                      size_t *size, const char **archive_out);

void fvp_vm_add_text(FvpVM *vm, const FvpValue *layer, FvpStr *text);
void fvp_vm_count_unknown(FvpVM *vm, uint16_t cid);

/* ---- 协程（ThreadStart / ThreadExit）---------------------------------
 * threads_on 关着时（默认）这两个命令是空桩，逐字节基线不变。开着时：
 *   fvp_vm_thread_start(vm, no, pc)  no 越界钳到 0..31；no==0 先把 32 个槽
 *       全部重置（正在跑的线程除外）；槽里原有的线程标记为死、交给调度器回收。
 *   fvp_vm_thread_exit(vm, self, which)  which==0 = 收掉除 self 外所有槽里的
 *       线程；which!=0 = 收掉 which 号槽的线程。返回收掉的个数。
 * 两者都返回 1 = 语义执行了，0 = threads_on 关着（调用方照旧当空桩）。 */
int fvp_vm_thread_start(FvpVM *vm, int no, uint32_t pc);
int fvp_vm_thread_exit(FvpVM *vm, FvpThread *self, int which);
/* ThreadRaise(134)：ms 必须是 int；把 32 个槽里"正在 sleep 且时长 == ms"的
 * 线程叫醒（清 blocked/timed）。返回叫醒的线程数，参数非法返回 -1。 */
int fvp_vm_thread_raise(FvpVM *vm, const FvpValue *ms);

/* ---- 定时器（TimerSet 139 / TimerGet 138 / TimerSuspend 140）----------
 * 实现在 src/timer.c，VM 只负责把 vm.virtual_ms 当 now_ms 传下去。 */
int fvp_vm_timer_set(FvpVM *vm, int id, int ms);
int fvp_vm_timer_get(FvpVM *vm, int id, int opt);
void fvp_vm_timer_suspend(FvpVM *vm, int on);

/* 外壳推进时钟：把虚拟时钟前移 ms 毫秒，并唤醒到期的定时线程。
 *
 * 这是给**桌面壳**用的 —— 原版每帧的时间就是真实墙钟：帧函数
 *   `0x43F633 t0 = timeGetTime()` → `0x43EF8E t1 = timeGetTime()` →
 *   `0x43EF94 delta = t1 - t0`，
 * 桌面壳因此可以照抄"本帧实测耗时"直接推进，不需要 headless 那种
 * `--frame-every` 的步数换算。调用者负责只传真实经过的毫秒（0 可以传，等于不推进）。
 * headless 用的是 frame_clock_tick（步数量化），两者写的是同一个 virtual_ms。 */
void fvp_vm_clock_add(FvpVM *vm, uint64_t ms);

/* Stack helpers (shared with syscall.c). */
void fvp_thread_push(FvpThread *t, FvpValue v);
FvpValue fvp_thread_pop(FvpThread *t);

void fvp_map_init(FvpMap *m);
void fvp_map_free(FvpMap *m);
FvpValue *fvp_map_get(FvpMap *m, const FvpKey *k);
void fvp_map_set(FvpMap *m, const FvpKey *k, FvpValue v);

#endif /* FVP_VM_H */