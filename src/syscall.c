/* FVP VM in C -- syscall dispatch.
 *
 * The reference implementation (fvp/ref/fvm_ref.py) implements only a small
 * subset of the 148 commands; everything else is a stub.  This file mirrors
 * that behaviour exactly, including:
 *
 *   - argc comes from cmd_argc.json (id -> argument count), the same file the
 *     Python VM loads via --cmds;
 *   - the return value goes to `temp` (not the operand stack);
 *   - commands whose handler returns None leave `temp` untouched unless the
 *     command name is in the reference's "returns a value" set, in which case
 *     temp becomes 0;
 *   - unimplemented commands whose name ends in "Test" report "finished" (1).
 */
#include "syscall.h"

#include <limits.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>

#include "gfx.h"
#include "motion.h"
#include "gen_cmd_table.h"
#include "snd.h"

/* The render layer is optional: fvm.exe links without src/gfx.o, so every
 * gfx entry point this file references is a weak symbol.  They are only
 * called when fvp_vm_attach_gfx() installed a context, and a context can
 * only be installed by a program that links the renderer. */
#pragma weak gfx_graph_load
#pragma weak gfx_gaiji_add
#pragma weak gfx_graph_set_frame
#pragma weak gfx_parts_assign
#pragma weak gfx_parts_load
#pragma weak gfx_parts_select
#pragma weak gfx_prim_group_in
#pragma weak gfx_prim_group_out
#pragma weak gfx_prim_reset
#pragma weak gfx_set_prim
#pragma weak gfx_text_append
#pragma weak gfx_text_clear
#pragma weak gfx_text_set_skip_mode
#pragma weak gfx_text_set_color
#pragma weak gfx_text_set_out_size
#pragma weak gfx_text_set_buff
#pragma weak gfx_text_set_pos
#pragma weak fvp_textattr_set_format_ex
#pragma weak fvp_textattr_set_function_ex
#pragma weak fvp_textattr_set_font_ex
#pragma weak gfx_text_set_color_ex
#pragma weak gfx_text_set_pos_ex
#pragma weak gfx_text_set_size
#pragma weak gfx_text_set_size_ex
#pragma weak gfx_text_set_speed
#pragma weak gfx_text_set_shadow
#pragma weak gfx_text_set_space
#pragma weak gfx_text_set_font
#pragma weak gfx_text_set_format
#pragma weak gfx_text_set_function
#pragma weak gfx_text_set_pause
#pragma weak gfx_text_busy
/* 动画补间（src/motion.c + gfx 侧）：只有链接了 gfx.c 的程序才有这些符号。 */
#pragma weak gfx_get_prim
#pragma weak gfx_prim_hit
#pragma weak gfx_prim_group_move
#pragma weak gfx_motion_add
#pragma weak gfx_motion_cancel
#pragma weak gfx_motion_test
#pragma weak gfx_motion_enabled

/* Same story for the audio layer (src/snd.c): bin/fvm.exe links neither it
 * nor the BIN package reader, so every symbol is weak here and no audio code
 * can run unless fvp_vm_attach_snd() installed a context. */
#pragma weak snd_is_playing
#pragma weak snd_crossfade
#pragma weak snd_play_ogg
#pragma weak snd_play_wav
#pragma weak snd_set_vol
#pragma weak snd_stop

/* engine+0x101010：屏幕溶解（Dissolve(14) / DissolveWait(15)）的状态。
 * 原版 0 = 空闲、1..6 = 阶段，由逐帧 tick 0x436FC0 推进，结束归 0。
 * 本引擎还没有实现淡出画面，Dissolve(14) 仍是空桩，所以这里恒为 0；
 * DissolveWait 的"查询"模式因此在状态 0 上立刻返回 false（见 case 15）。
 * 接淡出时只要在 tick 里改这个变量即可，脚本侧不用动。 */
static int dissolve_state = 0;

/* 取 UTF-8 串的第一个码点（外字登记用；非法/空串返回 0）。 */
static uint32_t fvp_utf8_first(const char *s)
{
    const unsigned char *p = (const unsigned char *)s;

    if (p == NULL || p[0] == 0) {
        return 0u;
    }
    if (p[0] < 0x80u) {
        return (uint32_t)p[0];
    }
    if ((p[0] & 0xE0u) == 0xC0u && (p[1] & 0xC0u) == 0x80u) {
        return ((uint32_t)(p[0] & 0x1Fu) << 6) | (uint32_t)(p[1] & 0x3Fu);
    }
    if ((p[0] & 0xF0u) == 0xE0u && (p[1] & 0xC0u) == 0x80u &&
        (p[2] & 0xC0u) == 0x80u) {
        return ((uint32_t)(p[0] & 0x0Fu) << 12) |
               ((uint32_t)(p[1] & 0x3Fu) << 6) | (uint32_t)(p[2] & 0x3Fu);
    }
    if ((p[0] & 0xF8u) == 0xF0u && (p[1] & 0xC0u) == 0x80u &&
        (p[2] & 0xC0u) == 0x80u && (p[3] & 0xC0u) == 0x80u) {
        return ((uint32_t)(p[0] & 0x07u) << 18) |
               ((uint32_t)(p[1] & 0x3Fu) << 12) |
               ((uint32_t)(p[2] & 0x3Fu) << 6) | (uint32_t)(p[3] & 0x3Fu);
    }
    return 0u;
}

static FvpStr *fvp_sys_str(FvpVM *vm, const char *s)
{
    return fvp_arena_str(&vm->arena, s, strlen(s));
}

/* cmd_123 TextPrint(layer, text) */
static void fvp_sys_text_print(FvpVM *vm, const FvpValue *args, uint32_t argc)
{
    FvpValue layer = argc > 0 ? args[0] : fvp_make_int(0);
    FvpValue txt = argc > 1 ? args[1]
                            : fvp_make_str(fvp_sys_str(vm, ""));
    if (txt.type != (uint8_t)FVP_STR) {
        txt = fvp_make_str(fvp_value_to_str(&vm->arena, &txt));
    }
    if (getenv("FVP_DBG_TEXT") != NULL) {
        /* 正文模板（HCB 0x3A1F3..0x3A2B0 / 0x3F389）用到的几个全局：
         * 222/226/231/233 与全局 226 的类型，看清哪一格带「~」/「」」。 */
        const FvpValue *g = vm->globals;
        fprintf(stderr, "textprint pc=0x%x layer=%d g222=%d g226=%d",
                vm->cur != NULL ? (unsigned)vm->cur->pc : 0u,
                (int)layer.i, (int)g[222].i, (int)g[226].i);
        fprintf(stderr, " t226=%d t233=%d t231=%d t225=%d t228=%d t230=%d | ",
                (int)g[226].type, (int)g[233].type, (int)g[231].type,
                (int)g[225].type, (int)g[228].type, (int)g[230].type);
        fwrite(txt.str->data, 1, txt.str->len, stderr);
        fputc('\n', stderr);
    }
    fvp_vm_add_text(vm, &layer, txt.str);
}

/* Python repr() of a value, best effort (used only by cmd_13 Debmess when
 * stdout is not quiet; not part of the byte-exact contract). */
static void fvp_sys_repr(FvpVM *vm, const FvpValue *v, FILE *out)
{
    if (v->type == (uint8_t)FVP_INT) {
        fprintf(out, "%lld", (long long)v->i);
    } else if (v->type == (uint8_t)FVP_FLOAT) {
        FvpStr *s = fvp_float_repr(&vm->arena, v->f);
        fwrite(s->data, 1, s->len, out);
    } else {
        const FvpStr *s = v->str;
        uint32_t i;
        fputc('\'', out);
        for (i = 0; i < s->len; ++i) {
            unsigned char c = (unsigned char)s->data[i];
            if (c == '\'' || c == '\\') {
                fputc('\\', out);
                fputc((int)c, out);
            } else if (c == '\n') {
                fputs("\\n", out);
            } else if (c == '\r') {
                fputs("\\r", out);
            } else if (c == '\t') {
                fputs("\\t", out);
            } else if (c < 0x20u) {
                fprintf(out, "\\x%02x", (unsigned)c);
            } else {
                fputc((int)c, out);
            }
        }
        fputc('\'', out);
    }
}

/* cmd_13 Debmess([...]) */
static void fvp_sys_debmess(FvpVM *vm, const FvpValue *args, uint32_t argc)
{
    uint32_t i;
    if (vm->quiet) {
        return;
    }
    fputs("[debmess] [", stdout);
    for (i = 0; i < argc; ++i) {
        if (i != 0) {
            fputs(", ", stdout);
        }
        fvp_sys_repr(vm, &args[i], stdout);
    }
    fputs("]\n", stdout);
}

/* Python: self.names.get(cid, '').endswith('Test') */
static int fvp_sys_is_test(uint16_t cid)
{
    const char *name;
    size_t n;
    if (cid >= FVP_CMD_COUNT) {
        return 0;
    }
    name = fvp_cmd_names[cid];
    n = strlen(name);
    return n >= 4 && strcmp(name + n - 4, "Test") == 0;
}

/* ------------------------------------------------------------------ */
/* Optional renderer forwarding (docs/c-gfx.md section 8)              */
/*                                                                     */
/* Every rendering command is a no-op here unless fvp_vm_attach_gfx()   */
/* installed a Gfx context, so bin/fvm.exe keeps its exact prototype    */
/* behaviour (unknown-command counters, temp values, text log).  The    */
/* gfx calls mirror work/render.py's handler table one by one.          */
/* ------------------------------------------------------------------ */

static int fvp_gfx_is_int(const FvpValue *v)
{
    /* render.py's _type(v) == 2: only plain ints are applied; floats and
     * strings are ignored by PrimSet* / Motion* (same as the engine's
     * Variant checks). */
    return v->type == (uint8_t)FVP_INT;
}

/* Python int(v) as render.py's _int() does it: int -> itself, float ->
 * truncate towards zero, everything else -> 0. */
static long long fvp_gfx_ll(const FvpValue *v)
{
    if (v->type == (uint8_t)FVP_INT) {
        return v->i;
    }
    if (v->type == (uint8_t)FVP_FLOAT) {
        double d = v->f;
        if (!isfinite(d)) {
            return 0;
        }
        if (d >= 9223372036854775807.0) {
            return LLONG_MAX;
        }
        if (d <= -9223372036854775808.0) {
            return LLONG_MIN;
        }
        return (long long)d;
    }
    return 0;
}

static int fvp_gfx_int(const FvpValue *v)
{
    long long x = fvp_gfx_ll(v);
    if (x > INT_MAX) {
        return INT_MAX;
    }
    if (x < INT_MIN) {
        return INT_MIN;
    }
    return (int)x;
}

/* gfx_prim_reset() is the engine initialiser minus the Z field (gfx leaves
 * it 0; render.py's Prim.reset() sets 1000).  Add the missing field so the
 * C state matches the Python model exactly. */
static void fvp_gfx_prim_reset(Gfx *g, int id)
{
    if (gfx_prim_reset(g, id) == 0) {
        (void)gfx_set_prim(g, id, GFX_F_Z, 1000);
    }
}

static void fvp_gfx_prim_reset_shadow(FvpGfxBridge *b, int id)
{
    if (id >= 0 && id < FVP_GFX_PRIM_MAX) {
        b->prim_graph[id] = -1;
    }
}

/* render.py loads work/cmd_table.json argc values, while the byte-exact VM
 * uses work/cmd_argc.json (gen_cmd_table.h).  These six ids disagree; the
 * renderer gets the arguments from the *top of the operand stack* instead of
 * from the VM's pop count, so the VM's stack discipline is untouched. */
static int fvp_gfx_argc(uint16_t cid, uint32_t argc)
{
    switch (cid) {
    case 49: /* MotionMoveStop: cmd_table 1, cmd_argc 6 */
        return 1;
    case 51: /* MotionMoveR:     cmd_table 6, cmd_argc 1 */
        return 6;
    case 52: /* MotionMoveRStop: cmd_table 1, cmd_argc 8 */
        return 1;
    case 54: /* MotionMoveS2:    cmd_table 8, cmd_argc 1 */
        return 8;
    case 94: /* SaveThumbSize:   cmd_table 2, cmd_argc 3 */
        return 2;
    case 95: /* SaveData:        cmd_table 3, cmd_argc 2 */
        return 3;
    default:
        return (int)argc;
    }
}

