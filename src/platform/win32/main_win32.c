/* FVP Win32 desktop shell -- entry point and frame loop.
 *
 *   fvp.exe --game <游戏目录> [--script iroseka.hcb] [--enc cp932|gbk|auto]
 *           [--scale auto|1|2] [--filter bilinear|nearest] [--fullscreen]
 *           [--vm-steps N] [--text-pace auto|off|ms] [--run-seconds S]
 *           [--screenshot out.bmp] [--font FILE] [--no-feed-text]
 *           [--log FILE] [--console] [--verbose]
 *
 * The shell owns everything the engine core deliberately does not: the window,
 * the GDI presentation, the fixed-60-Hz frame loop, mouse/keyboard input,
 * waveOut audio output and the runtime glue (HCB load, encoding detection, VM
 * time slices, text pacing).
 *
 * The core files under fvp/src/ are NOT modified by the shell; this file only
 * uses their public interfaces (hcb.h / vm.h / snd.h) plus the renderer's
 * gfx_* surface (gfx.h).
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <mmsystem.h>
#include <shellapi.h>
#include <shlobj.h>

#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

#include "encoding.h"
#include "hcb.h"
#include "save.h"
#include "thumb.h"
#include "save_vm.h"
#include "snd.h"
#include "vm.h"

#include "gfx_iface.h"
#include "win32_audio.h"
#include "win32_log.h"
#include "win32_window.h"
#include "win32_scene.h"
#include "win32_gdi_text.h"
#include "../../titlemenu.h"
#include "../../openseq.h"
#include "../../savehist.h"
#include "../../savetail.h"
#include "../../savelist.h"
#include "../../gamemenu.h"
#include "../../titleanim.h"
#include "../../titleenter.h"
#include "../../titlebg.h"

#define FVP_WIN32_VERSION "0.1"
#define FVP_CANVAS_W 1920
#define FVP_CANVAS_H 1080
#define FVP_TARGET_FPS 60.0
#define FVP_FRAME_DT (1.0 / FVP_TARGET_FPS)
#define PATH_CAP 1024
#define FONT_MAX 8

/* ------------------------------------------------------------------ */
/* Options                                                             */
/* ------------------------------------------------------------------ */

enum {
    ENC_AUTO = 0,
    ENC_CP932 = 1,
    ENC_GBK = 2
};

enum {
    TEXT_PACE_AUTO = 0,
    TEXT_PACE_OFF = 1,
    TEXT_PACE_FIXED = 2
};

typedef struct Options {
    wchar_t game_dir[PATH_CAP];
    int game_dir_set;
    wchar_t script[PATH_CAP];
    int script_set;

    int enc_mode;
    int scale_mode; /* 0 auto, 1, 2 */
    int filter_mode; /* 0 = nearest, 1 = bilinear */
    int fullscreen;

    int no_audio;
    int motion; /* --motion: 启用补间（默认关） */
    int timeline; /* --timeline: 虚拟时钟由帧间推进（默认关） */
    int tone_hz;
    int threads;
    int tex_cache_mb; /* --tex-cache-mb: texture cache cap in MiB, 0 = unlimited */ /* --no-threads: 关协程槽（默认开） */
    int audio_buffers;
    int audio_frames;

    int burst_steps; /* VM steps per frame when not waiting for text/input */
    int stall_after; /* 0 = 关闭；见 src/vm.h 的 stall_* */
    int text_pace_mode;
    int text_pace_ms;

    double run_seconds;
    wchar_t screenshot[PATH_CAP];
    wchar_t thumb_shot[PATH_CAP];
    wchar_t save_template[PATH_CAP];
    wchar_t save_preview[PATH_CAP];
    double save_preview_every; /* >0：运行中每隔这么多秒写一次预览 */
    wchar_t save_encoding[16]; /* "" = 跟随脚本；否则 cp932 / gbk */
    wchar_t log_path[PATH_CAP];
    wchar_t fonts[FONT_MAX][PATH_CAP];
    int nfonts;
    int feed_text; /* temporary shell-side TextPrint -> gfx bridge */
    int console;
    int verbose;
    int unknown_all; /* --unknown-all: 退出总结打印全部未实现命令 */
    int typewriter; /* --typewriter: 逐字显示（默认关，关时像素基准不变） */
    int text_fixed_layout; /* --text-fixed-layout：旧路径（合成框 + 版面表）；
                            * 默认 0 = 图元驱动（原版做法，PrimSetText 86） */
    int title_menu; /* --title-menu: 先显示引擎侧标题菜单，选了 New Game 才跑脚本 */
    int title_save_list; /* --title-save-list: 直接打开 Continue 的存档列表 */
    /* 调试钩子：脚本自己调 SaveWrite/Load 之前先手动造一个请求，用来端到端
     * 验证"请求 -> 外壳执行"这条链路（-1 = 不发）。 */
    int no_input; /* --no-input：忽略真实鼠标/键盘事件（门禁截图要确定性） */
    /* --glyph-original：缺字回退改用**原版同协议**（cp932 + GGO_BITMAP 1bpp），
     * 默认走抗锯齿路径（汉化文本更清晰）。协议依据见
     * ref/exe-gdi-params.json 与 docs/original-verification.md §8。 */
    int glyph_original;
    wchar_t title_font[PATH_CAP]; /* --title-font：标题菜单专用字库 */
    int pick_seed;  /* --pick N：启动就把第 N 项当作已选中（门禁/截图用） */
    int title_fade_ms; /* 点 New Game 后的白场过渡时长（0 = 直接进，默认 800） */
    int menu_adjust; /* --menu-adjust N：OPTION 面板里连调 N 步音量（±10，门禁用） */
    int menu_adjust_type; /* --menu-adjust-type N：调混音组 N（默认 -1 = 主音量） */
    int menu_pick; /* --menu-pick N：菜单打开后自动激活第 N 项（截图/门禁用） */
    int menu_at; /* --menu-at N：第 N 毫秒自动打开游戏内菜单（截图/门禁用） */
    int system_menu; /* --system-menu：启动就显示系统菜单 8 项（截图/门禁用） */
    int quick_bar; /* --quick-bar：启动就显示右下角 11 个 fc_* 按钮（截图/门禁用） */
    int load_slot; /* --load-slot N：启动就进"部分恢复"视图（截图/门禁用） */
    int preview_slot; /* --preview-slot N：存档列表里预选第 N 号槽并显示预览 */
    int opening;    /* --opening：启动先跑开场序列（logo 淡入→白场→标题） */
    /* --title-anim：标题进场动画（logo alpha 0..255 / 缩放 10000..1000，
     * 参数来自脚本；--opening 时自动打开）。默认关 → 冻结基线不变。 */
    int title_anim;
    /* --title-bg-anim：标题背景的脚本动画（五彩：四层 1300..4000→800..900
     * per-mille / 25 s + 150/250/550/1250→0 旋转；星空：2000→1000 / 40 s）。
     * 默认关 → 冻结基线不变；--opening 会自动打开（脚本先排背景动画再跑开场）。 */
    int title_bg_anim;
    /* --title-bg-static：强制关掉标题背景动画。--opening 会默认打开它
     * （脚本在建标题场景时就排好了背景的 25 s 缩放+旋转），这个开关是给
     * 逐帧对比/诊断用的旁路。 */
    int title_bg_static;
    /* --title-bg-div N：仿射层合成的内部分辨率除数（1 全分辨率 / 2 默认 /
     * 4 / 8）。只影响 --title-bg-anim 的画面清晰度与帧率。 */
    int title_bg_div;
    double shot_at_ms; /* --shot-at N：跑到 N 毫秒时存一张截图（0 = 不存） */
    /* --shot-at-step N：跑到 **VM 第 N 步**时存截图并退出。
     * 与 --shot-at（墙钟毫秒）互补：步号是确定量，headless 的验收帧（如 2,280,000）
     * 可以直接在桌面壳里复现同一时刻。 */
    int shot_at_step;
    /* --shot-on-text N：等到**第 N 次正文出现**时截图并退出。
     * 桌面壳每帧 burst 4 万步、标题空转也涨步号（第 397 轮），所以定位剧情点
     * 必须挂在**状态**上：正文出现才是"进了剧情"。 */
    int shot_on_text;
    /* --input-script FILE：按 VM 步号下发输入（与 headless 同格式）
     * 每行 `step=N mask=0xM [key=0xK]`。桌面壳此前只有 --auto-click 的固定节拍，
     * 剧情一旦进菜单就会卡住（第 395 轮记录）。 */
    const wchar_t *input_script_path;
    /* --shot-every MS --shot-prefix P：一次运行里每隔 MS 毫秒抓一张
     * P-NNNN.bmp（做动画 demo/GIF 用；不是像素基线的一部分）。 */
    double shot_every_ms;
    int shot_div; /* --shot-div N：抓帧时 box 降采样 N 倍（1 = 原尺寸） */
    wchar_t shot_prefix[PATH_CAP];
    int title_no_bg; /* --title-no-bg：标题菜单不铺背景（几何测量用） */
    int title_hover_seed; /* --title-hover N：启动就把第 N 项设为 hover（截图/门禁用，-1 = 不动） */
    int title_no_hover; /* --title-no-hover：完全不按鼠标位置算 hover（截图门禁用） */
    /* --dump-text-prims：每 500 ms 把每个文本图元的 id/层号/位置/父链绝对位置
     * 写进日志（诊断正文位置用，不影响渲染）。 */
    int dump_text_prims;
    int dump_prims; /* --dump-prims：退出时导出图元表（诊断） */
    /* --dump-globals FILE：退出时把非零 int 全局写成 "index value"（与 headless 同格式）。
     * 用途：OPTION 界面的取值来自 accessor 0x6BEE4（arg1==28.. → ret2 g2799/g2805/…，步长 6），
     * 只有能 dump 全局，才能判断"界面空白"是值没初始化还是没画出来。 */
    const wchar_t *dump_globals_path;
    /* --dump-scene FILE [--dump-scene-at MS]：把窗口此刻渲染的这一帧的
     * 图槽/图元/文本窗口状态导出成 FVPS（bin/fvp.exe --scene 的输入）。
     * 为什么要在窗口侧导出：只有这边有真实素材 + motion，正文浮游旁白那一帧
     * （prim 551 淡入中）headless 到不了；导出后就能离线验它、并且和实时帧
     * 逐像素对账（目标 ②）。 */
    wchar_t dump_scene[PATH_CAP];
    double dump_scene_at_ms; /* 0 = 退出时导出 */
    /* --dump-scene-prim ID[:ALPHA]：按状态触发导出（该图元 type-5 且
     * alpha >= ALPHA 的第一帧），而不是按墙钟。墙钟在负载下会抖。 */
    int dump_scene_prim;
    /* --dump-scene-still：只在没有活动补间时导出（FVPS 不导出补间状态，
     * 补间进行中的帧回放必有细微差异；验收帧必须是静止帧）。 */
    int dump_scene_still;
    int dump_scene_prim_alpha;
    /* --dump-scene-xy X,Y：配合 --dump-scene-prim，要求图元自身 xy 正好是这个值
     * （用来等"脚本把这层窗口挪到浮游旁白位置"的那一帧）。 */
    int dump_scene_xy_set;
    int dump_scene_x;
    int dump_scene_y;
    /* --pctrace FILE：把每条执行过的字节码 pc 写成一行十六进制（诊断用，
     * 与 headless 的 --pctrace 同一个开关，用来比对两次运行在哪里分叉）。 */
    wchar_t pctrace_path[PATH_CAP];
    int faithful_ops; /* --faithful-ops：0x08/0x09/pushtemp/*Test 按 exe 字节执行 */
    /* --legacy-frames：把帧/栈模型切回 Python 参考实现的口径
     * （`ref/fvm_ref.py`：局部数组 + 实参数组 + call 清栈），用来和
     * `bin/fvm.exe` 的冻结口径对齐、做 A/B。默认 0 = 按 exe 字节。 */
    int legacy_frames;
    /* --exe-cmp：0x25/0x27 按 exe 极性（a>=b / a<=b），默认沿用参考实现口径。
     * 见 src/vm.h 的 exe_polarity；实证收益是标题菜单的 album 分支。 */
    int exe_polarity;
    /* --null-unset：未赋值 global 读成 null（exe 的 Variant 全局数组零初始化
     * = type 0）。见 src/vm.h 的 null_unset。 */
    int null_unset;
    int cmp_matrix;   /* --cmp-matrix：eq/neq 走 exe 的 7x7 类型对矩阵 */
    int bool_type;    /* --bool-type：jmpcond 只认 type0 为假（原版语义） */
    /* --typed-bool：比较压原版类型值（假 = type0、真 = type1）+ jmpcond 按类型判假，
     * 但**不改**比较器极性 —— 与 headless 的 `--typed-bool` 同一套语义。
     * 2026-12-03 之前桌面壳只有 --bool-type（那个还会改比较矩阵/极性），
     * 所以 headless 能跑出的标题/正文，桌面壳复现不了。 */
    int typed_bool;
    /* --sprite-anchor centre|exe|head|bottom|chain：站立立绘落点模型（-1 = 引擎默认 chain）。 */
    int sprite_anchor;
    /* --start-story：**调试通道（外壳模型）**。选完 New Game 后把 pc 落在
     * 标题函数区间 [0x59087, 0x5A50D) 的线程标记结束，等价脚本自己在
     * 0x59C86 → 0x59E48 → 0x58198 链里的 ThreadExit(9)。桌面壳的合成点击
     * 到不了那条链（第 400–405 轮证据），没有它无法截图验证立绘。
     * ⚠ 不是原版行为，只在截图/验证时使用。 */
    int start_story;
    /* --key-follow-click：InputGetState(34) 跟随合成点击（headless 早有此开关，桌面壳一直没有）。
     * 脚本的等待循环用 `syscall 34 / test` 判断"按下"；桌面壳 key_mask 是常量，状态永远同一值。
     * 外壳模型：只在命令行显式打开时生效。 */
    int key_follow_click;
    /* --wall-clock：每帧把**真实经过的毫秒**推进 VM 虚拟时钟（默认开）。
     * 原版就是这样：帧函数 `0x43F633 t0 = timeGetTime()`、
     * `0x43EF8E t1 = timeGetTime()`、`0x43EF94 delta = t1 - t0`。
     * 打开后脚本里的 `TimerGet` 才有非零值，`0x23890` 那种计时等待才能
     * 靠时间自己走完，而不是只能等输入。--no-wall-clock 关闭（诊断用）。 */
    int wall_clock;
    /* --auto-click MS：每 MS 毫秒注入一次合成点击（与 --no-input 一起用，
     * 让"推进对话"这件事可确定性复现）。 */
    int auto_click_ms;
    /* 合成点击的位掩码：默认 0（= 只用位 0）。脚本侧的路由需要**不同位**：
     * 标题"开始游戏"要 `InputGetDown` 位 2（0x59C5A），正文推进要位 1。
     * `--click-masks A,B,C` 让每次点击轮换掩码，模拟"玩家换键"。
     * 2026-12-03：此前桌面壳根本没有这两个选项，frame_click_mask 恒为 1，
     * 于是忠实语义下永远过不了标题门控（一直停在厂商 splash）。 */
    int click_mask;
    int click_masks[8];
    int click_mask_n;
    int click_mask_idx;
    /* --menu-at-ms MS / --menu-every N：先把剧情跑一段时间（积累回想历史），
     * 之后每 N 次合成点击里有一次带上**菜单键位 9（0x200）**。
     * 动机：脚本侧 BACKLOG 只显示**已读**台词，开局就点菜单只会得到空列表。 */
    int menu_at_ms;
    int menu_every;
    int click_index;
    /* --click-hold-steps N：合成点击的掩码在 VM 里保持 N 步（默认 800）。
     * 桌面壳原来只在"武装"的那一帧给 frame_click_mask，脚本的 12 个 InputGetState
     * 位轮询很难在同一帧里都看到位；headless 用 step 级 hold（800/2000）才跑通剧情。 */
    int click_hold_steps;
    /* --key-mask N：把 InputGetState(34) 的位掩码固定成 N（诊断用）。
     * 原版引擎把输入子系统采到的键位掩码交给脚本；脚本用它判断"右键/菜单键
     * 有没有按下"（系统菜单打开点在 0x5B596：`InputGetState` 与 `InputGetDown`
     * 各测一个位）。外壳还没把真实按键映射进去之前，用这个开关做实验。 */
    int key_mask;
/* --skip-to-story：点了 New Game 之后，**不显示**脚本自己的开场/标题，
 * 连续合成点击并把画面直接推进到第一条正文再上屏。为什么需要：补丁版
 * 脚本自己会再演一遍开场（公司 logo）和标题（文字菜单），而外壳已经演过
 * 一遍引擎侧标题，于是玩家看到"点 New Game 后又进了一次标题"。*/
int skip_to_story;
/* --click-xy X,Y：把合成点击/悬停固定在画布坐标（诊断用：验证脚本的
 * PrimHit 菜单到底有没有收到这一下）。0 = 不固定（用真实鼠标位置）。 */
int click_xy_set;
int click_x;
int click_y;
    int load_restart;
    /* --scene FILE：把 work/scene_to_bin.py 导出的一帧渲染状态直接在窗口里显示
     * （不跑 VM，人眼验收用）。--hide-text-layer N 可重复，指定不画哪一层文本。 */
    wchar_t scene_path[PATH_CAP];
    int hide_text_layer[8];
    int n_hide_text_layer; /* --load-restart：Load(slot) 时读槽文件 + 复位场景 + 重启脚本
                       * （保留 globals/flags；槽尾快照段还没逆清，暂不应用） */
    int debug_save_request;
    int debug_load_request;
} Options;

/* ------------------------------------------------------------------ */
/* Globals / small helpers                                             */
/* ------------------------------------------------------------------ */

static LARGE_INTEGER g_qpc_freq;
static double g_start_time;

static double now_sec(void)
{
    LARGE_INTEGER c;
    QueryPerformanceCounter(&c);
    return (double)c.QuadPart / (double)g_qpc_freq.QuadPart;
}

static int file_exists_w(const wchar_t *path)
{
    DWORD attr = GetFileAttributesW(path);
    return attr != INVALID_FILE_ATTRIBUTES &&
           (attr & FILE_ATTRIBUTE_DIRECTORY) == 0;
}

static int dir_exists_w(const wchar_t *path)
{
    DWORD attr = GetFileAttributesW(path);
    return attr != INVALID_FILE_ATTRIBUTES &&
           (attr & FILE_ATTRIBUTE_DIRECTORY) != 0;
}

static int is_absolute_w(const wchar_t *path)
{
    if (path == NULL || path[0] == L'\0') {
        return 0;
    }
    if (path[0] == L'\\' || path[0] == L'/') {
        return 1;
    }
    if (path[1] == L':' && (path[2] == L'\\' || path[2] == L'/')) {
        return 1;
    }
    return 0;
}

static int path_join_w(wchar_t *out, size_t cap, const wchar_t *dir,
                       const wchar_t *name)
{
    size_t d;
    size_t n;

    if (out == NULL || cap == 0 || dir == NULL || name == NULL) {
        return 0;
    }
    if (is_absolute_w(name)) {
        n = wcslen(name);
        if (n + 1 > cap) {
            return 0;
        }
        wmemcpy(out, name, n + 1);
        return 1;
    }
    d = wcslen(dir);
    n = wcslen(name);
    if (d + n + 2 > cap) {
        return 0;
    }
    wmemcpy(out, dir, d);
    out[d] = L'\\';
    wmemcpy(out + d + 1, name, n + 1);
    return 1;
}

static int path_dirname_w(const wchar_t *path, wchar_t *out, size_t cap)
{
    size_t n;
    size_t i;

    n = wcslen(path);
    i = n;
    while (i > 0 && path[i - 1] != L'\\' && path[i - 1] != L'/') {
        i -= 1;
    }
    if (i == 0) {
        if (cap < 2) {
            return 0;
        }
        out[0] = L'.';
        out[1] = L'\0';
        return 1;
    }
    while (i > 1 && (path[i - 1] == L'\\' || path[i - 1] == L'/')) {
        i -= 1;
    }
    if (i == 0) {
        i = 1;
    }
    if (i >= cap) {
        return 0;
    }
    wmemcpy(out, path, i);
    out[i] = L'\0';
    return 1;
}

/* Last path component (directory or file name). */
static int path_basename_w(const wchar_t *path, wchar_t *out, size_t cap)
{
    size_t n;
    size_t start;
    size_t len;

    if (path == NULL || out == NULL || cap == 0) {
        return 0;
    }
    n = wcslen(path);
    while (n > 0 && (path[n - 1] == L'\\' || path[n - 1] == L'/')) {
        n -= 1;
    }
    start = n;
    while (start > 0 && path[start - 1] != L'\\' && path[start - 1] != L'/') {
        start -= 1;
    }
    len = n - start;
    if (len == 0 || len >= cap) {
        return 0;
    }
    wmemcpy(out, path + start, len);
    out[len] = L'\0';
    return 1;
}

static int wide_to_utf8(const wchar_t *src, char *dst, size_t cap)
{
    int n;
    if (src == NULL || dst == NULL || cap == 0) {
        return 0;
    }
    n = WideCharToMultiByte(CP_UTF8, 0, src, -1, dst, (int)cap, NULL, NULL);
    return n > 0;
}

static int utf8_to_wide(const char *src, wchar_t *dst, size_t cap)
{
    int n;
    if (src == NULL || dst == NULL || cap == 0) {
        return 0;
    }
    n = MultiByteToWideChar(CP_UTF8, 0, src, -1, dst, (int)cap);
    return n > 0;
}

static int wide_to_ansi(const wchar_t *src, char *dst, size_t cap)
{
    int n;
    wchar_t shortp[PATH_CAP];
    DWORD sn;

    if (src == NULL || dst == NULL || cap == 0) {
        return 0;
    }
    n = WideCharToMultiByte(CP_ACP, 0, src, -1, dst, (int)cap, NULL, NULL);
    if (n > 0) {
        return 1;
    }
    sn = GetShortPathNameW(src, shortp, (DWORD)PATH_CAP);
    if (sn > 0 && sn < (DWORD)PATH_CAP) {
        n = WideCharToMultiByte(CP_ACP, 0, shortp, -1, dst, (int)cap, NULL,
                                NULL);
        return n > 0;
    }
    return 0;
}

/* Wide string -> UTF-8 for the log, safe for NULL. */
static const char *w2u(const wchar_t *src, char *buf, size_t cap)
{
    if (!wide_to_utf8(src, buf, cap)) {
        buf[0] = '\0';
    }
    return buf;
}

static int exe_dir_w(wchar_t *out, size_t cap)
{
    wchar_t path[PATH_CAP];
    DWORD n = GetModuleFileNameW(NULL, path, (DWORD)PATH_CAP);
    if (n == 0 || n >= (DWORD)PATH_CAP) {
        return 0;
    }
    return path_dirname_w(path, out, cap);
}

static void set_dpi_awareness(void)
{
    typedef BOOL(WINAPI * SetDpiCtxFn)(HANDLE);
    HMODULE user32 = GetModuleHandleW(L"user32.dll");
    FARPROC proc = NULL;
    SetDpiCtxFn fn = NULL;

    if (user32 != NULL) {
        proc = GetProcAddress(user32, "SetProcessDpiAwarenessContext");
    }
    if (proc != NULL) {
        memcpy(&fn, &proc, sizeof(fn));
        if (fn != NULL) {
            /* DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 == (HANDLE)-4 */
            fn((HANDLE)(INT_PTR)-4);
            return;
        }
    }
    SetProcessDPIAware();
}

/* ------------------------------------------------------------------ */
/* --startup-trace：在日志打开之前就能落盘的启动追踪                    */
/*                                                                     */
/* 为什么需要它：日志是在解析完参数之后才打开的，如果程序在"进程起来但还  */
/* 没打开日志"之间卡住（COM/DPI/驱动钩子/窗口创建等），日志里什么都看不  */
/* 到。这个开关把启动分成若干步，每步写一行 "耗时秒 步骤名" 并 fflush，   */
/* 卡在哪一步一眼就能看出来。路径按 ASCII 处理（只用于诊断）。           */
/* ------------------------------------------------------------------ */
static FILE *g_trace;
static double g_trace_t0;

static void trace_mark(const char *what)
{
    if (g_trace == NULL) {
        return;
    }
    fprintf(g_trace, "%9.3f  %s\n", now_sec() - g_trace_t0, what);
    fflush(g_trace);
}

static void trace_init(void)
{
    const wchar_t *cl = GetCommandLineW();
    const wchar_t *key = L"--startup-trace";
    const wchar_t *p;
    char path[PATH_CAP];
    int i = 0;

    if (cl == NULL) {
        return;
    }
    p = wcsstr(cl, key);
    if (p == NULL) {
        return;
    }
    p += wcslen(key);
    while (*p == L' ' || *p == L'\t') {
        p++;
    }
    if (*p == L'"') {
        p++;
    }
    while (*p != L'\0' && *p != L'"' && i < (int)sizeof(path) - 1) {
        path[i++] = (char)(unsigned char)*p++;
    }
    path[i] = '\0';
    if (i == 0) {
        return;
    }
    g_trace = fopen(path, "w");
    if (g_trace == NULL) {
        return;
    }
    g_trace_t0 = now_sec();
    trace_mark("entry (WinMain start)");
}

/* ------------------------------------------------------------------ */
/* Usage / errors                                                      */
/* ------------------------------------------------------------------ */

static const wchar_t *usage_text(void)
{
    return L"fvp.exe " L"" FVP_WIN32_VERSION
           L" -- FVP 引擎桌面运行器\n"
           L"\n"
           L"用法:\n"
           L"  fvp.exe --game <游戏目录> [选项]\n"
           L"  把 fvp.exe 放进游戏目录后直接双击也可以。\n"
           L"\n"
           L"选项:\n"
           L"  --game DIR          游戏数据目录（找 iroseka.hcb 或目录内第一个 .hcb）\n"
           L"  --script NAME       脚本文件名（默认 iroseka.hcb，相对游戏目录）\n"
           L"  --enc MODE          文本编码 cp932 | gbk | auto（默认 auto）\n"
           L"  --scale auto|1|2    窗口 auto（1280x720，超出桌面时缩小）| 1 | 2\n"
           L"  --filter MODE       缩放过滤 nearest（默认，60fps）| bilinear（更平滑更慢）\n"
           L"  --fullscreen        启动即全屏（游戏中 F11 切换）\n"
           L"  --vm-steps N        每帧 VM 指令预算（默认 40000）\n"
           L"  --text-pace MODE    文本停留 auto（默认）| off | 毫秒数\n"
           L"  --no-audio          不打开音频设备\n"
           L"  --audio-tone HZ     自检音（例如 440），用于验证 waveOut 通路\n"
           L"  --audio-buffers N   waveOut 缓冲区数（默认 3）\n"
           L"  --run-seconds S     运行 S 秒后自动退出（回归测试用）\n"
           L"  --stall-after N     连续 N 步没有 syscall 就判定脚本自旋并停下"
           L"（默认 2000000，0 = 关）\n"
           L"  --screenshot FILE   退出时把最后一帧写成 32 位 BMP\n"
            L"  --thumb-shot FILE   退出时写 200x113 的存档缩略图 BMP\n"
            L"  --save-template FILE  用这个真实存档槽当模板（配 --save-preview）\n"
            L"  --save-preview FILE   退出时写出「模板 + 当前时间 + 当前画面缩略图」的槽\n"
            L"  --save-preview-every N  运行中每 N 秒写一次预览（文件名加 .1/.2 序号）\n"
            L"  --save-encoding ENC  存档字符串编码 cp932|gbk（默认跟随脚本编码）\n"
            L"  --motion             启用动画补间（默认关闭：保持像素基准）\n"
            L"  --timeline           虚拟时钟随帧推进（ThreadSleep/Wait 按毫秒唤醒）\n"
        L"  --wall-clock         每帧把真实经过的毫秒推进虚拟时钟，并唤醒到期线程\n"
        L"                       （原版 frames 用 timeGetTime 之差；默认关）\n"
           L"  --font FILE         加载 GFXF 字体图集（可重复；默认自动找 exe 目录 gfx-font-*.bin）\n"
           L"  --no-feed-text      关闭壳的临时文本桥（等 syscall 层接好 gfx 后用）\n"
            L"  --no-threads        关闭协程槽 0..31（A/B 用；默认开启，本作脚本行为中立）\n"
            L"  --unknown-all       退出总结打印全部未实现命令（默认只打 top 12）\n"
            L"  --typewriter        逐字显示文本（按 TextSpeed，默认关；关时像素基准不变）\n"
           L"  --text-fixed-layout 旧路径：合成对话框 + 每层按版面表画文本"
    L"（冻结像素基线用；默认关闭）\n"
    L"  --text-prims        兼容旧参数：图元驱动已是默认行为\n"
           L"  --title-menu        先显示引擎侧标题菜单（New Game/Continue/Album/Option/Exit），\n"
           L"                      选 New Game 才开始跑脚本（默认关；几何按原版实测）\n"
            L"  --tex-cache-mb N    texture cache cap in MiB（默认 256；0 = 不限制，按 LRU 淘汰未被引用的图）\n"
           L"  --title-bg-anim     标题背景按脚本做缩放+旋转动画（五彩四层 25 s；星空 2000->1000 40 s；默认关，--opening 自动打开）\n"
           L"  --title-bg-static   强制关掉标题背景动画（诊断/逐帧对比用）\n"
           L"  --title-bg-div N    背景动画的内部分辨率除数（1 默认 = 全分辨率最清晰，2/4/8 更快）\n"
           L"  --auto-click MS     每 MS 毫秒注入一次合成点击（配 --no-input 可确定性推进对话）\n"
                  L"  --click-mask N      合成点击的位掩码（默认 0 = 只有位 0）\n"
                  L"  --click-masks A,B,C 每次点击轮换掩码（模拟玩家换键；标题要位 2）\n"
        L"  --sprite-anchor M   站立立绘落点：centre|exe|head|bottom|chain（默认 chain）\n"
           L"  --key-mask N        把 InputGetState(34) 的键位掩码固定成 N（诊断；0 = 不按键）\n"
           L"  --skip-to-story MS  前 MS 毫秒照常播；之后若还没有正文就注入点击加速脚本开场（默认 9000，仅调试用）\n"
           L"  --dump-text-prims   每 500 ms 把文本图元 id/层号/位置/父链绝对位置写进日志\n"
           L"  --menu-adjust-type N  配合 --menu-adjust\uff1a\u8c03\u6df7\u97f3\u7ec4 N\uff080..9\uff09\u800c\u4e0d\u662f\u4e3b\u97f3\u91cf\n"
           L"  --load-restart      Load(slot) 时读槽文件 + 复位场景 + 重启脚本（保留 globals/flags）\n"
           L"  --system-menu       启动就显示系统菜单 8 项（几何取自 ref/ingame-menu.json；截图/门禁用）\n"
           L"  --debug-load-request N  启动后向 VM 注入一次 Load(N) 请求（读档路径的门禁/诊断入口；\n"
           L"                     配 --load-restart 才真正读槽，否则只打印 -1 之外的请求日志）\n"
           L"  --scene FILE       显示一帧已导出的渲染状态（work/scene_to_bin.py 产物；人眼验收）\n"
           L"  --dump-scene FILE  把窗口此刻这一帧导出成 FVPS（--scene 的输入；配 --dump-scene-at）\n"
           L"  --dump-scene-at MS 在运行到 MS 毫秒那一帧导出场景（默认退出时）\n"
           L"  --dump-scene-prim ID[:A] 改成按状态触发：图元 ID 是 type-5、绑定层有文字、alpha>=A\n"
           L"                     （默认255）的第一帧导出场景，并在同一帧截图（墙钟会抖）\n"
           L"  --dump-scene-xy X,Y 配合 --dump-scene-prim：再要求该图元自身 xy 正好是 X,Y\n"
           L"  --hide-text-layer N  --scene 时不画第 N 层文本（可重复）\n"
           L"  --shot-every MS     运行中每 MS 毫秒抓一张（配 --shot-prefix；做动画 demo）\n"
           L"  --shot-prefix P     --shot-every 的文件名前缀（写 P-0000.bmp ..）\n"           L"  --shot-div N       抓帧时 box 降采样 N 倍（1..8，默认 1）\n"
           L"  --log FILE          日志文件（默认 <exe目录>\\fvp-win32.log）\n"
           L"  --startup-trace FILE 把启动各阶段写进 FILE（日志打开之前也能落盘，\n"
           L"                      卡启动时用它定位）\n"
           L"  --console           同时输出到启动它的控制台窗口\n"
           L"  --verbose           更详细的日志\n"
           L"  --help / --version\n"
           L"\n"
           L"按键: 鼠标左键/Enter/空格 = 确定，F11 = 全屏，ESC = 退出。\n"
           L"滚轮事件会记进日志（VM 的 InputGetWheel syscall 尚未实现）。\n";
}

static void show_error(const wchar_t *title, const wchar_t *text)
{
    char u8[2048];
    w2u(text, u8, sizeof(u8));
    fvp_logf("ERROR: %s", u8);
    MessageBoxW(NULL, text, title, MB_OK | MB_ICONERROR);
}

/* 弹窗用的**短**帮助：完整列表比屏幕还高，MessageBox 的"确定"按钮会被挤到
 * 屏幕外面（2026-11-30 用户实测：点了也关不掉，只能按 Enter/Esc）。所以弹窗只
 * 放用法 + 最常用的几个开关，完整列表走 stdout（--help --console）或
 * exe 目录下的 fvp-help.txt。 */
static const wchar_t *usage_short_text(void)
{
    return L"用法:\n"
           L"  fvp.exe --game <游戏目录> [选项]\n"
           L"  把 fvp.exe 放进游戏目录后双击也可以（自动找目录内第一个 .hcb）。\n"
           L"\n"
           L"最常用的几个:\n"
           L"  --title-menu        先显示标题菜单（New Game/Continue/Album/"
           L"Option/Exit）\n"
           L"  --fullscreen        启动即全屏（游戏中 F11 切换）\n"
           L"  --scale auto|1|2    窗口比例（auto = 1280x720，超出桌面时缩小）\n"
           L"  --no-audio          不打开音频设备\n"
           L"  --run-seconds S     跑 S 秒后自动退出（回归测试用）\n"
           L"  --screenshot FILE   退出时把最后一帧写成 32 位 BMP\n"
           L"\n"
           L"按键: 鼠标左键/Enter/空格 = 确定，F11 = 全屏，ESC = 退出。\n";
}

/* 把完整帮助写成 exe 目录下的 fvp-help.txt（UTF-8 BOM，记事本直接看中文）。
 * 返回 1 = 写成功。 */
static int write_help_file(const wchar_t *text)
{
    wchar_t path[MAX_PATH];
    wchar_t *slash;
    char *u8;
    int need;
    FILE *f;

    if (GetModuleFileNameW(NULL, path, MAX_PATH) == 0) {
        return 0;
    }
    slash = wcsrchr(path, L'\\');
    if (slash == NULL) {
        return 0;
    }
    wcscpy(slash + 1, L"fvp-help.txt");
    need = WideCharToMultiByte(CP_UTF8, 0, text, -1, NULL, 0, NULL, NULL);
    if (need <= 0) {
        return 0;
    }
    u8 = (char *)malloc((size_t)need);
    if (u8 == NULL) {
        return 0;
    }
    if (WideCharToMultiByte(CP_UTF8, 0, text, -1, u8, need, NULL, NULL) <= 0) {
        free(u8);
        return 0;
    }
    f = _wfopen(path, L"wb");
    if (f == NULL) {
        free(u8);
        return 0;
    }
    fwrite("\xef\xbb\xbf", 1, 3, f);
    fwrite(u8, 1, (size_t)(need - 1), f);
    fclose(f);
    free(u8);
    return 1;
}

