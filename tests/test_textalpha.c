/* 文本图元的 alpha 语义门禁：`alpha == 0` 必须**完全不画**（原版 A 类证据）。
 *
 * 证据（ref/exe-text-draw.json 的 alpha 段，第 362 轮）：
 *   42ae64: cmpb $0x0,0x7(%edi)     ; prim->alpha == 0 ?
 *   42ae68: je     0x42b72e         ;   是 → 0x42B72E = 函数尾声（pop edi/esi/ebx; ret $0x10）
 * ⇒ 原版对 alpha==0 的文本图元**直接返回、不绘制**；不是"0 = 不透明"。
 *
 * 本测试用 gfx 的公开 API 造一个 type-5 文本图元，分别设 alpha = 0 / 128 / 255，
 * 渲染一次后看跨帧统计里的 texts_total：
 *   1. alpha == 0   → 一条文本都没画（texts_total == 0）
 *   2. alpha == 255 → 画了一条（texts_total >= 1）
 *   3. alpha == 128 → 也画（texts_total >= 1）—— 中间值走"近似混合"，但必须上屏
 *   4. draw == 0    → 不画（与原版 prim+0x05 可见性一致）
 *   5. alpha == 0 时画面像素应与"完全没有文本图元"时逐字节相同
 *
 * 不依赖游戏数据（gfx_create 用内置 8x16 字体，画 'A' 即可）。
 */
#include <stdio.h>
#include <string.h>

#include "../src/gfx.h"

static int g_fail = 0;
static int g_pass = 0;

#define CHECK(cond, ...)                                                      \
    do {                                                                      \
        if (cond) {                                                           \
            ++g_pass;                                                         \
        } else {                                                              \
            ++g_fail;                                                         \
            printf("FAIL %s:%d: ", __FILE__, __LINE__);                       \
            printf(__VA_ARGS__);                                              \
            printf("\n");                                                     \
        }                                                                     \
    } while (0)

#define PRIM_ID 12

/* 造一个"绑窗口 0 的文本图元"，按 alpha/draw 设好后渲染一帧，返回该帧画了几条文本。 */
static unsigned long long render_once(Gfx *g, int alpha, int draw)
{
    unsigned long long frames = 0;
    unsigned long long texts = 0;
    unsigned long long tprims = 0;
    unsigned long long before = 0;

    (void)gfx_set_prim(g, PRIM_ID, GFX_F_TYPE, 5);
    (void)gfx_set_prim(g, PRIM_ID, GFX_F_TW, 0);
    (void)gfx_set_prim(g, PRIM_ID, GFX_F_X, 10);
    (void)gfx_set_prim(g, PRIM_ID, GFX_F_Y, 10);
    (void)gfx_set_prim(g, PRIM_ID, GFX_F_DRAW, draw);
    (void)gfx_set_prim(g, PRIM_ID, GFX_F_ALPHA, alpha);
    (void)gfx_prim_group_in(g, PRIM_ID, 100);
    /* gfx_stats_snapshot 给的是**跨帧累计**（texts_total），所以这里做差，
     * 拿到"这一帧画了几条文本"。 */
    (void)gfx_stats_snapshot(&frames, &before, &tprims);
    gfx_render(g);
    if (!gfx_stats_snapshot(&frames, &texts, &tprims)) {
        return 0;
    }
    return texts >= before ? texts - before : 0;
}

int main(void)
{
    Gfx *g = gfx_create(320, 240, NULL);

    CHECK(g != NULL, "gfx_create 失败");
    if (g == NULL) {
        return 1;
    }

    /* 窗口 0 里放一行文本；字号用默认（内置 8x16 字体）。 */
    gfx_text_append(g, 0, "A");

    /* 文本图元必须挂进组树才会被画（原版也是 PrimSetText 之后
     * PrimGroupIn 到某个组）。这里挂到组 100 下 —— 组也是 type 1。 */
    (void)gfx_set_prim(g, 100, GFX_F_TYPE, 1);
    (void)gfx_set_prim(g, 100, GFX_F_DRAW, 1);
    /* 组 100 再挂到根（图元 0）下，走 walk_tree 的递归路径。 */
    (void)gfx_prim_group_in(g, 100, 0);

    /* 1) alpha == 0：一条都不画（原版 0x42AE68 跳 epilogue）。 */
    CHECK(render_once(g, 0, 1) == 0,
          "alpha==0 的文本图元不该画任何文本（原版 0x42AE68 je 0x42B72E）");

    /* 2) alpha == 255：正常上屏。 */
    {
        unsigned long long n = render_once(g, 255, 1);

        CHECK(n >= 1, "alpha==255 应画出文本（实际 %llu）", n);
    }

    /* 3) alpha == 128：中间值也必须上屏（近似混合，但可见）。 */
    {
        unsigned long long n = render_once(g, 128, 1);

        CHECK(n >= 1, "alpha==128 应画出文本（实际 %llu）", n);
    }

    /* 4) draw == 0：不画（与原版 prim+0x05 可见性一致）。 */
    CHECK(render_once(g, 255, 0) == 0, "draw==0 的文本图元不该画文本");

    /* 5) alpha == 0 与"没有文本图元"的像素应完全一致。 */
    {
        const uint32_t *a;
        const uint32_t *b;
        int w = 0;
        int h = 0;
        static uint32_t without_text[320 * 240];
        int same;

        (void)render_once(g, 0, 1); /* alpha==0 的一帧 */
        a = gfx_canvas(g, &w, &h);
        CHECK(a != NULL && w == 320 && h == 240, "画布尺寸应为 320x240");
        if (a != NULL) {
            memcpy(without_text, a, sizeof without_text);

            /* 把图元彻底复位（type 0），再渲染一帧做对照。 */
            (void)gfx_set_prim(g, PRIM_ID, GFX_F_TYPE, 0);
            (void)gfx_set_prim(g, PRIM_ID, GFX_F_DRAW, 0);
            gfx_render(g);
            b = gfx_canvas(g, &w, &h);
            same = (b != NULL) &&
                   memcmp(b, without_text, sizeof without_text) == 0;
            CHECK(same, "alpha==0 的画面应与没有文本图元时逐字节相同");
        }
    }

    gfx_destroy(g);
    printf("test_textalpha: %d passed, %d failed\n", g_pass, g_fail);
    return g_fail == 0 ? 0 : 1;
}