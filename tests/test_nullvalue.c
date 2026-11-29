/* 值模型的 null / type-0 语义（原版 Variant type 0）单元测试。
 *
 *   bin/test_nullvalue.exe
 *
 * 背景：原版的值是一个 8 字节 Variant `{i32 type, i32 value}`，
 *   type 0 = false/null/「可选参数省略」（pushfalse，0x444940 写 type=0），
 *   type 1 = true，type 2 = int，type 3 = float，type 4/5/6 = 字符串三种形态。
 * 本站以前把 pushfalse 压成 int 0，于是 LipAnim 的「只停」分支、
 * LipSync 的 on=0、ControlMask / CursorShow 的 null 分支全都不可达。
 * 现在 pushfalse 压 FVP_NULL，同时保持它在数值/字符串上下文里与 int 0 等价——
 * 后者是硬要求：冻结基准 ref/ref-900k.txt 是 Python 参考实现产出的，
 * 那份实现里 pushfalse 就是 0，脚本里高频的 `syscall; pushtemp; pushfalse; eq`
 * 一旦改变结果，900k 步基准立刻崩。
 *
 * 覆盖：
 *   1. fvp_make_null / fvp_value_is_null / truth
 *   2. eq / cmp / to_str 与 int 0 等价（这是基准不变的根据）
 *   3. LipSync(39)：第二参数 null → on=0，其它 → on=1
 *   4. LipAnim(38)：arg2 null → 「只停」分支，不写 mode/arg
 *   5. ControlMask(8)：参数 null → control_mask=1
 *   6. CursorShow：参数 null → 0
 *   7. 端到端：opcode 0x09(pushfalse) 真的压出 FVP_NULL（跑一个最小 .hcb）
 */
#include <stdio.h>
#include <string.h>

#include "../src/hcb.h"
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

/* 最小 .hcb：u32 script_len | code | u32 main_start。
 * 只有一条指令 0x08(pushfalse)，于是 script_len = 5、main_start = 4。
 *
 * 注意：早先这份用例把 0x08/0x09 **写反了**（0x09 当 pushfalse）。
 * 原版字节省：0x444940（op 0x08）只写类型 0，0x444960（op 0x09）只写类型 1，
 * 所以 0x08 = false/null、0x09 = true。2026-11-27 第 326 轮按字节改正。 */
static const unsigned char kPushFalseHcb[9] = {
    0x05, 0x00, 0x00, 0x00, /* script_len = 5 */
    0x08,                   /* pushfalse（0x444940 写 type 0） */
    0x04, 0x00, 0x00, 0x00  /* main_start = 4 */
};

/* 最小 .hcb #2：pushint8 0 ; jmpcond 13 ; pushint8 1 ; ret
 *   offset 4 : 0c 00            pushint8 0        (size 2) → 6
 *   offset 6 : 07 <u32=13>      jmpcond 13        (size 5) → 11
 *   offset 11: 0c 01            pushint8 1        (size 2) → 13
 *   offset 13: 04               ret
 * script_len = 14，main_start = 4。
 *
 * 跳转目标 13 与顺序执行位置 11 **不同**，所以跑两步后的 pc 就能分辨语义：
 *   bool_type = 0（默认，数值真假）：int 0 是假 → 跳到 13 → pc = 13
 *   bool_type = 1（原版类型真假）：int 0 的 type 是 2 ≠ 0 → **不跳** → pc = 11
 */
static const unsigned char kJmpIntZeroHcb[18] = {
    0x0e, 0x00, 0x00, 0x00,             /* script_len = 14 */
    0x0c, 0x00,                         /* pushint8 0 */
    0x07, 0x0d, 0x00, 0x00, 0x00,       /* jmpcond 13 */
    0x0c, 0x01,                         /* pushint8 1 */
    0x04,                               /* ret */
    0x04, 0x00, 0x00, 0x00              /* main_start = 4 */
};

