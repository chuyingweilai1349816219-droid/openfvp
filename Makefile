# FVP 引擎（C 实现）
#
#   make             构建 bin/fvm.exe（脚本 VM，已通过逐字节等价验证）
#   make lib        构建 bin/libfvp.a（含音频层，给 Android / 桌面壳链接）
#   make test       构建测试程序（音频解码自检）
#   make clean
#
# 生成的头文件在 src/gen_*.h，由
#   python tests/gen_tables.py <script.hcb>
# 产出并已入库，构建只需要 C99 编译器。

CC      ?= gcc
AR      ?= ar
CFLAGS  ?= -std=c99 -O2 -Wall -Wextra -Wpedantic -fwrapv
LDFLAGS ?=
EXE     ?= .exe

CORE_SRC = src/fvp.c src/encoding.c src/hcb.c src/vm.c src/syscall.c src/main.c
SRC      = src/fvp.c src/encoding.c src/hcb.c src/vm.c src/syscall.c
SND_SRC  = src/snd.c
RES_SRC  = src/bin.c src/inflate.c src/hzc1.c
SAVE_OBJ = src/save.o
SAVEVM_OBJ = src/save_vm.o
FLAGS_OBJ  = src/flags.o
TEXTATTR_OBJ = src/textattr.o
THUMB_OBJ = src/thumb.o
TIMER_OBJ = src/timer.o
HISTORY_OBJ = src/history.o
SAVEHIST_OBJ = src/savehist.o
SAVETAIL_OBJ = src/savetail.o

OBJ      = $(CORE_SRC:.c=.o) $(SAVE_OBJ) $(SAVEVM_OBJ) $(FLAGS_OBJ) \
           $(TEXTATTR_OBJ) $(THUMB_OBJ) $(TIMER_OBJ) $(HISTORY_OBJ) \
           $(SAVEHIST_OBJ) $(SAVETAIL_OBJ)
LIB_OBJ  = $(SRC:.c=.o) $(SND_SRC:.c=.o) $(RES_SRC:.c=.o) $(SAVE_OBJ) \
           $(SAVEVM_OBJ) $(FLAGS_OBJ) $(TEXTATTR_OBJ) $(THUMB_OBJ) $(TIMER_OBJ) $(HISTORY_OBJ) $(SAVEHIST_OBJ) $(SAVETAIL_OBJ)

# 无窗口（headless）外壳：核心 + 渲染层 + 便携 OS 缝，不依赖 Win32。
# GFX_OBJ 必须在引用它的规则**之前**定义：make 是在读规则时展开先决条件的，
# 以前的写法把 GFX_OBJ 定义在后面，于是 headless 实际只依赖 $(LIB)，
# 改了 gfx.c 也不会重建（"删掉 bin/fvp-headless.exe 才强制重链接"）。
GFX_OBJ  = src/gfx.o src/bin.o src/hzc1.o src/inflate.o src/motion.o
HEADLESS_BIN = bin/fvp-headless$(EXE)
HEADLESS_SRC = src/platform/portable/main_headless.c \
               src/platform/portable/platform_portable.c
BIN = bin/fvm$(EXE)
LIB = bin/libfvp.a

HEADERS = src/fvp.h src/encoding.h src/hcb.h src/vm.h src/syscall.h \
          src/snd.h src/bin.h src/inflate.h src/hzc1.h \
          src/textattr.h src/timer.h src/history.h src/motion.h src/save.h \
          src/save_vm.h src/savehist.h src/savetail.h \
          src/flags.h src/thumb.h \
          src/gen_cp932.h src/gen_gbk.h src/gen_cmd_table.h

all: $(BIN)

$(BIN): $(OBJ) | bin
	$(CC) $(CFLAGS) -o $@ $(OBJ) $(LDFLAGS)

lib: $(LIB)

$(LIB): $(LIB_OBJ) | bin
	$(AR) rcs $@ $(LIB_OBJ)

# headless 外壳：$(LIB) + gfx 渲染层 + 便携平台缝。
headless: $(HEADLESS_BIN)

$(HEADLESS_BIN): $(HEADLESS_SRC) $(GFX_OBJ) $(LIB) src/platform/platform.h | bin
	$(CC) $(CFLAGS) -Isrc -Isrc/platform -o $@ $(HEADLESS_SRC) $(GFX_OBJ) $(LIB) $(LDFLAGS) -lm

.PHONY: headless

test: bin/test_snd$(EXE)

bin/test_snd$(EXE): tests/test_snd.c src/snd.c src/snd.h | bin
	$(CC) $(CFLAGS) -o $@ tests/test_snd.c src/snd.c $(LDFLAGS) -lm
bin/test_snd_fade$(EXE): tests/test_snd_fade.c src/snd.c src/snd.h | bin
	$(CC) $(CFLAGS) -o $@ tests/test_snd_fade.c src/snd.c $(LDFLAGS) -lm
bin/test_platform$(EXE): tests/test_platform.c src/platform/portable/platform_portable.c src/platform/platform.h | bin
	$(CC) $(CFLAGS) -o $@ tests/test_platform.c src/platform/portable/platform_portable.c $(LDFLAGS)