/* --help --console：直接把完整帮助打到启动它的控制台。两条路都要走得通：
 *   - stdout 是控制台 → WriteConsoleW（避开控制台代码页把中文变乱码）；
 *   - stdout 被重定向到管道/文件（PowerShell 的 `| Out-String`、门禁就这样）→
 *     写 UTF-8 字节，不经过 CRT 的宽字符转换。
 * 注意**不能**调用 fvp_log_attach_console()：它会把 stdout 重定向到 CONOUT$，
 * 重定向场景下输出就丢在控制台里、管道收不到了。 */
static void print_help_console(const wchar_t *text)
{
    HANDLE h = GetStdHandle(STD_OUTPUT_HANDLE);
    DWORD written = 0;
    size_t len = wcslen(text);

    if (h != NULL && h != INVALID_HANDLE_VALUE) {
        DWORD type = GetFileType(h);

        if (type == FILE_TYPE_CHAR) {
            if (WriteConsoleW(h, text, (DWORD)len, &written, NULL)) {
                return;
            }
        } else if (type == FILE_TYPE_PIPE || type == FILE_TYPE_DISK) {
            int need = WideCharToMultiByte(CP_UTF8, 0, text, -1, NULL, 0, NULL,
                                           NULL);

            if (need > 1) {
                char *u8 = (char *)malloc((size_t)need);

                if (u8 != NULL) {
                    if (WideCharToMultiByte(CP_UTF8, 0, text, -1, u8, need,
                                            NULL, NULL) > 0) {
                        (void)WriteFile(h, u8, (DWORD)(need - 1), &written,
                                        NULL);
                    }
                    free(u8);
                }
            }
            return;
        }
    }
    if (AttachConsole(ATTACH_PARENT_PROCESS)) {
        HANDLE c = CreateFileW(L"CONOUT$", GENERIC_WRITE, FILE_SHARE_WRITE,
                               NULL, OPEN_EXISTING, 0, NULL);

        if (c != INVALID_HANDLE_VALUE) {
            (void)WriteConsoleW(c, text, (DWORD)len, &written, NULL);
            CloseHandle(c);
        }
    }
}

static void show_info(const wchar_t *title, const wchar_t *text)
{
    MessageBoxW(NULL, text, title, MB_OK | MB_ICONINFORMATION);
}

/* ------------------------------------------------------------------ */
/* Command line                                                        */
/* ------------------------------------------------------------------ */

static int parse_int_w(const wchar_t *s, int *out)
{
    wchar_t *end = NULL;
    long v;
    if (s == NULL || *s == L'\0') {
        return 0;
    }
    v = wcstol(s, &end, 10);
    if (end == NULL || *end != L'\0') {
        return 0;
    }
    *out = (int)v;
    return 1;
}

static int parse_double_w(const wchar_t *s, double *out)
{
    wchar_t *end = NULL;
    double v;
    if (s == NULL || *s == L'\0') {
        return 0;
    }
    v = wcstod(s, &end);
    if (end == NULL || *end != L'\0') {
        return 0;
    }
    *out = v;
    return 1;
}

static void defaults(Options *o)
{
    memset(o, 0, sizeof(*o));
    o->enc_mode = ENC_AUTO;
    o->scale_mode = 0;
    o->filter_mode = 0;
    o->audio_buffers = 3;
    o->audio_frames = 480; /* 10 ms at 48 kHz */
    o->burst_steps = 40000;
    o->stall_after = 2000000;
    o->text_pace_mode = TEXT_PACE_AUTO;
    o->run_seconds = 0.0;
    o->save_preview_every = 0.0;
    o->debug_save_request = -1;
    o->title_no_bg = 0;
    o->opening = 0;
    o->title_anim = -1; /* -1 = 未指定，见 main 里的 --opening 联动 */
    o->title_bg_anim = 0;
    o->title_bg_static = 0;
    o->title_bg_div = 1;
    o->auto_click_ms = 0;
    o->typed_bool = 0;
    o->sprite_anchor = -1;
    o->start_story = 0;
    o->key_follow_click = 0;
    /* 默认关：打开后每帧把**真实经过的毫秒**推进 VM 虚拟时钟（原版就是这么做的：
     * 帧函数 0x43F633 t0 = timeGetTime() / 0x43EF8E t1 / 0x43EF94 delta = t1 - t0）。
     * 之所以不默认开：桌面壳现有的门禁（标题/立绘/回想截图）都建立在"时间不走"
     * 的既有行为上，先做成显式开关，等那些门禁改成时间无关再谈默认值。 */
    o->wall_clock = 0;
    o->click_mask = 0;
    o->click_mask_n = 0;
    o->click_mask_idx = 0;
    o->menu_at_ms = 0;
    o->menu_every = 4;
    o->click_index = 0;
    o->click_hold_steps = 800;
    o->key_mask = 0;
    o->skip_to_story = 0;
    o->click_xy_set = 0;
    o->click_x = 0;
    o->click_y = 0;
    o->preview_slot = -1;
    o->scene_path[0] = L'\0';
    o->n_hide_text_layer = 0;
    o->load_slot = -1;
    o->menu_at = -1;
    o->menu_pick = -1;
    o->menu_adjust = 0;
    o->menu_adjust_type = -1;
    o->pick_seed = -1;
    o->title_fade_ms = 800;
    o->title_font[0] = L'\0';
    o->no_input = 0;
    o->glyph_original = 0;
    o->shot_at_ms = 0.0;
    o->shot_at_step = 0;
    o->shot_on_text = 0;
    o->input_script_path = NULL;
    o->shot_every_ms = 0.0;
    o->dump_scene[0] = L'\0';
    o->dump_scene_at_ms = 0.0;
    o->dump_scene_prim = 0;
    o->dump_scene_still = 0;
    o->dump_scene_prim_alpha = 255;
    o->dump_scene_xy_set = 0;
    o->dump_scene_x = 0;
    o->dump_scene_y = 0;
    /* 这两个标志以前没初始化：Options 是栈上的，未指定时 `if (opts.dump_prims)`
     * 读到的是垃圾值（可能凭空在退出时打一张空的图元表）。 */
    o->dump_prims = 0;
    o->dump_globals_path = NULL;
    o->dump_text_prims = 0;
    o->shot_div = 1;
    o->shot_prefix[0] = L'\0';
    o->title_hover_seed = -1;
    o->title_no_hover = 0;
    o->load_restart = 0;
    o->debug_load_request = -1;
    o->motion = 0;
    o->timeline = 0;
    o->threads = 1;
    o->tex_cache_mb = 256;
    o->typewriter = 0;
    o->text_fixed_layout = 0;
    o->feed_text = 1;
}

static void bad_option(const char *what, const wchar_t *value)
{
    char u8[512];
    fvp_logf("args: %s %s", what, w2u(value, u8, sizeof(u8)));
}

/* Returns 0 on success, 1 when help/version was shown, 2 on a bad option. */
static int parse_args(int argc, wchar_t **argv, Options *o)
{
    int i;

    for (i = 1; i < argc; ++i) {
        const wchar_t *a = argv[i];
        const wchar_t *v = NULL;

        if (wcscmp(a, L"--help") == 0 || wcscmp(a, L"-h") == 0) {
            int want_console = 0;
            int k;

            /* --console 在这里也要认：help 在处理参数之前就返回了，不预扫的话
             * `--help --console` 仍然只会弹那个过高的窗口。 */
            for (k = 1; k < argc; ++k) {
                if (wcscmp(argv[k], L"--console") == 0) {
                    want_console = 1;
                }
            }
            if (want_console) {
                print_help_console(usage_text());
                return 1;
            }
            {
                wchar_t title[64];
                wchar_t msg[2048];
                int wrote = write_help_file(usage_text());

                wcscpy(title, L"fvp.exe ");
                wcscat(title, L"" FVP_WIN32_VERSION);
                wcscpy(msg, usage_short_text());
                wcscat(msg, L"\n");
                if (wrote) {
                    wcscat(msg, L"完整选项列表已写入 exe 目录的 fvp-help.txt"
                                L"（记事本可直接打开）。\n");
                }
                wcscat(msg, L"也可以在 PowerShell 里运行：fvp.exe --help "
                            L"--console\n");
                show_info(title, msg);
            }
            return 1;
        }
        if (wcscmp(a, L"--version") == 0) {
            show_info(L"fvp.exe",
                      L"fvp win32 shell " L"" FVP_WIN32_VERSION);
            return 1;
        }

#define NEED_VALUE()                                                         \
    do {                                                                     \
        if (i + 1 >= argc) {                                                 \
            fvp_logf("args: option needs a value");                          \
            return 2;                                                        \
        }                                                                    \
        v = argv[++i];                                                       \
    } while (0)

        if (wcscmp(a, L"--game") == 0) {
            NEED_VALUE();
            wcsncpy(o->game_dir, v, PATH_CAP - 1);
            o->game_dir_set = 1;
        } else if (wcscmp(a, L"--script") == 0) {
            NEED_VALUE();
            wcsncpy(o->script, v, PATH_CAP - 1);
            o->script_set = 1;
        } else if (wcscmp(a, L"--enc") == 0) {
            NEED_VALUE();
            if (wcscmp(v, L"auto") == 0) {
                o->enc_mode = ENC_AUTO;
            } else if (wcscmp(v, L"cp932") == 0) {
                o->enc_mode = ENC_CP932;
            } else if (wcscmp(v, L"gbk") == 0) {
                o->enc_mode = ENC_GBK;
            } else {
                bad_option("--enc", v);
                return 2;
            }
        } else if (wcscmp(a, L"--scale") == 0) {
            NEED_VALUE();
            if (wcscmp(v, L"auto") == 0) {
                o->scale_mode = 0;
            } else if (wcscmp(v, L"1") == 0) {
                o->scale_mode = 1;
            } else if (wcscmp(v, L"2") == 0) {
                o->scale_mode = 2;
            } else {
                bad_option("--scale", v);
                return 2;
            }
        } else if (wcscmp(a, L"--filter") == 0) {
            NEED_VALUE();
            if (wcscmp(v, L"bilinear") == 0 || wcscmp(v, L"halftone") == 0) {
                o->filter_mode = 1;
            } else if (wcscmp(v, L"nearest") == 0 ||
                       wcscmp(v, L"auto") == 0) {
                o->filter_mode = 0;
            } else {
                bad_option("--filter", v);
                return 2;
            }
        } else if (wcscmp(a, L"--fullscreen") == 0) {
            o->fullscreen = 1;
        } else if (wcscmp(a, L"--no-audio") == 0) {
            o->no_audio = 1;
        } else if (wcscmp(a, L"--audio-tone") == 0) {
            NEED_VALUE();
            if (!parse_int_w(v, &o->tone_hz) || o->tone_hz < 0 ||
                o->tone_hz > 20000) {
                bad_option("--audio-tone", v);
                return 2;
            }
        } else if (wcscmp(a, L"--audio-buffers") == 0) {
            NEED_VALUE();
            if (!parse_int_w(v, &o->audio_buffers) || o->audio_buffers < 2 ||
                o->audio_buffers > 16) {
                bad_option("--audio-buffers", v);
                return 2;
            }
        } else if (wcscmp(a, L"--vm-steps") == 0) {
            NEED_VALUE();
            if (!parse_int_w(v, &o->burst_steps) || o->burst_steps < 1 ||
                o->burst_steps > 5000000) {
                bad_option("--vm-steps", v);
                return 2;
            }
        } else if (wcscmp(a, L"--text-pace") == 0) {
            NEED_VALUE();
            if (wcscmp(v, L"auto") == 0) {
                o->text_pace_mode = TEXT_PACE_AUTO;
            } else if (wcscmp(v, L"off") == 0) {
                o->text_pace_mode = TEXT_PACE_OFF;
            } else if (parse_int_w(v, &o->text_pace_ms) &&
                       o->text_pace_ms >= 0) {
                o->text_pace_mode = TEXT_PACE_FIXED;
            } else {
                bad_option("--text-pace", v);
                return 2;
            }
        } else if (wcscmp(a, L"--run-seconds") == 0) {
            NEED_VALUE();
            if (!parse_double_w(v, &o->run_seconds) || o->run_seconds < 0.0) {
                bad_option("--run-seconds", v);
                return 2;
            }
        } else if (wcscmp(a, L"--stall-after") == 0) {
            NEED_VALUE();
            if (!parse_int_w(v, &o->stall_after) || o->stall_after < 0) {
                bad_option("--stall-after", v);
                return 2;
            }
        } else if (wcscmp(a, L"--screenshot") == 0) {
            NEED_VALUE();
            wcsncpy(o->screenshot, v, PATH_CAP - 1);
        } else if (wcscmp(a, L"--thumb-shot") == 0) {
            NEED_VALUE();
            wcsncpy(o->thumb_shot, v, PATH_CAP - 1);
        } else if (wcscmp(a, L"--save-template") == 0) {
            NEED_VALUE();
            wcsncpy(o->save_template, v, PATH_CAP - 1);
        } else if (wcscmp(a, L"--save-preview") == 0) {
            NEED_VALUE();
            wcsncpy(o->save_preview, v, PATH_CAP - 1);
        } else if (wcscmp(a, L"--save-preview-every") == 0) {
            NEED_VALUE();
            o->save_preview_every = wcstod(v, NULL);
        } else if (wcscmp(a, L"--pick") == 0 && i + 1 < argc) {
            o->pick_seed = _wtoi(argv[++i]);
        } else if (wcscmp(a, L"--title-fade") == 0 && i + 1 < argc) {
            o->title_fade_ms = _wtoi(argv[++i]);
        } else if (wcscmp(a, L"--title-font") == 0 &&
                   i + 1 < argc) {
            wcsncpy(o->title_font, argv[++i], PATH_CAP - 1);
        } else if (wcscmp(a, L"--menu-adjust") == 0 && i + 1 < argc) {
            o->menu_adjust = _wtoi(argv[++i]);
        } else if (wcscmp(a, L"--menu-adjust-type") == 0 && i + 1 < argc) {
            o->menu_adjust_type = _wtoi(argv[++i]);
        } else if (wcscmp(a, L"--quick-bar") == 0) {
            o->quick_bar = 1;
        } else if (wcscmp(a, L"--system-menu") == 0) {
            o->system_menu = 1;
        } else if (wcscmp(a, L"--menu-pick") == 0 && i + 1 < argc) {
            o->menu_pick = _wtoi(argv[++i]);
        } else if (wcscmp(a, L"--menu-at") == 0 && i + 1 < argc) {
            o->menu_at = _wtoi(argv[++i]);
        } else if (wcscmp(a, L"--load-slot") == 0 && i + 1 < argc) {
            o->load_slot = _wtoi(argv[++i]);
        } else if (wcscmp(a, L"--no-input") == 0) {
            o->no_input = 1;
        } else if (wcscmp(a, L"--glyph-original") == 0) {
            o->glyph_original = 1;
        } else if (wcscmp(a, L"--glyph-face") == 0 && i + 1 < argc) {
            /* 原版族名是数据驱动的（exe 内置注册表 4 项，见 §8.3）；
             * 这里给门禁/对照实验换族名用。 */
            char face_utf8[128];

            ++i;
            if (wide_to_ansi(argv[i], face_utf8, sizeof face_utf8)) {
                win32_gdi_text_set_default_face(face_utf8);
            }
        } else if (wcscmp(a, L"--no-input") == 0) {
            o->no_input = 1;
        } else if (wcscmp(a, L"--preview-slot") == 0 &&
                   i + 1 < argc) {
            o->preview_slot = _wtoi(argv[++i]);
        } else if (wcscmp(a, L"--opening") == 0) {
            o->opening = 1;
        } else if (wcscmp(a, L"--title-anim") == 0) {
            o->title_anim = 1;
        } else if (wcscmp(a, L"--title-bg-anim") == 0) {
            o->title_bg_anim = 1;
        } else if (wcscmp(a, L"--title-bg-div") == 0 && i + 1 < argc) {
            int dv = _wtoi(argv[++i]);

            o->title_bg_div = dv < 1 ? 1 : (dv > 8 ? 8 : dv);
        } else if (wcscmp(a, L"--shot-on-text") == 0 && i + 1 < argc) {
            int n = _wtoi(argv[++i]);

            o->shot_on_text = n < 1 ? 1 : n;
        } else if (wcscmp(a, L"--shot-at-step") == 0 && i + 1 < argc) {
            o->shot_at_step = _wtoi(argv[++i]);
        } else if (wcscmp(a, L"--input-script") == 0 && i + 1 < argc) {
            o->input_script_path = argv[++i];
        } else if (wcscmp(a, L"--shot-at") == 0 && i + 1 < argc) {
            o->shot_at_ms = wcstod(argv[++i], NULL);
        } else if (wcscmp(a, L"--shot-every") == 0 && i + 1 < argc) {
            o->shot_every_ms = wcstod(argv[++i], NULL);
        } else if (wcscmp(a, L"--shot-div") == 0 && i + 1 < argc) {
            int dv = _wtoi(argv[++i]);

            o->shot_div = dv < 1 ? 1 : (dv > 8 ? 8 : dv);
        } else if (wcscmp(a, L"--shot-prefix") == 0 && i + 1 < argc) {
            wcsncpy(o->shot_prefix, argv[++i], PATH_CAP - 1);
        } else if (wcscmp(a, L"--title-no-bg") == 0) {
            o->title_no_bg = 1;
        } else if (wcscmp(a, L"--title-bg-static") == 0) {
            o->title_bg_static = 1;
        } else if (wcscmp(a, L"--click-xy") == 0 && i + 1 < argc) {
            int cx = 0;
            int cy = 0;

            if (swscanf(argv[++i], L"%d,%d", &cx, &cy) == 2) {
                o->click_xy_set = 1;
                o->click_x = cx;
                o->click_y = cy;
            } else {
                bad_option("--click-xy", argv[i]);
                return 2;
            }
        } else if (wcscmp(a, L"--skip-to-story") == 0) {
            /* 可带毫秒：先正常播放 N 毫秒（logo/淡入），再跳过脚本自己的菜单 */
            o->skip_to_story = 9000;
            if (i + 1 < argc && argv[i + 1][0] >= L'0' &&
                argv[i + 1][0] <= L'9') {
                o->skip_to_story = _wtoi(argv[++i]);
            }
        } else if (wcscmp(a, L"--auto-click") == 0 && i + 1 < argc) {
            int ms = _wtoi(argv[++i]);

            o->auto_click_ms = ms < 50 ? 50 : (ms > 60000 ? 60000 : ms);
        } else if (wcscmp(a, L"--click-hold-steps") == 0 && i + 1 < argc) {
            int n = _wtoi(argv[++i]);

            o->click_hold_steps = n < 1 ? 1 : n;
        } else if (wcscmp(a, L"--menu-at-ms") == 0 && i + 1 < argc) {
            o->menu_at_ms = _wtoi(argv[++i]);
        } else if (wcscmp(a, L"--menu-every") == 0 && i + 1 < argc) {
            int n = _wtoi(argv[++i]);

            o->menu_every = n < 1 ? 1 : n;
        } else if (wcscmp(a, L"--click-mask") == 0 && i + 1 < argc) {
            wchar_t *end = NULL;

            o->click_mask = (int)wcstoul(argv[++i], &end, 0);
        } else if (wcscmp(a, L"--click-masks") == 0 && i + 1 < argc) {
            const wchar_t *p = argv[++i];

            o->click_mask_n = 0;
            while (*p != 0 && o->click_mask_n < 8) {
                wchar_t *end = NULL;
                unsigned long v = wcstoul(p, &end, 0);

                if (end == p) {
                    break;
                }
                o->click_masks[o->click_mask_n++] = (int)v;
                p = end;
                if (*p == L',') {
                    ++p;
                }
            }
        } else if (wcscmp(a, L"--key-mask") == 0 && i + 1 < argc) {
            wchar_t *end = NULL;
            unsigned long v = wcstoul(argv[++i], &end, 0);

            o->key_mask = (int)v;
        } else if (wcscmp(a, L"--dump-prims") == 0) {
        o->dump_prims = 1;
    } else if (wcscmp(a, L"--dump-globals") == 0 && i + 1 < argc) {
        o->dump_globals_path = argv[++i];
    } else if (wcscmp(a, L"--pctrace") == 0 && i + 1 < argc) {
        wcsncpy(o->pctrace_path, argv[++i], PATH_CAP - 1);
        o->pctrace_path[PATH_CAP - 1] = 0;
    } else if (wcscmp(a, L"--faithful-ops") == 0) {
        o->faithful_ops = 1;
    } else if (wcscmp(a, L"--no-wall-clock") == 0) {
        o->wall_clock = 0;
    } else if (wcscmp(a, L"--wall-clock") == 0) {
        o->wall_clock = 1;
    } else if (wcscmp(a, L"--legacy-frames") == 0) {
        o->legacy_frames = 1;
    } else if (wcscmp(a, L"--exe-cmp") == 0) {
        o->exe_polarity = 1;
    } else if (wcscmp(a, L"--null-unset") == 0) {
        o->null_unset = 1;
    } else if (wcscmp(a, L"--cmp-matrix") == 0) {
        o->cmp_matrix = 1;
    } else if (wcscmp(a, L"--sprite-anchor") == 0 && i + 1 < argc) {
        const wchar_t *sa = argv[++i];

        if (wcscmp(sa, L"exe") == 0) {
            o->sprite_anchor = 1;
        } else if (wcscmp(sa, L"head") == 0) {
            o->sprite_anchor = 2;
        } else if (wcscmp(sa, L"bottom") == 0) {
            o->sprite_anchor = 3;
        } else if (wcscmp(sa, L"chain") == 0) {
            o->sprite_anchor = 4;
        } else {
            o->sprite_anchor = 0;
        }
    } else if (wcscmp(a, L"--typed-bool") == 0) {
        o->typed_bool = 1;
    } else if (wcscmp(a, L"--bool-type") == 0) {
        o->bool_type = 1;
    } else if (wcscmp(a, L"--dump-scene") == 0 && i + 1 < argc) {
            wcsncpy(o->dump_scene, argv[++i], PATH_CAP - 1);
            o->dump_scene[PATH_CAP - 1] = L'\0';
        } else if (wcscmp(a, L"--dump-scene-at") == 0 && i + 1 < argc) {
            o->dump_scene_at_ms = wcstod(argv[++i], NULL);
        } else if (wcscmp(a, L"--dump-scene-still") == 0) {
            o->dump_scene_still = 1;
        } else if (wcscmp(a, L"--dump-scene-prim") == 0 && i + 1 < argc) {
            /* 形式：ID 或 ID:ALPHA（ALPHA 缺省 255）。 */
            wchar_t *spec = argv[++i];
            wchar_t *colon = wcschr(spec, L':');

            if (colon != NULL) {
                *colon = L'\0';
                o->dump_scene_prim_alpha = _wtoi(colon + 1);
                if (o->dump_scene_prim_alpha <= 0) {
                    o->dump_scene_prim_alpha = 1;
                }
            }
            o->dump_scene_prim = _wtoi(spec);
        } else if (wcscmp(a, L"--dump-scene-xy") == 0 && i + 1 < argc) {
            int sx = 0;
            int sy = 0;

            if (swscanf(argv[++i], L"%d,%d", &sx, &sy) == 2) {
                o->dump_scene_xy_set = 1;
                o->dump_scene_x = sx;
                o->dump_scene_y = sy;
            }
        } else if (wcscmp(a, L"--dump-text-prims") == 0) {
            o->dump_text_prims = 1;
        } else if (wcscmp(a, L"--title-no-hover") == 0) {
            o->title_no_hover = 1;
        } else if (wcscmp(a, L"--title-hover") == 0 &&
                   i + 1 < argc) {
            o->title_hover_seed = _wtoi(argv[++i]);
        } else if (wcscmp(a, L"--debug-save-request") == 0 &&
                   i + 1 < argc) {
            o->debug_save_request = _wtoi(argv[++i]);
        } else if (wcscmp(a, L"--load-restart") == 0) {
            o->load_restart = 1;
        } else if (wcscmp(a, L"--scene") == 0 && i + 1 < argc) {
            wcsncpy(o->scene_path, argv[++i], PATH_CAP - 1);
        } else if (wcscmp(a, L"--hide-text-layer") == 0 && i + 1 < argc) {
            if (o->n_hide_text_layer < 8) {
                o->hide_text_layer[o->n_hide_text_layer++] = _wtoi(argv[++i]);
            }
        } else if (wcscmp(a, L"--debug-load-request") == 0 &&
                   i + 1 < argc) {
            o->debug_load_request = _wtoi(argv[++i]);
            if (o->save_preview_every < 0.0) {
                o->save_preview_every = 0.0;
            }
        } else if (wcscmp(a, L"--motion") == 0) {
            o->motion = 1;
        } else if (wcscmp(a, L"--timeline") == 0) {
            o->timeline = 1;
        } else if (wcscmp(a, L"--no-threads") == 0) {
            o->threads = 0;
        } else if (wcscmp(a, L"--unknown-all") == 0) {
            o->unknown_all = 1;
        } else if (wcscmp(a, L"--typewriter") == 0) {
            o->typewriter = 1;
        } else if (wcscmp(a, L"--text-fixed-layout") == 0) {
            o->text_fixed_layout = 1;
        } else if (wcscmp(a, L"--text-prims") == 0) {
            /* 兼容旧参数：图元驱动已经是默认行为，这里接受但不改变任何东西。 */
            o->text_fixed_layout = 0;
        } else if (wcscmp(a, L"--title-menu") == 0) {
            o->title_menu = 1;
        } else if (wcscmp(a, L"--title-save-list") == 0) {
            o->title_menu = 1;
            o->title_save_list = 1;
        } else if (wcscmp(a, L"--tex-cache-mb") == 0) {
            NEED_VALUE();
            if (!parse_int_w(v, &o->tex_cache_mb) || o->tex_cache_mb < 0 ||
                o->tex_cache_mb > 8192) {
                bad_option("--tex-cache-mb", v);
            }
        } else if (wcscmp(a, L"--save-encoding") == 0) {
            NEED_VALUE();
            wcsncpy(o->save_encoding, v, 15);
        } else if (wcscmp(a, L"--font") == 0) {
            NEED_VALUE();
            if (o->nfonts < FONT_MAX) {
                wcsncpy(o->fonts[o->nfonts], v, PATH_CAP - 1);
                o->nfonts += 1;
            } else {
                fvp_logf("args: more than %d --font options ignored", FONT_MAX);
            }
        } else if (wcscmp(a, L"--no-feed-text") == 0) {
            o->feed_text = 0;
        } else if (wcscmp(a, L"--log") == 0) {
            NEED_VALUE();
            wcsncpy(o->log_path, v, PATH_CAP - 1);
        } else if (wcscmp(a, L"--console") == 0) {
            o->console = 1;
        } else if (wcscmp(a, L"--verbose") == 0) {
            o->verbose = 1;
        } else if (a[0] == L'-' && a[1] != L'\0') {
            bad_option("unknown option", a);
            return 2;
        } else if (!o->game_dir_set) {
            wcsncpy(o->game_dir, a, PATH_CAP - 1);
            o->game_dir_set = 1;
        } else {
            bad_option("unexpected extra argument", a);
            return 2;
        }
#undef NEED_VALUE
    }
    return 0;
}

/* ------------------------------------------------------------------ */
/* Script discovery                                                    */
/* ------------------------------------------------------------------ */

static int find_first_hcb(const wchar_t *dir, wchar_t *out, size_t cap)
{
    wchar_t pattern[PATH_CAP];
    WIN32_FIND_DATAW fd;
    HANDLE h;

    if (!path_join_w(pattern, PATH_CAP, dir, L"*.hcb")) {
        return 0;
    }
    h = FindFirstFileW(pattern, &fd);
    if (h == INVALID_HANDLE_VALUE) {
        return 0;
    }
    do {
        if ((fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) == 0) {
            if (path_join_w(out, cap, dir, fd.cFileName)) {
                FindClose(h);
                return 1;
            }
        }
    } while (FindNextFileW(h, &fd));
    FindClose(h);
    return 0;
}

/* Look for a game directory next to the exe, in <exe>\game, ..\game or the
 * current directory (double-click friendly). */
static int find_game_dir_default(wchar_t *out, size_t cap)
{
    wchar_t exe_dir[PATH_CAP];
    const wchar_t *suffixes[4] = {L"", L"game", L"..\\game", L""};
    int i;

    if (!exe_dir_w(exe_dir, PATH_CAP)) {
        return 0;
    }
    for (i = 0; i < 4; ++i) {
        wchar_t cand[PATH_CAP];
        wchar_t probe[PATH_CAP];
        if (i == 3) {
            wcscpy(cand, L".");
        } else if (suffixes[i][0] == L'\0') {
            wcsncpy(cand, exe_dir, PATH_CAP - 1);
            cand[PATH_CAP - 1] = L'\0';
        } else if (!path_join_w(cand, PATH_CAP, exe_dir, suffixes[i])) {
            continue;
        }
        if (!dir_exists_w(cand)) {
            continue;
        }
        if (path_join_w(probe, PATH_CAP, cand, L"iroseka.hcb") &&
            file_exists_w(probe)) {
            wcsncpy(out, cand, cap - 1);
            out[cap - 1] = L'\0';
            return 1;
        }
    }
    return 0;
}

/* Folder picker fallback: double-clicking fvp.exe without --game asks the
 * user for the game directory instead of failing. */
static int pick_game_dir(wchar_t *out, size_t cap)
{
    BROWSEINFOW bi;
    LPITEMIDLIST pidl;
    int ok = 0;

    memset(&bi, 0, sizeof(bi));
    bi.hwndOwner = NULL;
    bi.lpszTitle = L"请选择游戏目录（包含 iroseka.hcb 的目录）";
    bi.ulFlags = BIF_RETURNONLYFSDIRS | BIF_USENEWUI;
    pidl = SHBrowseForFolderW(&bi);
    if (pidl != NULL) {
        if (SHGetPathFromIDListW(pidl, out)) {
            out[cap - 1] = L'\0';
            ok = 1;
        }
        CoTaskMemFree(pidl);
    }
    return ok;
}

static int resolve_paths(Options *o, wchar_t *script_path, wchar_t *game_dir)
{
    wchar_t exe_dir[PATH_CAP];
    char u8[PATH_CAP * 3];

    if (!exe_dir_w(exe_dir, PATH_CAP)) {
        wcscpy(exe_dir, L".");
    }

    if (!o->game_dir_set) {
        wchar_t cand[PATH_CAP];
        const wchar_t *suffixes[4] = {L"", L"game", L"..\\game", L""};
        int i;
        for (i = 0; i < 4; ++i) {
            if (i == 3) {
                wcscpy(cand, L".");
            } else if (suffixes[i][0] == L'\0') {
                wcsncpy(cand, exe_dir, PATH_CAP - 1);
                cand[PATH_CAP - 1] = L'\0';
            } else {
                if (!path_join_w(cand, PATH_CAP, exe_dir, suffixes[i])) {
                    continue;
                }
            }
            if (dir_exists_w(cand)) {
                wchar_t probe[PATH_CAP];
                if (path_join_w(probe, PATH_CAP, cand, L"iroseka.hcb") &&
                    file_exists_w(probe)) {
                    wcsncpy(o->game_dir, cand, PATH_CAP - 1);
                    o->game_dir_set = 1;
                    break;
                }
            }
        }
        if (!o->game_dir_set) {
            wcsncpy(o->game_dir, exe_dir, PATH_CAP - 1);
            o->game_dir_set = 1;
        }
    }
    if (!dir_exists_w(o->game_dir)) {
        fvp_logf("script: game directory does not exist: %s",
                 w2u(o->game_dir, u8, sizeof(u8)));
        return 0;
    }
    wcsncpy(game_dir, o->game_dir, PATH_CAP - 1);
    game_dir[PATH_CAP - 1] = L'\0';

    if (o->script_set) {
        if (!path_join_w(script_path, PATH_CAP, game_dir, o->script)) {
            return 0;
        }
    } else if (path_join_w(script_path, PATH_CAP, game_dir, L"iroseka.hcb") &&
               file_exists_w(script_path)) {
        /* default name found */
    } else if (find_first_hcb(game_dir, script_path, PATH_CAP)) {
        fvp_logf("script: iroseka.hcb not found, using %s",
                 w2u(script_path, u8, sizeof(u8)));
    } else {
        fvp_logf("script: no .hcb script in %s",
                 w2u(game_dir, u8, sizeof(u8)));
        return 0;
    }

    if (!file_exists_w(script_path)) {
        fvp_logf("script: file does not exist: %s",
                 w2u(script_path, u8, sizeof(u8)));
        return 0;
    }
    return 1;
}

/* ------------------------------------------------------------------ */
/* Encoding detection                                                  */
/* ------------------------------------------------------------------ */

static void count_script_chars(const FvpHcb *hcb, long *kana, long *han,
                               long *fffd)
{
    uint32_t i;
    *kana = 0;
    *han = 0;
    *fffd = 0;
    for (i = 0; i < hcb->ninstr; ++i) {
        const FvpStr *s = hcb->instrs[i].str;
        uint32_t p;
        if (s == NULL) {
            continue;
        }
        for (p = 0; p + 2u < s->len;) {
            const unsigned char b0 = (unsigned char)s->data[p];
            const unsigned char b1 = (unsigned char)s->data[p + 1u];
            const unsigned char b2 = (unsigned char)s->data[p + 2u];
            if (b0 == 0xEFu && b1 == 0xBFu && b2 == 0xBDu) {
                *fffd += 1;
                p += 3u;
            } else if (b0 == 0xE3u && (b1 == 0x81u || b1 == 0x82u) &&
                       b2 >= 0x80u && b2 <= 0xBFu) {
                *kana += 1;
                p += 3u;
            } else if (b0 >= 0xE3u && b0 <= 0xE9u) {
                *han += 1;
                p += 3u;
            } else {
                p += 1u;
            }
        }
    }
}

static int load_script(FvpHcb *hcb, const char *path_a, int enc_mode,
                       char *err, size_t errlen, int verbose)
{
    FvpEncoding use = FVP_ENC_CP932;
    long kana = 0;
    long han = 0;
    long fffd = 0;

    if (enc_mode == ENC_GBK) {
        use = FVP_ENC_GBK;
    }

    if (!fvp_hcb_load(hcb, path_a, use, err, errlen)) {
        return 0;
    }
    if (enc_mode == ENC_CP932) {
        fvp_logf("script: encoding cp932 (forced)");
        return 1;
    }
    if (enc_mode == ENC_GBK) {
        fvp_logf("script: encoding gbk (forced)");
        return 1;
    }

    count_script_chars(hcb, &kana, &han, &fffd);
    if (kana >= 8) {
        fvp_logf("script: encoding cp932 (auto: kana=%ld han=%ld fffd=%ld)",
                 kana, han, fffd);
        return 1;
    }
    if (fffd == 0 && kana == 0) {
        /* No kana and no replacement characters: ASCII or kanji-only text
         * decodes identically under both tables, keep cp932. */
        fvp_logf("script: encoding cp932 (auto: kana=0 han=%ld fffd=0)", han);
        return 1;
    }
    if (verbose) {
        fvp_logf("script: cp932 probe kana=%ld han=%ld fffd=%ld -> trying gbk",
                 kana, han, fffd);
    }
    fvp_hcb_free(hcb);
    if (!fvp_hcb_load(hcb, path_a, FVP_ENC_GBK, err, errlen)) {
        return 0;
    }
    count_script_chars(hcb, &kana, &han, &fffd);
    fvp_logf("script: encoding gbk (auto: gbk probe kana=%ld han=%ld "
             "fffd=%ld)",
             kana, han, fffd);
    return 1;
}