/* 最小 .hcb #4：pushint8 0 ; pushfalse(0x08) ; eq ; ret
 *   offset 4 : 0c 00   pushint8 0   → 6
 *   offset 6 : 09      pushfalse    → 7
 *   offset 7 : 22      eq           → 8
 *   offset 8 : 04      ret
 * script_len = 9，main_start = 4。
 *
 * 这是脚本里最高频的 `syscall; pushtemp; pushfalse; eq` 的骨架（把返回值换成常量）。
 * 默认模型把 null 当 int 0 比 → eq(0, 0) = 真（int 1）；
 * 忠实模型按 7×7 表：(int, null) = 索引 14 → 默认项 0x444f50 返回 0 → 假（FVP_NULL）。
 */
static const unsigned char kEqIntNullHcb[13] = {
    0x09, 0x00, 0x00, 0x00,             /* script_len = 9 */
    0x0c, 0x00,                         /* pushint8 0 */
    0x08,                               /* pushfalse（0x444940 写 type 0） */
    0x22,                               /* eq */
    0x04,                               /* ret */
    0x04, 0x00, 0x00, 0x00              /* main_start = 4 */
};
 /* 最小 .hcb #3：pushfalse(0x08) ; jmpcond 12 ; pushint8 1 ; ret
 *   offset 4 : 09               pushfalse        (size 1) → 5
 *   offset 5 : 07 <u32=12>      jmpcond 12        (size 5) → 10
 *   offset 10: 0c 01            pushint8 1        (size 2) → 12
 *   offset 12: 04               ret
 * script_len = 13，main_start = 4。两种语义下 pushfalse（type 0）都算假 → 都跳到 12。
 */
static const unsigned char kJmpNullHcb[17] = {
    0x0d, 0x00, 0x00, 0x00,             /* script_len = 13 */
    0x08,                               /* pushfalse（0x444940 写 type 0） */
    0x07, 0x0c, 0x00, 0x00, 0x00,       /* jmpcond 12 */
    0x0c, 0x01,                         /* pushint8 1 */
    0x04,                               /* ret */
    0x04, 0x00, 0x00, 0x00              /* main_start = 4 */
};

/* 最小 .hcb #5：pushint8 1 ; pushfalse(0x08) ; le(0x25) ; ret
 *   offset 4 : 0c 01   pushint8 1   → 6
 *   offset 6 : 09      pushfalse    → 7
 *   offset 7 : 25      le           → 8
 *   offset 8 : 04      ret
 * script_len = 9，main_start = 4。
 *
 * 0x25 在原版里是 **表 A + sete**，即 `!(a < b)`；而表外组合（int vs null）
 * 比较器返回 0 → sete 得 1 → **真**。我们的默认模型按数值比较（null 当 0）
 * 得 `1 <= 0` = 假。这就是"忠实模式下 0x25 其实是 a >= b"的直接体现。
 */
static const unsigned char kLeIntNullHcb[13] = {
    0x09, 0x00, 0x00, 0x00,             /* script_len = 9 */
    0x0c, 0x01,                         /* pushint8 1 */
    0x08,                               /* pushfalse（0x444940 写 type 0） */
    0x25,                               /* le (表 A + sete) */
    0x04,                               /* ret */
    0x04, 0x00, 0x00, 0x00              /* main_start = 4 */
};

static int write_file(const char *path, const unsigned char *data, size_t len)
{
    FILE *f = fopen(path, "wb");
    size_t n;

    if (f == NULL) {
        return 0;
    }
    n = fwrite(data, 1, len, f);
    fclose(f);
    return n == len;
}