bin/test_gamemenu$(EXE): tests/test_gamemenu.c src/gamemenu.c src/gamemenu.h | bin
	$(CC) $(CFLAGS) -o $@ tests/test_gamemenu.c src/gamemenu.c $(LDFLAGS)
bin/test_snd_gain$(EXE): tests/test_snd_gain.c src/syscall.c src/snd.c src/vm.h $(GFX_OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_snd_gain.c src/syscall.c src/snd.c src/fvp.c src/encoding.c src/hcb.c src/vm.c src/save.c src/save_vm.c src/flags.c src/textattr.c src/thumb.c src/timer.c src/history.c src/gamemenu.c $(LDFLAGS) -lm

# 客户区 → 画布坐标映射（第 479 轮，A3-4）。只在 Windows 工具链下有 win32_window.c 可用。
bin/test_win32_mapping$(EXE): tests/test_win32_mapping.c src/platform/win32/win32_window.c src/platform/win32/win32_window.h | bin
	$(CC) $(CFLAGS) -Isrc -Isrc/platform/win32 -o $@ tests/test_win32_mapping.c src/platform/win32/win32_window.c -mwindows -lgdi32 -luser32 -lwinmm -lshell32 -lole32 -lm $(LDFLAGS)





src/%.o: src/%.c $(HEADERS) | src
	$(CC) $(CFLAGS) -c -o $@ $<

# 音频层单独一条规则：它依赖 third_party/stb_vorbis.c（实现文件被 include）
src/snd.o: src/snd.c src/snd.h src/third_party/stb_vorbis.c $(HEADERS) | src
	$(CC) $(CFLAGS) -c -o $@ $<

bin:
	-mkdir bin

src:
	-mkdir src

clean:
	-rm -f $(OBJ) $(LIB_OBJ) $(BIN) $(LIB) $(HEADLESS_BIN) bin/test_snd_gain$(EXE) bin/test_snd$(EXE) bin/test_snd_fade$(EXE) bin/test_platform$(EXE) bin/test_gamemenu$(EXE)

.PHONY: all lib test clean

# ---------------------------------------------------------------------------
# Win32 桌面壳（用法与限制见 docs/win32-shell.md）
#
#   make win32                    构建 bin\fvp.exe
#   make win32 GFX_FORCE_STUB=1  强制链接 tests/stub_gfx.c 的测试图案
#
# 只追加本节，不改变 all / lib / test 的语义。src/gfx.c 一旦落地就自动编进
# 壳里；在那之前用 tests/stub_gfx.c，保证窗口/帧循环/输入/音频可以先验证。
# ---------------------------------------------------------------------------
WIN32_DIR   = src/platform/win32
WIN32_SHELL = $(WIN32_DIR)/main_win32.c $(WIN32_DIR)/win32_window.c \
               $(WIN32_DIR)/win32_audio.c $(WIN32_DIR)/win32_log.c \
               $(WIN32_DIR)/win32_gdi_text.c $(WIN32_DIR)/win32_scene.c
WIN32_CORE  = src/fvp.c src/encoding.c src/hcb.c src/vm.c src/syscall.c src/snd.c \
              src/titlemenu.c src/savelist.c src/savetail.c src/savehist.c src/openseq.c \
              src/titleenter.c src/titlebg.c \
              src/gamemenu.c \
               src/save.c src/save_vm.c src/flags.c src/textattr.c src/thumb.c \
               src/timer.c src/history.c
WIN32_RES   = src/bin.c src/hzc1.c src/inflate.c
WIN32_GFX_H = $(wildcard src/gfx.h)

ifneq ($(GFX_FORCE_STUB),1)
ifneq ($(wildcard src/gfx.c),)
WIN32_GFX_C   = src/gfx.c src/motion.c
WIN32_GFX_DEF =
else
WIN32_GFX_C   = tests/stub_gfx.c
WIN32_GFX_DEF = -DFVP_STUB_GFX
endif
else
WIN32_GFX_C   = tests/stub_gfx.c
WIN32_GFX_DEF = -DFVP_STUB_GFX
endif

WIN32_SRC = $(WIN32_CORE) $(WIN32_RES) $(WIN32_GFX_C) $(WIN32_SHELL)
WIN32_BIN = bin/fvp$(EXE)

win32: $(WIN32_BIN)

$(WIN32_BIN): $(WIN32_SRC) $(HEADERS) $(WIN32_GFX_H) | bin
	$(CC) $(CFLAGS) $(WIN32_GFX_DEF) -Isrc -I$(WIN32_DIR) -o $@ $(WIN32_SRC) \
	    -mwindows -lgdi32 -luser32 -lwinmm -lshell32 -lole32 -lm $(LDFLAGS)

.PHONY: win32

# 验收用启动器：读同名 ini（game/script/scale/args）→ 设 FVP_TEXT_HD_SCALE →
# 拉起 bin/fvp.exe。让"双击就能玩"不用记命令行与环境变量。
#   make play    -> bin/fvp-play.exe
PLAY_BIN = bin/fvp-play$(EXE)
PLAY_SRC = src/platform/win32/play_launcher.c

play: $(PLAY_BIN)

$(PLAY_BIN): $(PLAY_SRC) | bin
	$(CC) $(CFLAGS) -municode -o $@ $(PLAY_SRC) -mwindows -luser32 $(LDFLAGS)

# 一键重建**所有**验收二进制。为什么需要它（2026-12-01，第 53 轮）：
# `all` 只产 headless/fvm（`all: $(BIN)`），`bin/fvp.exe` 属于 `win32` 目标。
# 改共享源（syscall/vm/gfx…）后只跑 `make all`，窗口跑的还是旧二进制 ——
# 第 51/52 轮连续两次因此量到旧数据（一次让 verify_scene_replay 差 50148 px，
# 一次让标题背景实验看起来"改动无效"）。
everything: all win32 play
	@echo "everything: headless + win32 + play built"

.PHONY: play
.PHONY: everything

# ---------------------------------------------------------------------------
# gfx 渲染层（追加节，不改 all / lib / test 的语义；详见 docs/c-gfx.md）
#
#   make gfx        构建 bin/libfvp_gfx.a（gfx.c + bin.c + hzc1.c + inflate.c）
#   make test_gfx   构建 bin/test_gfx.exe
#
#   bin/test_gfx.exe fvp/out/c/gfx-scene.json -o fvp/out/c
# ---------------------------------------------------------------------------
# GFX_OBJ 见上面 headless 一节（必须先于引用它的规则定义）。
GFX_LIB  = bin/libfvp_gfx.a
GFX_TEST = bin/test_gfx$(EXE)

gfx: $(GFX_LIB)

$(GFX_LIB): $(GFX_OBJ) | bin
	$(AR) rcs $@ $(GFX_OBJ)

test_gfx: $(GFX_TEST)

$(GFX_TEST): tests/test_gfx.c src/gfx.h $(GFX_OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_gfx.c $(GFX_OBJ) $(LDFLAGS) -lm

.PHONY: gfx test_gfx test_gfx_motion test_textalpha

clean-gfx:
	-rm -f $(GFX_OBJ) $(GFX_LIB) $(GFX_TEST)

.PHONY: clean-gfx

# ---------------------------------------------------------------------------
# 存档层（追加节，不改 all / lib / test 的语义；详见 docs/save-format.md §7）
#   make test_save     构建 bin/test_save.exe
#   bin/test_save.exe                                   自检（合成数据）
#   bin/test_save.exe --savebin <dir>/save.bin <dir>/save/sNNN.bin ...
#                                                         真实样本逐字节回环
# ---------------------------------------------------------------------------
SAVE_TEST = bin/test_save$(EXE)

test_save: $(SAVE_TEST)

$(SAVE_TEST): tests/test_save.c src/save.c src/save.h | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_save.c src/save.c $(LDFLAGS)

# ---------------------------------------------------------------------------
# 读档列表（Continue 的槽列表：时间戳/章节名/缩略图）
#   make test_savelist
# ---------------------------------------------------------------------------
SAVELIST_TEST = bin/test_savelist$(EXE)

test_savelist: $(SAVELIST_TEST)

# ---------------------------------------------------------------------------
# 标题进场逐元素时间轴（脚本 0x5933E..0x5961A：logo 2000ms、菜单错开 40ms、版权行）
#   make test_titleenter
# ---------------------------------------------------------------------------
TITLEENTER_TEST = bin/test_titleenter$(EXE)

test_titleenter: $(TITLEENTER_TEST)

$(TITLEENTER_TEST): tests/test_titleenter.c src/titleenter.c src/titleenter.h \
                    src/titleanim.h | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_titleenter.c src/titleenter.c $(LDFLAGS)

clean-titleenter:
	-rm -f $(TITLEENTER_TEST)

.PHONY: test_titleenter clean-titleenter

# ---------------------------------------------------------------------------
# 标题背景动画（星空：MotionMoveS2 2000->1000 per-mille / 40000 ms，左上锚）
#   make test_titlebg
# ---------------------------------------------------------------------------
TITLEBG_TEST = bin/test_titlebg$(EXE)

test_titlebg: $(TITLEBG_TEST)

$(TITLEBG_TEST): tests/test_titlebg.c src/titlebg.c src/titlebg.h \
                 src/motion.c src/motion.h | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_titlebg.c src/titlebg.c \
	    src/motion.c $(LDFLAGS)

clean-titlebg:
	-rm -f $(TITLEBG_TEST)

.PHONY: test_titlebg clean-titlebg

# ---------------------------------------------------------------------------
# 开场 FAVORITE logo 序列（脚本时间轴：淡入 1200/1400 → 淡出 2500/3500 → 100 收尾）
#   make test_openseq
# ---------------------------------------------------------------------------
OPENSEQ_TEST = bin/test_openseq$(EXE)

test_openseq: $(OPENSEQ_TEST)

$(OPENSEQ_TEST): tests/test_openseq.c src/openseq.c src/openseq.h \
                 src/openinganim.h src/motion.c src/motion.h | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_openseq.c src/openseq.c \
	    src/motion.c $(LDFLAGS)

clean-openseq:
	-rm -f $(OPENSEQ_TEST)

.PHONY: test_openseq clean-openseq

$(SAVELIST_TEST): tests/test_savelist.c src/savelist.c src/savelist.h src/savetail.c src/savetail.h src/save.c src/encoding.c src/fvp.c $(SAVE_OBJ)
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_savelist.c src/savelist.c src/savetail.c src/save.c src/encoding.c src/fvp.c $(LDFLAGS) -lm

clean-savelist:
	-rm -f $(SAVELIST_TEST)

.PHONY: test_savelist clean-savelist

$(SAVE_OBJ): src/save.c src/save.h | src
	$(CC) $(CFLAGS) -c -o $@ $<

# save.bin → VM 全局变量桥（依 fvp.h 的 FvpValue，故不与 save.c 合并）
$(SAVEVM_OBJ): src/save_vm.c src/save_vm.h src/save.h src/fvp.h | src
	$(CC) $(CFLAGS) -c -o $@ $<

SAVEVM_TEST = bin/test_save_vm$(EXE)

test_save_vm: $(SAVEVM_TEST)

$(SAVEVM_TEST): tests/test_save_vm.c src/save_vm.c src/save.c src/save_vm.h \
        src/save.h | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_save_vm.c src/save_vm.c src/save.c $(LDFLAGS)

.PHONY: test_save test_save_vm test_flags test_textattr

# ---------------------------------------------------------------------------
# 全局 flag 位图（FlagGet/FlagSet 的存储层 + save.bin 播种，见 docs/vm-commands.md）
#   make test_flags
#   bin/test_flags.exe [<save.bin> ...]
# ---------------------------------------------------------------------------
FLAGS_TEST = bin/test_flags$(EXE)

test_flags: $(FLAGS_TEST)

$(FLAGS_TEST): tests/test_flags.c src/flags.c src/flags.h src/save.c \
        src/save.h src/save_vm.c src/save_vm.h src/fvp.h | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_flags.c src/flags.c src/save.c \
	    src/save_vm.c $(LDFLAGS)

$(FLAGS_OBJ): src/flags.c src/flags.h | src
	$(CC) $(CFLAGS) -c -o $@ $<

clean-save:
	-rm -f $(SAVE_OBJ) $(SAVEVM_OBJ) $(FLAGS_OBJ) $(SAVE_TEST) $(SAVEVM_TEST) \
	    $(FLAGS_TEST) bin/libfvp_save.a

.PHONY: clean-save

# ---------------------------------------------------------------------------
# 文本窗口属性（TextColor/TextSize/TextSpeed 的存储层）
#   make test_textattr
# ---------------------------------------------------------------------------
TEXTATTR_TEST = bin/test_textattr$(EXE)

test_textattr: $(TEXTATTR_TEST)

$(TEXTATTR_TEST): tests/test_textattr.c src/textattr.c src/textattr.h | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_textattr.c src/textattr.c $(LDFLAGS)

$(TEXTATTR_OBJ): src/textattr.c src/textattr.h | src
	$(CC) $(CFLAGS) -c -o $@ $<

.PHONY: clean-textattr

clean-textattr:
	-rm -f $(TEXTATTR_OBJ) $(TEXTATTR_TEST)

# ---------------------------------------------------------------------------
# 存档缩略图缩放（1920x1080 BGRA -> 200x113，box filter）
#   make test_thumb
# ---------------------------------------------------------------------------
THUMB_TEST = bin/test_thumb$(EXE)

test_thumb: $(THUMB_TEST)

$(THUMB_TEST): tests/test_thumb.c src/thumb.c src/thumb.h | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_thumb.c src/thumb.c $(LDFLAGS)

$(THUMB_OBJ): src/thumb.c src/thumb.h | src
	$(CC) $(CFLAGS) -c -o $@ $<

clean-thumb:
	-rm -f $(THUMB_OBJ) $(THUMB_TEST)

.PHONY: clean-thumb

# ---------------------------------------------------------------------------
# 动画补间接线（gfx 侧：Motion* -> 图元字段，默认关闭）
#   make test_gfx_motion
# ---------------------------------------------------------------------------
GFX_MOTION_TEST = bin/test_gfx_motion$(EXE)

test_gfx_motion: $(GFX_MOTION_TEST)

$(GFX_MOTION_TEST): tests/test_gfx_motion.c src/gfx.h $(GFX_OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_gfx_motion.c $(GFX_OBJ) $(LDFLAGS) -lm

# 文本图元 alpha 语义（alpha==0 不画，原版 0x42AE68 je 0x42B72E）
TEXTALPHA_TEST = bin/test_textalpha$(EXE)
test_textalpha: $(TEXTALPHA_TEST)
$(TEXTALPHA_TEST): tests/test_textalpha.c src/gfx.h $(GFX_OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_textalpha.c $(GFX_OBJ) $(LDFLAGS) -lm

# TextSkip(127) 消费端：模式位 bit0/bit1 → 输入位 {0x90}/{0x60}，相交即跳过（0x431084..0x4310AC）
TEXTSKIP_TEST = bin/test_textskip$(EXE)
test_textskip: $(TEXTSKIP_TEST)
$(TEXTSKIP_TEST): tests/test_textskip.c src/gfx.h $(GFX_OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_textskip.c $(GFX_OBJ) $(LDFLAGS) -lm

clean-gfx-motion:
	-rm -f $(GFX_MOTION_TEST)

.PHONY: test_gfx_motion clean-gfx-motion

# ---------------------------------------------------------------------------
# 标题进场动画的底层（缩放直贴 + 脚本补间收敛到静态绘制）
#   make test_gfx_xform
# ---------------------------------------------------------------------------
GFX_XFORM_TEST = bin/test_gfx_xform$(EXE)

test_gfx_xform: $(GFX_XFORM_TEST)

$(GFX_XFORM_TEST): tests/test_gfx_xform.c src/gfx.h src/motion.h src/titleanim.h $(GFX_OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_gfx_xform.c $(GFX_OBJ) $(LDFLAGS) -lm

clean-gfx-xform:
	-rm -f $(GFX_XFORM_TEST)

.PHONY: test_gfx_xform clean-gfx-xform

# ---------------------------------------------------------------------------
# 定时器语义（TimerSet/TimerGet/TimerSuspend）
#   make test_timer
# ---------------------------------------------------------------------------
TIMER_TEST = bin/test_timer$(EXE)

test_timer: $(TIMER_TEST)

$(TIMER_TEST): tests/test_timer.c src/timer.c src/timer.h | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_timer.c src/timer.c $(LDFLAGS)

clean-timer:
	-rm -f $(TIMER_TEST)

.PHONY: test_timer clean-timer

# ---------------------------------------------------------------------------
# 逐字显示（TextSpeed + TextSuspendChr 的渲染侧）
#   make test_typewriter
# ---------------------------------------------------------------------------
TYPEWRITER_TEST = bin/test_typewriter$(EXE)

test_typewriter: $(TYPEWRITER_TEST)

$(TYPEWRITER_TEST): tests/test_typewriter.c src/gfx.h $(GFX_OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_typewriter.c $(GFX_OBJ) $(LDFLAGS) -lm

clean-typewriter:
	-rm -f $(TYPEWRITER_TEST)

.PHONY: test_typewriter clean-typewriter

# ---------------------------------------------------------------------------
# 纹理缓存 LRU 上限（长跑内存不再无界增长）
#   make test_tex_cache
# ---------------------------------------------------------------------------
TEX_CACHE_TEST = bin/test_tex_cache$(EXE)

test_tex_cache: $(TEX_CACHE_TEST)

$(TEX_CACHE_TEST): tests/test_tex_cache.c src/gfx.h $(GFX_OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_tex_cache.c $(GFX_OBJ) $(LDFLAGS) -lm

clean-tex-cache:
	-rm -f $(TEX_CACHE_TEST)

.PHONY: test_tex_cache clean-tex-cache

# ---------------------------------------------------------------------------
# 台词历史记录（HistorySet 26 / HistoryGet 25 的 100 条环形缓冲）
#   make test_history
# ---------------------------------------------------------------------------
HISTORY_TEST = bin/test_history$(EXE)

test_history: $(HISTORY_TEST)

$(HISTORY_TEST): tests/test_history.c src/history.c src/history.h src/vm.h src/vm.c $(OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_history.c $(filter-out src/main.o,$(OBJ)) $(LDFLAGS) -lm

clean-history:
	-rm -f $(HISTORY_TEST)

.PHONY: test_history clean-history

# ---------------------------------------------------------------------------
# 槽尾台词历史环（读档 step-2 第一段：src/savehist.c）
#   make test_savehist
# ---------------------------------------------------------------------------
SAVEHIST_TEST = bin/test_savehist$(EXE)

test_savehist: $(SAVEHIST_TEST)

$(SAVEHIST_TEST): tests/test_savehist.c src/savehist.c src/savehist.h \
                  src/history.h src/vm.h $(OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_savehist.c \
		$(filter-out src/main.o,$(OBJ)) $(LDFLAGS) -lm

clean-savehist:
	-rm -f $(SAVEHIST_TEST)

.PHONY: test_savehist clean-savehist

# ---------------------------------------------------------------------------
# 槽尾字符串池（位置随"每槽全局变量"条数平移：src/savetail.c）
#   make test_savetail
# ---------------------------------------------------------------------------
SAVETAIL_TEST = bin/test_savetail$(EXE)

test_savetail: $(SAVETAIL_TEST)

$(SAVETAIL_TEST): tests/test_savetail.c src/savetail.c src/savetail.h \
                  src/save.h $(OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_savetail.c \
		$(filter-out src/main.o,$(OBJ)) $(LDFLAGS) -lm

clean-savetail:
	-rm -f $(SAVETAIL_TEST)

.PHONY: test_savetail clean-savetail

# ---------------------------------------------------------------------------
# 命中测试 PrimHit(76)（gfx 层的父链累加 + 矩形判定）
#   make test_prim_hit
# ---------------------------------------------------------------------------
PRIM_HIT_TEST = bin/test_prim_hit$(EXE)

test_prim_hit: $(PRIM_HIT_TEST)

$(PRIM_HIT_TEST): tests/test_prim_hit.c src/gfx.h $(GFX_OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_prim_hit.c $(GFX_OBJ) $(LDFLAGS) -lm

clean-prim-hit:
	-rm -f $(PRIM_HIT_TEST)

.PHONY: test_prim_hit clean-prim-hit

# ---------------------------------------------------------------------------
# 跨图集字形兜底（某套图集缺字时从别的图集缩放取，而不是画豆腐块）
#   make test_glyph_fallback
# ---------------------------------------------------------------------------
GLYPH_FALLBACK_TEST = bin/test_glyph_fallback$(EXE)

test_glyph_fallback: $(GLYPH_FALLBACK_TEST)

$(GLYPH_FALLBACK_TEST): tests/test_glyph_fallback.c src/gfx.h $(GFX_OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_glyph_fallback.c $(GFX_OBJ) $(LDFLAGS) -lm

clean-glyph-fallback:
	-rm -f $(GLYPH_FALLBACK_TEST)

.PHONY: test_glyph_fallback clean-glyph-fallback

# ---------------------------------------------------------------------------
# 原版 GDI 绘制协议（cp932 + GetGlyphOutlineA/GGO_BITMAP → 1bpp 掩码）
#   make test_gdi_ggo
# 参数依据 ref/exe-gdi-params.json（从原版 exe 静态提取，见
# docs/original-verification.md §8）。Windows 专属（要 gdi32），所以不进
# `make check`（CI 在 Linux 上跑）；由 tests/run_all.py 的 test_gdi_ggo 步骤跑。
# ---------------------------------------------------------------------------
GDI_GGO_TEST = bin/test_gdi_ggo$(EXE)

test_gdi_ggo: $(GDI_GGO_TEST)

$(GDI_GGO_TEST): tests/test_gdi_ggo.c src/platform/win32/win32_gdi_text.c \
                 src/platform/win32/win32_gdi_text.h | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_gdi_ggo.c \
	    src/platform/win32/win32_gdi_text.c -lgdi32 -luser32 $(LDFLAGS)

clean-gdi-ggo:
	-rm -f $(GDI_GGO_TEST)

.PHONY: test_gdi_ggo clean-gdi-ggo

# ---------------------------------------------------------------------------
# 补间时间轴（Motion* 的数学核心，含 Motion*Stop 的撤销语义）
#   make test_motion
# ---------------------------------------------------------------------------
MOTION_TEST = bin/test_motion$(EXE)

test_motion: $(MOTION_TEST)

$(MOTION_TEST): tests/test_motion.c src/motion.c src/motion.h | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_motion.c src/motion.c $(LDFLAGS) -lm

clean-motion:
	-rm -f $(MOTION_TEST)

.PHONY: test_motion clean-motion

# ---------------------------------------------------------------------------
# 控制 / 光标这一组（ControlMask 8 / ControlPulse 9 / CursorChange 10 /
# CursorMove 11）的状态语义
#   make test_control
# ---------------------------------------------------------------------------
CONTROL_TEST = bin/test_control$(EXE)

test_control: $(CONTROL_TEST)

$(CONTROL_TEST): tests/test_control.c src/vm.c src/vm.h $(OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_control.c $(filter-out src/main.o,$(OBJ)) $(LDFLAGS) -lm

clean-control:
	-rm -f $(CONTROL_TEST)

.PHONY: test_control clean-control

# ---------------------------------------------------------------------------
# GraphRGB(23) / SysProjFolder(109) 的状态语义
#   make test_graphcolor
# ---------------------------------------------------------------------------
GRAPHCOLOR_TEST = bin/test_graphcolor$(EXE)

test_graphcolor: $(GRAPHCOLOR_TEST)

$(GRAPHCOLOR_TEST): tests/test_graphcolor.c src/vm.c src/vm.h $(OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_graphcolor.c $(filter-out src/main.o,$(OBJ)) $(LDFLAGS) -lm

clean-graphcolor:
	-rm -f $(GRAPHCOLOR_TEST)

.PHONY: test_graphcolor clean-graphcolor

# ---------------------------------------------------------------------------
# TextBuff(110) 的文本窗口缓冲尺寸状态
#   make test_textbuff
# ---------------------------------------------------------------------------
TEXTBUFF_TEST = bin/test_textbuff$(EXE)

test_textbuff: $(TEXTBUFF_TEST)

$(TEXTBUFF_TEST): tests/test_textbuff.c src/vm.c src/vm.h $(OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_textbuff.c $(filter-out src/main.o,$(OBJ)) $(LDFLAGS) -lm

clean-textbuff:
	-rm -f $(TEXTBUFF_TEST)

.PHONY: test_textbuff clean-textbuff

# ---------------------------------------------------------------------------
# GaijiLoad(21) / V3DMotion(142) 的参数校验与记录
#   make test_gaiji
# ---------------------------------------------------------------------------
GAIJI_TEST = bin/test_gaiji$(EXE)

test_gaiji: $(GAIJI_TEST)

$(GAIJI_TEST): tests/test_gaiji.c src/vm.c src/vm.h $(OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_gaiji.c $(filter-out src/main.o,$(OBJ)) $(LDFLAGS) -lm

clean-gaiji:
	-rm -f $(GAIJI_TEST)

.PHONY: test_gaiji clean-gaiji

# ---------------------------------------------------------------------------
# 外字渲染（GaijiLoad 21 → gfx_gaiji_add → draw_text_run 接管）
#   make test_gaiji_render
# ---------------------------------------------------------------------------
GAIJI_RENDER_TEST = bin/test_gaiji_render$(EXE)

test_gaiji_render: $(GAIJI_RENDER_TEST)

$(GAIJI_RENDER_TEST): tests/test_gaiji_render.c src/gfx.h $(GFX_OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_gaiji_render.c $(GFX_OBJ) $(LDFLAGS) -lm

clean-gaiji-render:
	-rm -f $(GAIJI_RENDER_TEST)

.PHONY: test_gaiji_render clean-gaiji-render

# ---------------------------------------------------------------------------
# 文本图元定位（PrimSetText 86 / --text-prims）+ 图元 alpha 乘进文字
#   make test_textprims
# ---------------------------------------------------------------------------
TEXTPRIMS_TEST = bin/test_textprims$(EXE)

test_textprims: $(TEXTPRIMS_TEST)

$(TEXTPRIMS_TEST): tests/test_textprims.c src/gfx.h $(GFX_OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_textprims.c $(GFX_OBJ) $(LDFLAGS) -lm

clean-textprims:
	-rm -f $(TEXTPRIMS_TEST)

.PHONY: test_textprims clean-textprims

# ---------------------------------------------------------------------------
# Rand(92) / TextRepaint(124)
#   make test_vmmisc
# ---------------------------------------------------------------------------
VMMISC_TEST = bin/test_vmmisc$(EXE)

test_vmmisc: $(VMMISC_TEST)

$(VMMISC_TEST): tests/test_vmmisc.c src/vm.c src/vm.h $(OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_vmmisc.c $(filter-out src/main.o,$(OBJ)) $(LDFLAGS) -lm

clean-vmmisc:
	-rm -f $(VMMISC_TEST)

.PHONY: test_vmmisc clean-vmmisc

# ---------------------------------------------------------------------------
# 合成输入掩码 + 菜单键位模型（外壳输入模型）
#   make test_clickmenu
#   bin/test_clickmenu.exe
# 钉住 fvp_vm_synth_click_mask()：menu_every == 0 时与旧行为逐值相同，
# menu_every > 0 时第 0/N/2N… 次点击换成 menu_mask（默认 0x200 = 位 9）。
# ---------------------------------------------------------------------------
CLICKMENU_TEST = bin/test_clickmenu$(EXE)

test_clickmenu: $(CLICKMENU_TEST)

$(CLICKMENU_TEST): tests/test_clickmenu.c src/vm.c src/vm.h $(OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_clickmenu.c $(filter-out src/main.o,$(OBJ)) $(LDFLAGS) -lm

clean-clickmenu:
	-rm -f $(CLICKMENU_TEST)

.PHONY: test_clickmenu clean-clickmenu

# ---------------------------------------------------------------------------
#   make test_inputbits   （输入位归一化 / 边沿 = 原版 0x441680 的别名规则）
#   bin/test_inputbits.exe
# 位号表与地址见 ref/exe-key-bits.json。
# ---------------------------------------------------------------------------
INPUTBITS_TEST = bin/test_inputbits$(EXE)

test_inputbits: $(INPUTBITS_TEST)

$(INPUTBITS_TEST): tests/test_inputbits.c src/vm.c src/vm.h $(OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_inputbits.c $(filter-out src/main.o,$(OBJ)) $(LDFLAGS) -lm

clean-inputbits:
	-rm -f $(INPUTBITS_TEST)

.PHONY: test_inputbits clean-inputbits

# ---------------------------------------------------------------------------
# typed_bool：比较结果表示 + jmpcond 判假（原版 0x445A30 的等价物）
#   make test_typedbool
# ---------------------------------------------------------------------------
TYPEDBOOL_TEST = bin/test_typedbool$(EXE)

test_typedbool: $(TYPEDBOOL_TEST)

$(TYPEDBOOL_TEST): tests/test_typedbool.c src/vm.c src/vm.h $(OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_typedbool.c $(filter-out src/main.o,$(OBJ)) $(LDFLAGS) -lm

clean-typedbool:
	-rm -f $(TYPEDBOOL_TEST)

.PHONY: test_typedbool clean-typedbool

# ---------------------------------------------------------------------------
# WindowMode(147) 返回值语义（handler 0x43d0d0）
#   make test_windowmode
# ---------------------------------------------------------------------------
WINDOWMODE_TEST = bin/test_windowmode$(EXE)


test_windowmode: $(WINDOWMODE_TEST)

$(WINDOWMODE_TEST): tests/test_windowmode.c src/vm.c src/vm.h $(OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_windowmode.c $(filter-out src/main.o,$(OBJ)) $(LDFLAGS) -lm

clean-windowmode:
	-rm -f $(WINDOWMODE_TEST)

.PHONY: test_windowmode clean-windowmode

# ---------------------------------------------------------------------------
# 标题菜单布局/命中（引擎侧 UI，几何来自原版实测）
#   make test_titlemenu
# ---------------------------------------------------------------------------
TITLEMENU_TEST = bin/test_titlemenu$(EXE)

test_titlemenu: $(TITLEMENU_TEST)

$(TITLEMENU_TEST): tests/test_titlemenu.c src/titlemenu.c src/titlemenu.h | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_titlemenu.c src/titlemenu.c $(LDFLAGS) -lm

clean-titlemenu:
	-rm -f $(TITLEMENU_TEST)

.PHONY: test_titlemenu clean-titlemenu

# ---------------------------------------------------------------------------
# 标题菜单的像素级渲染验证（布局 + gfx_draw_text_line 串起来量墨迹）
#   make test_titlemenu_draw
# ---------------------------------------------------------------------------
TITLEMENU_DRAW_TEST = bin/test_titlemenu_draw$(EXE)

test_titlemenu_draw: $(TITLEMENU_DRAW_TEST)

$(TITLEMENU_DRAW_TEST): tests/test_titlemenu_draw.c src/titlemenu.c src/titlemenu.h $(GFX_OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_titlemenu_draw.c src/titlemenu.c $(GFX_OBJ) $(LDFLAGS) -lm

clean-titlemenu-draw:
	-rm -f $(TITLEMENU_DRAW_TEST)

.PHONY: test_titlemenu_draw clean-titlemenu-draw

# ---------------------------------------------------------------------------
# null / type-0 值模型（pushfalse → FVP_NULL）
#   make test_nullvalue
# ---------------------------------------------------------------------------
NULLVALUE_TEST = bin/test_nullvalue$(EXE)

test_nullvalue: $(NULLVALUE_TEST)

$(NULLVALUE_TEST): tests/test_nullvalue.c src/vm.c src/vm.h src/hcb.c src/fvp.c $(OBJ) | bin
	$(CC) $(CFLAGS) -Isrc -o $@ tests/test_nullvalue.c $(filter-out src/main.o,$(OBJ)) $(LDFLAGS) -lm

clean-nullvalue:
	-rm -f $(NULLVALUE_TEST)

.PHONY: test_nullvalue clean-nullvalue

# ---------------------------------------------------------------------------
# make check —— 一键构建并运行**不需要游戏数据**的全部单元测试。
# CI（.github/workflows/ci.yml）直接跑这个，本地也一样：
#   make check
# 需要游戏数据的验收（compare.py / verify_*.ps1 / run_all.py）不在这里。
# ---------------------------------------------------------------------------
# 不在这里的两个：test_gfx 要 gfx-scene.json（由 verify_gfx.ps1 提供），
# test_snd 要一个 ogg/wav（游戏数据或 work/ 里的样本，都不入库）。
UNIT_TESTS = $(SAVE_TEST) $(SAVEVM_TEST) $(FLAGS_TEST) \
             $(TEXTATTR_TEST) $(THUMB_TEST) $(GFX_MOTION_TEST) \
             $(TIMER_TEST) $(TYPEWRITER_TEST) $(TEX_CACHE_TEST) $(HISTORY_TEST) \
         $(SAVEHIST_TEST) $(SAVETAIL_TEST) \
             $(PRIM_HIT_TEST) $(GLYPH_FALLBACK_TEST) $(MOTION_TEST) \
             $(GFX_XFORM_TEST) \
             $(CONTROL_TEST) $(GRAPHCOLOR_TEST) $(TEXTBUFF_TEST) \
             $(GAIJI_TEST) $(GAIJI_RENDER_TEST) $(TEXTPRIMS_TEST) \
             $(VMMISC_TEST) $(NULLVALUE_TEST) $(TITLEMENU_TEST) $(TITLEMENU_DRAW_TEST) \
             $(SAVELIST_TEST) $(OPENSEQ_TEST) $(SND_FADE_TEST) $(PLATFORM_TEST) $(GAMEMENU_TEST) $(SND_GAIN_TEST) \
             $(TITLEENTER_TEST) $(TITLEBG_TEST)

check: $(UNIT_TESTS)
	@set -e; for t in $(UNIT_TESTS); do \
	    echo "== $$t =="; $$t; \
	done; echo "make check: PASS"

SND_GAIN_TEST = bin/test_snd_gain$(EXE)
GAMEMENU_TEST = bin/test_gamemenu$(EXE)
PLATFORM_TEST = bin/test_platform$(EXE)
SND_FADE_TEST = bin/test_snd_fade$(EXE)
.PHONY: check
