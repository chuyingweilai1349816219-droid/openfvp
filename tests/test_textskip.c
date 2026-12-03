/*
 * test_textskip.c —— TextSkip(127) 消费端语义门禁（6 项）。
 *
 * 证据（A 类，exe 0x431084..0x4310AC）：
 *   0x431084  mov 0x5d7(%esi),%cl        ; tw+0x5D7 = TextSkip 写的模式位
 *   0x43108c  test $0x1,%cl ; mov $0x90,%edx     ; bit0 → 输入位 {0x90}（位 4/7）
 *   0x431096  test $0x2,%cl ; or $0x60,%edx      ; bit1 → 输入位 {0x60}（位 5/6）
 *   0x4310a4  test %edx,0x43c(%ecx)      ; 与当前输入位掩码相交？
 *   0x4310ac  movb $0x1,0x5d8(%esi)      ; → 进入"跳过"态
 *
 * 本门禁只验证 fvp_textattr_set_skip() 之外的**gfx 侧交运算**：
 *   gfx_text_set_skip_mode() / gfx_set_input_mask() / gfx_text_skip_active()。
 */
#include <stdio.h>
#include <string.h>

#include "gfx.h"

static int fails = 0;
static int passes = 0;

static void check(int cond, const char *msg)
{
    if (cond) {
        passes += 1;
        printf("  ok   %s\n", msg);
    } else {
        fails += 1;
        printf("  FAIL %s\n", msg);
    }
}