static void test_null_value(void)
{
    FvpValue nul = fvp_make_null();
    FvpValue zero = fvp_make_int(0);
    FvpValue one = fvp_make_int(1);
    FvpValue fz = fvp_make_float(0.0);
    FvpValue f5 = fvp_make_float(5.0);
    FvpArena arena;
    FvpStr *s;
    int ok = 0;

    /* --- 1. 类型与判定 --- */
    CHECK(nul.type == (uint8_t)FVP_NULL, "null type=%u", (unsigned)nul.type);
    CHECK(fvp_value_is_null(&nul) == 1, "is_null(null)");
    CHECK(fvp_value_is_null(&zero) == 0, "is_null(int 0)");
    CHECK(fvp_value_is_null(&fz) == 0, "is_null(float 0)");
    CHECK(fvp_value_is_null(NULL) == 0, "is_null(NULL ptr)");
    CHECK(nul.i == 0 && nul.f == 0.0 && nul.str == NULL,
          "null payload zeroed");

    /* --- 2. truthiness：null 为假（与原版 type 0 一致） --- */
    CHECK(fvp_value_truth(&nul) == 0, "truth(null)");
    CHECK(fvp_value_truth(&zero) == 0, "truth(int 0)");
    CHECK(fvp_value_truth(&one) == 1, "truth(int 1)");

    /* --- 3. eq：与 int 0 等价（冻结基准的根据） --- */
    CHECK(fvp_value_eq(&nul, &zero) == 1, "null == int 0");
    CHECK(fvp_value_eq(&zero, &nul) == 1, "int 0 == null");
    CHECK(fvp_value_eq(&nul, &one) == 0, "null == int 1");
    CHECK(fvp_value_eq(&nul, &fz) == 1, "null == float 0.0");
    CHECK(fvp_value_eq(&nul, &f5) == 0, "null == float 5.0");
    CHECK(fvp_value_eq(&nul, &nul) == 1, "null == null");

    /* --- 4. cmp：同样按 0 参与比较 --- */
    CHECK(fvp_value_cmp(&nul, &zero, &ok) == 0 && ok == 1, "cmp(null,0)");
    CHECK(fvp_value_cmp(&nul, &one, &ok) == -1 && ok == 1, "cmp(null,1)");
    CHECK(fvp_value_cmp(&one, &nul, &ok) == 1 && ok == 1, "cmp(1,null)");

    /* --- 5. to_str：与 int 0 一致（脚本把值贴进文本时基准不变） --- */
    fvp_arena_init(&arena);
    s = fvp_value_to_str(&arena, &nul);
    CHECK(s != NULL && s->len == 1 && s->data[0] == '0',
          "to_str(null)='%s'", s != NULL ? s->data : "(null)");
    s = fvp_value_to_str(&arena, &zero);
    CHECK(s != NULL && s->len == 1 && s->data[0] == '0', "to_str(int 0)");
    fvp_arena_free(&arena);
}