static int fvp_sys_gfx(FvpVM *vm, FvpThread *t, const FvpValue *a,
                       uint32_t argc, uint16_t cid)
{
    FvpGfxBridge *b = vm->gfx_bridge;
    Gfx *g = (b != NULL) ? b->gfx : NULL;
    int id;

    if (g == NULL) {
        return 0;
    }
    id = (argc > 0) ? fvp_gfx_int(&a[0]) : 0;
    /* 诊断 FVP_DBG_XY=1：打印所有坐标/变换类命令的 (id, cid, pc, 参数)，
     * 不给 id 过滤 —— 用来抓"某图元的 x/y 到底是哪次调用写的"。只读。 */
    if (getenv("FVP_DBG_XY") != NULL &&
        (cid == 85u || cid == 90u || cid == 81u || cid == 82u ||
         cid == 48u || cid == 54u)) {
        uint32_t q;

        fprintf(stderr, "[xy] cid=%u id=%d pc=0x%x steps=%llu",
                (unsigned)cid, id,
                vm->cur != NULL ? (unsigned)vm->cur->pc : 0u,
                (unsigned long long)vm->steps);
        for (q = 1; q < argc && q < 6u; ++q) {
            fprintf(stderr, " a%u=%lld", (unsigned)q, (long long)a[q].i);
        }
        {
            int fi;

            fprintf(stderr, " frames:");
            for (fi = t->nframes - 1; fi >= 0 && fi >= t->nframes - 5; --fi) {
                fprintf(stderr, " 0x%x", t->frames[fi].ret);
            }
        }
        fputc('\n', stderr);
    }
    /* 诊断 FVP_DBG_PRIM=<id>：这里才是 PrimSet* 真正被处理的地方，带上当时的 pc，
     * 用来定位"是谁给这个图元写了 TYPE/GRAPH/OP/X/Y/SCALE"。只读。 */
    if (getenv("FVP_DBG_PRIM") != NULL && argc > 0 &&
        a[0].type == (uint8_t)FVP_INT &&
        id == atoi(getenv("FVP_DBG_PRIM"))) {
        uint32_t q;

        fprintf(stderr, "[gfx prim%d] cid=%u argc=%u pc=0x%x steps=%llu",
                id, (unsigned)cid, (unsigned)argc,
                vm->cur != NULL ? (unsigned)vm->cur->pc : 0u,
                (unsigned long long)vm->steps);
        for (q = 1; q < argc && q < 6u; ++q) {
            if (a[q].type == (uint8_t)FVP_INT) {
                fprintf(stderr, " a%u=%lld", (unsigned)q,
                        (long long)a[q].i);
            } else {
                fprintf(stderr, " a%u=<t%u>", (unsigned)q, (unsigned)a[q].type);
            }
        }
        fputc('\n', stderr);
    }
    if (getenv("FVP_DEBUG_MOTION") != NULL &&
        (cid == 42u || cid == 48u || cid == 54u)) {
        uint32_t q;

        fprintf(stderr, "motion cmd=%u argc=%u step=%llu args:", (unsigned)cid,
                (unsigned)argc, (unsigned long long)vm->steps);
        for (q = 0; q < argc && q < 8u; ++q) {
            fprintf(stderr, " [%u t=%u v=%lld]", (unsigned)q,
                    (unsigned)a[q].type, (long long)a[q].i);
        }
        fputc('\n', stderr);
    }

    switch (cid) {
    case 7: /* ColorSet(idx, R, G, B, A)
             * 原版 handler 0x4373E0：index **0..0xFF**（< 0x100），四个分量各自
             * 判 int 才写，落点是 **engine+0x6A44C0 + idx*4 的 BGRA 调色板**
             * （B 在 +0、G 在 +1、R 在 +2、A 在 +3）。 */
        if (argc >= 1 && a[0].type == (uint8_t)FVP_INT) {
            int idx = (int)a[0].i;

            if (idx >= 0 && idx <= 0xFF) {
                (void)fvp_vm_color_set(
                    vm, idx,
                    argc > 1 ? fvp_gfx_int(&a[1]) : 0,
                    argc > 2 ? fvp_gfx_int(&a[2]) : 0,
                    argc > 3 ? fvp_gfx_int(&a[3]) : 0,
                    argc > 4 ? fvp_gfx_int(&a[4]) : 0,
                    argc > 1 && a[1].type == (uint8_t)FVP_INT,
                    argc > 2 && a[2].type == (uint8_t)FVP_INT,
                    argc > 3 && a[3].type == (uint8_t)FVP_INT,
                    argc > 4 && a[4].type == (uint8_t)FVP_INT);
            }
        }
        break;
    case 20: /* FloatToInt(v): render.py returns int(v); the byte-exact VM
              * leaves this command unimplemented because no text transcript
              * depends on it -- but the picture does (the script feeds
              * coordinates such as FloatToInt(84.375) into PrimSetXY). */
        if (argc > 0 && a[0].type != (uint8_t)FVP_STR) {
            t->temp = fvp_make_int(fvp_gfx_ll(&a[0]));
        } else {
            t->temp = fvp_make_int(0);
        }
        break;
    case 22: /* GraphLoad(slot, name)
              * 原版 handler 0x43A340：id 0..0xFFF；
              * arg1 为 **type 0（null/false）→ 释放该槽**（0x424150）；
              * 解出字符串才加载（type 4/5 在引擎侧解析成串）；
              * 其它类型忽略；加载失败保留原图。 */
        if (g != NULL && argc > 1) {
            /* 诊断 FVP_DBG_GRAPH=1：把每次 GraphLoad 的槽号与名字打出来
             * （回想/槽位号 >=2400 时尤其有用：能回答"面板到底加载没有"）。 */
            const int dbg_graph = getenv("FVP_DBG_GRAPH") != NULL;

            if (fvp_value_is_null(&a[1])) {
                if (dbg_graph) {
                    fprintf(stderr, "graphload step=%llu slot=%d free\n",
                            (unsigned long long)vm->steps, id);
                }
                (void)gfx_graph_load(g, id, NULL);
            } else if (a[1].type == (uint8_t)FVP_STR) {
                if (dbg_graph) {
                    fprintf(stderr, "graphload step=%llu slot=%d name=%s\n",
                            (unsigned long long)vm->steps, id,
                            a[1].str->data);
                }
                (void)gfx_graph_load(g, id, a[1].str->data);
            } else if (dbg_graph) {
                fprintf(stderr, "graphload slot=%d type=%d (ignored)\n", id,
                        (int)a[1].type);
            }
        }
        break;
    case 42: /* MotionAlpha(id, from, to, ms, mode, flag)
              * 原版 handler 0x43A8B0：
              *   id 1..0xFFF；from/to 各自 int 且 0..0xFF，缺/越界时**回退成当前
              *   prim+0x07 的 alpha**；ms 必须 int 且 **1..300000**，不合法则整条
              *   忽略；mode int 0..1（缺省 0）；flag 用"类型是否为 0"当布尔。 */
        if (argc > 3 && fvp_gfx_is_int(&a[3])) {
            int ms = fvp_gfx_int(&a[3]);

            if (ms >= 1 && ms <= 300000) {
                int from = 0;
                int to = 0;
                int mode = 0;
                int flag = (argc > 5 && a[5].type != 0) ? 1 : 0;

                (void)gfx_get_prim(g, id, GFX_F_ALPHA, &from);
                to = from;
                if (argc > 1 && fvp_gfx_is_int(&a[1]) &&
                    fvp_gfx_int(&a[1]) >= 0 && fvp_gfx_int(&a[1]) <= 0xFF) {
                    from = fvp_gfx_int(&a[1]);
                }
                if (argc > 2 && fvp_gfx_is_int(&a[2]) &&
                    fvp_gfx_int(&a[2]) >= 0 && fvp_gfx_int(&a[2]) <= 0xFF) {
                    to = fvp_gfx_int(&a[2]);
                }
                if (argc > 4 && fvp_gfx_is_int(&a[4]) &&
                    fvp_gfx_int(&a[4]) >= 0 && fvp_gfx_int(&a[4]) <= 1) {
                    mode = fvp_gfx_int(&a[4]);
                }
                (void)flag;
                if (gfx_motion_enabled != NULL && gfx_motion_enabled(g)) {
                    (void)gfx_motion_add(g, id, FVP_TWEEN_ALPHA, from, 0, to, 0,
                                         ms, mode);
                } else {
                    /* 关掉补间（外壳 --motion 默认关）时，值直接落到位；
                     * 但**记录仍然要登记**：脚本发完 Motion* 之后会
                     * `while (Motion*Test(id) == 1) yield;` 等它跑完，
                     * 没有记录 → 测试恒 0 → 等待环永远出不来（① 的真卡点）。
                     * 登记之后 `fvp_motion_test` 只在"活跃"（没跑完）时答 1。 */
                    (void)gfx_set_prim(g, id, GFX_F_ALPHA, to);
                    (void)gfx_motion_add(g, id, FVP_TWEEN_ALPHA, from, 0, to, 0,
                                         ms, mode);
                }
            }
        }
        break;
    case 45: /* MotionAnim(id, animId, ms, loop) */
        if (argc > 1 && fvp_gfx_is_int(&a[1]) && id >= 0 &&
            id < FVP_GFX_PRIM_MAX) {
            int slot = (int)b->prim_graph[id];
            if (slot >= 0) {
                (void)gfx_graph_set_frame(g, slot, fvp_gfx_int(&a[1]));
            }
        }
        break;
    case 48: /* MotionMove(id, from_x, from_y, to_x, to_y, ms, mode, flag)
              * 原版 handler 0x43ABD0（argc 8）：
              *   arg1/arg2 = **from**（缺/非 int → 当前 x/y）
              *   arg3/arg4 = **to**  （缺/非 int → 当前 x/y）
              *   arg5 ms 必须 int 1..300000、arg6 mode 必须 int 1..5，
              *   否则整条忽略；arg7 flag = `type != 0`。 */
        if (argc > 6 && fvp_gfx_is_int(&a[5]) && fvp_gfx_is_int(&a[6])) {
            int ms = fvp_gfx_int(&a[5]);
            int mode = fvp_gfx_int(&a[6]);

            if (getenv("FVP_DEBUG_TEXT") != NULL) {
                fprintf(stderr,
                        "MotionMove prim=%d from=(%d,%d) to=(%d,%d) ms=%d mode=%d"
                        "%s steps=%llu\n",
                        id, argc > 1 ? fvp_gfx_int(&a[1]) : -1,
                        argc > 2 ? fvp_gfx_int(&a[2]) : -1,
                        argc > 3 ? fvp_gfx_int(&a[3]) : -1,
                        argc > 4 ? fvp_gfx_int(&a[4]) : -1, ms, mode,
                        (gfx_motion_enabled != NULL && gfx_motion_enabled(g))
                            ? " (tween)" : " (instant)",
                        (unsigned long long)vm->steps);
            }
            if (ms >= 1 && ms <= 300000 && mode >= 1 && mode <= 5) {
                int cx = 0;
                int cy = 0;
                int fx;
                int fy;
                int tx;
                int ty;

                (void)gfx_get_prim(g, id, GFX_F_X, &cx);
                (void)gfx_get_prim(g, id, GFX_F_Y, &cy);
                fx = (argc > 1 && fvp_gfx_is_int(&a[1])) ? fvp_gfx_int(&a[1]) : cx;
                fy = (argc > 2 && fvp_gfx_is_int(&a[2])) ? fvp_gfx_int(&a[2]) : cy;
                tx = (argc > 3 && fvp_gfx_is_int(&a[3])) ? fvp_gfx_int(&a[3]) : cx;
                ty = (argc > 4 && fvp_gfx_is_int(&a[4])) ? fvp_gfx_int(&a[4]) : cy;
                if (gfx_motion_enabled != NULL && gfx_motion_enabled(g)) {
                    (void)gfx_motion_add(g, id, FVP_TWEEN_MOVE_XY, fx, fy, tx,
                                         ty, ms, mode);
                } else {
                    (void)gfx_set_prim(g, id, GFX_F_X, tx);
                    (void)gfx_set_prim(g, id, GFX_F_Y, ty);
                }
            }
        }
        break;
    case 49: /* MotionMoveStop: no renderer state in the prototype */
    case 52: /* MotionMoveRStop */
        break;
    case 51: /* MotionMoveR(id, x, y, ...) */
        if (getenv("FVP_DEBUG_TEXT") != NULL) {
            fprintf(stderr, "MotionMoveR prim=%d x=%d y=%d\n", id,
                    argc > 1 ? fvp_gfx_int(&a[1]) : -1,
                    argc > 2 ? fvp_gfx_int(&a[2]) : -1);
        }
        if (argc > 1 && fvp_gfx_is_int(&a[1])) {
            (void)gfx_set_prim(g, id, GFX_F_X, fvp_gfx_int(&a[1]));
        }
        if (argc > 2 && fvp_gfx_is_int(&a[2])) {
            (void)gfx_set_prim(g, id, GFX_F_Y, fvp_gfx_int(&a[2]));
        }
        break;
    case 54: /* MotionMoveS2(id, sx, sy, ?, ?, ms, mode, flag) */
        if (gfx_motion_enabled != NULL && gfx_motion_enabled(g) && argc > 5 &&
            fvp_gfx_is_int(&a[5]) && (fvp_gfx_is_int(&a[1]) ||
                                      fvp_gfx_is_int(&a[2]))) {
            int csx = 1000;
            int csy = 1000;
            int tsx = fvp_gfx_is_int(&a[1]) ? fvp_gfx_int(&a[1]) : 1000;
            int tsy = fvp_gfx_is_int(&a[2]) ? fvp_gfx_int(&a[2]) : 1000;

            (void)gfx_get_prim(g, id, GFX_F_SCALE_X, &csx);
            (void)gfx_get_prim(g, id, GFX_F_SCALE_Y, &csy);
            if (!fvp_gfx_is_int(&a[1])) {
                tsx = csx;
            }
            if (!fvp_gfx_is_int(&a[2])) {
                tsy = csy;
            }
            (void)gfx_motion_add(g, id, FVP_TWEEN_SCALE, csx, csy, tsx, tsy,
                                 fvp_gfx_int(&a[5]),
                                 argc > 6 ? fvp_gfx_int(&a[6]) : 1);
        } else {
            if (argc > 1 && fvp_gfx_is_int(&a[1])) {
                (void)gfx_set_prim(g, id, GFX_F_SCALE_X, fvp_gfx_int(&a[1]));
            }
            if (argc > 2 && fvp_gfx_is_int(&a[2])) {
                (void)gfx_set_prim(g, id, GFX_F_SCALE_Y, fvp_gfx_int(&a[2]));
            }
        }
        break;
    case 57: /* MotionMoveZ(id, z, ...) */
        if (argc > 1 && fvp_gfx_is_int(&a[1])) {
            (void)gfx_set_prim(g, id, GFX_F_Z, fvp_gfx_int(&a[1]));
        }
        break;
    case 64: /* PartsAssign(partsId, graphSlot) */
        if (argc > 1) {
            (void)gfx_parts_assign(g, id, fvp_gfx_int(&a[1]));
        }
        break;
    case 65: /* PartsLoad(partsId, name): a falsy name drops the part, a
              * non-empty string loads it; other truthy values are ignored
              * (render.py's asset lookup fails and leaves the part alone). */
        if (argc > 1 && a[1].type == (uint8_t)FVP_STR) {
            if (a[1].str->len == 0) {
                (void)gfx_parts_load(g, id, NULL);
            } else {
                (void)gfx_parts_load(g, id, a[1].str->data);
            }
        } else if (argc > 1 && !fvp_value_truth(&a[1])) {
            (void)gfx_parts_load(g, id, NULL);
        }
        break;
    case 71: /* PartsSelect(partsId, frame) */
        if (argc > 1) {
            (void)gfx_parts_select(g, id, fvp_gfx_int(&a[1]));
        }
        break;
    case 72: /* PrimExitGroup: recorded by the engine, unused by the
              * reference compositor */
        break;
    case 73: /* PrimGroupIn(child, parent)
              * 原版 0x43D6D0：child int **1..0xFFF**、parent int **0..0xFFF**
              * （允许 0），两个都合法才挂接；否则整条忽略。 */
        if (argc > 1 && fvp_gfx_is_int(&a[1])) {
            int child = id;
            int parent = fvp_gfx_int(&a[1]);

            if (child >= 1 && child <= 0xFFF && parent >= 0 &&
                parent <= 0xFFF) {
                (void)gfx_prim_group_in(g, child, parent);
            }
        }
        break;
    case 75: /* PrimGroupOut(id) */
        (void)gfx_prim_group_out(g, id);
        break;
    case 77: /* PrimSetAlpha(id, alpha)
              * 原版 0x437990：id 1..0xFFF；alpha 只接受 int 且 **0..0xFF**，
              * 越界保持原值；写 u8 到 prim+0x07，不置 flags。 */
        if (argc > 1 && fvp_gfx_is_int(&a[1])) {
            int alpha = fvp_gfx_int(&a[1]);

            if (alpha >= 0 && alpha <= 0xFF) {
                (void)gfx_set_prim(g, id, GFX_F_ALPHA, alpha);
            }
            /* 诊断（FVP_DBG_TEXTALPHA=1）：只打**文本图元**的 alpha 写入，带 tw 与 pc。
             * 用途：人名层（tw=8）/章节层（tw=9）的淡入淡出到底由谁驱动 ——
             * 静态扫描显示脚本里只有 `PrimSetAlpha(552, 0)` 一处（0x36513，初始化），
             * 所以"人名板何时上屏"只能靠运行时观察（prim id 来自变量，扫不到）。 */
            if (getenv("FVP_DBG_TEXTALPHA") != NULL && g != NULL) {
                int ptype = -1;
                int ptw = -1;

                (void)gfx_get_prim(g, id, GFX_F_TYPE, &ptype);
                (void)gfx_get_prim(g, id, GFX_F_TW, &ptw);
                if (ptype == 5) {
                    fprintf(stderr,
                            "textalpha prim=%d tw=%d alpha=%d pc=0x%x steps=%llu\n",
                            id, ptw, argc > 1 ? fvp_gfx_int(&a[1]) : -1,
                            (unsigned)vm->last_pc,
                            (unsigned long long)vm->steps);
                }
            }
        }
        break;
    /* 原版把这些字段按 u16 存、按 int16 读回（handler 0x43BF50/0x43BFA0 等），
     * 所以超出 int16 的值在原版会被截断；这里跟着截，保持"实际操作一致"。 */
#define FVP_S16(v) ((int)(int16_t)((uint16_t)((unsigned)(v) & 0xFFFFu)))
    case 78: /* PrimSetBlend(id, blend)
              * 原版 handler 0x43BA20（ref/exe-prim-setters-args.json）：
              *   id 允许 0..0xFFF（这一条允许 0）；blend 只接受 **0..1**，
              *   越界就保持原值；不置任何 flags 位。 */
        if (argc > 1 && fvp_gfx_is_int(&a[1])) {
            int blend = fvp_gfx_int(&a[1]);

            if (blend >= 0 && blend <= 1) {
                (void)gfx_set_prim(g, id, GFX_F_BLEND, blend);
            }
        }
        break;
    case 79: /* PrimSetDraw(id, draw)
              * 原版 0x4379D0：id 0..0xFFF（允许 0）；draw **只接受 0 / 1**，
              * 其它值保持原值；写 u8 到 prim+0x05（可见性），不置 flags。 */
        if (argc > 1 && fvp_gfx_is_int(&a[1])) {
            int draw = fvp_gfx_int(&a[1]);

            if (draw == 0 || draw == 1) {
                (void)gfx_set_prim(g, id, GFX_F_DRAW, draw);
            }
        }
        break;
    case 80: /* PrimSetNull(id) */
        fvp_gfx_prim_reset(g, id);
        fvp_gfx_prim_reset_shadow(b, id);
        break;
    case 81: /* PrimSetOP(id, op1, op2)
              * 原版 0x43BA90：op1/op2 各写 u16 且 flags |= 0x02，末尾 flags |= 0x40。
              * flags 的 bit1（0x02）是渲染侧 0x42B41F `testb $0x2,0x6(%edi)` 的
              * 判据 —— 只有写过 OP 的图元才走「OP 分支」（T1 = prim + OP + 累加）。
              * 以前这里只写值不置位，于是 `flags` 恒 0、OP 分支永远不触发。 */
        {
            int fl = 0;
            int wrote = 0;

            if (argc > 1 && fvp_gfx_is_int(&a[1])) {
                (void)gfx_set_prim(g, id, GFX_F_OP1,
                                   FVP_S16(fvp_gfx_int(&a[1])));
                wrote = 1;
            }
            if (argc > 2 && fvp_gfx_is_int(&a[2])) {
                (void)gfx_set_prim(g, id, GFX_F_OP2,
                                   FVP_S16(fvp_gfx_int(&a[2])));
                wrote = 1;
            }
            if (wrote && gfx_get_prim(g, id, GFX_F_FLAGS, &fl) == 0) {
                (void)gfx_set_prim(g, id, GFX_F_FLAGS,
                                   (fl | 0x42) & 0xFFFF);
            }
        }
        break;
    case 82: /* PrimSetRS(id, angle, scale)
              * 原版 handler 0x43BAF0（ref/exe-prim-setters-args.json）：
              *   angle = v % 3600（0xE10，负数也归一化）→ u16 存 prim+0x24；
              *   scale = 钳位到 100..10000（per-mille）→ prim+0x26 与 +0x28；
              *   每个写进去的分量都 flags |= 0x40（"已改过"）。 */
        if (argc > 1 && fvp_gfx_is_int(&a[1])) {
            int ang = fvp_gfx_int(&a[1]) % 3600;

            if (ang < 0) {
                ang += 3600;
            }
            (void)gfx_set_prim(g, id, GFX_F_ANGLE, ang);
        }
        if (argc > 2 && fvp_gfx_is_int(&a[2])) {
            int sc = fvp_gfx_int(&a[2]);

            if (sc < 100) {
                sc = 100;
            } else if (sc > 10000) {
                sc = 10000;
            }
            (void)gfx_set_prim(g, id, GFX_F_SCALE_X, sc);
            (void)gfx_set_prim(g, id, GFX_F_SCALE_Y, sc);
        }
        {
            /* 原版每个写进去的分量都 `orb $0x40,0x6`（"已改过"标志）。
             * 我们的渲染侧还没用这个位，但状态必须与 exe 一致。 */
            int fl = 0;

            if (gfx_get_prim(g, id, GFX_F_FLAGS, &fl) == 0) {
                (void)gfx_set_prim(g, id, GFX_F_FLAGS, (fl | 0x40) & 0xFFFF);
            }
        }
        break;
    case 83: /* PrimSetRS2(id, angle, sx, sy) */
        if (argc > 1 && fvp_gfx_is_int(&a[1])) {
            (void)gfx_set_prim(g, id, GFX_F_ANGLE, fvp_gfx_int(&a[1]));
        }
        if (argc > 2 && fvp_gfx_is_int(&a[2])) {
            (void)gfx_set_prim(g, id, GFX_F_SCALE_X, fvp_gfx_int(&a[2]));
        }
        if (argc > 3 && fvp_gfx_is_int(&a[3])) {
            (void)gfx_set_prim(g, id, GFX_F_SCALE_Y, fvp_gfx_int(&a[3]));
        }
        break;
    case 85: /* PrimSetSprt(id, graphSlot, x?, y?)
              * 原版 0x43BD00：graphSlot 只接受 int 且 **-2..0xFFF**（越界保持 0），
              * 然后 x/y 逐分量。 */
        fvp_gfx_prim_reset(g, id);
        fvp_gfx_prim_reset_shadow(b, id);
        (void)gfx_set_prim(g, id, GFX_F_TYPE, 4);
        if (argc > 1 && fvp_gfx_is_int(&a[1])) {
            int slot = fvp_gfx_int(&a[1]);

            if (getenv("FVP_DBG_SPRT") != NULL && id >= 0 && id <= 8) {
                fprintf(stderr,
                        "PrimSetSprt id=%d slot=%d argc=%d steps=%llu\n",
                        id, slot, argc, (unsigned long long)vm->steps);
            }
            if (slot >= -2 && slot <= 0xFFF) {
                (void)gfx_set_prim(g, id, GFX_F_GRAPH, slot);
                if (id >= 0 && id < FVP_GFX_PRIM_MAX) {
                    b->prim_graph[id] = slot;
                }
            }
        }
        if (argc > 2 && fvp_gfx_is_int(&a[2])) {
            (void)gfx_set_prim(g, id, GFX_F_X, fvp_gfx_int(&a[2]));
        }
        if (argc > 3 && fvp_gfx_is_int(&a[3])) {
            (void)gfx_set_prim(g, id, GFX_F_Y, fvp_gfx_int(&a[3]));
        }
        break;
    case 86: /* PrimSetText(id, textWindow, x?, y?) */
        fvp_gfx_prim_reset(g, id);
        fvp_gfx_prim_reset_shadow(b, id);
        if (getenv("FVP_DEBUG_TEXT") != NULL) {
            fprintf(stderr, "PrimSetText prim=%d tw=%d x=%d y=%d\n", id,
                    argc > 1 ? fvp_gfx_int(&a[1]) : 0,
                    argc > 2 ? fvp_gfx_int(&a[2]) : -1,
                    argc > 3 ? fvp_gfx_int(&a[3]) : -1);
        }
        (void)gfx_set_prim(g, id, GFX_F_TYPE, 5);
        /* 原版 0x43BDC0：arg1 只接受 int 且 **0..0x1F**（文本层号），越界保持 0。 */
        if (argc > 1 && fvp_gfx_is_int(&a[1])) {
            int layer = fvp_gfx_int(&a[1]);

            if (layer >= 0 && layer <= 0x1F) {
                (void)gfx_set_prim(g, id, GFX_F_TW, layer);
            }
        }
        /* 原版 0x43BDF5：`movb $0xff,0x7(%eax)` —— 建文本图元时 alpha 直接置 255。 */
        (void)gfx_set_prim(g, id, GFX_F_ALPHA, 255);
        if (getenv("FVP_DEBUG_TEXT") != NULL) {
            int va = -1;
            int vd = -1;

            (void)gfx_get_prim(g, id, GFX_F_ALPHA, &va);
            (void)gfx_get_prim(g, id, GFX_F_DRAW, &vd);
            fprintf(stderr, "PrimSetText prim=%d alpha_after=%d draw_after=%d\n",
                    id, va, vd);
        }
        if (argc > 2 && fvp_gfx_is_int(&a[2])) {
            (void)gfx_set_prim(g, id, GFX_F_X, fvp_gfx_int(&a[2]));
        }
        if (argc > 3 && fvp_gfx_is_int(&a[3])) {
            (void)gfx_set_prim(g, id, GFX_F_Y, fvp_gfx_int(&a[3]));
        }
        break;
    case 87: /* PrimSetTile(id, tile, x?, y?, w?, h?)
              * 原版 0x43BE40：tile 只接受 int 且 **-1..0xFF**（越界保持 0xFF），
              * 然后 x/y/w/h 逐分量（arg2..arg5）。 */
        fvp_gfx_prim_reset(g, id);
        fvp_gfx_prim_reset_shadow(b, id);
        (void)gfx_set_prim(g, id, GFX_F_TYPE, 2);
        if (argc > 1 && fvp_gfx_is_int(&a[1])) {
            int tile = fvp_gfx_int(&a[1]);

            if (tile >= -1 && tile <= 0xFF) {
                (void)gfx_set_prim(g, id, GFX_F_TILE, tile & 0xFF);
            }
        }
        if (argc > 2 && fvp_gfx_is_int(&a[2])) {
            (void)gfx_set_prim(g, id, GFX_F_X, FVP_S16(fvp_gfx_int(&a[2])));
        }
        if (argc > 3 && fvp_gfx_is_int(&a[3])) {
            (void)gfx_set_prim(g, id, GFX_F_Y, FVP_S16(fvp_gfx_int(&a[3])));
        }
        if (argc > 4 && fvp_gfx_is_int(&a[4])) {
            (void)gfx_set_prim(g, id, GFX_F_W, FVP_S16(fvp_gfx_int(&a[4])));
        }
        if (argc > 5 && fvp_gfx_is_int(&a[5])) {
            (void)gfx_set_prim(g, id, GFX_F_H, FVP_S16(fvp_gfx_int(&a[5])));
        }
        break;
    case 88: /* PrimSetUV(id, u, v)
              * 原版 0x43BEF0：要求 prim+4 == 4（sprite），u/v 各写 u16（int16 语义）。 */
        if (argc > 1 && fvp_gfx_is_int(&a[1])) {
            (void)gfx_set_prim(g, id, GFX_F_U, FVP_S16(fvp_gfx_int(&a[1])));
        }
        if (argc > 2 && fvp_gfx_is_int(&a[2])) {
            (void)gfx_set_prim(g, id, GFX_F_V, FVP_S16(fvp_gfx_int(&a[2])));
        }
        break;
    case 89: /* PrimSetWH(id, w, h)
              * 原版 0x43BF50：w/h 各写 u16 且 flags |= 0x01，末尾 flags |= 0x40。 */
        if (getenv("FVP_DEBUG_TEXT") != NULL) {
            fprintf(stderr, "PrimSetWH prim=%d w=%d h=%d\n", id,
                    argc > 1 ? fvp_gfx_int(&a[1]) : -1,
                    argc > 2 ? fvp_gfx_int(&a[2]) : -1);
        }
        if (argc > 1 && fvp_gfx_is_int(&a[1])) {
            (void)gfx_set_prim(g, id, GFX_F_W, FVP_S16(fvp_gfx_int(&a[1])));
        }
        if (argc > 2 && fvp_gfx_is_int(&a[2])) {
            (void)gfx_set_prim(g, id, GFX_F_H, FVP_S16(fvp_gfx_int(&a[2])));
        }
        break;
    case 90: /* PrimSetXY(id, x, y)
              * 原版 0x43BFA0：x/y 各写 u16（不置任何"已写"位），末尾 flags |= 0x40。 */
        if (getenv("FVP_DEBUG_TEXT") != NULL) {
            fprintf(stderr, "PrimSetXY prim=%d x=%d y=%d\n", id,
                    argc > 1 ? fvp_gfx_int(&a[1]) : -1,
                    argc > 2 ? fvp_gfx_int(&a[2]) : -1);
        }
        if (argc > 1 && fvp_gfx_is_int(&a[1])) {
            (void)gfx_set_prim(g, id, GFX_F_X, FVP_S16(fvp_gfx_int(&a[1])));
        }
        if (argc > 2 && fvp_gfx_is_int(&a[2])) {
            (void)gfx_set_prim(g, id, GFX_F_Y, FVP_S16(fvp_gfx_int(&a[2])));
        }
        break;
    case 91: /* PrimSetZ(id, z) */
        if (argc > 1 && fvp_gfx_is_int(&a[1])) {
            (void)gfx_set_prim(g, id, GFX_F_Z, fvp_gfx_int(&a[1]));
        }
        break;
    case 111: /* TextClear(layer) */
        if (getenv("FVP_DEBUG_TEXT") != NULL) {
            fprintf(stderr, "TextClear layer=%d\n", id);
        }
        gfx_text_clear(g, id);
        if (b->on_text != NULL) {
            b->on_text(b->text_ud, id, NULL, 1);
        }
        break;
    case 112: /* TextColor(layer, c1, c2, c3)：原版 0x43C8D0 逐分量要求 int 且
               * 0..0xFF，不满足的那一个保持原值（不是钳位/取低位）。
               *
               * **三个分量是 ColorSet(7) 调色板的索引，不是 RGB**：handler 对每个
               * 分量做 `mov 0x6a491c(engine, idx, 4) → tw+0x598 / +0x59C / +0x5A0`
               * （0x424800 / 0x424830 / 0x424890 三个 setter），也就是先查表再写
               * 32 位颜色。2026-11-30 用户实测「旁白颜色不对」就是这条：脚本写
               * TextColor(0, 10, 11, 100)，palette[10] = 白，我们却把 10/11/100
               * 当成 RGB 画成了深蓝。
               * 这里查表取**第一个分量**当文字颜色（原版 tw+0x598，绘制主色）；
               * 调色板里没有该条目时退回按 RGB 解释，保持旧行为。 */
        if (getenv("FVP_DEBUG_TEXT") != NULL) {
            fprintf(stderr, "TextColor layer=%d idx=%d,%d,%d (pc=0x%06x)\n", id,
                    argc > 1 ? fvp_gfx_int(&a[1]) : -1,
                    argc > 2 ? fvp_gfx_int(&a[2]) : -1,
                    argc > 3 ? fvp_gfx_int(&a[3]) : -1,
                    (unsigned)vm->last_pc);
        }
        if (argc > 3) {
            int c1 = fvp_gfx_int(&a[1]);
            int c2 = fvp_gfx_int(&a[2]);
            int c3 = fvp_gfx_int(&a[3]);
            int pr = 0;
            int pg = 0;
            int pb = 0;
            int pa = 0;

            if (fvp_gfx_is_int(&a[1]) && fvp_vm_color_get(vm, c1, &pr, &pg, &pb,
                                                          &pa)) {
                gfx_text_set_color_ex(g, id, pr, pg, pb, 1, 1, 1);
                if (getenv("FVP_DEBUG_TEXT") != NULL) {
                    fprintf(stderr,
                            "TextColor layer=%d palette[%d]=(%d,%d,%d,%d)\n",
                            id, c1, pr, pg, pb, pa);
                }
            } else {
                gfx_text_set_color_ex(g, id, c1, c2, c3,
                                      fvp_gfx_is_int(&a[1]),
                                      fvp_gfx_is_int(&a[2]),
                                      fvp_gfx_is_int(&a[3]));
            }
        }
        break;
    case 120: /* TextOutSize(layer, w, h)：两个分量各自要求 int 才写（原版 handler
               * 0x43C960 逐分量 cmpb type==2 + 范围检查），越界/非 int 保持原值。 */
        if (getenv("FVP_DEBUG_TEXT") != NULL) {
            fprintf(stderr, "TextOutSize: argc=%u layer=%d a1=%lld a2=%lld\n",
                    (unsigned)argc, id, (long long)fvp_gfx_int(&a[1]),
                    (long long)fvp_gfx_int(&a[2]));
        }
        if (argc > 2) {
            int oa = (argc > 1 && fvp_gfx_is_int(&a[1]))
                         ? fvp_gfx_int(&a[1])
                         : -1;
            int ob = fvp_gfx_is_int(&a[2]) ? fvp_gfx_int(&a[2]) : -1;

            gfx_text_set_out_size(g, id, oa, ob);
        }
        break;
    case 122: /* TextPos(layer, x, y)：原版逐轴写 tw+0x5E8/+0x5EA（面板内光标），
               * 每个轴都要求 int；非 int 的那一轴保持原值。 */
        if (getenv("FVP_DEBUG_TEXT") != NULL) {
            fprintf(stderr, "TextPos layer=%d x=%d y=%d\n", id,
                    argc > 1 ? fvp_gfx_int(&a[1]) : -1,
                    argc > 2 ? fvp_gfx_int(&a[2]) : -1);
        }
        if (argc > 2) {
            int has_x = fvp_gfx_is_int(&a[1]);
            int has_y = fvp_gfx_is_int(&a[2]);

            gfx_text_set_pos_ex(g, id, has_x ? fvp_gfx_int(&a[1]) : 0,
                                has_y ? fvp_gfx_int(&a[2]) : 0, has_x, has_y);
        }
        break;
    case 110: /* TextBuff(layer, w, h)：建/改该层的离屏文本面板（原版 0x430EA0）。
               * 图元驱动模式下 gfx 用它当文本区尺寸（换行宽度 / 行数上限）；
               * 旧路径 --text-fixed-layout 不读它，冻结基线不变。 */
        if (getenv("FVP_DEBUG_TEXT") != NULL) {
            fprintf(stderr, "TextBuff layer=%d w=%d h=%d\n", id,
                    argc > 1 ? fvp_gfx_int(&a[1]) : -1,
                    argc > 2 ? fvp_gfx_int(&a[2]) : -1);
        }
        /* 原版 0x43C830：arg0 必须是 int 且在 0..0x1F（层号），否则整条忽略；
         * w/h 各自缺省 8，只有"是 int 且 >= 0"时才覆盖；随后调 0x430EA0。 */
        if (argc > 0 && fvp_gfx_is_int(&a[0])) {
            int layer = fvp_gfx_int(&a[0]);
            int bw = 8;
            int bh = 8;

            if (layer >= 0 && layer <= 0x1F) {
                if (argc > 1 && fvp_gfx_is_int(&a[1]) && fvp_gfx_int(&a[1]) >= 0) {
                    bw = fvp_gfx_int(&a[1]);
                }
                if (argc > 2 && fvp_gfx_is_int(&a[2]) && fvp_gfx_int(&a[2]) >= 0) {
                    bh = fvp_gfx_int(&a[2]);
                }
                (void)gfx_text_set_buff(g, layer, bw, bh);
            }
        }
        break;
    case 123: /* TextPrint(layer, text) */
        if (argc > 1 && a[1].type == (uint8_t)FVP_STR) {
            const char *s = a[1].str->data;
            int n = (int)a[1].str->len;
            /* render.py drops one-byte numeric handles (unresolved text
             * variable signature); real one-digit lines never occur. */
            int numeric = (n == 1 && s[0] >= '0' && s[0] <= '9');
            if (!numeric) {
                gfx_text_append(g, id, s);
                if (b->on_text != NULL) {
                    b->on_text(b->text_ud, id, s, 0);
                }
            }
        }
        break;
    case 126: /* TextSize(layer, w, h)：原版 handler 0x43CD60 逐分量要求 int +
               * 范围（12..64 / 8..32），越界/非 int 的那一个保持原值。 */
        if (getenv("FVP_DEBUG_TEXT") != NULL) {
            fprintf(stderr, "TextSize layer=%d w=%d h=%d (pc=0x%06x)\n", id,
                    argc > 1 ? fvp_gfx_int(&a[1]) : -1,
                    argc > 2 ? fvp_gfx_int(&a[2]) : -1,
                    (unsigned)vm->last_pc);
        }
        if (argc > 1) {
            int has_w = fvp_gfx_is_int(&a[1]);
            int has_h = (argc > 2) && fvp_gfx_is_int(&a[2]);
            int w = has_w ? fvp_gfx_int(&a[1]) : 0;
            int h = has_h ? fvp_gfx_int(&a[2]) : 0;
            /* FVP_TEXT_HD_SCALE="fx,fy"：把 TextSize 的**逻辑**尺寸换成 HD 画布
             * 尺寸（五彩斑斓 1.875/1.6875、星空 2.4/1.8 —— 与
             * ref/title-enter.json 里 exe 的 float32 因子同源）。
             * 为什么需要这个开关：脚本的 TextSize 是逻辑坐标（19×1.6875≈32 px），
             * 原版 HD 引擎会换到画布尺寸；我们目前直接用逻辑值挑字体，19 px 在
             * 图集（30/32/34/56/61）里没有对应档 → 退回内建 8×16 点阵，正文显得
             * 明显偏小（2026-11-30 用户实测）。默认不设 → 行为完全不变。 */
            {
                const char *hs = getenv("FVP_TEXT_HD_SCALE");

                if (hs != NULL && hs[0] != '\0') {
                    double fx = 1.0;
                    double fy = 1.0;

                    if (sscanf(hs, "%lf,%lf", &fx, &fy) == 2 && fx > 0.0 &&
                        fy > 0.0) {
                        /* 只换算**高度**（= 字号）：宽度是"格宽"，原版
                         * TextSize 的合法范围是 12..64，39×1.875=73 会被这个
                         * 上限截断，截断后反而更小（实测 73→32）。宽度是否也
                         * 需要换算还没证据，先不动它。 */
                        (void)fx;
                        if (has_h) {
                            h = (int)((double)h * fy + 0.5);
                        }
                    }
                }
            }
            gfx_text_set_size_ex(g, id, w, h, has_w, has_h);
        }
        break;
    case 129: /* TextSpeed(layer, ms)：存进 32 个窗口属性，同时交给渲染层，
               * 逐字显示（--typewriter）打开时按这个速度推进。 */
        if (argc > 1) {
            gfx_text_set_speed(g, id, fvp_gfx_int(&a[1]));
        }
        break;
    default:
        return 0; /* 主 switch 也没有 case 的命令：仍算未实现 */
    }
    return 1;
}

