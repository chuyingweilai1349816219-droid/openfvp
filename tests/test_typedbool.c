/* typed_bool 模式（比较结果表示 + jmpcond 判假）的单测。
 *
 *   bin/test_typedbool.exe
 *
 * 背景（地址级）：
 *   - 原版 jmpcond handler `0x445A30` 是 `cmpb $0x0,(%edx)`：**只看类型字节**，
 *     类型 0 才跳；比较类 opcode 把真假写进类型字节（0 = 假）。
 *   - 本站类型映射：FVP_NULL(3) ↔ 原版 type 0；FVP_BOOL(4) ↔ 原版 type 1。
 *   - 因此 faithful 判假 = FVP_NULL 或 FVP_BOOL(i == 0)；int/float/string 一律**真**。
 *
 * 为什么要单独钉：
 *   - 我们的默认模型把比较结果压成 int 0/1，`jmpcond` 用"数值真假" ⇒
 *     `0x3AD0F` 的 `pushint8 0; jmpcond`（编译器产物）会**跳**，而原版不跳，
 *     于是 `0x3ADE2` 的 InputGetDown 与 `0x3AF57` 的菜单门控整段被跳过
 *     （见 docs/ingame-menu.md 附五）。
 *   - 只改 jmpcond 不改比较表示会让所有 `eq/le; jmpcond` 恒真（900k 文本 0 行）；
 *     只改比较表示（bool_type）会连带翻掉比较极性、脚本 `for (i=52;i<=88;i++)`
 *     （0x38AA3）永不退出。故两件事必须成对（typed_bool）。
 *
 * 本测试钉的是"值表示 + 判假"两件事；默认模式（typed_bool = 0）必须与旧行为
 * 逐值相同，冻结基线（ref/ref-900k.txt）才不会被这条改动动到。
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
    FvpValue v;

    fvp_vm_init(&vm, NULL, 1);

    /* ---------------- 默认模式：与旧行为逐值相同 ---------------- */
    CHECK(vm.typed_bool == 0, "typed_bool defaults to 0");

    v = fvp_vm_make_bool(&vm, 0);
    CHECK(v.type == (uint8_t)FVP_INT && v.i == 0, "default false is int 0");
    CHECK(fvp_vm_cond_false(&vm, &v) == 1, "default: int 0 makes jmpcond jump");

    v = fvp_vm_make_bool(&vm, 1);
    CHECK(v.type == (uint8_t)FVP_INT && v.i == 1, "default true is int 1");
    CHECK(fvp_vm_cond_false(&vm, &v) == 0, "default: int 1 does not jump");

    /* 未赋值全局（NULL）在默认模式下也是假。 */
    v = fvp_make_null();
    CHECK(fvp_vm_cond_false(&vm, &v) == 1, "default: NULL is false");

    /* ---------------- typed_bool 模式 ---------------- */
    vm.typed_bool = 1;

    /* 第 342 轮修正：假值必须用**原版 type 0**（本站 FVP_NULL）表示。
     * 用 FVP_BOOL(i=0) 会和 fvp_value_truth()（BOOL 恒真）以及 faithful eq
     * 矩阵（本站 BOOL ↔ 原版 type 1 = true）冲突，实测表现为 125 次重复确认框。 */
    v = fvp_vm_make_bool(&vm, 0);
    CHECK(v.type == (uint8_t)FVP_NULL, "typed false is FVP_NULL (exe type 0)");
    CHECK(fvp_vm_cond_false(&vm, &v) == 1,
          "typed: NULL makes jmpcond jump");
    CHECK(fvp_value_truth(&v) == 0, "typed: truth(NULL) == 0");

    v = fvp_vm_make_bool(&vm, 1);
    CHECK(v.type == (uint8_t)FVP_INT && v.i == 1,
          "typed true is int 1 (exe type 1)");
    CHECK(fvp_vm_cond_false(&vm, &v) == 0,
          "typed: true does not jump");
    CHECK(fvp_value_truth(&v) == 1, "typed: truth(true) == 1");

    /* 关键：int 0 在原版里类型是 int(2)，不是 type 0 ⇒ **不算假**。
     * 这正是 0x3AD0F `pushint8 0; jmpcond` 不跳的原因。 */
    v = fvp_make_int(0);
    CHECK(fvp_vm_cond_false(&vm, &v) == 0,
          "typed: int 0 is TRUE (0x3AD0F must fall through)");
    v = fvp_make_int(1);
    CHECK(fvp_vm_cond_false(&vm, &v) == 0, "typed: int 1 is true");
    v = fvp_make_int(-7);
    CHECK(fvp_vm_cond_false(&vm, &v) == 0, "typed: negative int is true");

    /* NULL（pushfalse / 未赋值全局）仍然是假。 */
    v = fvp_make_null();
    CHECK(fvp_vm_cond_false(&vm, &v) == 1, "typed: NULL is false");

    /* float / string 也是真（原版类型 3 / 4，不是 0）。 */
    v = fvp_make_float(0.0);
    CHECK(fvp_vm_cond_false(&vm, &v) == 0, "typed: float 0.0 is true");
    v = fvp_make_str(NULL);
    CHECK(fvp_vm_cond_false(&vm, &v) == 0, "typed: string is true");

    /* ---------------- 与 bool_type 的关系：值表示相同，判假规则一致 -------- */
    vm.typed_bool = 0;
    vm.bool_type = 1;
    v = fvp_vm_make_bool(&vm, 0);
    CHECK(v.type == (uint8_t)FVP_NULL, "bool_type false is NULL too");
    vm.bool_type = 1;
    v = fvp_vm_make_bool(&vm, 1);
    CHECK(v.type == (uint8_t)FVP_INT && v.i == 1, "bool_type true is int 1 too");
    v = fvp_make_int(0);
    CHECK(fvp_vm_cond_false(&vm, &v) == 0,
          "bool_type: int 0 is also true (same jmpcond rule)");

    /* NULL 安全。 */
    v = fvp_make_int(5);
    CHECK(fvp_vm_cond_false(NULL, &v) == 0, "NULL vm (truthy value)");
    v = fvp_make_int(0);
    CHECK(fvp_vm_cond_false(NULL, &v) == 1, "NULL vm falls back to numeric");

    fvp_vm_free(&vm);

    printf("\ntest_typedbool: %d passed, %d failed\n", g_pass, g_fail);
    return g_fail == 0 ? 0 : 1;
}