static void test_lip_and_control(void)
{
    FvpVM vm;
    FvpValue nul = fvp_make_null();
    FvpValue id = fvp_make_int(7);
    FvpValue one = fvp_make_int(1);
    FvpValue zero = fvp_make_int(0);
    FvpValue args[8];
    FvpValue floatv = fvp_make_float(1.0);

    fvp_vm_init(&vm, NULL, 1);

    /* --- 6. LipSync(39)：只看第二参数是不是 null --- */
    CHECK(fvp_vm_lip_sync(&vm, &id, &nul) == 1, "lipsync(null) accepted");
    CHECK(vm.lip_sync_on == 0, "lipsync(null) -> on=0 (stop), got %d",
          vm.lip_sync_on);
    CHECK(vm.lip_sync_id == 7, "lipsync id");
    CHECK(fvp_vm_lip_sync(&vm, &id, &one) == 1, "lipsync(1) accepted");
    CHECK(vm.lip_sync_on == 1, "lipsync(1) -> on=1");
    CHECK(fvp_vm_lip_sync(&vm, &id, &zero) == 1, "lipsync(int 0) accepted");
    CHECK(vm.lip_sync_on == 1, "lipsync(int 0) -> on=1 (only null means stop)");
    CHECK(fvp_vm_lip_sync(&vm, &id, &floatv) == 1, "lipsync(float) accepted");
    CHECK(vm.lip_sync_on == 1, "lipsync(float) -> on=1");
    CHECK(fvp_vm_lip_sync(&vm, &id, NULL) == 1, "lipsync(NULL arg) accepted");
    CHECK(vm.lip_sync_on == 0, "lipsync(NULL arg) -> on=0");
    CHECK(fvp_vm_lip_sync(&vm, &zero, &one) == 0, "lipsync bad id 0");
    CHECK(fvp_vm_lip_sync(NULL, &id, &one) == 0, "lipsync NULL vm");

    /* --- 7. LipAnim(38)：arg2 null → 只停 --- */
    vm.lip_anim_arg[1] = -1; /* 脏值，确认"只停"分支不写它 */
    args[0] = id;
    args[1] = nul;
    CHECK(fvp_vm_lip_anim(&vm, args, 2) == 1, "lipanim(id,null) accepted");
    CHECK(vm.lip_anim_stop_calls == 1, "lipanim stop count=%llu",
          (unsigned long long)vm.lip_anim_stop_calls);
    CHECK(vm.lip_anim_calls == 1, "lipanim call count");
    CHECK(vm.lip_anim_id == 7, "lipanim stop keeps id");
    CHECK(vm.lip_anim_arg[1] == -1, "lipanim stop does not write mode");

    /* 正常启动：6 个必填参数 */
    args[0] = id;
    args[1] = fvp_make_int(2);
    args[2] = fvp_make_int(3);
    args[3] = fvp_make_int(100);
    args[4] = fvp_make_int(4);
    args[5] = fvp_make_int(200);
    CHECK(fvp_vm_lip_anim(&vm, args, 6) == 1, "lipanim normal accepted");
    CHECK(vm.lip_anim_calls == 2, "lipanim calls=%llu",
          (unsigned long long)vm.lip_anim_calls);
    CHECK(vm.lip_anim_stop_calls == 1, "lipanim stop stays 1");
    CHECK(vm.lip_anim_mode == 2, "lipanim mode=%d", vm.lip_anim_mode);
    CHECK(vm.lip_anim_arg[5] == 200, "lipanim arg6=%d", vm.lip_anim_arg[5]);

    /* 参数不合法：整条丢弃，且不影响已有计数 */
    args[0] = zero; /* arg1 必须 1..0xFFF */
    args[1] = nul;
    CHECK(fvp_vm_lip_anim(&vm, args, 6) == 0, "lipanim bad id rejected");
    CHECK(vm.lip_anim_stop_calls == 1, "rejected call does not count");
    args[0] = id;
    args[1] = fvp_make_int(9); /* arg2 必须 0..3 */
    CHECK(fvp_vm_lip_anim(&vm, args, 6) == 0, "lipanim bad mode rejected");

    /* --- 8. ControlMask(8)：参数是 null → engine+0x458 = 1 --- */
    vm.control_mask = 9u; /* 脏值 */
    fvp_vm_control_mask(&vm, &nul);
    CHECK(vm.control_mask == 1u, "control_mask(null)=%u",
          (unsigned)vm.control_mask);
    CHECK(vm.control_mask_type == (unsigned char)FVP_NULL, "control mask type");
    fvp_vm_control_mask(&vm, &zero);
    CHECK(vm.control_mask == 0u, "control_mask(int 0)=%u",
          (unsigned)vm.control_mask);
    fvp_vm_control_mask(&vm, &one);
    CHECK(vm.control_mask == 0u, "control_mask(int 1)=0");
    CHECK(vm.control_calls[0] == 3u, "control_calls=%llu",
          (unsigned long long)vm.control_calls[0]);

    /* --- 9. CursorShow：参数是 null → 0（隐藏），其它 → 1 --- */
    CHECK(fvp_vm_cursor_show(&vm, &nul) == 1, "cursorshow(null) accepted");
    CHECK(vm.cursor_show == 0u, "cursorshow(null)=0");
    CHECK(fvp_vm_cursor_show(&vm, &one) == 1, "cursorshow(1) accepted");
    CHECK(vm.cursor_show == 1u, "cursorshow(1)=1");
    CHECK(fvp_vm_cursor_show(&vm, &zero) == 1, "cursorshow(0) accepted");
    CHECK(vm.cursor_show == 1u, "cursorshow(int 0)=1 (non-null)");
    CHECK(fvp_vm_cursor_show(NULL, &one) == 0, "cursorshow NULL vm");

    fvp_vm_free(&vm);
}