/* ------------------------------------------------------------------ */
/* Text helpers                                                        */
/* ------------------------------------------------------------------ */

static void layer_string(char *buf, size_t cap, const FvpValue *v)
{
    if (cap == 0) {
        return;
    }
    if (v->type == (uint8_t)FVP_INT) {
        snprintf(buf, cap, "%lld", (long long)v->i);
        buf[cap - 1] = '\0';
        return;
    }
    if (v->type == (uint8_t)FVP_FLOAT) {
        snprintf(buf, cap, "%.3f", v->f);
        buf[cap - 1] = '\0';
        return;
    }
    if (v->str != NULL) {
        size_t n = v->str->len;
        if (n >= cap) {
            n = cap - 1;
        }
        memcpy(buf, v->str->data, n);
        buf[n] = '\0';
        return;
    }
    buf[0] = '\0';
}

static int utf8_chars(const FvpStr *s)
{
    uint32_t i;
    int n = 0;
    if (s == NULL) {
        return 0;
    }
    for (i = 0; i < s->len; ++i) {
        unsigned char c = (unsigned char)s->data[i];
        if ((c & 0xC0u) != 0x80u) {
            n += 1;
        }
    }
    return n;
}

static double text_hold_seconds(const Options *o, const FvpTextLine *line)
{
    int chars;
    long layer = -1;
    double ms;

    if (o->text_pace_mode == TEXT_PACE_OFF) {
        return 0.0;
    }
    if (o->text_pace_mode == TEXT_PACE_FIXED) {
        return (double)o->text_pace_ms / 1000.0;
    }
    if (line->layer.type == (uint8_t)FVP_INT) {
        layer = (long)line->layer.i;
    }
    if (layer == 8) {
        return 0.35; /* speaker name: the dialogue follows immediately */
    }
    if (layer == 9) {
        return 1.8; /* chapter / location title */
    }
    chars = utf8_chars(line->text);
    ms = 700.0 + 26.0 * (double)chars;
    if (ms < 900.0) {
        ms = 900.0;
    }
    if (ms > 4500.0) {
        ms = 4500.0;
    }
    return ms / 1000.0;
}

static void log_text_line(const FvpTextLine *line, uint64_t steps)
{
    char layer[32];
    char *printable;
    size_t n;
    size_t i;
    size_t out;

    layer_string(layer, sizeof(layer), &line->layer);
    n = line->text != NULL ? line->text->len : 0u;
    printable = (char *)malloc(n + 1u);
    if (printable == NULL) {
        return;
    }
    out = 0;
    for (i = 0; i < n && out < 400u; ++i) {
        unsigned char c = (unsigned char)line->text->data[i];
        if (c == '\n') {
            printable[out++] = '\\';
            printable[out++] = 'n';
        } else if (c == '\r') {
            printable[out++] = '\\';
            printable[out++] = 'r';
        } else if (c < 0x20u) {
            printable[out++] = ' ';
        } else {
            printable[out++] = (char)c;
        }
    }
    printable[out] = '\0';
    fvp_logf("text: [%s] %s (steps=%llu)", layer, printable,
             (unsigned long long)steps);
    free(printable);
}

/* ------------------------------------------------------------------ */
/* BMP screenshot                                                      */
/* ------------------------------------------------------------------ */

static int write_bmp32(const wchar_t *path, const uint32_t *rgba, int w,
                       int h)
{
    BITMAPFILEHEADER fh;
    BITMAPINFOHEADER ih;
    FILE *f;
    unsigned char *row;
    DWORD row_bytes;
    DWORD image_bytes;
    int y;
    int x;
    int ok = 1;
    char u8[PATH_CAP * 3];

    if (path == NULL || rgba == NULL || w <= 0 || h <= 0) {
        return 0;
    }
    f = _wfopen(path, L"wb");
    if (f == NULL) {
        fvp_logf("screenshot: cannot open %s",
                 w2u(path, u8, sizeof(u8)));
        return 0;
    }
    row_bytes = (DWORD)w * 4u;
    image_bytes = row_bytes * (DWORD)h;

    memset(&fh, 0, sizeof(fh));
    fh.bfType = 0x4D42; /* "BM" */
    fh.bfOffBits = (DWORD)(sizeof(fh) + sizeof(ih));
    fh.bfSize = fh.bfOffBits + image_bytes;

    memset(&ih, 0, sizeof(ih));
    ih.biSize = sizeof(ih);
    ih.biWidth = w;
    ih.biHeight = h; /* bottom-up */
    ih.biPlanes = 1;
    ih.biBitCount = 32;
    ih.biCompression = BI_RGB;
    ih.biSizeImage = image_bytes;

    if (fwrite(&fh, sizeof(fh), 1, f) != 1 ||
        fwrite(&ih, sizeof(ih), 1, f) != 1) {
        fclose(f);
        return 0;
    }
    row = (unsigned char *)malloc(row_bytes);
    if (row == NULL) {
        fclose(f);
        return 0;
    }
    for (y = h - 1; y >= 0; --y) {
        const uint32_t *src = rgba + (size_t)y * (size_t)w;
        for (x = 0; x < w; ++x) {
            uint32_t d = src[x];
            row[x * 4 + 0] = (unsigned char)((d >> 16) & 0xFFu); /* B */
            row[x * 4 + 1] = (unsigned char)((d >> 8) & 0xFFu);  /* G */
            row[x * 4 + 2] = (unsigned char)(d & 0xFFu);         /* R */
            row[x * 4 + 3] = 0xFFu;                              /* X */
        }
        if (fwrite(row, row_bytes, 1, f) != 1) {
            ok = 0;
            break;
        }
    }
    free(row);
    if (fclose(f) != 0) {
        ok = 0;
    }
    fvp_logf("screenshot: %s %dx%d (%lu bytes) %s",
             w2u(path, u8, sizeof(u8)), w, h, (unsigned long)image_bytes,
             ok ? "ok" : "FAILED");
    return ok;
}

/* 抓帧降采样：div×div 的 box 平均后写 BMP（--shot-div）。 */
static int write_bmp32_scaled(const wchar_t *path, const uint32_t *rgba, int w,
                              int h, int div)
{
    int dw, dh, x, y, dx, dy;
    uint32_t *tmp;
    int ok;

    if (div <= 1) {
        return write_bmp32(path, rgba, w, h);
    }
    dw = w / div;
    dh = h / div;
    if (dw <= 0 || dh <= 0) {
        return 0;
    }
    tmp = (uint32_t *)malloc((size_t)dw * (size_t)dh * sizeof(uint32_t));
    if (tmp == NULL) {
        return 0;
    }
    for (y = 0; y < dh; ++y) {
        for (x = 0; x < dw; ++x) {
            unsigned sr = 0, sg = 0, sb = 0;

            for (dy = 0; dy < div; ++dy) {
                const uint32_t *row = rgba + (size_t)(y * div + dy) * (size_t)w;
                for (dx = 0; dx < div; ++dx) {
                    uint32_t d = row[x * div + dx];

                    sr += (d >> 16) & 0xFFu;
                    sg += (d >> 8) & 0xFFu;
                    sb += d & 0xFFu;
                }
            }
            sr /= (unsigned)(div * div);
            sg /= (unsigned)(div * div);
            sb /= (unsigned)(div * div);
            tmp[(size_t)y * (size_t)dw + (size_t)x] =
                0xFF000000u | (sr << 16) | (sg << 8) | sb;
        }
    }
    ok = write_bmp32(path, tmp, dw, dh);
    free(tmp);
    return ok;
}

/* ------------------------------------------------------------------ */
/* Window sizing / title                                               */
/* ------------------------------------------------------------------ */

/* ------------------------------------------------------------------ */
/* 存档预览：用真实槽当模板，只换「时间戳 + 缩略图」写出一份新槽        */
/* ------------------------------------------------------------------ */

/* 把整个文件读进内存（读档助手用；不依赖日志/其它初始化）。 */
static unsigned char *shell_read_file(const wchar_t *path, size_t *len_out)
{
    FILE *f;
    long n;
    unsigned char *buf;

    if (len_out != NULL) {
        *len_out = 0;
    }
    f = _wfopen(path, L"rb");
    if (f == NULL) {
        return NULL;
    }
    if (fseek(f, 0, SEEK_END) != 0) {
        fclose(f);
        return NULL;
    }
    n = ftell(f);
    if (n <= 0) {
        fclose(f);
        return NULL;
    }
    rewind(f);
    buf = (unsigned char *)malloc((size_t)n);
    if (buf == NULL) {
        fclose(f);
        return NULL;
    }
    if (fread(buf, 1, (size_t)n, f) != (size_t)n) {
        free(buf);
        fclose(f);
        return NULL;
    }
    fclose(f);
    if (len_out != NULL) {
        *len_out = (size_t)n;
    }
    return buf;
}

/* --load-restart：读槽文件 → 复位场景（prims/motion/text）→ 重建 VM 并从入口重启，
 * 保留调用前已灌入的全局变量与 flag。对应 exe 的读档复位序列：
 *   0x438D20（场景/图元树复位） + 0x441350（脚本引擎复位）+ 线程 +0xFD9 重启。
 * 槽尾"引擎快照"目前回灌两段：
 *   - 第 6 段 **每槽全局变量**（count × 8B Variant，格式见
 *     ref/exe-save-serialize.json 的 variant_cell 不变量），count 由槽尾里
 *     动态字符串表的位置反推（0x163A0 + count*8 = 表头偏移）；
 *   - 第 20 段 **台词历史环**（格式与读档路径 0x43F25A 已冻结，
 *     见 ref/exe-history.json / src/savehist.c）。
 * 其余段的字段语义还没逆清，仍不应用。 */
/* 系统菜单（ref/ingame-menu.json 的 system.items，8 项）。
 *
 * 几何依据：那 8 项的 rect 与 graph.bin 里 sys_*_1 的 HZC1 头逐项相同
 * （sys_save_1 head (1596,229) = rect (1596,229) 等，已实测）。而 blit 的顶点
 * 是「图头 + 源坐标」、dest = 顶点×scale + prim（二百四十一续），所以
 * prim=(0,0) + scale=1000 时图会自动落在 head 位置 —— 不需要再设 xy。
 *
 * 资产加载到槽 0x0F00+i（外字用 0x0F80 起、标题用 4000+ 图元，都不冲突），
 * 图元用 5000+i，默认 draw=0，由 --system-menu 打开。 */
static int system_menu_visible = 0;

static const char *const SYSTEM_MENU_ASSETS[8] = {
    "sys_save_1", "sys_load_1", "sys_hidewin_1", "sys_undo_1",
    "sys_config_1", "sys_title_1", "sys_exit_1", "sys_return_1"
};

static const char *const SYSTEM_MENU_ACTIONS[8] = {
    "save", "load", "hidewin", "undo", "config", "title", "exit", "return"
};

/* 8 项的 rect（与 ref/ingame-menu.json 的 system.items[].rect 相同，
 * 也就是 graph.bin 里 sys_*_1 的 HZC1 头）。 */
static const int SYSTEM_MENU_RECT[8][4] = {
    {1596, 229, 163, 60}, {1371, 294, 173, 61},
    {1218, 395, 165, 59}, {1079, 513, 190, 61},
    {953, 634, 240, 61},  {964, 755, 184, 59},
    {966, 875, 152, 59},  {860, 995, 258, 60}
};

/* 画布坐标命中哪一项：返回 0..7，未命中 -1。矩形左闭右开（与 PrimHit 同约定）。 */
static int system_menu_hit(int cx, int cy)
{
    int i;

    for (i = 0; i < 8; ++i) {
        const int *r = SYSTEM_MENU_RECT[i];

        if (cx >= r[0] && cx < r[0] + r[2] &&
            cy >= r[1] && cy < r[1] + r[3]) {
            return i;
        }
    }
    return -1;
}

/* 正文右下角快捷条（fc_*，共 11 个按钮）。
 *
 * 资产与几何来自 graph.bin 的 HZC1 头（2026-12-01 扫出，A 类）：
 *   qsave 1560,1035 / qload 1585,1010 / play 1610,1035 / skip 1635,1010 /
 *   back 1660,1035 / voice 1685,1010 / wincls 1710,1035 / save 1735,1010 /
 *   load 1760,1035 / system 1785,1010 / lock 1810,1035   全部 40x40。
 * 与系统菜单同一条规则：prim=(0,0)+scale=1000 时图自动落在 head 位置。 */
static const char *const FC_BUTTON_ASSETS[11] = {
    "fc_qsave_1", "fc_qload_1", "fc_play_1", "fc_skip_1", "fc_back_1",
    "fc_voice_1", "fc_wincls_1", "fc_save_1", "fc_load_1", "fc_system_1",
    "fc_lock_1"
};
static const char *const FC_BUTTON_ACTIONS[11] = {
    "qsave", "qload", "play", "skip", "back", "voice", "wincls",
    "save", "load", "system", "lock"
};
static const int FC_BUTTON_RECT[11][4] = {
    {1560, 1035, 40, 40}, {1585, 1010, 40, 40}, {1610, 1035, 40, 40},
    {1635, 1010, 40, 40}, {1660, 1035, 40, 40}, {1685, 1010, 40, 40},
    {1710, 1035, 40, 40}, {1735, 1010, 40, 40}, {1760, 1035, 40, 40},
    {1785, 1010, 40, 40}, {1810, 1035, 40, 40}
};
static int quick_bar_visible = 0;

static int quick_bar_load(Gfx *gfx)
{
    int i;
    int ok = 0;

    for (i = 0; i < 11; ++i) {
        int slot = 0x0F10 + i;
        int id = 5100 + i;

        if (gfx_graph_load(gfx, slot, FC_BUTTON_ASSETS[i]) != 0) {
            fvp_logf("quick-bar: load %s -> slot 0x%04X FAILED",
                     FC_BUTTON_ASSETS[i], slot);
            continue;
        }
        (void)gfx_set_prim(gfx, id, GFX_F_TYPE, 4);
        (void)gfx_set_prim(gfx, id, GFX_F_GRAPH, slot);
        (void)gfx_set_prim(gfx, id, GFX_F_SCALE_X, 1000);
        (void)gfx_set_prim(gfx, id, GFX_F_SCALE_Y, 1000);
        (void)gfx_set_prim(gfx, id, GFX_F_Z, 9100);
        (void)gfx_set_prim(gfx, id, GFX_F_DRAW, 0);
        ok += 1;
    }
    return ok;
}

static void quick_bar_set_visible(Gfx *gfx, int on)
{
    int i;

    quick_bar_visible = on ? 1 : 0;
    for (i = 0; i < 11; ++i) {
        (void)gfx_set_prim(gfx, 5100 + i, GFX_F_DRAW, on ? 1 : 0);
    }
}

/* 命中哪个按钮：0..10，未命中 -1（左闭右开）。 */
static int quick_bar_hit(int cx, int cy)
{
    int i;

    for (i = 0; i < 11; ++i) {
        const int *r = FC_BUTTON_RECT[i];

        if (cx >= r[0] && cx < r[0] + r[2] &&
            cy >= r[1] && cy < r[1] + r[3]) {
            return i;
        }
    }
    return -1;
}

static int system_menu_load(Gfx *gfx)
{
    int i;
    int ok = 0;

    for (i = 0; i < 8; ++i) {
        int slot = 0x0F00 + i;
        int id = 5000 + i;

        if (gfx_graph_load(gfx, slot, SYSTEM_MENU_ASSETS[i]) != 0) {
            fvp_logf("system-menu: load %s -> slot 0x%04X FAILED",
                     SYSTEM_MENU_ASSETS[i], slot);
            continue;
        }
        (void)gfx_set_prim(gfx, id, GFX_F_TYPE, 4);
        (void)gfx_set_prim(gfx, id, GFX_F_GRAPH, slot);
        (void)gfx_set_prim(gfx, id, GFX_F_SCALE_X, 1000);
        (void)gfx_set_prim(gfx, id, GFX_F_SCALE_Y, 1000);
        (void)gfx_set_prim(gfx, id, GFX_F_Z, 9000);
        (void)gfx_set_prim(gfx, id, GFX_F_DRAW, 0);
        ok += 1;
    }
    return ok;
}

static void system_menu_set_visible(Gfx *gfx, int on)
{
    int i;

    system_menu_visible = on ? 1 : 0;
    for (i = 0; i < 8; ++i) {
        (void)gfx_set_prim(gfx, 5000 + i, GFX_F_DRAW, on ? 1 : 0);
    }
}

static int shell_load_restart(FvpVM *vm, FvpHcb *hcb, Gfx *gfx, Snd *snd,
                              const Options *opts, int slot,
                              FvpEncoding save_enc)
{
    wchar_t path[PATH_CAP];
    char u8[PATH_CAP * 3];
    unsigned char *buf;
    size_t len = 0;
    FvpSaveSlot sd;
    FvpSaveHist hist;
    static FvpSaveGlobal gcells[FVP_SAVETAIL_MAX_GLOBALS];
    FvpSaveTailInfo ti;
    static int slot_no[FVP_SAVETAIL_MAX_STRINGS];
    static char slot_str[FVP_SAVETAIL_MAX_STRINGS][FVP_SAVETAIL_STR_MAX];
    int slot_count = 0;
    int tail_ok = 0;
    int gcount = 0;
    int gtype[7];
    int slot_ok = 0;
    int hist_ok = 0;
    FvpValue *gcopy = NULL;
    unsigned char *gcset = NULL;
    unsigned char *gflags = NULL;
    int i;

    _snwprintf(path, PATH_CAP, L"%ls\\save\\s%03d.bin", opts->game_dir, slot);
    buf = shell_read_file(path, &len);
    memset(&sd, 0, sizeof sd);
    if (buf != NULL) {
        slot_ok = fvp_save_slot_load(&sd, buf, len, 0, 0);
        fvp_logf("load: slot %d file %s (%lu bytes) -> %s, chapter=%u B, "
                 "line=%u B, thumb=%dx%d, tail=%.1f KB",
                 slot, w2u(path, u8, sizeof(u8)), (unsigned long)len,
                 slot_ok ? "parsed" : "bad slot header",
                 sd.len[0], sd.len[2], sd.thumb_w, sd.thumb_h,
                 (double)sd.tail_len / 1024.0);
        if (slot_ok) {
            /* 槽尾第 20 段 = 台词历史环（u32 count/pos + 100 条记录）。
             * 段偏移还没算出来，所以按结构判据定位（src/savehist.h 顶部）。 */
            fvp_savehist_init(&hist);
            hist_ok = fvp_savehist_locate(&hist, sd.tail, sd.tail_len,
                                          sd.str[2], sd.len[2], save_enc);
            fvp_logf("load: history ring scan -> %s%s (tail=%.1f KB)",
                     hist_ok ? "found" : "not found",
                     hist_ok ? "" : " (history snapshot skipped)",
                     (double)sd.tail_len / 1024.0);
            /* 槽尾第 6 段 = 每槽全局变量（count × 8B Variant）。count 由
             * 动态字符串表的位置反推：0x163A0 + count*8 = 表头偏移。 */
            memset(gtype, 0, sizeof gtype);
            gcount = fvp_savetail_globals(gcells, FVP_SAVETAIL_MAX_GLOBALS,
                                          sd.tail, sd.tail_len);
            for (i = 0; i < gcount; ++i) {
                int t = gcells[i].type;

                if (t >= 0 && t < 7) {
                    gtype[t] += 1;
                }
            }
            fvp_logf("load: slot globals -> %d cells (types 0:%d 1:%d 2:%d 3:%d "
                     "4:%d 5:%d 6:%d)",
                     gcount, gtype[0], gtype[1], gtype[2], gtype[3], gtype[4],
                     gtype[5], gtype[6]);
            /* type 5 = 动态字符串表下标：表就紧跟在全局变量与协程上下文之后，
             * 这里顺手解出来（最多 8 条非空串）。 */
            memset(&ti, 0, sizeof ti);
            ti.graph_index = -1;
            tail_ok = fvp_savetail_parse(&ti, sd.tail, sd.tail_len, save_enc);
            /* 槽号感知的版本：type-5 的载荷是槽号，不是打包序号。 */
            {
                static char sstr[FVP_SAVETAIL_MAX_STRINGS]
                                 [FVP_SAVETAIL_STR_MAX];
                static int sslot[FVP_SAVETAIL_MAX_STRINGS];
                int sn = fvp_savetail_slots(sslot, sstr,
                                            FVP_SAVETAIL_MAX_STRINGS,
                                            sd.tail, sd.tail_len, save_enc);

                if (sn > 0) {
                    int si;

                    for (si = 0; si < sn && si < FVP_SAVETAIL_MAX_STRINGS;
                         ++si) {
                        slot_no[si] = sslot[si];
                        memcpy(slot_str[si], sstr[si], FVP_SAVETAIL_STR_MAX);
                    }
                    slot_count = sn;
                    fvp_logf("load: dynamic string slots -> %d (first slot #%d)",
                             sn, sslot[0]);
                }
            }
            {
                int t5i;
                int t5n = 0;

                for (t5i = 0; t5i < gcount && t5n < 4; ++t5i) {
                    if (gcells[t5i].type == 5) {
                        fvp_logf("load: type5 cell #%d idx=%d", t5i,
                                 (int)gcells[t5i].i);
                        t5n += 1;
                    }
                }
            }
            fvp_logf("load: dynamic strings -> %s, %d slot(s)%s%s",
                     tail_ok ? "parsed" : "not parsed", tail_ok ? ti.count : 0,
                     (tail_ok && ti.count > 0) ? ", first=\"" : "",
                     (tail_ok && ti.count > 0) ? ti.str[0] : "");
            fvp_save_slot_free(&sd);
        }
        free(buf);
        memset(&sd, 0, sizeof sd);
    } else {
        fvp_logf("load: slot %d file %s cannot be read (restarting anyway)",
                 slot, w2u(path, u8, sizeof(u8)));
    }

    /* 1. 场景复位（exe 0x438D20 + gfx 复位）：prim/motion/文本窗口全清 */
    for (i = 0; i < GFX_PRIM_MAX; ++i) {
        (void)gfx_prim_reset(gfx, i);
    }
    gfx_motion_clear(gfx);
    for (i = 0; i < GFX_TEXT_MAX; ++i) {
        gfx_text_clear(gfx, i);
    }
    (void)gfx_fill_canvas(gfx, 0, 0, 0, 255);

    /* 2. 保留 globals / globals_set / flags，重建 VM（脚本引擎复位） */
    gcopy = (FvpValue *)malloc(sizeof(FvpValue) * (size_t)FVP_GLOBAL_COUNT);
    gcset = (unsigned char *)malloc((size_t)FVP_GLOBAL_COUNT);
    gflags = (unsigned char *)malloc((size_t)FVP_FLAG_BYTES);
    if (gcopy != NULL) {
        memcpy(gcopy, vm->globals, sizeof(FvpValue) * (size_t)FVP_GLOBAL_COUNT);
    }
    if (gcset != NULL) {
        memcpy(gcset, vm->globals_set, (size_t)FVP_GLOBAL_COUNT);
    }
    if (gflags != NULL) {
        memcpy(gflags, vm->flags, (size_t)FVP_FLAG_BYTES);
    }
    fvp_vm_free(vm);
    memset(vm, 0, sizeof *vm);
    fvp_vm_init(vm, hcb, 1);
    fvp_vm_set_stall_limit(vm, (uint64_t)opts->stall_after);
    vm->timeline_on = opts->timeline;
    vm->threads_on = opts->threads;
    if (gcopy != NULL) {
        memcpy(vm->globals, gcopy, sizeof(FvpValue) * (size_t)FVP_GLOBAL_COUNT);
    }
    if (gcset != NULL) {
        memcpy(vm->globals_set, gcset, (size_t)FVP_GLOBAL_COUNT);
    }
    if (gflags != NULL) {
        memcpy(vm->flags, gflags, (size_t)FVP_FLAG_BYTES);
    }
    free(gcopy);
    free(gcset);
    free(gflags);
    /* 用槽里的每槽全局变量覆盖——**只应用语义已确认的 type 2 = int**；
     * type 0（1252 条，= unset/null）、type 1、3、4（数据段字符串偏移）、
     * 5（动态字符串表下标）、6 的含义还没证实，保持运行时的值不动
     * （宁可不恢复，也不乱写；与 save.bin 那边"type1 = unknown"的处理一致）。 */
    if (gcount > 0) {
        int applied = 0;
        int kept = 0;

        int str_applied = 0;
        int file_str_applied = 0;
        int null_applied = 0;

        for (i = 0; i < gcount && i < FVP_GLOBAL_COUNT; ++i) {
            if (gcells[i].type == 0) {
                /* type 0 = null / false / "未设"（原版 Variant 的 type 0；
                 * 载荷无意义——样本里 118~345 条带随机载荷）。恢复成 null，
                 * 但**不动 globals_set**：它本来就等于"未设"。 */
                vm->globals[i] = fvp_make_null();
                applied += 1;
                null_applied += 1;
            } else if (gcells[i].type == 2) {
                vm->globals[i] = fvp_make_int(gcells[i].i);
                vm->globals_set[i] = 1;
                applied += 1;
            } else if (gcells[i].type == 5) {
                const char *str = NULL;
                FvpStr *sv = NULL;
                int k;

                for (k = 0; k < slot_count; ++k) {
                    if (slot_no[k] == (int)gcells[i].i) {
                        str = slot_str[k];
                        break;
                    }
                }
                if (str == NULL) {
                    kept += 1;
                    continue;
                }
                sv = fvp_arena_str(&vm->arena, str, strlen(str));

                if (sv != NULL) {
                    vm->globals[i] = fvp_make_str(sv);
                    vm->globals_set[i] = 1;
                    applied += 1;
                    str_applied += 1;
                } else {
                    kept += 1;
                }
            } else if (gcells[i].type == 4 && hcb != NULL &&
                       hcb->data != NULL && gcells[i].i >= 0 &&
                       (size_t)gcells[i].i < hcb->data_len) {
                /* type 4 = 数据段字符串的**绝对文件偏移**（NUL 结尾、CP932）：
                 * 实测 143332 -> "voice/01001530"、518150 -> "……。"、
                 * 481990 -> "None"（work/probe_type4_hcb.py 的判据）。 */
                const unsigned char *base = hcb->data + gcells[i].i;
                size_t room = hcb->data_len - (size_t)gcells[i].i;
                size_t n = 0;
                FvpStr *sv;

                while (n < room && n < 512u && base[n] != 0) {
                    n += 1;
                }
                /* n == 0 且偏移在范围内 = 空字符串（合法值）。 */
                sv = (n < room)
                         ? (n == 0 ? fvp_arena_str(&vm->arena, "", 0)
                                   : fvp_decode(&vm->arena, save_enc, base, n))
                         : NULL;
                if (sv != NULL) {
                    vm->globals[i] = fvp_make_str(sv);
                    vm->globals_set[i] = 1;
                    applied += 1;
                    file_str_applied += 1;
                } else {
                    kept += 1;
                }
            } else {
                kept += 1;
            }
        }
        fvp_logf("load: globals applied %d cell(s) (null %d + int %d + table "
                 "str %d + file str %d), kept %d (bool true / float / "
                 "0x6A4DF0 表索引 still unmapped)",
                 applied, null_applied,
                 applied - null_applied - str_applied - file_str_applied,
                 str_applied, file_str_applied, kept);
    }
    if (gfx != NULL) {
        fvp_vm_attach_gfx(vm, gfx);
    }
    if (snd != NULL) {
        fvp_vm_attach_snd(vm, snd);
    }
    if (hist_ok && fvp_savehist_apply(&hist, &vm->history)) {
        const FvpSaveHistRec *r = &hist.rec[hist.pos];
        const char *newest = r->text1 != NULL ? r->text1
                                              : (r->text0 != NULL ? r->text0
                                                                  : "");

        fvp_logf("history: restored count=%u pos=%u filled=%d "
                 "scan=tail+%#x newest=\"%s\"",
                 hist.count, hist.pos, fvp_history_filled(&vm->history),
                 (unsigned)hist.offset, newest);
    } else if (hist_ok) {
        fvp_logf("history: parsed but apply failed (keeping the fresh container)");
    }
    fvp_savehist_free(&hist);
    fvp_vm_start(vm);
    fvp_logf("load: scene reset (prims/motion/text) + script engine restarted "
             "at entry pc=0x%x (globals/flags kept)",
             (unsigned)hcb->main_start);
    return slot_ok;
}

static unsigned char *read_file_w(const wchar_t *path, size_t *len_out)
{
    FILE *f;
    long n;
    unsigned char *buf;

    if (len_out != NULL) {
        *len_out = 0;
    }
    f = _wfopen(path, L"rb");
    if (f == NULL) {
        return NULL;
    }
    if (fseek(f, 0, SEEK_END) != 0) {
        fclose(f);
        return NULL;
    }
    n = ftell(f);
    if (n <= 0) {
        fclose(f);
        return NULL;
    }
    rewind(f);
    buf = (unsigned char *)malloc((size_t)n);
    if (buf == NULL) {
        fclose(f);
        return NULL;
    }
    if (fread(buf, 1, (size_t)n, f) != (size_t)n) {
        free(buf);
        fclose(f);
        return NULL;
    }
    fclose(f);
    if (len_out != NULL) {
        *len_out = (size_t)n;
    }
    return buf;
}

/* 返回 1 表示写出成功。字符串段：脚本通过 SaveCreate 准备的那几条（VM 里是 UTF-8）
 * 会按脚本编码（CP932 / GBK）编码后写进槽里；脚本没准备就沿用模板的字符串。 */
static int write_save_preview(const wchar_t *tmpl, const wchar_t *out_path,
                              const unsigned char *canvas, int cw, int ch,
                              FvpVM *vm, FvpEncoding enc)
{
    unsigned char *buf;
    size_t len = 0;
    FvpSaveSlot slot;
    SYSTEMTIME st;
    char u8[PATH_CAP * 3];
    int i;
    int nstr = 0;

    buf = read_file_w(tmpl, &len);
    if (buf == NULL) {
        fvp_logf("save-preview: cannot read template %s",
                 w2u(tmpl, u8, sizeof(u8)));
        return 0;
    }
    memset(&slot, 0, sizeof(slot));
    if (!fvp_save_slot_load(&slot, buf, len, FVP_SAVE_THUMB_W_DEFAULT,
                            FVP_SAVE_THUMB_H_DEFAULT)) {
        fvp_logf("save-preview: %s is not a valid save slot",
                 w2u(tmpl, u8, sizeof(u8)));
        free(buf);
        return 0;
    }
    free(buf);

    GetLocalTime(&st);
    slot.year = st.wYear;
    slot.month = (unsigned char)st.wMonth;
    slot.day = (unsigned char)st.wDay;
    slot.wday = (unsigned char)st.wDayOfWeek;
    slot.hour = (unsigned char)st.wHour;
    slot.minute = (unsigned char)st.wMinute;

    if (canvas != NULL && slot.thumb != NULL && slot.thumb_w > 0 &&
        slot.thumb_h > 0) {
        if (fvp_thumb_scale_bgra(canvas, cw, ch, slot.thumb, slot.thumb_w,
                                 slot.thumb_h)) {
            fvp_logf("save-preview: thumbnail replaced (%dx%d)",
                     slot.thumb_w, slot.thumb_h);
        }
    }

    /* 脚本准备的字符串（UTF-8）→ 脚本编码 → 写进槽。 */
    if (vm != NULL) {
        for (i = 0; i < 3; ++i) {
            if (vm->save_str[i] == NULL || vm->save_str[i]->len == 0) {
                continue;
            }
            {
                FvpStr *enc_str = fvp_encode(&vm->arena, enc,
                                             vm->save_str[i]->data,
                                             vm->save_str[i]->len);
                unsigned char *copy;

                if (enc_str->len == 0 || enc_str->len > 0xFFFFu) {
                    continue;
                }
                copy = (unsigned char *)malloc(enc_str->len);
                if (copy == NULL) {
                    continue;
                }
                memcpy(copy, enc_str->data, enc_str->len);
                free(slot.str[i]);
                slot.str[i] = copy;
                slot.len[i] = enc_str->len;
                nstr += 1;
            }
        }
    }

    {
        size_t need = fvp_save_slot_size(&slot);
        unsigned char *out = need > 0 ? (unsigned char *)malloc(need) : NULL;
        int ok = 0;

        if (out != NULL && fvp_save_slot_store(&slot, out, need) == need) {
            FILE *f = _wfopen(out_path, L"wb");

            if (f != NULL) {
                ok = fwrite(out, 1, need, f) == need;
                fclose(f);
            }
        }
        free(out);
        fvp_save_slot_free(&slot);
        if (!ok) {
            fvp_logf("save-preview: cannot write %s",
                     w2u(out_path, u8, sizeof(u8)));
            return 0;
        }
        fvp_logf("save-preview: wrote %s (%zu bytes, timestamp %04u-%02u-%02u "
                 "%02u:%02u, %d string(s) from the script, thumbnail from the "
                 "live canvas)",
                 w2u(out_path, u8, sizeof(u8)), need, (unsigned)st.wYear,
                 (unsigned)st.wMonth, (unsigned)st.wDay, (unsigned)st.wHour,
                 (unsigned)st.wMinute, nstr);
    }
    return 1;
}

static void work_area_size(int *w, int *h)
{
    RECT r;
    if (SystemParametersInfoW(SPI_GETWORKAREA, 0, &r, 0)) {
        *w = r.right - r.left;
        *h = r.bottom - r.top;
    } else {
        *w = 1920;
        *h = 1080;
    }
}

static void choose_window_size(const Options *o, int *w, int *h)
{
    int wa_w;
    int wa_h;
    int cw;
    int ch;

    work_area_size(&wa_w, &wa_h);
    if (o->scale_mode == 2) {
        cw = 2560;
        ch = 1440;
    } else {
        cw = 1280;
        ch = 720;
    }
    if (cw > wa_w || ch > wa_h) {
        double s = (double)wa_w / (double)cw;
        if ((double)wa_h / (double)ch < s) {
            s = (double)wa_h / (double)ch;
        }
        cw = (int)((double)cw * s);
        ch = (int)((double)ch * s);
        if (cw < 640) {
            cw = wa_w > 640 ? 640 : wa_w;
        }
        if (ch < 360) {
            ch = wa_h > 360 ? 360 : wa_h;
        }
    }
    *w = cw;
    *h = ch;
}

static void make_title(wchar_t *out, size_t cap, const wchar_t *game, int fps,
                       int fullscreen)
{
    wchar_t num[32];
    char a[32];

    snprintf(a, sizeof(a), "%d", fps);
    if (!utf8_to_wide(a, num, 32)) {
        wcscpy(num, L"?");
    }
    out[0] = L'\0';
    if (game != NULL && game[0] != L'\0') {
        wcsncat(out, game, cap - 1);
    } else {
        wcsncat(out, L"FVP", cap - 1);
    }
    wcsncat(out, L"  -  ", cap - 1);
    wcsncat(out, num, cap - 1);
    wcsncat(out, L" FPS", cap - 1);
    if (fullscreen) {
        wcsncat(out, L"  [fullscreen]", cap - 1);
    }
    out[cap - 1] = L'\0';
}

/* ------------------------------------------------------------------ */
/* Renderer helpers                                                    */
/* ------------------------------------------------------------------ */

#if !defined(FVP_STUB_GFX)
static void feed_text_line(Gfx *g, const FvpTextLine *line)
{
    long layer = 0;

    if (line == NULL || line->text == NULL) {
        return;
    }
    if (line->layer.type == (uint8_t)FVP_INT) {
        layer = (long)line->layer.i;
    }
    if (layer < 0 || layer >= GFX_TEXT_MAX) {
        return;
    }
    /* The reference engine keeps one visible line per text window for the
     * layers this game uses; clear-then-append mirrors TextClear+TextPrint.
     * This is a temporary bridge until the syscall layer feeds gfx directly. */
    gfx_text_clear(g, (int)layer);
    gfx_text_append(g, (int)layer, line->text->data);
}

