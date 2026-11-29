/* fuzz_selftest.c -- proves the fuzz allocator really detects overflows.
 *
 * Deliberately writes one byte past a heap block:
 *
 *   guard build  (-DFUZZ_ALLOC_GUARD)  the byte lands in the PAGE_NOACCESS
 *                guard page, so the process dies with an access violation
 *                (run_all treats a non-zero exit as "detected").
 *   canary build the byte lands in the 16-byte 0xA5 trailer, so free()
 *                reports "heap write past end" and exits 72.
 *
 * If the allocator were a no-op (plain libc malloc) this program would simply
 * exit 0 -- which is exactly what the self-test is there to rule out.
 */
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#if defined(_WIN32) && defined(FUZZ_ALLOC_GUARD)
#include <windows.h>

/* 2026-11-29 第 335 轮：这个自检**故意**踩 guard 页。Windows 默认会在访问违例
 * 后弹一个"应用程序错误"模态框（"该内存不能为 written"），进程就挂在那里等人
 * 点确定 —— run_all 的 allocator-selfcheck 因此超时、甚至看起来像"宿主没送达
 * 违例"。用户在桌面上也看到过这个框。
 *
 * 修法：进入自检前关掉系统错误框，并装一个顶层异常过滤器，直接把进程以 71
 * 结束（与 harness 约定的"检测到越界"退出码一致）。这样它一定在毫秒级死掉，
 * 既不会弹框，也不会让 fuzz_hcb 的 selftest 阶段超时。 */
static LONG WINAPI fvp_selftest_on_fault(EXCEPTION_POINTERS *e)
{
    (void)e;
    TerminateProcess(GetCurrentProcess(), 71);
    return EXCEPTION_EXECUTE_HANDLER;
}
#endif

#include "fuzz_alloc.h"

int main(void)
{
    unsigned char *p;

#if defined(_WIN32) && defined(FUZZ_ALLOC_GUARD)
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX |
                 SEM_NOOPENFILEERRORBOX);
    SetUnhandledExceptionFilter(fvp_selftest_on_fault);
#endif
    p = (unsigned char *)malloc(32);
    if (p == NULL) {
        fprintf(stderr, "selftest: malloc failed\n");
        return 2;
    }
    memset(p, 0x41, 32);
    fprintf(stderr, "selftest: writing 1 byte past a 32-byte block\n");
    fflush(stderr);
    p[32] = 0x42; /* the fault this self-test is supposed to trigger */
    free(p);
    printf("SELFTEST NOT DETECTED\n");
    return 0;
}