static void test_pushfalse_opcode(void)
{
    const char *path = "bin/_nullvalue_pushfalse.hcb";
    FvpHcb hcb;
    FvpVM vm;
    char err[256];

    CHECK(write_file(path, kPushFalseHcb, sizeof(kPushFalseHcb)) == 1,
          "write minimal hcb");
    if (!fvp_hcb_load(&hcb, path, FVP_ENC_CP932, err, sizeof(err))) {
        CHECK(0, "load minimal hcb: %s", err);
        remove(path);
        return;
    }
    CHECK(hcb.ninstr == 1, "one instruction decoded (got %u)",
          (unsigned)hcb.ninstr);
    CHECK(hcb.main_start == 4u, "main_start=%u", (unsigned)hcb.main_start);

    fvp_vm_init(&vm, &hcb, 1);
    fvp_vm_start(&vm);
    (void)fvp_vm_run(&vm, 1);

    CHECK(vm.cur != NULL, "thread exists after one step");
    if (vm.cur != NULL) {
        CHECK(vm.cur->sp == 1, "sp=%d after pushfalse", (int)vm.cur->sp);
        if (vm.cur->sp == 1) {
            FvpValue top = vm.cur->stack[0];

            CHECK(top.type == (uint8_t)FVP_NULL,
                  "pushfalse pushes FVP_NULL (type=%u)", (unsigned)top.type);
            CHECK(fvp_value_is_null(&top) == 1, "pushed value is null");
            CHECK(fvp_value_eq(&top, &(FvpValue){ .type = (uint8_t)FVP_INT,
                                                  .i = 0, .f = 0.0,
                                                  .str = NULL }) == 1,
                  "pushed null == int 0");
        }
    }

    fvp_vm_free(&vm);
    fvp_hcb_free(&hcb);
    remove(path);
}

/* 10. 实验开关 bool_type：jmpcond 只认 type==0 为假（原版 handler 0x445a30）。
 *
 * 默认关（数值真假）时 int 0 是假 → 跳；打开后 int 0 的 type 是 2 → 不跳。
 * 这组断言把两种语义的差别钉死，避免以后改回数值真假却没人发现。 */
