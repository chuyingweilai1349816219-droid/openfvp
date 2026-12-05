/* FVP 无窗口（headless）外壳 —— 跨平台验证用的参考平台外壳。
 *
 * 它做三件事，全部与 Win32 无关：
 *   1. 用 src/platform/platform.h 的 OS 缝（时钟/日志/读文件）；
 *   2. 加载 .hcb、初始化 VM、**挂上可移植渲染层** src/gfx.c（离屏 1920x1080）；
 *   3. 跑 N 条指令后把画布写成 BMP，并可把文本行写成文件。
 *
 * 用途：
 *   - 证明"核心 + 渲染层"在没有窗口/没有 D3D/没有 Win32 的环境里也能跑；
 *   - 给 CI 一条不依赖桌面的冒烟路径（`make headless`）；
 *   - 和 `fvm` 的文本输出做逐字节对照（同一份脚本、同样步数）。
 *
 * 注意：没有窗口、没有输入、没有音频。真正的桌面体验仍由 src/platform/win32 提供。
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "encoding.h"
#include "gfx.h"
#include "hcb.h"
#include "platform.h"
#include "save.h"
#include "save_vm.h"
#include "vm.h"

#define CANVAS_W 1920
#define CANVAS_H 1080

static void usage(FILE *f, const char *argv0)
{
    fprintf(f, "usage: %s <script.hcb> [options]\n", argv0);
    fprintf(f, "  --enc cp932|gbk   script text encoding (default cp932)\n");
    fprintf(f, "  --steps N         instruction budget (default 200000)\n");
    fprintf(f, "  --text-out FILE   write the text lines as they appear\\n");
    fprintf(f, "  --text-out-steps FILE  same lines, prefixed with the VM step number\\n");
    fprintf(f, "  --pctrace FILE    write one executed pc per line (diagnostics)\\n");
    fprintf(f, "  --screenshot FILE write the canvas as a 32-bit BMP\n");
    fprintf(f, "  --savebin FILE    seed globals from a save/save.bin\n");
    fprintf(f, "  --dump-scene FILE export the FVPS v4 scene "
               "(input for bin/fvp.exe --scene)\n");
    fprintf(f, "  --quiet           do not echo text\n");
    fprintf(f, "  --typed-bool      comparisons push FVP_BOOL, jmpcond judges "
               "by type only (exe 0x445A30; int 0 is true)\n");
    fprintf(f, "  --bool-type       faithful bool semantics "
               "(comparisons push FVP_NULL for false; changes output)\n");
    fprintf(f, "  --faithful-ops    execute op 0x08/0x09, pushtemp and the "
               "DissolveWait/Motion*Test returns as the exe bytes say "
               "(ref/exe-vm-ops.json)\n");
    fprintf(f, "  --primhit-all     PrimHit always answers hit "
               "(diagnostic: push the script past the title menu)\n");
    fprintf(f, "  --click N         synthetic click every N steps\n");
    fprintf(f, "  --seed-global N=V  set script global N to V before running "
               "(debug aid, repeatable)\n");
    fprintf(f, "  --input-script FILE  step-triggered input masks "
               "(lines: step=N mask=0xM [key=0xK] [hold=K])\n");
    fprintf(f, "  --frame-hash-log FILE  per rendered frame, write a "
               "canvas FNV-1a fingerprint (render determinism)\n");
    fprintf(f, "  --dump-prims FILE  per rendered frame, dump every prim "
               "state (no asset content)\n");
    fprintf(f, "  --dump-text-prims FILE  per rendered frame, dump the "
               "type-5 text prim geometry (no asset content)\n");
    fprintf(f, "  --pause-every N   start a no-input window every N steps\n");
    fprintf(f, "  --pause-len N     length of that window in steps "
               "(reading pause shell model)\n");
    fprintf(f, "  --frame-every N   shell clock model: advance the virtual clock by "
               "--frame-ms every N VM steps (0 = off; the original takes "
               "frame time from timeGetTime)\n");
    fprintf(f, "  --screenshot-text-dir DIR  save a BMP per frame that "
               "actually drew text\n");
    fprintf(f, "  --screenshot-text-max N  cap those BMPs (default 12)\n");
    fprintf(f, "  --sprite-anchor M  standing sprite placement: centre "
               "(legacy) | exe (1:1) | head (header=centre) | bottom (feet at canvas bottom) | chain (header ignored)\n");
    fprintf(f, "  --font FILE       load a GFXF bitmap font atlas "
               "(bin/gfx-font-NN.bin; repeatable)\n");
    fprintf(f, "  --render-every N  render one frame every N steps "
               "(text drawing diagnostics)\n");
    fprintf(f, "  --screenshot-on-text FILE  write a BMP at the first "
               "frame that actually drew text\n");
    fprintf(f, "  --click-masks A,B,C  rotate the click bitmask over clicks\n");
    fprintf(f, "  --key-follow-click  InputGetState follows the synthetic "
               "click (gives press/release edges)\n");
    fprintf(f, "  --click-mask-alt N  alternate click bitmask every other "
               "click (-1 = off)\n");
    fprintf(f, "  --click-hold N    hold the synthetic click for N steps "
               "(a real frame is one mask; default 1)\n");
    fprintf(f, "  --click-mask N    synthetic click bitmask (default 0x0B)\n");
    fprintf(f, "  --menu-mask N     bitmask for every menu_every-th click\n"
               "                    (default 0x200 = bit 9, script menu key)\n");
    fprintf(f, "  --menu-every N    inject the menu mask every N clicks (0 = off)\n");
    fprintf(f, "  --cursor-jitter    nudge the synthetic cursor by 1px every VM "
               "slice (the script only re-checks hover when the cursor moves)\n");
    fprintf(f, "  --key-mask N      fix InputGetState(34) to N\n");
    fprintf(f, "  --dump-globals FILE  write \"index value\" lines for set globals\n");
    fprintf(f, "  --exe-frames      single-stack frame model (exe 0x44473D: sp = marker - A)\n");
    fprintf(f, "  --exe-cmp         0x25/0x27 use the exe polarity (see src/vm.h)\n");
    fprintf(f, "  --null-unset      an unset global reads null (exe zero-initialised array)\n");
    fprintf(f, "  --text-fixed-layout  legacy text layout (synthetic box;\n");
    fprintf(f, "                    used by tests/verify_headless.py to exercise\n");
    fprintf(f, "                    the renderer without an asset host)\n");
}

/* 把非零的 int 全局变量写成 "index value" 行（与 bin/fvm.exe --dump-globals 同格式）。
 * 用途：脚本侧 UI 的门控大量依赖 global（标题确认分支 0x5946B 判 `g236 == 1`、
 * 菜单入口 0x3AF5C 判 `g124`），没有全局快照就只能猜。 */
/* --globals-log 的"上一次采样区间"游标（0 = 还没采过）。 */
static unsigned long long gl_last_bucket = 0;

