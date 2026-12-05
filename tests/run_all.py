#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_all.py -- one-shot robustness suite for the FVP engine.

Runs, in order:

  1. allocator-selfcheck  proves the fuzz-only OOB detector actually fires
                          (guard build faults, canary build exits 72)
  2. compare.py --run     existing acceptance: byte-identical text vs the
                          frozen Python reference for iroseka.hcb (900k steps)
  3. verify_assets.py --quick
                          existing asset acceptance (BIN/HZC1/INFLATE/HZC1
                          decode against the Python reference)
  4. test_snd (ogg/wav)   existing audio acceptance on the real corpus
  5. test_vm_edge.py      VM boundary conditions (new)
  6. fuzz_hcb.py          malformed .hcb mutation fuzz, in-process + fvm.exe
                          (new, >= 20,000 mutations by default)
  7. fuzz_assets.py       malformed BIN/HZC1/inflate/WAV/Ogg fuzz (new)

Nothing under fvp/src, fvp/tests/*.c (existing) or the Makefile is modified:
the new harnesses are built into fvp/out/fuzz/ from read-only sources, and the
allowed (read-only) existing tests are invoked as-is.

Usage:
    python fvp/tests/run_all.py [--fast] [--only NAMES] [--exclude NAMES]
                               [--list] [--keep] [--json PATH]

Exit code 0 = every non-skipped step passed.
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
OUT = os.path.join(FVP, 'out', 'fuzz')
TMP = os.path.join(OUT, 'tmp')

sys.path.insert(0, HERE)
import harness_build as hb  # noqa: E402
import fuzz_assets as fa  # noqa: E402
import fuzz_hcb as fh  # noqa: E402

PY = sys.executable


def log(msg):
    print(msg)
    sys.stdout.flush()


def tail(text, lines=25):
    rows = text.strip().splitlines()
    return '\n'.join(rows[-lines:])


def has_module(name):
    proc = subprocess.run([PY, '-c', 'import %s' % name],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return proc.returncode == 0


def note_from(output, keys):
    """Pick the most informative summary line, in key priority order."""
    lines = [ln.strip() for ln in output.splitlines() if ln.strip()]
    for key in keys:
        for line in lines:
            if key in line and not line.startswith('base '):
                return line[:120]
    return ''


class Step(object):
    def __init__(self, name, argv, timeout, parsers=(), skip_reason=None,
                 note=''):
        self.name = name
        self.argv = argv
        self.timeout = timeout
        self.parsers = parsers
        self.skip_reason = skip_reason
        self.note = note


def build_steps(args):
    tools = hb.public_tools()
    fvm = tools['fvm']
    test_snd = tools['test_snd']
    game = fa.find_game_dir()
    script = fh.find_script()
    steps = []

    # 1. allocator self-check (built + run by the fuzz scripts too, but listed
    #    explicitly so "0 faults" is not taken on faith).
    steps.append(Step('allocator-selfcheck', None, 120,
                      note='page-guard and canary builds must both fault'))

    # 2. reference equivalence
    compare = os.path.join(HERE, 'compare.py')
    ref = os.path.join(FVP, 'ref', 'ref-900k.txt')
    if not (os.path.isfile(fvm) and os.path.isfile(compare) and
            os.path.isfile(ref) and script):
        steps.append(Step('compare.py --run', None, 0,
                          skip_reason='missing fvm.exe, ref-900k.txt or '
                                      'iroseka.hcb'))
    else:
        steps.append(Step('compare.py --run',
                          [PY, compare, '--run', '--quiet'], 900,
                          note='byte-identical vs Python reference'))

    # 2c. 多游戏兼容性门禁（第二部作品也要能跑、可重复、编码正确）
    vmulti = os.path.join(HERE, 'verify_multigame.py')
    if not (os.path.isfile(fvm) and os.path.isfile(vmulti) and script):
        steps.append(Step('verify_multigame.py', None, 0,
                          skip_reason='missing fvm.exe or iroseka.hcb'))
    else:
        vt_multi = [PY, vmulti]
        if args.fast:
            vt_multi += ['--steps', '300000']
        steps.append(Step('verify_multigame.py', vt_multi, 900,
                          note='two FVP titles: decode, run twice, deterministic, '
                               'JP text ratio'))

    # 2b. coroutine slots must stay behaviour-neutral
    vthreads = os.path.join(HERE, 'verify_threads.py')
    if not (os.path.isfile(fvm) and os.path.isfile(vthreads) and
            os.path.isfile(ref) and script):
        steps.append(Step('verify_threads.py', None, 0,
                          skip_reason='missing fvm.exe, ref-900k.txt or '
                                      'iroseka.hcb'))
    else:
        vt_argv = [PY, vthreads]
        if args.fast:
            vt_argv.append('--fast')
        steps.append(Step('verify_threads.py',
                          vt_argv,
                          900,
                          note='ThreadStart/ThreadExit on/off both byte-exact'))

    # 3. asset acceptance
    verify = os.path.join(HERE, 'verify_assets.py')
    extract = os.path.join(FVP, 'extract', 'graph')
    if not (os.path.isfile(verify) and game and has_module('numpy')):
        steps.append(Step('verify_assets.py --quick', None, 0,
                          skip_reason='verify_assets.py, numpy or the game '
                                      'directory is unavailable'))
    else:
        steps.append(Step('verify_assets.py --quick',
                          [PY, verify, '--quick'], 3600,
                          note='BIN/HZC1/inflate vs Python reference'))

    # 4. audio acceptance (existing test)
    ogg = os.path.join(FVP, 'work', 'bgm001.ogg')
    wav = os.path.join(FVP, 'work', 'se001.wav')
    for label, path in (('test_snd (ogg)', ogg), ('test_snd (wav)', wav)):
        if not (os.path.isfile(test_snd) and os.path.isfile(path)):
            steps.append(Step(label, None, 0,
                              skip_reason='bin/test_snd.exe or %s missing' %
                                          os.path.basename(path)))
        else:
            out_wav = os.path.join(TMP, 'run_all_%s.wav' %
                                   ('ogg' if label.endswith('(ogg)') else 'wav'))
            steps.append(Step(label, [test_snd, path, out_wav], 300,
                              note='decode + mix on the real corpus'))

    # 4b. save layer: synthetic self-test, then real slots (byte-identical)
    test_save = tools['test_save']
    if not os.path.isfile(test_save):
        steps.append(Step('test_save (selftest)', None, 0,
                          skip_reason='bin/test_save.exe missing '
                                      '(run: make test_save)'))
    else:
        steps.append(Step('test_save (selftest)', [test_save], 120,
                          note='synthetic slot/save.bin round-trip + malformed '
                               'input rejection'))
        save_dir = os.path.join(game, 'save') if game else None
        sbin = os.path.join(save_dir, 'save.bin') if save_dir else None
        slots = []
        if save_dir and os.path.isdir(save_dir):
            for n in sorted(os.listdir(save_dir)):
                if (len(n) == 8 and n[0] == 's' and n[1:4].isdigit() and
                        n.endswith('.bin')):
                    slots.append(os.path.join(save_dir, n))
        if sbin and os.path.isfile(sbin) and slots:
            steps.append(Step('test_save (real slots)',
                              [test_save, '--savebin', sbin] + slots, 300,
                              note='%d slots: byte-identical re-serialisation '
                                   'against docs/save-format.md' % len(slots)))
        else:
            steps.append(Step('test_save (real slots)', None, 0,
                              skip_reason='no save/save.bin + save/sNNN.bin '
                                          'under the game directory'))

    # 4c. save.bin -> VM globals bridge
    test_save_vm = tools['test_save_vm']
    if not os.path.isfile(test_save_vm):
        steps.append(Step('test_save_vm (selftest)', None, 0,
                          skip_reason='bin/test_save_vm.exe missing '
                                      '(run: make test_save_vm)'))
    else:
        steps.append(Step('test_save_vm (selftest)', [test_save_vm], 120,
                          note='type mapping / int32 wrap / capacity / stats '
                               'only'))
        if sbin and os.path.isfile(sbin):
            steps.append(Step('test_save_vm (real save.bin)',
                              [test_save_vm, sbin], 300,
                              note='1471 = 145 int + 846 unknown + 480 unset, '
                                   'values vs docs §3.3'))
        else:
            steps.append(Step('test_save_vm (real save.bin)', None, 0,
                              skip_reason='no save/save.bin under the game '
                                          'directory'))

    # 4d. global flag bitmap (FlagGet/FlagSet storage + save.bin seeding)
    test_flags = tools['test_flags']
    TSKIP = tools['test_textskip']
    if not os.path.isfile(test_flags):
        steps.append(Step('test_flags (selftest)', None, 0,
                          skip_reason='bin/test_flags.exe missing '
                                      '(run: make test_flags)'))
    else:
        steps.append(Step('test_flags (selftest)', [test_flags], 120,
                          note='2048-bit map: get/set/clear, bounds, popcount, '
                               'NULL safety'))
        if sbin and os.path.isfile(sbin):
            steps.append(Step('test_flags (real save.bin)',
                              [test_flags, sbin], 300,
                              note='save.bin flag bitmap equals the seeded map '
                                   '(docs §3.5: 0 bits in this title)'))
        else:
            steps.append(Step('test_flags (real save.bin)', None, 0,
                              skip_reason='no save/save.bin under the game '
                                          'directory'))

    # 4e. text window attributes (TextColor/TextSize/TextSpeed storage)
    test_textattr = tools['test_textattr']
    if not os.path.isfile(test_textattr):
        steps.append(Step('test_textattr', None, 0,
                          skip_reason='bin/test_textattr.exe missing '
                                      '(run: make test_textattr)'))
    else:
        steps.append(Step('test_textattr', [test_textattr], 120,
                          note='colour/size/speed clamping, window bounds, '
                               'configured count'))

    # 4f. save thumbnail scaling (1920x1080 BGRA -> 200x113)
    test_thumb = tools['test_thumb']
    if not os.path.isfile(test_thumb):
        steps.append(Step('test_thumb', None, 0,
                          skip_reason='bin/test_thumb.exe missing '
                                      '(run: make test_thumb)'))
    else:
        steps.append(Step('test_thumb', [test_thumb], 120,
                          note='box filter colour/alpha, 2x2 average, real '
                               '1920x1080 -> 200x113'))

    # 4g. UTF-8 -> CP932 / GBK encoding (needed to write save strings)
    test_encode = tools['test_encode']
    if not os.path.isfile(test_encode):
        steps.append(Step('test_encode', None, 0,
                          skip_reason='bin/test_encode.exe missing '
                                      '(run: make test_encode)'))
    else:
        steps.append(Step('test_encode', [test_encode], 120,
                          note='UTF-8 -> CP932/GBK bytes + decode round-trip, '
                               'unmappable -> ?'))

    # 4h. mouse wheel accumulate/take semantics (InputGetWheel, command 36)
    test_wheel = tools['test_wheel']
    if not os.path.isfile(test_wheel):
        steps.append(Step('test_wheel', None, 0,
                          skip_reason='bin/test_wheel.exe missing '
                                      '(run: make test_wheel)'))
    else:
        steps.append(Step('test_wheel', [test_wheel], 120,
                          note='wheel accumulate / take-clears / negative / '
                               'NULL safety'))

    # 4h2. synthetic input mask + menu-key model (fvp_vm_synth_click_mask)
    test_clickmenu = tools.get('test_clickmenu')
    if not test_clickmenu or not os.path.isfile(test_clickmenu):
        steps.append(Step('test_clickmenu', None, 0,
                          skip_reason='bin/test_clickmenu.exe missing '
                                      '(run: make test_clickmenu)'))
    else:
        steps.append(Step('test_clickmenu', [test_clickmenu], 120,
                          note='click mask model: menu_every==0 keeps old '
                               'values; menu_every>0 injects bit 9 on the '
                               '0/N/2N-th click (down and up edges)'))

    # 4h2b. input bit normalization + edges (fvp_input_normalize / fvp_input_edges)
    #      = 原版 0x441680 的别名规则：bit4|bit7 -> bit2（确认）、bit5|bit6 -> bit3（取消）、
    #        禁用清 bit1；位号表见 ref/exe-key-bits.json。
    test_inputbits = tools.get('test_inputbits')
    if not test_inputbits or not os.path.isfile(test_inputbits):
        steps.append(Step('test_inputbits', None, 0,
                          skip_reason='bin/test_inputbits.exe missing '
                                      '(run: make test_inputbits)'))
    else:
        steps.append(Step('test_inputbits', [test_inputbits], 120,
                          note='input bit normalization (0x441680 aliases: '
                               'bit4|bit7->bit2, bit5|bit6->bit3, disabled '
                               'clears bit1), press/release edges, bit25 passthru'))

    # 4h3. typed_bool: comparison representation + jmpcond false test
    test_typedbool = tools.get('test_typedbool')
    if not test_typedbool or not os.path.isfile(test_typedbool):
        steps.append(Step('test_typedbool', None, 0,
                          skip_reason='bin/test_typedbool.exe missing '
                                      '(run: make test_typedbool)'))
    else:
        steps.append(Step('test_typedbool', [test_typedbool], 120,
                          note='comparisons push FVP_BOOL; jmpcond judges by '
                               'type only (int 0 is true, 0x3AD0F artifact)'))

    # 4h4. WindowMode(147) return-value semantics (handler 0x43d0d0)
    test_windowmode = tools.get('test_windowmode')
    if not test_windowmode or not os.path.isfile(test_windowmode):
        steps.append(Step('test_windowmode', None, 0,
                          skip_reason='bin/test_windowmode.exe missing '
                                      '(run: make test_windowmode)'))
    else:
        steps.append(Step('test_windowmode', [test_windowmode], 120,
                          note='mode 0/1 set+return the state, mode 2 queries '
                               'it (-1 when the state is 2); script 0x5BDA5 '
                               'needs the return value'))

    # 4h4b. bytecode dispatcher table (0x4815E0, 40 opcodes registered at 0x4463E0)
    veo = os.path.join(HERE, 'verify_exe_vm_opcodes.py')
    steps.append(Step('verify_exe_vm_opcodes.py', [PY, '-X', 'utf8', veo], 300,
                      note='opcode table 0x4815E0: exactly 40 entries (0x00..0x27), '
                           '40 distinct handlers, 0x28..0xFF never registered; '
                           'matches src/hcb.c fvp_opname[40]'))

    # 4h4c. shell frame clock model (--frame-every): virtual clock really advances
    vfc = os.path.join(HERE, 'verify_frame_clock.py')
    steps.append(Step('verify_frame_clock.py', [PY, '-X', 'utf8', vfc], 900,
                      note='--frame-every advances the virtual clock every N '
                           'steps (frames*16ms == virtual_ms), script-side '
                           'TimerGet becomes non-zero, and the default path '
                           'emits no timer-get at all'))

    # 4h4d. desktop shell wall clock (--wall-clock): real frame ms -> virtual clock
    vwc = os.path.join(HERE, 'verify_wall_clock.py')
    steps.append(Step('verify_wall_clock.py', [PY, '-X', 'utf8', vwc], 900,
                      note='fvp.exe --wall-clock feeds real frame time into the '
                           'virtual clock so script-side TimerGet becomes '
                           'non-zero (7396 lines), while the default path emits '
                           'none'))

    # 4h4e. end-to-end click hit (raw mouse-left bit + cursor -> script PrimHit)
    vch = os.path.join(HERE, 'verify_click_hit.py')
    steps.append(Step('verify_click_hit.py', [PY, '-X', 'utf8', vch], 900,
                      note='raw bit 0x10 + cursor on a title item makes the '
                           'script\'s own PrimHit select it (g101=1), globals '
                           'identical to injecting derived bit2, and moving the '
                           'cursor off the item selects nothing'))

    # 4h4f. title items one by one: rects 1501/1508/1522/1529 + 1515 blanked by script
    vti = os.path.join(HERE, 'verify_title_items.py')
    steps.append(Step('verify_title_items.py', [PY, '-X', 'utf8', vti], 900,
                      note='four title items hit their own prim at their own '
                           'rect (1501 start / 1508 continue / 1522 option / '
                           '1529 end), and the third slot 1515 is blanked by the '
                           'script itself via GraphLoad(type=0), not a shell bug'))

    # 4h4g. real click -> title selection -> story (three-way control)
    vcs = os.path.join(HERE, 'verify_click_to_story.py')
    steps.append(Step('verify_click_to_story.py', [PY, '-X', 'utf8', vcs],
                      1200,
                      note='a real raw-bit mouse click on the title item selects '
                           'it (g101=1); adding a constant InputGetState bit1 '
                           'then enters the story (g163=2000, 2 text lines); '
                           'off-item and no-bit1 controls both stay at zero'))

    # 4h4g2. which input bits advance the dialogue text (A1 closed)
    vab = os.path.join(HERE, 'verify_advance_bits.py')
    steps.append(Step('verify_advance_bits.py', [PY, '-X', 'utf8', vab], 1200,
                      note='0x3AB0D wait loop: advance = InputGetDown bits '
                           '2/8/10 or wheel-down (0x3AFAC..0x3AFD5), landing '
                           '0x3B01B; CTRL bit1 early-return via 0x3D55C; UP bit9 '
                           'opens the script menu (0x3CD9C). Static 61-assert '
                           'check plus runtime positive/negative probes'))

    # 4h4g3. every-frame UI subsystem block (A2-1 first slice)
    vus = os.path.join(HERE, 'verify_ui_subsystems.py')
    steps.append(Step('verify_ui_subsystems.py', [PY, '-X', 'utf8', vus], 600,
                      note='0x43F600 per-frame block: 11 inline objects (alpha tween, '
                           'frame anim, move/rotate/scale/z tweens, lip-sync frames, '
                           'prim flag sweep, snow x2) with pool sizes from '
                           'ref/exe-engine-objects.json; prim field offsets '
                           'cross-checked against the command handlers'))

    # 4h4g4. backlog wheel diff (A2-2 closed)
    vbw = os.path.join(HERE, 'verify_backlog_wheel.py')
    steps.append(Step('verify_backlog_wheel.py', [PY, '-X', 'utf8', vbw], 1200,
                      note='recall executor 0x692E3: g930 += InputGetWheel (only in the '
                           'arg=true call), 120 per notch, g921 is the first visible row '
                           'index (0..g920-5); runtime -240 -> g921 93, -120 then +120 -> 95, '
                           'pctrace shows 0x692F2/0x6939A and no close path'))

    # 4h4g5. backlog 5-row geometry (A2-3 closed)
    vbg = os.path.join(HERE, 'verify_backlog_geometry.py')
    steps.append(Step('verify_backlog_geometry.py', [PY, '-X', 'utf8', vbg], 900,
                      note='recall 5 rows: groups 2530..2534 carry Y = garr924[i] = '
                           '210*(4-i) (pitch 210 px), row bg 2516..2520, text 2539..2543 at '
                           '(582,40) layer 20..24, name plates 2551..2555 at (100,20); '
                           'verified with --exe-cmp (legacy polarity stacks the rows at y=0)'))

    # 4h4g6. TextSkip(127) full chain (A1-2 closed)
    vts = os.path.join(HERE, 'verify_textskip.py')
    steps.append(Step('verify_textskip.py', [PY, '-X', 'utf8', vts], 900,
                      note='TextSkip(127): handler 0x43CDD0 stores mode 0..3 into tw+0x5D7; '
                           'consumer 0x431084..0x4310AC maps bit0->0x90 (mouse-left|RETURN), '
                           'bit1->0x60 (mouse-right|ESC) and latches tw+0x5D8 on press edges; '
                           'script has 4 call sites; runtime wheel-down -> g159 -> '
                           'TextSkip(0,0) -> clear (13/13/13)'))

    # 4h4g7. cursor transform fields (A3-4 closed)
    vct = os.path.join(HERE, 'verify_cursor_transform.py')
    steps.append(Step('verify_cursor_transform.py', [PY, '-X', 'utf8', vct], 600,
                      note='0x4415A0 forward (ScreenToClient + x*app+0x60/app+0x68 + '
                           'y*app+0x64/app+0x6C + canvas bounds) and 0x4417C0 inverse '
                           '(ClientToScreen + SetCursorPos) prove app+0x60/0x64 are the '
                           'canvas size and app+0x68/0x6C the on-screen display size; '
                           'the shell mapping keeps a unit test (offset subtraction diverges)'))

    # 4h4g8. g81 = system-menu confirm lock (A3-3 closed)
    vg81 = os.path.join(HERE, 'verify_g81.py')
    steps.append(Step('verify_g81.py', [PY, '-X', 'utf8', vg81], 900,
                      note='g81 semantics: writers 0x578D0 (set, only in the 0x577C8 '
                           'arg1==3 branch after a re-entry guard) and 0x57F54 (clear on '
                           'close); readers 0x578BF (self guard), 0x5974C (title loop skips '
                           'input while set), 0x5C0E6 (quit condition); busy flags g1593..g1599'))

    # 4h4g9. prim chain fields + exit-group boundary (A3-1/A3-2 closed)
    vpc = os.path.join(HERE, 'verify_prim_chain.py')
    steps.append(Step('verify_prim_chain.py', [PY, '-X', 'utf8', vpc], 600,
                      note='prim+0x0A = parent id, 0x0E/0x10 = next/prev sibling, '
                           '0x2A/0x2C = first/last child (PrimGroupIn 0x43D6D0, PrimGroupOut '
                           '0x437960, insert 0x438E20); prim+0x0C is the graph id; '
                           'PrimExitGroup(72) writes engine+0x651D64 which the parent walk '
                           '0x43B8D0 stops at (0x43B90E)'))

    # 4h4g10. command return-type audit (A1-4 closed)
    vcr = os.path.join(HERE, 'verify_command_returns.py')
    steps.append(Step('verify_command_returns.py', [PY, '-X', 'utf8', vcr], 600,
                      note='thread+0x814 is the return Variant type byte (1 = bool): only '
                           'AudioState(3)/DissolveWait(15)/FlagGet(18)/MotionMoveS2Test(56)/'
                           'PrimHit(76)/TextPrint(123) return bool; three movb $0 stores are '
                           'thread resets; PrimHit/AudioState/FlagGet now use fvp_vm_make_bool'))

    # 4h4g11. motion commands -> tween pools (A2-1 closed)
    vmp = os.path.join(HERE, 'verify_motion_pools.py')
    steps.append(Step('verify_motion_pools.py', [PY, '-X', 'utf8', vmp], 600,
                      note='20 Motion*/Lip* commands each add their pool address into ecx: '
                           'alpha 0x651E04, frame 0x65380C, move 0x65BA54, rotate 0x679A5C, '
                           'scale 0x67CE64, z 0x680A6C, lip-sync 0x683E74; subsystem #1 is an '
                           '8-slot clipped alpha blit (0x42D330 -> 0x429950/0x429700)'))

    # 4h4h. globals dump formats: both shells parse through scripts/read_globals.py
    vgf = os.path.join(HERE, 'verify_globals_format.py')
    steps.append(Step('verify_globals_format.py', [PY, '-X', 'utf8', vgf], 1200,
                      note='desktop writes "index type value" while headless '
                           'writes "index value"; read_globals.parse_globals '
                           'handles both, and with a real click both shells '
                           'reach the story state (g163=2000)'))

    # 4h5. pctrace-hits.py tool gate (pc histogram over a --pctrace file)
    vph = os.path.join(HERE, 'verify_pctrace_hits.py')
    steps.append(Step('verify_pctrace_hits.py', [PY, '-X', 'utf8', vph], 120,
                      note='single/range counts, --top, --require exit codes'))

    # 4h6. title -> story handoff (click bit 2 / 0x0D; needs the game data)
    vts = os.path.join(HERE, 'verify_title_start.py')
    steps.append(Step('verify_title_start.py', [PY, '-X', 'utf8', vts], 900,
                      note='typed-bool + click-mask 0x0D starts the story '
                           '(g10/g74 cleared); 0x0B does not'))

    # 4h8. text prim alpha semantics: alpha==0 draws nothing (exe 0x42AE68)
    test_textalpha = tools.get('test_textalpha')
    if not test_textalpha or not os.path.isfile(test_textalpha):
        steps.append(Step('test_textalpha', None, 0,
                          skip_reason='bin/test_textalpha.exe missing '
                                      '(run: make test_textalpha)'))
    else:
        steps.append(Step('test_textalpha', [test_textalpha], 60,
                          note='alpha==0 must not draw; 128/255 must draw; '
                               'draw==0 skips; alpha==0 frame equals the '
                               'no-text frame byte for byte'))

    # 4h11. Win32 desktop shell end-to-end (slow: ~45s; needs game data)
    vws = os.path.join(HERE, 'verify_win32_shell.py')
    steps.append(Step('verify_win32_shell.py', [PY, '-X', 'utf8', vws], 400,
                      note='fvp.exe --run-seconds: text layers 0/8 receive text, '
                           'history>0, no unimplemented commands, screenshot size'))

    # 4h10. frame-map.py tool gate (merge hash log + text-prim dump)
    vfm = os.path.join(HERE, 'verify_frame_map.py')
    steps.append(Step('verify_frame_map.py', [PY, '-X', 'utf8', vfm], 120,
                      note='step intersection, fnv/geometry mapping, summary '
                           'counts, --min-step / --max-frames'))

    # 4h10z. BACKLOG interaction: injecting input bit 3 changes the recall UI
    #        state global g117 (3 vs 11) - the first machine-checkable
    #        evidence that the recall screen reacts to input.
    steps.append(Step('verify_backlog_interaction.py',
                      [PY, os.path.join(HERE, 'verify_backlog_interaction.py')],
                      1800, note='input bit 3 -> g117 3/11'))

    # 4h11a2. wheel delivery: the synthetic InputGetWheel delta really reaches the
    #         script (FVP_DBG_WHEEL shows a non-zero take); scrolling itself is
    #         gated by the script's own bounds branch.
    steps.append(Step('verify_wheel_delivery.py',
                      [PY, os.path.join(HERE, 'verify_wheel_delivery.py')], 900,
                      note='InputGetWheel delta reaches the script'))

    # 4h10y. title advance: which input bit makes the title menu select item 1
    #        (bit2/bit8 do; bit3..bit7 do not; bit9 opens the system menu)
    steps.append(Step('verify_title_advance.py',
                      [PY, os.path.join(HERE, 'verify_title_advance.py')], 1200,
                      note='bit2/bit8 -> g101=1 + story text'))

    # 4h11a. BACKLOG render: the root-prim-as-group fix (round 423) makes the
    #        recall screen actually appear in headless frames
    steps.append(Step('verify_backlog_render.py',
                      [PY, os.path.join(HERE, 'verify_backlog_render.py')], 900,
                      note='recall UI renders (brightness/non-black/differs)'))

    # 4h11b. TextSkip(127) consumer: mode bits -> input bits {0x90}/{0x60} (0x431084..0x4310AC)
    steps.append(Step('test_textskip', [TSKIP, ], 120,
                      note='skip-mode bit0/bit1 vs input mask 0x90/0x60'))

    # 4h12. standing-sprite placement baseline (--sprite-anchor bottom, two settled frames)
    vsa = os.path.join(HERE, 'verify_sprite_anchor.py')
    steps.append(Step('verify_sprite_anchor.py', [PY, '-X', 'utf8', vsa], 900,
                      note='bottom anchor frozen on two alpha=255 sprite frames '
                           '(sha256 only, no images); centre must differ'))

    # 4h9. render determinism (per-frame canvas fingerprints, needs game data)
    vrd = os.path.join(HERE, 'verify_render_determinism.py')
    steps.append(Step('verify_render_determinism.py', [PY, '-X', 'utf8', vrd],
                      1800, note='two runs must produce identical per-frame '
                                 'canvas fingerprints; sha256 matches baseline'))

    # 4h7. text-prim geometry determinism (needs the game data + font atlas)
    vtp = os.path.join(HERE, 'verify_text_prims.py')
    steps.append(Step('verify_text_prims.py', [PY, '-X', 'utf8', vtp], 1800,
                      note='dump-text-prims is byte-identical across runs; '
                           'tw/abs/size in range; sha256 matches the baseline'))

    # 4i. animation tween core (Motion* timeline math, not wired to gfx yet)
    test_motion = tools['test_motion']
    if not os.path.isfile(test_motion):
        steps.append(Step('test_motion', None, 0,
                          skip_reason='bin/test_motion.exe missing '
                                      '(run: make test_motion)'))
    else:
        steps.append(Step('test_motion', [test_motion], 120,
                          note='lerp timeline, zero/negative duration, reap, '
                               'multi-tween, NULL safety'))

    # 4i2. Control* / Cursor* state (ControlMask 8 / ControlPulse 9 /
    #      CursorChange 10 / CursorMove 11): type-driven validation only.
    test_control = tools.get('test_control')
    if not test_control or not os.path.isfile(test_control):
        steps.append(Step('test_control', None, 0,
                          skip_reason='bin/test_control.exe missing '
                                      '(run: make test_control)'))
    else:
        steps.append(Step('test_control', [test_control], 120,
                          note='mask/pulse/cursor state: type-vs-value rules, '
                               '0..3 clamp, NULL args, per-command counters'))

    # 4i3. GraphRGB(23) / SysProjFolder(109) state (recorded, not rendered)
    test_graphcolor = tools.get('test_graphcolor')
    if not test_graphcolor or not os.path.isfile(test_graphcolor):
        steps.append(Step('test_graphcolor', None, 0,
                          skip_reason='bin/test_graphcolor.exe missing '
                                      '(run: make test_graphcolor)'))
    else:
        steps.append(Step('test_graphcolor', [test_graphcolor], 120,
                          note='graph slot RGB: 0..0xFFF slot, 0..200 '
                               'components with 100 fallback; project folder '
                               'string'))

    # 4i4. TextBuff(110) text-window buffer sizes (recorded, not applied)
    test_textbuff = tools.get('test_textbuff')
    if not test_textbuff or not os.path.isfile(test_textbuff):
        steps.append(Step('test_textbuff', None, 0,
                          skip_reason='bin/test_textbuff.exe missing '
                                      '(run: make test_textbuff)'))
    else:
        steps.append(Step('test_textbuff', [test_textbuff], 120,
                          note='TextBuff 110: window 0..31, 8/8 defaults, '
                               '0..0x400 range, whole command dropped >0x400'))

    # 4i0. syscall 覆盖率审计（静态扫四个 switch，缺口数不许变大）
    cov = os.path.join(FVP, 'scripts', 'check-commands.py')
    if not os.path.isfile(cov):
        steps.append(Step('check-commands.py', None, 0,
                          skip_reason='scripts/check-commands.py missing'))
    else:
        steps.append(Step('check-commands.py', [PY, cov], 60,
                          note='148 command ids: handler / generic *Test / '
                               'documented no-op; missing count ratcheted'))

    # 4i5. GaijiLoad(21) / V3DMotion(142): parameter checks + recording
    test_gaiji = tools.get('test_gaiji')
    if not test_gaiji or not os.path.isfile(test_gaiji):
        steps.append(Step('test_gaiji', None, 0,
                          skip_reason='bin/test_gaiji.exe missing '
                                      '(run: make test_gaiji)'))
    else:
        steps.append(Step('test_gaiji', [test_gaiji], 120,
                          note='GaijiLoad 21: strings + size 12..64; '
                               'V3DMotion 142: time 1..300000, mode 1..5'))

    # 4i6. GaijiLoad(21) rendering: registry + "character replaced by an image"
    test_gaiji_render = tools.get('test_gaiji_render')
    if not test_gaiji_render or not os.path.isfile(test_gaiji_render):
        steps.append(Step('test_gaiji_render', None, 0,
                          skip_reason='bin/test_gaiji_render.exe missing '
                                      '(run: make test_gaiji_render)'))
    else:
        steps.append(Step('test_gaiji_render', [test_gaiji_render], 120,
                          note='gaiji registry: codepoint -> graph slot image, '
                               'scaled draw at the text position, re-register '
                               'replaces, empty slot draws nothing'))

    # 4i7. Rand(92) / TextRepaint(124)
    test_vmmisc = tools.get('test_vmmisc')
    if not test_vmmisc or not os.path.isfile(test_vmmisc):
        steps.append(Step('test_vmmisc', None, 0,
                          skip_reason='bin/test_vmmisc.exe missing '
                                      '(run: make test_vmmisc)'))
    else:
        steps.append(Step('test_vmmisc', [test_vmmisc], 120,
                          note='Rand 92: 0..0x7FFF + deterministic per run; '
                               'TextRepaint 124: counter only'))

    # 4i8. null / type-0 值模型（pushfalse → FVP_NULL）
    test_nullvalue = tools.get('test_nullvalue')
    if not test_nullvalue or not os.path.isfile(test_nullvalue):
        steps.append(Step('test_nullvalue', None, 0,
                          skip_reason='bin/test_nullvalue.exe missing '
                                      '(run: make test_nullvalue)'))
    else:
        steps.append(Step('test_nullvalue', [test_nullvalue], 120,
                          note='FVP_NULL = 原版 Variant type 0: pushfalse '
                               'pushes null, null == int 0 in eq/cmp/str, '
                               'LipAnim/LipSync/ControlMask/CursorShow null '
                               'branches reachable, end-to-end 0x09 decode'))

    # 4i9. 标题菜单布局/命中（几何来自原版实测）
    test_titlemenu = tools.get('test_titlemenu')
    if not test_titlemenu or not os.path.isfile(test_titlemenu):
        steps.append(Step('test_titlemenu', None, 0,
                          skip_reason='bin/test_titlemenu.exe missing '
                                      '(run: make test_titlemenu)'))
    else:
        steps.append(Step('test_titlemenu', [test_titlemenu], 120,
                          note='engine-side title menu: 5 items right-aligned '
                               'to x=1769, pitch 100, ink 42px, hover/click '
                               'hit bands'))

    # 4i10. 标题菜单的像素级渲染验证（布局 + gfx_draw_text_line 量墨迹）
    test_titlemenu_draw = tools.get('test_titlemenu_draw')
    if not test_titlemenu_draw or not os.path.isfile(test_titlemenu_draw):
        steps.append(Step('test_titlemenu_draw', None, 0,
                          skip_reason='bin/test_titlemenu_draw.exe missing '
                                      '(run: make test_titlemenu_draw)'))
    else:
        steps.append(Step('test_titlemenu_draw', [test_titlemenu_draw], 120,
                          note='title menu drawn on a 1920x1080 canvas: ink '
                               'right edge ~1769, pitch 100, ink height 40..56, '
                               'hit test matches layout'))

    # 4i11. 标题进场动画的底层：缩放直贴 + 脚本补间收敛到静态绘制
    test_gfx_xform = tools.get('test_gfx_xform')
    if not test_gfx_xform or not os.path.isfile(test_gfx_xform):
        steps.append(Step('test_gfx_xform', None, 0,
                          skip_reason='bin/test_gfx_xform.exe missing '
                                      '(run: make test_gfx_xform)'))
    else:
        steps.append(Step('test_gfx_xform', [test_gfx_xform], 120,
                          note='title entrance animation primitives: identity '
                               'xform == static draw byte for byte, script '
                               'tweens (alpha 0..255 / scale 10000..1000, 1400 '
                               'ms, mode 3) converge to the static frame'))

    # 4i12. 原版 GDI 绘制协议（cp932 + GGO_BITMAP 1bpp）——Windows 专属
    test_gdi_ggo = tools.get('test_gdi_ggo')
    if not test_gdi_ggo or not os.path.isfile(test_gdi_ggo):
        steps.append(Step('test_gdi_ggo', None, 0,
                          skip_reason='bin/test_gdi_ggo.exe missing '
                                      '(run: make test_gdi_ggo)'))
    else:
        steps.append(Step('test_gdi_ggo', [test_gdi_ggo], 120,
                          note='original GDI protocol: binary 1bpp mask, '
                               'gmCellIncX advances, cp932-only (ref/exe-gdi-params.json)'))

    # 4i11. Continue 的存档列表（时间戳/章节名/缩略图，只读）
    test_savelist = tools.get('test_savelist')
    if not test_savelist or not os.path.isfile(test_savelist):
        steps.append(Step('test_savelist', None, 0,
                          skip_reason='bin/test_savelist.exe missing '
                                      '(run: make test_savelist)'))
    else:
        steps.append(Step('test_savelist', [test_savelist], 120,
                          note='continue save list: slot file -> timestamp/'
                               'chapter/line decoded, row text, hit bands, cap'))

    # 4i12. 开场序列时间轴（logo 淡入 -> 停留 -> 淡出 -> 白场）
    test_openseq = tools.get('test_openseq')
    if not test_openseq or not os.path.isfile(test_openseq):
        steps.append(Step('test_openseq', None, 0,
                          skip_reason='bin/test_openseq.exe missing '
                                      '(run: make test_openseq)'))
    else:
        steps.append(Step('test_openseq', [test_openseq], 60,
                          note='opening sequence timeline: phase boundaries, '
                               'alpha monotonic/bounded, clamping'))

    # 4j. motion wired into gfx (disabled by default -> old frames unaffected)
    test_titlebg = tools['test_titlebg']
    if not os.path.isfile(test_titlebg):
        steps.append(Step('test_titlebg', None, 0,
                          skip_reason='bin/test_titlebg.exe missing '
                                      '(run: make test_titlebg)'))
    else:
        steps.append(Step('test_titlebg', [test_titlebg], 120,
                          note='title background zoom timeline (hoshimemo '
                               '2000->1000 per-mille over 40000 ms, ease 3)'))

    test_titleenter = tools['test_titleenter']
    if not os.path.isfile(test_titleenter):
        steps.append(Step('test_titleenter', None, 0,
                          skip_reason='bin/test_titleenter.exe missing '
                                      '(run: make test_titleenter)'))
    else:
        steps.append(Step('test_titleenter', [test_titleenter], 120,
                          note='title entrance per-element timeline (logo '
                               '2000/2000, menu 2400+40i, copyright 2560/820, '
                               'total 4000 ms)'))

    test_gfx_motion = tools['test_gfx_motion']
    if not os.path.isfile(test_gfx_motion):
        steps.append(Step('test_gfx_motion', None, 0,
                          skip_reason='bin/test_gfx_motion.exe missing '
                                      '(run: make test_gfx_motion)'))
    else:
        steps.append(Step('test_gfx_motion', [test_gfx_motion], 120,
                          note='disabled = no movement; enabled = lerp to '
                               'midpoint/target for xy/alpha/scale'))

    # 4k. texture cache LRU cap (long runs must not grow without bound)
    test_tex_cache = tools.get('test_tex_cache')
    if not test_tex_cache or not os.path.isfile(test_tex_cache):
        steps.append(Step('test_tex_cache', None, 0,
                          skip_reason='bin/test_tex_cache.exe missing '
                                      '(run: make test_tex_cache)'))
    else:
        steps.append(Step('test_tex_cache', [test_tex_cache], 120,
                          note='cap evicts LRU refs==0 entries only; '
                               'referenced images survive'))

    # 4l. engine timers (TimerSet/TimerGet/TimerSuspend)
    test_timer = tools.get('test_timer')
    if not test_timer or not os.path.isfile(test_timer):
        steps.append(Step('test_timer', None, 0,
                          skip_reason='bin/test_timer.exe missing '
                                      '(run: make test_timer)'))
    else:
        steps.append(Step('test_timer', [test_timer], 120,
                          note='16 timers: set/elapsed/percent/clamp/overflow'))

    # 4m. typewriter (逐字显示，默认关闭 -> 像素基线不变)
    test_typewriter = tools.get('test_typewriter')
    if not test_typewriter or not os.path.isfile(test_typewriter):
        steps.append(Step('test_typewriter', None, 0,
                          skip_reason='bin/test_typewriter.exe missing '
                                      '(run: make test_typewriter)'))
    else:
        steps.append(Step('test_typewriter', [test_typewriter], 120,
                          note='off = fully shown; on = per-char by TextSpeed; '
                               'UTF-8 bounds, speed 0, multi-window'))

    # 4n. 台词历史（HistorySet 26 / HistoryGet 25 的环形缓冲）
    test_history = tools.get('test_history')
    if not test_history or not os.path.isfile(test_history):
        steps.append(Step('test_history', None, 0,
                          skip_reason='bin/test_history.exe missing '
                                      '(run: make test_history)'))
    else:
        steps.append(Step('test_history', [test_history], 120,
                          note='100-slot ring: count cap, pos wrap, slot = pos-idx, '
                               'kind/type filters, NULL safety'))

    # 4n3. 槽尾动态字符串表（位置 = 0x163A0 + 全局变量字节数：src/savetail.c）
    test_savetail = tools.get('test_savetail')
    if not test_savetail or not os.path.isfile(test_savetail):
        steps.append(Step('test_savetail', None, 0,
                          skip_reason='bin/test_savetail.exe missing '
                                      '(run: make test_savetail)'))
    else:
        steps.append(Step('test_savetail', [test_savetail], 120,
                          note='slot-tail dynamic string table: header (thread '
                               'index 0x20 + non-empty count) located at '
                               '0x163A0 + globals_bytes = 0x19408 in the 6 real '
                               'saves, not a fixed offset; 0/1549/100 globals '
                               'synthetic cases, empty table, malformed inputs '
                               'and two-candidate ambiguity rejected'))

    # 4n2. 槽尾台词历史环（读档 step-2 第一段：src/savehist.c）
    test_savehist = tools.get('test_savehist')
    if not test_savehist or not os.path.isfile(test_savehist):
        steps.append(Step('test_savehist', None, 0,
                          skip_reason='bin/test_savehist.exe missing '
                                      '(run: make test_savehist)'))
    else:
        steps.append(Step('test_savehist', [test_savehist], 120,
                          note='slot-tail dialogue history ring: synthetic '
                               'locate/parse, malformed inputs rejected, '
                               'count==100 treated as ambiguous, apply into '
                               'FvpHistory; real s905 slot -> count=11/pos=10'))

    # 4o. 命中测试（PrimHit 76 → gfx_prim_hit）
    test_prim_hit = tools.get('test_prim_hit')
    if not test_prim_hit or not os.path.isfile(test_prim_hit):
        steps.append(Step('test_prim_hit', None, 0,
                          skip_reason='bin/test_prim_hit.exe missing '
                                      '(run: make test_prim_hit)'))
    else:
        steps.append(Step('test_prim_hit', [test_prim_hit], 120,
                          note='parent-chain offsets, draw gating, min(prim,image) WH, '
                               'UV clip, open right/bottom edges, group recursion'))

    # 4p. 跨图集字形兜底（缺字时缩放取别的图集，不再画豆腐块）
    test_glyph_fallback = tools.get('test_glyph_fallback')
    if not test_glyph_fallback or not os.path.isfile(test_glyph_fallback):
        steps.append(Step('test_glyph_fallback', None, 0,
                          skip_reason='bin/test_glyph_fallback.exe missing '
                                      '(run: make test_glyph_fallback)'))
    else:
        steps.append(Step('test_glyph_fallback', [test_glyph_fallback], 120,
                          note='hit / scaled fallback / tofu counters, '
                               'per-render reset'))

    # 5. VM edges
    vm_edge = os.path.join(HERE, 'test_vm_edge.py')
    guard = hb.find_cc()
    steps.append(Step('test_vm_edge.py', [PY, vm_edge], 900,
                      note='43 boundary cases, fvm.exe + fvm_guard.exe'))

    # 6. HCB fuzz
    fuzz_hcb = os.path.join(HERE, 'fuzz_hcb.py')
    hcb_argv = [PY, fuzz_hcb]
    if args.fast:
        hcb_argv.append('--fast')
    steps.append(Step('fuzz_hcb.py%s' % (' --fast' if args.fast else ''),
                      hcb_argv, 3600,
                      skip_reason=None if guard else
                      'gcc unavailable: in-process harness cannot be built',
                      note='>= 20,000 mutations + fvm.exe E2E'))

    # 6.4 与原版实拍帧的回归（缺语料时自己打印 SKIP 并返回 0）
    #     这条门禁要 Pillow：没有的话它会打印 "SKIP (Pillow unavailable)" 然后
    #     返回 0 —— 在报告里就会冒充 PASS（第 29 轮发现：用不带 Pillow 的解释器
    #     跑套件时，这条"权威像素对照"一直是 0.1 s 的假绿）。所以这里先判依赖，
    #     缺了就明确记 SKIP，让报告如实显示"没跑"。
    vvo = os.path.join(HERE, 'verify_vs_original.py')
    if has_module('PIL'):
        steps.append(Step('verify_vs_original.py', [PY, vvo], 900,
                          skip_reason=None,
                          note='title screen vs the original capture: mean abs '
                               'diff baseline'))
    else:
        steps.append(Step('verify_vs_original.py', None, 0,
                          skip_reason='Pillow unavailable: the gate compares '
                                      'against the real captures and would '
                                      'self-skip, so it is reported as SKIP '
                                      'instead of a false PASS'))

    # 6.45 原版 exe 的 GDI 绘制协议（静态提取；缺 exe/静态分析时自己 SKIP）
    vgp = os.path.join(HERE, 'verify_exe_gdi_params.py')
    steps.append(Step('verify_exe_gdi_params.py', [PY, vgp], 300,
                      skip_reason=None,
                      note='static extraction of the original GDI text protocol '
                           '(charset/GGO format/MAT2) must stay byte-identical'))

    # 6.47 脚本侧实参审计（命令表 argc 与真实调用点对账；缺 HCB 时自己 SKIP）
    vsa = os.path.join(HERE, 'verify_script_argc.py')
    steps.append(Step('verify_script_argc.py', [PY, '-X', 'utf8', vsa], 900,
                      skip_reason=None,
                      note='command-table argc cross-checked against real call '
                           'sites in both works (TitleMenu = 1 bool; 3 known '
                           'expression-temp anomalies)'))

    # 6.475 章节系统（第 142 轮：17 个章体 + 调度器 global[106] + 章末按路线值选线；
    #       缺 HCB 时自己 SKIP，只校验冻结 JSON）
    vsc = os.path.join(HERE, 'verify_script_chapters.py')
    steps.append(Step('verify_script_chapters.py', [PY, '-X', 'utf8', vsc], 900,
                      skip_reason=None,
                      note='chapter bodies + dispatcher switch 1..12/100/101..105 '
                           '+ route select by min(global[867..870])'))

    # 6.476 脚本运行库三族（第 143 轮：732 立绘差分包装 + 57 背景装载 + 11 说话者；
    #       缺 HCB 时自己 SKIP，只校验冻结 JSON）
    vsl = os.path.join(HERE, 'verify_script_library.py')
    steps.append(Step('verify_script_library.py', [PY, '-X', 'utf8', vsl], 900,
                      skip_reason=None,
                      note='732 asset wrappers share one shape (own flag global), 57 '
                           'background loaders write global[62], 11 speaker name plates'))

    # 6.477 生成包装器四族（第 144 轮：674 立绘语句 + 42 BGM + 9 setter + 10 空函数；
    #       缺 HCB 时自己 SKIP，只校验冻结 JSON）
    vsw = os.path.join(HERE, 'verify_script_wrappers.py')
    steps.append(Step('verify_script_wrappers.py', [PY, '-X', 'utf8', vsw], 900,
                      skip_reason=None,
                      note='674 display-statement wrappers call 0x474AD with 4 constants + '
                           '9 forwarded args; 42 BGM wrappers call 0x41C24'))

    # 6.478 立绘槽表（第 162 轮：角色 id → 槽 → 一整组全局；缺 HCB 时只校验冻结 JSON）
    vss = os.path.join(HERE, 'verify_script_sprite_slots.py')
    steps.append(Step('verify_script_sprite_slots.py', [PY, '-X', 'utf8', vss], 900,
                      skip_reason=None,
                      note='12 sprite slots: role id -> slot k -> g[290+k] state / '
                           'g[316+k] page / g[329+k] coord / g[446+k] param / '
                           'g[651+7k..657+7k] geometry / prim 100+2k,101+2k / '
                           'g[433+k] parts / g[511+k] motion group; role 6 and '
                           'slot 5 are empty, slots 13..19 are spare'))

    # 6.479 立绘退场切换器 + 背景特效线程（第 164-165 轮；缺 HCB 时只校验冻结 JSON）
    vsa = os.path.join(HERE, 'verify_script_sprite_anim.py')
    steps.append(Step('verify_script_sprite_anim.py', [PY, '-X', 'utf8', vsa], 900,
                      skip_reason=None,
                      note='0x4AC89 exit switcher: per role g[290+k]=3, g[563+k]=false, '
                           'g[446+k]=arg1, toggle g[316+k]; 0x43EDE effect thread: base '
                           'vector g[459+4k..462+4k] = x/y/z/angle, frame map 6..10 / '
                           '23..27 / 28..32, only 10 roles have a branch'))

    # 6.4791 线程入口口径 + g74 四值（第 219 轮订正：ThreadStart 口径 39 站点/24 入口/
    # 19 个零调用入口；3 个 prim id 数值巧合归入零调用桶；g74 = -1/0/1/3）
    vte = os.path.join(HERE, 'verify_script_thread_entries.py')
    steps.append(Step('verify_script_thread_entries.py',
                      [PY, '-X', 'utf8', vte], 900,
                      skip_reason=None,
                      note='thread entries are only the literals pushed right before '
                           'syscall 136 ThreadStart: 39 sites / 24 entries / 19 with '
                           'callers==0; 0x00308<-776, 0x01C52<-7250, 0x1A214<-107028 are '
                           'prim-id coincidences; g74 writes {-1,0,1,3} (9 writes/18 reads)'))

    # 6.4792 倍率模态返回码（第 219 轮续：local12 9 个写点 1×4/2×5 + 两道门 + 滚轮）
    vmr = os.path.join(HERE, 'verify_script_modal_return.py')
    steps.append(Step('verify_script_modal_return.py',
                      [PY, '-X', 'utf8', vmr], 900,
                      skip_reason=None,
                      note='0x3B220 returns local12: 1 (confirm/close, 4 sites) x 2 '
                           '(not confirmed, 5 sites); gates 0x3B233->0x3B2D2 (g74!=1) and '
                           '0x3B23D->0x3B273 (g75!=true); pre-confirm chain reads '
                           'InputGetWheel twice; all four 1-sites call 0x3B9DC first'))

    # 6.4793 零调用桶盘点（第 220 轮：1,189 个 / 25,630 指令，分档 47/242/7/893）
    vzc = os.path.join(HERE, 'verify_script_zero_calls.py')
    steps.append(Step('verify_script_zero_calls.py',
                      [PY, '-X', 'utf8', vzc], 900,
                      skip_reason=None,
                      note='zero-call bucket (never called, never ThreadStart-launched): '
                           '1,189 functions / 25,630 instrs; profile 47 with syscall / '
                           '242 global-only / 7 pure compute / 893 tiny; main entry '
                           '0x22F48 and title loop 0x5A779 are inside it'))

    # 6.4794 栈帧布局 / 形参槽位公式（第 221 轮：4 个 handler + 34,427 个 pushstack 全扫）
    vfl = os.path.join(HERE, 'verify_exe_frame_layout.py')
    steps.append(Step('verify_exe_frame_layout.py',
                      [PY, '-X', 'utf8', vfl], 900,
                      skip_reason=None,
                      note='frame entry = 8 B, header byte0 = argc, 0x820 = top, '
                           '0x824 = frame base; args slots = 255-argc .. 254; '
                           'slot(i) = 254 + i - argc (arg1 = first pushed); all 34,427 '
                           'pushstack sites land in locals/args with zero violations'))

    # 6.4795 空实现命令（第 222 轮：handler 0x437950 只有 ret $0x4，挂 3 条命令）
    vcs = os.path.join(HERE, 'verify_cmd_stubs.py')
    steps.append(Step('verify_cmd_stubs.py',
                      [PY, '-X', 'utf8', vcs], 900,
                      skip_reason=None,
                      note='one stub handler 0x437950 (`ret $0x4`) backs 3 commands: '
                           '41 MenuMessSkip / 108 SysAtSkipName / 141 TitleMenu; all 6 '
                           'TitleMenu call sites pass pushfalse, so a no-op is exact'))

    # 6.4796 被禁用函数（第 223 轮：入口即 ret ⇒ 函数体永不执行；26 个 / 零调用桶 12 个）
    ver = os.path.join(HERE, 'verify_script_early_return.py')
    steps.append(Step('verify_script_early_return.py',
                      [PY, '-X', 'utf8', ver], 900,
                      skip_reason=None,
                      note='26 functions are disabled (instruction right after the '
                           'initstack entry is ret/ret2); 12 of them sit in the '
                           'zero-call bucket with 90 dead instructions; 0x4229B and '
                           '0x3DAB4 keep their original bodies as unreachable code'))

    # 6.4797 浮点编码（第 224 轮：opcode 0x0d = 4 字节单精度；订正 1.0/0.375 → 1.875/1.6875）
    vflt = os.path.join(HERE, 'verify_script_floats.py')
    steps.append(Step('verify_script_floats.py',
                      [PY, '-X', 'utf8', vflt], 900,
                      skip_reason=None,
                      note='pushfloat (opcode 0x0d) handler 0x445b10 does `flds` + '
                           '`add $0x4` => 4-byte float32; 57 sites / 5 values '
                           '(1.875, 1.6875, 1.4, 1.24, 0.75); the old double-high-word '
                           'reading (1.0 / 0.375) is corrected'))

    # 6.4798 OP/ED（Movie）链路（第 225 轮：handler 0x43B120 记账 + 活/死两个播放器）
    vmv = os.path.join(HERE, 'verify_movie_chain.py')
    steps.append(Step('verify_movie_chain.py',
                      [PY, '-X', 'utf8', vmv], 900,
                      skip_reason=None,
                      note='Movie(61) -> handler 0x43B120: path / -> \\, call 0x422430 '
                           '(open), 0x4221c0 (prepare), sets thread return slot 0x814 = 1; '
                           'live player 0x426A7 (4 callers, .wmv) vs dead 0x4297B '
                           '(0 callers, .mpg); the .mpg fallback is unreachable because '
                           '0x426FF is an unconditional jmp and nothing targets 0x42704'))

    # 6.4799 立绘包装抬 A（第 232/234 轮：674 + 732 = 1,406 条按自身立即数解出参数）
    vwl = os.path.join(HERE, 'verify_script_wrapper_lift.py')
    steps.append(Step('verify_script_wrapper_lift.py',
                      [PY, '-X', 'utf8', vwl], 900,
                      skip_reason=None,
                      note='1,406 wrappers re-derived from their own immediates: 674 live '
                           '0x474AD wrappers (role/face/costume/parts) + 732 diff-show '
                           'wrappers (global/asset/pkg); three hand-read 0x474AD cases agree '
                           'exactly; main index A 1,524 / G 725'))

    # 6.48002 资源组（第 263 轮：组号 1..5 = 角色 id 1..5，与 §4.50 名字表互证）
    vrg = os.path.join(HERE, 'verify_resource_groups.py')
    steps.append(Step('verify_resource_groups.py',
                      [PY, '-X', 'utf8', vrg], 600,
                      skip_reason=None,
                      note='resource-group gate: 8 groups (130/148/150/108/89/73/30/45 = 773), '
                           'one name prefix per group, and group ids 1..5 equal the speaker ids '
                           '1..5 from the name-display wrappers of section 4.50'))

    # 6.48001 资源表（第 262 轮：0x2C08A 774 步 / 773 行资源表）
    vrt = os.path.join(HERE, 'verify_resource_table.py')
    steps.append(Step('verify_resource_table.py',
                      [PY, '-X', 'utf8', vrt], 600,
                      skip_reason=None,
                      note='resource-table gate: 0x2C08A (8,508 instrs, 774 calls, branchless) '
                           'exported as ref/script-bigtable-2C08A.json (774 steps) and '
                           'ref/resource-table.json (773 rows, 8 groups, unique slots)'))

    # 6.48000 直序调用序列（第 260 轮：无分支的 44 条 G 逐条直译抬 A）
    vss = os.path.join(HERE, 'verify_straightline_sequences.py')
    steps.append(Step('verify_straightline_sequences.py',
                      [PY, '-X', 'utf8', vss], 600,
                      skip_reason=None,
                      note='straight-line sequence gate: 63 functions with no jmp/jmpcond at all '
                           'are translated call-by-call (operands: literals / gN / argK) to A; '
                           'main index A 1,802 / G 447'))

    # 6.47999 主索引严格形状类（第 251 轮：10 empty + 9 global_setter = 19 条）
    vmsc = os.path.join(HERE, 'verify_main_shape_classes.py')
    steps.append(Step('verify_main_shape_classes.py',
                      [PY, '-X', 'utf8', vmsc], 600,
                      skip_reason=None,
                      note='main-index exact-shape gate: 19 functions (10 no-op, 9 global '
                           'setters) lifted to A by exact instruction-shape match; main index '
                           'A 1,711 / G 538'))

    # 6.47998 名前显示包装族（第 249 轮：18 条 / 60 个名字串按模板抬 A）
    vnw = os.path.join(HERE, 'verify_name_wrappers.py')
    steps.append(Step('verify_name_wrappers.py',
                      [PY, '-X', 'utf8', vnw], 600,
                      skip_reason=None,
                      note='name-wrapper gate: 18 wrappers (callees include 0x6BCCD + 0x3A0A0) '
                           'lifted to A with their 60 distinct name strings; each lists the '
                           'string pairs and the 0x3A0A0 / 0x7618D call addresses; main index '
                           'A 1,692 / G 557'))

    # 6.47997 证据地址可追溯（第 244 轮：11,670 条「地址+指令名」断言全部落到真实指令）
    vea = os.path.join(HERE, 'verify_evidence_addresses.py')
    steps.append(Step('verify_evidence_addresses.py',
                      [PY, '-X', 'utf8', vea], 600,
                      skip_reason=None,
                      note='evidence-address gate: 11,819 address+mnemonic claims across 8 '
                           'purpose sources are resolved against HCB instruction starts with '
                           'matching opcodes; 0 mismatches (852 were fixed this round)'))

    # 6.47996 活孪生骨架（第 241 轮：零调用桶 3 条按活孪生 0x10102 逐条差异抬 A）
    vtl = os.path.join(HERE, 'verify_twin_lifts.py')
    steps.append(Step('verify_twin_lifts.py',
                      [PY, '-X', 'utf8', vtl], 600,
                      skip_reason=None,
                      note='twin-of-live gate: 32 functions (11 zero-call + 21 main index) lifted '
                           'to A via skeleton identity against hand-read representatives '
                           '(0x10102 / 0x0E827 / 0x10280 / 0x14BC3; jump targets compared by '
                           'in-body index); zero bucket now A 1,189 / G 0'))

    # 6.47995 素材 N 态切换族（第 240 轮：49 条 cut_* 切换包装按 N 路分派模板抬 A）
    vms = os.path.join(HERE, 'verify_multistate_asset_family.py')
    steps.append(Step('verify_multistate_asset_family.py',
                      [PY, '-X', 'utf8', vms], 600,
                      skip_reason=None,
                      note='multistate asset family gate: 49 wrappers / 67 distinct cut_* '
                           'assets by N-way dispatch on arg1 (each branch a pure literal '
                           'call table; keys 1..4 plus 0/-1 reset paths); main index '
                           'A 1,645 / G 604'))

    # 6.47994 素材显示/隐藏族（第 239 轮：28 条 cut_* 素材包装按双分支模板抬 A）
    vad = os.path.join(HERE, 'verify_asset_dispatch_family.py')
    steps.append(Step('verify_asset_dispatch_family.py',
                      [PY, '-X', 'utf8', vad], 600,
                      skip_reason=None,
                      note='asset show/hide family gate: 28 wrappers (prim 480, 28 distinct '
                           'cut_* assets) lifted to A from the two-branch template; show '
                           'block = 0x2354B(prim, asset, 5, false) + PrimSetAlpha + 0x35AB7 '
                           '+ 0x3F389 + 0x3F436; main index A 1,624 / G 625'))

    # 6.47993 文本窗口族（第 238 轮：6 窗口 × 显示/隐藏 = 12 条按模板抬 A）
    vtw = os.path.join(HERE, 'verify_text_window_family.py')
    steps.append(Step('verify_text_window_family.py',
                      [PY, '-X', 'utf8', vtw], 600,
                      skip_reason=None,
                      note='text-window family gate: 6 windows x (show/hide) = 12 G functions '
                           'lifted to A from a fixed template (4 PrimSetDraw pairs + guarded '
                           'TextColor/TextClear/TextPrint + state writeback); main index '
                           'A 1,596 / G 653'))

    # 6.47992 直线表三类（第 237 轮：syscall 7 / call 5 / garr_fanout 4 = 16 条按自身立即数抬 A）
    vst = os.path.join(HERE, 'verify_straightline_tables.py')
    steps.append(Step('verify_straightline_tables.py',
                      [PY, '-X', 'utf8', vst], 600,
                      skip_reason=None,
                      note='straight-line table gate: syscall_table 7 / call_table 5 / '
                           'garr_fanout 4 = 16 G functions lifted to A from their own '
                           'immediates (neg folded: -25 / -30); 0x70707 (9-arg sprite '
                           'configurator) lifted too; main index A 1,584 / G 665'))

    # 6.47991 结论源的栈槽↔argN 口径（第 235 轮：44 处配对全扫，11 处未标注旧口径已改写）
    vac = os.path.join(HERE, 'verify_arg_convention.py')
    steps.append(Step('verify_arg_convention.py',
                      [PY, '-X', 'utf8', vac], 600,
                      skip_reason=None,
                      note='arg-slot convention gate: slot(i) = 254 + i - argc, arg1 = first '
                           'pushed; 44 slot<->argN pairs in the purpose sources (43 engine + '
                           '1 callee context), 0 unmarked old-convention; 5 records '
                           '(0x23804/0x3E64F/0x4ED5D/0x23582/0x3B220) rewritten to engine '
                           'numbering; 732 diff wrappers now state callee confidence A/G/G'))

    # 6.48 标题画面场景的脚本侧事实（素材/槽位/菜单项图元号；缺 HCB 时自己 SKIP）
    vts = os.path.join(HERE, 'verify_title_scene.py')
    steps.append(Step('verify_title_scene.py', [PY, '-X', 'utf8', vts], 900,
                      skip_reason=None,
                      note='title screen is script-drawn: title_* GraphLoads + '
                           'menu items are prims (iroseka 1501..1529 / hoshimemo '
                           '266..274) hit-tested by PrimHit'))

    # 6.49 标题按钮矩形（来自 graph.bin 的素材头；缺游戏目录时自己 SKIP）
    vtr = os.path.join(HERE, 'verify_title_rects.py')
    steps.append(Step('verify_title_rects.py', [PY, '-X', 'utf8', vtr], 1800,
                      skip_reason=None,
                      note='title button rects come from the HZC1 asset headers: '
                           'iroseka right edge 1785 / pitch 100, hoshimemo centre '
                           '960 / pitch 90'))

    # 6.495 标题画面误差分布（总平均差拆到 logo/menu/copyright/rest；
    #       需要 Pillow+numpy，缺了会自己 SKIP）
    vtd = os.path.join(HERE, 'verify_title_diff.py')
    steps.append(Step('verify_title_diff.py', [PY, '-X', 'utf8', vtd], 900,
                      skip_reason=None,
                      note='title diff broken down by region (asset-header rects); '
                           'copyright region is the worst, ranked baseline frozen'))

    # 6.496 Motion*/PrimSet* 的实参约束（从 exe handler 静态分析提取；缺 work/ 时 SKIP）
    vmp = os.path.join(HERE, 'verify_exe_motion_params.py')
    steps.append(Step('verify_exe_motion_params.py', [PY, '-X', 'utf8', vmp], 600,
                      skip_reason=None,
                      note='argument constraints from the exe handlers: '
                           'MotionMoveS2 = 8 args (scale 100..10000, dur 1..300000, '
                           'mode 1..5), Stop only cancels; PrimSetRS angle unit 3600'))

    # 6.4964 图元结构/绘制派发/父链累积（从 exe 0x438AB0 静态分析提取；缺 work/ 时 SKIP）
    vph = os.path.join(HERE, 'verify_exe_prim_hierarchy.py')
    steps.append(Step('verify_exe_prim_hierarchy.py', [PY, '-X', 'utf8', vph], 600,
                      skip_reason=None,
                      note='prim struct (stride 0x34, base engine+0x61DD64, 4096 entries),'
                           ' dispatch 0x438AB0 (7 types, parent chain sums x/y) and the'
                           ' type-5 text path (layer +0x32, window table +0x98, surface +4)'))

    # 6.49642 PrimGroupIn(73) 的父子链（0x43D640 + 包装 0x43D6D0；缺 work/ 时 SKIP）
    vpg = os.path.join(HERE, 'verify_exe_prim_group.py')
    steps.append(Step('verify_exe_prim_group.py', [PY, '-X', 'utf8', vpg], 600,
                      skip_reason=None,
                      note='PrimGroupIn writes 0x0A parent / 0x2A first child / 0x2C last '
                           'child / 0x0E+0x10 siblings, never type (0x04) and never the draw '
                           'parent 0x0C; script order is (child, parent) and the wrapper swaps '
                           'them -- the documented suspect behind the EF_e08 white block'))

    # 6.49643 上屏函数 0x42AE40 的落点（只裁剪、不居中；缺 work/ 时 SKIP）
    vsb = os.path.join(HERE, 'verify_exe_sprite_blit.py')
    steps.append(Step('verify_exe_sprite_blit.py', [PY, '-X', 'utf8', vsb], 600,
                      skip_reason=None,
                      note='sprite/text blit 0x42AE40 takes the caller (x,y) and only '
                           'clips to the canvas: no (W-w)/2 centring and no 1920/1080 '
                           'constants, so the oversized-scenery centring in render_sprite() '
                           'is our own heuristic and is now documented as unverified'))

    # 6.49644 TextSize(126) 的宽/高落点与笔位前进（缺 work/ 时 SKIP）
    vts = os.path.join(HERE, 'verify_exe_text_size.py')
    steps.append(Step('verify_exe_text_size.py', [PY, '-X', 'utf8', vts], 600,
                      skip_reason=None,
                      note='TextSize arg2 (12..64) -> tw+0x592 width, arg3 (8..32) -> '
                           'tw+0x594 height (setters 0x424820/0x424870); the pen advances by '
                           'glyph metrics (0x433029..0x433048), not by the cell width, so the '
                           'natural advance is right and the "cell width as step" experiment '
                           'stays reverted'))

    # 6.49645 引擎自建对象表（14 张表的 base/size/count/ctor；缺 work/ 时 SKIP）
    veo = os.path.join(HERE, 'verify_exe_engine_objects.py')
    steps.append(Step('verify_exe_engine_objects.py', [PY, '-X', 'utf8', veo], 600,
                      skip_reason=None,
                      note='engine object tables read from the exe Construct() sites: '
                           '14 tables (sprite 4096x0x51C, prim_alt 64x0x34, prim 4096x0x34 '
                           'contiguous), 7 container ctors cross-checked against the '
                           'registration list'))

    # 6.49646 脚本侧窗口几何（设计 1024x640 → 画布 1920x1080；缺游戏数据时 SKIP）
    vsw = os.path.join(HERE, 'verify_script_window_geometry.py')
    steps.append(Step('verify_script_window_geometry.py', [PY, '-X', 'utf8', vsw], 600,
                      skip_reason=None,
                      note='text-window geometry read from the HCB: design space '
                           '1024x640 scaled by 1.875 (1920/1024) and 1.6875 (1080/640) '
                           'inside the script helpers, TextBuff clamped to 1024, and the '
                           'four window bindings 552/8, 551/0, 558/10, 553/9'))

    # 6.49647 帧槽模型（默认保持冻结文本基线；FVP_FRAME_SLOTS=1 走修正模型）
    vfs = os.path.join(HERE, 'verify_frame_slots.py')
    steps.append(Step('verify_frame_slots.py', [PY, '-X', 'utf8', vfs], 1800,
                      skip_reason=None,
                      note='frame slot model: default keeps ref/ref-900k.txt byte-identical; '
                           'PrimSetText(551) must NEVER be (1,1) (that was the pushtrue '
                           'Variant-type-1 sentinel bug) and 552/553 coordinates are the '
                           'regression guard; FVP_FRAME_SLOTS=1 puts the '
                           'body window at the script value (431,880) and changes the text '
                           'output (6760 B) — re-freezing that baseline needs a decision'))

    # 6.49648 文本面板落点/尺寸（从 exe 0x42AE40 抄出来；缺 work/ 时 SKIP）
    vtd = os.path.join(HERE, 'verify_exe_text_draw.py')
    steps.append(Step('verify_exe_text_draw.py', [PY, '-X', 'utf8', vtd], 600,
                      skip_reason=None,
                      note='text panel placement from the exe: size = prim w/h if the WH flag '
                           'is set else the surface size (PrimSetText clears WH, so text uses '
                           'the panel), position = prim + OP (or surface +0x518/+0x51a) + the '
                           'parent-chain sum -> the panel is drawn 1:1 at the prim (x,y)'))

    # 6.49649 文本必须来自 HCB 字符串（冻结基线 0 编造；FVP_FRAME_SLOTS=1 多读字符）
    vth = os.path.join(HERE, 'verify_text_from_hcb.py')
    steps.append(Step('verify_text_from_hcb.py', [PY, '-X', 'utf8', vth], 900,
                      skip_reason=None,
                      note='every text line of the frozen baseline must exist verbatim in the '
                           'HCB (0 fabricated); the FVP_FRAME_SLOTS=1 model over-reads one '
                           'character per line (70 lines not in the HCB), so that baseline '
                           'must not be re-frozen as-is'))

    # 6.49650 脚本侧文本窗口几何 + pushtrue 的 Variant type 1 语义
    vwc = os.path.join(HERE, 'verify_script_window_calls.py')
    steps.append(Step('verify_script_window_calls.py', [PY, '-X', 'utf8', vwc], 600,
                      skip_reason=None,
                      note='script-side window geometry: 6 call sites of the window-setup '
                           'function, only 0x0367BD passes explicit (246,258,800,320) -> canvas '
                           '(461.25,435.375); the other 5 use defaults (230,522,736,120) -> '
                           '(431.25,880.875) panel 1380x1024; plus pushtrue = Variant type 1 '
                           '(so `PrimSetXY(prim,true,y)` really keeps x)'))

    # 6.496495 TextBuff 尺寸上限/越界行为（从 exe 0x430EA0 抄出来；缺 work/ 时 SKIP）
    vtb = os.path.join(HERE, 'verify_exe_textbuff.py')
    steps.append(Step('verify_exe_textbuff.py', [PY, '-X', 'utf8', vtb], 600,
                      skip_reason=None,
                      note='TextBuff limit: w/h each capped at 0x400 and the over-limit '
                           'branch THROWS (code 0x80 at 0x430FF8 -> 0x447C05 -> 0x4258F0 -> '
                           '0x44837C) instead of silently returning'))
    # 6.496496 文本类 handler 实参规则（TextBuff/TextColor/TextOutSize/TextSize；缺 work/ 时 SKIP）
    vth2 = os.path.join(HERE, 'verify_exe_text_handlers.py')
    steps.append(Step('verify_exe_text_handlers.py', [PY, '-X', 'utf8', vth2], 600,
                      skip_reason=None,
                      note='text handler argument rules from the exe: layer must be an int in '
                           '0..0x1F; every other component is written only when it is an int '
                           'inside its range (TextColor 0..0xFF, TextOutSize 0..0xC/0..0x8, '
                           'TextSize 0xC..0x40/0x8..0x20), otherwise it keeps the old value'))

    # 6.49658 ColorSet(7) = 256xBGRA 调色板（engine+0x6A44C0）
    vcs = os.path.join(HERE, 'verify_exe_colorset.py')
    steps.append(Step('verify_exe_colorset.py', [PY, '-X', 'utf8', vcs], 600,
                      skip_reason=None,
                      note='ColorSet(7) writes the 256xBGRA palette at engine+0x6A44C0 '
                           '(index 0..0xFF, per-component int); the same buffer is the '
                           '0x400-byte memcpy in the load restore order'))

    # 6.49657 GraphLoad(22)：type 0 = 释放槽（0x424150）
    vgl = os.path.join(HERE, 'verify_exe_graph_load.py')
    steps.append(Step('verify_exe_graph_load.py', [PY, '-X', 'utf8', vgl], 600,
                      skip_reason=None,
                      note='GraphLoad(22) handler 0x43A340: slot 0..0xFFF; arg1 type 0 '
                           'releases the slot via 0x424150, type 4/5 resolve to a string '
                           'and load through 0x428BD0'))

    # 6.49656 七条 *Test 命令的容器表 + C 侧接线（44/50/56）
    vmt = os.path.join(HERE, 'verify_exe_motion_tests.py')
    steps.append(Step('verify_exe_motion_tests.py', [PY, '-X', 'utf8', vmt], 600,
                      skip_reason=None,
                      note='*Test family: 44/47/50/53/56/59/145 each query a different '
                           'container (0x651E04/0x65380C/0x65BA54/0x679A5C/0x67CE64/'
                           '0x680A6C/0x683F04) and write 1=still-running into '
                           'thread+0x814; 44/50/56 are wired to our three tween kinds'))

    # 6.49655 两部作品实际用到的命令集合 vs 引擎实现（兼容性矩阵）
    vcu = os.path.join(HERE, 'verify_command_usage.py')
    steps.append(Step('verify_command_usage.py', [PY, '-X', 'utf8', vcu], 1200,
                      skip_reason=None,
                      note='both games use 131 distinct command ids; every one of them '
                           'is implemented in src/syscall.c (PartsMotionTest(69) was the '
                           'last gap and is implemented now); AudioLoad(0) is the only '
                           'id still missing from the dispatch baseline'))

    # 6.49654 雪系统记录的字段访问图（snow = prim type 7）
    vss = os.path.join(HERE, 'verify_exe_snow_system.py')
    steps.append(Step('verify_exe_snow_system.py', [PY, '-X', 'utf8', vss], 600,
                      skip_reason=None,
                      note='snow system record (engine+0x684378, stride 0x5048): every '
                           'field access inside the draw fn 0x42AA10, plus the four '
                           'device vtable methods it calls (0xE4/0x104/0x10C/0x164)'))

    # 6.49653 图元类型分派（type 1..7，含 snow 的雪系统结构）
    vptd = os.path.join(HERE, 'verify_exe_prim_type_dispatch.py')
    steps.append(Step('verify_exe_prim_type_dispatch.py', [PY, '-X', 'utf8', vptd], 600,
                      skip_reason=None,
                      note='prim type dispatch: type = (int8)prim+4, index = type-1, '
                           'jump table at 0x438C9C for types 1..7 (3 and 6 are empty); '
                           'type 5 -> 0x42AE40 (text panel), type 7 -> 0x42AA10 (snow, '
                           'selects a 0x5048-byte system record at engine+0x684378 by '
                           'prim+0x2E)'))

    # 6.49652 命令 id → handler（原版注册构造函数 0x43E000..0x440E00；缺 exe 时 SKIP）
    vcd = os.path.join(HERE, 'verify_exe_cmd_dispatch.py')
    steps.append(Step('verify_exe_cmd_dispatch.py', [PY, '-X', 'utf8', vcd], 600,
                      skip_reason=None,
                      note='command id -> handler: the registrar at 0x4387D0 is called once '
                           'per command from 0x43E000..0x440E00 with (handler, argc, name); '
                           'names are alphabetical, so the ids come from the HCB command '
                           'table. 133/148 joined and cross-checked against the text and '
                           'prim setter baselines'))

    # 6.49651 图元字段的位宽（写 u16 + 读 movswl => int16）
    vpfw = os.path.join(HERE, 'verify_exe_prim_fields_width.py')
    steps.append(Step('verify_exe_prim_fields_width.py', [PY, '-X', 'utf8', vpfw], 600,
                      skip_reason=None,
                      note='prim field width: every field is written as u16 by its '
                           'setter handler and read back with movswl in the draw path '
                           '=> int16 (-32768..32767); this is why syscall.c truncates'))

    # 6.49650 图元 setter handler 的实参规则（angle mod 3600 / scale 100..10000）
    vpsa = os.path.join(HERE, 'verify_exe_prim_setters_args.py')
    steps.append(Step('verify_exe_prim_setters_args.py', [PY, '-X', 'utf8', vpsa], 600,
                      skip_reason=None,
                      note='prim setter handlers: 0x43BA90 (op1/op2, flags|=2 then |=0x40), '
                           '0x43BAF0 (angle mod 3600, scale clamped 100..10000), '
                           '0x43BC40/0x43BD00 (create type-7/type-4 prim, then x/y)'))

    # 6.496499 图元字段写入指令全量扫描（定位 prim setter handler 区；缺 work/ 时 SKIP）
    vps = os.path.join(HERE, 'verify_exe_prim_setters.py')
    steps.append(Step('verify_exe_prim_setters.py', [PY, '-X', 'utf8', vps], 600,
                      skip_reason=None,
                      note='every instruction that stores into the 0x34-stride prim '
                           'struct: 57 stores, all inside 0x43BACA..0x43BFDA (the '
                           'prim setter handler block); command id -> handler mapping '
                           'still needs the dispatch table'))

    # 6.496498 全局变量 Variant 的类型语义（exe handler + 存档数据双证据；缺 work/ 时 SKIP）
    vvt = os.path.join(HERE, 'verify_exe_variant_types.py')
    steps.append(Step('verify_exe_variant_types.py', [PY, '-X', 'utf8', vvt], 600,
                      skip_reason=None,
                      note='variant type codes: 0 = null/unset, 2 = int, '
                           '4 = absolute HCB offset string, 5 = dynamic-string slot '
                           'number, 6 = index into the 0x6A4DF0 table (handler '
                           '0x445CB0); each with evidence'))

    # 6.496497 文本窗口的存档格式（从 exe 0x433850 抄出来；缺 work/ 时 SKIP）
    vws = os.path.join(HERE, 'verify_exe_text_window_save.py')
    steps.append(Step('verify_exe_text_window_save.py', [PY, '-X', 'utf8', vws], 600,
                      skip_reason=None,
                      note='text window save format read out of 0x433850: presence byte -> '
                           'surface record -> text string -> u32 count + u16 cells -> '
                           '0x28-byte style block -> two vectors -> panel w/h (0x5DC/0x5DE) '
                           '-> pen x/y (0x5E8/0x5EA)'))

    # 6.4965 D3D9 渲染状态常量（从 exe 的 SetRenderState 调用点抄出来；缺 work/ 时 SKIP）
    vds = os.path.join(HERE, 'verify_exe_d3d_states.py')
    steps.append(Step('verify_exe_d3d_states.py', [PY, '-X', 'utf8', vds], 600,
                      skip_reason=None,
                      note='D3D9 render states from the exe: SRCBLEND=SRCALPHA, '
                           'DESTBLEND=INVSRCALPHA (or ONE when the prim+8 byte is 1), '
                           'ALPHABLENDENABLE=TRUE, BLENDOP never set (=ADD)'))

    # 6.4966 D3D9 设备创建参数 / D3DPRESENT_PARAMETERS（缺 work/ 时 SKIP）
    vdp = os.path.join(HERE, 'verify_exe_d3d_present.py')
    steps.append(Step('verify_exe_d3d_present.py', [PY, '-X', 'utf8', vdp], 600,
                      skip_reason=None,
                      note='D3D9 device creation read out of the exe: windowed '
                           'BackBufferFormat=D3DFMT_UNKNOWN + COPY + Windowed, '
                           'fullscreen A8R8G8B8, HAL + software vertex processing'))

    # 6.4966b 文本样式命令的字段/范围（从 exe handler 提取；缺 work/ 时 SKIP）
    vtp = os.path.join(HERE, 'verify_exe_text_params.py')
    steps.append(Step('verify_exe_text_params.py', [PY, '-X', 'utf8', vtp], 600,
                      skip_reason=None,
                      note='text style commands read out of the exe handlers: '
                           'layer 0..31, TextFormat/TextSpace share +0x5A8/+0x5AA, '
                           'TextSkip +0x5D7, TextShadowDist clamped 0..12, '
                           'TextFont -5..font_count-1'))

    # 6.4966b2 Dissolve/DissolveWait 状态机（脚本空转的第一个真实出口）
    vds = os.path.join(HERE, 'verify_exe_dissolve.py')
    steps.append(Step('verify_exe_dissolve.py', [PY, '-X', 'utf8', vds], 300,
                      skip_reason=None,
                      note='Dissolve(14)/DissolveWait(15): state at engine+0x101010 '
                           '(0 idle, 3/6 phases), duration/elapsed, fade prim alpha; '
                           'DissolveWait never writes a value -> the 0x59264 loop exit '
                           'depends on inherited temp (not the 265 MotionAlphaTest loop)'))

    # 6.4966c 文本样式字段的访问地图（读/写/读改写点；缺 work/ 时 SKIP）
    vtf = os.path.join(HERE, 'verify_exe_text_fields.py')
    steps.append(Step('verify_exe_text_fields.py', [PY, '-X', 'utf8', vtf], 600,
                      skip_reason=None,
                      note='text style field access map from the exe: writes only '
                           'from the style handlers + one struct copy routine, '
                           'TextShadowDist byte is written but never read, '
                           '+0x5E8 is an accumulated line width'))

    # 6.4966c2 文本排版笔位链（TextFormat arg4 -> +0x5E8；0x5A8/0x5AA 死存储）
    vtl = os.path.join(HERE, 'verify_exe_text_layout.py')
    steps.append(Step('verify_exe_text_layout.py', [PY, '-X', 'utf8', vtl], 300,
                      skip_reason=None,
                      note='text pen-x chain: TextFormat arg4 -> tw+0x5E8 is pushed, '
                           'wrapped on and restored; +0x5A8/+0x5AA (TextSpace) are '
                           'written but never read'))

    # 6.4966c3 VM 指令表 + 变体比较矩阵（0x4815E0 表、0x481518 矩阵、
    # pushfalse/pushtrue 的类型字节证据，以及 --faithful-ops 的 A/B）
    vmo = os.path.join(HERE, 'verify_vm_ops.py')
    steps.append(Step('verify_vm_ops.py', [PY, '-X', 'utf8', vmo], 900,
                      skip_reason=None,
                      note='VM opcode table and 7x7 comparison matrices read from '
                           'iroseka_HD.exe; 0x08=pushfalse(type 0), 0x09=pushtrue'
                           '(type 1); --faithful-ops A/B on bin/fvm.exe'))

    # 6.4966c4 忠实语义与冻结文本基线之间的差异（结构化 + 可分类）
    vdt = os.path.join(HERE, 'verify_text_delta.py')
    steps.append(Step('verify_text_delta.py', [PY, '-X', 'utf8', vdt], 900,
                      skip_reason=None,
                      note='delta between --faithful-ops --cmp-matrix and '
                           'ref/ref-900k.txt: 18 blocks, net -2 lines, only '
                           'nameplate + null-text categories (no quote, no tilde)'))

    # 6.4966c5 TextPrint 的第一处分歧（谁把正文弄丢了）
    vdv = os.path.join(HERE, 'verify_text_divergence.py')
    steps.append(Step('verify_text_divergence.py', [PY, '-X', 'utf8', vdv], 900,
                      skip_reason=None,
                      note='first TextPrint divergence between the two semantics: '
                           '#33 at pc 0x3A547, layer 0, g226 is a string by default '
                           'but int 0 under --faithful-ops --cmp-matrix'))

    # 6.4966c6 正文构建器的调用站点（脚本站点 118 个，全部 pushstring + 3 个哨兵）
    vbc = os.path.join(HERE, 'verify_text_builder_calls.py')
    steps.append(Step('verify_text_builder_calls.py', [PY, '-X', 'utf8', vbc], 900,
                      skip_reason=None,
                      note='text builder 0x3A11F is reached only through the '
                           'forwarder 0x3A2EE; the prologue calls it from 118 '
                           'sites, each as pushstring <body> + 3 op-0x08 sentinels'))

    # 6.4966c7 图元树：`--dump-prims` 导出 + 都挂在根组下（PrimHit 的父链前提）
    vpt = os.path.join(HERE, 'verify_prim_tree.py')
    steps.append(Step('verify_prim_tree.py', [PY, '-X', 'utf8', vpt], 300,
                      skip_reason=None,
                      note='prim tree via --dump-prims: new prims default to the '
                           'root group (0) so gfx_prim_hit parent chains reach '
                           'prim 0; only PrimGroupOut leaves a prim parentless'))

    # 6.4966c8 标题动作等待环：Motion*Test 必须"问完就结束"（① 的真卡点）
    vmw = os.path.join(HERE, 'verify_motion_wait.py')
    steps.append(Step('verify_motion_wait.py', [PY, '-X', 'utf8', vmw], 300,
                      skip_reason=None,
                      note='title-stage command coverage via FVP_TRACE_CIDS: the '
                           'MotionAlphaTest wait loop now exits (>=63 cids, new '
                           'commands 4/0/1 after 44)'))

    # 6.4966d 文本窗口默认值（来自 exe 构造函数 0x430EA0；缺 work/ 时 SKIP）
    vtd = os.path.join(HERE, 'verify_exe_text_defaults.py')
    steps.append(Step('verify_exe_text_defaults.py', [PY, '-X', 'utf8', vtd], 600,
                      skip_reason=None,
                      note='text window defaults read out of the exe constructor: '
                           'size 16x12, font ids -2/-2, size limit 1024, line '
                           'width accumulator starts from +0x5AC'))

    # 6.4967 标题进场动画的参数必须等于脚本常量（纯 JSON/源码检查，无依赖）
    vta = os.path.join(HERE, 'verify_title_anim.py')
    steps.append(Step('verify_title_anim.py', [PY, '-X', 'utf8', vta], 300,
                      skip_reason=None,
                      note='title entrance animation params == the script '
                           'constants (logo alpha 0->255 / scale 10000->1000, '
                           '1400 ms, mode 3), animation off by default'))

    # 6.4968 标题进场动画的端到端验证（真的启动外壳跑标题；缺游戏数据时 SKIP）
    vtar = os.path.join(HERE, 'verify_title_anim_render.py')
    steps.append(Step('verify_title_anim_render.py', [PY, '-X', 'utf8', vtar], 900,
                      skip_reason=None,
                      note='title entrance animation end to end: mid-animation '
                           'frame differs (mean_abs 14.15), frame after 1400 ms '
                           'is byte identical to the no-animation frame'))

    # 6.49685 标题进场逐元素时间轴 == 脚本常量（纯 JSON/源码检查，无依赖）
    vte = os.path.join(HERE, 'verify_title_enter.py')
    steps.append(Step('verify_title_enter.py', [PY, '-X', 'utf8', vte], 300,
                      skip_reason=None,
                      note='title entrance timeline == script constants for both games '
                           '(iroseka 2000/2400/2560 total 4000; '
                           'hoshimemo 1000/1400/1560 total 3000)'))

    # 6.496862 读档续玩 step-1（--load-restart：读槽 + 场景复位 + 脚本重启）
    vlr = os.path.join(HERE, 'verify_load_restart.py')
    steps.append(Step('verify_load_restart.py', [PY, '-X', 'utf8', vlr], 300,
                      skip_reason=None,
                      note='load restart step 1: reads slot file (thumb '
                           '200x113), resets scene (prims/motion/text), '
                           'restarts the script engine at entry keeping '
                           'globals/flags; script keeps running after restart'))

    # 6.496863 存档/读档引擎侧流程（Load(40)/SaveWrite(96)）
    vlf = os.path.join(HERE, 'verify_exe_load_flow.py')
    steps.append(Step('verify_exe_load_flow.py', [PY, '-X', 'utf8', vlf], 300,
                      skip_reason=None,
                      note='save/load engine flow frozen: path fmt '
                           '"%s/save/s%03d.bin", Load leaves engine+0xFCB/0xFCC, '
                           'frame consumer 0x43F876 -> 0x43EE90 -> thread+0xFD9 '
                           'restart; script sites 9/3/7 for both games'))

    # 6.4968635 存档槽序列化顺序（0x43DE90 的 31 段写入顺序 + 6 份存档校验）
    vss = os.path.join(HERE, 'verify_exe_save_serialize.py')
    steps.append(Step('verify_exe_save_serialize.py', [PY, '-X', 'utf8', vss],
                      300, skip_reason=None,
                      note='slot write order 31 segments + read order 20 '
                           'steps frozen in ref/exe-save-serialize.json; data '
                           'side validated on 6 real saves: tail[0:0x3068] = '
                           '1549 per-slot globals, 32 contexts x 0xB1D = 0x163A0, '
                           'thread index + 128-slot string table at 0x19408, '
                           'walk lands exactly on the history ring (no gap; the ring always writes 100 '
                           'records, then the gaiji table = 4 groups/12 records/0x15a '
                           'and the 4096-item table first item; record offsets match an '
                           'independent scan), last two bytes 01 01'))

    # 6.4968636 台词历史（HistorySet 26 / HistoryGet 25）的 handler + 槽尾历史环
    vhi = os.path.join(HERE, 'verify_exe_history.py')
    steps.append(Step('verify_exe_history.py', [PY, '-X', 'utf8', vhi], 600,
                      skip_reason=None,
                      note='history frozen: HistorySet 0x43A5E0 / HistoryGet '
                           '0x43A490 (Variant type 0 = begin, kind 0..2, '
                           'idx < count), container count starts at 1, ring '
                           'writer 0x437FA0 / reader 0x437EE0; 6 real saves '
                           'parse their slot-tail ring (s481 count=1, '
                           's905 count=11)'))

    # 6.496864 脚本全局开关（global3 体验版布局 / global236/232 跳过动画）
    vg = os.path.join(HERE, 'verify_script_globals.py')
    steps.append(Step('verify_script_globals.py', [PY, '-X', 'utf8', vg], 300,
                      skip_reason=None,
                      note='script globals frozen: g3 = trial-layout switch '
                           '(single writer = 0 in retail scripts -> branch '
                           'unreachable), g236/g232 = skip-animation switch'))

    # 6.496865 RS 分支变换 + 旋转角单位（exe 静态分析 → 基线 → 源码一致）
    vrs = os.path.join(HERE, 'verify_exe_rs_transform.py')
    steps.append(Step('verify_exe_rs_transform.py',
                      [PY, '-X', 'utf8', vrs], 300, skip_reason=None,
                      note='rotation unit = 0.05 deg/unit (7200 per turn, '
                           'exe 0x42B1E2 /3600*pi) and the RS-branch transform '
                           'final = T2 + S*(R*(img-OP)+prim+accum) frozen in '
                           'ref/exe-rs-transform.json'))

    # 6.49687 标题背景缩放的端到端门禁（星空；含一次 42 s 运行验证终态）
    vbgz = os.path.join(HERE, 'verify_title_bg_anim.py')
    steps.append(Step('verify_title_bg_anim.py', [PY, '-X', 'utf8', vbgz], 900,
                      skip_reason=None,
                      note='star sky title background zoom end to end: mid '
                           'frame == zoomed (mean_abs 48.1), 40 s later byte '
                           'identical to static, ~48 fps with the zoom cache'))

    # 6.49688 标题背景的缩放/旋转参数（旋转在脚本里，不在图像包里）
    vbg = os.path.join(HERE, 'verify_title_bg_motion.py')
    steps.append(Step('verify_title_bg_motion.py', [PY, '-X', 'utf8', vbg], 300,
                      skip_reason=None,
                      note='title background zoom/rotation come from the HCB '
                           'Motion commands (iroseka 15/25/55/125 deg -> 0 over '
                           '25 s; hoshimemo zoom 2000->1000 over 40 s, no '
                           'rotation); HZC1 headers carry no rotation'))

    # 6.4969 开场 FAVORITE logo 的时间轴 == 脚本常量（纯 JSON/源码检查，无依赖）
    voa = os.path.join(HERE, 'verify_opening_anim.py')
    steps.append(Step('verify_opening_anim.py', [PY, '-X', 'utf8', voa], 300,
                      skip_reason=None,
                      note='opening timeline == script constants (3800 ms, '
                           'six layers, per-game OP pivot), both FVP titles'))

    # 6.49695 开场端到端：真的启动外壳抓帧（缺游戏数据时 SKIP）
    vor = os.path.join(HERE, 'verify_opening_render.py')
    steps.append(Step('verify_opening_render.py', [PY, '-X', 'utf8', vor], 900,
                      skip_reason=None,
                      note='opening end to end: starts white, the fade reveals '
                           'the title background (script sets the title up '
                           'before the opening), end frame == static title'))

    # 6.49696 ① 的验收：不靠 --pick，用"悬停 + 点击"从标题进正文（缺数据时 SKIP）
    vct = os.path.join(HERE, 'verify_title_click_to_story.py')
    steps.append(Step('verify_title_click_to_story.py', [PY, '-X', 'utf8', vct], 300,
                      skip_reason=None,
                      note='goal 1 without --pick: --title-hover 0 + --auto-click picks New '
                           'Game, the white transition starts the VM, 14 s of clicking reaches '
                           'the story (>=4 text lines, 0 "]"), and the 13 s frame has left '
                           'the white peak'))

    # 6.49696b New Game 只消费一次标题（2026-11-30 用户报告的"点了 New Game 又
    # 冒出标题菜单"）：开场期间点击不能启动 VM，之后点一次只进正文一次
    vto = os.path.join(HERE, 'verify_title_once.py')
    steps.append(Step('verify_title_once.py', [PY, '-X', 'utf8', vto], 300,
                      skip_reason=None,
                      note='clicking during the --opening logo must not start the VM, and one '
                           'click after the opening must start it exactly once: the title menu '
                           'cannot float back on top of the story (the 2026-11-30 report)'))

    # 6.49696c 右下角快捷命令条（fc_*）的命中链路：图标坐标 + PrimHit 命中
    vqm = os.path.join(HERE, 'verify_quick_menu_hit.py')
    steps.append(Step('verify_quick_menu_hit.py', [PY, '-X', 'utf8', vqm], 300,
                      skip_reason=None,
                      note='the fc_* quick-command bar is at (1560..1810, 1010/1035) with '
                           '40x40 icons; PrimHit on the icon centre must report a hit '
                           '(FVP_DBG_PRIMHIT). The command dispatch after the hit is still '
                           'unimplemented -- see CHANGELOG 一百八十五续'))

    # 6.49696d --pctrace 报告工具：把"点击之后脚本执行到哪"读出来
    vpr = os.path.join(HERE, 'verify_pctrace_report.py')
    steps.append(Step('verify_pctrace_report.py', [PY, '-X', 'utf8', vpr], 240,
                      skip_reason=None,
                      note='scripts/pctrace-report.py aggregates --pctrace by 4 KB page and '
                           'lists the most-called function entries; a synthetic 8-line trace '
                           'must report 8 instructions, page 0x04e000 and call target 0x023827'))

    # 6.49696e --key-mask：固定 InputGetState 掩码；单键不会打开脚本侧系统菜单
    vkm = os.path.join(HERE, 'verify_key_mask.py')
    steps.append(Step('verify_key_mask.py', [PY, '-X', 'utf8', vkm], 240,
                      skip_reason=None,
                      note='--key-mask N fixes InputGetState(34). With mask 2 the story still '
                           'advances, and the script-side system menu (0x54C68) is called 0 '
                           'times in 16 s: the menu entry is a state-machine product, not a '
                           'single key (see docs/ingame-menu.md)'))

    # 6.49696f 系统菜单打开链：点 fc_system_1（图元 73）→ g150 就绪，但 g114/g116 挡住
    vsm = os.path.join(HERE, 'verify_system_menu_probe.py')
    steps.append(Step('verify_system_menu_probe.py', [PY, '-X', 'utf8', vsm], 240,
                      skip_reason=None,
                      note='the system menu opens by clicking prim 73 (fc_system_1) at '
                           '(1805,1030), not by ESC: FVP_DBG_MENU shows g150=true but '
                           'g114/g116=true still block it, so 0x54C68 stays uncalled'))

    # 6.49696g 脚本输入面基线：正文对话循环只检查 11 个 fc_ 图标
    vsi = os.path.join(HERE, 'verify_script_input_surface.py')
    steps.append(Step('verify_script_input_surface.py', [PY, '-X', 'utf8', vsi], 240,
                      skip_reason=None,
                      note='ref/script-input-surface.json pins every PrimHit target: iroseka '
                           'has 211, including the 8 sys_* menu ids 141..162, but the story '
                           'loop 0x36000..0x3A000 checks exactly the 11 fc_* icons and none '
                           'of 141..164'))

    # 6.49696h 立绘落点：窗口路径按 exe 1:1，与 --legacy-frames 的旧版式不同
    vpp = os.path.join(HERE, 'verify_portrait_placement.py')
    steps.append(Step('verify_portrait_placement.py', [PY, '-X', 'utf8', vpp], 240,
                      skip_reason=None,
                      note='exe blit 0x42AE40 has no centring/bottom anchor (ref/exe-sprite-blit.json) '
                           'and 0x438AB0 only accumulates parent x/y, so the window path draws '
                           'portraits 1:1 at (x,y); the gate compares a default frame with a '
                           '--legacy-frames one and requires a difference on the right side'))

    # ESC 菜单 5 项的真实动作（静态检查源码，防退化成纯日志）
    vea = os.path.join(HERE, 'verify_esc_menu_actions.py')
    steps.append(Step('verify_esc_menu_actions.py', [PY, '-X', 'utf8', vea], 120,
                      skip_reason=None,
                      note='static only: the 5 pick branches still call real actions (SAVE->write_save_preview, '
                           'LOAD->save_list_active, OPTION->panel, TITLE->title_active, '
                           'QUIT->win.quit) and the log still marks the menu as a substitute. '
                           'SAVE/LOAD runtime behaviour lives in verify_menu_actions.py'))

    # 表情部件按位图头坐标合成（docs/render-model.md §1.4）
    vpc = os.path.join(HERE, 'verify_parts_compose.py')
    steps.append(Step('verify_parts_compose.py', [PY, '-X', 'utf8', vpc], 120,
                      skip_reason=None,
                      note='parts_apply() must take the overlay x/y from the parts '
                           'bitmap header (img.x/img.y) and drop the composite cache, '
                           'so PartsSelect lands the face part on the body image'))

    # 系统菜单 8 项：源码表 + 运行时像素（与 verify_ingame_menu.py 分工不同）
    vsm = os.path.join(HERE, 'verify_system_menu.py')
    steps.append(Step('verify_system_menu.py', [PY, '-X', 'utf8', vsm], 240,
                      skip_reason=None,
                      note='static: SYSTEM_MENU_ASSETS has sys_{save,load,hidewin,undo,'
                           'config,title,exit,return}_1 and the loader/visibility helpers; '
                           'runtime: --system-menu loads 8/8 and every rect from '
                           'ref/ingame-menu.json has pixels (SKIP without fvp.exe or game)'))

    # 正文右下角 11 个 fc_* 按钮：能画、能被点中
    vqb = os.path.join(HERE, 'verify_quick_bar.py')
    steps.append(Step('verify_quick_bar.py', [PY, '-X', 'utf8', vqb], 300,
                      skip_reason=None,
                      note='static: FC_BUTTON_ASSETS has the 11 fc_*_1 assets plus the '
                           'loader/visible/hit helpers; runtime: --quick-bar loads 11/11, '
                           'all 40x40 rects have pixels and a click on the save button is '
                           'recognised (SKIP without fvp.exe or game)'))

    # 系统菜单的确认机制（第 118 轮）：高亮索引 1..8、8 个确认门、3 个确认框动作
    vmc = os.path.join(HERE, 'verify_menu_confirm.py')
    steps.append(Step('verify_menu_confirm.py', [PY, '-X', 'utf8', vmc], 180,
                      skip_reason=None,
                      note='static, bytecode-level: global[153] hover writes are 1..8 (not 0..7), '
                           'the 8 confirm gates test InputGetDown bit1|bit3, only undo/title/exit '
                           'call the dialog 0x577C8 and their actions are Load(903) / Load(901) / '
                           'menu_byebye, and the menu body contains no Load or SaveWrite'))

    # 6.49696i 标题背景四层缩放是静态非等比，titlebg.c 的 from→to 是误读
    vms = os.path.join(HERE, 'verify_title_bg_motion_static.py')
    steps.append(Step('verify_title_bg_motion_static.py', [PY, '-X', 'utf8', vms], 120,
                      skip_reason=None,
                      note='ref/title-bg-motion.json: the four MotionMoveS2 calls pass (sx,sy,sx,sy) '
                           'with sx!=sy -- static non-uniform scale; only MotionMoveR animates. '
                           'titlebg.c currently interpolates scale_from->scale_to, which is the '
                           'prime suspect for the 6.84 title-background residual'))

    # 6.49696j 构建覆盖面：all 不产窗口二进制，改共享源后要用 make everything
    vmt = os.path.join(HERE, 'verify_makefile_targets.py')
    steps.append(Step('verify_makefile_targets.py', [PY, '-X', 'utf8', vmt], 120,
                      skip_reason=None,
                      note='Makefile: all: $(BIN) does not build bin/fvp.exe (that is the win32 '
                           'target), so editing shared sources and running only make all leaves '
                           'a stale window binary -- rounds 51/52 both measured stale results. '
                           'The new everything target = all + win32 + play'))

    # 6.49696k MotionMoveS2 四元组 = (sx0,sx1,sy0,sy1)，四层等比收缩
    vma = os.path.join(HERE, 'verify_motion_s2_args.py')
    steps.append(Step('verify_motion_s2_args.py', [PY, '-X', 'utf8', vma], 120,
                      skip_reason=None,
                      note='ref/exe-tween-struct.json pins how 0x42D670 stores the eight '
                           'MotionMoveS2 arguments (prim->+0x08, arg1..arg4->+0x0a/+0x0c/+0x0e/'
                           '+0x10, time->+0x18, mode->+0x04, flag->+0x05); the four u16 are '
                           '(sx0,sx1,sy0,sy1), so iroseka\'s four layers are uniform shrink '
                           'animations (1300->900 etc.) and titlebg.c\'s from->to reading stands'))

    # 6.49696l titlebg.c 的层表与脚本实参一致（表 ↔ ref 双向钉住）
    vtb = os.path.join(HERE, 'verify_titlebg_table_matches_ref.py')
    steps.append(Step('verify_titlebg_table_matches_ref.py', [PY, '-X', 'utf8', vtb], 120,
                      skip_reason=None,
                      note='parses IROSEKA_LAYERS in src/titlebg.c and compares scale_from/'
                           'scale_to/angle_from/angle_to with the script MotionMoveS2/MoveR '
                           'arguments in ref/title-bg-motion.json, so the table and the script '
                           'baseline cannot drift apart'))

    # 6.49696m 正文入口：脚本从未进入「本編テスト」(0x50B96)
    vse = os.path.join(HERE, 'verify_story_entry_path.py')
    steps.append(Step('verify_story_entry_path.py', [PY, '-X', 'utf8', vse], 240,
                      skip_reason=None,
                      note='a story --pctrace executes 0x22F48 once but 0x23423 (the call into '
                           'the story-test entry) and 0x50B96 (that function, which contains the '
                           'fc_ dispatch and the system-menu open) zero times: the shell runs a '
                           'different script path, which is why the quick bar does nothing'))

    # 6.49696n ESC 菜单是外壳替代品（原版正文的脚本菜单不可达）
    ves = os.path.join(HERE, 'verify_esc_menu_scope.py')
    steps.append(Step('verify_esc_menu_scope.py', [PY, '-X', 'utf8', ves], 240,
                      skip_reason=None,
                      note='--menu-at opens the shell menu and the log marks it placeholder / '
                           'shell-side substitute; in the same run 0x50B96 executes 0 times, '
                           'because global[0] is only ever initialised to false so the '
                           'story-test (and its script-side menu) is dead code'))

    # 6.49697 ② 的验收：FVPS v3 场景回放 == 实时帧（逐像素；缺数据时 SKIP）
    vsr = os.path.join(HERE, 'verify_scene_replay.py')
    steps.append(Step('verify_scene_replay.py', [PY, '-X', 'utf8', vsr], 900,
                      skip_reason=None,
                      note='goal 2: headless dumps an FVPS scene at 30k steps, the window '
                           'replays it with --scene, and the two frames must be pixel-identical '
                           '(0 differing pixels). The scene keeps prim 0 and the draw order, and '
                           'orphan sprites are painted before the tree so the replay matches '
                           'the live pass'))

    # 6.49698 ② 的验收（正文）：窗口导出的浮游旁白帧回放 == 实时帧（逐字节）
    vns = os.path.join(HERE, 'verify_narration_scene.py')
    steps.append(Step('verify_narration_scene.py', [PY, '-X', 'utf8', vns], 900,
                      skip_reason=None,
                      note='goal 2 on the story frame: the window dumps the narration '
                           'frame on a state trigger (--dump-scene-prim 551:255 '
                           '--dump-scene-xy 461,435, FVPS v5), the scene must '
                           'carry prim 551 at (461,435) bound to layer 0 with alpha 255 and '
                           'TextFormat fmt[3]=27, layer 9 (chapter title) must stay alpha=0, '
                           'and --scene replay must reproduce the frame byte for byte'))

    # 6.49699 ② 的验收（正文常规对话框帧）：551 @ (431,880) + 名字牌 + 层 9 不画
    vds = os.path.join(HERE, 'verify_dialogue_scene.py')
    steps.append(Step('verify_dialogue_scene.py', [PY, '-X', 'utf8', vds], 900,
                      skip_reason=None,
                      note='goal 2 on the normal dialogue frame: state-triggered dump at '
                           'prim 551 xy (431,880) (FVPS v5), the scene must carry the body '
                           'window at 431,880 with panel 1024x202 and the name plate 552 at '
                           '375,852 with panel 431x162, layer 8 must have size_h_set=0 (the '
                           'height was never set by the script, so the layout size 34 is '
                           'used), layer 9 stays alpha=0, and the replay is byte-identical'))

    # 6.496995 ② 的验收（第二部作品的正文帧）：hoshimemo 551 @ (480,431)/面板 1024x215
    vhs = os.path.join(HERE, 'verify_hoshimemo_story.py')
    steps.append(Step('verify_hoshimemo_story.py', [PY, '-X', 'utf8', vhs], 900,
                      skip_reason=None,
                      note='goal 2 on the second title: the window dumps the '
                           'hoshimemo narration frame on a state trigger '
                           '(--dump-scene-prim 551:255 --dump-scene-xy 480,431), '
                           'so the body must sit at (480,431) with panel 1024x215 '
                           'and fmt[3]=12 (sheet geometry differs from iroseka '
                           '461,435 / 1024x540 / 27), the chapter title '
                           '"On the hill" is layer 6 with alpha=0 (not drawn), '
                           'there is no text prim on layers 8/9, and --scene '
                           'replay is byte-identical to the live frame'))

    # 6.496996 ② 的验收（第二部作品的常规对话框帧）：名字牌 552 + 章节标题层 6 不画
    vhd = os.path.join(HERE, 'verify_hoshimemo_dialogue.py')
    steps.append(Step('verify_hoshimemo_dialogue.py', [PY, '-X', 'utf8', vhd],
                      900, skip_reason=None,
                      note='goal 2 on the second title, the other text shape: the '
                           'window dumps the hoshimemo dialogue frame on a name-plate '
                           'trigger (--dump-scene-prim 552:255 --dump-scene-xy 220,885), '
                           'so the body must sit at (480,869) with panel 1024x215, the '
                           'name plate 552 at (220,885) on layer 5 with size_h_set=0, '
                           'the layer-6 chapter title stays alpha=0, no text prim on '
                           'layers 8/9, ruby markup never renders literally, and '
                           '--scene replay is byte-identical'))

    # 6.496997 ① 的门禁（第二部作品）：星空 标题→正文 的点击路径
    vhc = os.path.join(HERE, 'verify_hoshimemo_click_to_story.py')
    steps.append(Step('verify_hoshimemo_click_to_story.py',
                      [PY, '-X', 'utf8', vhc], 900, skip_reason=None,
                      note='goal 1 on the second title: --title-hover 0 + '
                           '--auto-click (no --pick) picks GAME START, the white '
                           'transition starts the VM, 20 s of clicking reaches '
                           'the story (>=5 text lines incl. the layer-6 chapter '
                           'cards), and the 18 s frame has left the white peak'))

    # 6.4970 五彩斑斓标题背景的逐层分解（需 Pillow+numpy + 原版帧）
    tbl = os.path.join(HERE, 'verify_title_bg_layers.py')
    if has_module('PIL') and has_module('numpy'):
        steps.append(Step('verify_title_bg_layers.py',
                          [PY, '-X', 'utf8', tbl], 900, skip_reason=None,
                          note='per-layer decomposition of the iroseka title '
                               'background with FVP_TITLE_BG_SKIP / '
                               'FVP_TITLE_BG_OVERRIDE (phase frozen at 14200 ms): '
                               'baseline 6.84, skipping C+D 4.50 (the residual '
                               'sits in C/D), B is a net contributor, the '
                               'rotation sign and the 25000 ms duration are both '
                               'disproved variants, and the old "C,D,A,B best" '
                               'order claim was phase-confounded'))
    else:
        steps.append(Step('verify_title_bg_layers.py', None, 0,
                          skip_reason='Pillow/numpy unavailable'))

    # 6.49701 --help 的可验收性：终端给完整列表、弹窗只放短说明（需 bin/fvp.exe）
    vwh = os.path.join(HERE, 'verify_win32_help.py')
    steps.append(Step('verify_win32_help.py', [PY, '-X', 'utf8', vwh], 120,
                      skip_reason=None,
                      note='--help --console prints the full option list to '
                           'stdout (>=50 lines), while plain --help writes '
                           'bin/fvp-help.txt (>=50 lines) and shows only a short '
                           'box, so the OK button can no longer end up off '
                           'screen'))

    # 6.49702 FVP_TEXT_HD_SCALE：脚本逻辑字号 -> HD 画布字号（默认不设 = 不变）
    vts = os.path.join(HERE, 'verify_text_hd_scale.py')
    steps.append(Step('verify_text_hd_scale.py', [PY, '-X', 'utf8', vts], 600,
                      skip_reason=None,
                      note='FVP_TEXT_HD_SCALE scales the TextSize height by the '
                           'logical-to-HD factor (iroseka 1.6875): the default '
                           'scene is 39x19, with the switch 39x32, and prim 551 '
                           'keeps its position'))

    # 6.49703 脚本侧文本属性（TextColor/TextSize/...）的调用点与实参冻结
    vst = os.path.join(HERE, 'verify_script_text_calls.py')
    steps.append(Step('verify_script_text_calls.py',
                      [PY, '-X', 'utf8', vst], 900, skip_reason=None,
                      note='the script-side text style calls (syscall 112/126/110/'
                           '120/113/129) can be re-extracted from the HCB and must '
                           'match ref/script-text-calls.json: colours and sizes are '
                           'script constants, so they do not need original frames'))

    # 6.49704 TextColor 的调色板索引语义（静态 + 运行期）
    vtp = os.path.join(HERE, 'verify_text_palette.py')
    steps.append(Step('verify_text_palette.py', [PY, '-X', 'utf8', vtp], 600,
                      skip_reason=None,
                      note='TextColor takes ColorSet palette indices, not RGB: the '
                           'frozen script palette has index 10 = pure white and '
                           'the runtime log must show TextColor layer=0 '
                           'palette[10]=(255,255,255,255) for the narration'))

    # 6.497 标题背景合成模型（18 个候选里 measured+over 最好；需 Pillow+numpy）
    vbb = os.path.join(HERE, 'verify_title_bg_blend.py')
    if has_module('PIL') and has_module('numpy'):
        steps.append(Step('verify_title_bg_blend.py',
                          [PY, '-X', 'utf8', vbb], 900, skip_reason=None,
                          note='background composite model validated against the '
                               'original frame: order A->C->D->B + straight-alpha '
                               'over beats z-orderings and premul/add'))
    else:
        steps.append(Step('verify_title_bg_blend.py', None, 0,
                          skip_reason='Pillow/numpy unavailable (the gate would '
                                      'self-skip, so it is reported as SKIP '
                                      'instead of a false PASS)'))

    # 6.50 标题菜单状态变体（整幅不同的状态/动画帧，不是轻微高亮）
    vtv = os.path.join(HERE, 'verify_title_variants.py')
    steps.append(Step('verify_title_variants.py', [PY, '-X', 'utf8', vtv], 1800,
                      skip_reason=None,
                      note='title state variants are whole-image frames '
                           '(iroseka 5/item, hoshimemo 1/item), so hover cannot '
                           'be a simple variant swap'))

    # 6.55 游戏内菜单的三个动作（SAVE/LOAD/OPTION）
    vma = os.path.join(HERE, 'verify_menu_actions.py')
    steps.append(Step('verify_menu_actions.py', [PY, vma], 900,
                      skip_reason=None,
                      note='menu SAVE writes a template slot, LOAD opens the list, OPTION panel renders'))

    # 6.47 游戏内菜单的静态结构（脚本侧：命令表里没有 Menu* 命令）
    vim = os.path.join(HERE, 'verify_ingame_menu.py')
    steps.append(Step('verify_ingame_menu.py', [PY, '-X', 'utf8', vim], 300,
                      skip_reason=None,
                      note='in-game menu is script-side: 8 ring items sys_* (prims 141..164) + '
                           '7 confirm prompts menu_*_mes (prim 94, yes/no 95..98); '
                           '98 UI asset load sites, geometry from HZC1 headers'))

    # 6.48 跨作品 UI 素材对账（两作同一套命名；差异只有 _M / window_title / prt_mask）
    vuc = os.path.join(HERE, 'verify_ui_cross.py')
    steps.append(Step('verify_ui_cross.py', [PY, '-X', 'utf8', vuc], 300,
                      skip_reason=None,
                      note='UI asset names across both games: 98 vs 90 loads, '
                           'identical menu_/fc_, iroseka-only 8 sys_*_M + window_title, '
                           'hoshimemo-only slf_prt_mask'))

    # 6.49 UI 素材几何（直接读 .bin 归档里的 HZC1 头；两作都做，五彩与解包路径互证）
    vur = os.path.join(HERE, 'verify_ui_rects.py')
    steps.append(Step('verify_ui_rects.py', [PY, '-X', 'utf8', vur], 600,
                      skip_reason=None,
                      note='UI geometry straight from the .bin archives (no unpack): '
                           'iroseka 81 rects cross-checked against the extract path, '
                           'hoshimemo 73 rects (8 ring items 125x125, full-height windows)'))

    # 6.50 UI 模块地址（两作同构：环形装载器 / 确认框装载器，各只有 1 个调用点）
    vum = os.path.join(HERE, 'verify_ui_modules.py')
    steps.append(Step('verify_ui_modules.py', [PY, '-X', 'utf8', vum], 300,
                      skip_reason=None,
                      note='UI module addresses across both games: ring loader 0x54520 / 0x6B8E1 '
                           '(44/35 assets), dialog loader 0x57383 / 0x6E297 (13 each); '
                           'entries 0x54C68 / 0x6BEE4 and 0x577C8 / 0x6E6BA have '
                           '5 and 12 call sites in both games (4 ring openers test '
                           'InputGetDown mask 1)'))

    # 6.51 输入掩码使用表（脚本只测 11 个掩码值；mask=1 是第 0 位）
    vib = os.path.join(HERE, 'verify_input_bits.py')
    steps.append(Step('verify_input_bits.py', [PY, '-X', 'utf8', vib], 300,
                      skip_reason=None,
                      note='input masks actually tested by the scripts: 11 values '
                           '(0,1,2,3,4,5,6,7,8,10,16), bit0 dominates (153/147), '
                           'ring menu openers use mask 1'))

    # 6.52 引擎输入掩码 engine+0x43C 的引用点审计（2 读 0 写）
    vim = os.path.join(HERE, 'verify_exe_input_mask.py')
    steps.append(Step('verify_exe_input_mask.py', [PY, '-X', 'utf8', vim], 300,
                      skip_reason=None,
                      note='engine+0x43C has exactly two readers (0x4310A4 TextSkip '
                           'test, 0x437770 input query) and zero writers in .text, so the '
                           'bit-to-key mapping comes from outside the exe; the key-to-bit '
                           'helper at 0x441610 works on engine+0x308 instead. Frozen as a '
                           'known gap so the synthetic click_mask stays an explicit model'))

    # 6.5 游戏内菜单（外壳侧占位实现，--menu-at 打开）
    vg = os.path.join(HERE, 'verify_gamemenu.py')
    steps.append(Step('verify_gamemenu.py', [PY, vg], 900,
                      skip_reason=None,
                      note='placeholder shell overlay (5 text items); the original '
                           'menu is drawn by script, see verify_ingame_menu.py'))

    # 6.52 标题菜单贴图模式（五项全装、无文字退化；两作）
    vti = os.path.join(HERE, 'verify_title_images.py')
    steps.append(Step('verify_title_images.py', [PY, '-X', 'utf8', vti], 600,
                      skip_reason=None,
                      note='the title menu is five pre-rendered assets (graph.bin '
                           'title_start/continue/album/option/end, all right edges at '
                           '1785, pitch 100), so the shell must load 5/5 menu textures '
                           'and never fall back to text; iroseka swaps hover images, '
                           'hoshimemo adds glow layers'))

    # 6.6 headless 外壳（不依赖 Win32 窗口/D3D）
    vh = os.path.join(HERE, 'verify_headless.py')
    steps.append(Step('verify_headless.py', [PY, vh], 1800,
                      skip_reason=None,
                      note='portable platform seam + offscreen render, steps match fvm'))

    # 6.61 帧/栈模型 A/B（fvm 默认 = 冻结基线口径；--exe-frames = exe 字节口径）
    vef = os.path.join(HERE, 'verify_exe_frames.py')
    steps.append(Step('verify_exe_frames.py', [PY, '-X', 'utf8', vef], 600,
                      skip_reason=None,
                      note='both frame models alive: fvm default reproduces '
                           'ref-900k.txt byte for byte, --exe-frames follows '
                           '0x44473D (sp = marker - A)'))

    # 6.62 HZC1 fmt-4（1-bit 掩码）的 alpha 语义：0 = 透明、1 = 白色字形
    vgm = os.path.join(HERE, 'verify_gaiji_mask.py')
    steps.append(Step('verify_gaiji_mask.py', [PY, '-X', 'utf8', vgm], 300,
                      skip_reason=None,
                      note='fmt-4 mask decodes with alpha (the black box around '
                           'gaiji sprites); needs the local extract/graph/ '
                           'directory, SKIPs without it'))

    # 6.63 未赋值 global 的读出口径（exe 零初始化 = null）
    vnu = os.path.join(HERE, 'verify_null_unset.py')
    steps.append(Step('verify_null_unset.py', [PY, '-X', 'utf8', vnu], 300,
                      skip_reason=None,
                      note='--null-unset removes one phantom "[0] 0" line '
                           '(0x3A6D8) and leaves the frozen baseline a byte prefix'))

    # 7. asset fuzz
    fuzz_assets = os.path.join(HERE, 'fuzz_assets.py')
    fa_argv = [PY, fuzz_assets]
    if args.fast:
        fa_argv.append('--fast')
    steps.append(Step('fuzz_assets.py%s' % (' --fast' if args.fast else ''),
                      fa_argv, 3600,
                      skip_reason=None,
                      note='BIN/HZC1/inflate/WAV/Ogg malformed inputs'))
    if args.keep:
        for s in steps:
            if s.argv and s.name.startswith('fuzz_'):
                s.argv.append('--keep')
    return steps