int main(void)
{
    Gfx *g = gfx_create(320, 180, NULL);

    if (g == NULL) {
        printf("SKIP: gfx_create failed\n");
        return 0;
    }

    /* 1) 默认无模式位 → 永不跳过 */
    check(gfx_text_skip_mode(g, 0) == 0, "默认 skip_mode == 0");
    gfx_set_input_mask(g, 0x90u);
    check(gfx_text_skip_active(g, 0) == 0, "无模式位时即便按了 0x90 也不跳过");

    /* 2) bit0 → {0x90} */
    gfx_text_set_skip_mode(g, 0, 0x1);
    gfx_set_input_mask(g, 0x00u);
    check(gfx_text_skip_active(g, 0) == 0, "bit0 模式但没按键 → 不跳过");
    gfx_set_input_mask(g, 0x10u);   /* 位 4，属于 0x90 */
    check(gfx_text_skip_active(g, 0) == 1, "bit0 模式 + 位 4(0x10) → 跳过");

    /* 3) bit1 → {0x60} */
    gfx_text_set_skip_mode(g, 1, 0x2);
    gfx_set_input_mask(g, 0x20u);   /* 位 5，属于 0x60；不属 0x90 */
    check(gfx_text_skip_active(g, 1) == 1 &&
              gfx_text_skip_active(g, 0) == 0,
          "bit1 模式 + 位 5(0x20) → 层 1 跳过；层 0（bit0）不跳过");

    /* 4) 两位都开 → {0x90}∪{0x60} */
    gfx_text_set_skip_mode(g, 2, 0x3);
    gfx_set_input_mask(g, 0x40u);   /* 位 6，属于 0x60 */
    check(gfx_text_skip_active(g, 2) == 1, "bit0|bit1 模式 + 位 6(0x40) → 跳过");

    /* 5) 越界层号安全 */
    check(gfx_text_skip_mode(g, -1) == 0 && gfx_text_skip_mode(g, GFX_TEXT_MAX) == 0 &&
              gfx_text_skip_active(g, -1) == 0 &&
              gfx_text_skip_active(g, GFX_TEXT_MAX) == 0,
          "越界层号返回 0（不崩）");

    /* 6) gfx_text_shown_chars：跳过态 → 全显；否则跟随 shown_chars */
    gfx_set_input_mask(g, 0x00u);
    gfx_text_set_skip_mode(g, 3, 0x1);
    check(gfx_text_shown_chars(g, 3) == 0, "无输入时 shown_chars == 0（空窗口）");
    gfx_set_input_mask(g, 0x80u);   /* 位 7，属于 0x90 */
    check(gfx_text_skip_active(g, 3) == 1 &&
              gfx_text_shown_chars(g, 3) == (int)gfx_text_total_chars(g, 3),
          "跳过态下 shown_chars 提升到 total（全显）");
    gfx_set_input_mask(g, 0x00u);
    check(gfx_text_shown_chars(g, 3) == 0, "松开后回到 shown_chars 语义");

    /* 7) 输入掩码读取 */
    gfx_set_input_mask(g, 0x1234u);
    check(gfx_input_mask(g) == 0x1234u, "gfx_input_mask 往返一致");

    /* 8) 像素级：加载真实字体图集后，跳过态应改变画布（typewriter 下全显）。
     *    字体缺省时跳过（CI 没把 bin/gfx-font-*.bin 当必需资产）。 */
    {
        GfxFont *f = gfx_font_load("bin/gfx-font-30.bin");

        if (f == NULL) {
            printf("  skip 像素级（缺 bin/gfx-font-30.bin）\n");
        } else {
            static uint32_t snap[320 * 180];
            int w = 0, h = 0;
            int same;
            const uint32_t *px;

            (void)gfx_add_font(g, f);
            /* 默认是固定版面模式（冻结基线用）；本测试要走**图元驱动**的绘制路径。 */
            gfx_set_text_fixed_layout(g, 0);
            (void)gfx_set_prim(g, 901, GFX_F_TYPE, 5);
            (void)gfx_set_prim(g, 901, GFX_F_TW, 5);
            (void)gfx_set_prim(g, 901, GFX_F_X, 8);
            (void)gfx_set_prim(g, 901, GFX_F_Y, 8);
            (void)gfx_set_prim(g, 901, GFX_F_DRAW, 1);
            (void)gfx_set_prim(g, 901, GFX_F_ALPHA, 255);
            (void)gfx_prim_group_in(g, 901, 0);
            gfx_text_set_buff(g, 5, 300, 80);
            gfx_text_set_size(g, 5, 30, 30);   /* 字号取自 TextSize 槽 */
            gfx_text_set_font(g, 5, 0, 0);
            /* 顺序很重要：typewriter 必须在 append **之前**打开，
             * 否则 append 时会把 shown_chars 直接设成 total（两种状态就都一样了）。 */
            gfx_typewriter_set_enabled(g, 1);
            gfx_text_append(g, 5, "ABCDEFGHIJKLMNOPQRST");
            gfx_text_set_skip_mode(g, 5, 0x1);

            gfx_set_input_mask(g, 0x00u);          /* 非跳过：shown=0 → 不画字 */
            gfx_render(g);
            px = gfx_canvas(g, &w, &h);
            memcpy(snap, px, (size_t)w * (size_t)h * sizeof(uint32_t));

            gfx_set_input_mask(g, 0x10u);          /* 跳过：全显 */
            gfx_render(g);
            px = gfx_canvas(g, &w, &h);
            same = memcmp(snap, px,
                          (size_t)w * (size_t)h * sizeof(uint32_t)) == 0;
            {
                unsigned long long fr = 0, tx = 0, tp = 0;

                gfx_stats_snapshot(&fr, &tx, &tp);
                printf("  info shown=%d total=%d stats_texts=%llu text_prims=%llu "
                       "same=%d skip_mode=%d input=0x%02x active=%d\n",
                       gfx_text_shown_chars(g, 5), gfx_text_total_chars(g, 5),
                       tx, tp, same, gfx_text_skip_mode(g, 5),
                       (unsigned)gfx_input_mask(g), gfx_text_skip_active(g, 5));
            }
            check(!same, "跳过态改变画布（真实字体下全显）");
        }
    }

    /* 像素级验证（"跳过态让画布变化"）没有放进本单测：gfx_create(NULL host)
     * 没有加载字体图集，文本不会被真正画出来（两种状态画布逐字节相同）。
     * ⇒ 像素级门禁要挂在 headless + bin/gfx-font-*.bin 上，见 docs 里的 ? 项。 */

    gfx_destroy(g);
    printf("test_textskip: %d passed, %d failed\n", passes, fails);
    return fails == 0 ? 0 : 1;
}