static int headless_dump_globals(const char *path, const FvpVM *vm)
{
    FILE *f;
    int i;

    f = fopen(path, "wb");
    if (f == NULL) {
        return 0;
    }
    for (i = 0; i < FVP_GLOBAL_COUNT; ++i) {
        if (vm->globals[i].type != (uint8_t)FVP_INT) {
            continue;
        }
        if (vm->globals[i].i == 0) {
            continue;
        }
        fprintf(f, "%d %lld\n", i, (long long)vm->globals[i].i);
    }
    fclose(f);
    return 1;
}

/* 32 位 BMP（自上而下，BGRA 源画布转 BGR，alpha 丢）。返回 1 成功。 */
static int write_bmp(const char *path, const unsigned char *rgba, int w, int h)
{
    FILE *f;
    unsigned char hdr[54];
    int stride = (w * 3 + 3) & ~3;
    int bytes = stride * h;
    unsigned char pad[3] = {0, 0, 0};
    int y;

    if (path == NULL || rgba == NULL || w <= 0 || h <= 0) {
        return 0;
    }
    f = fopen(path, "wb");
    if (f == NULL) {
        return 0;
    }
    memset(hdr, 0, sizeof hdr);
    hdr[0] = 'B';
    hdr[1] = 'M';
    hdr[2] = (unsigned char)((54 + bytes) & 0xFF);
    hdr[3] = (unsigned char)(((54 + bytes) >> 8) & 0xFF);
    hdr[4] = (unsigned char)(((54 + bytes) >> 16) & 0xFF);
    hdr[5] = (unsigned char)(((54 + bytes) >> 24) & 0xFF);
    hdr[10] = 54;
    hdr[14] = 40;
    hdr[18] = (unsigned char)(w & 0xFF);
    hdr[19] = (unsigned char)((w >> 8) & 0xFF);
    hdr[20] = (unsigned char)((w >> 16) & 0xFF);
    hdr[21] = (unsigned char)((w >> 24) & 0xFF);
    hdr[22] = (unsigned char)(h & 0xFF);
    hdr[23] = (unsigned char)((h >> 8) & 0xFF);
    hdr[24] = (unsigned char)((h >> 16) & 0xFF);
    hdr[25] = (unsigned char)((h >> 24) & 0xFF);
    hdr[26] = 1;
    hdr[28] = 24; /* bpp */
    hdr[34] = (unsigned char)(bytes & 0xFF);
    hdr[35] = (unsigned char)((bytes >> 8) & 0xFF);
    hdr[36] = (unsigned char)((bytes >> 16) & 0xFF);
    hdr[37] = (unsigned char)((bytes >> 24) & 0xFF);
    if (fwrite(hdr, 1, sizeof hdr, f) != sizeof hdr) {
        fclose(f);
        return 0;
    }
    for (y = h - 1; y >= 0; --y) {
        const unsigned char *row = rgba + (size_t)y * (size_t)w * 4u;
        int x;

        for (x = 0; x < w; ++x) {
            unsigned char bgr[3];

            bgr[0] = row[x * 4 + 2];
            bgr[1] = row[x * 4 + 1];
            bgr[2] = row[x * 4 + 0];
            if (fwrite(bgr, 1, 3, f) != 3) {
                fclose(f);
                return 0;
            }
        }
        if (stride > w * 3) {
            if (fwrite(pad, 1, (size_t)(stride - w * 3), f) !=
                (size_t)(stride - w * 3)) {
                fclose(f);
                return 0;
            }
        }
    }
    fclose(f);
    return 1;
}

/* 收集 on_text 回调的文本行，最后一次性写文件（与 fvm --text-out 的格式一致）。 */
typedef struct {
    FILE *f;
    int lines;
    FILE *steps;      /* --text-out-steps：每行带 VM 步数，便于定位某句台词出现在哪一步 */
    FvpVM *vm;
} TextSink;

static void text_sink(void *ud, int layer, const char *text, int clear)
{
    TextSink *sink = (TextSink *)ud;

    (void)clear;
    /* 两路 sink 各自独立：早期实现要求 --text-out 同时在场才写 steps，
     * 于是只给 --text-out-steps 时文件永远是空的（第 473 轮实测发现）。
     * 现在任一路给到就写对应文件。 */
    if (sink == NULL || text == NULL) {
        return;
    }
    if (sink->f != NULL) {
        fprintf(sink->f, "[%d] %s\r\n", layer, text);
    }
    if (sink->steps != NULL && sink->vm != NULL) {
        fprintf(sink->steps, "%llu\t[%d] %s\n",
                (unsigned long long)sink->vm->steps, layer, text);
    }
    sink->lines += 1;
}

/* --savebin：把 save/save.bin 里已确证的全局变量灌进 VM（与 fvm 的 --savebin 同义）。
 * 用来验证“原版首次启动会读存档”这个环境差异是否影响脚本分支。 */
static int headless_seed_globals(const char *path, FvpVM *vm)
{
    FvpSaveBin sb;
    FvpSaveGlobalsStats st;
    int written;

    memset(&sb, 0, sizeof sb);
    if (!fvp_save_bin_load_file(&sb, path)) {
        fprintf(stderr, "fvp-headless: %s is not a valid save.bin\n", path);
        return 0;
    }
    written = fvp_save_globals_apply(&sb, vm->globals, FVP_GLOBAL_COUNT, &st);
    {
        int flag_bytes = fvp_save_flags_apply(&sb, vm->flags, FVP_FLAG_BYTES);

        printf("save.bin: %d records, %d int applied, %d unknown(type1), "
               "%d unset, %d flags bit(s) set\n",
               st.total, written, st.unknown, st.unset,
               fvp_flag_count(vm->flags));
        (void)flag_bytes;
    }
    fvp_save_bin_free(&sb);
    return 1;
}

