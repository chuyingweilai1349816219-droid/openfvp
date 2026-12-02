/* 合成输入掩码 + 菜单键位模型（外壳输入模型）的单测。
 *
 *   bin/test_clickmenu.exe
 *
 * 被测函数：fvp_vm_synth_click_mask()（src/vm.c），InputGetDown(31) 与
 * InputGetUp(35) 都经它取掩码。要钉住的语义：
 *
 *  1. menu_every == 0（默认）时行为与旧实现逐值相同：
 *     click_period 的整数倍步骤给 click_mask，其余给 0。
 *  2. menu_every > 0 时，第 0 / N / 2N… 次点击改用 menu_mask
 *     （N = menu_every），其余仍是 click_mask。
 *  3. 抬起边沿（release = 1）用同一个下标规则，避免「按下 0x200 / 抬起 1」错位。
 *  4. frame_click_mask（真实外壳的每帧掩码）优先于周期模型。
 *  5. 默认 menu_mask = 0x200（= 位 9）。位号依据：脚本 0x3AF6B 处
 *     `test 位 9, InputGetDown()` 是打开系统菜单/回想界面的条件之一
 *     （0x3AB0D 内，另一条件是 InputGetWheel() > 0），见 docs/ingame-menu.md。
 *     注意这是**外壳自选的键位模型**：原版位→键映射静态不可得
 *     （ref/exe-input-mask.json），所以本测试钉的是"模型行为"，不是"原版键位"。
 *  6. NULL vm 安全。
 */
#include <stdio.h>

#include "../src/vm.h"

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

int main(void)
{
    FvpVM vm;

    fvp_vm_init(&vm, NULL, 1);

    /* 默认值：menu 模型关闭，menu_mask = 位 9 = 0x200。 */
    CHECK(vm.menu_every == 0, "menu_every defaults to 0");
    CHECK(vm.menu_mask == 0x200, "menu_mask defaults to 0x200 (bit 9)");

    /* 1) 关闭菜单模型时与旧行为一致。 */
    vm.click_period = 4000;
    vm.click_mask = 0x0B;
    vm.steps = 0;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0x0B, "step 0 is a click frame");
    vm.steps = 1;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0, "step 1 is not a click frame");
    vm.steps = 4000;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0x0B, "step 4000 is a click frame");
    vm.steps = 4001;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0, "step 4001 is not");

    /* 2) 菜单键位模型：每 6 次点击注入一次 menu_mask。 */
    vm.menu_every = 6;
    vm.steps = 0;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0x200, "click #0 is the menu key");
    vm.steps = 4000;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0x0B, "click #1 is a normal click");
    vm.steps = 20000;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0x0B, "click #5 is a normal click");
    vm.steps = 24000;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0x200, "click #6 is the menu key");
    vm.steps = 48000;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0x200, "click #12 is the menu key");

    /* 非点击帧仍然返回 0（菜单模型不能把空帧变成按下）。 */
    vm.steps = 24001;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0, "non-click frame stays 0");

    /* 3) 抬起边沿用同一个下标规则。 */
    vm.steps = 1;
    CHECK(fvp_vm_synth_click_mask(&vm, 1) == 0x200,
          "release of click #0 reports the menu key");
    vm.steps = 4001;
    CHECK(fvp_vm_synth_click_mask(&vm, 1) == 0x0B,
          "release of click #1 reports a normal click");
    vm.steps = 24001;
    CHECK(fvp_vm_synth_click_mask(&vm, 1) == 0x200,
          "release of click #6 reports the menu key");

    /* 4) frame_click_mask 优先（真实外壳的每帧掩码）。 */
    vm.frame_click_mask = 0x123;
    vm.menu_every = 0;
    vm.steps = 4001;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0x123, "frame mask wins");
    vm.menu_every = 6;
    vm.steps = 1; /* 抬起边沿：上一帧有、本帧无 */
    vm.prev_frame_click_mask = 0x40;
    vm.frame_click_mask = 0;
    CHECK(fvp_vm_synth_click_mask(&vm, 1) == 0x40,
          "release reports the previous frame mask");
    vm.prev_frame_click_mask = 0;

    /* 5) 自定义 menu_mask 生效。 */
    vm.menu_every = 1;
    vm.menu_mask = 0x40;
    vm.steps = 0;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0x40, "menu_mask is configurable");
    vm.steps = 4000;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0x40, "menu_every=1 hits every click");

    /* 6) click_hold：把"按下"铺开成一帧的宽度（默认 1 = 旧行为）。
     * 依据：原版 InputGetDown 返回的是**本帧**的 engine+0x43C 掩码，整帧内所有
     * 查询都看得到；只有一条指令窗口时，脚本稍晚一步轮询就完全看不到点击
     * （实测标题确认体 0x59485 只被测到 1 次且当时无点击）。
     * 第 346 轮：--click-hold 1500 后 0x5948A（ControlPulse 点击支）执行 1 次、
     * 0x59492（无点击支）0 次 —— 点击终于被确认体看到。 */
    vm.menu_every = 0;
    vm.click_period = 2000;
    vm.click_mask = 0x0B;
    vm.click_hold = 1;
    vm.steps = 1;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0, "hold=1: step 1 is not clicked");
    vm.click_hold = 1500;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0x0B,
          "hold=1500: step 1 is still inside the click window");
    vm.steps = 1499;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0x0B, "hold=1500: step 1499 clicks");
    vm.steps = 1500;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0, "hold=1500: step 1500 is released");
    vm.steps = 2000;
    CHECK(fvp_vm_synth_click_mask(&vm, 0) == 0x0B, "hold=1500: next period clicks");

    /* 7) NULL 安全。 */
    CHECK(fvp_vm_synth_click_mask(NULL, 0) == 0, "NULL vm (down)");
    CHECK(fvp_vm_synth_click_mask(NULL, 1) == 0, "NULL vm (up)");

    fvp_vm_free(&vm);

    printf("\ntest_clickmenu: %d passed, %d failed\n", g_pass, g_fail);
    return g_fail == 0 ? 0 : 1;
}