def save_failed_attempt(step_name, out):
    """把"第一次失败"的完整输出落盘，返回路径（供 FLAKY 事后诊断）。

    之前只保留了重试成功那次的输出，FLAKY 就只剩一句"failed once"，无法定位是哪条
    断言、什么数值。现在第一次失败的原样输出会写到 out/run_all-<step>-attempt1.txt。
    """
    safe = ''.join(c if (c.isalnum() or c in '-_.') else '_'
                   for c in step_name)[:80]
    path = os.path.join(OUT, 'run_all-%s-attempt1.txt' % safe)
    try:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(out or '')
    except OSError:
        return None
    return path


def failed_lines(out, limit=6):
    """从输出里挑出 FAIL/RESULT: FAIL 行，拼成一句话。"""
    picked = []
    for line in (out or '').splitlines():
        t = line.strip()
        if t.startswith('FAIL') or 'RESULT: FAIL' in t:
            picked.append(t[:160])
            if len(picked) >= limit:
                break
    return ' | '.join(picked)


def run_step(step, retry=True):
    """Run one step.  A failing step is retried once (many steps are timing
    sensitive); the result records how many attempts it took and whether the
    first attempt failed, so flakiness is visible instead of silent."""
    if step.argv is None:
        return {'name': step.name, 'status': 'SKIP',
                'reason': step.skip_reason or '', 'elapsed': 0.0, 'note': ''}
    first = _run_step_once(step)
    if retry and first['status'] == 'FAIL':
        again = _run_step_once(step)
        again['attempts'] = 2
        again.pop('out', None)
        again['first_attempt_failed'] = True
        if again['status'] == 'PASS':
            path = save_failed_attempt(step.name, first.get('out', ''))
            why = failed_lines(first.get('out', ''))
            again['note'] = ('FLAKY: failed once, passed on retry. ' +
                             (('first attempt failed at: ' + why + '. ')
                              if why else '') +
                             ('first-attempt log: %s. ' % path if path else '') +
                             (again.get('note') or ''))
        return again
    first.pop('out', None)
    first['attempts'] = 1
    first['first_attempt_failed'] = first['status'] == 'FAIL'
    return first