/* ------------------------------------------------------------------ */
/* Optional audio forwarding (docs/04-audio.md, "运行时接线")          */
/*                                                                     */
/* Ids are the hcb command-table ids (cmd_table.json), which is what the */
/* VM dispatches on.  Note they are NOT the exe's alphabetical        */
/* registration indices: the legacy sound API is 100..107 here:       */
/*   0 AudioLoad(2)      1 AudioPlay(2)     2 AudioSilentOn(1)        */
/*   3 AudioState(1)     4 AudioStop(2)     5 AudioType(2)            */
/*   6 AudioVol(3)                                                    */
/*   100 SoundLoad(2)    101 SoundMasterVol(1)  102 SoundPlay(3)      */
/*   103 SoundSilentOn(1) 104 SoundStop(2)  105 SoundType(2)          */
/*   106 SoundTypeVol(2) 107 SoundVol(3)                              */
/*                                                                     */
/* Everything below only runs when fvp_vm_attach_snd() installed a     */
/* bridge; fvm.exe never does, so all of these ids keep the exact      */
/* pre-existing "unimplemented command" behaviour there (counted in     */
/* the unknown-command histogram, temp value untouched).               */
/* ------------------------------------------------------------------ */

static void fvp_snd_emit(FvpSndBridge *b, const FvpSndEvent *ev)
{
    if (b != NULL && b->on_event != NULL) {
        b->on_event(b->event_ud, ev);
    }
}

