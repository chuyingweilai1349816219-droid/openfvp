/* WindowMode(147) 的返回值语义测试。
 *
 *   bin/test_windowmode.exe
 *
 * 依据 docs/vm-commands.md §WindowMode（handler **0x43d0d0**）：
 *   - 参数必须是 int 且 -1..6，否则整条命令被忽略；
 *   - 模式 0 / 1：把窗口状态置 0 / 1（`engine->[0x8c]->0x1fc`），
 *     **并把这个值作为返回值**；
 *   - 模式 2：返回当前值，**当前值 == 2 时返回 -1**；
 *   - -1 / 3..6：只有"记录模式值"这一层（`-1` 的切回分支还没读完，
 *     见文档），不写返回值 —— 脚本侧拿到的是 null。
 *
 * 第 340 轮修正的 bug：实现里返回值被丢弃（`(void)fvp_vm_window_mode()`），
 * 而脚本 `0x5BDA5` 正是用 `WindowMode(2)` 的返回值与 `g2626` 比较
 * （`0x5BDAD neq`）来做窗口模式协商 —— 拿到 null 就永远谈不成，
 * 于是 `0x5BD98` 被反复调用（实测 736 次）。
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
    FvpValue out;
    FvpValue arg;

    fvp_vm_init(&vm, NULL, 1);

    /* 模式 0：置状态 0，并返回 0。 */
    out = fvp_make_int(-99);
    arg = fvp_make_int(0);
    CHECK(fvp_vm_window_mode(&vm, &arg, &out) == 1, "mode 0 returns a value");
    CHECK(vm.window_state == 0, "mode 0 sets state 0");
    CHECK(out.type == (uint8_t)FVP_INT && out.i == 0, "mode 0 returns 0");

    /* 模式 1：置状态 1，并返回 1（这是脚本 0x5BDA5 要协商的值）。 */
    out = fvp_make_int(-99);
    arg = fvp_make_int(1);
    CHECK(fvp_vm_window_mode(&vm, &arg, &out) == 1, "mode 1 returns a value");
    CHECK(vm.window_state == 1, "mode 1 sets state 1");
    CHECK(out.type == (uint8_t)FVP_INT && out.i == 1, "mode 1 returns 1");

    /* 模式 2：查询当前值（此时是 1），不应改变状态。 */
    out = fvp_make_int(-99);
    arg = fvp_make_int(2);
    CHECK(fvp_vm_window_mode(&vm, &arg, &out) == 1, "mode 2 returns a value");
    CHECK(out.type == (uint8_t)FVP_INT && out.i == 1,
          "mode 2 returns the current value 1");
    CHECK(vm.window_state == 1, "mode 2 does not change the state");

    /* 当前值 == 2 时查询返回 -1（0x43d0d0 的既有分支）。 */
    vm.window_state = 2;
    out = fvp_make_int(-99);
    arg = fvp_make_int(2);
    CHECK(fvp_vm_window_mode(&vm, &arg, &out) == 1, "mode 2 (state 2) replies");
    CHECK(out.i == -1, "mode 2 returns -1 when the current value is 2");

    /* -1 与 3..6：只记录，不写返回值（脚本拿到 null）。 */
    vm.window_state = 1;
    out = fvp_make_int(-99);
    arg = fvp_make_int(-1);
    CHECK(fvp_vm_window_mode(&vm, &arg, &out) == 0, "mode -1 writes no value");
    CHECK(out.i == -99, "mode -1 leaves the out slot untouched");
    CHECK(vm.window_mode_last == -1, "mode -1 is still recorded");
    arg = fvp_make_int(3);
    CHECK(fvp_vm_window_mode(&vm, &arg, &out) == 0, "mode 3 writes no value");
    CHECK(vm.window_mode_last == 3, "mode 3 is recorded");

    /* 越界与非 int：整条命令被忽略（连记录都不做）。 */
    {
        unsigned long long calls = vm.window_mode_calls;

        arg = fvp_make_int(7);
        CHECK(fvp_vm_window_mode(&vm, &arg, &out) == 0, "mode 7 is rejected");
        arg = fvp_make_int(-2);
        CHECK(fvp_vm_window_mode(&vm, &arg, &out) == 0, "mode -2 is rejected");
        arg = fvp_make_null();
        CHECK(fvp_vm_window_mode(&vm, &arg, &out) == 0, "null arg is rejected");
        CHECK(vm.window_mode_calls == calls,
              "rejected calls are not counted");
    }

    /* NULL 安全。 */
    arg = fvp_make_int(2);
    CHECK(fvp_vm_window_mode(NULL, &arg, &out) == 0, "NULL vm");
    CHECK(fvp_vm_window_mode(&vm, NULL, &out) == 0, "NULL arg");
    /* out 允许为 NULL（只记录状态的调用点）。 */
    CHECK(fvp_vm_window_mode(&vm, &arg, NULL) == 1, "NULL out is allowed");

    fvp_vm_free(&vm);

    printf("\ntest_windowmode: %d passed, %d failed\n", g_pass, g_fail);
    return g_fail == 0 ? 0 : 1;
}