int main(int argc, char **argv)
{
    const char *script = NULL;
    const char *encname = "cp932";
    const char *text_out = NULL;
    const char *pctrace = NULL;
    const char *shot = NULL;
    const char *text_steps = NULL;
    const char *savebin = NULL;
    const char *dump_scene = NULL; /* --dump-scene: 导出 FVPS v4 场景（--scene 的输入） */
    TextSink sink;
    unsigned long long steps = 200000ULL;
    unsigned long long click = 0;
    int quiet = 0;
    int text_fixed = 0;
    int primhit_all = 0;
    int bool_type = 0;
    int typed_bool = 0;   /* --typed-bool：比较压 FVP_BOOL，jmpcond 只看类型 */ /* --bool-type：原版的“类型即真假”语义（默认关，影响冻结基线） */ /* --primhit-all：诊断用，PrimHit 一律命中 */
    int cmp_matrix = 0; /* --cmp-matrix：只换 0x22..0x27 的类型对矩阵 */
    int64_t key_mask = 0; /* --key-mask：InputGetState(34) 的固定掩码 */
    int cursor_jitter = 0; /* --cursor-jitter：每块 VM 后把光标 ±1px，模拟鼠标移动 */
    /* --frame-ms M / --frame-every N：外壳时间模型（见 src/vm.h 的字段注释）。
     * 原版每帧的时间来自真实墙钟 timeGetTime 前后之差；headless 尽量快地跑，
     * 没有真实帧长，所以给一个显式模型：每 N 步算一帧、每帧 M 毫秒。
     * 默认 0/0 = 关闭（冻结基线不受影响）。 */
    uint64_t clock_frame_every = 0;
    int jitter_x = 0;      /* 光标基准 x（jitter 用；在 FVP_CURSOR 解析后赋值） */
    int click_hold = 1;    /* --click-hold N：合成点击持续 N 步（模拟一帧宽度） */
    int click_mask_alt = -1; /* --click-mask-alt N：交替掩码（-1 = 关闭） */
    int key_follow_click = 0; /* --key-follow-click：InputGetState 跟随合成点击 */
    long render_every = 0;   /* --render-every N：每 N 步渲染一帧（诊断文本绘制） */
    const char *shot_on_text = NULL; /* --screenshot-on-text FILE */
    long pause_every = 0;       /* --pause-every N：每 N 步一个无输入窗口 */
    long pause_len = 0;         /* --pause-len N：窗口长度（步） */
    const char *shot_text_dir = NULL; /* --screenshot-text-dir DIR */
    const char *dump_text_prims = NULL; /* --dump-text-prims FILE */
    const char *dump_prims = NULL; /* --dump-prims FILE（全图元） */
    const char *frame_hash_log = NULL; /* --frame-hash-log FILE（每帧画布 FNV-1a） */
    FILE *tp_f = NULL;                  /* --dump-text-prims 打开的文件 */
    FILE *pr_f = NULL;                  /* --dump-prims 打开的文件 */
    FILE *fh_f = NULL;                  /* --frame-hash-log 打开的文件 */
    /* --input-script FILE：按 VM 步号下发掩码，格式每行 `step=N mask=0xM [hold=K]`
     * （hold 默认 400 步）。用于让"先跑剧情、再按菜单键"完全可复现。 */
    const char *input_script = NULL;
    struct { uint64_t step; int mask; int hold; int key; } in_entries[16384];
    int cli_masks[16];
    int cli_mask_n = 0;
    int in_n = 0;
    int in_idx = 0;
    int shot_text_max = 12;
    /* --shot-text-from-step N：只在第 N 步之后才存"每帧文本截图"。
     * 用途：回想（BACKLOG）这类界面在 3M 步之后才出现，前面的对话帧会先把上限吃光。 */
    unsigned long long shot_text_from = 0;
    int shot_text_n = 0;
    /* -1 = 用引擎默认（chain），>=0 = 显式覆盖（0..4）。 */
    int sprite_anchor = -1; /* --sprite-anchor centre|exe|head|bottom|chain */
    const char *font_paths[8]; /* --font FILE（可重复）：GFXF 位图字体图集 */
    int font_n = 0;
    int shot_on_text_done = 0;
    int click_masks[16];
    int click_mask_n = 0; /* --click-masks a,b,c：按点击轮播的掩码表 */
    /* --seed-global N=V（可重复）：在跑脚本之前给脚本全局赋值。
     * 纯调试用（与 --primhit-all / --skip-to-story 同类）：例如把标题的
     * "标题还在"标志清掉（第 348/349 轮已证交棒标志是 g10/g74），就能在
     * 不点菜单的情况下直接跑到正文/回想界面去验证引擎。*/
    int seed_globals[32][2];
    int seed_global_n = 0;
    const char *dump_globals = NULL; /* --dump-globals FILE */
    /* --globals-log FILE [--globals-log-every N]：每 N 步把**有变化的**全局量
     * 写一行 "step=N gINDEX=value"。用途：回答"回想界面里的滚动/悬停到底
     * 存在哪个 global 上"（第 429 轮）。 */
    /* --wheel-at STEP:DELTA（可重复）：在第 STEP 步之后给滚轮累加器加 DELTA
     * （120 = 一格）。**外壳模型**：原版的滚轮来自窗口消息，headless 没有；
     * 这里只用于验证"脚本侧滚轮分支"是否能被驱动（回想界面滚动）。 */
    struct { unsigned long long step; int delta; int done; } wheel_at[8];
    int wheel_at_n = 0;
    /* --wheel-burst STEP:DELTA:PERIOD:COUNT：从 STEP 起每 PERIOD 步注入一次 DELTA，共 COUNT 次。
     * 为什么要连发：滚轮是**取走语义**且被 16 处轮询（剧情分发器/菜单门控先取走），
     * 单次注入到不了回想执行器（第 434 轮实测）。仍是**外壳模型**。 */
    struct { unsigned long long step, period; int delta, count, sent, idx; } wheel_burst[4];
    int wheel_burst_n = 0;
    const char *globals_log = NULL;
    unsigned long long globals_log_every = 10000;
    int faithful_ops = 0; /* --faithful-ops：按 exe 字节执行 0x08/0x09 等（见 ref/exe-vm-ops.json） */
    int exe_frames = 0;  /* --exe-frames：单一栈帧模型（exe 0x44473D） */
    int exe_cmp = 0;     /* --exe-cmp：0x25/0x27 按 exe 极性 */
    int null_unset = 0;  /* --null-unset：未赋值 global 读 null */
    int legacy_frames = 0;  /* 默认沿用 headless 原有行为（exe 单一栈）；--legacy-frames 切回 */
    int click_mask = 0x0B;
    int menu_mask = 0x200;   /* 位 9：脚本 0x3AF6B 认定的菜单键（外壳模型） */
    int menu_every = 0;      /* 0 = 不注入（默认，冻结基线不受影响） */
    int frame_ms = 16;
    int i;
    FvpEncoding enc = FVP_ENC_CP932;
    char err[512];
    FvpHcb hcb;
    FvpVM vm;
    Gfx *gfx;
    double t0;
    uint64_t done;

    for (i = 1; i < argc; ++i) {
        const char *a = argv[i];

        if (strcmp(a, "--enc") == 0 && i + 1 < argc) {
            encname = argv[++i];
        } else if (strcmp(a, "--steps") == 0 && i + 1 < argc) {
            steps = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(a, "--pctrace") == 0 && i + 1 < argc) {
        pctrace = argv[++i];
    } else if (strcmp(a, "--text-out") == 0 && i + 1 < argc) {
            text_out = argv[++i];
        } else if (strcmp(a, "--screenshot") == 0 && i + 1 < argc) {
            shot = argv[++i];
        } else if (strcmp(a, "--text-out-steps") == 0 && i + 1 < argc) {
            text_steps = argv[++i];
        } else if (strcmp(a, "--savebin") == 0 && i + 1 < argc) {
            savebin = argv[++i];
        } else if (strcmp(a, "--dump-scene") == 0 && i + 1 < argc) {
            dump_scene = argv[++i];
        } else if (strcmp(a, "--frame-ms") == 0 && i + 1 < argc) {
            frame_ms = (int)strtol(argv[++i], NULL, 0);
        } else if (strcmp(a, "--click-mask") == 0 && i + 1 < argc) {
            click_mask = (int)strtol(argv[++i], NULL, 0);
        } else if (strcmp(a, "--click") == 0 && i + 1 < argc) {
            click = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(a, "--menu-mask") == 0 && i + 1 < argc) {
            menu_mask = (int)strtol(argv[++i], NULL, 0);
        } else if (strcmp(a, "--menu-every") == 0 && i + 1 < argc) {
            menu_every = (int)strtol(argv[++i], NULL, 0);
        } else if (strcmp(a, "--text-fixed-layout") == 0) {
            text_fixed = 1;
        } else if (strcmp(a, "--primhit-all") == 0) {
            primhit_all = 1;
        } else if (strcmp(a, "--seed-global") == 0 && i + 1 < argc) {
            int idx = -1;
            long long val = 0;

            if (sscanf(argv[++i], "%d=%lld", &idx, &val) == 2 &&
                idx >= 0 && idx < FVP_GLOBAL_COUNT && seed_global_n < 32) {
                seed_globals[seed_global_n][0] = idx;
                seed_globals[seed_global_n][1] = (int)val;
                seed_global_n += 1;
            } else {
                fprintf(stderr, "fvp-headless: bad --seed-global %s\n",
                        argv[i]);
            }
        } else if (strcmp(a, "--input-script") == 0 && i + 1 < argc) {
            input_script = argv[++i];
        } else if (strcmp(a, "--frame-hash-log") == 0 && i + 1 < argc) {
            frame_hash_log = argv[++i];
        } else if (strcmp(a, "--dump-prims") == 0 && i + 1 < argc) {
            dump_prims = argv[++i];
        } else if (strcmp(a, "--dump-text-prims") == 0 && i + 1 < argc) {
            dump_text_prims = argv[++i];
        } else if (strcmp(a, "--pause-every") == 0 && i + 1 < argc) {
            pause_every = strtol(argv[++i], NULL, 0);
        } else if (strcmp(a, "--pause-len") == 0 && i + 1 < argc) {
            pause_len = strtol(argv[++i], NULL, 0);
        } else if (strcmp(a, "--frame-every") == 0 && i + 1 < argc) {
            clock_frame_every = strtoull(argv[++i], NULL, 0);
        } else if (strcmp(a, "--screenshot-text-dir") == 0 && i + 1 < argc) {
            shot_text_dir = argv[++i];
        } else if (strcmp(a, "--shot-text-from-step") == 0 && i + 1 < argc) {
            shot_text_from = strtoull(argv[++i], NULL, 0);
        } else if (strcmp(a, "--screenshot-text-max") == 0 && i + 1 < argc) {
            shot_text_max = (int)strtol(argv[++i], NULL, 0);
        } else if (strcmp(a, "--sprite-anchor") == 0 && i + 1 < argc) {
            const char *m = argv[++i];

            if (strcmp(m, "exe") == 0) {
                sprite_anchor = 1;
            } else if (strcmp(m, "head") == 0) {
                sprite_anchor = 2;
            } else if (strcmp(m, "bottom") == 0) {
                sprite_anchor = 3;
            } else if (strcmp(m, "chain") == 0) {
                sprite_anchor = 4;
            } else {
                sprite_anchor = 0;
            }
        } else if (strcmp(a, "--font") == 0 && i + 1 < argc) {
            if (font_n < 8) {
                font_paths[font_n++] = argv[++i];
            } else {
                ++i;
            }
        } else if (strcmp(a, "--render-every") == 0 && i + 1 < argc) {
            render_every = strtol(argv[++i], NULL, 0);
        } else if (strcmp(a, "--screenshot-on-text") == 0 && i + 1 < argc) {
            shot_on_text = argv[++i];
        } else if (strcmp(a, "--click-masks") == 0 && i + 1 < argc) {
            const char *list = argv[++i];
            const char *p = list;

            click_mask_n = 0;
            while (*p != '\0' && click_mask_n < 16) {
                char *end = NULL;
                long v = strtol(p, &end, 0);

                if (end == p) {
                    break;
                }
                click_masks[click_mask_n++] = (int)v;
                p = end;
                if (*p == ',') {
                    ++p;
                }
            }
        } else if (strcmp(a, "--key-follow-click") == 0) {
            key_follow_click = 1;
        } else if (strcmp(a, "--click-mask-alt") == 0 && i + 1 < argc) {
            click_mask_alt = (int)strtol(argv[++i], NULL, 0);
        } else if (strcmp(a, "--click-hold") == 0 && i + 1 < argc) {
            click_hold = (int)strtol(argv[++i], NULL, 0);
        } else if (strcmp(a, "--cursor-jitter") == 0) {
            cursor_jitter = 1;
        } else if (strcmp(a, "--wheel-burst") == 0 && i + 1 < argc &&
                   wheel_burst_n < 4) {
            unsigned long long st = 0, period = 0;
            int delta = 0, count = 0;

            if (sscanf(argv[++i], "%llu:%d:%llu:%d", &st, &delta, &period,
                       &count) == 4) {
                if (period == 0) {
                    period = 1;
                }
                wheel_burst[wheel_burst_n].step = st;
                wheel_burst[wheel_burst_n].delta = delta;
                wheel_burst[wheel_burst_n].period = period;
                wheel_burst[wheel_burst_n].count = count;
                wheel_burst[wheel_burst_n].sent = 0;
                wheel_burst[wheel_burst_n].idx = 0;
                wheel_burst_n += 1;
            }
        } else if (strcmp(a, "--wheel-at") == 0 && i + 1 < argc) {
            if (wheel_at_n < 8) {
                const char *spec = argv[++i];
                const char *colon = strchr(spec, ':');

                if (colon != NULL) {
                    wheel_at[wheel_at_n].step = strtoull(spec, NULL, 0);
                    wheel_at[wheel_at_n].delta = atoi(colon + 1);
                    wheel_at[wheel_at_n].done = 0;
                    wheel_at_n += 1;
                }
            }
        } else if (strcmp(a, "--globals-log") == 0 && i + 1 < argc) {
            globals_log = argv[++i];
        } else if (strcmp(a, "--globals-log-every") == 0 && i + 1 < argc) {
            globals_log_every = strtoull(argv[++i], NULL, 0);
            if (globals_log_every == 0) {
                globals_log_every = 10000;
            }
        } else if (strcmp(a, "--dump-globals") == 0 && i + 1 < argc) {
            dump_globals = argv[++i];
        } else if (strcmp(a, "--key-mask") == 0 && i + 1 < argc) {
            key_mask = strtoll(argv[++i], NULL, 0);
        } else if (strcmp(a, "--typed-bool") == 0) {
            typed_bool = 1;
        } else if (strcmp(a, "--bool-type") == 0) {
            bool_type = 1;
        } else if (strcmp(a, "--cmp-matrix") == 0) {
            cmp_matrix = 1;
        } else if (strcmp(a, "--faithful-ops") == 0) {
            faithful_ops = 1;
        } else if (strcmp(a, "--exe-frames") == 0) {
            exe_frames = 1;
            legacy_frames = 0;
        } else if (strcmp(a, "--legacy-frames") == 0) {
            legacy_frames = 1;
        } else if (strcmp(a, "--exe-cmp") == 0) {
            exe_cmp = 1;
        } else if (strcmp(a, "--null-unset") == 0) {
            null_unset = 1;
        } else if (strcmp(a, "--quiet") == 0) {
            quiet = 1;
        } else if (a[0] == '-' && a[1] != '\0') {
            fprintf(stderr, "fvp-headless: unknown option %s\n", a);
            usage(stderr, argv[0]);
            return 2;
        } else if (script == NULL) {
            script = a;
        } else {
            fprintf(stderr, "fvp-headless: unexpected argument %s\n", a);
            return 2;
        }
    }
    if (script == NULL) {
        usage(stderr, argv[0]);
        return 2;
    }
    if (!fvp_encoding_from_name(encname, &enc)) {
        fprintf(stderr, "fvp-headless: unknown encoding %s\n", encname);
        return 2;
    }

    fvp_plat_log("fvp-headless: platform seam = portable (no Win32)\n");

    memset(&hcb, 0, sizeof hcb);
    if (!fvp_hcb_load(&hcb, script, enc, err, sizeof err)) {
        fprintf(stderr, "fvp-headless: %s\n", err);
        return 3;
    }
    memset(&sink, 0, sizeof sink);
    sink.vm = &vm;
    if (text_steps != NULL) {
        sink.steps = fopen(text_steps, "wb");
        if (sink.steps == NULL) {
            fprintf(stderr, "fvp-headless: cannot write %s\n",
                    text_steps);
        }
    }
    memset(&vm, 0, sizeof vm);
    fvp_vm_init(&vm, &hcb, quiet);
    vm.click_period = (int)click;
    /* 合成点击的位掩码：原版 InputGetDown 返回 engine+0x43C 那张位掩码
     * （0x4310A4 处就有 `test %edx,0x43c(%ecx)` 测位），脚本又用 `test`
     * （(a & (1<<b)) != 0）逐位取。扫 iroseka.hcb 里 syscall 31 附近的
     * pushint8 位号：bit1 41 次、bit3 16 次、bit0 5 次、其余(2/4/8/10) 1-3 次。
     * 只给 bit0 时那些等 bit1/bit3 的循环永远退不出来（CHANGELOG 四十九续）。
     * 键位与按钮的完整对应还没逆完，这里只保证"点击能满足脚本轮询的位"，
     * 属于合成输入模型的一部分；--click-mask 可改。 */
    vm.click_mask = click_mask;
    vm.menu_mask = menu_mask;
    vm.menu_every = menu_every;
    /* 打开 VM 的虚拟时钟（--timeline 等价）：`fvp_vm_run` 只在 timeline_on 时
     * 把所有线程都阻塞的等待推进到下一个唤醒点（timeline_advance）。headless 没有
     * 真实帧循环，关着时钟时 `ThreadRaise(ms)`/定时器语义只能"醒来即继续"，
     * 脚本里等时间的循环就永远等不到（CHANGELOG 六十二续的候选 3）。 */
    if (getenv("FVP_NO_TIMELINE") == NULL) {
        vm.timeline_on = 1;
    }
    /* 外壳时间模型（--frame-ms / --frame-every）：原版每帧的时间来自真实墙钟
     * （帧函数 timeGetTime 之差），headless 没有真实帧长，所以按"每 N 步一帧、
     * 每帧 M 毫秒"显式给。默认 0/0 = 关闭，冻结基线一个字节不动。
     * 语义与差距见 src/vm.h 的字段注释。 */
    if (clock_frame_every > 0u) {
        /* 帧长复用已有的 --frame-ms（补间换算用的同一个值，默认 16 ms ≈ 60 fps）。 */
        vm.frame_ms = (frame_ms > 0) ? (uint64_t)frame_ms : 16u;
        vm.frame_every = clock_frame_every;
        fprintf(stderr, "fvp-headless: frame clock %llu ms / %llu steps\n",
                (unsigned long long)vm.frame_ms,
                (unsigned long long)vm.frame_every);
    }
    /* 光标默认放画面中央（原版靠鼠标，headless 没有鼠标）：PrimHit 需要坐标，
     * 放在 (0,0) 时菜单项永远不命中，脚本停在标题（CHANGELOG 五十九续）。 */
    vm.cx = CANVAS_W / 2;
    vm.cy = CANVAS_H / 2;
    /* FVP_CURSOR="x,y"：把光标放到指定画布坐标，用来试菜单命中
     * （headless 没有鼠标；PrimHit 需要 vm.cx/cy）。 */
    {
        const char *cur = getenv("FVP_CURSOR");
        int cx0 = 0;
        int cy0 = 0;

        if (cur != NULL && sscanf(cur, "%d,%d", &cx0, &cy0) == 2) {
            vm.cx = cx0;
            vm.cy = cy0;
            fprintf(stderr, "fvp-headless: cursor=%d,%d\n", cx0, cy0);
        jitter_x = cx0;
        }
    }

    {
        /* 可选素材宿主：`FVP_GAME_DIR=<游戏目录>` 时用 src/gfx.c 里已有的
         * GfxArchiveHost（读 .bin + HZC1 解码成 RGBA，见 gfx_archive_host_create）。
         * 没有素材时菜单图元没有尺寸，PrimHit(76) 永远不命中，脚本会停在标题
         * （CHANGELOG 五十六续）；给了素材才可能走进正文。 */
        static GfxArchiveHost *arc_host = NULL;
        const char *gd = getenv("FVP_GAME_DIR");
        char dirbuf[4096];
        const GfxHost *host = NULL;

        if (gd == NULL && script != NULL) {
            /* 没给 FVP_GAME_DIR 时，从脚本路径推目录：脚本路径是命令行实参，
             * 它的编码链路是可靠的（中文目录下的 iroseka.hcb 一直能读），
             * 而环境变量那一跳会走 CRT 的 ANSI 转换，中文会坏（CHANGELOG 五十八续）。 */
            const char *p = script;
            const char *slash = NULL;
            size_t n;

            while (*p != '\0') {
                if (*p == '/' || *p == '\\') {
                    slash = p;
                }
                ++p;
            }
            if (slash != NULL) {
                n = (size_t)(slash - script);
                if (n > 0 && n < sizeof dirbuf) {
                    memcpy(dirbuf, script, n);
                    dirbuf[n] = '\0';
                    gd = dirbuf;
                }
            }
        }

        if (gd != NULL && gd[0] != '\0') {
            arc_host = gfx_archive_host_create_ex(gd, 1);
            if (arc_host != NULL) {
                host = gfx_archive_host_iface(arc_host);
                fprintf(stderr, "fvp-headless: assets <- %s (%d images)\n", gd,
                        gfx_archive_host_image_count(arc_host));
            } else {
                fprintf(stderr, "fvp-headless: cannot open assets in %s\n", gd);
            }
        }
        gfx = gfx_create(CANVAS_W, CANVAS_H, host);
    }
    if (gfx == NULL) {
        fprintf(stderr, "fvp-headless: gfx_create failed\n");
        fvp_vm_free(&vm);
        fvp_hcb_free(&hcb);
        return 4;
    }
    /* 旧版面（合成对话框 + 每层按版面表画）只在显式要求时打开：
     * 默认是图元驱动（原版行为），而这个外壳没有图片/字库宿主，
     * 图元驱动下画不出任何东西（见 tests/verify_headless.py）。 */
    if (text_fixed) {
        gfx_set_text_fixed_layout(gfx, 1);
    }
    /* 打开补间表：关着时 Motion* 只沿时间轴走、不登记到可查询状态，连
     * MotionXxxTest 也永远答"没有在跑的动作"，与脚本期待相反。headless 用
     * ThreadNext 计数当帧时钟（见下），所以这里必须真记录。 */
    gfx_motion_set_enabled(gfx, 1);
    /* 落点语义必须和窗口一致，否则"离线帧 == 窗口帧"永远比不了：
     * 窗口默认 exe_leaf=1（叶子不叠加自身 x/y、超尺寸不居中），headless 不能停在
     * 旧版式上。`--legacy-frames` 时两边都切回旧版式。 */
    {
        int k;

        for (k = 0; k < font_n; ++k) {
            GfxFont *f = gfx_font_load(font_paths[k]);

            if (f == NULL) {
                fprintf(stderr, "fvp-headless: font load failed: %s\n",
                        font_paths[k]);
                continue;
            }
            if (gfx_add_font(gfx, f) == 0) {
                fprintf(stderr, "fvp-headless: font %s size=%d glyphs=%d\n",
                        font_paths[k], gfx_font_pixel_size(f),
                        gfx_font_glyph_count(f));
            } else {
                fprintf(stderr, "fvp-headless: font rejected: %s\n",
                        font_paths[k]);
                gfx_font_free(f);
            }
        }
    }
    gfx_set_exe_leaf(gfx, legacy_frames ? 0 : 1);
    if (sprite_anchor >= 0) {
        gfx_set_sprite_anchor(gfx, sprite_anchor);
    }
    if (primhit_all) {
        gfx_set_prim_hit_all(gfx, 1);
    }
    vm.bool_type = bool_type;
    vm.typed_bool = typed_bool;
    {
        int k;

        for (k = 0; k < seed_global_n; ++k) {
            int idx = seed_globals[k][0];

            vm.globals[idx] = fvp_make_int((int64_t)seed_globals[k][1]);
        }
        if (seed_global_n > 0) {
            fprintf(stderr, "fvp-headless: seeded %d global(s)\n",
                    seed_global_n);
        }
    }
    vm.key_mask = key_mask;
    vm.click_hold = click_hold > 0 ? click_hold : 1;
    vm.click_mask_alt = click_mask_alt;
    vm.key_follow_click = key_follow_click;
    vm.pause_every = (int)pause_every;
    vm.pause_len = (int)pause_len;
    vm.click_mask_n = click_mask_n;
    {
        int k;

        for (k = 0; k < click_mask_n; ++k) {
            cli_masks[k] = click_masks[k];
        }
        cli_mask_n = click_mask_n;
    }
    {
        int k;

        for (k = 0; k < click_mask_n; ++k) {
            vm.click_masks[k] = click_masks[k];
        }
    }
    vm.faithful_ops = faithful_ops;
    vm.cmp_matrix = cmp_matrix;
    vm.legacy_frames = legacy_frames;
    vm.exe_polarity = exe_cmp;
    vm.null_unset = null_unset;
    fvp_vm_attach_gfx(&vm, gfx);
    if (text_out != NULL) {
        sink.f = fopen(text_out, "wb");
        if (sink.f == NULL) {
            fprintf(stderr, "fvp-headless: cannot write %s\n", text_out);
            gfx_destroy(gfx);
            fvp_vm_free(&vm);
            fvp_hcb_free(&hcb);
            return 5;
        }
    }
    /* 只要打开了任意一个文本输出（含 --text-out-steps），就挂上文本回调：
     * 带步数的落盘依赖同一个回调。 */
    if ((sink.f != NULL || sink.steps != NULL) && vm.gfx_bridge != NULL) {
        vm.gfx_bridge->on_text = text_sink;
        vm.gfx_bridge->text_ud = &sink;
    }

    t0 = fvp_plat_now_sec();
    if (pctrace != NULL) {
        vm.pctrace = fopen(pctrace, "wb");
    }
    if (savebin != NULL) {
        (void)headless_seed_globals(savebin, &vm);
    }

    /* 允许从指定脚本 pc 起步（环境变量 FVP_START_PC，十六进制/十进制均可）：
     * 没有素材宿主时脚本会停在标题/菜单（PrimHit 永远不命中，见 CHANGELOG 五十六续），
     * 想验证正文渲染就得绕过标题。仅诊断/验证用，默认仍从 main_start 起跑。 */
    {
        const char *sp = getenv("FVP_START_PC");

        if (sp != NULL && sp[0] != '\0') {
            fvp_vm_start_at(&vm, (unsigned)strtoul(sp, NULL, 0));
        } else {
            fvp_vm_start(&vm);
        }
    }
    /* 无逐帧循环外壳的动画时钟：原版主循环里所有线程都让出一次就是一帧，
     * 脚本用 ThreadNext(133) 让出。这里按分块跑，把每块新增的 ThreadNext 次数
     * 换算成帧并推进补间表（每帧 --frame-ms 毫秒，默认 16 = 60 fps 假设）。
     * 不做这件事时 MotionXxxTest 永远答还在跑，脚本卡在 ThreadNext 轮询里
     * （200k 步里 8061 次 ThreadNext，见 CHANGELOG 五十一续）。 */
    {
        uint64_t target = 0;
        uint64_t prev_next = vm.thread_next_calls;

        uint64_t last_render_bucket = (uint64_t)-1;

        if (input_script != NULL) {
            FILE *cf = fopen(input_script, "rb");

            if (cf != NULL) {
                char line[256];

                while (fgets(line, (int)sizeof line, cf) != NULL && in_n < 16384) {
                    unsigned long long st = 0;
                    unsigned mk = 0;
                    unsigned hd = 0;

                    unsigned kk = 0;
                    int have_key = 0;

                    if (strstr(line, "key=") != NULL) {
                        have_key = 1;
                    }
                    if (sscanf(line, "step=%llu mask=0x%x hold=%u key=0x%x",
                               &st, &mk, &hd, &kk) >= 2 ||
                        sscanf(line, "step=%llu mask=%u hold=%u key=%u",
                               &st, &mk, &hd, &kk) >= 2 ||
                        sscanf(line, "step=%llu mask=0x%x key=0x%x",
                               &st, &mk, &kk) >= 2 ||
                        sscanf(line, "step=%llu mask=%u key=%u",
                               &st, &mk, &kk) >= 2) {
                        in_entries[in_n].step = (uint64_t)st;
                        in_entries[in_n].mask = (int)mk;
                        in_entries[in_n].hold = (int)hd; /* 0 = 不覆盖 click_hold */
                        in_entries[in_n].key = have_key ? (int)kk : -1;
                        in_n += 1;
                    }
                }
                fclose(cf);
                fprintf(stderr, "fvp-headless: input script %s, %d entr%s\n",
                        input_script, in_n, in_n == 1 ? "y" : "ies");
            } else {
                fprintf(stderr, "fvp-headless: cannot read %s\n", input_script);
            }
        }
        if (dump_text_prims != NULL) {
            tp_f = fopen(dump_text_prims, "wb");
        }
        if (dump_prims != NULL) {
            pr_f = fopen(dump_prims, "wb");
        }
        if (frame_hash_log != NULL) {
            fh_f = fopen(frame_hash_log, "wb");
        }

        while (vm.steps < steps) {
            target += 2000u;
            if (target > steps) {
                target = steps;
            }
            /* 有 --wheel-at/--wheel-burst 待发时，把**片尾**压到那个步号上：
             * 滚轮是取走语义、且被 16 处轮询（第 434 轮），若片比轮询间隔粗，
             * 注入值会先被别的函数取走。压到目标步 = 让注入恰好发生在目标前一步。 */
            {
                int wi2;
                unsigned long long cut = target;

                for (wi2 = 0; wi2 < wheel_at_n; ++wi2) {
                    if (!wheel_at[wi2].done &&
                        wheel_at[wi2].step > vm.steps &&
                        wheel_at[wi2].step < cut) {
                        cut = wheel_at[wi2].step;
                    }
                }
                for (wi2 = 0; wi2 < wheel_burst_n; ++wi2) {
                    unsigned long long nxt;

                    if (wheel_burst[wi2].sent >= wheel_burst[wi2].count) {
                        continue;
                    }
                    nxt = wheel_burst[wi2].step +
                          (unsigned long long)wheel_burst[wi2].sent *
                              wheel_burst[wi2].period;
                    if (nxt > vm.steps && nxt < cut) {
                        cut = nxt;
                    }
                }
                target = cut;
            }
            /* 脚本化输入（按周期覆盖）：若某个条目的 step 落在**当前周期**内，
             * 就用它的掩码替换轮换表；否则恢复 CLI 的轮换表。
             * 这样按下/释放边沿仍由 click_period/click_hold 统一给出，语义一致。 */
            if (in_n > 0 && vm.click_period > 0) {
                uint64_t period = (uint64_t)vm.click_period;
                uint64_t k0 = vm.steps / period;
                int hit = -1;
                int e;

                for (e = 0; e < in_n; ++e) {
                    if (in_entries[e].step / period == k0) {
                        hit = e;
                        break;
                    }
                }
                if (hit >= 0) {
                    vm.click_mask = in_entries[hit].mask;
                    vm.click_mask_n = 0;
                    /* 条目可同时给出 InputGetState 的掩码（脚本菜单键是
                     * **state 位 9**，只发 Down 打不开菜单）。 */
                    if (in_entries[hit].key >= 0) {
                        vm.key_mask = in_entries[hit].key;
                    }
                    /* 条目里的 hold 覆盖该周期的"按下宽度"：
                     * 有些判定（如菜单门控）只在按下窗口里看得到，需要整周期生效。 */
                    if (in_entries[hit].hold > 0) {
                        vm.click_hold = in_entries[hit].hold;
                    }
                } else {
                    int k;

                    vm.click_mask = 0;
                    vm.click_mask_n = cli_mask_n;
                    for (k = 0; k < cli_mask_n; ++k) {
                        vm.click_masks[k] = cli_masks[k];
                    }
                }
            }
            (void)fvp_vm_run(&vm, target);
            /* --wheel-at：到点就给滚轮累加器加一格（外壳模型，见选项注释）。 */
            {
                int wi;

                int wb;

                for (wb = 0; wb < wheel_burst_n; ++wb) {
                    while (wheel_burst[wb].sent < wheel_burst[wb].count &&
                           vm.steps >= wheel_burst[wb].step +
                                        (unsigned long long)
                                            wheel_burst[wb].sent *
                                            wheel_burst[wb].period) {
                        fvp_vm_wheel_add(&vm, wheel_burst[wb].delta);
                        wheel_burst[wb].sent += 1;
                        if (getenv("FVP_DBG_WHEEL") != NULL) {
                            fprintf(stderr,
                                    "wheel-burst: step=%llu delta=%d (#%d)\n",
                                    (unsigned long long)vm.steps,
                                    wheel_burst[wb].delta,
                                    wheel_burst[wb].sent);
                        }
                    }
                }
                for (wi = 0; wi < wheel_at_n; ++wi) {
                    if (!wheel_at[wi].done &&
                        vm.steps >= wheel_at[wi].step) {
                        fvp_vm_wheel_add(&vm, wheel_at[wi].delta);
                        wheel_at[wi].done = 1;
                        if (getenv("FVP_DBG_WHEEL") != NULL) {
                            fprintf(stderr, "wheel-at: step=%llu delta=%d\n",
                                    (unsigned long long)vm.steps,
                                    wheel_at[wi].delta);
                        }
                    }
                }
            }
            /* --globals-log：每 N 步把**变化了的**全局量写一行（第 429 轮新增）。
             * 只记变化，才能在一大段运行里看出"哪个 global 在被 UI 改"。 */
            if (globals_log != NULL &&
                vm.steps / globals_log_every != gl_last_bucket) {
                static FvpValue gl_prev[FVP_GLOBAL_COUNT];
                static int gl_init = 0;
                FILE *gf;
                int gi;

                gl_last_bucket = vm.steps / globals_log_every;
                gf = fopen(globals_log, gl_init ? "ab" : "wb");
                if (gf != NULL) {
                    for (gi = 0; gi < FVP_GLOBAL_COUNT; ++gi) {
                        const FvpValue *cur = &vm.globals[gi];

                        if (cur->type != (uint8_t)FVP_INT) {
                            continue;
                        }
                        if (gl_init && gl_prev[gi].type == (uint8_t)FVP_INT &&
                            gl_prev[gi].i == cur->i) {
                            continue;
                        }
                        fprintf(gf, "step=%llu g%d=%lld\n",
                                (unsigned long long)vm.steps, gi,
                                (long long)cur->i);
                        gl_prev[gi] = *cur;
                    }
                    fclose(gf);
                    gl_init = 1;
                }
            }
            /* TextSkip 消费端：把当前输入位掩码喂给 gfx（A 类 0x4310A4）。 */
            if (gfx != NULL && gfx_set_input_mask != NULL) {
                gfx_set_input_mask(gfx, (unsigned)fvp_vm_synth_click_mask(&vm, 0));
            }
            if (cursor_jitter) {
                /* 原版每帧都收到鼠标移动消息，脚本的 hover 判定（0x59767 处比较
                 * cx/cy）才每帧重算一次。headless 的光标是固定的，脚本就只在
                 * 第一帧算一次 hover —— 于是"点 New Game"只会命中一次、
                 * 且常常落在非点击帧（实测 0x5948A ControlPulse 0 次、
                 * 0x59492 无点击分支 1 次）。这里每块 VM 之后把光标在 ±1px
                 * 之间来回挪，模拟"鼠标在动"，属于**外壳输入模型**。 */
                vm.cx = jitter_x + (int)((vm.steps / 2000u) & 1u);
            }
            if (vm.thread_next_calls != prev_next) {
                uint64_t d = vm.thread_next_calls - prev_next;

                prev_next = vm.thread_next_calls;
                if (d > 100000u) {
                    d = 100000u;
                }
                gfx_motion_advance(gfx, (int)(d * (uint64_t)frame_ms));
            }
            if (render_every > 0) {
                uint64_t bucket = vm.steps / (uint64_t)render_every;

                if (bucket != last_render_bucket) {
                    last_render_bucket = bucket;
                    gfx_render(gfx);
                    if (tp_f != NULL) {
                        fprintf(tp_f, "step=%llu\n",
                                (unsigned long long)vm.steps);
                        (void)gfx_dump_text_prims(gfx, tp_f);
                    }
                    if (pr_f != NULL) {
                        fprintf(pr_f, "step=%llu\n",
                                (unsigned long long)vm.steps);
                        (void)gfx_dump_prims(gfx, pr_f);
                    }
                    if (fh_f != NULL) {
                        /* 画布指纹（FNV-1a 64）：只要渲染是确定性的，同一组参数
                         * 两次跑出来的序列应逐字节一致。用于"渲染确定性基线"，
                         * 不必把游戏画面存进仓库。 */
                        int cw4 = 0;
                        int ch4 = 0;
                        const uint32_t *px4 = gfx_canvas(gfx, &cw4, &ch4);

                        if (px4 != NULL) {
                            unsigned long long h = 1469598103934665603ULL;
                            size_t n4 = (size_t)cw4 * (size_t)ch4;
                            size_t k4 = 0;

                            for (k4 = 0; k4 < n4; ++k4) {
                                h ^= (unsigned long long)px4[k4];
                                h *= 1099511628211ULL;
                            }
                            fprintf(fh_f, "step=%llu fnv=%016llx\n",
                                    (unsigned long long)vm.steps, h);
                        }
                    }
                    if (shot_text_dir != NULL && shot_text_n < shot_text_max) {
                        unsigned long long fr2 = 0, tx2 = 0, tp2 = 0;

                        if (gfx_stats_snapshot(&fr2, &tx2, &tp2) && tx2 > 0 &&
                            vm.steps >= shot_text_from) {
                            int cw3 = 0;
                            int ch3 = 0;
                            const uint32_t *px3 =
                                gfx_canvas(gfx, &cw3, &ch3);
                            char path[512];

                            snprintf(path, sizeof path,
                                     "%s\\frame-%05d-step%llu.bmp",
                                     shot_text_dir, shot_text_n,
                                     (unsigned long long)vm.steps);
                            if (px3 != NULL &&
                                write_bmp(path, (const unsigned char *)px3,
                                          cw3, ch3)) {
                                shot_text_n += 1;
                            }
                        }
                    }
                    if (shot_on_text != NULL && !shot_on_text_done) {
                        unsigned long long fr = 0, tx = 0, tp = 0;

                        if (gfx_stats_snapshot(&fr, &tx, &tp) && tx > 0) {
                            int cw2 = 0;
                            int ch2 = 0;
                            const uint32_t *px2 = gfx_canvas(gfx, &cw2, &ch2);

                            if (px2 != NULL) {
                                (void)write_bmp(shot_on_text,
                                                (const unsigned char *)px2,
                                                cw2, ch2);
                            }
                            fprintf(stderr,
                                    "fvp-headless: first text frame at step "
                                    "%llu (texts=%llu text_prims=%llu) -> %s\n",
                                    (unsigned long long)vm.steps, tx, tp,
                                    shot_on_text);
                            shot_on_text_done = 1;
                        }
                    }
                }
            }
            if (vm.steps < target) {
                break; /* 线程都退出了 */
            }
        }
        done = vm.steps;
    }
    if (tp_f != NULL) {
        fclose(tp_f);
        tp_f = NULL;
    }
    if (pr_f != NULL) {
        fclose(pr_f);
        pr_f = NULL;
    }
    if (fh_f != NULL) {
        fclose(fh_f);
        fh_f = NULL;
    }
    gfx_render(gfx);
    if (dump_scene != NULL) {
        if (gfx_scene_export(gfx, dump_scene)) {
            printf("headless: scene -> %s\n", dump_scene);
        } else {
            fprintf(stderr, "fvp-headless: cannot write %s\n",
                    dump_scene);
        }
    }
    if (gfx != NULL && getenv("FVP_DBG_SPRITES") != NULL) {
        const GfxStats *st = gfx_stats(gfx);

        if (st != NULL) {
            fprintf(stderr,
                    "stats: sprites=%d texts=%d ndraw=%d image_loads=%d "
                    "cache_hits=%d compo_builds=%d resize_hits=%d\n",
                    st->sprites, st->texts, (int)0, st->image_loads,
                    st->cache_hits, st->compo_builds, st->resize_cache_hits);
        }
    }
    printf("headless: primhit=%llu/%llu threadnext=%llu motion_active=%d "
           "steps=%llu in %.1f ms\n",
           (unsigned long long)vm.prim_hit_calls,
           (unsigned long long)vm.prim_hit_hits,
           (unsigned long long)vm.thread_next_calls, gfx_motion_active(gfx),
           (unsigned long long)done,
           (fvp_plat_now_sec() - t0) * 1000.0);
    {
        unsigned long long fr = 0, tx = 0, tp = 0;

        if (gfx_stats_snapshot(&fr, &tx, &tp)) {
            printf("headless: frames=%llu texts_total=%llu "
                   "text_prims_total=%llu\n", fr, tx, tp);
        }
    }
    /* 外壳时间模型（--frame-ms / --frame-every）：把推进过的帧数与毫秒报出来，
     * 门禁用它断言"给了参数就真的走了时钟"。默认 0/0 时这一行恒为 0。 */
    if (vm.frame_every > 0u) {
        printf("headless: clock frames=%llu virtual_ms=%llu "
               "(frame %llu ms / %llu steps)\n",
               (unsigned long long)vm.clock_frames,
               (unsigned long long)vm.virtual_ms,
               (unsigned long long)vm.frame_ms,
               (unsigned long long)vm.frame_every);
    }

    if (shot != NULL) {
        int cw = 0;
        int ch = 0;
        const uint8_t *rgba = gfx_canvas_rgba(gfx, &cw, &ch);

        if (rgba == NULL) {
            const uint32_t *px = gfx_canvas(gfx, &cw, &ch);

            if (px != NULL) {
                /* gfx 内部画布是 0xAARRGGBB，按字节写成 BMP（BGRA→BGR） */
                if (write_bmp(shot, (const unsigned char *)px, cw, ch)) {
                    printf("headless: screenshot -> %s (%dx%d)\n", shot, cw,
                           ch);
                }
            }
        } else if (write_bmp(shot, rgba, cw, ch)) {
            printf("headless: screenshot -> %s (%dx%d)\n", shot, cw, ch);
        }
    }

    if (sink.f != NULL) {
        fclose(sink.f);
        sink.f = NULL;
        printf("headless: text lines -> %s (%d line(s))\n", text_out,
               sink.lines);
    }
    /* 全局快照必须在 fvp_vm_free 之前（否则读已释放的 vm->globals）。 */
    if (dump_globals != NULL) {
        (void)headless_dump_globals(dump_globals, &vm);
        fprintf(stderr, "fvp-headless: globals -> %s\n", dump_globals);
    }
    gfx_destroy(gfx);
    fvp_vm_free(&vm);
    fvp_hcb_free(&hcb);
    return 0;
}