/* Load explicit --font files, or every gfx-font-*.bin next to the exe. */
static int load_fonts(Gfx *g, const Options *o, const wchar_t *exe_dir,
                      GfxFont *out[FONT_MAX])
{
    int n = 0;
    int i;

    if (g == NULL) {
        return 0;
    }
    if (o->nfonts > 0) {
        for (i = 0; i < o->nfonts && n < FONT_MAX; ++i) {
            char a[PATH_CAP * 3];
            GfxFont *f;
            if (!wide_to_ansi(o->fonts[i], a, sizeof(a))) {
                fvp_logf("font: cannot convert path %s",
                         w2u(o->fonts[i], a, sizeof(a)));
                continue;
            }
            f = gfx_font_load(a);
            if (f == NULL) {
                fvp_logf("font: load failed: %s", a);
                continue;
            }
            if (gfx_add_font(g, f) == 0) {
                out[n++] = f;
                fvp_logf("font: %s size=%d glyphs=%d", a,
                         gfx_font_pixel_size(f), gfx_font_glyph_count(f));
            } else {
                gfx_font_free(f);
                fvp_logf("font: gfx_add_font rejected %s", a);
            }
        }
        return n;
    }

    {
        wchar_t pattern[PATH_CAP];
        WIN32_FIND_DATAW fd;
        HANDLE h;
        if (!path_join_w(pattern, PATH_CAP, exe_dir, L"gfx-font-*.bin")) {
            return 0;
        }
        h = FindFirstFileW(pattern, &fd);
        if (h == INVALID_HANDLE_VALUE) {
            return 0;
        }
        do {
            wchar_t path[PATH_CAP];
            char a[PATH_CAP * 3];
            GfxFont *f;
            if (n >= FONT_MAX) {
                break;
            }
            if (!path_join_w(path, PATH_CAP, exe_dir, fd.cFileName)) {
                continue;
            }
            if (!wide_to_ansi(path, a, sizeof(a))) {
                continue;
            }
            f = gfx_font_load(a);
            if (f == NULL) {
                fvp_logf("font: load failed: %s", a);
                continue;
            }
            if (gfx_add_font(g, f) == 0) {
                out[n++] = f;
                fvp_logf("font: %s size=%d glyphs=%d", a,
                         gfx_font_pixel_size(f), gfx_font_glyph_count(f));
            } else {
                gfx_font_free(f);
            }
        } while (FindNextFileW(h, &fd));
        FindClose(h);
    }
    return n;
}
#endif /* !FVP_STUB_GFX */

/* ------------------------------------------------------------------ */
/* Present-time histogram                                              */
/* ------------------------------------------------------------------ */

#define PRESENT_BUCKETS 512
#define PRESENT_BUCKET_MS 0.5

typedef struct PerfStats {
    unsigned long frames;
    double present_sum;
    double present_max;
    unsigned long present_buckets[PRESENT_BUCKETS];
    double frame_sum;
    double frame_max;
    unsigned long slow_frames;
} PerfStats;

static void perf_add(PerfStats *p, double present_ms, double frame_ms)
{
    int bucket;
    p->frames += 1;
    p->present_sum += present_ms;
    if (present_ms > p->present_max) {
        p->present_max = present_ms;
    }
    bucket = (int)(present_ms / PRESENT_BUCKET_MS);
    if (bucket < 0) {
        bucket = 0;
    }
    if (bucket >= PRESENT_BUCKETS) {
        bucket = PRESENT_BUCKETS - 1;
    }
    p->present_buckets[bucket] += 1;
    p->frame_sum += frame_ms;
    if (frame_ms > p->frame_max) {
        p->frame_max = frame_ms;
    }
    if (present_ms > 20.0) {
        p->slow_frames += 1;
    }
}

/* 窗口统计清零：周期报告用的是「本窗口」的累计值，不是全程累计值。 */
static void perf_clear(PerfStats *p)
{
    memset(p, 0, sizeof(*p));
}

static double perf_percentile(const PerfStats *p, double pct)
{
    unsigned long long total = 0;
    unsigned long long want;
    unsigned long long acc = 0;
    int i;

    for (i = 0; i < PRESENT_BUCKETS; ++i) {
        total += p->present_buckets[i];
    }
    if (total == 0) {
        return 0.0;
    }
    want = (unsigned long long)((double)total * pct);
    for (i = 0; i < PRESENT_BUCKETS; ++i) {
        acc += p->present_buckets[i];
        if (acc >= want) {
            return ((double)i + 1.0) * PRESENT_BUCKET_MS;
        }
    }
    return (double)PRESENT_BUCKETS * PRESENT_BUCKET_MS;
}

/* ------------------------------------------------------------------ */
/* 引擎侧标题菜单（--title-menu）                                       */
/* ------------------------------------------------------------------ */

/* 量宽回调：走 gfx 的字体，保证"量"和"画"用同一套字形。 */
/* 贴图模式开关：贴图已经绑进图元后，覆盖层就不要再画一遍文字。 */
static int title_textures_on;
/* 标题画面背景是否装上（整屏图，画在菜单之前） */
static int title_bg_on;
/* 标题菜单专用字库（--title-font）：文字模式用它画，脚本正文仍用位图图集 */
static const GfxFont *title_ui_font;
/* 游戏内菜单的 OPTION 面板（只读：音量/文本速度等当前值） */
static int g_menu_option_panel;
static const FvpSndBridge *g_gmenu_bridge;
static int title_logo_on;
static int title_ovl_loaded;
static int title_copy_on;
/* 标题画面进场：**逐元素错开**（脚本 hcb 0x5933E..0x5961A，见
 * src/titleanim.h / src/titleenter.h）：
 *
 *   t=2000  logo(265)      alpha 0→255 / 2000 ms
 *   t=2400  菜单 1501       900 ms + 纵向 +23 px → 0
 *   t=2440..2560 菜单 1508/1515/1522/1529  820 ms + 纵向 +23 px → 0
 *   t=2560  版权行(278)    820 ms + 横向 +30 px → 0
 *   t=4000  整段结束
 *
 * 默认（--title-anim 关闭）alpha 全 255、偏移 0 ⇒ 绘制与静态画面**逐字节相同**；
 * --title-anim / --opening 打开后按上面这条脚本时间轴走。
 * 背景与叠加层不参与（脚本给它们的是 25 s 缩放/旋转，尚未实现）。 */
static int title_logo_alpha = 255;
static int title_copy_alpha = 255;
static int title_copy_dx;
static int title_menu_alpha[FVP_TITLE_ITEMS] = {255, 255, 255, 255, 255};
static int title_menu_dy[FVP_TITLE_ITEMS];
/* 标题背景动画（--title-bg-anim）：参数见 src/titlebg.h；elapsed 用墙钟。 */
static int title_bg_anim_on;
static FvpTitleBgGame title_bg_game = FVP_TITLEBG_GAME_IROSEKA;
static double title_bg_t0;
static double title_bg_now;
/* 仿射层合成的内部分辨率除数：1 = 全分辨率（最清晰，最慢），N = 先画
 * (1920/N)x(1080/N) 再双线性放大。默认 2（960x540，已比原来的 8 清晰 16 倍）；
 * `--title-bg-div N` 可覆盖（1 全分辨率 / 2 / 3 / 4 / 8）。 */
static int title_bg_div = 1;
/* --dump-text-prims 的节流计时（秒） */
static double text_prim_dump_t0;
static double auto_click_next;
/* --skip-to-story 的节流与起始时间 */
static double skip_to_story_next;
static double skip_to_story_t0;
static int text_prim_dump_on;

static FvpTitleEnter title_enter;
static FvpTitleEnterGame title_enter_game = FVP_TITLEENTER_GAME_IROSEKA;
static double title_enter_t0;
static int title_enter_active;
static int title_enter_started;

/* 把逐元素状态复位成"静态画面"（全部 255 / 偏移 0）。 */
static void title_enter_reset(void)
{
    int i;

    title_logo_alpha = 255;
    title_copy_alpha = 255;
    title_copy_dx = 0;
    for (i = 0; i < FVP_TITLE_ITEMS; ++i) {
        title_menu_alpha[i] = 255;
        title_menu_dy[i] = 0;
    }
}

/* 用**墙钟时间**推进（而不是累加 frame_dt）：标题第一次绘制要现场加载一整套
 * 贴图，那一帧的 dt 可能是几百毫秒，累加会把整段进场在一帧里跳完。 */
static void title_enter_start(double now_s, FvpTitleEnterGame game)
{
    title_enter_game = game;
    fvp_titleenter_init(&title_enter, game);
    title_enter_t0 = now_s;
    title_enter_active = 1;
    title_enter_reset();
    title_logo_alpha = 0;
    title_copy_alpha = 0;
    {
        int i;

        for (i = 0; i < FVP_TITLE_ITEMS; ++i) {
            title_menu_alpha[i] = 0;
        }
    }
}

static void title_enter_advance(double now_s)
{
    int elapsed_ms;
    int i;

    if (!title_enter_active) {
        return;
    }
    elapsed_ms = (int)((now_s - title_enter_t0) * 1000.0 + 0.5);
    fvp_titleenter_set_elapsed(&title_enter, elapsed_ms);
    title_logo_alpha = fvp_titleenter_alpha(&title_enter,
                                            FVP_TITLEENTER_PART_LOGO);
    title_copy_alpha = fvp_titleenter_alpha(&title_enter,
                                            FVP_TITLEENTER_PART_COPY);
    fvp_titleenter_offset(&title_enter, FVP_TITLEENTER_PART_COPY,
                          &title_copy_dx, NULL);
    for (i = 0; i < FVP_TITLE_ITEMS; ++i) {
        title_menu_alpha[i] = fvp_titleenter_alpha(
            &title_enter, FVP_TITLEENTER_PART_MENU0 + i);
        fvp_titleenter_offset(&title_enter, FVP_TITLEENTER_PART_MENU0 + i,
                              NULL, &title_menu_dy[i]);
    }
    if (fvp_titleenter_done(&title_enter)) {
        title_enter_reset();
        title_enter_active = 0;
    }
}

/* --title-no-bg：只画菜单、不铺背景（几何测量/门禁用：背景的亮部会污染
 * 墨迹检测）。 */
static int title_bg_disabled;
/* 背景占用的图形槽 */
#define TITLE_BG_SLOT 0x0FF0
#define TITLE_OVL_SLOT 0x0FF3 /* 背景叠加层 0xFF3..0xFF6 */
#define TITLE_LOGO_SLOT 0x0FF1
#define TITLE_COPY_SLOT 0x0FF2

/* 贴图占用的图形槽（脚本还没开始跑，用 0xF00 之后的高位，避免和脚本槽冲突） */
#define TITLE_SLOT_BASE 0x0F00
/* 标题菜单**不能**借用图元 1..5：脚本自己会用低号图元（本作会打开图元 2 的
 * draw 但不重设它的 graph），标题一旦绑过 graph，脚本打开 draw 时就把标题
 * 贴图画进正文（用户报的"左上角水滴/标题残影"）。挪到高号图元，脚本碰不到。 */
#define TITLE_PRIM_BASE 4000
/* hover/选中态贴图（五彩斑斓的 title_<item>1）装进 0xF10+i：2026-11-25 由静态
 * 像素比对定出映射（ref/title-variants.json + docs/title-menu.md §12）。 */
#define TITLE_HOVER_SLOT_BASE (TITLE_SLOT_BASE + 16)
/* 开场序列直接用**脚本的槽位号** 250/252/254/255/256/257（见 src/openseq.h 的层表），
 * 不再借私有槽：这样槽位号本身就是脚本事实，门禁能直接比对。脚本此时还没跑，
 * 所以不会和 VM 抢槽（New Game 之后脚本会重新 GraphLoad 这些槽，正好覆盖）。 */
/* 存档列表的预览图（选中槽里记录的背景图） */
#define SAVE_PREVIEW_SLOT 0x0FE2

static int title_measure(void *ctx, const char *utf8, int px, int *width)
{
#ifdef FVP_STUB_GFX
    (void)ctx;
    (void)utf8;
    (void)px;
    (void)width;
    return 0;
#else
    Gfx *g = (Gfx *)ctx;
    int w;

    if (g == NULL) {
        return 0;
    }
    w = gfx_text_width(g, utf8, px);
    if (w <= 0) {
        return 0;
    }
    *width = w;
    return 1;
#endif
}

/* 把菜单画到当前画布上。必须**在 gfx_render() 之后**调用——render 会按图元/
 * 文本窗口重建画布，先画会被抹掉（见 docs/title-menu.md §2.1）。
 *
 * 有 profile 时按**该作品实测的墨迹矩形**画（右对齐 or 居中、行距/字号都按实测），
 * 没有 profile 时退回通用的右对齐布局。 */
/* 游戏内菜单（引擎侧 UI）：压暗背景 + 居中列出各项 + hover 高亮。
 * 文字复用标题菜单的字库（--title-font），没有就用默认位图字体。 */
static void draw_game_menu(Gfx *gfx, const FvpGameMenu *m)
{
    int i;
    int px = 44;

    if (gfx == NULL || m == NULL || !m->active) {
        return;
    }
    (void)gfx_fill_canvas(gfx, 0, 0, 0, 140);
    for (i = 0; i < m->count; ++i) {
        int y = fvp_gamemenu_item_y(m, i);
        int r = 235, g = 235, b = 240;
        int w;

        if (!m->items[i].enabled) {
            r = 120;
            g = 120;
            b = 130;
        } else if (i == m->hover) {
            r = 255;
            g = 232;
            b = 140;
        }
        w = (title_ui_font != NULL)
                ? gfx_text_width_font(gfx, title_ui_font, m->items[i].label, px)
                : gfx_text_width(gfx, m->items[i].label, px);
        if (title_ui_font != NULL) {
            (void)gfx_draw_text_line_font(gfx, title_ui_font, m->items[i].label,
                                          m->x + (m->width - w) / 2, y, px, r,
                                          g, b, 255);
        } else {
            (void)gfx_draw_text_line(gfx, m->items[i].label,
                                     m->x + (m->width - w) / 2, y, px, r, g,
                                     b, 255);
        }
    }
    (void)gfx_draw_text_line(gfx, "ESC: close", 56, 40, 32, 220, 220, 230, 255);
    if (g_menu_option_panel) {
        int y = 760;
        int px = 32;

        (void)gfx_draw_text_line(gfx, "OPTION (read-only)", 120, y, px, 255,
                                 232, 140, 255);
        {
            char vol_line[64];
            int vol = (g_gmenu_bridge != NULL)
                          ? fvp_snd_bridge_master(g_gmenu_bridge)
                          : 100;

            _snprintf(vol_line, sizeof(vol_line) - 1,
                      "master volume : %d%%  (Up/Down adjusts)", vol);
            (void)gfx_draw_text_line(gfx, vol_line, 120, y + 48, px, 220, 220,
                                     230, 255);
        }
        (void)gfx_draw_text_line(gfx, "text speed    : script-controlled",
                                 120, y + 96, px, 220, 220, 230, 255);
        /* 按混音组（脚本 AudioType/SoundType 0..9）的真实值。索引语义尚未定死，
         * 所以只显示「组 N」而不是猜成 BGM/SE/VOICE —— 与 fvp_snd_bridge_type_vol
         * 同一数据源（脚本 AudioVol 写的就是这个数组）。 */
        {
            int i;

            for (i = 0; i < 4; ++i) {
                char grp_line[64];
                int gv = (g_gmenu_bridge != NULL)
                             ? fvp_snd_bridge_type_vol(g_gmenu_bridge, i)
                             : 100;

                _snprintf(grp_line, sizeof(grp_line) - 1,
                          "group %d volume: %d%%", i, gv);
                (void)gfx_draw_text_line(gfx, grp_line, 120, y + 144 + i * 40,
                                         px, 220, 220, 230, 255);
            }
        }
        (void)gfx_draw_text_line(gfx, "skip / auto   : not implemented",
                                 120, y + 304, px, 200, 200, 210, 255);
    }
}

/* --dump-text-prims：把当前所有 type-5 文本图元的位置写进日志（每 500 ms 一次）。
 * 只读 gfx 状态，不做任何绘制；用于把"正文在哪"这件事变成可复现的日志证据。 */
static void dump_text_prims(Gfx *g, double now)
{
    int id;

    if (g == NULL || !text_prim_dump_on) {
        return;
    }
    if (now - text_prim_dump_t0 < 0.5) {
        return;
    }
    text_prim_dump_t0 = now;
    for (id = 1; id < GFX_PRIM_MAX; ++id) {
        int type = 0;
        int tw = -1;
        int x = 0;
        int y = 0;
        int parent = -1;
        int alpha = 0;
        int ax = 0;
        int ay = 0;
        int p = id;
        int guard = 0;

        if (gfx_get_prim(g, id, GFX_F_TYPE, &type) != 0 || type != 5) {
            continue;
        }
        (void)gfx_get_prim(g, id, GFX_F_TW, &tw);
        (void)gfx_get_prim(g, id, GFX_F_X, &x);
        (void)gfx_get_prim(g, id, GFX_F_Y, &y);
        (void)gfx_get_prim(g, id, GFX_F_PARENT, &parent);
        (void)gfx_get_prim(g, id, GFX_F_ALPHA, &alpha);
        ax = x;
        ay = y;
        while (p > 0 && p < GFX_PRIM_MAX && guard++ < GFX_PRIM_MAX) {
            int px = 0;
            int py = 0;

            (void)gfx_get_prim(g, p, GFX_F_PARENT, &parent);
            if (parent <= 0) {
                break;
            }
            (void)gfx_get_prim(g, parent, GFX_F_X, &px);
            (void)gfx_get_prim(g, parent, GFX_F_Y, &py);
            ax += px;
            ay += py;
            p = parent;
        }
        fvp_logf("textprim id=%d tw=%d xy=%d,%d abs=%d,%d parent=%d alpha=%d",
                 id, tw, x, y, ax, ay, parent, alpha);
    }
}

/* 画布是否"几乎全黑"（64 点采样）。--skip-to-story 用来判断"正文到底上屏了没有"：
 * 脚本开场是黑底 logo 动画，ntext 计数会先涨（第 8/9 层也计行数），所以只看
 * ntext 会提前撤白场、露出黑屏。 */
static int canvas_is_dark(const uint32_t *c, int w, int h)
{
    int i;

    if (c == NULL || w <= 0 || h <= 0) {
        return 0;
    }
    for (i = 0; i < 64; ++i) {
        int x = (w / 8) * (i % 8) + w / 16;
        int y = (h / 8) * (i / 8) + h / 16;
        uint32_t p = c[y * w + x];
        int r = (int)(p & 0xFFu);
        int g = (int)((p >> 8) & 0xFFu);
        int b = (int)((p >> 16) & 0xFFu);

        if (r + g + b > 48) {
            return 0;
        }
    }
    return 1;
}

/* FVP_DEBUG_DRAW=1：每 500 ms 把这一帧的绘制列表（图元号/素材名/目标矩形/
 * alpha）写进日志。用于定位"某张素材画到了不该出现的位置"这类问题 ——
 * 直接看是哪个 slot 落在 (0,0) 或哪个矩形尺寸不对，不用猜。 */
static void dump_draw_items(Gfx *g, double now)
{
    static double next_at;
    int i;
    int n;

    if (g == NULL || getenv("FVP_DEBUG_DRAW") == NULL) {
        return;
    }
    if (now < next_at) {
        return;
    }
    next_at = now + 0.5;
    n = gfx_draw_count(g);
    for (i = 0; i < n; i++) {
        const GfxDrawItem *it = gfx_draw_item(g, i);
        int gr = -1;
        int px = 0;
        int py = 0;
        int ix = 0;
        int iy = 0;

        if (it == NULL) {
            continue;
        }
        (void)gfx_get_prim(g, it->prim, GFX_F_GRAPH, &gr);
        (void)gfx_get_prim(g, it->prim, GFX_F_X, &px);
        (void)gfx_get_prim(g, it->prim, GFX_F_Y, &py);
        if (gr >= 0) {
            (void)gfx_image_offset(g, gr, &ix, &iy);
        }
        {
            int par = -1;
            int pxx = 0;
            int pyy = 0;
            int ax = px;
            int ay = py;
            int guard = 0;
            int scx = 0;
            int scy = 0;
            int pw = 0;
            int ph = 0;
            int flags = 0;
            int oppx = 0;
            int oppy = 0;
            int pdraw = -1;

            (void)gfx_get_prim(g, it->prim, GFX_F_SCALE_X, &scx);
            (void)gfx_get_prim(g, it->prim, GFX_F_SCALE_Y, &scy);
            (void)gfx_get_prim(g, it->prim, GFX_F_W, &pw);
            (void)gfx_get_prim(g, it->prim, GFX_F_H, &ph);
            (void)gfx_get_prim(g, it->prim, GFX_F_FLAGS, &flags);
            (void)gfx_get_prim(g, it->prim, GFX_F_OP1, &oppx);
            (void)gfx_get_prim(g, it->prim, GFX_F_OP2, &oppy);
            (void)gfx_get_prim(g, it->prim, GFX_F_DRAW, &pdraw);

            (void)gfx_get_prim(g, it->prim, GFX_F_PARENT, &par);
            {
                int q = par;
                while (q > 0 && guard++ < 32) {
                    int qx = 0;
                    int qy = 0;
                    int qp = -1;

                    (void)gfx_get_prim(g, q, GFX_F_X, &qx);
                    (void)gfx_get_prim(g, q, GFX_F_Y, &qy);
                    (void)gfx_get_prim(g, q, GFX_F_PARENT, &qp);
                    ax += qx;
                    ay += qy;
                    q = qp;
                }
            }
            pxx = ax;
            pyy = ay;
            fvp_logf("draw[%d] prim=%d graph=%d name='%s' xy=%d,%d wh=%d,%d "
                     "alpha=%d mode=%d primxy=%d,%d imgxy=%d,%d parent=%d "
                     "abspos=%d,%d scale=%d,%d primwh=%d,%d flags=0x%x "
                     "op=%d,%d draw=%d",
                     i, it->prim, gr, it->name, it->x, it->y, it->w, it->h,
                     it->alpha, it->mode, px, py, ix, iy, par, pxx, pyy, scx,
                     scy, pw, ph, flags, oppx, oppy, pdraw);
        }
    }
}

/* 背景层：整屏大图按 (bg_src_x, bg_src_y) 裁剪到 1920x1080；
 * --title-bg-anim 且该作背景动画已实现时（目前只有星空），按脚本的
 * MotionMoveS2 缩放：只画"屏幕上可见的源区域"，缩放到整屏。
 *
 * 返回 1 = 已经用**仿射层**把背景（含三个叠加层）整组画完；调用方此时
 * **不能**再走静态叠加层（否则叠加层被画两遍：2026-11-26 用户实测「风车后面
 * 多出一道黑色柱状剪影」就是这个重复——静态那份 B 没跟着动）。
 * 返回 0 = 没画（动画关/该作不走分层），走原来的静态路径。 */
/* 逐层诊断开关（默认都不设 → 行为完全不变）：
 *
 *   FVP_TITLE_BG_SKIP="B,D"     跳过指定层（字母 = 资产名末位，如 title_bg1_B）
 *   FVP_TITLE_BG_OVERRIDE="C:scale=980:angle=28:opx=1200:opy=675"
 *     强制某一层的缩放(per-mille)/角度(1/20°)/OP
 *
 * 为什么需要：五彩斑斓标题背景四层相位对齐后仍有 6.83 的全图差（第 30 轮），
 * 分区位移显示是"逐层几何差异"，但看不出是哪一层、错在 OP 还是缓动曲线。
 * 有了这两个开关就能做**单层灵敏度分析**：改一层的参数、看全图差降多少，
 * 把整幅差拆到具体的层与具体的量。 */
static int title_bg_skip_layer(const char *name)
{
    const char *skip = getenv("FVP_TITLE_BG_SKIP");
    char key;

    if (skip == NULL || name == NULL || name[0] == '\0') {
        return 0;
    }
    key = name[strlen(name) - 1];
    while (*skip != '\0') {
        while (*skip == ',' || *skip == ' ') {
            skip++;
        }
        if (*skip == key) {
            return 1;
        }
        while (*skip != '\0' && *skip != ',') {
            skip++;
        }
    }
    return 0;
}

static void title_bg_patch_layer(const char *name, FvpTitleBgLayerState *lst,
                                 int *op_x, int *op_y, int *alpha)
{
    const char *spec = getenv("FVP_TITLE_BG_OVERRIDE");
    const char *p;
    char key;

    if (spec == NULL || name == NULL || name[0] == '\0') {
        return;
    }
    key = name[strlen(name) - 1];
    /* spec 可以写多项，用 ; 分隔：FVP_TITLE_BG_OVERRIDE="C:angle=-102;D:angle=-233" */
    p = spec;
    while (*p != '\0' && !(p[0] == key && p[1] == ':')) {
        while (*p != '\0' && *p != ';') {
            p++;
        }
        if (*p == ';') {
            p++;
        }
    }
    if (*p == '\0') {
        return;
    }
    p += 2;
    while (*p != '\0' && *p != ';') {
        while (*p == ':' || *p == ',' || *p == ' ') {
            p++;
        }
        if (strncmp(p, "scale=", 6) == 0) {
            lst->scale_x1000 = atoi(p + 6);
            lst->scale_y1000 = lst->scale_x1000;
        } else if (strncmp(p, "angle=", 6) == 0) {
            lst->angle_units = atoi(p + 6);
        } else if (strncmp(p, "opx=", 4) == 0) {
            *op_x = atoi(p + 4);
        } else if (strncmp(p, "opy=", 4) == 0) {
            *op_y = atoi(p + 4);
        } else if (strncmp(p, "alpha=", 6) == 0) {
            *alpha = atoi(p + 6);
        } else if (strncmp(p, "dx=", 3) == 0) {
            *op_x += atoi(p + 3); /* 内容整体平移：等价于把 OP 反向挪 */
        } else if (strncmp(p, "dy=", 3) == 0) {
            *op_y += atoi(p + 3);
        }
        while (*p != '\0' && *p != ':' && *p != ',') {
            p++;
        }
    }
}

static int title_draw_bg(Gfx *gfx, const FvpTitleProfile *prof)
{
    int bsw = 0;
    int bsh = 0;

    if (!title_bg_on) {
        return 0;
    }
    if (gfx != NULL && title_bg_anim_on) {
        int elapsed = (int)((title_bg_now - title_bg_t0) * 1000.0 + 0.5);

        /* FVP_TITLE_BG_PHASE：把背景动画（25 s / 40 s 的缩放+旋转）的相位冻结成
         * 固定毫秒数。默认不设 = 按墙钟走（行为不变）。为什么需要：原版抓帧是
         * **动画中途**的一帧，而墙钟取样在负载下会抖 ±1 帧；相位一抖，40 s
         * 缓出缩放就能把全图差从 12.8 推到 17。冻结相位后离线比对才可复现
         * （见 tests/original-baseline.json 的 hoshimemo-title 用例）。 */
        {
            const char *phase = getenv("FVP_TITLE_BG_PHASE");

            if (phase != NULL && phase[0] != '\0') {
                elapsed = atoi(phase);
            }
        }

        if (fvp_titlebg_uses_layers(title_bg_game) && prof != NULL) {
            /* 五彩斑斓：四层各自 path A/B（脚本 MotionMoveS2 + MotionMoveR） */
            GfxAffineLayer layers[FVP_TITLEBG_MAX_LAYERS];
            int n = fvp_titlebg_layer_count(title_bg_game);
            int li;
            int cnt = 0;

            for (li = 0; li < n; ++li) {
                const FvpTitleBgLayerDef *def =
                    fvp_titlebg_layer_def(title_bg_game, li);
                FvpTitleBgLayerState lst;
                GfxAffineLayer *L;
                int op_x;
                int op_y;
                int layer_alpha;

                if (def == NULL ||
                    !fvp_titlebg_layer_state(title_bg_game, li, elapsed,
                                             &lst)) {
                    continue;
                }
                if (title_bg_skip_layer(def->name)) {
                    continue;
                }
                op_x = def->op_x;
                op_y = def->op_y;
                layer_alpha = 255;
                title_bg_patch_layer(def->name, &lst, &op_x, &op_y,
                                     &layer_alpha);
                L = &layers[cnt++];
                memset(L, 0, sizeof *L);
                L->slot = (def->slot_tag == 0)
                              ? TITLE_BG_SLOT
                              : TITLE_OVL_SLOT + def->slot_tag - 1;
                L->img_x = def->img_x;
                L->img_y = def->img_y;
                L->op_x = op_x;
                L->op_y = op_y;
                L->anchor_center = def->anchor_center;
                if (def->anchor_center) {
                    L->anchor_x = prof->client_w / 2;
                    L->anchor_y = prof->client_h / 2;
                } else {
                    /* path B 的锚点 = OP，但 OP 是**设计画布**坐标（2400×1350），
                     * 屏幕看到的是设计画布中心裁剪掉 (bg_src_x, bg_src_y) 之后
                     * 的那一块，所以锚点要先换算到屏幕坐标：
                     *     屏幕锚点 = OP − (bg_src_x, bg_src_y)
                     * 否则整层会被恒定平移 (+240,+135) —— 2026-11-26 用户反馈
                     * "风车剪影的入场位置太靠中" 就是它（风车整体右移 240 px）。
                     * 一致性自检：缩放 1000‰、角度 0 时该公式必须退化成静态路径的
                     * `img + src − 裁剪原点`；带裁剪偏移才能相等。 */
                    L->anchor_x = op_x - prof->bg_src_x;
                    L->anchor_y = op_y - prof->bg_src_y;
                }
                L->scale_x1000 = lst.scale_x1000;
                L->scale_y1000 = lst.scale_y1000;
                L->angle_units = lst.angle_units;
                L->alpha = layer_alpha;
            }
            if (cnt > 0 &&
                gfx_draw_affine_layers(gfx, layers, cnt, title_bg_div)) {
                return 1;
            }
        } else {
            FvpTitleBgState st;

            fvp_titlebg_state(title_bg_game, elapsed, &st);
            if (st.animated && prof != NULL && st.scale_x1000 > 0 &&
                st.scale_y1000 > 0) {
                (void)gfx_draw_image_zoomed(gfx, TITLE_BG_SLOT,
                                            st.scale_x1000, st.scale_y1000,
                                            prof->client_w, prof->client_h);
                return 0; /* 星空：叠加层仍是静态的，照旧另外画 */
            }
        }
    }
    if (prof != NULL && gfx_image_size(gfx, TITLE_BG_SLOT, &bsw, &bsh) &&
        (bsw != prof->client_w || bsh != prof->client_h)) {
        (void)gfx_draw_image_cropped(gfx, TITLE_BG_SLOT, 0, 0, prof->bg_src_x,
                                     prof->bg_src_y, prof->client_w,
                                     prof->client_h);
    } else {
        (void)gfx_draw_image_at(gfx, TITLE_BG_SLOT, 0, 0);
    }
    return 0;
}


/* 诊断：标题背景叠加层是否走加算混合（FVP_TITLE_BG_BLEND=add）。
 * 不加这个开关就是原来的 straight-alpha over。 */
static int title_ovl_additive(void)
{
    const char *v = getenv("FVP_TITLE_BG_BLEND");

    return (v != NULL && (v[0] == 'a' || v[0] == 'A')) ? 1 : 0;
}

/* 背景叠加层：素材头里的坐标是"未裁剪大图"坐标系，要减掉背景裁剪起点 */
static void title_draw_overlays(Gfx *gfx, const FvpTitleProfile *prof)
{
    int li;

    if (title_ovl_loaded <= 0 || prof == NULL) {
        return;
    }
    if (getenv("FVP_DBG_TITLE") != NULL) {
        fprintf(stderr, "title-dbg: overlay draw order:");
        for (li = 0; li < prof->bg_overlay_count; ++li) {
            fprintf(stderr, " %s", prof->bg_overlay[li]);
        }
        fprintf(stderr, "\n");
    }
    for (li = 0; li < prof->bg_overlay_count && li < 4; ++li) {
        int ox = 0;
        int oy = 0;
        int tag;
        int slot;

        if (prof->bg_overlay[li][0] == '\0') {
            continue;
        }
        /* 槽号按脚本的 GraphLoad 编号（258=A/259=B/260=C/261=D），与装载一致。 */
        tag = fvp_titlebg_slot_tag_for_name(prof->bg_overlay[li]);
        slot = (tag >= 1 && tag <= 3) ? TITLE_OVL_SLOT + tag - 1
                                      : TITLE_OVL_SLOT + li;
        (void)gfx_image_offset(gfx, slot, &ox, &oy);
        if (title_ovl_additive()) {
            (void)gfx_draw_image_add(gfx, slot, ox - prof->bg_src_x,
                                     oy - prof->bg_src_y);
        } else {
            (void)gfx_draw_image_at(gfx, slot, ox - prof->bg_src_x,
                                    oy - prof->bg_src_y);
        }
    }
}

