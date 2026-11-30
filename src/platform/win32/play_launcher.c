/* play_launcher.c -- 验收用启动器：双击就能玩，不用记命令行/环境变量。
 *
 * 为什么单独一个 exe：`bin/fvp.exe` 是引擎外壳，正文的 HD 字号要靠环境变量
 * `FVP_TEXT_HD_SCALE`（五彩斑斓 1.875,1.6875 / 星空 2.4,1.8）显式打开，而双击
 * 方式没法带环境变量。这个启动器把"读配置 → 设环境变量 → 拉起引擎"包起来，
 * 让验收变成"双击一个 exe"。
 *
 * 查找规则（全部相对**启动器自己所在目录**）：
 *   配置：<同名>.ini（例如 play-iroseka.exe 读 play-iroseka.ini），
 *         也可以用第一个参数显式指定：play.exe my.ini
 *   引擎：先找同目录的 fvp.exe，再找同目录 bin\fvp.exe，再找 ..\bin\fvp.exe
 *
 * ini 格式（每行 key=value，# 开头是注释）：
 *   game=C:\...\五彩斑斓的世界HD     游戏目录
 *   script=iroseka.hcb               脚本名（相对游戏目录）
 *   scale=1.875,1.6875               逻辑→HD 因子（留空 = 不设该环境变量）
 *   args=--title-menu                追加给引擎的参数
 *
 * 构建（Makefile 的 play 目标）：
 *   mingw32-make -f Makefile play      -> bin/fvp-play.exe
 */
#include <windows.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

#define KEY_MAX 1024
#define PATH_MAX_W 32768

typedef struct PlayCfg {
    wchar_t engine[KEY_MAX];  /* 可选：显式指定 fvp.exe（桌面快捷方式用） */
    wchar_t game[KEY_MAX];
    wchar_t script[KEY_MAX];
    wchar_t scale[KEY_MAX];
    wchar_t args[KEY_MAX];
} PlayCfg;

static void trim_eol(char *s)
{
    size_t n = strlen(s);

    while (n > 0 && (s[n - 1] == '\n' || s[n - 1] == '\r' ||
                     s[n - 1] == ' ' || s[n - 1] == '\t')) {
        s[--n] = '\0';
    }
}

static void utf8_to_w(const char *src, wchar_t *dst, int cap)
{
    int n = MultiByteToWideChar(CP_UTF8, 0, src, -1, dst, cap);

    if (n <= 0) {
        MultiByteToWideChar(CP_ACP, 0, src, -1, dst, cap);
    }
    dst[cap - 1] = L'\0';
}

/* 读 ini：GBK 或 UTF-8 都试（记事本/我们的脚本都可能写这两种）。 */
static int load_cfg(const wchar_t *ini, PlayCfg *cfg)
{
    FILE *fp;
    char line[2048];
    int got = 0;

    memset(cfg, 0, sizeof *cfg);
    fp = _wfopen(ini, L"rb");
    if (fp == NULL) {
        return 0;
    }
    while (fgets(line, sizeof line, fp) != NULL) {
        char *eq;
        char *key;
        char *val;

        trim_eol(line);
        if (line[0] == '\0' || line[0] == '#') {
            continue;
        }
        eq = strchr(line, '=');
        if (eq == NULL) {
            continue;
        }
        *eq = '\0';
        key = line;
        val = eq + 1;
        while (*key == ' ' || *key == '\t') {
            key++;
        }
        while (*val == ' ' || *val == '\t') {
            val++;
        }
        if (strcmp(key, "engine") == 0) {
            utf8_to_w(val, cfg->engine, KEY_MAX);
        } else if (strcmp(key, "game") == 0) {
            utf8_to_w(val, cfg->game, KEY_MAX);
            got = 1;
        } else if (strcmp(key, "script") == 0) {
            utf8_to_w(val, cfg->script, KEY_MAX);
        } else if (strcmp(key, "scale") == 0) {
            utf8_to_w(val, cfg->scale, KEY_MAX);
        } else if (strcmp(key, "args") == 0) {
            utf8_to_w(val, cfg->args, KEY_MAX);
        }
    }
    fclose(fp);
    return got;
}

static void dir_of(const wchar_t *path, wchar_t *out, int cap)
{
    wchar_t buf[PATH_MAX_W];
    wchar_t *slash;

    wcsncpy(buf, path, PATH_MAX_W - 1);
    buf[PATH_MAX_W - 1] = L'\0';
    slash = wcsrchr(buf, L'\\');
    if (slash != NULL) {
        slash[1] = L'\0';
    } else {
        buf[0] = L'\0';
    }
    wcsncpy(out, buf, (size_t)cap - 1);
    out[cap - 1] = L'\0';
}

