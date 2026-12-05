/* test_win32_mapping.c -- 客户区 → 画布坐标映射的单元测试（第 479 轮，对应 A3-4）。
 *
 * 原版对应函数：`0x4415A0`（ScreenToClient 之后 x*app+0x60/app+0x68、y*app+0x64/app+0x6C，
 * 再判是否落在画布内）。本壳的实现是 `fvp_win32_client_to_canvas()`。
 *
 * 两边的差别（诚实记录）：原版公式**没有**减 letterbox 居中偏移（app+0x70/0x74），
 * 本壳减了 dest 的左上偏移 —— 也就是"有黑边时本壳的指针映射更正确"，属于已知的
 * 有意外壳差异，见 ref/exe-cursor-transform.json 的 open 字段。
 *
 * 用例：dest=(100,50,800,450)，canvas=1920x1080：
 *   (500,275) → (960,540)   正中
 *   (100,50)  → (0,0)       左上角
 *   (100+800-1, 50+450-1) → (1919,1079) 右下角
 *   (0,0)     → 夹到 (0,0)  出界左侧
 *   (1e6,1e6) → 夹到 (1919,1079)
 */
#include "../src/platform/win32/win32_window.h"

#include <stdio.h>
#include <string.h>

/* win32_window.c 只用到这一个日志符号；测试里给空实现，避免把日志模块拖进来。 */
void fvp_logf(const char *fmt, ...)
{
    (void)fmt;
}

static int failures;

static void expect(const char *what, int got, int want)
{
    if (got != want) {
        printf("  FAIL %s: got %d want %d\n", what, got, want);
        failures += 1;
    } else {
        printf("  ok   %s = %d\n", what, got);
    }
}

static void map(FvpWin32Window *w, int x, int y, int *cx, int *cy)
{
    fvp_win32_client_to_canvas(w, x, y, cx, cy);
}

int main(void)
{
    FvpWin32Window w;
    int cx = -1;
    int cy = -1;

    memset(&w, 0, sizeof w);
    w.canvas_w = 1920;
    w.canvas_h = 1080;
    w.dest.left = 100;
    w.dest.top = 50;
    w.dest.right = 100 + 800;
    w.dest.bottom = 50 + 450;

    map(&w, 500, 275, &cx, &cy);
    expect("centre.x", cx, 960);
    expect("centre.y", cy, 540);

    map(&w, 100, 50, &cx, &cy);
    expect("topleft.x", cx, 0);
    expect("topleft.y", cy, 0);

    /* 舍入：799/800*1920 = 1917.6 → 四舍五入后 1918（本壳在转换里 +0.5 再取整）。 */
    map(&w, 100 + 800 - 1, 50 + 450 - 1, &cx, &cy);
    expect("bottomright.x", cx, 1918);
    expect("bottomright.y", cy, 1078);

    map(&w, 0, 0, &cx, &cy);
    expect("clamp-left.x", cx, 0);
    expect("clamp-left.y", cy, 0);

    map(&w, 1000000, 1000000, &cx, &cy);
    expect("clamp-right.x", cx, 1919);
    expect("clamp-right.y", cy, 1079);

    if (failures != 0) {
        printf("test_win32_mapping: %d failed\n", failures);
        return 1;
    }
    printf("test_win32_mapping: all passed\n");
    return 0;
}