static void title_draw_overlay(Gfx *gfx, const FvpTitleMenu *m,
                               const FvpTitleProfile *prof, int hover)
{
#ifdef FVP_STUB_GFX
    (void)gfx;
    (void)m;
    (void)prof;
    (void)hover;
#else
    int i;

    if (gfx == NULL || m == NULL) {
        return;
    }
    /* 背景 / logo / 版权行与"菜单用贴图还是文字"无关：先铺背景和 logo，
     * 菜单项画完后再压版权行。位置都取自素材头里的 x/y。 */
    {
        int bg_on_top = (prof != NULL) ? prof->bg_on_top : 0;

        /* 叠放顺序由脚本的 PrimSetZ 决定（ref/title-scene.json 的 layer_z）。
         * 五彩斑斓 A=1000 在最上 → 先画叠加层 D→C→B，再画背景 A；
         * 星空背景在下 → 先背景后叠加层。
         *
         * 走仿射层动画时（五彩），`title_draw_bg()` 已经把**背景 + 三个叠加层**
         * 整组画完；这时**必须跳过静态叠加层**，否则叠加层会被画两遍：用户实测
         * 的「风车后面多出一道黑色柱状剪影」就是静态那份 B 没动、叠在动的那份
         * 后面。静态路径（动画关）行为完全不变。 */
        /* 诊断：FVP_TITLE_BG_ORDER="D,C,B,A" 时按给定顺序画四层（A=底图，
         * B/C/D=叠加层），只用于比较"脚本 z 顺序"与默认顺序的像素差；
         * 不设该环境变量时行为与之前完全一致。 */
        if (getenv("FVP_TITLE_BG_ORDER") != NULL && prof != NULL) {
            const char *ord = getenv("FVP_TITLE_BG_ORDER");
            int k;

            for (k = 0; ord[k] != '\0'; ++k) {
                int slot = -1;

                switch (ord[k]) {
                case 'A':
                case 'a':
                    slot = TITLE_BG_SLOT;
                    break;
                case 'B':
                case 'b':
                    slot = TITLE_OVL_SLOT;       /* title_bg1_B 装进 0xFF3 */
                    break;
                case 'C':
                case 'c':
                    slot = TITLE_OVL_SLOT + 1;   /* title_bg1_C → 0xFF4 */
                    break;
                case 'D':
                case 'd':
                    slot = TITLE_OVL_SLOT + 2;   /* title_bg1_D → 0xFF5 */
                    break;
                case ',':
                case ' ':
                    continue;
                default:
                    continue;
                }
                if (slot == TITLE_BG_SLOT) {
                    int bsw = 0;
                    int bsh = 0;

                    if (gfx_image_size(gfx, slot, &bsw, &bsh) &&
                        (bsw != prof->client_w || bsh != prof->client_h)) {
                        (void)gfx_draw_image_cropped(gfx, slot, 0, 0,
                                                      prof->bg_src_x,
                                                      prof->bg_src_y,
                                                      prof->client_w,
                                                      prof->client_h);
                    } else {
                        (void)gfx_draw_image_at(gfx, slot, 0, 0);
                    }
                } else {
                    int ox = 0;
                    int oy = 0;
                    int bsw = 0;
                    int bsh = 0;

                    (void)gfx_image_offset(gfx, slot, &ox, &oy);
                    (void)gfx_image_size(gfx, slot, &bsw, &bsh);
                    if (bsw > 0) {
                        if (title_ovl_additive()) {
                            (void)gfx_draw_image_add(gfx, slot,
                                                     ox - prof->bg_src_x,
                                                     oy - prof->bg_src_y);
                        } else {
                            (void)gfx_draw_image_at(gfx, slot,
                                                    ox - prof->bg_src_x,
                                                    oy - prof->bg_src_y);
                        }
                    }
                }
            }
        } else if (!bg_on_top) {
            if (!title_draw_bg(gfx, prof)) {
                title_draw_overlays(gfx, prof);
            }
        } else {
            int animated = title_draw_bg(gfx, prof);

            if (!animated) {
                title_draw_overlays(gfx, prof);
            }
        }
    }
    if (title_logo_on && title_logo_alpha > 0) {
        int lx = 0;
        int ly = 0;

        (void)gfx_image_offset(gfx, TITLE_LOGO_SLOT, &lx, &ly);
        if (title_logo_alpha >= 255) {
            (void)gfx_draw_image_at(gfx, TITLE_LOGO_SLOT, lx, ly);
        } else {
            (void)gfx_draw_image_alpha(gfx, TITLE_LOGO_SLOT, lx, ly,
                                       title_logo_alpha);
        }
    }
    if (title_copy_on && title_copy_alpha > 0) {
        int cx = 0;
        int cy = 0;

        (void)gfx_image_offset(gfx, TITLE_COPY_SLOT, &cx, &cy);
        cx += title_copy_dx;
        if (title_copy_alpha >= 255) {
            (void)gfx_draw_image_at(gfx, TITLE_COPY_SLOT, cx, cy);
        } else {
            (void)gfx_draw_image_alpha(gfx, TITLE_COPY_SLOT, cx, cy,
                                       title_copy_alpha);
        }
    }
    if (title_textures_on) {
        for (i = 0; i < FVP_TITLE_ITEMS; ++i) {
            int ix = 0;
            int iy = 0;
            int ia = title_menu_alpha[i];
            int idy = title_menu_dy[i];

            if (prof == NULL || !prof->items[i].asset[0]) {
                continue;
            }
            if (ia <= 0) {
                continue;
            }
            /* 素材头里自带摆放坐标（原版就是这么放的）→ 优先用它；
             * 没有的话退回 profile 里按墨迹框反推的位置。 */
            if (!gfx_image_offset(gfx, TITLE_SLOT_BASE + i, &ix, &iy) ||
                (ix == 0 && iy == 0)) {
                if (!fvp_title_profile_image_pos(prof, i, &ix, &iy)) {
                    continue;
                }
            }
            iy += idy;
            if (i == hover) {
                int gw = 0;
                int gh = 0;

                /* 发光层：整行光带，横向铺满、竖向对准这一项的墨迹中心 */
                if (gfx_image_size(gfx, TITLE_SLOT_BASE + 8 + i, &gw,
                                   &gh) &&
                    gh > 0) {
                    int gy = prof->items[i].ink_y0 -
                                 (gh - (prof->items[i].ink_y1 -
                                        prof->items[i].ink_y0)) /
                                     2;

                    if (ia >= 255) {
                        (void)gfx_draw_image_at(gfx, TITLE_SLOT_BASE + 8 + i,
                                                (prof->client_w - gw) / 2,
                                                gy);
                    } else {
                        (void)gfx_draw_image_alpha(
                            gfx, TITLE_SLOT_BASE + 8 + i,
                            (prof->client_w - gw) / 2, gy, ia);
                    }
                }
            }
            /* hover 时换画高亮态贴图（素材头自带坐标，和常态同一左上角）。 */
            {
                int hv_w = 0;
                int hv_h = 0;

                if (i == hover &&
                    gfx_image_size(gfx, TITLE_HOVER_SLOT_BASE + i, &hv_w,
                                   &hv_h) &&
                    hv_w > 0) {
                    int hx = ix;
                    int hy = iy;

                    (void)gfx_image_offset(gfx, TITLE_HOVER_SLOT_BASE + i, &hx,
                                           &hy);
                    hy += idy;
                    if (ia >= 255) {
                        (void)gfx_draw_image_at(gfx, TITLE_HOVER_SLOT_BASE + i,
                                                hx, hy);
                    } else {
                        (void)gfx_draw_image_alpha(gfx,
                                                   TITLE_HOVER_SLOT_BASE + i,
                                                   hx, hy, ia);
                    }
                } else if (ia >= 255) {
                    (void)gfx_draw_image_at(gfx, TITLE_SLOT_BASE + i, ix, iy);
                } else {
                    (void)gfx_draw_image_alpha(gfx, TITLE_SLOT_BASE + i, ix, iy,
                                               ia);
                }
            }
        }
        return;
    }
    for (i = 0; i < FVP_TITLE_ITEMS; ++i) {
        int x0 = 0, y0 = 0, x1 = 0, y1 = 0;
        int hovered = (i == hover);
        int ia = title_menu_alpha[i];
        int idy = title_menu_dy[i];
        int px;
        const char *label;
        int r = hovered ? 255 : 235;
        int gr = hovered ? 250 : 235;
        int b = hovered ? 255 : 240;

        if (prof != NULL) {
            /* 用 profile 里实测的基色；hover 用同色相提亮一点（原版的
             * hover 具体样式还没实测，这里只做"能看出选中"的近似）。 */
            int k = hovered ? 130 : 100;

            r = (prof->menu_color[0] * k) / 100;
            gr = (prof->menu_color[1] * k) / 100;
            b = (prof->menu_color[2] * k) / 100;
        }
        if (!m->enabled[i]) {
            r /= 2;
            gr /= 2;
            b /= 2; /* 不可用项压暗（例如没存档时的 Continue） */
        }
        if (r > 255) {
            r = 255;
        }
        if (gr > 255) {
            gr = 255;
        }
        if (b > 255) {
            b = 255;
        }
        if (prof != NULL) {
            if (!fvp_title_profile_ink_rect(prof, i, &x0, &y0, &x1, &y1)) {
                continue;
            }
            label = prof->items[i].label;
            /* 墨迹高 ≈ 字号 * 3/4 → 反推字号（iroseka 42→56、hoshimemo 34→45） */
            px = (y1 - y0 + 1) * 4 / 3;
            if (px < 8) {
                px = 8;
            }
        } else {
            if (!fvp_title_item_rect(m, i, title_measure, gfx, &x0, &y0, &x1,
                                     &y1)) {
                continue;
            }
            label = fvp_title_label(i);
            px = m->font_px;
        }
        {
            if (title_ui_font != NULL) {
                int fs = gfx_font_pixel_size(title_ui_font);

                if (fs > 0) {
                    px = fs;
                }
            }
            int tw = (title_ui_font != NULL)
                         ? gfx_text_width_font(gfx, title_ui_font, label, px)
                         : gfx_text_width(gfx, label, px);
            int dx = x0;

            /* 按 profile 的对齐方式落笔：右对齐贴到实测的墨迹右边界，
             * 居中则以实测墨迹中心为准（字体不同宽度必然不同，但对齐
             * 基准必须一致）。 */
            if (tw > 0 && prof != NULL) {
                if (prof->align == FVP_TITLE_ALIGN_RIGHT) {
                    dx = x1 - tw + 1;
                } else {
                    dx = (x0 + x1) / 2 - tw / 2;
                }
            }
            if (ia <= 0) {
                continue;
            }
            if (title_ui_font != NULL) {
                (void)gfx_draw_text_line_font(gfx, title_ui_font, label, dx,
                                              y0 + idy, px, r, gr, b, ia);
            } else {
                (void)gfx_draw_text_line(gfx, label, dx, y0 + idy, px, r, gr,
                                         b, ia);
            }
        }
    }
    /* 版权行压在最上面（原版在屏幕底部） */

#endif
}

static int title_textures_on;

/* 数一下 <game_dir>\save 里有几个存档槽（sNNN.bin）。
 * 标题菜单的 Continue 就靠它决定能不能点。 */
/* 扫描 <game_dir>\save\sNNN.bin，把每个槽读成一条列表记录（只读）。
 * 返回读到的条数。目录枚举在平台层做，savelist.c 只吃"一个槽文件路径"。 */

/* 进入"部分恢复"视图：只还原存档里记录的画面与台词，不恢复任何游戏状态。
 * 这是 ② Load(40) 的诚实中间态，日志明确写 partial。 */

/* 进入"部分恢复"视图：只还原存档里记录的画面与台词，不恢复任何游戏状态。
 * 这是 ② Load(40) 的诚实中间态，日志明确写 partial。 */
static void enter_load_view(int slot_index, const FvpSaveList *list,
                            int *active, int *slot_out, char *graph_out,
                            size_t graph_cap, char *line_out, size_t line_cap)
{
    const FvpSaveEntry *it;

    if (list == NULL || slot_index < 0 || slot_index >= list->count) {
        return;
    }
    it = &list->items[slot_index];
    *active = 1;
    *slot_out = it->slot;
    snprintf(graph_out, graph_cap, "%s", it->graph);
    snprintf(line_out, line_cap, "%s", it->line);
    fvp_logf("load: partial restore slot=%d graph='%s' line='%s' "
             "(visual+text only, game state NOT restored)",
             it->slot, it->graph, it->line);
}

static int title_scan_saves(FvpSaveList *list, const wchar_t *game_dir,
                            const char *game_dir_u8, FvpEncoding enc)
{
    wchar_t pattern[PATH_CAP];
    WIN32_FIND_DATAW fd;
    HANDLE h;
    int n = 0;

    fvp_savelist_init(list);
    if (game_dir == NULL || game_dir[0] == L'\0' || game_dir_u8 == NULL) {
        return 0;
    }
    if (!path_join_w(pattern, PATH_CAP, game_dir, L"save\\s*.bin")) {
        return 0;
    }
    h = FindFirstFileW(pattern, &fd);
    if (h == INVALID_HANDLE_VALUE) {
        return 0;
    }
    do {
        wchar_t wpath[PATH_CAP];
        int slot = -1;
        FILE *sf;
        long fsz;
        unsigned char *sbuf;

        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) {
            continue;
        }
        if (fd.cFileName[0] != L's' ||
            swscanf(fd.cFileName, L"s%d.bin", &slot) != 1) {
            continue;
        }
        if (slot < 0 || slot > 999) {
            continue;
        }
        /* Windows 下 CJK 路径只能走宽字符 API，所以这里自己读字节，
         * 再交给 savelist 的 add_slot_bytes()。 */
        if (!path_join_w(wpath, PATH_CAP, game_dir,
                         L"save") ||
            wcslen(wpath) + wcslen(fd.cFileName) + 2 > PATH_CAP) {
            continue;
        }
        wcscat(wpath, L"\\");
        wcscat(wpath, fd.cFileName);
        sf = _wfopen(wpath, L"rb");
        if (sf == NULL) {
            continue;
        }
        if (fseek(sf, 0, SEEK_END) != 0 || (fsz = ftell(sf)) <= 0 ||
            fseek(sf, 0, SEEK_SET) != 0) {
            fclose(sf);
            continue;
        }
        sbuf = (unsigned char *)malloc((size_t)fsz);
        if (sbuf == NULL) {
            fclose(sf);
            continue;
        }
        if (fread(sbuf, 1, (size_t)fsz, sf) != (size_t)fsz) {
            free(sbuf);
            fclose(sf);
            continue;
        }
        fclose(sf);
        if (fvp_savelist_add_slot_bytes(list, sbuf, (size_t)fsz, slot, enc)) {
            n += 1;
        }
        free(sbuf);
        if (list->count >= FVP_SAVELIST_MAX) {
            break;
        }
    } while (FindNextFileW(h, &fd));
    FindClose(h);
    return n;
}

static int title_count_save_slots(const wchar_t *game_dir)
{
    wchar_t pattern[PATH_CAP];
    WIN32_FIND_DATAW fd;
    HANDLE h;
    int n = 0;

    if (game_dir == NULL || game_dir[0] == L'\0') {
        return 0;
    }
    if (!path_join_w(pattern, PATH_CAP, game_dir, L"save\\s*.bin")) {
        return 0;
    }
    h = FindFirstFileW(pattern, &fd);
    if (h == INVALID_HANDLE_VALUE) {
        return 0;
    }
    do {
        const wchar_t *nm = fd.cFileName;

        /* sNNN.bin（s + 3 位数字 + .bin）；save.bin 不算槽 */
        if ((fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) == 0 &&
            nm[0] == L's' && nm[1] >= L'0' && nm[1] <= L'9' &&
            nm[2] >= L'0' && nm[2] <= L'9' && nm[3] >= L'0' && nm[3] <= L'9' &&
            wcscmp(nm + 4, L".bin") == 0) {
            n += 1;
            if (n >= 999) {
                break;
            }
        }
    } while (FindNextFileW(h, &fd));
    FindClose(h);
    return n;
}

/* ------------------------------------------------------------------ */
/* 引擎侧标题菜单：把 profile 里的贴图装进图形槽，并绑成图元              */
/* ------------------------------------------------------------------ */


/* 标题菜单把 5 张贴图绑在 TITLE_PRIM_BASE+0..FVP_TITLE_ITEMS-1 上（见
 * title_load_textures）。脚本一旦启动，这些图元就该清零 —— 否则标题贴图会
 * 跟着高号图元残留在正文里。 */
static void title_release_prims(Gfx *gfx)
{
    int i;

    if (gfx == NULL) {
        return;
    }
    for (i = 0; i < FVP_TITLE_ITEMS; ++i) {
        (void)gfx_set_prim(gfx, TITLE_PRIM_BASE + i, GFX_F_DRAW, 0);
    }
}

/* 返回成功装上的贴图数量。每装上一张就把图元 i+1 绑成 type 4 sprite：
 * graph = 槽、x/y = profile 给的贴图位置、draw = 1。 */
static int title_load_textures(Gfx *gfx, const FvpTitleProfile *prof)
{
#ifdef FVP_STUB_GFX
    (void)gfx;
    (void)prof;
    return 0;
#else
    int i;
    int loaded = 0;
    int glow_loaded = 0;

    if (gfx == NULL || prof == NULL) {
        return 0;
    }
    if (getenv("FVP_DBG_TITLE") != NULL) {
        int k;
        int with_asset = 0;

        for (k = 0; k < FVP_TITLE_ITEMS; ++k) {
            if (prof->items[k].asset[0] != '\0') {
                with_asset += 1;
            }
        }
        fprintf(stderr,
                "title-dbg: game=%s items_with_asset=%d align=%d\n",
                prof->game != NULL ? prof->game : "(null)", with_asset,
                (int)prof->align);
    }
    for (i = 0; i < FVP_TITLE_ITEMS; ++i) {
        const FvpTitleItemDef *d = &prof->items[i];
        int slot = TITLE_SLOT_BASE + i;
        int x = 0;
        int y = 0;
        int prim = TITLE_PRIM_BASE + i;

        if (d->asset[0] == '\0') {
            continue;
        }
        if (gfx_graph_load(gfx, slot, d->asset) != 0) {
            fvp_logf("title: texture '%s' failed to load (slot 0x%X)",
                     d->asset, slot);
            continue;
        }
        if (!fvp_title_profile_image_pos(prof, i, &x, &y)) {
            continue;
        }
        (void)gfx_set_prim(gfx, prim, GFX_F_TYPE, 4);
        (void)gfx_set_prim(gfx, prim, GFX_F_GRAPH, slot);
        (void)gfx_set_prim(gfx, prim, GFX_F_X, x);
        (void)gfx_set_prim(gfx, prim, GFX_F_Y, y);
        (void)gfx_set_prim(gfx, prim, GFX_F_DRAW, 1);
        (void)gfx_set_prim(gfx, prim, GFX_F_ALPHA, 255);
        loaded += 1;
    }
    /* 发光层（星空的记忆是 title_*_ray 那种整行光带）：装进 0xF08+i，
     * hover 时垫在文字下面。 */
    for (i = 0; i < FVP_TITLE_ITEMS; ++i) {
        const FvpTitleItemDef *d = &prof->items[i];

        if (d->asset_glow[0] == '\0') {
            continue;
        }
        if (gfx_graph_load(gfx, TITLE_SLOT_BASE + 8 + i, d->asset_glow) ==
            0) {
            glow_loaded += 1;
        }
    }
    if (glow_loaded > 0) {
        fvp_logf("title: %d glow texture(s) loaded (slots 0x%X..0x%X)",
                 glow_loaded, TITLE_SLOT_BASE + 8,
                 TITLE_SLOT_BASE + 7 + FVP_TITLE_ITEMS);
    }
    if (prof->bg_asset[0] != '\0' && !title_bg_disabled) {
        if (gfx_graph_load(gfx, TITLE_BG_SLOT, prof->bg_asset) == 0) {
            title_bg_on = 1;
            fvp_logf("title: background '%s' loaded (slot 0x%X)",
                     prof->bg_asset, TITLE_BG_SLOT);
        } else {
            fvp_logf("title: background '%s' failed to load",
                     prof->bg_asset);
        }
    }
    if (!title_bg_disabled) {
        int li;

        for (li = 0; li < prof->bg_overlay_count && li < 4; ++li) {
            int tag;
            int slot;

            if (prof->bg_overlay[li][0] == '\0') {
                continue;
            }
            /* 槽号按脚本的 GraphLoad 编号（258=A / 259=B / 260=C / 261=D），
             * 不按"显示顺序"；见 fvp_titlebg_slot_tag_for_name 的注释。 */
            tag = fvp_titlebg_slot_tag_for_name(prof->bg_overlay[li]);
            slot = (tag >= 1 && tag <= 3) ? TITLE_OVL_SLOT + tag - 1
                                          : TITLE_OVL_SLOT + li;
            if (gfx_graph_load(gfx, slot, prof->bg_overlay[li]) == 0) {
                title_ovl_loaded += 1;
                fvp_logf("title: bg overlay '%s' loaded (slot 0x%X)",
                         prof->bg_overlay[li], slot);
            }
        }
    }
    if (prof->logo_asset[0] != '\0') {
        if (gfx_graph_load(gfx, TITLE_LOGO_SLOT, prof->logo_asset) ==
            0) {
            title_logo_on = 1;
            fvp_logf("title: logo '%s' loaded (slot 0x%X)",
                     prof->logo_asset, TITLE_LOGO_SLOT);
        }
    }
    if (prof->copyright_asset[0] != '\0') {
        if (gfx_graph_load(gfx, TITLE_COPY_SLOT,
                           prof->copyright_asset) == 0) {
            title_copy_on = 1;
            fvp_logf("title: copyright '%s' loaded (slot 0x%X)",
                     prof->copyright_asset, TITLE_COPY_SLOT);
        }
    }
    /* hover/选中态贴图：五彩斑斓每项有一张高亮图（`title_<item>1`），hover 时
     * 换画它；星空走发光层（asset_hover 为空串）。 */
    for (i = 0; i < FVP_TITLE_ITEMS; ++i) {
        const FvpTitleItemDef *d2 = &prof->items[i];

        if (d2->asset_hover[0] == '\0') {
            continue;
        }
        if (gfx_graph_load(gfx, TITLE_HOVER_SLOT_BASE + i,
                           d2->asset_hover) == 0) {
            fvp_logf("title: hover texture '%s' loaded (slot 0x%X)",
                     d2->asset_hover, TITLE_HOVER_SLOT_BASE + i);
        } else {
            fvp_logf("title: hover texture '%s' failed (slot 0x%X)",
                     d2->asset_hover, TITLE_HOVER_SLOT_BASE + i);
        }
    }
    return loaded;
#endif
}

/* ------------------------------------------------------------------ */
/* WinMain                                                             */
/* ------------------------------------------------------------------ */

int WINAPI WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmdline, int show)
{
    Options opts;
    int argc = 0;
    wchar_t **argv = NULL;
    wchar_t script_path[PATH_CAP];
    wchar_t game_dir[PATH_CAP];
    wchar_t exe_dir[PATH_CAP];
    wchar_t log_path[PATH_CAP];
    wchar_t title_game[PATH_CAP];
    char script_a[PATH_CAP * 3];
    char game_u8[PATH_CAP * 3];
    char u8[PATH_CAP * 3];
    FvpHcb hcb;
    FvpVM vm;
    Snd *snd = NULL;
    FvpAudio *audio = NULL;
    Gfx *gfx = NULL;
#if !defined(FVP_STUB_GFX)
    GfxArchiveHost *archive_host = NULL;
    GfxFont *fonts[FONT_MAX];
    int nfonts_loaded = 0;
#endif
    FvpWin32Window win;
    int parsed;
    int script_ok;
    int win_w = 1280;
    int win_h = 720;
    char err[512];
    int exit_code = 0;
    double t_load;
    double t_start = 0.0; /* 帧循环起点（--shot-at 用） */
    double t_ready;
    double t_first_frame = 0.0;
    int have_first_frame = 0;
    FvpEncoding save_enc; /* 存档字符串用哪种编码写（默认跟随脚本） */

    uint64_t text_logged = 0;
    int frame = 0;
    int fps = 0;
    int fps_frames = 0;
    double fps_t0 = 0.0;
    double last_frame_time = 0.0;
    double next_frame = 0.0;
    double text_hold_until = 0.0;
    int click_armed = 0;
    double click_armed_at = 0.0;
    uint64_t click_hold_until = 0; /* --click-hold-steps：掩码保持到该步 */
    int shot_text_count = 0;   /* --shot-on-text 计数 */
    int last_ntext = 0;
    int shot_quit = 0;


    double last_auto_click = 0.0;
    int click_flash = 0;
    int exit_auto = 0;
    double last_preview_at = 0.0;
    int preview_seq = 0;
    int exit_script = 0;
    FvpTitleMenu title;
    int title_active = 0;
    /* 外壳模型（第 438 轮）：点了标题项后，要在接下来若干帧里把"选中位"喂给脚本。
     * 依据：脚本没有菜单 API（TitleMenu(141) 在 0x437950 就是 `ret $0x4`），
     * 它靠输入位判断选中（`0x59C5A..0x59C65` 的 test(2) / test(8)），
     * 实测只有 bit2(0x4) / bit8(0x100) 能让标题进入"选中项 1 → 剧情"
     * （tests/verify_title_advance.py）。原版是引擎 UI 派发层按命中项给不同的位，
     * 目前我们只知道项 1 的位，故只映射 New Game。 */
    uint64_t title_confirm_until = 0;
    int title_picked = -1;
    int title_hover = -1;
    const FvpTitleProfile *title_profile = NULL;
    int title_textures = 0;
    FvpSaveList save_list;
    int save_list_active = 0;
    int save_hover = -1;
    int debug_requests_sent = 0;
    wchar_t save_dir[PATH_CAP];
    int save_writes = 0;
    int load_requests = 0;
    FvpOpenSeq opening;
    GfxFont *title_font = NULL;
    int opening_active = 0;
    int opening_layers_loaded = 0;
    double opening_started_at = 0.0;
    int shot_taken = 0;
    int scene_dumped = 0;
    int shot_seq = 0;
    double shot_next_ms = 0.0;
    int save_preview_ok = 0;
    int load_view_active = 0;      /* 部分恢复视图（仅画面+文本） */
    FvpGameMenu gmenu;             /* 游戏内菜单（引擎侧 UI） */
    int menu_auto_armed = 0;
    int menu_option_panel = 0;
    double menu_t0 = 0.0;
    int load_view_slot = -1;
    char load_view_graph[64];
    char load_view_line[512];
    int title_fade_active = 0;  /* New Game 后的白场过渡中 */
    double title_fade_elapsed = 0.0;
    int title_fade_started_vm = 0;
    int title_done = 0;         /* 标题菜单的 New Game 已被消费：不再浮回来 */
    char save_preview_name[64];
    double opening_ms = 0.0;
    double title_shown_at = 0.0;
    double last_report = 0.0;
    PerfStats perf;
    PerfStats wperf; /* 本周期 5 s 窗口内的统计（周期报告用，见 perf_clear） */
    unsigned long long steps_at_report = 0;
    double run_started = 0.0;
    int verbose;

    (void)prev;
    (void)cmdline;
    (void)show;

    trace_init();
    trace_mark("before timing/dpi");
    QueryPerformanceFrequency(&g_qpc_freq);
    g_start_time = now_sec();
    set_dpi_awareness();
    trace_mark("dpi awareness set");
    /* Needed for SHBrowseForFolder (double-click folder picker). */
    (void)CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);
    trace_mark("com initialized (STA)");

    defaults(&opts);
    argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    trace_mark("command line split");
    if (argv == NULL) {
        MessageBoxW(NULL, L"CommandLineToArgvW failed", L"fvp.exe",
                    MB_OK | MB_ICONERROR);
        return 2;
    }

    if (!exe_dir_w(exe_dir, PATH_CAP)) {
        wcscpy(exe_dir, L".");
    }
    /* Open the default log before parsing so option errors are recorded; a
     * --log option re-opens it below. */
    if (!path_join_w(log_path, PATH_CAP, exe_dir, L"fvp-win32.log")) {
        wcscpy(log_path, L"fvp-win32.log");
    }
    if (!fvp_log_open(log_path)) {
        wchar_t tmp[PATH_CAP];
        DWORD n = GetTempPathW((DWORD)PATH_CAP, tmp);
        if (n > 0 && n < (DWORD)PATH_CAP &&
            path_join_w(log_path, PATH_CAP, tmp, L"fvp-win32.log")) {
            fvp_log_open(log_path);
        }
    }
    fvp_logf("fvp win32 shell %s starting (pid %lu)", FVP_WIN32_VERSION,
             (unsigned long)GetCurrentProcessId());

    parsed = parse_args(argc, argv, &opts);

    /* --input-script：按 VM 步号覆盖输入（与 headless 同格式）。 */
    struct { uint64_t step; int mask; int key; } in_scr[4096];
    int in_scr_n = 0;
    int in_scr_idx = -1;

    if (opts.input_script_path != NULL) {
        FILE *cf = _wfopen(opts.input_script_path, L"rb");

        if (cf != NULL) {
            char line[256];

            while (fgets(line, (int)sizeof line, cf) != NULL && in_scr_n < 4096) {
                unsigned long long st = 0;
                unsigned mk = 0;
                unsigned kk = 0;
                int have_key = (strstr(line, "key=") != NULL);

                if (sscanf(line, "step=%llu mask=0x%x key=0x%x", &st, &mk, &kk) >= 2 ||
                    sscanf(line, "step=%llu mask=%u key=%u", &st, &mk, &kk) >= 2) {
                    in_scr[in_scr_n].step = (uint64_t)st;
                    in_scr[in_scr_n].mask = (int)mk;
                    in_scr[in_scr_n].key = have_key ? (int)kk : -1;
                    in_scr_n += 1;
                }
            }
            fclose(cf);
        {
            char u8p[PATH_CAP * 3];

            fvp_logf("input-script: %s, %d entr%s",
                     w2u(opts.input_script_path, u8p, sizeof(u8p)), in_scr_n,
                     in_scr_n == 1 ? "y" : "ies");
        }
        } else {
            fvp_logf("input-script: cannot read %ls", opts.input_script_path);
        }
    }
    if (parsed != 0) {
        if (parsed == 2) {
            show_info(L"fvp.exe",
                      L"参数错误。\n请运行 fvp.exe --help 查看用法。");
        }
        fvp_log_close();
        LocalFree(argv);
        return parsed == 1 ? 0 : 2;
    }
    verbose = opts.verbose;
    /* 标题菜单：有该作品的 profile 就套用（iroseka 右对齐 / hoshimemo 居中），否则用通用默认。 */
    fvp_title_init(&title);
    title_active = opts.title_menu;
    if (title_active) {
        {
            char hint_u8[PATH_CAP * 4];

            if (wide_to_utf8(opts.game_dir, hint_u8, sizeof(hint_u8))) {
                title_profile = fvp_title_profile_find(hint_u8);
            }
            if (title_profile == NULL &&
                wide_to_utf8(opts.script, hint_u8, sizeof(hint_u8))) {
                title_profile = fvp_title_profile_find(hint_u8);
            }
        }
        {
            int slots = title_count_save_slots(opts.game_dir);

            title.enabled[FVP_TITLE_CONTINUE] = slots > 0 ? 1 : 0;
            fvp_logf("title: continue %s (%d slot(s) under save/)",
                     slots > 0 ? "enabled" : "disabled", slots);
            /* Continue 的列表：把每个槽读成一条记录（只读） */
            fvp_savelist_init(&save_list);
        }
        if (title_profile != NULL) {
            fvp_title_apply_profile(&title, title_profile);
            title.enabled[FVP_TITLE_CONTINUE] =
                title_count_save_slots(opts.game_dir) > 0 ? 1 : 0;
            if (opts.title_hover_seed >= 0 &&
                opts.title_hover_seed < FVP_TITLE_ITEMS) {
                title_hover = opts.title_hover_seed;
                title.hover = title_hover;
            }
            fvp_logf("title: profile '%s' (align=%s, pitch=%d, top=%d)",
                     title_profile->game,
                     title_profile->align == FVP_TITLE_ALIGN_CENTER
                         ? "centre" : "right",
                     title_profile->pitch, title_profile->ink_top0);
        } else {
            fvp_logf("title: no per-title profile, using generic layout");
        }
    }

    /* --opening 打开标题时顺带跑脚本里的进场动画（--title-anim 显式指定优先）。 */
    if (opts.title_anim < 0) {
        opts.title_anim = opts.opening ? 1 : 0;
    }
    /* 开场序列（--opening）：白底 + FAVORITE logo 六层，时间轴来自脚本
     * （见 src/openseq.h / openinganim.h，hcb 0x58096..0x584CB）。
     * 这里只置标志；游戏名字和素材载入要等 --game 目录转成 UTF-8 之后
     * （见下方 game_u8 就绪处），这样 --opening 单独跑也能认对标题。
     * 开场期间不画标题菜单（见帧循环里的 opening_active 判断）。 */
    if (opts.opening) {
        opening_active = 1;
        /* 开场的背景过渡：脚本在建标题场景时就先给 title_bg1_A..D 排了 25 s 的
         * 慢缩放+旋转（hcb 0x59143/0x5915A/0x59171/0x59188，都在开场调用
         * 0x591EC 之前），所以白底淡出时露出的背景是**正在动**的，而不是
         * 一张静止图。--opening 默认打开这条背景动画；显式 --title-bg-static
         * 可关掉（诊断/逐帧对比用）。 */
        if (!opts.title_bg_static) {
            opts.title_bg_anim = 1;
        }
        /* 真正的日志在素材载入之后打（这里 log 文件还没打开）。 */
    }
    /* 存档字符串编码：显式 --save-encoding 优先，否则跟随脚本编码。 */
    save_enc = (opts.enc_mode == ENC_GBK) ? FVP_ENC_GBK : FVP_ENC_CP932;
    if (wcscmp(opts.save_encoding, L"gbk") == 0) {
        save_enc = FVP_ENC_GBK;
    } else if (wcscmp(opts.save_encoding, L"cp932") == 0) {
        save_enc = FVP_ENC_CP932;
    } else if (opts.save_encoding[0] != L'\0') {
        fvp_logf("save: unknown --save-encoding '%ls' (use cp932|gbk), "
                 "following the script encoding instead",
                 opts.save_encoding);
    }

    if (opts.log_path[0] != L'\0') {
        fvp_log_close();
        if (!fvp_log_open(opts.log_path)) {
            show_error(L"fvp.exe", L"无法创建 --log 指定的日志文件。");
            LocalFree(argv);
            return 2;
        }
        fvp_logf("fvp win32 shell %s starting (pid %lu)", FVP_WIN32_VERSION,
                 (unsigned long)GetCurrentProcessId());
    }
    if (opts.console) {
        fvp_log_attach_console();
    }
    fvp_logf("args: argc=%d", argc);
    if (verbose) {
        int i;
        for (i = 0; i < argc; ++i) {
            fvp_logf("args[%d]=%s", i, w2u(argv[i], u8, sizeof(u8)));
        }
    }

    timeBeginPeriod(1);

    if (!opts.game_dir_set) {
        wchar_t found[PATH_CAP];
        if (find_game_dir_default(found, PATH_CAP)) {
            wcsncpy(opts.game_dir, found, PATH_CAP - 1);
            opts.game_dir_set = 1;
            fvp_logf("game dir auto-detected: %s",
                     w2u(found, u8, sizeof(u8)));
        } else if (pick_game_dir(found, PATH_CAP)) {
            wcsncpy(opts.game_dir, found, PATH_CAP - 1);
            opts.game_dir_set = 1;
            fvp_logf("game dir picked: %s", w2u(found, u8, sizeof(u8)));
        }
    }

    if (!resolve_paths(&opts, script_path, game_dir)) {
        show_error(L"fvp.exe", L"找不到可运行的 .hcb 脚本。\n"
                               L"请用 --game <游戏目录> 指定游戏目录。");
        fvp_log_close();
        timeEndPeriod(1);
        LocalFree(argv);
        return 2;
    }
    if (!wide_to_ansi(script_path, script_a, sizeof(script_a))) {
        show_error(L"fvp.exe", L"脚本路径无法转换为系统编码。");
        fvp_log_close();
        timeEndPeriod(1);
        LocalFree(argv);
        return 2;
    }
    if (!wide_to_utf8(game_dir, game_u8, sizeof(game_u8))) {
        show_error(L"fvp.exe", L"游戏目录路径无法转换为 UTF-8。");
        fvp_log_close();
        timeEndPeriod(1);
        LocalFree(argv);
        return 2;
    }
    /* 开场序列的游戏识别：per-title profile 的短名优先，没有 profile 时退回
     * --game 目录名（"Hoshimemo_HD" 之类）。 */
    if (opening_active) {
        const char *open_name = (title_profile != NULL) ? title_profile->game
                                                        : game_u8;

        fvp_openseq_init(&opening, fvp_openseq_game_from_name(open_name));
    }

    /* Continue 的存档列表：等 game_u8 就绪后再扫描（只读） */
    if (title_active) {
        FvpEncoding slenc = (opts.enc_mode == ENC_GBK)
                                ? FVP_ENC_GBK : FVP_ENC_CP932;

        if (wcscmp(opts.save_encoding, L"gbk") == 0) {
            slenc = FVP_ENC_GBK;
        }
        (void)title_scan_saves(&save_list, opts.game_dir, game_u8,
                               slenc);
        fvp_logf("save list: %d slot(s) readable", save_list.count);
        if (opts.load_slot >= 0) {
            int k;

            for (k = 0; k < save_list.count; ++k) {
                if (save_list.items[k].slot == opts.load_slot) {
                    save_list.selected = k;
                    save_hover = k;
                    save_list_active = 1;
                    enter_load_view(k, &save_list, &load_view_active,
                                    &load_view_slot, load_view_graph,
                                    sizeof(load_view_graph), load_view_line,
                                    sizeof(load_view_line));
                    break;
                }
            }
        }
        if (opts.preview_slot >= 0) {
            int k;

            for (k = 0; k < save_list.count; ++k) {
                if (save_list.items[k].slot == opts.preview_slot) {
                    save_list.selected = k;
                    save_hover = k;
                    save_list_active = 1;
                    fvp_logf("save list: preselect slot %d (preview)",
                             opts.preview_slot);
                    break;
                }
            }
        }
        if (save_list.count > 0) {
            char first[256];
            char last[256];

            fvp_savelist_row_text(&save_list, 0, first, sizeof(first));
            fvp_savelist_row_text(&save_list, save_list.count - 1, last,
                                  sizeof(last));
            fvp_logf("save list: first=%s", first);
            fvp_logf("save list: last=%s", last);
        }
        if (opts.title_save_list && save_list.count > 0) {
            save_list_active = 1;
        }
    }
    {
        /* 占位菜单：英文标签对应原版系统菜单里的 SAVE/LOAD/OPTION/TITLE/EXIT 图片，
         * 但排版（300 起、行距 64、文字）是我们自己的，**不是**原版坐标。
         * 原版：8 项 sys_* 环形菜单（图元 141..164，坐标在 HZC1 头里）+
         * 7 张 menu_*_mes 确认框（图元 94 + yes/no 95..98），见
         * ref/ingame-menu.json 与 tests/verify_ingame_menu.py。
         * 这里保留它只为在没有脚本菜单的情况下仍能点开/验证输入通路。 */
        static const char *const game_menu_labels[] = {
            "SAVE", "LOAD", "OPTION", "TITLE", "QUIT"
        };

        fvp_gamemenu_init(&gmenu, game_menu_labels, 5, 300, 64);
        fvp_gamemenu_layout(&gmenu, 1920, 240, 40);
    }
    fvp_logf("game dir: %s", w2u(game_dir, u8, sizeof(u8)));
    fvp_logf("script:   %s", w2u(script_path, u8, sizeof(u8)));

    /* ---------------- script + VM ---------------- */
    t_load = now_sec();
    memset(&hcb, 0, sizeof(hcb));
    script_ok = load_script(&hcb, script_a, opts.enc_mode, err, sizeof(err),
                            verbose);
    if (!script_ok) {
        wchar_t msg[1024];
        wchar_t werr[512];
        if (!utf8_to_wide(err, werr, 512)) {
            wcscpy(werr, L"(unknown error)");
        }
        msg[0] = L'\0';
        wcsncat(msg, L"脚本加载失败:\n", 1024 - 1);
        wcsncat(msg, script_path, 1024 - 1);
        wcsncat(msg, L"\n\n", 1024 - 1);
        wcsncat(msg, werr, 1024 - 1);
        show_error(L"fvp.exe", msg);
        fvp_log_close();
        timeEndPeriod(1);
        LocalFree(argv);
        return 3;
    }
    fvp_logf("script: loaded in %.1f ms (%u instrs, script_len=%u)",
             (now_sec() - t_load) * 1000.0, (unsigned)hcb.ninstr,
             (unsigned)hcb.script_len);

    memset(&vm, 0, sizeof(vm));
    fvp_vm_init(&vm, &hcb, 1);
    fvp_vm_set_stall_limit(&vm, (uint64_t)opts.stall_after);
    vm.timeline_on = opts.timeline;
    vm.threads_on = opts.threads;
    /* 语义开关：窗口默认仍是历史语义（保冻结基线），但至少要能打开 ——
     * 没有这三个开关时，窗口根本享受不到 --faithful-ops / --cmp-matrix 的修正，
     * 于是 ① 的 Motion*Test 等待环在窗口里永远出不来。 */
    vm.faithful_ops = opts.faithful_ops;
    vm.cmp_matrix = opts.cmp_matrix;
    vm.typed_bool = opts.typed_bool;
    vm.bool_type = opts.bool_type;
    /* 窗口默认按 exe 字节的帧/栈模型（0x44473D：sp = 标记槽 - A）。
     * --legacy-frames 切回 Python 参考实现口径，用来和 fvm 的冻结基线对齐。 */
    vm.legacy_frames = opts.legacy_frames;
    /* 游戏外壳默认按 exe 的 global 零初始化语义：没写过的 global 读出来是
     * null（type 0）。--legacy-frames 切回 Python 参考口径时保持 int 0，
     * 与 `bin/fvm.exe` 的冻结基线一致。实证：默认口径下窗口会多打一行
     * `[0] 0`（模板第一次判"新行"时把未赋值的 g226 当 int 0）。 */
    vm.null_unset = opts.null_unset || !opts.legacy_frames;
    vm.exe_polarity = opts.exe_polarity || !opts.legacy_frames;
    /* --key-mask：固定 InputGetState(34) 的返回值（诊断；0 = 不按任何键）。 */
    vm.key_mask = (int64_t)opts.key_mask;
    if (opts.key_mask != 0) {
        fvp_logf("input: key mask fixed to 0x%x (InputGetState)",
                 (unsigned)opts.key_mask);
    }
    if (opts.pctrace_path[0] != 0) {
        char pc_u8[PATH_CAP];

        if (wide_to_utf8(opts.pctrace_path, pc_u8, sizeof(pc_u8))) {
            vm.pctrace = fopen(pc_u8, "wb");
            if (vm.pctrace == NULL) {
                fvp_logf("pctrace: cannot write %s", pc_u8);
            } else {
                fvp_logf("pctrace: writing %s", pc_u8);
            }
        }
    }
    fvp_logf("semantics: faithful_ops=%d cmp_matrix=%d bool_type=%d",
             opts.faithful_ops, opts.cmp_matrix, opts.bool_type);
    fvp_logf("threads: coroutine slots %s", opts.threads ? "on" : "off (--no-threads)");
    if (opts.timeline) {
        fvp_logf("time: virtual clock enabled (advanced by frame dt)");
    }

    /* 全局存档 save/save.bin 里存的是设置 / flag / 已读文本位图，属于运行时状态，
     * 必须在脚本跑起来之前灌进 VM。只灌已确证的 type==2 整型（docs/save-format.md §7.1）。 */
    {
        char *save_path = fvp_save_find_file(game_u8);

        if (save_path == NULL) {
            fvp_logf("save: no save/save.bin under the game directory "
                     "(starting from defaults)");
        } else {
            FvpSaveBin sb;

            if (fvp_save_bin_load_file(&sb, save_path)) {
                FvpSaveGlobalsStats st;
                unsigned int tw = (unsigned int)sb.hdr[12] |
                                  ((unsigned int)sb.hdr[13] << 8) |
                                  ((unsigned int)sb.hdr[14] << 16) |
                                  ((unsigned int)sb.hdr[15] << 24);
                unsigned int th = (unsigned int)sb.hdr[16] |
                                  ((unsigned int)sb.hdr[17] << 8) |
                                  ((unsigned int)sb.hdr[18] << 16) |
                                  ((unsigned int)sb.hdr[19] << 24);
                int applied = fvp_save_globals_apply(&sb, vm.globals,
                                                     FVP_GLOBAL_COUNT, &st);
                int flag_bytes = fvp_save_flags_apply(&sb, vm.flags,
                                                     FVP_FLAG_BYTES);

                fvp_logf("save: %s -> %d/%d globals applied (%d int, "
                         "%d unknown type1, %d unset), %d flags bit(s) set, "
                         "thumb %ux%u, readmap %u bytes",
                         save_path, applied, st.total, st.ints, st.unknown,
                         st.unset, fvp_flag_count(vm.flags), tw, th,
                         FVP_SAVE_READMAP_SIZE);
                (void)flag_bytes;
                fvp_save_bin_free(&sb);
            } else {
                fvp_logf("save: %s is not a valid save.bin (ignored)",
                         save_path);
            }
            free(save_path);
        }
    }
    if (opts.title_menu) {
        /* 引擎侧标题菜单：先不启动脚本，等用户在菜单里选 New Game。 */
        fvp_logf("title: engine-side menu enabled (script starts on New Game)");
    } else {
        fvp_vm_start(&vm);
        title_release_prims(gfx);
        fvp_logf("vm: started at pc=0x%x (quiet text capture)",
                 hcb.main_start);
    }

    snd = snd_create(48000, 2);
    if (snd == NULL) {
        fvp_logf("audio: snd_create failed, running silent");
    }
    trace_mark("log opened + options parsed + script loaded + vm started");
    if (!opts.no_audio) {
        audio = fvp_audio_start(snd, 48000, 2, opts.audio_buffers,
                                opts.audio_frames, opts.tone_hz);
        if (audio == NULL) {
            fvp_logf("audio: output disabled (shell continues without sound)");
        }
    } else {
        fvp_logf("audio: disabled by --no-audio");
    }

    /* ---------------- renderer ---------------- */