static int file_exists(const wchar_t *p)
{
    DWORD a = GetFileAttributesW(p);

    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}

/* 在 self_dir、self_dir\bin、self_dir\..\bin 里找 fvp.exe。 */
static int find_engine(const wchar_t *self_dir, wchar_t *out, int cap)
{
    static const wchar_t *rel[] = {L"fvp.exe", L"bin\\fvp.exe",
                                   L"..\\bin\\fvp.exe"};
    size_t i;

    for (i = 0; i < sizeof rel / sizeof rel[0]; ++i) {
        _snwprintf(out, (size_t)cap, L"%s%s", self_dir, rel[i]);
        out[cap - 1] = L'\0';
        if (file_exists(out)) {
            return 1;
        }
    }
    return 0;
}

int wmain(int argc, wchar_t **argv)
{
    wchar_t self[PATH_MAX_W];
    wchar_t self_dir[PATH_MAX_W];
    wchar_t ini[PATH_MAX_W];
    wchar_t engine[PATH_MAX_W];
    wchar_t cmd[PATH_MAX_W * 2];
    PlayCfg cfg;
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    DWORD code = 1;
    int ok;

    if (GetModuleFileNameW(NULL, self, PATH_MAX_W) == 0) {
        return 1;
    }
    dir_of(self, self_dir, PATH_MAX_W);

    if (argc > 1) {
        wcsncpy(ini, argv[1], PATH_MAX_W - 1);
        ini[PATH_MAX_W - 1] = L'\0';
    } else {
        wcsncpy(ini, self, PATH_MAX_W - 1);
        {
            wchar_t *dot = wcsrchr(ini, L'.');

            if (dot != NULL) {
                *dot = L'\0';
            }
        }
        wcsncat(ini, L".ini", PATH_MAX_W - wcslen(ini) - 1);
    }

    if (!load_cfg(ini, &cfg) || cfg.game[0] == L'\0') {
        MessageBoxW(NULL,
                    L"没读到配置文件，或者里面没有 game= 这一行。\n\n"
                    L"配置文件名要和启动器同名（例如 play-iroseka.exe → "
                    L"play-iroseka.ini），内容示例：\n"
                    L"  game=C:\\games\\iroseka HD\n"
                    L"  script=iroseka.hcb\n"
                    L"  scale=1.875,1.6875\n"
                    L"  args=--title-menu",
                    L"FVP 启动器", MB_OK | MB_ICONERROR);
        return 2;
    }
    if (cfg.engine[0] != L'\0' && file_exists(cfg.engine)) {
        wcsncpy(engine, cfg.engine, (size_t)PATH_MAX_W - 1);
        engine[PATH_MAX_W - 1] = L'\0';
    } else if (!find_engine(self_dir, engine, PATH_MAX_W)) {
        MessageBoxW(NULL,
                    L"没找到 fvp.exe：请在它所在目录（或 bin\\ 子目录）放这个启动器。",
                    L"FVP 启动器", MB_OK | MB_ICONERROR);
        return 3;
    }

    /* 正文 HD 字号：逻辑→HD 因子（五彩斑斓 1.875,1.6875；星空 2.4,1.8）。
     * 只在 ini 里写了 scale 时才设，留空 = 引擎默认行为。 */
    if (cfg.scale[0] != L'\0') {
        char u8[256];

        WideCharToMultiByte(CP_UTF8, 0, cfg.scale, -1, u8, sizeof u8, NULL,
                            NULL);
        SetEnvironmentVariableA("FVP_TEXT_HD_SCALE", u8);
    }

    _snwprintf(cmd, PATH_MAX_W * 2, L"\"%s\" --game \"%s\"%s%s%s%s",
               engine, cfg.game,
               cfg.script[0] != L'\0' ? L" --script \"" : L"",
               cfg.script[0] != L'\0' ? cfg.script : L"",
               cfg.script[0] != L'\0' ? L"\"" : L"",
               cfg.args[0] != L'\0' ? L" " : L"");
    cmd[PATH_MAX_W * 2 - 1] = L'\0';
    if (cfg.args[0] != L'\0') {
        wcsncat(cmd, cfg.args, PATH_MAX_W * 2 - wcslen(cmd) - 1);
    }

    memset(&si, 0, sizeof si);
    si.cb = sizeof si;
    memset(&pi, 0, sizeof pi);
    ok = CreateProcessW(engine, cmd, NULL, NULL, FALSE, 0, NULL, self_dir,
                        &si, &pi);
    if (!ok) {
        MessageBoxW(NULL, L"启动 fvp.exe 失败。", L"FVP 启动器",
                    MB_OK | MB_ICONERROR);
        return 4;
    }
    WaitForSingleObject(pi.hProcess, INFINITE);
    GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return (int)code;
}