def _run_step_once(step):
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(step.argv, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=step.timeout)
        out = proc.stdout.decode('utf-8', 'replace')
        rc = proc.returncode
        elapsed = time.perf_counter() - t0
        status = 'PASS' if rc == 0 else 'FAIL'
        # A script that exits 0 but printed RESULT: FAIL is still a failure.
        if status == 'PASS' and 'RESULT: FAIL' in out:
            status = 'FAIL'
        note = note_from(out, ('mutant executions:', 'cases=', 'peak=',
                               'byte-identical', 'OVERALL:', 'RESULT:')) or \
            step.note
        return {'name': step.name, 'status': status, 'elapsed': elapsed,
                'note': note, 'tail': '' if status == 'PASS' else tail(out),
                'exit': rc, 'out': out}
    except subprocess.TimeoutExpired:
        return {'name': step.name, 'status': 'TIMEOUT', 'elapsed': step.timeout,
                'note': 'exceeded %d s' % step.timeout, 'tail': '', 'exit': None}
    except OSError as exc:
        return {'name': step.name, 'status': 'ERROR', 'elapsed': 0.0,
                'note': str(exc), 'tail': '', 'exit': None}


def run_selfcheck():
    """Run the allocator self-test binaries directly (fast, no harness build)."""
    t0 = time.perf_counter()
    cc = hb.find_cc()
    if cc is None:
        return {'name': 'allocator-selfcheck', 'status': 'SKIP',
                'reason': 'gcc unavailable', 'elapsed': 0.0, 'note': ''}
    tools = hb.build_all(cc)
    selftest = hb.probe_selftest(tools)
    elapsed = time.perf_counter() - t0
    if selftest.get('skipped'):
        return {'name': 'allocator-selfcheck', 'status': 'SKIP',
                'reason': selftest['skipped'], 'elapsed': elapsed,
                'note': 'guard timeout=%s canary exit=%s' % (
                    selftest.get('guard', {}).get('timeout'),
                    selftest.get('canary', {}).get('exit')),
                'tail': repr(selftest), 'exit': 0}
    status = 'PASS' if selftest.get('ok') else 'FAIL'
    note = 'guard exit=%s canary exit=%s' % (
        selftest.get('guard', {}).get('exit'),
        selftest.get('canary', {}).get('exit'))
    return {'name': 'allocator-selfcheck', 'status': status,
            'elapsed': elapsed, 'note': note,
            'tail': '' if status == 'PASS' else repr(selftest), 'exit': 0}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--fast', action='store_true',
                    help='quick pass (smaller fuzz counts)')
    ap.add_argument('--only', default=None,
                    help='comma-separated step name substrings to run')
    ap.add_argument('--exclude', default=None,
                    help='comma-separated step name substrings to skip')
    ap.add_argument('--list', action='store_true', help='list steps and exit')
    ap.add_argument('--keep', action='store_true',
                    help='keep intermediate mutant/audio files')
    ap.add_argument('--json', default=os.path.join(OUT, 'run_all.json'))
    args = ap.parse_args(argv)

    os.makedirs(TMP, exist_ok=True)
    steps = build_steps(args)

    def selected(step):
        if args.only:
            want = [s.strip() for s in args.only.split(',') if s.strip()]
            if not any(w.lower() in step.name.lower() for w in want):
                return False
        if args.exclude:
            drop = [s.strip() for s in args.exclude.split(',') if s.strip()]
            if any(w.lower() in step.name.lower() for w in drop):
                return False
        return True

    steps = [s for s in steps if selected(s)]
    if args.list:
        for s in steps:
            print('%-32s %s' % (s.name, s.skip_reason or 'ready'))
        return 0
    if not steps:
        log('run_all: no steps selected')
        return 2

    log('=' * 78)
    log('FVP robustness suite (%d steps%s)' %
        (len(steps), ', fast mode' if args.fast else ''))
    log('=' * 78)
    rows = []
    t_start = time.perf_counter()
    for idx, step in enumerate(steps, 1):
        log('')
        log('[%d/%d] %s' % (idx, len(steps), step.name))
        if step.name == 'allocator-selfcheck':
            row = run_selfcheck()
        else:
            row = run_step(step)
        if row['status'] == 'SKIP':
            log('  SKIP  %s' % row.get('reason', ''))
        elif row['status'] == 'PASS':
            log('  PASS  %.1f s  %s' % (row['elapsed'], row.get('note', '')))
        else:
            log('  %s  %.1f s' % (row['status'], row['elapsed']))
            if row.get('tail'):
                log(tail(row['tail'], 30))
        rows.append(row)

    elapsed = time.perf_counter() - t_start
    log('')
    log('=' * 78)
    log('SUMMARY')
    log('=' * 78)
    log('  %-32s %-8s %9s  %s' % ('step', 'status', 'time', 'note'))
    for row in rows:
        log('  %-32s %-8s %8.1fs  %s' %
            (row['name'], row['status'], row['elapsed'], row.get('note', '')))
    passed = sum(1 for r in rows if r['status'] == 'PASS')
    failed = sum(1 for r in rows if r['status'] in ('FAIL', 'TIMEOUT', 'ERROR'))
    skipped = sum(1 for r in rows if r['status'] == 'SKIP')
    log('')
    log('  %d passed, %d failed, %d skipped in %.1f s' %
        (passed, failed, skipped, elapsed))
    verdict = 'PASS' if failed == 0 else 'FAIL'
    log('  OVERALL: %s' % verdict)
    report = {'when': time.strftime('%Y-%m-%d %H:%M:%S'), 'fast': args.fast,
              'rows': [{k: v for k, v in r.items() if k != 'tail'}
                       for r in rows],
              'elapsed_s': elapsed, 'verdict': verdict}
    hb.write_json(args.json, report)
    log('  json -> %s' % args.json)
    return 0 if verdict == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())