static int fvp_snd_clamp(int v, int lo, int hi)
{
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

/* Category implied by the resource name prefix.  The prefixes are unambiguous
 * in this game's script ("bgm/", "bgm2/", "voice/", "se/", "se_env/",
 * "se_sys/"); matching is case-insensitive because both "BGM/050" and
 * "bgm/001" occur. */
static int fvp_snd_cat_from_name(const char *name)
{
    char tok[16];
    size_t n = 0;
    const char *p = name;
    if (name == NULL) {
        return FVP_SND_CAT_UNKNOWN;
    }
    while (*p != '\0' && *p != '/' && *p != '\\' && n + 1u < sizeof tok) {
        char c = *p++;
        if (c >= 'A' && c <= 'Z') c = (char)(c - 'A' + 'a');
        tok[n++] = c;
    }
    tok[n] = '\0';
    if (n == 0) {
        return FVP_SND_CAT_UNKNOWN;
    }
    if (strcmp(tok, "bgm") == 0 || strcmp(tok, "bgm2") == 0) {
        return FVP_SND_CAT_BGM;
    }
    if (strcmp(tok, "voice") == 0 || strcmp(tok, "voice2") == 0) {
        return FVP_SND_CAT_VOICE;
    }
    if (strcmp(tok, "se") == 0 || strcmp(tok, "se_env") == 0 ||
        strcmp(tok, "se_sys") == 0 || strcmp(tok, "sound") == 0 ||
        strcmp(tok, "env") == 0) {
        return FVP_SND_CAT_SE;
    }
    return FVP_SND_CAT_UNKNOWN;
}

/* AudioType(ch, type) / SoundType(idx, type) select one of the engine sound
 * manager's 10 mixing groups (master + group + per-source volume, see the
 * 0x436080 gain computation in work/iroseka_HD.asm).  The traced 900k run
 * shows AudioType(ch,1) used for BGM channels and AudioType(ch,0) for voice
 * channels (0x26500 loads "voice/..." right after AudioType(ch,0)); the
 * legacy SoundType group 0..4 is likewise the SE groups.  Resource name
 * prefixes remain authoritative, this is only the fallback for names that
 * carry no prefix. */
static int fvp_snd_cat_from_type(int type)
{
    if (type == 1) {
        return FVP_SND_CAT_BGM;
    }
    if (type == 0) {
        return FVP_SND_CAT_VOICE;
    }
    if (type >= 2 && type < FVP_SND_TYPES) {
        return FVP_SND_CAT_SE;
    }
    return FVP_SND_CAT_UNKNOWN;
}

/* The prototype VM has no options/save layer, so the script's volume globals
 * are seeded from commands that are stubs here: at run time SoundMasterVol
 * and SoundTypeVol always arrive as 0 and AudioVol/SoundVol as 0 or 1 (the
 * real game reads those options from its save data).  A literal 0 would mute
 * the whole prototype.  Rule used here:
 *
 *   - a master/group value stays at its 100 default until the script sends
 *     that same field a non-zero value (then the option layer is considered
 *     present and every later value, including a real 0 mute, is applied);
 *   - the per-source volume is applied only once the master or any group is
 *     configured, so the "1" the script passes in the prototype (which is
 *     itself a missing option value) does not make BGM 1 % loud.
 *
 * A shell that parses the real options can simply send the real values
 * through the normal commands before the VM runs and the rule becomes a
 * no-op.  Documented in docs/04-audio.md. */
static int fvp_snd_volume_configured(const FvpSndBridge *b)
{
    int i;
    if (b == NULL) {
        return 0;
    }
    if (b->master_configured) {
        return 1;
    }
    for (i = 0; i < FVP_SND_TYPES; i++) {
        if (b->type_configured[i]) {
            return 1;
        }
    }
    return 0;
}

static int fvp_snd_master_effective(const FvpSndBridge *b)
{
    return (b != NULL && b->master_configured) ? b->master_vol : 100;
}

static int fvp_snd_type_effective(const FvpSndBridge *b, int type)
{
    if (b != NULL && type >= 0 && type < FVP_SND_TYPES &&
        b->type_configured[type]) {
        return b->type_vol[type];
    }
    return 100;
}

static int fvp_snd_chan_effective(const FvpSndBridge *b, const FvpSndSlot *sl)
{
    return fvp_snd_volume_configured(b) ? sl->volume : 100;
}

float fvp_snd_gain_calc(int slot_vol, int master_vol, int type_vol, int silent)
{
    double g;

    if (silent) {
        return 0.0f;
    }
    g = ((double)slot_vol / 100.0) * ((double)master_vol / 100.0) *
        ((double)type_vol / 100.0);
    if (g < 0.0) {
        g = 0.0;
    }
    if (g > 1.0) {
        g = 1.0;
    }
    return (float)g;
}

static float fvp_snd_gain(const FvpSndBridge *b, const FvpSndSlot *sl)
{
    int type_vol;

    if (b == NULL || sl == NULL) {
        return 0.0f;
    }
    type_vol = (sl->type >= 0 && sl->type < FVP_SND_TYPES)
                   ? fvp_snd_type_effective(b, sl->type)
                   : 100;
    return fvp_snd_gain_calc(fvp_snd_chan_effective(b, sl),
                             fvp_snd_master_effective(b), type_vol,
                             sl->silent);
}

static void fvp_snd_refresh_gains(FvpSndBridge *b)
{
    int c;
    if (b == NULL || b->snd == NULL || snd_set_vol == NULL) {
        return;
    }
    for (c = 0; c < SND_CH_COUNT; c++) {
        if (b->chan_owner[c] != NULL) {
            snd_set_vol(b->snd, c, fvp_snd_gain(b, b->chan_owner[c]));
        }
    }
}

/* BGM -> the single BGM channel, voice -> the voice channel, everything else
 * (SE) -> round robin over the remaining SND channels, as required by the
 * mixer's channel layout (docs/04-audio.md). */
static int fvp_snd_pick_chan(FvpSndBridge *b, int cat, int fallback)
{
    int span;
    if (cat == FVP_SND_CAT_BGM) {
        /* 两个 BGM 通道轮换：如果当前通道正在响，新曲先装到另一个通道，
         * 由调用方做交叉淡入淡出（docs/04-audio.md）。 */
        if (b->snd != NULL && b->bgm_chan == SND_CH_BGM) {
            return SND_CH_BGM;
        }
        return b->bgm_chan;
    }
    if (cat == FVP_SND_CAT_VOICE) {
        return SND_CH_VOICE;
    }
    if (cat == FVP_SND_CAT_SE) {
        span = SND_CH_COUNT - SND_CH_SE;
        if (span <= 0) {
            return SND_CH_SE;
        }
        if (b->se_next < 0 || b->se_next >= span) {
            b->se_next = 0;
        }
        return SND_CH_SE + b->se_next++;
    }
    if (fallback >= 0 && fallback < SND_CH_COUNT) {
        return fallback;
    }
    return SND_CH_SE;
}

static void fvp_snd_set_name(FvpSndSlot *sl, const char *name)
{
    free(sl->name);
    sl->name = NULL;
    if (name != NULL) {
        sl->name = fvp_xstrdup(name);
    }
}

static void fvp_snd_detach_chan(FvpSndBridge *b, FvpSndSlot *sl)
{
    if (b != NULL && sl->snd_chan >= 0 && sl->snd_chan < SND_CH_COUNT &&
        b->chan_owner[sl->snd_chan] == sl) {
        b->chan_owner[sl->snd_chan] = NULL;
    }
    /* Must be cleared even when the channel had already been taken over by
     * another slot, otherwise a later Stop would silence that new owner. */
    sl->snd_chan = -1;
}

static void fvp_snd_stop_slot(FvpSndBridge *b, FvpSndSlot *sl)
{
    if (b == NULL || sl == NULL) {
        return;
    }
    if (sl->snd_chan >= 0 && sl->snd_chan < SND_CH_COUNT) {
        if (snd_stop != NULL) {
            snd_stop(b->snd, sl->snd_chan);
        }
        fvp_snd_detach_chan(b, sl);
    }
    sl->playing = 0;
}

/* Resolve + decode + hand the PCM to the mixer.  This is the only place that
 * reads a resource package, and it only runs on a Play command: a 116 s Ogg
 * BGM is ~22 MB decoded, so nothing may be decoded at Load time. */
static int fvp_snd_start(FvpVM *vm, uint16_t cid, FvpSndSlot *sl, int slot_index,
                         int cat_hint, int fallback_chan, int loop)
{
    FvpSndBridge *b = vm->snd_bridge;
    FvpSndEvent ev;
    uint8_t *data = NULL;
    size_t size = 0;
    const char *archive = NULL;
    int cat;
    int ch;
    int rc;
    int is_ogg;

    memset(&ev, 0, sizeof ev);
    ev.cid = (int)cid;
    ev.kind = FVP_SND_EV_PLAY;
    ev.slot = slot_index;
    ev.chan = -1;
    ev.category = FVP_SND_CAT_UNKNOWN;
    ev.loop = loop;
    ev.type = sl->type;
    ev.name = sl->name;
    if (b == NULL) {
        return -1;
    }
    b->stats.plays += 1;
    if (sl->name == NULL) {
        /* Play on a slot that was never loaded (the legacy Sound API does
         * this for slots whose name global the missing save layer left
         * empty); count it and stay silent, like an empty engine source. */
        b->stats.unresolved += 1;
        fvp_snd_emit(b, &ev);
        return -1;
    }

    cat = fvp_snd_cat_from_name(sl->name);
    if (cat == FVP_SND_CAT_UNKNOWN) {
        cat = fvp_snd_cat_from_type(sl->type);
    }
    if (cat == FVP_SND_CAT_UNKNOWN) {
        cat = cat_hint;
    }
    ev.category = cat;

    /* A BGM always loops; the script itself passes AudioPlay(ch, true), but
     * a "0" here means the int-literal 0, and the engine's play flag is only
     * about looping, not about starting playback. */
    if (cat == FVP_SND_CAT_BGM) {
        loop = 1;
    }
    ev.loop = loop;

    rc = fvp_snd_bank_read(b, sl->name, &data, &size, &archive);
    if (rc != 0) {
        b->stats.unresolved += 1;
        ev.archive = NULL;
        fvp_snd_emit(b, &ev);
        if (!vm->quiet) {
            fprintf(stderr, "snd: cannot resolve '%s' (rc=%d)\n", sl->name, rc);
        }
        return -1;
    }
    b->stats.resolved += 1;
    ev.archive = archive;

    is_ogg = size >= 4u && memcmp(data, "OggS", 4) == 0;
    /* The engine's start routine clears the per-channel silence flag
     * (4410b0 writes +0x14 = 0), so a Play always becomes audible again. */
    sl->silent = 0;
    ch = fvp_snd_pick_chan(b, cat, fallback_chan);
    if (is_ogg) {
        rc = snd_play_ogg(b->snd, ch, data, size, loop,
                          fvp_snd_gain(b, sl));
    } else {
        rc = snd_play_wav(b->snd, ch, data, size, loop,
                          fvp_snd_gain(b, sl));
    }
    free(data);
    if (rc != 0) {
        b->stats.decode_fail += 1;
        if (!vm->quiet) {
            fprintf(stderr, "snd: cannot decode '%s' from %s (rc=%d)\n",
                    sl->name, archive != NULL ? archive : "?", rc);
        }
        fvp_snd_emit(b, &ev);
        return -1;
    }

    /* BGM 切曲：新曲在 ch 上淡入，旧 BGM 通道淡出（两条通道同时有声）。 */
    if (cat == FVP_SND_CAT_BGM) {
        if (b->bgm_chan != ch && b->snd != NULL && b->bgm_xfade_ms > 0 &&
            snd_is_playing(b->snd, b->bgm_chan)) {
            if (snd_crossfade != NULL) {
                snd_crossfade(b->snd, b->bgm_chan, ch, b->bgm_xfade_ms);
            }
            b->stats.bgm_crossfades += 1;
            if (!vm->quiet) {
                fprintf(stderr, "snd: bgm crossfade %d -> %d (%d ms)\n",
                        b->bgm_chan, ch, b->bgm_xfade_ms);
            }
        }
        b->bgm_chan = ch;
    }

    /* The previous owner of this mixer channel (if any) is now silent. */
    if (b->chan_owner[ch] != NULL && b->chan_owner[ch] != sl) {
        b->chan_owner[ch]->playing = 0;
        b->chan_owner[ch]->snd_chan = -1;
    }
    if (sl->snd_chan >= 0 && sl->snd_chan != ch) {
        fvp_snd_detach_chan(b, sl);
    }
    sl->playing = 1;
    sl->loop = loop;
    sl->snd_chan = ch;
    b->chan_owner[ch] = sl;
    ev.chan = ch;
    if (snd_set_vol != NULL) {
        snd_set_vol(b->snd, ch, fvp_snd_gain(b, sl));
    }
    if (cat == FVP_SND_CAT_BGM) {
        b->stats.plays_bgm += 1;
    } else if (cat == FVP_SND_CAT_VOICE) {
        b->stats.plays_voice += 1;
    } else {
        b->stats.plays_se += 1;
    }
    ev.ok = 1;
    fvp_snd_emit(b, &ev);
    return 0;
}

static int fvp_snd_state(FvpSndBridge *b, const FvpSndSlot *sl)
{
    int playing;
    if (b == NULL || sl == NULL) {
        return 0;
    }
    playing = sl->playing;
    if (playing && sl->snd_chan >= 0 && snd_is_playing != NULL) {
        playing = snd_is_playing(b->snd, sl->snd_chan);
    }
    return playing ? 1 : 0;
}

/* Returns 1 when the command was handled (bridge attached), 0 to let the
 * normal dispatch path run -- which is what binaries without an audio
 * context (bin/fvm.exe) always get. */
static int fvp_sys_snd(FvpVM *vm, FvpThread *t, const FvpValue *a, uint32_t argc,
                       uint16_t cid)
{
    FvpSndBridge *b = vm->snd_bridge;
    FvpSndSlot *sl;
    FvpSndEvent ev;
    int arg0;
    int arg1;
    const char *name;

    if (b == NULL || snd_play_ogg == NULL) {
        return 0; /* not attached / not linked: keep the old no-op path */
    }
    arg0 = argc > 0 ? fvp_gfx_int(&a[0]) : 0;
    arg1 = argc > 1 ? fvp_gfx_int(&a[1]) : 0;
    name = (argc > 1 && a[1].type == (uint8_t)FVP_STR && a[1].str != NULL)
               ? a[1].str->data
               : NULL;

    memset(&ev, 0, sizeof ev);
    ev.cid = (int)cid;
    ev.slot = -1;
    ev.category = FVP_SND_CAT_UNKNOWN;
    ev.ok = 1;
    ev.type = -1;

    switch (cid) {
    case 0: /* AudioLoad(ch, name): remember the slot -> name mapping */
        if (arg0 < 0 || arg0 >= FVP_SND_AUDIO_SLOTS) {
            return 1;
        }
        sl = &b->audio[arg0];
        fvp_snd_stop_slot(b, sl);
        fvp_snd_set_name(sl, name);
        b->stats.loads += 1;
        ev.kind = FVP_SND_EV_LOAD;
        ev.slot = arg0;
        ev.name = sl->name;
        ev.category = fvp_snd_cat_from_name(sl->name);
        ev.ok = name != NULL;
        fvp_snd_emit(b, &ev);
        return 1;
    case 1: /* AudioPlay(ch, loopFlag) */
        if (arg0 < 0 || arg0 >= FVP_SND_AUDIO_SLOTS) {
            return 1;
        }
        (void)fvp_snd_start(vm, cid, &b->audio[arg0], arg0,
                            FVP_SND_CAT_UNKNOWN, arg0, arg1 != 0);
        return 1;
    case 2: /* AudioSilentOn(ch) */
        if (arg0 < 0 || arg0 >= FVP_SND_AUDIO_SLOTS) {
            return 1;
        }
        sl = &b->audio[arg0];
        sl->silent = 1;
        b->stats.silent_on += 1;
        fvp_snd_refresh_gains(b);
        ev.kind = FVP_SND_EV_SILENT;
        ev.slot = arg0;
        ev.name = sl->name;
        fvp_snd_emit(b, &ev);
        return 1;
    case 3: /* AudioState(ch) -> bool: still playing? */
        if (arg0 < 0 || arg0 >= FVP_SND_AUDIO_SLOTS) {
            t->temp = fvp_make_int(0);
            return 1;
        }
        sl = &b->audio[arg0];
        b->stats.states += 1;
        /* 返回值是**布尔**：原版 handler 0x439D60 在“在播”时只写类型字节 1
         * （0x439DA8 movb $1,0x814），否则什么都不写（= 类型 0）。第 482 轮修。 */
        t->temp = fvp_vm_make_bool(vm, fvp_snd_state(b, sl));
        ev.kind = FVP_SND_EV_STATE;
        ev.slot = arg0;
        ev.ok = t->temp.i != 0;
        ev.name = sl->name;
        fvp_snd_emit(b, &ev);
        return 1;
    case 4: /* AudioStop(ch, fadeMs): fade is ignored (hard stop) */
        if (arg0 < 0 || arg0 >= FVP_SND_AUDIO_SLOTS) {
            return 1;
        }
        sl = &b->audio[arg0];
        fvp_snd_stop_slot(b, sl);
        b->stats.stops += 1;
        ev.kind = FVP_SND_EV_STOP;
        ev.slot = arg0;
        ev.name = sl->name;
        fvp_snd_emit(b, &ev);
        return 1;
    case 5: /* AudioType(ch, type 0..9) */
        if (arg0 < 0 || arg0 >= FVP_SND_AUDIO_SLOTS) {
            return 1;
        }
        sl = &b->audio[arg0];
        sl->type = fvp_snd_clamp(arg1, 0, FVP_SND_TYPES - 1);
        b->stats.types += 1;
        fvp_snd_refresh_gains(b);
        ev.kind = FVP_SND_EV_TYPE;
        ev.slot = arg0;
        ev.type = sl->type;
        ev.category = fvp_snd_cat_from_type(sl->type);
        ev.name = sl->name;
        fvp_snd_emit(b, &ev);
        return 1;
    case 6: /* AudioVol(ch, vol 0..100, fadeMs) */
        if (arg0 < 0 || arg0 >= FVP_SND_AUDIO_SLOTS) {
            return 1;
        }
        sl = &b->audio[arg0];
        sl->volume = fvp_snd_clamp(arg1, 0, 100);
        b->stats.vols += 1;
        fvp_snd_refresh_gains(b);
        ev.kind = FVP_SND_EV_VOL;
        ev.slot = arg0;
        ev.volume = sl->volume;
        ev.name = sl->name;
        fvp_snd_emit(b, &ev);
        return 1;

    case 100: /* SoundLoad(idx 0..255, name) */
        if (arg0 < 0 || arg0 >= FVP_SND_SOUND_SLOTS) {
            return 1;
        }
        sl = &b->sound[arg0];
        fvp_snd_stop_slot(b, sl);
        fvp_snd_set_name(sl, name);
        b->stats.loads += 1;
        ev.kind = FVP_SND_EV_LOAD;
        ev.slot = arg0;
        ev.name = sl->name;
        ev.category = fvp_snd_cat_from_name(sl->name);
        ev.ok = name != NULL;
        fvp_snd_emit(b, &ev);
        return 1;
    case 101: /* SoundMasterVol(vol 0..100) */
        b->master_vol = fvp_snd_clamp(arg0, 0, 100);
        if (b->master_vol != 0) {
            b->master_configured = 1;
        }
        b->stats.vols += 1;
        fvp_snd_refresh_gains(b);
        ev.kind = FVP_SND_EV_VOL;
        ev.volume = b->master_vol;
        fvp_snd_emit(b, &ev);
        return 1;
    case 102: /* SoundPlay(idx, playFlag, fadeMs) */
        if (arg0 < 0 || arg0 >= FVP_SND_SOUND_SLOTS) {
            return 1;
        }
        (void)fvp_snd_start(vm, cid, &b->sound[arg0], arg0,
                            FVP_SND_CAT_SE, -1, arg1 != 0);
        return 1;
    case 103: /* SoundSilentOn(idx) */
        if (arg0 < 0 || arg0 >= FVP_SND_SOUND_SLOTS) {
            return 1;
        }
        sl = &b->sound[arg0];
        sl->silent = 1;
        b->stats.silent_on += 1;
        fvp_snd_refresh_gains(b);
        ev.kind = FVP_SND_EV_SILENT;
        ev.slot = arg0;
        ev.name = sl->name;
        fvp_snd_emit(b, &ev);
        return 1;
    case 104: /* SoundStop(idx, fadeMs) */
        if (arg0 < 0 || arg0 >= FVP_SND_SOUND_SLOTS) {
            return 1;
        }
        sl = &b->sound[arg0];
        fvp_snd_stop_slot(b, sl);
        b->stats.stops += 1;
        ev.kind = FVP_SND_EV_STOP;
        ev.slot = arg0;
        ev.name = sl->name;
        fvp_snd_emit(b, &ev);
        return 1;
    case 105: /* SoundType(idx, type 0..9) */
        if (arg0 < 0 || arg0 >= FVP_SND_SOUND_SLOTS) {
            return 1;
        }
        sl = &b->sound[arg0];
        sl->type = fvp_snd_clamp(arg1, 0, FVP_SND_TYPES - 1);
        b->stats.types += 1;
        fvp_snd_refresh_gains(b);
        ev.kind = FVP_SND_EV_TYPE;
        ev.slot = arg0;
        ev.type = sl->type;
        ev.category = fvp_snd_cat_from_type(sl->type);
        ev.name = sl->name;
        fvp_snd_emit(b, &ev);
        return 1;
    case 106: /* SoundTypeVol(type 0..9, vol 0..100) */
        if (arg0 < 0 || arg0 >= FVP_SND_TYPES) {
            return 1;
        }
        b->type_vol[arg0] = fvp_snd_clamp(arg1, 0, 100);
        if (b->type_vol[arg0] != 0) {
            b->type_configured[arg0] = 1;
        }
        b->stats.vols += 1;
        fvp_snd_refresh_gains(b);
        ev.kind = FVP_SND_EV_VOL;
        ev.type = arg0;
        ev.volume = b->type_vol[arg0];
        fvp_snd_emit(b, &ev);
        return 1;
    case 107: /* SoundVol(idx, vol 0..100, fadeMs) */
        if (arg0 < 0 || arg0 >= FVP_SND_SOUND_SLOTS) {
            return 1;
        }
        sl = &b->sound[arg0];
        sl->volume = fvp_snd_clamp(arg1, 0, 100);
        b->stats.vols += 1;
        fvp_snd_refresh_gains(b);
        ev.kind = FVP_SND_EV_VOL;
        ev.slot = arg0;
        ev.volume = sl->volume;
        ev.name = sl->name;
        fvp_snd_emit(b, &ev);
        return 1;
    default:
        break;
    }
    return 0;
}

int fvp_snd_bridge_set_master(FvpSndBridge *b, int vol)
{
    if (b == NULL) {
        return -1;
    }
    vol = fvp_snd_clamp(vol, 0, 100);
    b->master_vol = vol;
    b->master_configured = 1;
    fvp_snd_refresh_gains(b);
    return vol;
}

int fvp_snd_bridge_master(const FvpSndBridge *b)
{
    return fvp_snd_master_effective(b);
}

/* 按混音组读写音量：与 AudioVol/SoundVol（case 里直接写 b->type_vol[arg0]）
 * 落在同一个数组上，所以外壳面板与脚本设的是同一个值。 */
int fvp_snd_bridge_set_type_vol(FvpSndBridge *b, int type, int vol)
{
    if (b == NULL || type < 0 || type >= FVP_SND_TYPES) {
        return -1;
    }
    vol = fvp_snd_clamp(vol, 0, 100);
    b->type_vol[type] = vol;
    b->type_configured[type] = 1;
    fvp_snd_refresh_gains(b);
    return vol;
}

int fvp_snd_bridge_type_vol(const FvpSndBridge *b, int type)
{
    if (b == NULL || type < 0 || type >= FVP_SND_TYPES) {
        return -1;
    }
    return b->type_vol[type];
}

void fvp_syscall(FvpVM *vm, FvpThread *t, uint16_t cid)
{
    uint32_t argc = cid < FVP_CMD_COUNT ? (uint32_t)fvp_cmd_argc[cid] : 0u;
    FvpValue args[FVP_MAX_ARGC] = {0}; /* zero == fvp_make_int(0) */
    int32_t sp_before = t->sp;
    uint32_t k;

    vm->gfx_handled = 0;
    /* 诊断：FVP_TRACE_CIDS=1 时按首次出现打印每条命令（含步数），用来回答
     * "脚本到底调没调这条命令"这类问题（例如 Motion*(42/48/54) 在 headless 里
     * 是否真的被调用过，见 CHANGELOG 五十九续）。 */
    if (getenv("FVP_TRACE_CIDS") != NULL) {
        static unsigned char seen[512];
        if (cid < 512u && !seen[cid]) {
            seen[cid] = 1;
            fprintf(stderr, "cid %u first at step %llu\n", (unsigned)cid,
                    (unsigned long long)vm->steps);
        }
    }
    if (argc > (uint32_t)FVP_MAX_ARGC) {
        argc = (uint32_t)FVP_MAX_ARGC;
    }
    /* Reference: for _ in range(argc): args.insert(0, pop(t)) */
    for (k = argc; k > 0; --k) {
        args[k - 1] = fvp_thread_pop(t);
    }
    if (getenv("FVP_DBG_SYS") != NULL &&
        (cid == 8u || cid == 9u || cid == 31u || cid == 34u ||
         cid == 35u || cid == 36u || cid == 40u || cid == 44u ||
         cid == 59u || cid == 62u || cid == 131u || cid == 133u ||
         cid == 42u || cid == 48u || cid == 54u || cid == 57u ||
         cid == 77u || cid == 80u || cid == 85u || cid == 86u ||
         cid == 87u || cid == 22u)) {
        uint32_t j;

        fprintf(stderr, "sys %u pc=0x%x step=%llu", (unsigned)cid,
                vm->cur != NULL ? (unsigned)vm->cur->pc : 0u,
                (unsigned long long)vm->steps);
        for (j = 0; j < argc && j < 4u; ++j) {
            fprintf(stderr, " a%u(t%u", (unsigned)(j + 1),
                    (unsigned)args[j].type);
            if (args[j].type == (uint8_t)FVP_STR && args[j].str != NULL) {
                fprintf(stderr, " \"%.20s\"", args[j].str->data);
            } else {
                fprintf(stderr, " %lld", (long long)args[j].i);
            }
            fputc(')', stderr);
        }
        fputc('\n', stderr);
    }

    /* 诊断 FVP_DBG_PRIM=<id>：把这个图元收到的每条命令连同实参写进 stderr，
     * 用来回答"prim.x/y/scale 到底是谁写的"。必须放在 gfx 转发之前 ——
     * PrimSet* 会在下面被 fvp_sys_gfx 吃掉并 return。只读，不改语义。 */
    if (getenv("FVP_DBG_PRIM") != NULL && argc > 0 &&
        args[0].type == (uint8_t)FVP_INT &&
        (int)args[0].i == atoi(getenv("FVP_DBG_PRIM"))) {
        uint32_t j;

        fprintf(stderr, "[prim%ld] cid=%u argc=%u pc=0x%x steps=%llu",
                (long)args[0].i, (unsigned)cid, (unsigned)argc,
                vm->cur != NULL ? (unsigned)vm->cur->pc : 0u,
                (unsigned long long)vm->steps);
        for (j = 1; j < argc && j < 5u; ++j) {
            if (args[j].type == (uint8_t)FVP_INT) {
                fprintf(stderr, " a%u=%lld", (unsigned)j,
                        (long long)args[j].i);
            } else if (args[j].type == (uint8_t)FVP_FLOAT) {
                fprintf(stderr, " a%u=%.3f", (unsigned)j, args[j].f);
            } else if (args[j].type == (uint8_t)FVP_STR) {
                fprintf(stderr, " a%u='%s'", (unsigned)j,
                        args[j].str != NULL ? args[j].str->data : "");
            } else {
                fprintf(stderr, " a%u=<type%d>", (unsigned)j,
                        (int)args[j].type);
            }
        }
        fputc('\n', stderr);
    }

    /* Rendering commands: forward to the attached gfx context, if any.
     * gfx_set_prim is the weak-symbol probe (all renderer symbols are weak,
     * and no context exists in binaries that do not link src/gfx.c). */
    /* 诊断开关 FVP_NO_GFX=1：即使挂了 gfx 也跳过渲染命令的转发（脚本走向按"无渲染器"
     * 处理），用来回答"是不是 gfx 分支改变了脚本走向"这类问题（CHANGELOG 六十八续）。 */
    if (vm->gfx_bridge != NULL && gfx_set_prim != NULL &&
        getenv("FVP_NO_GFX") == NULL) {
        int rargc = fvp_gfx_argc(cid, argc);
        if (rargc > (int)FVP_MAX_ARGC) {
            rargc = (int)FVP_MAX_ARGC;
        }
        if (rargc != (int)argc) {
            /* The renderer's own argc table disagrees with the VM's; take
             * the call's arguments from the top of the operand stack without
             * changing the VM's pop behaviour (see fvp_gfx_argc()). */
            FvpValue raw[FVP_MAX_ARGC];
            int32_t depth = sp_before;
            int j;
            if (depth > t->scap) {
                depth = t->scap;
            }
            for (j = 0; j < rargc; j++) {
                int32_t idx = depth - rargc + j;
                raw[j] = (t->stack != NULL && idx >= 0 && idx < depth)
                             ? t->stack[idx]
                             : fvp_make_int(0);
            }
            if (fvp_sys_gfx(vm, t, raw, (uint32_t)rargc, cid)) {
                vm->gfx_handled = 1;
            }
        } else {
            if (fvp_sys_gfx(vm, t, args, argc, cid)) {
                vm->gfx_handled = 1;
            }
        }
    }

    /* Audio commands: only when a context is attached (fvm.exe: never).
     * Handled commands return here, so the unknown-command counter and the
     * temp-value rules keep their exact prototype behaviour otherwise. */
    if (vm->snd_bridge != NULL && fvp_sys_snd(vm, t, args, argc, cid)) {
        return;
    }

    switch (cid) {

    /* 诊断开关 FVP_TEST_ALWAYS_DONE=1：把所有 *Test 的返回值强行当成 1（"已结束"，
     * 与 ref/fvm_ref.py 的近似一致），用来判断"真实容器查询"是不是脚本走向不同的
     * 原因（CHANGELOG 六十九续）。 */
    if (getenv("FVP_TEST_ALWAYS_DONE") != NULL && fvp_sys_is_test(cid)) {
        t->temp = fvp_make_int(1);
        return;
    }
    /* 24 IntToText(value, opt?): 把整数格式化成十进制字符串并**返回字符串句柄**。
     * 静态分析 handler 0x437646：`push engine+0x481374; call wsprintfA`（格式串
     * 0x472c4c = "%d"），然后 `call 0x4445e0` 分配字符串句柄、`movb $0x5,0x814`
     * 把返回类型标成字符串。本站用 arena 造同内容的 FvpStr 当句柄。
     * 第 2 个参数（文档里记作 opt 1..10）没有证据说明它影响格式，先忽略。 */
    case 24: {
        char buf[32];
        int len;

        if (argc >= 1 && args[0].type == (uint8_t)FVP_INT) {
            len = snprintf(buf, sizeof buf, "%lld", (long long)args[0].i);
            if (len < 0) {
                len = 0;
            }
            t->temp = fvp_make_str(
                fvp_arena_str(&vm->arena, buf, (uint32_t)len));
        } else {
            t->temp = fvp_make_str(fvp_arena_str(&vm->arena, "", 0));
        }
        return;
    }
    case 123: /* TextPrint(layer, text) */
        fvp_sys_text_print(vm, args, argc);
        return;
    case 111: /* TextClear(layer) */
        return;
    case 31: /* InputGetDown: 合成点击的「按下」边沿。
               *
               * 掩码计算集中在 fvp_vm_synth_click_mask()（src/vm.c），因为
               * 「菜单键位模型」（menu_every/menu_mask）也要在 InputGetUp(35)
               * 的抬起边沿上保持一致 —— 两处各写一遍会错位。
               * 原版语义参照：InputGetDown 返回 engine+0x43C 的当帧位掩码
               * （0x437770 读、0x4310A4 test），位号由 test 的 (1<<b) 选取。 */
        /* 实验性桥接（默认关）：FVP_PULSE_CLICK=1 时把 ControlPulse 变成一次
         * 脚本可见的按下边沿。⚠ 这是**外壳桥接模型**，不是原版语义：
         * exe 的 pulse 由帧更新 0x43f600 段消费、喂给引擎 UI 派发层
         * （0x43f6e7 neg %edi 后依次调 0x42d3b0 / 0x426780 / 0x426c10 / …），
         * 脚本看不见它。默认关，避免在没有对应派发层时改变语义。 */
        /* 2026-12-03（第 442 轮）：`fvp_input_normalize()` 把外壳给的**原始**掩码
         * 按原版 0x441680 归一化（bit4/bit7 → bit2、bit5/bit6 → bit3、禁用清 bit1）。
         * 这样外壳只要喂"真实按了什么"（鼠标左 = bit4），脚本侧就能看到确认位。 */
        if (getenv("FVP_PULSE_CLICK") != NULL) {
            int pulse_click = fvp_vm_take_pulse_click(vm);

            t->temp = fvp_make_int((int64_t)fvp_input_normalize(
                (unsigned)(pulse_click ? (fvp_vm_synth_click_mask(vm, 0) | 1)
                                       : fvp_vm_synth_click_mask(vm, 0)),
                1));
        } else {
            t->temp = fvp_make_int((int64_t)fvp_input_normalize(
                (unsigned)fvp_vm_synth_click_mask(vm, 0), 1));
        }
        return;
    case 35: /* InputGetUp: 合成点击的「抬起」边沿（上一帧按下、本帧没按下）。
              * 掩码同样走 fvp_vm_synth_click_mask()，保持菜单键位模型一致；
              * 再经 fvp_input_normalize() 归一化（原版 0x441680 的别名规则）。 */
        t->temp = fvp_make_int((int64_t)fvp_input_normalize(
            (unsigned)fvp_vm_synth_click_mask(vm, 1), 1));
        return;
    case 36: /* InputGetWheel: 取走外壳累计的滚轮增量（120 = 一格） */
        {
            int wv = fvp_vm_wheel_take(vm);

            if (wv != 0 && getenv("FVP_DBG_WHEEL") != NULL) {
                fprintf(stderr, "wheel-take: step=%llu value=%d\n",
                        (unsigned long long)vm->steps, wv);
            }
            t->temp = fvp_make_int(wv);
        }
        return;
    case 29: /* InputGetCursX */
        t->temp = fvp_make_int(vm->cx);
        return;
    case 30: /* InputGetCursY */
        t->temp = fvp_make_int(vm->cy);
        return;
    case 34: { /* InputGetState：原版 0x437890 读 app+0x444 = 输入对象 +0x324，即
              * **归一化后**的掩码（不是原始 0x308）。所以这里先取外壳给的原始掩码
              * （key_mask 的语义自本轮起就是"原始键位"），再过 0x441680 的别名规则。 */
        unsigned in_raw;

        if (vm->key_follow_click) {
            /* 外壳模型：状态跟随合成点击（按下窗口内 = 当前掩码、窗口外 = 0），
             * 这样"按住→松开"的边沿才有；恒定 key_mask 没有边沿。 */
            in_raw = (unsigned)fvp_vm_synth_click_mask(vm, 0);
        } else if (vm->pause_every > 0 && vm->pause_len > 0 &&
                   (int)(vm->steps % (uint64_t)vm->pause_every) < vm->pause_len) {
            in_raw = 0u; /* 阅读停顿：状态也归零 */
        } else {
            in_raw = (unsigned)vm->key_mask;
        }
        t->temp = fvp_make_int((int64_t)fvp_input_normalize(in_raw, 1));
        return;
    }
    case 32: /* InputGetEvent */
        t->temp = fvp_make_int(0);
        return;
    case 28: /* InputGetCursIn */
        t->temp = fvp_make_int(1);
        return;
    /* 18 FlagGet(flagIdx 0..0x7FF): 返回全局 flag 位图的一位（bool）。
     * 位图位置/长度见 docs/save-format.md §3.5；save.bin 里那 256 字节就是它。 */
    case 18:
        /* 返回值是**布尔**：原版 handler 0x43A280 在“置位”时写类型 1（0x43A2C0）、
         * 清零时写类型 0（0x43A2CC），不是 int。第 482 轮修。 */
        t->temp = fvp_vm_make_bool(
            vm, fvp_flag_get(vm->flags, argc > 0 ? (int)args[0].i : -1));
        return;
    /* 19 FlagSet(flagIdx, on): arg2 为假（int 0）则清位，否则置位。 */
    case 19:
        if (argc >= 2) {
            int on = !(args[1].type == (uint8_t)FVP_INT && args[1].i == 0);

            fvp_flag_set(vm->flags, (int)args[0].i, on);
        }
        return;
    /* 112 TextColor(twIdx, R, G, B) / 126 TextSize(twIdx, w, h) /
     * 129 TextSpeed(twIdx, ms)：只记录到 VM 的 32 个窗口属性里，按引擎的
     * 范围钳制（docs/vm-commands.md §5）。渲染层暂时不消费，所以已验收的帧不变。 */
    /* 93 SaveCreate(id, arg) / 94 SaveThumbSize(w, h)：存档暂存区。
     * id 0/1/2 = 章节名 / 未用 / 当前对话行（docs/save-format.md §2.2），
     * id 3 选槽号；缩略图尺寸钳制到 20..200 x 15..150（同文档 §2.3）。 */
    case 93:
        if (argc >= 2) {
            int id = (int)args[0].i;

            if (id >= 0 && id < 3) {
                vm->save_str[id] = (args[1].type == (uint8_t)FVP_STR)
                                       ? args[1].str
                                       : NULL;
            } else if (id == 3) {
                vm->save_slot = (int)args[1].i;
            }
            /* 第 344 轮：**必须写返回值**。脚本 0x23993 的用法是
             *   `SaveCreate(3, 901); pushtemp; copystack 0; ThreadNext;
             *    pushtemp; copystack 0; if (local0 == true) g236 = 1;`
             * —— 即"发起建槽 → 让出一帧 → 取结果"，结果 == true 才置
             * `g236`（= 存档槽已就绪）。`g236` 又是标题菜单确认分支的门
             * （`0x5946B pushglobal 236; pushint8 1; neq`）—— 以前这里不写
             * 返回值，`g236` 永远为 null，于是**点了 New Game 也进不去**
             * （2026-12-02 实测：图元 1501 命中 932 次，确认链只跑一次后
             * 又退回标题循环）。
             *
             * 诚实标注：外壳没有落盘失败通道（写盘在 save.c 里另走一条路），
             * 原版 `0x43C060` 在失败时返回什么**还没逆到** ⇒ 这里恒答"成功"，
             * 记为外壳模型；下一步读 `0x43C060` 的返回值写入点。 */
            t->temp = fvp_make_int(1);
        }
        return;
    case 94:
        if (argc >= 2) {
            int w = (int)args[0].i;
            int h = (int)args[1].i;

            if (w < 20) w = 20;
            if (w > 200) w = 200;
            if (h < 15) h = 15;
            if (h > 150) h = 150;
            vm->save_thumb_w = w;
            vm->save_thumb_h = h;
        }
        return;
    /* 95 SaveData(id, idx, value?)：脚本"把游戏状态摊平成可存数据"的入口。
     * .hcb 内嵌命令表声明 argc=3，但本作编译进的 argc 表只有 2 —— 所以 VM 层
     * 能拿到的是前两个操作数。这里只记录、判断不了语义（docs/save-format.md §4
     * 的 kind 0..13 仍未解），但把它记下来就能回答"脚本到底想存什么"。 */
    case 95:
        if (argc >= 1) {
            vm->save_data_seen += 1u;
            if (vm->save_data_n < FVP_SAVE_DATA_MAX) {
                FvpSaveData *d = &vm->save_data[vm->save_data_n];

                d->kind = (int)args[0].i;
                d->idx = (argc >= 2) ? (int)args[1].i : 0;
                d->value = (argc >= 3) ? (int64_t)args[2].i
                                       : (int64_t)d->idx;
                vm->save_data_n += 1;
            }
        }
        return;
    case 112:
        if (argc >= 4) {
            fvp_textattr_set_color(vm->textattr, FVP_TEXT_WINDOWS,
                                   (int)args[0].i, (int)args[1].i,
                                   (int)args[2].i, (int)args[3].i);
        }
        return;
    case 126:
        if (argc >= 3) {
            fvp_textattr_set_size(vm->textattr, FVP_TEXT_WINDOWS,
                                  (int)args[0].i, (int)args[1].i,
                                  (int)args[2].i);
        }
        return;
    case 129:
        if (argc >= 2) {
            fvp_textattr_set_speed(vm->textattr, FVP_TEXT_WINDOWS,
                                   (int)args[0].i, (int)args[1].i);
        }
        return;
    /* 125 TextShadowDist(twIdx, dist)：**阴影距离**，静态分析 handler **0x43CBB0**
     * （2026-11-24 修正：以前把 0x43CE10 当成这个命令，那其实是 TextSpace）：
     *   arg0 必须是 int 0..0x1F；arg1 不是 int 时按 0 处理，是 int 时 <0 当 0、
     *   >12 当 12，然后转 0x4248B0(tw, dist) → `mov %al,0x597(%ecx)`（只存一字节）。
     * 只记录、不渲染：原版阴影的**形状/颜色/透明度**都还没有证据（只知道距离），
     * 参考实现 work/render.py 也只存不画。见 docs/render-model.md §7.1。 */
    /* 118 TextFormat(twIdx, a, b, c, d, e, f)：静态分析 handler **0x43CC10**，
     * 六个排版参数各自独立判定范围（逐字段 jl/jg，超范围的字段单独跳过）：
     *   a/b → tw+0x5A8 / tw+0x5AA（-32..32，**与 TextSpace 是同一对字段**）
     *   c   → tw+0x5AE（0..64）
     *   d   → tw+0x5AC（0..64；且会把 tw+0x5E8 抬到不小于 d）
     *   e   → tw+0x5B4（-16..16）、f → tw+0x5B0（-16..16）
     * 只记录、不参与排版（原版怎么用这些值没有证据）。实测 tw0 = (32,32,64,64,16,16)、
     * tw8 = (32,1,1,1,1,1)、tw9 = 同 tw0 之外的一档。 */
    case 118:
        if (argc >= 1 && args[0].type == (uint8_t)FVP_INT) {
            int id = (int)args[0].i;
            int v[6];
            int k;
            unsigned mask = 0;

            for (k = 0; k < 6; ++k) {
                int ai = k + 1;
                int provided = (ai < (int)argc &&
                                args[ai].type == (uint8_t)FVP_INT);

                v[k] = provided ? (int)args[ai].i : 0;
                if (provided) {
                    mask |= 1u << k;
                }
            }
            if (fvp_textattr_set_format_ex(vm->textattr, FVP_TEXT_WINDOWS, id,
                                           v[0], v[1], v[2], v[3], v[4], v[5],
                                           mask) &&
                vm->gfx_bridge != NULL && gfx_text_set_format != NULL &&
                id >= 0 && id < FVP_TEXT_WINDOWS) {
                const FvpTextAttr *ta = &vm->textattr[id];

                gfx_text_set_format(vm->gfx_bridge->gfx, id, ta->space_x,
                                    ta->space_y, ta->fmt_pad_a, ta->fmt_pad_b,
                                    ta->fmt_off_a, ta->fmt_off_b);
            }
        }
        return;
    /* 119 TextFunction(twIdx, a, b, c)：静态分析 handler **0x43CCF0**，三个开关
     * 各自独立判定：a → tw+0x5A5（0..1）、b → tw+0x5A4（0..2）、c → tw+0x5A6（0..2）。
     * 只记录（三个开关的语义未知）。实测 tw0 = (1,2,2)。 */
    case 119:
        if (argc >= 1 && args[0].type == (uint8_t)FVP_INT) {
            int id = (int)args[0].i;
            int p1 = (argc >= 2 && args[1].type == (uint8_t)FVP_INT);
            int p2 = (argc >= 3 && args[2].type == (uint8_t)FVP_INT);
            int p3 = (argc >= 4 && args[3].type == (uint8_t)FVP_INT);
            int a1 = p1 ? (int)args[1].i : 0;
            int a2 = p2 ? (int)args[2].i : 0;
            int a3 = p3 ? (int)args[3].i : 0;
            unsigned mask = (unsigned)(p1 ? 1 : 0) | (unsigned)(p2 ? 2 : 0) |
                            (unsigned)(p3 ? 4 : 0);

            if (fvp_textattr_set_function_ex(vm->textattr, FVP_TEXT_WINDOWS, id,
                                             a1, a2, a3, mask) &&
                vm->gfx_bridge != NULL && gfx_text_set_function != NULL &&
                id >= 0 && id < FVP_TEXT_WINDOWS) {
                gfx_text_set_function(vm->gfx_bridge->gfx, id,
                                      vm->textattr[id].func_a,
                                      vm->textattr[id].func_b,
                                      vm->textattr[id].func_c);
            }
        }
        return;
    /* 113 TextFont(twIdx, fontId, fontId2)：**字体选择**，静态分析 handler **0x43DA70**：
     *   arg0 必须是 int 0..0x1F（twIdx）；
     *   arg1 = int 且 **-5 <= v <= (引擎字体数-1)** → 0x4247F0 写 `tw+0x590`（u16）；
     *   arg2 = int 且同一区间 → 0x424860 写 `tw+0x593`（u8）；
     *   两个分量各自独立判定，超范围的那个跳过。
     * 只记录、不渲染：引擎的字体号 -1/-2 对应哪套字模没有证据（我们只有 4 个图集），
     * 所以渲染层仍按字号挑字体。实测两部作品只用到 -1（正文）/ -2（章节标题）/ 1。 */
    case 113:
        if (argc >= 1 && args[0].type == (uint8_t)FVP_INT) {
            int id = (int)args[0].i;
            int has1 = (argc >= 2 && args[1].type == (uint8_t)FVP_INT);
            int has2 = (argc >= 3 && args[2].type == (uint8_t)FVP_INT);
            int fid = has1 ? (int)args[1].i : 0;
            int fid2 = has2 ? (int)args[2].i : 0;
            int fmax = fvp_vm_font_count(vm) - 1;

            if (fmax < 0) {
                fmax = 0;
            }
            if (fvp_textattr_set_font_ex(vm->textattr, FVP_TEXT_WINDOWS, id,
                                         fid, fid2, fmax, has1, has2) &&
                vm->gfx_bridge != NULL && gfx_text_set_font != NULL &&
                id >= 0 && id < FVP_TEXT_WINDOWS) {
                gfx_text_set_font(vm->gfx_bridge->gfx, id,
                                  vm->textattr[id].font_id,
                                  vm->textattr[id].font_id2);
            }
        }
        return;
    case 125:
        if (argc >= 1 && args[0].type == (uint8_t)FVP_INT) {
            int id = (int)args[0].i;
            int dist = (argc >= 2 && args[1].type == (uint8_t)FVP_INT)
                           ? (int)args[1].i
                           : 0;

            if (fvp_textattr_set_shadow(vm->textattr, FVP_TEXT_WINDOWS, id,
                                        dist) &&
                vm->gfx_bridge != NULL && gfx_text_set_shadow != NULL &&
                id >= 0 && id < FVP_TEXT_WINDOWS) {
                gfx_text_set_shadow(vm->gfx_bridge->gfx, id,
                                    vm->textattr[id].shadow_dist);
            }
        }
        return;
    /* 128 TextSpace(twIdx, x, y)：**字间距 / 行间距**，静态分析 handler **0x43CE10**：
     *   arg1 / arg2 各自独立判定，落在 -32..32 才写 tw+0x5A8 / tw+0x5AA（i16），
     *   超范围的那一个分量跳过、另一个仍然生效。
     * 只记录、不渲染（参考实现同样只存不画）。 */
    case 128:
        if (argc >= 1 && args[0].type == (uint8_t)FVP_INT) {
            int id = (int)args[0].i;
            int sx = (argc >= 2 && args[1].type == (uint8_t)FVP_INT)
                         ? (int)args[1].i
                         : 0;
            int sy = (argc >= 3 && args[2].type == (uint8_t)FVP_INT)
                         ? (int)args[2].i
                         : 0;

            if (fvp_textattr_set_space(vm->textattr, FVP_TEXT_WINDOWS, id, sx,
                                       sy) &&
                vm->gfx_bridge != NULL && gfx_text_set_space != NULL &&
                id >= 0 && id < FVP_TEXT_WINDOWS) {
                gfx_text_set_space(vm->gfx_bridge->gfx, id,
                                   vm->textattr[id].space_x,
                                   vm->textattr[id].space_y);
            }
        }
        return;
    /* 127 TextSkip(twIdx, mode 0..3)：静态分析 0x43CDD0，写 tw+0x5d7。
     * 原版两个分量都要求 `cmpb $0x2`（是 int）才处理；以前这里直接取 .i，
     * 传 bool/null 时读到的是垃圾值。消费点（输入掩码 → win+0x5D8）本引擎
     * 还没实现，如实记录在 ref/exe-text-handlers.json 的 textskip.semantics。 */
    case 127:
        if (argc >= 2 && args[0].type == (uint8_t)FVP_INT &&
            args[1].type == (uint8_t)FVP_INT) {
            fvp_textattr_set_skip(vm->textattr, FVP_TEXT_WINDOWS,
                                  (int)args[0].i, (int)args[1].i);
            /* 消费端语义（A 类 0x431084..0x4310AC）：把模式位也交给 gfx，
             * 由 gfx_text_skip_active() 与每帧输入位掩码做交运算。 */
            if (vm->gfx_bridge != NULL && gfx_text_set_skip_mode != NULL) {
                gfx_text_set_skip_mode(vm->gfx_bridge->gfx, (int)args[0].i,
                                       (int)args[1].i);
            }
        }
        return;
    case 15:  /* DissolveWait(arg)：原版 handler 0x437520（ref/exe-dissolve.json 的
               * wait_modes），**两套用法**：
               *   cmpl $0,0x101010(engine) ; je ret      ← 溶解状态 0 → 什么都不写
               *   cmpb $0,(arg) ; jne 0x43754F            ← 实参 type 0（pushfalse / null）
               *   movb $1,thread+0x814                    ←   查询：只写返回**类型** 1（true）
               *   orl $0x10,+0x808 ; movb $1,+0x810       ← 实参非 null：置挂起位，等待
               *
               * 脚本 `0x59264..0x5928C` 用的是**查询**式（实参 pushfalse），配
               * `eq(返回类型, pushtrue)`：状态非 0 → 类型 1 → (1,1) 恒真 → 继续轮询；
               * 状态 0 → 类型 0 → (0,1) 落默认 → 跳出。
               *
               * 本引擎的 Dissolve(14) 还是空桩（没有屏幕淡出，见 docs/status.md），
               * 状态恒 0，所以查询立刻返回 false —— 脚本按原版的有序路径往下走，
               * 只是少了开场那层淡出画面。 */
        if (dissolve_state != 0) {
            if (argc >= 1 && args[0].type == (uint8_t)FVP_NULL) {
                t->temp = fvp_value_bool();          /* 查询：还在溶解 */
            } else if (argc >= 1) {
                t->blocked = 1;                      /* 等待：挂起，等淡出结束 */
            }
            return;
        }
        /* 状态 0：原版 handler 第一条指令就 `je ret` —— **什么都不写**，也就
         * 是返回槽保持"假"。游戏路径（legacy_frames = 0）按字节走这条。
         * 回归口径（`bin/fvm.exe`，复现 ref/fvm_ref.py）必须写 int 1，否则
         * prologue `0x59264..0x5928C` 的查询式轮询与冻结基线的走向都会变
         * （实测 195 行掉成 0 行，见 CHANGELOG 一百三十五续的更正）。 */
        if (vm->legacy_frames) {
            t->temp = fvp_make_int(1);
        }
        return;
    case 44:  /* MotionAlphaTest(id)：原版 0x43A9C0，容器 engine+0x651E04
               * （与 MotionAlpha(42) 同一个），id 1..0xFFF，1 = 还在跑。 */
        if (argc >= 1 && args[0].type == (uint8_t)FVP_INT &&
            gfx_motion_test != NULL && vm->gfx_bridge != NULL) {
            int aid = (int)args[0].i;

            if (aid >= 1 && aid <= 0xFFF) {
                /* 原版 0x43A9C0：`call 0x422990 ; test eax,eax ; setne al ;
                 * mov BYTE PTR [esi+0x814],al` —— 写的是**类型字节**，
                 * 也就是 bool 变体（type 1 = 还在跑 / type 0 = 没在跑），
                 * 不是 int。写成 int 会让 `eq(测试结果, pushtrue)` 落到
                 * 7×7 表的 (2,1) 格 = 恒真，等待环永远出不来（① 的卡点）。 */
                int run = gfx_motion_test(vm->gfx_bridge->gfx, aid,
                                          (int)FVP_TWEEN_ALPHA);

                t->temp = vm->legacy_frames
                              ? fvp_make_int(run ? 1 : 0)
                              : (run ? fvp_value_bool() : fvp_make_null());
                return;
            }
        }
        /* 同 59/145：实参非法时原版什么都不写；返回"没在跑"，不记 unimpl。 */
        t->temp = vm->legacy_frames ? fvp_make_int(1) : fvp_make_null();
        return;
    case 47:  /* MotionAnimTest */
    case 50:  /* MotionMoveTest(id)：原版 0x43ACE0 —— id 1..0xFFF，
               * 把"该图元动作是否还在跑"写进返回值（1 = 还在跑）。 */
        if (argc >= 1 && args[0].type == (uint8_t)FVP_INT &&
            gfx_motion_test != NULL && vm->gfx_bridge != NULL) {
            int tid = (int)args[0].i;

            if (tid >= 1 && tid <= 0xFFF) {
                int run = gfx_motion_test(vm->gfx_bridge->gfx, tid,
                                          (int)FVP_TWEEN_MOVE_XY);

                t->temp = vm->legacy_frames
                              ? fvp_make_int(run ? 1 : 0)
                              : (run ? fvp_value_bool() : fvp_make_null());
                return;
            }
        }
        /* 同 44/59/145：非法实参不记 unimpl。 */
        t->temp = vm->legacy_frames ? fvp_make_int(1) : fvp_make_null();
        return;
    case 53:  /* MotionMoveRTest */
    case 56:  /* MotionMoveS2Test(id)：原版 0x43B0D0，容器 engine+0x67CE64
               * （与 MotionMoveS2(54) 同族），id 1..0xFFF，1 = 还在跑。 */
        if (argc >= 1 && args[0].type == (uint8_t)FVP_INT &&
            gfx_motion_test != NULL && vm->gfx_bridge != NULL) {
            int sid = (int)args[0].i;

            if (sid >= 1 && sid <= 0xFFF) {
                int run = gfx_motion_test(vm->gfx_bridge->gfx, sid,
                                          (int)FVP_TWEEN_SCALE);

                t->temp = vm->legacy_frames
                              ? fvp_make_int(run ? 1 : 0)
                              : (run ? fvp_value_bool() : fvp_make_null());
                return;
            }
        }
        /* 实参不是 int、或 id 越界时原版**什么都不写**（handler 直接 ret）。
         * 这里按同一语义返回"没在跑"，并且**不计入 unimpl 直方图** ——
         * 命令本身是实现了的，只是这次调用非法（外壳的 `unimpl cmds none`
         * 断言依赖这一点：第 330 轮文本推进之后出现过 20 次这种调用）。 */
        t->temp = vm->legacy_frames ? fvp_make_int(1) : fvp_make_null();
        return;
    case 59:  /* MotionMoveZTest(id)：原版 0x43AE00 —— 实参必须是 int 1..0xFFF，
               * 查动作容器 engine+0x680A6C，把 `还在跑` 写成**类型字节** 1（跑）
               * 或 0（没跑）：`test %eax,%eax ; setne %al ; mov %al,0x814`。
               * 没有动作表时原版什么都不写 → 类型 0 = false。 */
    case 145: /* V3DMotionTest */
        /* 2026-11-29 第 335 轮：`MotionMoveZTest`/`V3DMotionTest` 的"历史行为"
         * 是**恒返回 1 = 还在跑**。它只该留给 legacy 回归口径 —— exe 口径下
         * 这是致命的：脚本的 `0x4ECC5..0x4ED56` 是四段
         * `for (i=100; i<=131; i++) if (MotionZTest(i)) { yield; 重测同一格 }`，
         * 恒 1 就等于永远不退出。实测（--exe-frames --exe-cmp）故事线程停在这
         * 个环里，58 万步里 0x4ECD4..0x4ECE6 反复出现，只剩 1 行文本。
         * 改成：历史行为只在 `legacy_frames`（复现 ref/fvm_ref.py 的口径）下生效，
         * exe 口径走真实查询（没有动作容器 = 没在跑 = null）。 */
        if (!vm->faithful_ops && vm->legacy_frames) {
            t->temp = fvp_make_int(1);   /* 历史行为，见 ref/exe-vm-ops.json */
            return;
        }
        if (argc >= 1 && args[0].type == (uint8_t)FVP_INT &&
            gfx_motion_test != NULL && vm->gfx_bridge != NULL) {
            int zid = (int)args[0].i;

            if (zid >= 1 && zid <= 0xFFF) {
                t->temp = gfx_motion_test(vm->gfx_bridge->gfx, zid,
                                          (int)FVP_TWEEN_MOVE_XY)
                              ? fvp_value_bool()
                              : fvp_make_null();
                return;
            }
        }
        t->temp = fvp_make_null();   /* 没有动作容器 = 没在跑 */
        return;
    case 62:  /* MovieState(slot 0..1)：原版 0x43B280 读 WMV 上下文
               * （engine+0x481368 → +0x8C → +0x2D4，字节 +0x24/+0x25）：
               * 该字节非 0 才写返回 1。本引擎不放 WMV，字节恒 0 → 什么都不写
               * （类型 0 = false = "没在播"）。历史行为恒写 1，任何
               * `while (MovieState() == true) yield;` 都会空转，所以挂在
               * --faithful-ops 后面。 */
        t->temp = (vm->faithful_ops) ? fvp_make_null() : fvp_make_int(1);
        return;
    /* 41 MenuMessSkip / 108 SysAtSkipName / 141 TitleMenu：静态分析 0x437950 就是
     * 一条 `ret $0x4` —— 原版这三个 handler 是**纯空操作**（不读参数、不写状态、
     * 不设返回值）。所以这里的空桩不是"还没做"，而是与引擎一致。 */
    case 41:
    case 108:
    case 141:
        return;
    case 144: /* V3DMotionStop */
    case 143: /* V3DMotionPause */
    case 146: /* V3DSet */
    case 61:  /* Movie: skip the WMV in the prototype */
    case 64:  /* MovieStop */
    case 14:  /* Dissolve */
        return;
    case 131: /* TextTest */
        t->temp = fvp_make_int(0);
        return;
    case 133: /* ThreadNext: yield to the scheduler */
        vm->thread_next_calls += 1u;
        t->blocked = 1;
        return;
    /* 136 ThreadStart(threadNo 0..31, entryOffset)：在槽 threadNo 里从
     * entryOffset 起一个协程；threadNo==0 先把 32 个槽全部重置。关着
     * （默认）时保持空桩。 */
    case 136:
        if (argc >= 2 &&
            fvp_vm_thread_start(vm, (int)args[0].i, (uint32_t)args[1].i)) {
            return;
        }
        break;
    /* 132 ThreadExit(which)：which==0 收掉所有子线程（自己除外），否则收掉
     * which 号槽。关着（默认）时保持空桩。 */
    case 132:
        if (fvp_vm_thread_exit(vm, t, argc >= 1 ? (int)args[0].i : 0)) {
            return;
        }
        break;
    /* 130 TextSuspendChr(layer)：等这个文本窗口把字逐字显示完。
     * 只在渲染层开了逐字显示（外壳 --typewriter）且窗口还没打完时才挂起；
     * 默认关闭时 gfx_text_busy() 在链接了 gfx 的程序里也返回 0，所以旧的
     * 「立即继续」行为不变（fvm.exe 没链接 gfx.c，弱符号为空）。 */
    case 130:
        if (argc >= 1 && vm->gfx_bridge != NULL && gfx_text_busy != NULL &&
            gfx_text_busy(vm->gfx_bridge->gfx, (int)args[0].i)) {
            t->blocked = 1;
        }
        return;
    /* 139 TimerSet(timerId 0..15, ms 1..100000)：启动 16 个定时器之一。
     * 138 TimerGet(timerId, opt 1..10000)：返回已过毫秒；给了 opt 则按
     * elapsed*opt/duration 换算（docs/vm-commands.md §5）。
     * 140 TimerSuspend(arg)：arg==1 暂停、0 恢复（engine+0x6a66bc）。
     * 已过时间一律由虚拟时钟推导（--timeline 关闭时恒 0）。 */
    case 139:
        if (argc >= 2) {
            (void)fvp_vm_timer_set(vm, (int)args[0].i, (int)args[1].i);
        }
        return;
    case 138:
        if (argc >= 1) {
            int id = (int)args[0].i;
            int opt = (argc >= 2) ? (int)args[1].i : 0;
            int tv = fvp_vm_timer_get(vm, id, opt);

            /* 诊断 FVP_DBG_TIMER=1：把**非零**的 TimerGet 打出来。
             * 用途：证明外壳时间模型（--frame-every）真的驱动了脚本可见的
             * "已过毫秒"——原版这条命令读的是 timeGetTime 推导的进度
             * （docs/vm-commands.md §5），零值就是"时钟没走"。 */
            if (tv != 0 && getenv("FVP_DBG_TIMER") != NULL) {
                fprintf(stderr, "timer-get: step=%llu id=%d opt=%d value=%d\n",
                        (unsigned long long)vm->steps, id, opt, tv);
            }
            t->temp = fvp_make_int(tv);
            return;
        }
        t->temp = fvp_make_int(0);
        return;
    case 140:
        if (argc >= 1) {
            fvp_vm_timer_suspend(vm, (int)args[0].i == 1);
        }
        return;
    /* 135 ThreadSleep(ms) / 137 ThreadWait(ms)：
     * 时间模型开启时按虚拟时钟定时唤醒，否则保持旧的 yield 语义。
     * `sleep_ms` 记原版 ctx+0x80C 的时长：ThreadSleep 的会被 ThreadRaise(134)
     * 按值匹配叫醒，ThreadWait 的不认（原版唤醒函数只看 sleep 位）。 */
    case 135:
    case 137:
    {
        int64_t ms = (argc >= 1) ? args[0].i : 0;

        if (ms < 0) {
            ms = 0;
        }
        if (ms > 300000) {
            ms = 300000;
        }
        t->sleep_ms = (cid == 135) ? (int)ms : -1;
        if (vm->timeline_on && argc >= 1) {
            t->timed = 1;
            t->wake_ms = vm->virtual_ms + (uint64_t)ms;
        }
        t->blocked = 1;
        return;
    }
    case 38: /* LipAnim(id 1..0xFFF, mode 0..3, …)：6 必填 + 2 可选 */
        if (argc >= 6) {
            (void)fvp_vm_lip_anim(vm, args, (int)argc);
            return;
        }
        break;
    case 39: /* LipSync(id 1..0xFFF, on)：原版只看第二参数是不是 null */
        if (argc >= 1) {
            (void)fvp_vm_lip_sync(vm, &args[0], argc >= 2 ? &args[1] : NULL);
            return;
        }
        break;
    case 134: /* ThreadRaise(ms)：叫醒睡眠时长 == ms 的线程（原版 0x43 7B80） */
        if (argc >= 1) {
            (void)fvp_vm_thread_raise(vm, &args[0]);
            return;
        }
        break;
    case 13: /* Debmess */
        fvp_sys_debmess(vm, args, argc);
        return;
    /* 76 PrimHit(primId 1..0xFFF, flag)：**返回 bool** —— 光标是否命中该图元。
     * 静态分析 0x43B9C0：arg0 必须是整型且在 1..0xFFF；flag = arg1 非空；
     * 命中后返回值类型置 1（bool）。三层算法（父链累加 / 矩形判定 / 掩码）
     * 见 docs/render-model.md §8，实现在 gfx.c 的 gfx_prim_hit()。
     * 没有 gfx 上下文时（fvm.exe）保持旧行为：落到下面的"未实现"分支，返回值 0
     * —— 冻结基线因此一个字节都不动。 */
    /* 43 MotionAlphaStop(primId) / 46 MotionAnimStop(primId) /
     * 55 MotionMoveS2Stop(primId) / 58 MotionMoveZStop(primId)：撤掉该图元的
     * 对应一类补间。语义见 docs/vm-commands.md §5：
     *   43 → alpha 补间、55 → 缩放补间；46（帧动画）与 58（Z）本引擎没有对应补间，
     *   所以是空操作 —— 原版这两条也只是"撤掉那种补间"，空表上撤即为空操作。
     * 没有 gfx 上下文时（fvm.exe）落到下面的"未实现"分支，行为与以前一致。 */
    case 43:
    case 46:
    case 55:
    case 58:
        if (vm->gfx_bridge != NULL && gfx_motion_cancel != NULL && argc >= 1 &&
            args[0].type == (uint8_t)FVP_INT) {
            int kind = -1;

            if (cid == 43) {
                kind = 1; /* FVP_TWEEN_ALPHA */
            } else if (cid == 55) {
                kind = 2; /* FVP_TWEEN_SCALE */
            }
            (void)gfx_motion_cancel(vm->gfx_bridge->gfx, (int)args[0].i, kind);
            return;
        }
        break;
    /* 8 ControlMask(argc 1) / 9 ControlPulse(argc 0) / 10 CursorChange(argc 1) /
     * 11 CursorMove(argc 3)：写 engine 的 +0x458 / +0xfd8 / +0x88 和鼠标坐标。
     * handler 依次 0x437440 / 0x437460 / 0x437470 / 0x4374a0；只记录状态，
     * 不猜下游（见 src/vm.h 的 fvp_vm_control_mask 注释）。 */
    /* 23 GraphRGB(graphId 0..0xFFF, r, g, b)：handler 0x43a3d0，分量 0..200、
     * 缺省 100；只记录（见 src/vm.h 的 graph_rgb 注释）。
     * 109 SysProjFolder(str)：handler 0x43c7f0，只接受字符串参数。 */
    /* 110 TextBuff(twIdx 0..31, a, b)：handler 0x43c830 → call 0x430ea0(tw,a,b)，
     * a/b 缺省 8、上限 0x400，写 tw+0x5dc/0x5de。只记录。 */
    /* 147 WindowMode(mode -1..6) / 17 ExitMode(mode 0..4)：handler
     * 0x43d0d0 / 0x43a1a0，真正改的是窗口层字段，本站只记录（见 vm.h）。 */
    /* 21 GaijiLoad(str1, size 12..0x40, str2)：handler 0x43f4f0，
     * call 0x43e9c0(engine+0x6a49cc, str1, size, str2)。只记录。
     * 142 V3DMotion(..., timeMs 1..300000, mode 1..5, flag)：handler 0x43cfe0。
     * 本站没有 3D 场景，只记录。 */
    /* 92 Rand()：handler 0x437a20 → 返回 CRT rand()（0..0x7FFF）。
     * 124 TextRepaint()：handler 0x437a50 → 让文本重画；本站每帧全画，空操作。 */
    /* 40 Load(slot 0..999) / 96 SaveWrite(slot 0..999)：handler 0x43a870 /
     * 0x43c1e0 —— 只把"请求 + 槽号"记进引擎字段（+0xfcb / +0xfca / +0xfcc），
     * 真正的文件读写由外壳/界面那一侧做。 */
    /* 114 TextFontCount() / 115 TextFontGet() / 116 TextFontName(idx) /
     * 117 TextFontSet(idx)：原版操作 engine+0x94 的字体表（见 src/vm.h）。 */
    /* 60 MotionPause(primId 0..0xFFF, on 0..1)：handler 0x43AB60 → prim+9。
     * 121 TextPause(twIdx 0..31, on 0..1)：handler 0x43C9C0 → tw+0x5DA，
     *     同时转给 gfx（打字机推进时跳过暂停的窗口）。 */
    /* 27 InputFlash() / 33 InputGetRepeat() / 37 InputSetClick(v 0/1)。 */
    /* 12 CursorShow(v) / 16 ExitDialog() / 63 MovieStop()。 */
    /* 98 SnowStart(layer, …) / 99 SnowStop(layer, …) / 84 PrimSetSnow(primId, on, …)。 */
    /* 66 PartsMotion / 67 PartsMotionPause / 68 PartsMotionStop / 70 PartsRGB /
     * 74 PrimGroupMove：都是部件/组级别的记录（本站没有对应渲染语义）。 */
    case 66:
        if (argc >= 2) {
            (void)fvp_vm_parts_motion(vm, &args[0], &args[1],
                                      argc >= 3 ? &args[2] : NULL);
            return;
        }
        break;
    case 67:
        if (argc >= 2) {
            (void)fvp_vm_parts_motion_pause(vm, &args[0], &args[1]);
            return;
        }
        break;
    case 68:
        if (argc >= 1) {
            (void)fvp_vm_parts_motion_stop(vm, &args[0]);
            return;
        }
        break;
    case 69: /* PartsMotionTest(partsId)：原版 0x43B4B0，槽号 1..0x3F；
              * 结果写进线程 +0x814，也就是 VM 的返回值槽。 */
        if (argc >= 1) {
            t->temp = fvp_make_int(fvp_vm_parts_motion_test(vm, &args[0]));
            return;
        }
        break;
    case 70:
        if (argc >= 4) {
            (void)fvp_vm_parts_rgb(vm, &args[0], &args[1], &args[2], &args[3]);
            return;
        }
        break;
    case 74:
        if (argc >= 2) {
            /* 先记录（fvm.exe 没有 gfx 上下文时保持旧行为）…… */
            int rec = fvp_vm_prim_group_move(vm, &args[0], &args[1]);

            /* ……再落到渲染树：0x438E20(a,b) = 把 b 插到同组里 a 的紧后面。
             * 只有 gfx 上下文在时才动树；返回值不影响脚本可见状态。 */
            if (rec && vm->gfx_bridge != NULL && gfx_prim_group_move != NULL &&
                args[0].type == (uint8_t)FVP_INT &&
                args[1].type == (uint8_t)FVP_INT) {
                (void)gfx_prim_group_move(vm->gfx_bridge->gfx,
                                          (int)args[0].i, (int)args[1].i);
            }
            return;
        }
        break;
    case 97: /* Snow: 18-arg command, arg1..arg14 required (0x43C230) */
        if (argc >= 14) {
            (void)fvp_vm_snow_ex(vm, args, (int)argc);
            return;
        }
        break;
    case 98:
        if (argc >= 1) {
            (void)fvp_vm_snow(vm, &args[0], 1);
            return;
        }
        break;
    case 99:
        if (argc >= 1) {
            (void)fvp_vm_snow(vm, &args[0], 0);
            return;
        }
        break;
    case 84: /* PrimSetSnow(id, on, x?, y?)
              * 原版 0x43BC40：造 **type-7（snow）** 图元（0x439BF0(id,7)，
              * 等价于整体复位），arg1 只接受 int 且 **0..1**（越界保持 0）写 +0x2E，
              * arg2/arg3 → x/y。渲染端目前不画 snow（与原版一致），只对齐状态。 */
        if (argc >= 1 && args[0].type == (uint8_t)FVP_INT) {
            int sid = (int)args[0].i;

            if (sid >= 1 && sid <= 0xFFF) {
                Gfx *gg = (vm->gfx_bridge != NULL) ? vm->gfx_bridge->gfx : NULL;

                if (gg != NULL) {
                    (void)gfx_prim_reset(gg, sid);
                    (void)gfx_set_prim(gg, sid, GFX_F_TYPE, 7);
                }
                if (argc >= 2 && args[1].type == (uint8_t)FVP_INT) {
                    int on = (int)args[1].i;

                    if (on >= 0 && on <= 1) {
                        (void)fvp_vm_prim_snow(vm, &args[0], &args[1]);
                    }
                }
                if (gg != NULL && argc >= 3 &&
                    args[2].type == (uint8_t)FVP_INT) {
                    (void)gfx_set_prim(gg, sid, GFX_F_X,
                                       (int)(int16_t)args[2].i);
                }
                if (gg != NULL && argc >= 4 &&
                    args[3].type == (uint8_t)FVP_INT) {
                    (void)gfx_set_prim(gg, sid, GFX_F_Y,
                                       (int)(int16_t)args[3].i);
                }
            }
            return;
        }
        break;
    case 12:
        if (argc >= 1) {
            (void)fvp_vm_cursor_show(vm, &args[0]);
            return;
        }
        break;
    case 16:
        fvp_vm_exit_dialog(vm);
        return;
    case 63:
        fvp_vm_movie_stop(vm);
        return;
    case 27:
        fvp_vm_input_flash(vm);
        return;
    case 33:
        t->temp = fvp_make_int(fvp_vm_input_repeat(vm));
        return;
    case 37:
        if (argc >= 1) {
            (void)fvp_vm_input_set_click(vm, &args[0]);
            return;
        }
        break;
    case 60:
        if (argc >= 2) {
            (void)fvp_vm_motion_pause(vm, &args[0], &args[1]);
            return;
        }
        break;
    case 121:
        if (argc >= 2) {
            if (fvp_vm_text_pause(vm, &args[0], &args[1]) &&
                vm->gfx_bridge != NULL && gfx_text_set_pause != NULL) {
                (void)gfx_text_set_pause(vm->gfx_bridge->gfx,
                                         (int)args[0].i, (int)args[1].i);
            }
            return;
        }
        break;
    case 114:
        t->temp = fvp_make_int(fvp_vm_font_count(vm));
        if (getenv("FVP_DBG_FONT") != NULL) {
            fprintf(stderr, "font count -> %lld (step %llu)\n",
                    (long long)fvp_vm_font_count(vm),
                    (unsigned long long)vm->steps);
        }
        return;
    case 115:
        t->temp = fvp_make_int(fvp_vm_font_get(vm));
        return;
    case 116: {
        const char *name =
            fvp_vm_font_name(vm, argc >= 1 ? &args[0] : NULL);

        t->temp = fvp_make_str(fvp_arena_str(&vm->arena, name != NULL ? name : "",
                                             name != NULL ? strlen(name) : 0u));
        if (getenv("FVP_DBG_FONT") != NULL) {
            fprintf(stderr, "font name(%lld) -> '%s' (step %llu)\n",
                    (long long)(argc >= 1 ? args[0].i : -1),
                    name != NULL ? name : "",
                    (unsigned long long)vm->steps);
        }
        return;
    }
    case 117:
        if (argc >= 1) {
            (void)fvp_vm_font_set(vm, &args[0]);
            return;
        }
        break;
    case 40:
        if (argc >= 1) {
            (void)fvp_vm_request_load(vm, &args[0]);
            return;
        }
        break;
    case 96:
        if (argc >= 1) {
            (void)fvp_vm_request_save(vm, &args[0]);
            return;
        }
        break;
    case 92:
        t->temp = fvp_make_int(fvp_vm_rand(vm));
        return;
    case 124:
        vm->text_repaint_calls += 1u;
        return;
    case 21:
        if (argc >= 3) {
            if (fvp_vm_gaiji_load(vm, &args[0], &args[1], &args[2]) &&
                vm->gfx_bridge != NULL && gfx_graph_load != NULL &&
                gfx_gaiji_add != NULL && vm->gaiji_name2 != NULL) {
                /* 外字图装进一个高号图形槽（0x0F80 起，最多 GFX_MAX_GAIJI 个）。
                 * 注意**不能**用 0x0F00 起：外壳的标题菜单把 5 张菜单贴图装进
                 * 0xF00..0xF04（并绑在图元 1..5 上），外字从 0xF00 起会覆盖它们 ——
                 * 第 2 个外字正好吃掉 0xF01，于是残留的标题图元 2 在正文里把
                 * `graph/gaiji_ase` 画到 (0,0)，就是用户报的"左上角水滴"。 */
                int slot = 0x0F80 + (int)((vm->gaiji_calls - 1u) % 64u);
                uint32_t cp = fvp_utf8_first(vm->gaiji_name1);

                if (cp != 0u &&
                    gfx_graph_load(vm->gfx_bridge->gfx, slot,
                                   vm->gaiji_name2) == 0) {
                    (void)gfx_gaiji_add(vm->gfx_bridge->gfx, cp,
                                        vm->gaiji_size, slot);
                }
            }
            return;
        }
        break;
    case 142:
        if (argc >= 5) {
            (void)fvp_vm_v3d_motion(vm, &args[3], &args[4]);
            return;
        }
        break;
    case 147: {
        FvpValue out;

        /* WindowMode 是**已实现**命令：模式 0/1 返回该值、模式 2 返回当前值（当前=2 时 −1）；
         * 模式 −1 / 3..6 只记录、不写返回值；越界/非 int 整条忽略（连记录也不做）。
         * 无论哪条分支都必须 `return` —— 否则会被算进"未实现命令"统计
         * （2026-12-03 桌面壳日志里 `unimpl cmds 147` 就是这么来的，而它其实已实现）。 */
        if (argc >= 1) {
            if (fvp_vm_window_mode(vm, &args[0], &out)) {
                t->temp = out;
            }
        }
        return;
    }
    case 17:
        if (argc >= 1) {
            (void)fvp_vm_exit_mode(vm, &args[0]);
            return;
        }
        break;
    case 110:
        if (argc >= 1) {
            (void)fvp_vm_text_buff(vm, &args[0], argc >= 2 ? &args[1] : NULL,
                                    argc >= 3 ? &args[2] : NULL);
            return;
        }
        break;
    case 23:
        if (argc >= 4) {
            (void)fvp_vm_graph_rgb(vm, &args[0], &args[1], &args[2], &args[3]);
            return;
        }
        break;
    case 109:
        if (argc >= 1) {
            (void)fvp_vm_set_proj_folder(vm, &args[0]);
            return;
        }
        break;
    case 8:
        if (argc >= 1) {
            fvp_vm_control_mask(vm, &args[0]);
            return;
        }
        break;
    case 9:
        fvp_vm_control_pulse(vm);
        return;
    case 10:
        if (argc >= 1) {
            (void)fvp_vm_cursor_change(vm, &args[0]);
            return;
        }
        break;
    case 11:
        if (argc >= 3) {
            (void)fvp_vm_cursor_move(vm, &args[0], &args[1], &args[2]);
            return;
        }
        break;
    case 76:
        if (vm->gfx_bridge == NULL || gfx_prim_hit == NULL || argc < 1 ||
            args[0].type != (uint8_t)FVP_INT) {
            break;
        }
        {
            int id = (int)args[0].i;

            if (id < 1 || id > 0xFFF) {
                break; /* 原版对非法 id 不设返回值 */
            }
            {
                int hit = gfx_prim_hit(vm->gfx_bridge->gfx, id,
                                       argc >= 2 ? 1 : 0, (int)vm->cx,
                                       (int)vm->cy);

                vm->prim_hit_calls += 1u;
                if (hit) {
                    vm->prim_hit_hits += 1u;
                    /* 诊断（FVP_DBG_MENU=1）：脚本打开系统菜单前会
                     * `PrimHit(73)`（fc_system_1 按钮）再过一串 global 条件
                     * （0x3BFF5..0x3C01F）。命中时把这些 global 打出来，
                     * 就能看出是哪一条把菜单挡掉了。 */
                    if (id == 73 && getenv("FVP_DBG_MENU") != NULL) {
                        static const int gids[] = {131, 1566, 124, 150, 24,
                                                   114, 116, 158, 55, 152,
                                                   121, 126, 83};
                        size_t gi;

                        fprintf(stderr, "[menu-dbg] hit73");
                        for (gi = 0; gi < sizeof(gids) / sizeof(gids[0]);
                             ++gi) {
                            const FvpValue *v = &vm->globals[gids[gi]];

                            /* type: 0=null/false, 1=true, 2=int, 3=float… */
                            fprintf(stderr, " g%d=t%u/%lld", gids[gi],
                                    (unsigned)v->type,
                                    (long long)((v->type ==
                                                 (uint8_t)FVP_INT)
                                                    ? v->i
                                                    : 0));
                        }
                        fprintf(stderr, "\n");
                    }
                }
                /* 返回值是**布尔**（原版 0x43B9C0 命中后把类型字节置 1 = bool）。
                 * 第 473 轮修：以前这里推 `fvp_make_int(hit)`，于是脚本的
                 * `PrimHit(id); pushfalse; eq`（"没命中"）在 `--typed-bool` 下
                 * 变成 "int 0 ≠ bool false" ⇒ 恒判"未命中"，把 0x3AFA7 的推进
                 * 判定整段跳过去了（pctrace 实测 0x3AFAC 执行 0 次）。
                 * 用 fvp_vm_make_bool 走引擎统一的布尔表示（typed_bool 下
                 * 真 = int 1、假 = NULL），与 eq/neq 的忠实矩阵自洽。 */
                t->temp = fvp_vm_make_bool(vm, hit ? 1 : 0);
            }
        }
        return;
    /* 26 HistorySet(kind, value)：台词历史（回想）的写入。静态分析 0x43A5E0：
     *   arg0 **type 0（null）** → "开新的一条"：count = min(count+1,100)、
     *                    pos = (pos+1)%100、该槽清成 {NULL, NULL, -1}
     *   arg0 == 0 / 1 → 仅当 arg1 是**字符串**时写 text0 / text1（整串替换）
     *   arg0 == 2     → 仅当 arg1 是整型且 >= 0 时写 value
     *   其它 kind 或类型不符 → 整条命令被忽略（不报错）
     * 判定细节（含"int 0 不等于 null"这条）集中在 fvp_vm_history_set()，
     * 由 tests/test_history.c 的 VM 级用例钉住。 */
    case 26:
        (void)fvp_vm_history_set(vm, args, (int)argc);
        return;
    /* 25 HistoryGet(kind, idx)：读台词历史。静态分析 0x43A490 / 0x438090 /
     * 0x4380C0 / 0x4380F0：
     *   arg0 **type 0（null）** → 返回条数 count（整型）
     *   arg0 = 0/1    → 返回该条 text0 / text1 的**字符串**（字段未设置时是空串，
     *                   不是 null）；idx 越界返回"无返回值"
     *   arg0 = 2      → 返回 value（整型）；字段为 -1（未设置）或 idx 越界返回"无"
     *   idx 必须 0 <= idx < count；槽位是 pos - idx（负数回绕 +100），即 idx 0
     *   是最近一条。判定集中在 fvp_vm_history_get()。 */
    case 25:
        {
            FvpValue v;

            if (fvp_vm_history_get(vm, args, (int)argc, &v)) {
                t->temp = v;
            }
        }
        return;
    case 22: /* GraphLoad */
        t->temp = fvp_make_int(1);
        return;
    default:
        break;
    }

    /* Unimplemented commands.  gfx 已处理（但主 switch 没有 case）的命令不再计入
     * 未实现直方图 —— 否则外壳日志会把 PrimSetNull 这类实现过的命令报成缺口。 */
    if (!vm->gfx_handled) {
        fvp_vm_count_unknown(vm, cid);
    }
    /* `*Test` 类命令问的是"这条动作还在跑吗"。没有渲染层就没有动作容器，
     * 忠实答案必须是 **0（没在跑）** —— 原版 handler 查一张动作表，表里没有
     * 这一项时写的就是类型 0。历史行为写 1（"当作还在跑"），于是
     * `while (MotionAlphaTest(35) == true) yield;`（0x37C5A）永远出不来 ——
     * ① 的卡点之一。
     *
     * 2026-11-27（第 327 轮）：改成**无条件**答"没在跑"。以前默认路径写 1，
     * 只因为 `ret` 把 sp 多减了 B 格、实参读到过期槽，等待环才"碰巧"出来 ——
     * 那条路已被 0x44474A（`sp = 标记槽 - A`，不减 B）证伪，所以这里
     * 必须一起给字节真值。 */
    if (fvp_sys_is_test(cid)) {
        /* legacy_frames（回归跑分口径）仍然答 1，因为 Python 参考实现就是这么写的，
         * 冻结基线依赖它；游戏路径（默认）按 exe 字节答"没在跑"。 */
        t->temp = vm->legacy_frames ? fvp_make_int(1) : fvp_make_null();
    } else if (cid < FVP_CMD_COUNT && fvp_cmd_returns[cid]) {
        t->temp = fvp_make_int(0);
    }
}