static void test_bool_type_jmpcond(void)
{
    const char *path = "bin/_nullvalue_jmpint0.hcb";
    FvpHcb hcb;
    FvpVM vm;
    char err[256];
    uint32_t pc_off = 0;
    uint32_t pc_on = 0;

    CHECK(write_file(path, kJmpIntZeroHcb, sizeof(kJmpIntZeroHcb)) == 1,
          "write jmpcond hcb");
    if (!fvp_hcb_load(&hcb, path, FVP_ENC_CP932, err, sizeof(err))) {
        CHECK(0, "load jmpcond hcb: %s", err);
        remove(path);
        return;
    }
    CHECK(hcb.ninstr == 4, "four instructions decoded (got %u)",
          (unsigned)hcb.ninstr);

    /* --- 默认（数值真假）：pushint8 0 → 假 → 跳到 13 --- */
    fvp_vm_init(&vm, &hcb, 1);
    fvp_vm_start(&vm);
    (void)fvp_vm_run(&vm, 2);
    if (vm.cur != NULL) {
        pc_off = vm.cur->pc;
    }
    CHECK(pc_off == 13u, "numeric truth: int 0 jumps, pc=%u (want 13)",
          (unsigned)pc_off);
    fvp_vm_free(&vm);

    /* --- bool_type = 1（原版类型真假）：type 2 ≠ 0 → 不跳 → pc = 11 --- */
    fvp_vm_init(&vm, &hcb, 1);
    vm.bool_type = 1;
    fvp_vm_start(&vm);
    (void)fvp_vm_run(&vm, 2);
    if (vm.cur != NULL) {
        pc_on = vm.cur->pc;
    }
    CHECK(pc_on == 11u, "type truth: int 0 does NOT jump, pc=%u (want 11)",
          (unsigned)pc_on);
    fvp_vm_free(&vm);
    fvp_hcb_free(&hcb);
    remove(path);

    /* pushfalse 压的是 FVP_NULL（type 0）：两种语义下都跳到 12 */
    {
        uint32_t pc[2] = { 0, 0 };
        int mode;

        CHECK(write_file(path, kJmpNullHcb, sizeof(kJmpNullHcb)) == 1,
              "write null-jmp hcb");
        if (!fvp_hcb_load(&hcb, path, FVP_ENC_CP932, err, sizeof(err))) {
            CHECK(0, "load null-jmp hcb: %s", err);
            remove(path);
            return;
        }
        CHECK(hcb.ninstr == 4, "null-jmp: 4 instructions (got %u)",
              (unsigned)hcb.ninstr);
        for (mode = 0; mode <= 1; ++mode) {
            fvp_vm_init(&vm, &hcb, 1);
            vm.bool_type = mode;
            fvp_vm_start(&vm);
            (void)fvp_vm_run(&vm, 2);
            if (vm.cur != NULL) {
                pc[mode] = vm.cur->pc;
            }
            CHECK(pc[mode] == 12u,
                  "pushfalse jumps in bool_type=%d (pc=%u, want 12)", mode,
                  (unsigned)pc[mode]);
            fvp_vm_free(&vm);
        }
        fvp_hcb_free(&hcb);
        remove(path);
    }

    /* eq(int 0, null)：**两种语义现在都判假**。
     *
     * 第 330 轮起默认模型也补上了 eq 表 C 的 null 行/列：表 C 里 (0,0) 是
     * "恒返回 1"的谓词，而 (0,1)..(0,6) 与 (1,0)..(6,0) 全部未覆盖 → 落默认
     * helper 0x444F50 = 恒 0 = 假。以前默认模型把 null 当数值 0 比，`eq(0,null)`
     * 因此为真，正文模板 `0x3A22B` 的模式位判据就多追加一个「」」。 */
    {
        const char *p2 = "bin/_nullvalue_eqintnull.hcb";
        FvpValue top_off = fvp_make_int(-1);
        FvpValue top_on = fvp_make_int(-1);

        CHECK(write_file(p2, kEqIntNullHcb, sizeof(kEqIntNullHcb)) == 1,
              "write eq hcb");
        if (!fvp_hcb_load(&hcb, p2, FVP_ENC_CP932, err, sizeof(err))) {
            CHECK(0, "load eq hcb: %s", err);
            remove(p2);
            return;
        }
        fvp_vm_init(&vm, &hcb, 1);
        fvp_vm_start(&vm);
        (void)fvp_vm_run(&vm, 3);
        if (vm.cur != NULL && vm.cur->sp == 1) {
            top_off = vm.cur->stack[0];
        }
        CHECK(fvp_value_truth(&top_off) == 0,
              "numeric eq(0, null) is false (type=%u)",
              (unsigned)top_off.type);
        fvp_vm_free(&vm);

        fvp_vm_init(&vm, &hcb, 1);
        vm.bool_type = 1;
        fvp_vm_start(&vm);
        (void)fvp_vm_run(&vm, 3);
        if (vm.cur != NULL && vm.cur->sp == 1) {
            top_on = vm.cur->stack[0];
        }
        CHECK(top_on.type == (uint8_t)FVP_NULL,
              "faithful eq(int, null) is false/FVP_NULL (type=%u)",
              (unsigned)top_on.type);
        fvp_vm_free(&vm);
        fvp_hcb_free(&hcb);
        remove(p2);
    }

    /* le(1, null)：默认模型（按数值）假；忠实模型（表 A + sete）真 */
    {
        const char *p3 = "bin/_nullvalue_leintnull.hcb";
        int v_off = -1;
        int v_on = -1;

        CHECK(write_file(p3, kLeIntNullHcb, sizeof(kLeIntNullHcb)) == 1,
              "write le hcb");
        if (!fvp_hcb_load(&hcb, p3, FVP_ENC_CP932, err, sizeof(err))) {
            CHECK(0, "load le hcb: %s", err);
            remove(p3);
            return;
        }
        fvp_vm_init(&vm, &hcb, 1);
        fvp_vm_start(&vm);
        (void)fvp_vm_run(&vm, 3);
        if (vm.cur != NULL && vm.cur->sp == 1) {
            v_off = (int)vm.cur->stack[0].i;
        }
        CHECK(v_off == 0, "numeric le(1, null) is false (got %d)", v_off);
        fvp_vm_free(&vm);

        fvp_vm_init(&vm, &hcb, 1);
        vm.bool_type = 1;
        fvp_vm_start(&vm);
        (void)fvp_vm_run(&vm, 3);
        if (vm.cur != NULL && vm.cur->sp == 1) {
            v_on = (int)vm.cur->stack[0].i;
        }
        CHECK(v_on == 1, "faithful le(1, null) is true (got %d)", v_on);
        fvp_vm_free(&vm);
        fvp_hcb_free(&hcb);
        remove(p3);
    }
}