#if defined(FVP_STUB_GFX)
    gfx = gfx_create(FVP_CANVAS_W, FVP_CANVAS_H, NULL);
    fvp_logf("gfx: canvas %dx%d (stub test pattern)",
             FVP_CANVAS_W, FVP_CANVAS_H);
#else
    {
        const GfxHost *host = NULL;
        archive_host = gfx_archive_host_create(game_u8);
        if (archive_host != NULL) {
            host = gfx_archive_host_iface(archive_host);
            fvp_logf("gfx: archive host ready for %s (%d images indexed)",
                     game_u8, gfx_archive_host_image_count(archive_host));
        } else {
            fvp_logf("gfx: archive host unavailable (textures disabled)");
        }
        gfx = gfx_create(FVP_CANVAS_W, FVP_CANVAS_H, host);
        fvp_logf("gfx: canvas %dx%d (src/gfx.c)", FVP_CANVAS_W, FVP_CANVAS_H);
        /* 纹理缓存上限：默认 512 MiB，--tex-cache-mb 0 = 不限制。 */
        gfx_tex_set_cap_bytes(gfx, (size_t)opts.tex_cache_mb * 1024u * 1024u);
        fvp_logf("gfx: texture cache cap %d MiB%s", opts.tex_cache_mb,
                 opts.tex_cache_mb == 0 ? " (unlimited)" : "");
        gfx_typewriter_set_enabled(gfx, opts.typewriter);
    gfx_set_text_fixed_layout(gfx, opts.text_fixed_layout);
    /* 第 9 层是「章节标题」（gfx.h 的层语义）。原版正文里它不是对话框文字，
     * 图元驱动路径会把它当普通文本画出来（表现为正文里多一行半透明小字）。
     * 只在实时路径隐藏；`--text-fixed-layout` 的冻结像素基线保持原样。 */
    if (!opts.text_fixed_layout) {
        gfx_text_set_hidden(gfx, 9, 1);
    }
    text_prim_dump_on = opts.dump_text_prims;
    text_prim_dump_t0 = 0.0;
    {
        int sn = system_menu_load(gfx);

        fvp_logf("system-menu: %d/8 assets loaded (prim 5000..5007)", sn);
        if (opts.system_menu) {
            system_menu_set_visible(gfx, 1);
            fvp_logf("system-menu: visible (--system-menu)");
        }
        {
            int qn = quick_bar_load(gfx);

            fvp_logf("quick-bar: %d/11 assets loaded (prim 5100..5110)", qn);
            if (opts.quick_bar) {
                quick_bar_set_visible(gfx, 1);
                fvp_logf("quick-bar: visible (--quick-bar)");
            }
        }
    }
    fvp_logf("gfx: text %s", opts.text_fixed_layout
                 ? "fixed layout (legacy)" : "prim-driven (original)");
        fvp_logf("gfx: typewriter %s", opts.typewriter ? "on" : "off");
        if (title_active) {
            title_bg_disabled = opts.title_no_bg;
            title_textures = title_load_textures(gfx, title_profile);
            if (opts.title_bg_anim) {
                title_bg_anim_on = 1;
                title_bg_div = (opts.title_bg_div >= 1 && opts.title_bg_div <= 8)
                                   ? opts.title_bg_div
                                   : 1;
                title_bg_game = fvp_titlebg_game_from_name(
                    title_profile != NULL ? title_profile->game : NULL);
                title_bg_t0 = now_sec();
                fvp_logf("title: bg zoom started (%s, %d ms; script "
                         "MotionMoveS2%s)",
                         title_bg_game == FVP_TITLEBG_GAME_HOSHIMEMO
                             ? "hoshimemo 2000->1000/40000"
                             : "iroseka 4 layers 1300..4000->800..900, "
                               "7.5..62.5deg->0/25000",
                         fvp_titlebg_total_ms(title_bg_game),
                         fvp_titlebg_uses_layers(title_bg_game)
                             ? "+MotionMoveR, path A/B"
                             : "");
            }
            title_textures_on = title_textures > 0;
            if (title_textures > 0) {
                fvp_logf("title: %d/%d menu textures loaded (slots 0x%X..0x%X)",
                         title_textures, FVP_TITLE_ITEMS, TITLE_SLOT_BASE,
                         TITLE_SLOT_BASE + FVP_TITLE_ITEMS - 1);
            } else if (title_profile != NULL) {
                fvp_logf("title: no usable texture, falling back to text");
            }
        }
        /* ---- 开场六层素材（--opening）----
         * 和标题素材分开载入：脚本里标题场景先建好、开场后跑，但 --opening
         * 单独跑（不开 --title-menu）也必须能看到 logo 动画。载入失败的层
         * 用 gfx_graph_load 的返回值统计；缺任何一层就整段跳过，避免画出
         * 半套画面。 */
        if (opening_active) {
            int i;
            int loaded = 0;

            for (i = 0; i < fvp_openseq_layer_count(); ++i) {
                if (gfx_graph_load(gfx, fvp_openseq_layer_slot(i),
                                   fvp_openseq_layer_name(i)) == 0) {
                    loaded += 1;
                }
            }
            if (loaded == fvp_openseq_layer_count()) {
                fvp_logf("opening: %d/%d layers loaded (script slots "
                         "250/252/254/255/256/257)", loaded,
                         fvp_openseq_layer_count());
                fvp_logf("opening: script timeline (%s, %d ms): alpha in "
                         "1200/1400, logo out 2500, bg out 3500, cut 100",
                         fvp_openseq_game_name(opening.game),
                         FVP_OPEN_TOTAL_MS);
                opening_layers_loaded = loaded;
                opening_started_at = now_sec();
            } else {
                fvp_logf("opening: only %d/%d layers loaded, skipping",
                         loaded, fvp_openseq_layer_count());
                opening_active = 0;
                title_active = opts.title_menu ? 1 : 0;
            }
        }
        {
            /* 缺字回退：图集里没有的码点（汉化文本等）用 GDI 现场栅格化。
             * 两条实现的路数不同（见 win32_gdi_text.h）：
             *   默认 = 抗锯齿（TextOutW + 32bpp DIB，灰度覆盖率）
             *   --glyph-original = 原版同协议（cp932 + GGO_BITMAP，1bpp 二值）
             * 原版同协议的参数是从 exe 里静态提取出来的，见
             * ref/exe-gdi-params.json 与 docs/original-verification.md §8。 */
            static const GfxGlyphFallback gdi_antialiased = {
                win32_gdi_text_mask, win32_gdi_text_advance
            };
            static const GfxGlyphFallback gdi_cp932 = {
                win32_gdi_text_mask_cp932, win32_gdi_text_advance_cp932
            };

            if (opts.glyph_original) {
                gfx_set_glyph_fallback(gfx, &gdi_cp932);
                fvp_logf("gfx: glyph fallback = original GDI protocol "
                         "(SHIFTJIS/GGO_BITMAP, face=%s)",
                         win32_gdi_text_default_face());
            } else {
                gfx_set_glyph_fallback(gfx, &gdi_antialiased);
            }
        }
        nfonts_loaded = load_fonts(gfx, &opts, exe_dir, fonts);
        fvp_logf("gfx: %d font atlas(es) registered", nfonts_loaded);
        if (opts.title_font[0] != L'\0') {
            char tf[PATH_CAP * 3];

            if (wide_to_ansi(opts.title_font, tf, sizeof(tf))) {
                title_font = gfx_font_load(tf);
                if (title_font != NULL) {
                    title_ui_font = title_font;
                    fvp_logf("title: font '%s' size=%d glyphs=%d", tf,
                             gfx_font_pixel_size(title_font),
                             gfx_font_glyph_count(title_font));
                } else {
                    fvp_logf("title: font load failed: %s", tf);
                }
            }
        }
        /* 把实际加载的字集名字注册进 VM 的字体表（TextFontCount/Name/Set/Get
         * 114..117）。名字按像素尺寸给（gfx-font-32 / -34 / -56），因为外层文件
         * 就叫 gfx-font-<size>.bin；原版的字体名来自 exe 注册表，我们没有那份表。 */
        {
            int fi;

            for (fi = 0; fi < nfonts_loaded; ++fi) {
                char fname[48];

                snprintf(fname, sizeof fname, "gfx-font-%d",
                         gfx_font_pixel_size(fonts[fi]));
                (void)fvp_vm_font_register(&vm, fname);
            }
        }
        fvp_logf("gfx: text bridge %s (temporary until the syscall layer "
                 "feeds gfx)",
                 opts.feed_text ? "ON" : "OFF");
    }
#endif
    if (gfx == NULL) {
        show_error(L"fvp.exe", L"渲染层 gfx_create 失败。");
        fvp_audio_stop(audio);
        snd_destroy(snd);
        fvp_vm_free(&vm);
        fvp_hcb_free(&hcb);
        fvp_log_close();
        timeEndPeriod(1);
        LocalFree(argv);
        return 4;
    }

#if !defined(FVP_STUB_GFX)
    /*
     * 把渲染层挂到虚拟机上：此后 GraphLoad / PrimSet* / Text* 这些命令
     * 由 syscall 直接驱动 gfx，不再需要壳层手动喂文本。
     */
    trace_mark("audio started");
    fvp_vm_attach_gfx(&vm, gfx);
    opts.feed_text = 0; /* 旧的临时文本桥关闭，否则文本会被追加两次 */
    fvp_logf("gfx: attached to vm (syscall -> gfx bridge active)");
    /* 动画补间：默认关闭，--motion 才让 Motion* 真正改图元字段。 */
    gfx_motion_set_enabled(gfx, opts.motion);
    /* exe 落点语义：叶子不叠加自身 x/y、超尺寸图不居中、转组时 x/y 归零。
     * 窗口默认开（= exe），`--legacy-frames` 关掉以保持旧版式/参考帧。 */
    gfx_set_exe_leaf(gfx, !opts.legacy_frames);
    if (opts.sprite_anchor >= 0) {
        gfx_set_sprite_anchor(gfx, opts.sprite_anchor);
    }
    fvp_logf("motion: %s",
             opts.motion ? "enabled (tweens modify prims)"
                         : "disabled (static prims, pixel baseline kept)");
