/* 输入位归一化 / 边沿的单测。
 *
 *   bin/test_inputbits.exe
 *
 * 被测函数（src/vm.c）：
 *   fvp_input_normalize() —— 原版 `0x441680`(Input::Update) 的别名规则：
 *     0x44169E `test $0x90` → 0x4416A2 `or $0x4`   ⇒ bit4|bit7 → bit2
 *     0x4416B1 `test $0x60` → 0x4416B5 `or $0x8`   ⇒ bit5|bit6 → bit3
 *     0x4416BE `cmpb $0,0x338` + 0x4416C7 `andl $0xFFFFFFFD` ⇒ 禁用清 bit1
 *   fvp_input_edges()     —— 原版 `0x4416DA..0x4416E4` 的按下 / 抬起边沿。
 *
 * 位号来源：ref/exe-key-bits.json（22 键盘位 + 2 鼠标位 + 2 派生位 = 26 位）。
 * 本测试钉的是**原版语义**（不是外壳模型），所以断言全部可追到上面的地址。 */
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
            printf("FAIL %s:%d: ", __FILE__, __LINE__);                        \
            printf(__VA_ARGS__);                                              \
            printf("\n");                                                     \
        }                                                                     \
    } while (0)

#define B(n) (1u << (n))

int main(void)
{
    unsigned down = 0xFFFFFFFFu;
    unsigned up = 0xFFFFFFFFu;

    /* ── 1. 恒等 / 空输入 ─────────────────────────────────────────────── */
    CHECK(fvp_input_normalize(0u, 1) == 0u, "empty raw -> empty");
    CHECK(fvp_input_normalize(0u, 0) == 0u, "empty raw -> empty (disabled)");

    /* ── 2. 确认别名：bit4(鼠标左) / bit7(回车) → bit2 ─────────────────── */
    CHECK(fvp_input_normalize(B(FVP_IN_BIT_MOUSE_L), 1) ==
              (B(FVP_IN_BIT_MOUSE_L) | B(FVP_IN_BIT_CONFIRM)),
          "mouse-left also raises confirm");
    CHECK(fvp_input_normalize(B(FVP_IN_BIT_RETURN), 1) ==
              (B(FVP_IN_BIT_RETURN) | B(FVP_IN_BIT_CONFIRM)),
          "return also raises confirm");

    /* ── 3. 取消别名：bit5(鼠标右) / bit6(ESC) → bit3 ─────────────────── */
    CHECK(fvp_input_normalize(B(FVP_IN_BIT_MOUSE_R), 1) ==
              (B(FVP_IN_BIT_MOUSE_R) | B(FVP_IN_BIT_CANCEL)),
          "mouse-right also raises cancel");
    CHECK(fvp_input_normalize(B(FVP_IN_BIT_ESCAPE), 1) ==
              (B(FVP_IN_BIT_ESCAPE) | B(FVP_IN_BIT_CANCEL)),
          "escape also raises cancel");

    /* ── 4. 两族同时按下 ──────────────────────────────────────────────── */
    CHECK(fvp_input_normalize(B(FVP_IN_BIT_MOUSE_L) | B(FVP_IN_BIT_MOUSE_R), 1) ==
              (B(FVP_IN_BIT_MOUSE_L) | B(FVP_IN_BIT_MOUSE_R) |
               B(FVP_IN_BIT_CONFIRM) | B(FVP_IN_BIT_CANCEL)),
          "both mouse buttons -> confirm + cancel");

    /* ── 5. 派生位本身不再派生（bit2/bit3 不触发别名） ────────────────── */
    CHECK(fvp_input_normalize(B(FVP_IN_BIT_CONFIRM), 1) == B(FVP_IN_BIT_CONFIRM),
          "confirm bit alone stays alone");
    CHECK(fvp_input_normalize(B(FVP_IN_BIT_CANCEL), 1) == B(FVP_IN_BIT_CANCEL),
          "cancel bit alone stays alone");

    /* ── 6. 0x338 门槛：禁用时清 bit1(CTRL)，别名不受影响 ─────────────── */
    CHECK(fvp_input_normalize(B(FVP_IN_BIT_CTRL), 1) == B(FVP_IN_BIT_CTRL),
          "ctrl survives while input is enabled");
    CHECK(fvp_input_normalize(B(FVP_IN_BIT_CTRL), 0) == 0u,
          "ctrl is cleared while input is disabled");
    CHECK(fvp_input_normalize(B(FVP_IN_BIT_CTRL) | B(FVP_IN_BIT_MOUSE_L), 0) ==
              (B(FVP_IN_BIT_MOUSE_L) | B(FVP_IN_BIT_CONFIRM)),
          "disabling input still keeps the confirm alias");

    /* ── 7. 与别名无关的位原样保留（含最高位 TAB = bit25） ────────────── */
    CHECK(fvp_input_normalize(B(FVP_IN_BIT_SHIFT), 1) == B(FVP_IN_BIT_SHIFT),
          "shift passes through");
    CHECK(fvp_input_normalize(B(FVP_IN_BIT_SPACE), 1) == B(FVP_IN_BIT_SPACE),
          "space passes through");
    CHECK(fvp_input_normalize(B(25), 1) == B(25), "tab (bit25) passes through");
    CHECK(fvp_input_normalize(B(FVP_IN_BIT_UP) | B(FVP_IN_BIT_DOWN), 1) ==
              (B(FVP_IN_BIT_UP) | B(FVP_IN_BIT_DOWN)),
          "up/down pass through");

    /* ── 8. 幂等：归一化两次与一次相同 ─────────────────────────────────── */
    {
        unsigned raw = B(FVP_IN_BIT_MOUSE_L) | B(FVP_IN_BIT_ESCAPE) |
                       B(FVP_IN_BIT_SPACE);
        unsigned once = fvp_input_normalize(raw, 1);
        unsigned twice = fvp_input_normalize(once, 1);

        CHECK(once == twice, "normalize is idempotent (0x%x vs 0x%x)", once, twice);
        CHECK(once == (B(FVP_IN_BIT_MOUSE_L) | B(FVP_IN_BIT_ESCAPE) |
                       B(FVP_IN_BIT_SPACE) | B(FVP_IN_BIT_CONFIRM) |
                       B(FVP_IN_BIT_CANCEL)),
              "mixed raw -> expected normalized mask");
    }

    /* ── 9. 边沿：0x4416DA..0x4416E4 ──────────────────────────────────── */
    fvp_input_edges(0u, B(FVP_IN_BIT_CONFIRM), &down, &up);
    CHECK(down == B(FVP_IN_BIT_CONFIRM), "press edge (0x%x)", down);
    CHECK(up == 0u, "no release edge on press");

    fvp_input_edges(B(FVP_IN_BIT_CONFIRM), 0u, &down, &up);
    CHECK(down == 0u, "no press edge on release");
    CHECK(up == B(FVP_IN_BIT_CONFIRM), "release edge (0x%x)", up);

    fvp_input_edges(B(FVP_IN_BIT_CONFIRM), B(FVP_IN_BIT_CONFIRM), &down, &up);
    CHECK(down == 0u && up == 0u, "holding still gives no edge");

    /* 按住 bit4 期间 bit2 也一直在（归一化结果），松开时两者一起抬起 */
    fvp_input_edges(B(FVP_IN_BIT_CONFIRM), B(FVP_IN_BIT_MOUSE_L), &down, &up);
    CHECK(down == B(FVP_IN_BIT_MOUSE_L), "mouse-left replaces confirm in down");
    CHECK(up == B(FVP_IN_BIT_CONFIRM), "confirm released together");

    /* NULL 安全 */
    fvp_input_edges(0u, B(FVP_IN_BIT_MOUSE_L), NULL, NULL);
    g_pass += 1;

    printf("%s: %d passed, %d failed\n", g_fail == 0 ? "PASS" : "FAIL", g_pass,
           g_fail);
    return g_fail == 0 ? 0 : 1;
}