/* 最小 .hcb #0b：pushint8 0 ; jmpcond 13 ; pushint8 1 ; ret（同上注释） */

/* 11. pushtrue（opcode **0x09**，原版 0x444960）压的是 Variant type 1，不是 int 1。
 *
 * 为什么必须区分：原版 0x444960 只写类型字节 0x1；各 PrimSet* / Motion* handler
 * 只对 Variant type 2（int）写字段，所以脚本里的 `true` 是"这一维不改"的哨兵。
 * 我们以前压 int 1 → `PrimSetXY(551, true, y)` 把 x 写成 1，正文窗口跑到 (1,1)
 * （用户报的"正文位置不对"根因）。数值语义必须与 int 1 等价，否则比较/算术全变。 */
static const unsigned char kPushTrueHcb[9] = {
    0x05, 0x00, 0x00, 0x00, /* script_len = 5 */
    0x09,                   /* pushtrue（0x444960 写 type 1） */
    0x04, 0x00, 0x00, 0x00  /* main_start = 4 */
};

static void test_pushtrue_opcode(void)
{
    const char *path = "bin/_nullvalue_pushtrue.hcb";
    FvpHcb hcb;
    FvpVM vm;
    char err[256];

    CHECK(write_file(path, kPushTrueHcb, sizeof(kPushTrueHcb)) == 1,
          "write pushtrue hcb");
    if (!fvp_hcb_load(&hcb, path, FVP_ENC_CP932, err, sizeof(err))) {
        CHECK(0, "load pushtrue hcb: %s", err);
        remove(path);
        return;
    }

    fvp_vm_init(&vm, &hcb, 1);
    fvp_vm_start(&vm);
    (void)fvp_vm_run(&vm, 1);

    CHECK(vm.cur != NULL, "thread exists after pushtrue");
    if (vm.cur != NULL && vm.cur->sp == 1) {
        FvpValue top = vm.cur->stack[0];
        FvpValue one = fvp_make_int(1);
        FvpValue onef = fvp_make_float(1.0);
        FvpValue two = fvp_make_int(2);

        CHECK(top.type == (uint8_t)FVP_BOOL,
              "pushtrue pushes FVP_BOOL (type=%u)", (unsigned)top.type);
        CHECK(top.type != (uint8_t)FVP_INT,
              "pushtrue does NOT push an int (type=%u)", (unsigned)top.type);
        CHECK(fvp_value_is_bool(&top) == 1, "pushed value is bool");
        CHECK(fvp_value_is_null(&top) == 0, "pushed value is not null");
        CHECK(fvp_value_truth(&top) == 1, "bool is truthy");
        /* 数值语义与 int 1 完全等价（这是冻结基线不动的根据） */
        CHECK(fvp_value_eq(&top, &one) == 1, "bool == int 1");
        CHECK(fvp_value_eq(&one, &top) == 1, "int 1 == bool");
        CHECK(fvp_value_eq(&top, &onef) == 1, "bool == float 1.0");
        CHECK(fvp_value_eq(&top, &two) == 0, "bool != int 2");
        CHECK(fvp_value_truth(&top) == fvp_value_truth(&one),
              "same truthiness as int 1");
    } else {
        CHECK(0, "sp=%d after pushtrue", vm.cur ? (int)vm.cur->sp : -1);
    }

    fvp_vm_free(&vm);
    fvp_hcb_free(&hcb);
    remove(path);
}

int main(void)
{
    test_null_value();
    test_lip_and_control();
    test_pushfalse_opcode();
    test_pushtrue_opcode();
    test_bool_type_jmpcond();

    printf("test_nullvalue: %d passed, %d failed\n", g_pass, g_fail);
    return g_fail == 0 ? 0 : 1;
}