#endif

    /*
     * 把音频挂到虚拟机上：AudioPlay / AudioLoad 等命令会真的解码并混音，
     * 由 audio 线程从 snd_mix 取数据送到 waveOut。
     */
    if (snd != NULL) {
        int added;
        fvp_vm_attach_snd(&vm, snd);
        added = fvp_vm_snd_add_audio_dir(&vm, game_u8);
        fvp_logf("snd: attached to vm (%d audio archive(s) registered)", added);
        if (added <= 0) {
            fvp_logf("snd: no audio package found in %s (BGM/voice will be silent)",
                     game_u8);
        }
    }

    /* ---------------- window ---------------- */
    trace_mark("gfx created + fonts loaded");
    choose_window_size(&opts, &win_w, &win_h);
    if (!path_basename_w(game_dir, title_game, PATH_CAP) ||
        title_game[0] == L'\0') {
        if (!path_basename_w(script_path, title_game, PATH_CAP)) {
            wcscpy(title_game, L"FVP");
        }
    }
    {
        wchar_t title[256];
        make_title(title, 256, title_game, 60, 0);
        if (!fvp_win32_create(&win, inst, title, win_w, win_h, FVP_CANVAS_W,
                              FVP_CANVAS_H, opts.filter_mode,
                              opts.fullscreen)) {
            show_error(L"fvp.exe", L"创建窗口失败。");
            gfx_destroy(gfx);
            fvp_audio_stop(audio);
            snd_destroy(snd);
            fvp_vm_free(&vm);
            fvp_hcb_free(&hcb);
            fvp_log_close();
            timeEndPeriod(1);
            LocalFree(argv);
            return 5;
        }
    }

    /* ---- --scene：只显示一帧已导出的渲染状态（人眼验收用，不跑 VM） ---- */
    if (opts.scene_path[0] != L'\0') {
        int rc = 0;
        int k;

        /* 场景里的位置/父子链已经是"跑到那一步"的最终值，装载只是把它们还原；
         * 装载期间必须关掉 exe_leaf，否则 gfx_prim_group_in() 会把"还不是 type 1
         * 的父图元"的 x/y 再归零一次，把已烘焙的坐标改坏。 */
        gfx_set_exe_leaf(gfx, 0);
        if (!fvp_scene_load(gfx, opts.scene_path)) {
            fvp_logf("scene: 读取失败: %s", "scene.bin");
            show_error(L"fvp.exe", L"--scene 文件读取失败。");
            rc = 6;
        } else {
            /* 装载完成：恢复运行期的落点语义（场景模式只还原状态，不再改它）。 */
            gfx_set_exe_leaf(gfx, opts.legacy_frames ? 0 : 1);
            for (k = 0; k < opts.n_hide_text_layer; ++k) {
                gfx_text_set_hidden(gfx, opts.hide_text_layer[k], 1);
                fvp_logf("scene: 隐藏文本层 %d", opts.hide_text_layer[k]);
            }
            fvp_logf("scene: %s 已载入（ESC / 关窗口退出%s）", "scene.bin",
                     opts.run_seconds > 0.0 ? "，或 --run-seconds 到点" : "");
            (void)fvp_scene_present_loop(gfx, &win, opts.run_seconds);
            /* 场景模式的截图必须反映"载入后渲染的这一帧"：窗口泵有可能
             * 一次都没进渲染（窗口被关闭/没有消息），画布还是载入前的旧内容。
             * 截图前补一次显式渲染。注意：本轮实测补渲染后画面仍是纯白，
             * 说明白帧另有来源（见 CHANGELOG 一百五十五续）。 */
            gfx_render(gfx);
            if (opts.screenshot[0] != L'\0') {
                const uint32_t *px;
                int cw = 0;
                int ch = 0;

                px = gfx_canvas(gfx, &cw, &ch);
                if (px != NULL && write_bmp32(opts.screenshot, px, cw, ch)) {
                    char u8s[PATH_CAP * 3];

                    fvp_logf("screenshot: %s %dx%d (scene mode)", 
                             w2u(opts.screenshot, u8s, sizeof(u8s)), cw, ch);
                }
            }
        }
        fvp_win32_destroy(&win);
        gfx_destroy(gfx);
        fvp_audio_stop(audio);
        snd_destroy(snd);
        fvp_vm_free(&vm);
        fvp_hcb_free(&hcb);
        fvp_log_close();
        timeEndPeriod(1);
        LocalFree(argv);
        return rc;
    }
    trace_mark("window created");
    t_ready = now_sec();
    fvp_logf("startup: script+vm+gfx+window ready in %.1f ms",
             (t_ready - g_start_time) * 1000.0);
    trace_mark("ready (entering frame loop)");

    /* ---------------- frame loop ---------------- */
    memset(&perf, 0, sizeof(perf));
    perf_clear(&wperf);
    last_frame_time = now_sec();
    next_frame = last_frame_time;
    fps_t0 = last_frame_time;
    run_started = last_frame_time;
    last_report = last_frame_time;
    steps_at_report = vm.steps;

    t_start = now_sec();
    menu_t0 = t_start; /* --menu-at 的计时基准：外壳主循环起点 */
    while (!win.quit && !shot_quit) {
        FvpWin32Input *in = &win.input;
        double now;
        double frame_dt;
        double render_ms;
        double present_ms;
        size_t text_before;
        int new_text = 0;
        int want_skip_text = 0;
        int click_edges;
        int cw = FVP_CANVAS_W;
        int ch = FVP_CANVAS_H;
        const uint32_t *canvas;

        if (!fvp_win32_pump(&win)) {
            break;
        }
        now = now_sec();
        title_bg_now = now;
        /* 标题菜单开始显示的时刻：给 "picked ... at N ms" 一个正确基准。
         * 以前只在渲染块里设，若点击发生在那一帧之前，日志会打印出
         * "at 17741332 ms" 这种天文数字（title_shown_at 还是 0）。 */
        if (title_active && !opening_active && title_shown_at == 0.0) {
            title_shown_at = now;
        }
    if (opts.shot_every_ms > 0.0 && shot_next_ms <= 0.0) {
        shot_next_ms = opts.shot_every_ms;
    }

        if (opts.run_seconds > 0.0 && now - run_started >= opts.run_seconds) {
            exit_auto = 1;
            fvp_logf("run: --run-seconds %.1f reached, exiting",
                     opts.run_seconds);
            break;
        }

        /* 运行中周期性写存档预览（相当于「按 F5 存档」的自动化版本）。 */
        if (opts.save_preview_every > 0.0 && gfx != NULL &&
            opts.save_template[0] != L'\0' &&
            opts.save_preview[0] != L'\0' &&
            now - last_preview_at >= opts.save_preview_every) {
            int cw2 = FVP_CANVAS_W;
            int ch2 = FVP_CANVAS_H;
            const uint32_t *canvas2 = gfx_canvas(gfx, &cw2, &ch2);

            if (canvas2 != NULL) {
                wchar_t numbered[PATH_CAP * 2];

                preview_seq += 1;
                _snwprintf(numbered, PATH_CAP * 2 - 1, L"%s.%d",
                           opts.save_preview, preview_seq);
                write_save_preview(opts.save_template, numbered,
                                   (const unsigned char *)canvas2, cw2, ch2,
                                   &vm,
                                   save_enc);
                last_preview_at = now;
            }
        }

        /* Fixed 60 Hz pacing with a 1 ms timer resolution. */
        if (now < next_frame) {
            double remaining = next_frame - now;
            if (remaining > 0.0015) {
                Sleep((DWORD)((remaining - 0.001) * 1000.0));
            } else {
                /* Busy-wait the last ~1.5 ms: Sleep() granularity would cost
                 * ~1.5 fps and add jitter to the frame interval. */
                while (now_sec() < next_frame) {
                    /* spin */
                }
            }
            continue;
        }
        frame_dt = now - last_frame_time;
        if (opts.timeline && frame_dt > 0.0) {
            vm.virtual_ms += (uint64_t)(frame_dt * 1000.0);
        }
        /* --wall-clock：与上面 --timeline 的区别是**同时唤醒到期线程**（原版
         * 0x43EF94 的 delta 会喂给线程等待，0x445459 sub %edx,0x80C）。
         * 上限 250 ms 与下面的 frame_dt 夹取一致，避免一次卡顿把时钟推飞。 */
        if (opts.wall_clock && frame_dt > 0.0) {
            double ms = frame_dt * 1000.0;
            unsigned long long ms_i;

            if (ms > 250.0) {
                ms = 250.0;
            }
            ms_i = (unsigned long long)ms;
            if (ms_i > 0u) {
                fvp_vm_clock_add(&vm, (uint64_t)ms_i);
            }
        }
        if (frame_dt < 0.0) {
            frame_dt = 0.0;
        }
        if (frame_dt > 0.25) {
            frame_dt = 0.25;
        }
        if (frame_dt * 1000.0 > 30.0) {
            fvp_logf("perf: slow frame dt=%.1f ms (frame %d)", frame_dt * 1000.0,
                     frame);
        }
        last_frame_time = now;
        next_frame += FVP_FRAME_DT;
        if (next_frame < now - FVP_FRAME_DT) {
            next_frame = now; /* drop accumulated catch-up after a stall */
        }

        /* ---------------- input -> VM ---------------- */
        /* 菜单/标题都要吃 ESC：capture_nav 常开，ESC 不再直接退出窗口。
         * 游戏中按 ESC 打开游戏内菜单（原版的右键菜单等价物）。 */
        in->capture_nav = 1;
        if (opts.no_input) {
            /* 门禁/截图：把真实输入抹掉，画面只由程序状态决定 */
            in->mouse_pressed = 0;
            in->mouse_released = 0;
            in->mouse_down = 0;
            in->key_down = 0;
            in->key_pressed = 0;
            in->nav = 0;
        }
        /* --auto-click：合成点击边沿（放在 --no-input 抹除之后，所以两者可同用）。
         * 走的是和真实点击同一条路径（click_edges → click_armed → InputGetDown），
         * 不额外改 VM。 */
        if (opts.auto_click_ms > 0 && now >= auto_click_next) {
            auto_click_next = now + (double)opts.auto_click_ms / 1000.0;
            in->mouse_pressed = 1;
        }
        /* --skip-to-story MS：前 MS 毫秒**照常播放**（厂商 logo、标题背景淡入），
         * 之后才注入点击把补丁脚本自己的文字菜单点掉，直到出现正文。 */
        if (opts.skip_to_story > 0 && vm.steps > 0 && vm.ntext == 0 &&
            (now - skip_to_story_t0) * 1000.0 >= (double)opts.skip_to_story) {
            if (now - skip_to_story_t0 > 25.0) {
                opts.skip_to_story = 0; /* 安全阀：25 s 还没正文就正常上屏 */
            } else if (now >= skip_to_story_next) {
                skip_to_story_next = now + 0.12;
                in->mouse_pressed = 1;
            }
        }
        if (opts.click_xy_set) {
            in->canvas_x = opts.click_x;
            in->canvas_y = opts.click_y;
        }
        vm.cx = in->canvas_x;
        vm.cy = in->canvas_y;
        click_edges = in->mouse_pressed + in->key_pressed;
        in->mouse_pressed = 0;
        in->key_pressed = 0;
        /* 引擎侧标题菜单：菜单在的时候点击/回车归菜单用，不喂给 VM。 */
        if (title_active && save_list_active) {
            /* 读档列表：左键选中一行就记日志；右键/退出键回标题菜单 */
            save_hover = fvp_savelist_hit(&save_list, vm.cx, vm.cy);
            {
                /* 选中槽里如果记了背景图名，就把那张图装进预览槽 */
                int sel = save_list.selected >= 0 ? save_list.selected
                                                  : save_hover;

                if (sel >= 0 && sel < save_list.count && gfx != NULL) {
                    const char *gname = save_list.items[sel].graph;

                    if (gname[0] != '\0' &&
                        strcmp(gname, save_preview_name) != 0) {
                        snprintf(save_preview_name,
                                 sizeof(save_preview_name), "%s", gname);
                        save_preview_ok =
                            gfx_graph_load(gfx, SAVE_PREVIEW_SLOT, gname) ==
                            0;
                        fvp_logf("save list: preview graph '%s' %s",
                                 gname, save_preview_ok ? "loaded"
                                                        : "missing");
                    }
                }
            }
            if (in->nav & FVP_NAV_DOWN) {
                save_hover = (save_hover < 0) ? 0
                             : (save_hover + 1) % save_list.count;
                save_list.selected = save_hover;
            }
            if (in->nav & FVP_NAV_UP) {
                save_hover = (save_hover < 0)
                                 ? save_list.count - 1
                                 : (save_hover + save_list.count - 1) %
                                       save_list.count;
                save_list.selected = save_hover;
            }
            if (in->nav & FVP_NAV_ESC) {
                if (load_view_active) {
                    load_view_active = 0;
                    fvp_logf("load: ESC -> back to save list");
                } else {
                    save_list_active = 0;
                    fvp_logf("save list: ESC -> back to title menu");
                }
                in->nav = 0;
            }
            if ((in->nav & FVP_NAV_ENTER) && save_hover >= 0 &&
                save_list.count > 0) {
                char row[256];

                fvp_savelist_row_text(&save_list, save_hover, row,
                                      sizeof(row));
                save_list.selected = save_hover;
                fvp_logf("save list: selected %s (chapter='%s')", row,
                         save_list.items[save_hover].chapter);
                enter_load_view(save_hover, &save_list, &load_view_active,
                                &load_view_slot, load_view_graph,
                                sizeof(load_view_graph), load_view_line,
                                sizeof(load_view_line));
                in->nav = 0;
            }
            if (click_edges > 0 && save_hover >= 0) {
                char row[256];

                fvp_savelist_row_text(&save_list, save_hover, row,
                                      sizeof(row));
                save_list.selected = save_hover;
                fvp_logf("save list: selected %s (chapter='%s' ", row,
                         save_list.items[save_hover].chapter);
                enter_load_view(save_hover, &save_list, &load_view_active,
                                &load_view_slot, load_view_graph,
                                sizeof(load_view_graph), load_view_line,
                                sizeof(load_view_line));
                fvp_logf("save list: snapshot restore is not implemented "
                         "yet, staying in the menu");
                click_edges = 0;
            } else if (click_edges > 0) {
                save_list_active = 0; /* 点空白处回标题菜单 */
                fvp_logf("save list: back to title menu");
                click_edges = 0;
            }
        }
        /* 开场序列（--opening）期间标题菜单只是"画背景"用的：logo/白场还
         * 在播，屏幕上没有菜单，此时点击不能算数。以前这里没有 !opening_active，
         * 用户在厂商 logo 期间随手点一下 New Game，白场过渡就把脚本启动了，
         * 随后开场结束又把标题菜单浮回正文上——就是"点 New Game 后标题又冒出来"。*/
        if (title_active && !save_list_active && !opening_active) {
            int pick = -1;

            if (in->nav & FVP_NAV_DOWN) {
                title_hover = fvp_title_nav(&title, +1);
            }
            if (in->nav & FVP_NAV_UP) {
                title_hover = fvp_title_nav(&title, -1);
            }
            if (in->nav & FVP_NAV_ENTER) {
                pick = fvp_title_activate(&title);
                title_hover = title.hover;
                in->nav = 0;
            }
            if ((in->nav & FVP_NAV_ESC) && !title_active) {
                in->nav = 0;
            }
            if (title_profile != NULL) {
                /* 有该作品的 profile：直接用它实测的墨迹矩形命中。
                 * --title-hover 预置的 hover 要保留到鼠标真的动过
                 * 为止（截图/门禁需要稳定的 hover 态）。 */
                if (opts.title_no_hover) {
                    title_hover = -1;
                } else if (opts.title_hover_seed < 0) {
                    title_hover = fvp_title_profile_hit(title_profile,
                                                        vm.cx, vm.cy);
                }
                if (title.hover != title_hover) {
                    fvp_logf("title: hover -> %d (mouse %d,%d)",
                             title_hover, vm.cx, vm.cy);
                }
                title.hover = title_hover;
            } else {
                (void)fvp_title_move(&title, vm.cx, vm.cy, title_measure,
                                     gfx);
                title_hover = title.hover;
            }
            if (opts.pick_seed >= 0) {
                /* 门禁/截图：把第 N 项当成"已经点了"（只发一次） */
                pick = opts.pick_seed;
                opts.pick_seed = -1;
            }
            if (pick < 0 && click_edges > 0) {
                if (title_profile != NULL) {
                    pick = title_hover;
                } else {
                    pick = fvp_title_click(&title, vm.cx, vm.cy,
                                           title_measure, gfx);
                }
                if (pick < 0 && title_hover >= 0) {
                    pick = title_hover;
                }
            }
            if (pick < 0 && in->key_down && title_hover < 0) {
                pick = FVP_TITLE_NEW_GAME; /* 回车且没悬停：直接开新游戏 */
            }
            if (pick >= 0) {
                title_picked = pick;
                title_active = 0;

                /* ⚠ 已知问题（第 406 轮实测）：按区间杀线程后进程会**卡死**
                 * （日志 0 字节、无 TextPrint），原因待查。为避免默认路径踩坑，
                 * 该调试通道额外要求环境变量 FVP_START_STORY=1。 */
                if (opts.start_story && getenv("FVP_START_STORY") != NULL) {
                    /* 外壳模型：结束标题线程（见 Options.start_story 注释）。 */
                    int killed = fvp_vm_kill_threads_in_range(&vm, 0x59087u,
                                                              0x5A50Du);

                    fvp_logf("start-story: killed %d title thread(s) "
                             "(shell model, not original behaviour)", killed);
                }
                /* Continue 只是打开读档列表，标题还归外壳；其余选择
                 * （New Game / Exit）都表示"标题用完了"，之后任何路径都
                 * 不允许再把标题菜单浮回来。 */
                if (pick != FVP_TITLE_CONTINUE) {
                    title_done = 1;
                }
                if (pick == FVP_TITLE_NEW_GAME) {
                    /* 给脚本喂"选中项 1"的输入位（外壳模型，见变量注释）。
                     * 用 script_mask/script_until 这条**已验证**的通道（headless
                     * 的 --input-script 走的就是它）：frame_click_mask 只在"点击
                     * 武装"窗口内被 synth 读取，实测喂不进去（第 438 轮）。 */
                    vm.script_mask = 0x4;
                    vm.script_until = vm.steps + 400000u;
                }
                fvp_logf("title: picked %s (item %d at %d ms)",
                         fvp_title_label(pick), pick,
                         (int)((now - title_shown_at) * 1000.0));
                if (pick == FVP_TITLE_EXIT) {
                    win.quit = 1;
                } else if (pick == FVP_TITLE_CONTINUE) {
                    /* Continue → 打开读档列表（只读：快照恢复还没做） */
                    save_list_active = 1;
                    title_active = 1;
                    title_picked = -1;
                    fvp_logf("title: continue -> save list (%d slot(s))",
                             save_list.count);
                } else if (opts.title_fade_ms > 0) {
                    /* 原版点 New Game 后是白屏过渡再进 OP/正文：先淡到白，
                     * 白场峰值处启动脚本，再淡出。 */
                    title_fade_active = 1;
                    title_fade_elapsed = 0.0;
                    title_fade_started_vm = 0;
                    fvp_logf("title: start transition (%d ms, white)",
                             opts.title_fade_ms);
                } else {
                    fvp_vm_start(&vm);
                    title_release_prims(gfx);
                    fvp_logf("vm: started at pc=0x%x (from title menu)",
                             hcb.main_start);
                }
            }
            click_edges = 0;
        }
        /* ---- 游戏内菜单（引擎侧 UI）：ESC 开关，方向键/回车/点击操作 ---- */
        if (!title_active && gfx != NULL) {
            if (opts.menu_at >= 0 && !menu_auto_armed &&
                (now - menu_t0) * 1000.0 >= (double)opts.menu_at) {
                menu_auto_armed = 1;
                fvp_gamemenu_open(&gmenu);
                fvp_logf("menu: auto-opened at %.0f ms (%d item(s))",
                         (now - menu_t0) * 1000.0, gmenu.count);
                /* 诚实标注（2026-12-01 第 58 轮更新）：原版没有引擎侧菜单命令
                 * （148 条里只有 MenuMessSkip(41)/TitleMenu(141)）。脚本侧确实有
                 * 一套 8 项 sys_* 环形菜单（ref/ingame-menu.json），但它挂在
                 * 0x50B96（本編テスト）那条链上，而本編テスト是**死代码**：
                 * global[0] 全脚本只在 0x22F4C 被 pushfalse，门槛分支
                 * 0x23316..0x2331B 永远不跳。所以原版正文里没有可用的脚本菜单，
                 * 这个 5 项文字菜单是**外壳替代品**，不参与像素基线。 */
                fvp_logf("menu: NOTE placeholder overlay, shell-side substitute "
                         "for an original menu that is unreachable in the story "
                         "path (see docs/ingame-menu.md 附四)");
            }
            if (in->nav & FVP_NAV_ESC) {
                in->nav &= ~FVP_NAV_ESC;
                if (gmenu.active) {
                    fvp_gamemenu_close(&gmenu);
                    fvp_logf("menu: closed");
                } else {
                    fvp_gamemenu_open(&gmenu);
                    fvp_logf("menu: opened with %d item(s) (shell-side "
                             "substitute; the original story has no menu)",
                             gmenu.count);
                }
            }
            g_gmenu_bridge = vm.snd_bridge;
            if (g_menu_option_panel && gmenu.active) {
                /* OPTION 面板打开时，↑/↓ 直接调主音量 */
                if (in->nav & FVP_NAV_UP) {
                    int before = fvp_snd_bridge_master(vm.snd_bridge);

                    in->nav &= ~FVP_NAV_UP;
                    fvp_logf("menu: master volume -> %d%%",
                             fvp_snd_bridge_set_master(vm.snd_bridge,
                                                       before + 10));
                }
                if (in->nav & FVP_NAV_DOWN) {
                    int before = fvp_snd_bridge_master(vm.snd_bridge);

                    in->nav &= ~FVP_NAV_DOWN;
                    fvp_logf("menu: master volume -> %d%%",
                             fvp_snd_bridge_set_master(vm.snd_bridge,
                                                       before - 10));
                }
            }
            if (opts.menu_pick >= 0 && gmenu.active) {
                int pk = opts.menu_pick;

                opts.menu_pick = -1;
                if (pk >= 0 && pk < gmenu.count) {
                    gmenu.hover = pk;
                    {
                        int act = fvp_gamemenu_activate(&gmenu);

                        if (act >= 0) {
                            fvp_logf("menu: auto-pick item %d ('%s')", act,
                                     gmenu.items[act].label);
                            if (act == 4) {
                                win.quit = 1;
                            } else if (act == 3) {
                                fvp_gamemenu_close(&gmenu);
                                title_active = 1;
                                save_list_active = 0;
                                fvp_logf("menu: TITLE -> title screen");
                            } else if (act == 0) {
                                if (opts.save_template[0] != L'\0' &&
                                    opts.save_preview[0] != L'\0' &&
                                    gfx != NULL) {
                                    int cw2 = 0, ch2 = 0;
                                    const uint32_t *cv = gfx_canvas(
                                        gfx, &cw2, &ch2);
                                    char u8b[PATH_CAP * 3];

                                    if (cv != NULL &&
                                        write_save_preview(
                                            opts.save_template,
                                            opts.save_preview,
                                            (const unsigned char *)cv, cw2,
                                            ch2, &vm, opts.enc_mode)) {
                                        fvp_logf("menu: SAVE -> %s (template "
                                                 "slot, game save dir "
                                                 "untouched)",
                                                 w2u(opts.save_preview, u8b,
                                                     sizeof(u8b)));
                                    }
                                    fvp_gamemenu_close(&gmenu);
                                } else {
                                    fvp_logf("menu: SAVE needs "
                                             "--save-template and "
                                             "--save-preview");
                                }
                            } else if (act == 1) {
                                char gd[PATH_CAP * 3];

                                fvp_gamemenu_close(&gmenu);
                                if (wide_to_ansi(opts.game_dir, gd, sizeof(gd))) {
                                    (void)title_scan_saves(&save_list,
                                                           opts.game_dir, gd,
                                                           opts.enc_mode);
                                }
                                save_list_active = 1;
                                title_active = 1;
                                fvp_logf("menu: LOAD -> save list (%d "
                                         "slot(s))", save_list.count);
                            } else if (act == 2) {
                                int step;

                                menu_option_panel = !menu_option_panel;
                                g_menu_option_panel = menu_option_panel;
                                fvp_logf("menu: OPTION panel %s", 
                                         menu_option_panel ? "opened"
                                                           : "closed");
                                /* --menu-adjust N: \u8fde\u8c03 N \u6b65\u97f3\u91cf\uff08\u95e8\u7981/\u622a\u56fe\u7528\uff09\u3002
                                 * --menu-adjust-type T \u6307\u5b9a\u6df7\u97f3\u7ec4\uff0c\u7f3a\u7701\u8c03\u4e3b\u97f3\u91cf\u3002 */
                                for (step = 0; step < abs(opts.menu_adjust);
                                     ++step) {
                                    int before;
                                    int want;
                                    int after;
                                    int is_type = opts.menu_adjust_type;

                                    if (is_type >= 0) {
                                        before = vm.snd_bridge != NULL
                                                     ? fvp_snd_bridge_type_vol(
                                                           vm.snd_bridge,
                                                           is_type)
                                                     : 100;
                                        want = before +
                                               (opts.menu_adjust > 0 ? 10 : -10);
                                        after = fvp_snd_bridge_set_type_vol(
                                            vm.snd_bridge, is_type, want);
                                        fvp_logf("menu: group %d volume -> "
                                                 "%d%% (was %d%%, bridge=%s)",
                                                 is_type, after, before,
                                                 vm.snd_bridge != NULL
                                                     ? "live" : "none");
                                    } else {
                                        before = vm.snd_bridge != NULL
                                                     ? fvp_snd_bridge_master(
                                                           vm.snd_bridge)
                                                     : 100;
                                        want = before +
                                               (opts.menu_adjust > 0 ? 10 : -10);
                                        after = fvp_snd_bridge_set_master(
                                            vm.snd_bridge, want);
                                        fvp_logf("menu: master volume -> %d%% "
                                                 "(was %d%%, bridge=%s)",
                                                 after, before,
                                                 vm.snd_bridge != NULL
                                                     ? "live" : "none");
                                    }
                                    if (after < 0) {
                                        break;
                                    }
                                }
                            }
                        }
                    }
                }
            }
            if (system_menu_visible && click_edges > 0) {
                int hit = system_menu_hit(vm.cx, vm.cy);

                if (hit >= 0) {
                    fvp_logf("system-menu: clicked item %d ('%s') at (%d,%d)",
                             hit, SYSTEM_MENU_ACTIONS[hit], vm.cx, vm.cy);
                    switch (hit) {
                    case 0: /* save：与 ESC 菜单同一路径（模板槽 + 预览文件） */
                        if (opts.save_template[0] != L'\0' &&
                            opts.save_preview[0] != L'\0' && gfx != NULL) {
                            int cw3 = 0, ch3 = 0;
                            const uint32_t *cv3 = gfx_canvas(gfx, &cw3, &ch3);
                            char u8c[PATH_CAP * 3];

                            if (cv3 != NULL &&
                                write_save_preview(
                                    opts.save_template, opts.save_preview,
                                    (const unsigned char *)cv3, cw3, ch3,
                                    &vm, opts.enc_mode)) {
                                fvp_logf("system-menu: SAVE -> %s",
                                         w2u(opts.save_preview, u8c,
                                             sizeof(u8c)));
                            } else {
                                fvp_logf("system-menu: SAVE failed");
                            }
                        } else {
                            fvp_logf("system-menu: SAVE needs --save-template "
                                     "and --save-preview");
                        }
                        break;
                    case 1: /* load：打开存档列表 */
                        system_menu_set_visible(gfx, 0);
                        save_list_active = 1;
                        title_active = 1;
                        fvp_logf("system-menu: LOAD -> save list (%d slot(s))",
                                 save_list.count);
                        break;
                    case 2: /* hidewin：原版是「隐藏文本框」，语义未定死 */
                        fvp_logf("system-menu: hidewin is not implemented yet "
                                 "(semantics unverified)");
                        break;
                    case 3: /* undo：需要「回退到上一个选择分支」的脚本语义 */
                        fvp_logf("system-menu: undo is not implemented yet "
                                 "(semantics unverified)");
                        break;
                    case 4: /* config：选项面板（只读，同 ESC 菜单） */
                        menu_option_panel = !menu_option_panel;
                        g_menu_option_panel = menu_option_panel;
                        fvp_logf("system-menu: config panel %s",
                                 menu_option_panel ? "opened" : "closed");
                        break;
                    case 5: /* title：回标题 */
                        system_menu_set_visible(gfx, 0);
                        title_active = 1;
                        fvp_logf("system-menu: TITLE -> title screen");
                        break;
                    case 6: /* exit：退出 */
                        win.quit = 1;
                        fvp_logf("system-menu: EXIT");
                        break;
                    default: /* 7 return：关闭菜单 */
                        system_menu_set_visible(gfx, 0);
                        fvp_logf("system-menu: RETURN -> menu closed");
                        break;
                    }
                    click_edges = 0;
                }
            }
            if (quick_bar_visible && click_edges > 0) {
                int qhit = quick_bar_hit(vm.cx, vm.cy);

                if (qhit >= 0) {
                    fvp_logf("quick-bar: clicked %d ('%s') at (%d,%d)",
                             qhit, FC_BUTTON_ACTIONS[qhit], vm.cx, vm.cy);
                    switch (qhit) {
                    case 0: /* qsave */
                    case 7: /* save：两条都走「模板槽 + 预览档」这条已实现的路径 */
                        if (opts.save_template[0] != L'\0' &&
                            opts.save_preview[0] != L'\0' && gfx != NULL) {
                            int cw4 = 0, ch4 = 0;
                            const uint32_t *cv4 = gfx_canvas(gfx, &cw4, &ch4);
                            char u8d[PATH_CAP * 3];

                            if (cv4 != NULL &&
                                write_save_preview(
                                    opts.save_template, opts.save_preview,
                                    (const unsigned char *)cv4, cw4, ch4,
                                    &vm, opts.enc_mode)) {
                                fvp_logf("quick-bar: SAVE -> %s",
                                         w2u(opts.save_preview, u8d,
                                             sizeof(u8d)));
                            } else {
                                fvp_logf("quick-bar: SAVE failed");
                            }
                        } else {
                            fvp_logf("quick-bar: SAVE needs --save-template "
                                     "and --save-preview");
                        }
                        break;
                    case 1: /* qload */
                    case 8: /* load */
                        quick_bar_set_visible(gfx, 0);
                        save_list_active = 1;
                        title_active = 1;
                        fvp_logf("quick-bar: LOAD -> save list (%d slot(s))",
                                 save_list.count);
                        break;
                    case 9: /* system：打开系统菜单 */
                        system_menu_set_visible(gfx, 1);
                        fvp_logf("quick-bar: SYSTEM menu opened");
                        break;
                    case 2: /* play */
                        fvp_logf("quick-bar: play (auto mode) is not implemented "
                                 "yet (state machine unverified)");
                        break;
                    case 3: /* skip */
                        fvp_logf("quick-bar: skip is not implemented yet "
                                 "(state machine unverified)");
                        break;
                    case 5: /* voice */
                        fvp_logf("quick-bar: voice toggle is not implemented yet "
                                 "(needs the sound-bridge flag)");
                        break;
                    case 6: /* wincls */
                        fvp_logf("quick-bar: wincls is not implemented yet "
                                 "(hide-textbox semantics unverified)");
                        break;
                    case 4: /* back */
                        fvp_logf("quick-bar: back is not implemented yet "
                                 "(return-to-previous-branch semantics unverified)");
                        break;
                    default: /* 10 lock */
                        fvp_logf("quick-bar: lock is not implemented yet "
                                 "(four-state semantics unverified)");
                        break;
                    }
                    click_edges = 0;
                }
            }
            if (gmenu.active) {
                if (in->nav & FVP_NAV_DOWN) {
                    in->nav &= ~FVP_NAV_DOWN;
                    (void)fvp_gamemenu_nav(&gmenu, 1);
                    fvp_logf("menu: hover -> %d", gmenu.hover);
                }
                if (in->nav & FVP_NAV_UP) {
                    in->nav &= ~FVP_NAV_UP;
                    (void)fvp_gamemenu_nav(&gmenu, -1);
                    fvp_logf("menu: hover -> %d", gmenu.hover);
                }
                fvp_gamemenu_move(&gmenu, vm.cx, vm.cy);
                if ((in->nav & FVP_NAV_ENTER) || click_edges > 0) {
                    int pick = (in->nav & FVP_NAV_ENTER)
                                   ? fvp_gamemenu_activate(&gmenu)
                                   : fvp_gamemenu_click(&gmenu, vm.cx, vm.cy);

                    in->nav &= ~FVP_NAV_ENTER;
                    click_edges = 0;
                    if (pick >= 0) {
                        fvp_logf("menu: picked item %d ('%s')", pick,
                                 gmenu.items[pick].label);
                        if (pick == 4) {
                            win.quit = 1;
                        } else if (pick == 3) {
                            fvp_gamemenu_close(&gmenu);
                            title_active = 1;
                            save_list_active = 0;
                            fvp_logf("menu: TITLE -> title screen");
                        } else if (pick == 0) {
                            /* SAVE：用模板槽 + 当前画面写一份真实存档文件，但**只写到
                             * --save-preview 指定的路径**（不会碰游戏自己的 save/）。 */
                            if (opts.save_template[0] != L'\0' &&
                                opts.save_preview[0] != L'\0' &&
                                gfx != NULL) {
                                int cw2 = 0, ch2 = 0;
                                const uint32_t *cv = gfx_canvas(gfx, &cw2,
                                                                &ch2);
                                char u8b[PATH_CAP * 3];

                                if (cv != NULL &&
                                    write_save_preview(
                                        opts.save_template, opts.save_preview,
                                        (const unsigned char *)cv, cw2, ch2,
                                        &vm, opts.enc_mode)) {
                                    fvp_logf("menu: SAVE -> %s (template slot, "
                                             "game save dir untouched)",
                                             w2u(opts.save_preview, u8b,
                                                 sizeof(u8b)));
                                } else {
                                    fvp_logf("menu: SAVE failed (canvas or "
                                             "template unavailable)");
                                }
                                fvp_gamemenu_close(&gmenu);
                            } else {
                                fvp_logf("menu: SAVE needs --save-template and "
                                         "--save-preview (no silent write into "
                                         "the game save dir)");
                            }
                        } else if (pick == 1) {
                            /* LOAD：打开已有的存档列表（只读预览；真读档仍是
                             * "部分恢复"，见 docs/save-snapshot.md §4.6）。 */
                            fvp_gamemenu_close(&gmenu);
                            save_list_active = 1;
                            title_active = 1;
                            fvp_logf("menu: LOAD -> save list (%d slot(s))",
                                     save_list.count);
                        } else if (pick == 2) {
                            menu_option_panel = !menu_option_panel;
                            g_menu_option_panel = menu_option_panel;
                            fvp_logf("menu: OPTION panel %s (read-only: "
                                     "master=%d%%, type[0]=%d%%)",
                                     menu_option_panel ? "opened" : "closed",
                                     100, 100);
                        }
                    }
                }
            }
        }
        if (!title_active) {
            in->nav = 0; /* 菜单不在时导航键没有消费者 */
        }
        if (click_edges > 0) {
            want_skip_text = 1;
            click_flash = 10;
            if (!click_armed) {
                click_armed = 1;
                click_armed_at = now;
                fvp_logf("input: click edge at canvas (%d,%d), steps=%llu",
                         in->canvas_x, in->canvas_y,
                         (unsigned long long)vm.steps);
            }
        }
        if (in->mouse_down || in->key_down) {
            /* Holding the button / Enter behaves like a VN fast-forward:
             * repeat about eight times per second. */
            if (now - last_auto_click >= 0.125) {
                last_auto_click = now;
                if (!click_armed) {
                    click_armed = 1;
                    click_armed_at = now;
                }
            }
        }
        if (in->wheel_delta != 0) {
            fvp_logf("input: wheel delta=%d at canvas (%d,%d)",
                     in->wheel_delta, in->canvas_x, in->canvas_y);
            /* 交给 VM：脚本用 InputGetWheel(36) 取走（120 = 一格）。 */
            fvp_vm_wheel_add(&vm, in->wheel_delta);
            in->wheel_delta = 0;
        }

        /* ---------------- VM time slice ---------------- */
        text_before = vm.ntext;
        if (want_skip_text) {
            text_hold_until = 0.0;
        }
        if (text_hold_until <= now || click_armed) {
            uint64_t target = vm.steps + (uint64_t)opts.burst_steps;
            int polls = 0;
            int click_polled = 0;

            /* 本帧点击掩码：一次点击在整段 VM 时间里对所有 InputGetDown 可见
             * （原版每帧 engine+0x43C 的位掩码）。旧实现只让"第一条被轮询到
             * 的 InputGetDown"看到按下，脚本"先推进对话、再分发 fc_* 快捷
             * 命令条"的顺序使后面的分发永远读不到点击。 */
            /* 脚本化输入：命中"步号 <= 当前步"的最后一条就覆盖掩码/键状态。 */
            if (in_scr_n > 0) {
                int k;
                int hit = -1;

                for (k = 0; k < in_scr_n; ++k) {
                    if (in_scr[k].step <= vm.steps) {
                        hit = k;
                    } else {
                        break;
                    }
                }
                if (hit >= 0 && hit != in_scr_idx) {
                    in_scr_idx = hit;
                    opts.click_mask = in_scr[hit].mask;
                    opts.click_mask_n = 0;
                    if (in_scr[hit].key >= 0) {
                        vm.key_mask = in_scr[hit].key;
                    }
                }
            }
            if (click_armed) {
                if (opts.click_mask_n > 0) {
                    vm.click_mask =
                        opts.click_masks[opts.click_mask_idx % opts.click_mask_n];
                    opts.click_mask_idx = (opts.click_mask_idx + 1) %
                                          opts.click_mask_n;
                } else if (opts.click_mask > 0) {
                    vm.click_mask = opts.click_mask;
                }
                /* 菜单键位注入：阈值后每 menu_every 次点击带一次 bit 9（0x200）。 */
                opts.click_index += 1;
                if (opts.menu_at_ms > 0 && now * 1000.0 >= (double)opts.menu_at_ms &&
                    opts.click_index % opts.menu_every == 0) {
                    vm.click_mask = (vm.click_mask > 0 ? vm.click_mask : 1) | 0x200;
                }
                if (vm.steps < title_confirm_until) {
                    /* 外壳模型：注入**鼠标左键**这个原始位（bit4），由原版 0x441680
                     * 的归一化（0x44169E test $0x90 → 0x4416A2 or $0x4）变成脚本
                     * 认的确认位 bit2。以前直接喂派生位 0x4，相当于跳过了引擎那一步；
                     * 2026-12-03 第 443 轮起改成喂原始位（见 ref/exe-key-bits.json）。 */
                    vm.click_mask |= 0x10;
                }
                vm.frame_click_mask = vm.click_mask > 0 ? vm.click_mask : 1;
                if (opts.key_follow_click) {
                    /* 外壳模型：InputGetState 跟随合成点击（默认关）。 */
                    vm.key_follow_click = 1;
                }
                click_hold_until = vm.steps +
                                  (uint64_t)opts.click_hold_steps;
                /* 诊断 FVP_DBG_CLICK=1：每次"点击武装"时把当前掩码打出来，
                 * 回答"--input-script 的掩码到底有没有进 frame_click_mask"。 */
                if (getenv("FVP_DBG_CLICK") != NULL) {
                    fprintf(stderr,
                            "click steps=%llu mask=%d frame=%d key=%d armed=%d\n",
                            (unsigned long long)vm.steps, vm.click_mask,
                            vm.frame_click_mask, vm.key_mask, click_armed);
                }
            }
            while (vm.steps < target && vm.nthreads > 0 && !win.quit) {
                int is_poll = 0;
                if (fvp_vm_stalled(&vm)) {
                    break; /* 脚本自旋：VM 已停下，别再往里塞步数 */
                }
                int will_poll = 0;
                uint64_t before;

                if (vm.nthreads > 0) {
                    FvpThread *t = vm.threads[0];
                    if (t != NULL && !t->blocked) {
                        const FvpInstr *ins = fvp_hcb_at(&hcb, t->pc);
                        if (ins != NULL && ins->op == 0x03 && ins->w == 31) {
                            is_poll = 1;
                            will_poll = click_armed;
                        }
                    }
                }
                before = vm.steps;
                fvp_vm_run(&vm, before + 1u);
                if (will_poll) {
                    if (!click_polled && vm.steps == before + 1u) {
                        click_polled = 1;
                        fvp_logf("input: click seen by InputGetDown at "
                                 "steps=%llu",
                                 (unsigned long long)vm.steps);
                    }
                }
                if (vm.steps == before) {
                    break; /* no thread made progress */
                }
                if (vm.ntext > text_before) {
                    new_text = 1;
                    break;
                }
                if (is_poll) {
                    polls += 1;
                    if (polls > 96) {
                        break; /* script is waiting for a click */
                    }
                }
            }
            vm.prev_frame_click_mask = vm.frame_click_mask;
            vm.frame_click_mask = 0;
            /* --click-hold-steps：在保持窗口内继续让脚本看到按下（跨帧）。 */
            if (vm.steps < click_hold_until) {
                vm.frame_click_mask = vm.click_mask > 0 ? vm.click_mask : 1;
            }
            if (vm.steps < title_confirm_until) {
                /* 旧路径保留（script_until 覆盖时这里不生效，见上）。 */
            }
            if (click_polled) {
                click_armed = 0;
                fvp_logf("input: click consumed by InputGetDown at steps=%llu",
                         (unsigned long long)vm.steps);
            }
        }

        /* ---------------- text pacing / text bridge ---------------- */
        if (new_text) {
            uint64_t i;
            for (i = text_logged; i < vm.ntext; ++i) {
                log_text_line(&vm.text[i], vm.steps);
#if !defined(FVP_STUB_GFX)
                if (opts.feed_text) {
                    feed_text_line(gfx, &vm.text[i]);
                }
#endif
            }
            text_logged = vm.ntext;
            if (vm.ntext > 0) {
                double hold = text_hold_seconds(&opts, &vm.text[vm.ntext - 1]);
                text_hold_until = hold > 0.0 ? now + hold : 0.0;
            }
        }
        if (click_armed && now - click_armed_at > 3.0) {
            fvp_logf("input: click expired (script did not poll InputGetDown)");
            click_armed = 0;
        }
        if (click_flash > 0) {
            click_flash -= 1;
        }

        /* ---------------- render + present ---------------- */
#ifdef FVP_STUB_GFX
        fvp_stub_overlay(in->canvas_x, in->canvas_y, in->mouse_down,
                         (unsigned long long)vm.steps, fps, frame,
                         click_flash);
#endif
        {
            double r0 = now_sec();
            gfx_render(gfx);
            /* --dump-text-prims：把文本图元的位置写进日志（诊断正文位置用）。 */
            dump_text_prims(gfx, now);
            dump_draw_items(gfx, now);
            /* 标题菜单是引擎侧 UI 覆盖层，必须在 render 之后画。
             * 开场序列期间不画标题（脚本是等开场函数返回后才排标题的逐元素进场，
             * 见 src/titleenter.h，所以 title_anim 也不能在开场期间启动）。 */
            if (title_active && !opening_active) {
                if (title_shown_at == 0.0) {
                    /* 几何/可用性已在启动时按 profile 设好；
                     * 这里只记录菜单开始显示的时刻。 */
                    title_shown_at = now;
                }
                if (opts.title_anim && !title_enter_started) {
                    FvpTitleEnterGame game = fvp_titleenter_game_from_name(
                        title_profile != NULL ? title_profile->game : NULL);

                    title_enter_start(now, game);
                    title_enter_started = 1;
                    fvp_logf("title: script entrance started (%s: logo 0->255 "
                             "over %d ms; %d menu items staggered by %d ms; "
                             "total %d ms)",
                             fvp_titleenter_game_name(game),
                             FVP_TITLEENTER_LOGO_MS,
                             FVP_TITLEENTER_MENU_COUNT,
                             FVP_TITLEENTER_MENU_STEP_MS,
                             fvp_titleenter_total_ms(&title_enter));
                }
                if (title_enter_active) {
                    title_enter_advance(now);
                }
                if (load_view_active) {
                    /* 部分恢复：整屏背景图 + 存档记的那句台词 + 明确标注 */
                    if (load_view_graph[0] != '\0' && save_preview_ok) {
                        (void)gfx_draw_image_scaled(gfx, SAVE_PREVIEW_SLOT,
                                                    0, 0, 1920, 1080);
                    } else {
                        (void)gfx_fill_canvas(gfx, 0, 0, 0, 255);
                    }
                    if (load_view_line[0] != '\0') {
                        (void)gfx_draw_text_line(gfx, load_view_line, 120, 900,
                                                 32, 255, 255, 255, 255);
                    }
                    (void)gfx_draw_text_line(
                        gfx, "[PARTIAL RESTORE] visual + text only", 56, 40,
                        32, 255, 210, 120, 255);
                } else if (save_list_active) {
                    int li;

                    /* 预览：选中槽记录的背景图缩到右下角，底下再写那条台词 */
                    if (save_preview_ok) {
                        int sel = save_list.selected;

                        (void)gfx_draw_image_scaled(gfx, SAVE_PREVIEW_SLOT,
                                                    1200, 640, 640, 360);
                        if (sel >= 0 && sel < save_list.count &&
                            save_list.items[sel].line[0] != '\0') {
                            (void)gfx_draw_text_line(
                                gfx, save_list.items[sel].line, 120,
                                1010, 26, 255, 255, 255, 255);
                        }
                    }
                    for (li = 0; li < save_list.count; ++li) {
                        char row[256];
                        int ry = save_list.y + li * save_list.row_h + 18;
                        int rr = 225, rg = 225, rb = 230;

                        fvp_savelist_row_text(&save_list, li, row,
                                              sizeof(row));
                        if (li == save_hover || li == save_list.selected) {
                            rr = 255;
                            rg = 250;
                            rb = 200;
                        }
                        (void)gfx_draw_text_line(gfx, row,
                                                 save_list.x + 16, ry, 28,
                                                 rr, rg, rb, 255);
                    }
                } else {
                    title_draw_overlay(gfx, &title, title_profile,
                                       title_hover);
                }
            } else {
                title_enter_started = 0;
                title_enter_active = 0;
                title_enter_reset();
            }
            if (gmenu.active) {
                draw_game_menu(gfx, &gmenu);
            }
            /* TextSkip 消费端：把本帧输入位掩码喂给 gfx（A 类 0x4310A4）。 */
        if (gfx_set_input_mask != NULL) {
            gfx_set_input_mask(gfx, (unsigned)vm.frame_click_mask);
        }
        canvas = gfx_canvas(gfx, &cw, &ch);
            render_ms = (now_sec() - r0) * 1000.0;
        }
        /* ---- 开场序列（--opening，脚本 0x58096..0x584CB）----
         * 六层素材按脚本的 alpha/缩放/旋转/位移/OP 轴心画；时间轴由 openseq
         * 从墙钟算（不用累加 frame_dt：开场第一帧要解码六张图，dt 可能有
         * 几百毫秒，累加会让 1.2 s 的淡入在一帧里跳完）。 */
        if (opening_active) {
            opening_ms = (now - opening_started_at) * 1000.0;
            fvp_openseq_set_elapsed(&opening, (int)opening_ms);
            if (gfx != NULL && canvas != NULL) {
                int i;

                /* 脚本先建标题场景再跑开场（hcb 0x590CC `call 0x584D8` 载入
                 * title_bg1_* 并排好 25 s 的慢缩放/旋转，0x591EC 才 `call`
                 * 开场函数），所以**开场白底后面已经有标题背景**：白底 250
                 * 淡出时露出来的是标题背景，不是黑屏。开场期间标题的
                 * logo/菜单 alpha 还没开始排（它们的 MotionAlpha 在开场返回
                 * 后才排，hcb 0x5933E 起），所以这里强制 title_fade=0：
                 * 只画背景/叠加层，不画 logo/版权/菜单。 */
                if (title_active) {
                    int saved_logo = title_logo_alpha;
                    int saved_copy = title_copy_alpha;
                    int saved_dx = title_copy_dx;
                    int saved_menu[FVP_TITLE_ITEMS];
                    int saved_dy[FVP_TITLE_ITEMS];
                    int k;

                    for (k = 0; k < FVP_TITLE_ITEMS; ++k) {
                        saved_menu[k] = title_menu_alpha[k];
                        saved_dy[k] = title_menu_dy[k];
                        title_menu_alpha[k] = 0;
                        title_menu_dy[k] = 0;
                    }
                    title_logo_alpha = 0;
                    title_copy_alpha = 0;
                    title_copy_dx = 0;
                    title_draw_overlay(gfx, &title, title_profile, title_hover);
                    title_logo_alpha = saved_logo;
                    title_copy_alpha = saved_copy;
                    title_copy_dx = saved_dx;
                    for (k = 0; k < FVP_TITLE_ITEMS; ++k) {
                        title_menu_alpha[k] = saved_menu[k];
                        title_menu_dy[k] = saved_dy[k];
                    }
                }
                for (i = 0; i < fvp_openseq_layer_count(); ++i) {
                    FvpOpenLayerState st;

                    if (!fvp_openseq_layer_state(&opening, i, &st)) {
                        continue;
                    }
                    if (st.alpha <= 0) {
                        continue;
                    }
                    (void)gfx_draw_image_op_xform(
                        gfx, fvp_openseq_layer_slot(i), st.dx, st.dy, st.op_x,
                        st.op_y, st.scale_x1000, st.scale_y1000, st.angle_units,
                        st.alpha);
                }
            }
            if (fvp_openseq_done(&opening)) {
                int may_reopen = opts.title_menu && !title_done &&
                                 !title_fade_active && !title_fade_started_vm &&
                                 vm.steps == 0;

                opening_active = 0;
                title_active = may_reopen ? 1 : 0;
                title_shown_at = now;
                fvp_logf("opening: finished in %.0f ms (%d layers) -> "
                         "title menu %s",
                         opening_ms, opening_layers_loaded,
                         title_active ? "on" : "off (story already started)");
            }
        }
        /* ---- New Game 的白场过渡 ---- */
        if (title_fade_active) {
            double total = (double)opts.title_fade_ms;
            double half = total / 2.0;
            double p;

            title_fade_elapsed += frame_dt * 1000.0;
            if (!title_fade_started_vm && title_fade_elapsed >= half) {
                title_fade_started_vm = 1;
                fvp_vm_start(&vm);
                title_release_prims(gfx);
                fvp_logf("vm: started at pc=0x%x (white transition peak)",
                         hcb.main_start);
                skip_to_story_t0 = now;
                fvp_logf("title: start transition -> vm started at %.0f ms",
                         title_fade_elapsed);
            }
            p = title_fade_elapsed / half;
            if (p > 1.0) {
                p = (total - title_fade_elapsed) / half;
            }
            if (p < 0.0) {
                p = 0.0;
            }
            if (p > 1.0) {
                p = 1.0;
            }
            if (gfx != NULL && canvas != NULL) {
                gfx_fill_canvas(gfx, 255, 255, 255, (int)(p * 255.0));
            }
            if (title_fade_elapsed >= total) {
                title_fade_active = 0;
                fvp_logf("title: start transition done (%.0f ms)",
                         title_fade_elapsed);
            }
        }
        /* ---- 存档/读档请求（Load 40 / SaveWrite 96）----
         * VM 只记录"请求 + 槽号"，真正读写文件在这一侧做：
         *   SaveWrite → 用 --save-template 当模板 + 当前画布缩略图 + 脚本暂存的
         *               三条字符串，写成 <game_dir>\save\sNNN.bin；
         *               没有模板就**拒绝写**（槽尾语义未解，硬造只会写坏档）。
         *   Load      → 只记日志：槽尾快照的字段语义还没解完，恢复不了。 */
        if (canvas != NULL) {
            if (!debug_requests_sent) {
                if (opts.debug_save_request >= 0) {
                    FvpValue dv;

                    memset(&dv, 0, sizeof dv);
                    dv.type = FVP_INT;
                    dv.i = opts.debug_save_request;
                    (void)fvp_vm_request_save(&vm, &dv);
                }
                if (opts.debug_load_request >= 0) {
                    FvpValue dv;

                    memset(&dv, 0, sizeof dv);
                    dv.type = FVP_INT;
                    dv.i = opts.debug_load_request;
                    (void)fvp_vm_request_load(&vm, &dv);
                }
                debug_requests_sent = 1;
            }
            {
                int sreq = fvp_vm_take_save_request(&vm);

                if (sreq >= 0) {
                    if (opts.save_template[0] == L'\0') {
                        fvp_logf("save: slot %d requested but --save-template "
                                 "was not given (refusing to invent a snapshot)",
                                 sreq);
                    } else if (path_join_w(save_dir, PATH_CAP, opts.game_dir,
                                           L"save")) {
                        wchar_t slot_path[PATH_CAP];
                        wchar_t fname[32];
                        FvpEncoding senc2 =
                            (opts.enc_mode == ENC_GBK) ? FVP_ENC_GBK
                                                       : FVP_ENC_CP932;
                        int wrote = 0;

                        (void)CreateDirectoryW(save_dir, NULL);
                        swprintf(fname, 32, L"\\s%03d.bin", sreq);
                        wcscpy(slot_path, save_dir);
                        if (wcslen(slot_path) + wcslen(fname) + 1 < PATH_CAP) {
                            wcscat(slot_path, fname);
                            wrote = write_save_preview(
                                opts.save_template, slot_path,
                                (const unsigned char *)canvas, cw, ch, &vm,
                                senc2);
                        }
                        if (wrote) {
                            char u8p[PATH_CAP * 3];

                            fvp_logf("save: wrote slot %d -> %s", sreq,
                                     w2u(slot_path, u8p, sizeof(u8p)));
                            save_writes += 1;
                        } else {
                            fvp_logf("save: slot %d FAILED", sreq);
                        }
                    } else {
                        fvp_logf("save: cannot build the save dir path");
                    }
                }
            }
            {
                int lreq = fvp_vm_take_load_request(&vm);

                if (lreq >= 0) {
                    if (opts.load_restart) {
                        (void)shell_load_restart(&vm, &hcb, gfx, snd, &opts,
                                                 lreq, save_enc);
                    } else {
                        fvp_logf("load: slot %d requested; snapshot restore is "
                                 "not implemented yet (staying in the current "
                                 "scene; pass --load-restart to restart)",
                                 lreq);
                    }
                    load_requests += 1;
                }
            }
        }
        if (canvas == NULL) {
            fvp_logf("gfx: gfx_canvas returned NULL, stopping");
            exit_code = 6;
            break;
        }
        {
            double p0 = now_sec();
        /* --shot-at N：跑到 N 毫秒时存一张（开场序列/淡入的中间态截图用） */
        /* --shot-on-text：数"正文出现的帧"，到第 N 次就截并退出。 */
        /* 判据用 **gfx 本帧实际画的文本窗口数**，不是 vm.ntext：
         * 桌面壳 opts.feed_text = 0，文本走 gfx 桥（不经过 VM 的文本喂入），
         * 所以 vm.ntext 可能一直是 0（第 398 轮 --shot-on-text 没触发的真正原因）。 */
        if (opts.shot_on_text > 0) {
            unsigned long long g_frames = 0, g_texts = 0, g_prims = 0;

            if (gfx_stats_snapshot(&g_frames, &g_texts, &g_prims) &&
                g_texts > 0) {
                shot_text_count = opts.shot_on_text; /* 达到即锁存 */
            }
        }
        if (!shot_taken && canvas != NULL && opts.screenshot[0] != L'\0' &&
            ((opts.shot_on_text > 0 && shot_text_count >= opts.shot_on_text) ||
             (opts.shot_at_step > 0 &&
              vm.steps >= (uint64_t)opts.shot_at_step) ||
             (opts.shot_at_ms > 0.0 &&
              (now - t_start) * 1000.0 >= opts.shot_at_ms))) {
            char u8s[PATH_CAP * 3];

            shot_taken = 1;
            if (opts.shot_on_text > 0) {
                shot_quit = 1; /* 状态触发：截完就退，避免继续空转 */
            }
            if (write_bmp32(opts.screenshot, canvas, cw, ch)) {
                if (opening_active) {
                    /* 开场期间把"开场时间轴上的时刻"一并写进日志：--shot-at 是
                     * 墙钟（含窗口创建/解码素材的开销），门禁要用开场自己的 t。 */
                    fvp_logf("screenshot: %s 1920x1080 at %.0f ms "
                             "(shot-at; opening t=%.0f ms)",
                             w2u(opts.screenshot, u8s, sizeof(u8s)),
                             opts.shot_at_ms, opening_ms);
                } else {
                    fvp_logf("screenshot: %s 1920x1080 at %.0f ms (shot-at)",
                             w2u(opts.screenshot, u8s, sizeof(u8s)),
                             opts.shot_at_ms);
                }
            }
        }
        /* --dump-scene FILE [--dump-scene-at MS] [--dump-scene-prim ID[:ALPHA]]：
         * 在"刚渲染完这一帧"的位置导出，保证导出状态就是画布上那一帧的状态
         * （渲染不改图元表，所以与截图严格同帧）。
         * 给 --dump-scene-prim 时改成**按状态触发**：等到该图元是 type-5 且
         * alpha >= ALPHA（默认 255）的第一帧才导出 —— 墙钟在负载下会抖，
         * "27 s 时旁白一定已经淡入"不是确定事实（套件里跑就翻车过一次）。 */
        {
            int ready = 0;

            if (!scene_dumped && opts.dump_scene[0] != L'\0' && gfx != NULL) {
                double el = (now - t_start) * 1000.0;

                if (opts.dump_scene_prim > 0) {
                    int ptype = 0;
                    int palpha = 0;
                    int ptw = -1;
                    int xok = 1;
                    int yok = 1;

                    if (gfx_get_prim(gfx, opts.dump_scene_prim, GFX_F_TYPE,
                                     &ptype) == 0 && ptype == 5 &&
                        gfx_get_prim(gfx, opts.dump_scene_prim, GFX_F_ALPHA,
                                     &palpha) == 0 &&
                        palpha >= opts.dump_scene_prim_alpha &&
                        gfx_get_prim(gfx, opts.dump_scene_prim, GFX_F_TW,
                                     &ptw) == 0 && ptw >= 0 &&
                        gfx_text_total_chars(gfx, ptw) > 0 &&
                        el >= opts.dump_scene_at_ms &&
                        (!opts.dump_scene_still ||
                         (gfx_motion_active != NULL &&
                          gfx_motion_active(gfx) == 0))) {
                        if (opts.dump_scene_xy_set) {
                            int px = 0;
                            int py = 0;

                            xok = gfx_get_prim(gfx, opts.dump_scene_prim,
                                               GFX_F_X, &px) == 0 &&
                                  px == opts.dump_scene_x;
                            yok = gfx_get_prim(gfx, opts.dump_scene_prim,
                                               GFX_F_Y, &py) == 0 &&
                                  py == opts.dump_scene_y;
                        }
                        ready = xok && yok;
                    }
                } else if (opts.dump_scene_at_ms > 0.0 &&
                           el >= opts.dump_scene_at_ms) {
                    ready = 1;
                }
            }
            if (ready) {
                char u8p[PATH_CAP * 3];

                scene_dumped = 1;
                if (gfx_scene_export(gfx, w2u(opts.dump_scene, u8p,
                                              sizeof(u8p)))) {
                    fvp_logf("scene: %s at %.0f ms (%s)", u8p,
                             (now - t_start) * 1000.0,
                             opts.dump_scene_prim > 0 ? "dump-scene-prim"
                                                      : "dump-scene-at");
                } else {
                    fvp_logf("scene: cannot write %s", u8p);
                }
                /* --dump-scene-prim 时截图跟着这一帧走（同一次迭代、同一个
                 * canvas），门禁才能拿"导出的那一帧"和回放逐字节比。 */
                if (opts.dump_scene_prim > 0 && !shot_taken && canvas != NULL &&
                    opts.screenshot[0] != L'\0') {
                    char u8s[PATH_CAP * 3];

                    shot_taken = 1;
                    if (write_bmp32(opts.screenshot, canvas, cw, ch)) {
                        fvp_logf("screenshot: %s 1920x1080 at %.0f ms "
                                 "(same frame as dump-scene-prim)",
                                 w2u(opts.screenshot, u8s, sizeof(u8s)),
                                 (now - t_start) * 1000.0);
                    }
                }
                if (opts.dump_scene_prim > 0 && shot_taken) {
                    /* 门禁只等这一帧：导完就退，不再白等 --run-seconds。 */
                    exit_auto = 1;
                    break;
                }
            }
        }
        /* --skip-to-story：脚本已启动但还没出正文时，画面是脚本从入口重播的开场
         * —— 厂商 logo（logo_favo/logo_favo_view）+ 标题背景（title_bg1_A/B/C/D）。
         * 外壳的 --opening 已经播过一遍，玩家看到的就是"点 New Game 后又冒出
         * 一样的 logo 和标题菜单"。这段时间用白场盖住；原版这里放的是 OP 电影，
         * 本引擎没有 WMV 解码，白场是诚实的替代。判定：`vm.ntext < 2`（正文是第 0 层，
 * 脚本开场先给第 8/9 层写行，ntext 会先涨）**或画面仍然几乎全黑** ——
 * 后者用来盖住开场的黑底段（实测 5~6 s 会露出 2 秒黑屏）。窗口 6 s 是保险丝，
 * 防止脚本卡住一直白屏。 */
        if (opts.skip_to_story > 0 && vm.steps > 0 && !title_active &&
            !opening_active && canvas != NULL &&
            (now - skip_to_story_t0) * 1000.0 < 6000.0 &&
            (vm.ntext < 2 || canvas_is_dark(canvas, cw, ch))) {
            gfx_fill_canvas(gfx, 255, 255, 255, 255);
        }
        /* --shot-every：按固定间隔抓一串（demo/GIF 用） */
        if (opts.shot_every_ms > 0.0 && opts.shot_prefix[0] != L'\0' &&
            canvas != NULL && (now - t_start) * 1000.0 >= shot_next_ms) {
            wchar_t path[PATH_CAP];
            char u8e[PATH_CAP * 3];

            _snwprintf(path, PATH_CAP, L"%ls-%04d.bmp", opts.shot_prefix,
                       shot_seq);
            if (write_bmp32_scaled(path, canvas, cw, ch, opts.shot_div)) {
                fvp_logf("screenshot: %s at %.0f ms (shot-every)",
                         w2u(path, u8e, sizeof(u8e)),
                         (now - t_start) * 1000.0);
            }
            shot_seq += 1;
            shot_next_ms += opts.shot_every_ms;
            if (shot_next_ms < (now - t_start) * 1000.0) {
                shot_next_ms = (now - t_start) * 1000.0 + opts.shot_every_ms;
            }
        }
            /* 画面始终上屏。 */
            fvp_win32_present(&win, canvas, cw, ch);
            present_ms = (now_sec() - p0) * 1000.0;
        }
        /* 动画补间：默认关闭时只走时间轴，不改图元字段。 */
        {
            int mdt = (int)(frame_dt * 1000.0);

            /* --skip-to-story：脚本已启动但还没出正文时，把补间时钟快进。
             * 点 New Game 后脚本会从 pc=0x22f48 重播一遍开场（厂商 logo 淡入
             * 1200/1400 ms、背景淡出 3500 ms、标题进场），可外壳自己已经播过
             * 一次 `--opening` —— 于是玩家要再看 5 秒重复的 logo/标题。
             * 快进补间让这些等待环（`while (Motion*Test) yield`）立刻结束，
             * 正文直接上屏。只在本开关打开时生效，不影响像素基线。 */
            if (opts.skip_to_story > 0 && vm.steps > 0 && vm.ntext == 0) {
                mdt = 2000;
            }
            gfx_motion_advance(gfx, mdt);
        }
        /* 逐字显示：用同一帧 dt 推进；关闭时 gfx_text_advance() 直接返回。 */
        gfx_text_advance(gfx, (int)(frame_dt * 1000.0));
        perf_add(&perf, present_ms, frame_dt * 1000.0);
        perf_add(&wperf, present_ms, frame_dt * 1000.0);
        frame += 1;
        (void)frame; /* consumed by the stub renderer only */
        fps_frames += 1;

        if (!have_first_frame) {
            have_first_frame = 1;
            t_first_frame = now_sec();
            fvp_logf("startup: first frame presented %.1f ms after process "
                     "start (render %.2f ms, present %.2f ms = fill %.2f + "
                     "stretch %.2f + blit %.2f)",
                     (t_first_frame - g_start_time) * 1000.0, render_ms,
                     present_ms, win.t_fill_ms, win.t_stretch_ms,
                     win.t_blit_ms);
        }

        /* ---------------- periodic reporting ---------------- */
        now = now_sec();
        if (now - fps_t0 >= 0.5) {
            double dt = now - fps_t0;
            wchar_t title[256];
            fps = (int)((double)fps_frames / dt + 0.5);
            fps_frames = 0;
            fps_t0 = now;
            make_title(title, 256, title_game, fps, win.fullscreen);
            fvp_win32_set_title(&win, title);
        }
        if (now - last_report >= 5.0) {
            double secs = now - last_report;
            unsigned long frames = wperf.frames;
            unsigned long long steps = vm.steps - steps_at_report;
            int a_ok = 0;
            int a_sub = 0;
            int a_done = 0;
            int a_under = 0;
            unsigned long a_err = 0;
            fvp_audio_stats(audio, &a_ok, &a_sub, &a_done, &a_under, &a_err);
            fvp_logf("perf: fps=%.1f frame_avg=%.2fms frame_max=%.2fms "
                     "present_avg=%.2fms present_max=%.2fms slow=%lu",
                     (double)frames / secs,
                     frames > 0 ? wperf.frame_sum / (double)frames : 0.0,
                     wperf.frame_max,
                     frames > 0 ? wperf.present_sum / (double)frames : 0.0,
                     wperf.present_max, wperf.slow_frames);
            fvp_logf("vm:   %llu steps (%.0f steps/s), text lines %llu, "
                     "threads %llu",
                     (unsigned long long)steps, (double)steps / secs,
                     (unsigned long long)vm.ntext,
                     (unsigned long long)vm.nthreads);
            fvp_logf("tex: %d image(s), %.1f MiB cached (cap %.0f MiB, %lu evicted)",
                     gfx_tex_count(gfx),
                     (double)gfx_tex_bytes(gfx) / (1024.0 * 1024.0),
                     (double)gfx_tex_cap_bytes(gfx) / (1024.0 * 1024.0),
                     gfx_tex_evictions(gfx));
            fvp_logf("time: virtual %llu ms (timeline %s)",
                     (unsigned long long)vm.virtual_ms,
                     opts.timeline ? "on" : "off");
            fvp_logf("motion: %d active tween(s), %s", gfx_motion_active(gfx),
                     gfx_motion_enabled(gfx) ? "enabled" : "disabled");
            fvp_logf("audio: %s submitted=%d completed=%d underruns=%d "
                     "err=%lu",
                     fvp_audio_status(audio), a_sub, a_done, a_under, a_err);
            if (verbose) {
                fvp_logf("input: mouse=(%d,%d) canvas=(%d,%d) down=%d "
                         "armed=%d hold=%.2fs",
                         in->client_x, in->client_y, in->canvas_x,
                         in->canvas_y, in->mouse_down, click_armed,
                         text_hold_until > now ? text_hold_until - now : 0.0);
            }
            last_report = now;
            steps_at_report = vm.steps;
            perf_clear(&wperf); /* 下一个窗口重新计数 */
        }
        if (vm.nthreads == 0 && !exit_script) {
            exit_script = 1;
            fvp_logf("vm: all threads exited (script finished at steps=%llu)",
                     (unsigned long long)vm.steps);
        }
    }

    if (gfx != NULL) {
        const GfxStats *gs = gfx_stats(gfx);

        if (gs != NULL && gs->glyph_fb_runs > 0) {
            fvp_logf("gfx: glyph fallback used %lu time(s) (atlas missing "
                     "codepoints)", gs->glyph_fb_runs);
        }
    }

    /* ---------------- screenshot ---------------- */
    if ((opts.screenshot[0] != L'\0' || opts.thumb_shot[0] != L'\0' ||
         (opts.save_template[0] != L'\0' && opts.save_preview[0] != L'\0')) &&
        gfx != NULL) {
        int cw = FVP_CANVAS_W;
        int ch = FVP_CANVAS_H;
        const uint32_t *canvas;
        gfx_render(gfx);
        /* 截图也要带上引擎侧 UI 覆盖层（和屏幕上看到的一致）。 */
        if (title_active) {
            if (title_fade_active) {
                double half = (double)opts.title_fade_ms / 2.0;
                double p = (half > 0.0) ? title_fade_elapsed / half : 1.0;

                if (p > 1.0) {
                    p = ((double)opts.title_fade_ms - title_fade_elapsed) /
                        half;
                }
                if (p < 0.0) {
                    p = 0.0;
                }
                if (p > 1.0) {
                    p = 1.0;
                }
                gfx_fill_canvas(gfx, 255, 255, 255, (int)(p * 255.0));
            } else if (load_view_active) {
                if (load_view_graph[0] != '\0' && save_preview_ok) {
                    (void)gfx_draw_image_scaled(gfx, SAVE_PREVIEW_SLOT, 0, 0,
                                                1920, 1080);
                } else {
                    (void)gfx_fill_canvas(gfx, 0, 0, 0, 255);
                }
                if (load_view_line[0] != '\0') {
                    (void)gfx_draw_text_line(gfx, load_view_line, 120, 900, 32,
                                             255, 255, 255, 255);
                }
                (void)gfx_draw_text_line(gfx,
                                         "[PARTIAL RESTORE] visual + text only",
                                         56, 40, 32, 255, 210, 120, 255);
            } else if (save_list_active) {
                int li;

                /* 预览图与台词也要出现在截图里（和帧循环里同一套画法） */
                if (save_preview_ok) {
                    int sel = save_list.selected;

                    (void)gfx_draw_image_scaled(gfx, SAVE_PREVIEW_SLOT,
                                                1200, 640, 640, 360);
                    if (sel >= 0 && sel < save_list.count &&
                        save_list.items[sel].line[0] != '\0') {
                        (void)gfx_draw_text_line(gfx,
                                                 save_list.items[sel].line,
                                                 120, 1010, 26, 255, 255,
                                                 255, 255);
                    }
                }
                for (li = 0; li < save_list.count; ++li) {
                    char row[256];

                    fvp_savelist_row_text(&save_list, li, row,
                                          sizeof(row));
                    (void)gfx_draw_text_line(gfx, row,
                                             save_list.x + 16,
                                             save_list.y + li * save_list.row_h + 18,
                                             28, 225, 225, 230, 255);
                }
            } else {
                title_draw_overlay(gfx, &title, title_profile, title_hover);
            }
        }
        canvas = gfx_canvas(gfx, &cw, &ch);
        /* --shot-at 已经存过中间态时，结尾不要再覆盖同一路径 */
        if (gmenu.active && gfx != NULL) {
            draw_game_menu(gfx, &gmenu);
        }
        if (canvas != NULL && opts.screenshot[0] != L'\0' && !shot_taken) {
            write_bmp32(opts.screenshot, canvas, cw, ch);
        }
        /* 存档缩略图：把当前画面按 200x113 缩出来写 BMP（通道顺序对 box filter
         * 无所谓，写 BMP 时再按 BGR 排）。真存档里是裸 BGRA，这里只为人工对照。 */
        if (canvas != NULL && opts.thumb_shot[0] != L'\0') {
            const int tw = FVP_SAVE_THUMB_W_DEFAULT;
            const int th = FVP_SAVE_THUMB_H_DEFAULT;
            unsigned char *tmp =
                (unsigned char *)malloc((size_t)tw * th * 4u);
            uint32_t *pix =
                (uint32_t *)malloc((size_t)tw * th * sizeof(uint32_t));

            if (tmp != NULL && pix != NULL &&
                fvp_thumb_scale_bgra((const unsigned char *)canvas, cw, ch, tmp,
                                     tw, th)) {
                memcpy(pix, tmp, (size_t)tw * th * 4u);
                if (write_bmp32(opts.thumb_shot, pix, tw, th)) {
                    char u8[PATH_CAP * 3];

                    fvp_logf("thumb: wrote %s (%dx%d, 4 bytes per pixel)",
                             w2u(opts.thumb_shot, u8, sizeof(u8)), tw, th);
                }
            } else {
                fvp_logf("thumb: scaling failed (out of memory?)");
            }
            free(tmp);
            free(pix);
        }
        /* 存档预览：模板槽 + 当前时间 + 当前画面缩略图。 */
        if (canvas != NULL && opts.save_template[0] != L'\0' &&
            opts.save_preview[0] != L'\0') {
            write_save_preview(opts.save_template, opts.save_preview,
                               (const unsigned char *)canvas, cw, ch, &vm,
                               save_enc);
        }
    }

    /* ---------------- summary ---------------- */
    {
        int a_ok = 0;
        int a_sub = 0;
        int a_done = 0;
        int a_under = 0;
        unsigned long a_err = 0;
        char buf[2048];
        int n = 0;
        double run_seconds = now_sec() - run_started;
        double avg_present =
            perf.frames > 0 ? perf.present_sum / (double)perf.frames : 0.0;
        double avg_frame =
            perf.frames > 0 ? perf.frame_sum / (double)perf.frames : 0.0;

#define APPEND(...)                                                          \
    do {                                                                     \
        if (n < (int)sizeof(buf) - 1) {                                      \
            int m = snprintf(buf + n, sizeof(buf) - (size_t)n, __VA_ARGS__); \
            if (m > 0) {                                                     \
                n += m;                                                      \
            }                                                                \
            if (n > (int)sizeof(buf) - 1) {                                  \
                n = (int)sizeof(buf) - 1;                                    \
            }                                                                \
        }                                                                    \
    } while (0)

        fvp_audio_stats(audio, &a_ok, &a_sub, &a_done, &a_under, &a_err);
        APPEND("\n=== win32 shell summary ===\n");
        APPEND("run            %.2f s, %lu frames (%.2f fps)\n", run_seconds,
               perf.frames,
               run_seconds > 0 ? (double)perf.frames / run_seconds : 0.0);
        APPEND("startup        ready %.1f ms, first frame %.1f ms\n",
               (t_ready - g_start_time) * 1000.0,
               have_first_frame ? (t_first_frame - g_start_time) * 1000.0
                                : 0.0);
        APPEND("frame pacing   avg %.2f ms, max %.2f ms (target %.2f ms)\n",
               avg_frame, perf.frame_max, FVP_FRAME_DT * 1000.0);
        APPEND("gdi present    avg %.2f ms, p95 %.2f ms, max %.2f ms, "
               "slow(>20ms) %lu\n",
               avg_present, perf_percentile(&perf, 0.95), perf.present_max,
               perf.slow_frames);
        APPEND("vm             %llu steps total, %llu text lines, %llu threads "
               "left\n",
               (unsigned long long)vm.steps, (unsigned long long)vm.ntext,
               (unsigned long long)vm.nthreads);
        /* PrimHit(76)：脚本拿鼠标位置做命中测试的频率与命中率（真机才有意义）。 */
        APPEND("prim hit       %llu call(s), %llu hit(s)\n",
               (unsigned long long)vm.prim_hit_calls,
               (unsigned long long)vm.prim_hit_hits);
        /* 字形兜底：某套图集缺字时从别的图集缩放取（tofu=0 表示没有黑方块）。 */
        APPEND("glyphs         %d tofu, %d from fallback atlas\n",
               gfx_stats(gfx)->tofu_glyphs,
               gfx_stats(gfx)->fallback_glyphs);
        APPEND("text prims     %d drawn, %d bound (PrimSetText 86; mode %s)\n",
               gfx_stats(gfx)->text_prims, gfx_text_prim_bindings(gfx),
               opts.text_fixed_layout ? "fixed-layout (legacy)"
                                      : "prim-driven");
        APPEND("title menu     %s (profile=%s, align=%s, %d item(s), "
               "pitch %d, continue=%s (%d slot(s), %d readable), picked %s)\n",
               opts.title_menu ? "enabled" : "off",
               title_profile != NULL ? title_profile->game : "generic",
               (title_profile != NULL &&
                title_profile->align == FVP_TITLE_ALIGN_CENTER)
                   ? "centre" : "right",
               FVP_TITLE_ITEMS, title.pitch,
               title.enabled[FVP_TITLE_CONTINUE] ? "enabled" : "disabled",
               title_count_save_slots(opts.game_dir), save_list.count,
               title_picked >= 0
                   ? (title_profile != NULL
                          ? title_profile->items[title_picked].label
                          : fvp_title_label(title_picked))
                   : "-");
        if (gfx_stats(gfx)->ntofu_cp > 0) {
            int ti;

            APPEND("glyphs missing");
            for (ti = 0; ti < gfx_stats(gfx)->ntofu_cp; ++ti) {
                APPEND(" U+%04X", (unsigned)gfx_stats(gfx)->tofu_cp[ti]);
            }
            APPEND("\n");
        }
        APPEND("control        mask=%d pulse=%d cursor=%d pos=%d,%d "
               "(mask %llu / pulse %llu / change %llu / move %llu)\n",
               (int)vm.control_mask, (int)vm.pulse, vm.cursor_shape,
               vm.cursor_x, vm.cursor_y,
               (unsigned long long)vm.control_calls[0],
               (unsigned long long)vm.control_calls[1],
               (unsigned long long)vm.control_calls[2],
               (unsigned long long)vm.control_calls[3]);
        APPEND("parts          motion %llu / pause %llu / stop %llu call(s) "
               "; rgb %llu call(s) ; group move %llu call(s)\n",
               (unsigned long long)vm.parts_motion_calls,
               (unsigned long long)vm.parts_motion_pause_calls,
               (unsigned long long)vm.parts_motion_stop_calls,
               (unsigned long long)vm.parts_rgb_calls,
               (unsigned long long)vm.prim_group_move_calls);
        APPEND("snow           layer=%d,%d (start %llu / stop %llu), prim "
               "%llu call(s)\n", (int)vm.snow_on[0], (int)vm.snow_on[1],
               (unsigned long long)vm.snow_start_calls,
               (unsigned long long)vm.snow_stop_calls,
               (unsigned long long)vm.prim_snow_calls);
        if (vm.snow_calls > 0) {
            int si;

            APPEND("snow full      %d call(s), layer=%d, arg2..14 =",
                   vm.snow_calls, vm.snow_layer);
            for (si = 1; si < 14; ++si) {
                APPEND(" %d", vm.snow_vals[si]);
            }
            APPEND(", opt mask=0x%x\n", (unsigned)vm.snow_opt_mask);
        }
        APPEND("cursor         show=%d ; exit dialog %llu call(s) ; movie "
               "stop %llu call(s)\n", (int)vm.cursor_show,
               (unsigned long long)vm.exit_dialog_calls,
               (unsigned long long)vm.movie_stop_calls);
        APPEND("input          click=%d repeat=%d flash=%llu setclick=%llu\n",
               (int)vm.input_click, vm.input_repeat,
               (unsigned long long)vm.input_flash_calls,
               (unsigned long long)vm.input_setclick_calls);
        APPEND("pause          text %llu call(s), motion %llu call(s)\n",
               (unsigned long long)vm.text_pause_calls,
               (unsigned long long)vm.motion_pause_calls);
        APPEND("fonts          %d name(s), current=%d\n",
               fvp_vm_font_count(&vm), fvp_vm_font_get(&vm));
        APPEND("save/load      request slot=%d (load %llu call(s), save "
               "%llu call(s)); shell did %d write(s), refused %d load(s)\n",
               vm.request_slot, (unsigned long long)vm.load_calls,
               (unsigned long long)vm.save_calls, save_writes,
               load_requests);
        APPEND("rand           state=%u ; text repaint %llu call(s)\n",
               (unsigned)vm.rand_state,
               (unsigned long long)vm.text_repaint_calls);
        APPEND("threads        raise %llu call(s), last ms=%d, woken %llu\n",
               (unsigned long long)vm.thread_raise_calls, vm.thread_raise_ms,
               (unsigned long long)vm.thread_raise_woken);
        APPEND("lip            anim %llu call(s) id=%d mode=%d stop %llu ; sync %llu "
               "call(s) id=%d on=%d\n", (unsigned long long)vm.lip_anim_calls,
               vm.lip_anim_id, vm.lip_anim_mode,
               (unsigned long long)vm.lip_anim_stop_calls,
               (unsigned long long)vm.lip_sync_calls, vm.lip_sync_id,
               vm.lip_sync_on);
        APPEND("gaiji          %llu call(s), size=%d name=%s / %s\n",
               (unsigned long long)vm.gaiji_calls, vm.gaiji_size,
               vm.gaiji_name1 != NULL ? vm.gaiji_name1 : "-",
               vm.gaiji_name2 != NULL ? vm.gaiji_name2 : "-");
        APPEND("v3d            %llu call(s), time=%d ms mode=%d\n",
               (unsigned long long)vm.v3d_calls, vm.v3d_time_ms, vm.v3d_mode);
        APPEND("window         mode=%d state=%d (%llu call(s)); exit mode=%d "
               "(%llu call(s))\n", vm.window_mode_last, vm.window_state,
               (unsigned long long)vm.window_mode_calls, vm.exit_mode_last,
               (unsigned long long)vm.exit_mode_calls);
        APPEND("text buff      %llu call(s)\n",
               (unsigned long long)vm.text_buff_calls);
        {
            int li;

            for (li = 0; li < GFX_TEXT_MAX; ++li) {
                int oa = 0;
                int ob = 0;

                if (gfx_text_get_out_size(gfx, li, &oa, &ob)) {
                    APPEND("text out       layer %d: a=%d b=%d (TextOutSize)\n",
                           li, oa, ob);
                }
            }
        }
        APPEND("graph rgb      %llu call(s), folder=%s (folder calls %llu)\n",
               (unsigned long long)vm.graph_rgb_calls,
               vm.proj_folder != NULL ? vm.proj_folder : "-",
               (unsigned long long)vm.proj_folder_calls);
        APPEND("history        count=%u pos=%u filled=%d set=%llu\n",
               (unsigned)vm.history.count, (unsigned)vm.history.pos,
               fvp_history_filled(&vm.history),
               (unsigned long long)vm.history.sets);
        APPEND("audio          ok=%d submitted=%d completed=%d underruns=%d\n",
               a_ok, a_sub, a_done, a_under);
        /* 真机上仍然没有语义的命令（fvm 里的直方图会把 gfx 命令也算进去，
         * 因为 fvm 不挂 gfx；这里才是「接了 gfx/音频之后还剩哪些桩」）。 */
        if (vm.nunknown > 0) {
            size_t ui;
            size_t shown_u = opts.unknown_all ? vm.nunknown : 12u;

            if (shown_u > vm.nunknown) {
                shown_u = vm.nunknown;
            }
            if (fvp_vm_stalled(&vm)) {
            APPEND("stall          pc=0x%x after %llu steps without a syscall\n",
                   (unsigned)vm.stall_pc, (unsigned long long)vm.stall_span);
        } else {
            APPEND("stall          none\n");
        }
        APPEND("unimpl cmds    %llu distinct:", (unsigned long long)vm.nunknown);
            for (ui = 0; ui < shown_u; ++ui) {
                uint16_t cid = vm.unknown_order[ui];

                APPEND(" %u×%lu", (unsigned)cid,
                       (unsigned long)vm.unknown_count[cid]);
            }
            APPEND("%s\n", opts.unknown_all ? "" : " (top 12)");
        } else {
            APPEND("unimpl cmds    none\n");
        }
        APPEND("exit           %s\n",
               exit_auto ? "run-seconds" :
               exit_script ? "script-finished" :
               win.quit ? "window/ESC" : "error");
        buf[sizeof(buf) - 1] = '\0';
        fvp_log_raw(buf);
#undef APPEND
    }
    fvp_logf("exit: code=%d threads=%llu steps=%llu", exit_code,
             (unsigned long long)vm.nthreads,
             (unsigned long long)vm.steps);
    if (!scene_dumped && opts.dump_scene[0] != L'\0' && gfx != NULL &&
        opts.dump_scene_prim <= 0) {
        /* 没给 --dump-scene-at：退出时把最后一帧导出（同样在 gfx_destroy 之前，
         * 因为是 gfx 自己的状态）。--dump-scene-prim 时**不**在这儿兜底：
         * 条件没等到就不该产出一个"看起来对"的帧。 */
        char u8p[PATH_CAP * 3];

        scene_dumped = 1;
        if (gfx_scene_export(gfx, w2u(opts.dump_scene, u8p, sizeof(u8p)))) {
            fvp_logf("scene: %s (exit frame)", u8p);
        } else {
            fvp_logf("scene: cannot write %s", u8p);
        }
    }
    if (opts.dump_globals_path != NULL) {
        FILE *gf = _wfopen(opts.dump_globals_path, L"wb");
        int gi;

        if (gf != NULL) {
            /* 格式：`index type value`（type 0=int 1=float 2=str 3=null 4=bool）。
             * 早期版本只写 int，导致"值是字符串"的全局看起来像"没赋值" ——
             * OPTION 取值（g2799/g2805/…）就吃过这个误判的亏。 */
            for (gi = 0; gi < FVP_GLOBAL_COUNT; ++gi) {
                const FvpValue *gv = &vm.globals[gi];

                if (gv->type == (uint8_t)FVP_INT) {
                    if (gv->i == 0) {
                        continue;
                    }
                    fprintf(gf, "%d 0 %lld\n", gi, (long long)gv->i);
                } else if (gv->type == (uint8_t)FVP_FLOAT) {
                    fprintf(gf, "%d 1 %g\n", gi, (double)gv->f);
                } else if (gv->type == (uint8_t)FVP_STR &&
                           gv->str != NULL && gv->str->len > 0) {
                    size_t k;

                    fprintf(gf, "%d 2 ", gi);
                    for (k = 0; k < gv->str->len; ++k) {
                        unsigned char c = (unsigned char)gv->str->data[k];

                        if (c == 0x5C) {
                            fprintf(gf, "\\\\");
                        } else if (c == 0x0A) {
                            fprintf(gf, "\\n");
                        } else if (c < 0x20) {
                            fprintf(gf, "\\x%02x", (unsigned)c);
                        } else {
                            fputc((int)c, gf);
                        }
                    }
                    fputc(0x0A, gf);
                } else if (gv->type == (uint8_t)FVP_BOOL) {
                    fprintf(gf, "%d 4 %lld\n", gi, (long long)gv->i);
                }
            }
            fclose(gf);
            fvp_logf("globals -> %ls", opts.dump_globals_path);
        }
    }
    if (opts.dump_prims) {
        /* --dump-prims：退出时把"活着"的图元打一遍（id/type/draw/alpha/
         * parent/xy/wh/graph/tw）。用来回答"标题菜单那几个图元到底在不在、
         * 在不在组里、是不是可见"。 */
        fvp_log_raw("--- prims ---\n");
        gfx_debug_dump_prims(gfx, fvp_log_stream());
        fvp_log_raw("--- end prims ---\n");
    }

    /* ---------------- cleanup ---------------- */
    fvp_audio_stop(audio);
    if (gfx != NULL) {
        gfx_destroy(gfx);
        gfx = NULL;
    }
#if !defined(FVP_STUB_GFX)
    if (archive_host != NULL) {
        gfx_archive_host_destroy(archive_host);
        archive_host = NULL;
    }
    {
        int i;
        for (i = 0; i < nfonts_loaded; ++i) {
            gfx_font_free(fonts[i]);
        }
    }
#endif
    fvp_win32_destroy(&win);
    fvp_vm_free(&vm);
    fvp_hcb_free(&hcb);
    snd_destroy(snd);
    timeEndPeriod(1);
    fvp_log_close();
    LocalFree(argv);
    (void)verbose;
    CoUninitialize();
    return exit_code;
}