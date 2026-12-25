; =============================================================================
; Sotsugyou Crossworld - English text engine (variable-width font)
; Assembled by tools/sh2asm.py from tools/build.py, which defines:
;   VWF_BASE (load address), LINEW (dialogue row width px), NAMECOL (px)
; and appends the generated data labels  wtab (256 widths)  and  menutab.
;
; The blob lives inside KANJI.FON's tail. The game loads that file at boot to
; 0x00201000, so the blob ends up in LOW work RAM at VWF_BASE. Only level-2 kanji
; glyphs are overwritten (the script uses none; checked by build.py).
; Kernel hooks (written by tools/build.py, documented in docs/vwf.md):
;   0x0601675A  formatter entry                -> vwf_fmt
;   0x06016CA8  literal: typewriter hw draw    -> vwf_tw_draw
;   0x06016CA4  literal: typewriter fw draw    -> vwf_tw_fw
;   0x06013DA0  mixed string drawer entry      -> vwf_str
; Real hardware: VRAM is only touched with aligned 32-bit reads/writes, the same
; access width the original glyph writer uses. No DMA, no interrupt changes.
; SH-2 PC-relative loads only reach forward, so every routine keeps its own pool.
; =============================================================================

.equ KANA,      0x00200000      ; KANA.FON: 256 glyphs, 8x16 1bpp, 16 bytes each
.equ EXPAND,    0x06013B10      ; r4=byte r5=colour -> r0 = 8 px as a 4bpp long
.equ FWDRAW,    0x06013CDC      ; full-width glyph r4 at (x,y) = stack args
.equ PUTC,      0x060165D6      ; formatter output: char r4 (>=0x100: 2 bytes)
.equ PUTS,      0x06016618      ; formatter output: string r4
.equ OUTLEN,    0x06050B88
.equ S_WAITPAD, 0x060207F0      ; "@WaitPad()"
.equ S_STOP,    0x060207FC      ; "@Stop()"
.equ S_CLS,     0x06020804      ; "@CLS()"

.org VWF_BASE

; ---------------------------------------------------------------- vwf_glyph
; Draw half-width glyph r4 into a 4bpp bitmap at pixel x, left to right:
; pixels left of x in the first cell are kept, everything from x to the end of
; the next cell is replaced (same "write" result as the original 8-px drawer).
;   r4 = char, r5 = bitmap row-0 address, r6 = pitch (bytes), r7 = colour,
;   r0 = x (px).  Clobbers r0-r7.
; 'W' is 9 px wide: its last column is glyph 0x7F, drawn at x+8. x+8 has the same x&7, so
; column 9 always lands in the second cell the first pass already wrote.
vwf_glyph:
    extu.b r4,r1
    mov #0x57,r2            ; 'W'
    cmp/eq r2,r1
    bf vwf_glyph8
    sts.l pr,@-r15
    mov.l r5,@-r15
    mov.l r6,@-r15
    mov.l r7,@-r15
    mov.l r0,@-r15
    bsr vwf_glyph8
    nop
    mov.l @r15+,r0
    mov.l @r15+,r7
    mov.l @r15+,r6
    mov.l @r15+,r5
    lds.l @r15+,pr
    add #8,r0
    mov r6,r2
    shll r2                 ; row width in px
    cmp/hs r2,r0            ; column 9 outside the row?
    bt g_ret
    bra vwf_glyph8
    mov #0x7F,r4
g_ret:
    rts
    nop
vwf_glyph8:
    mov.l r8,@-r15
    mov.l r9,@-r15
    mov.l r10,@-r15
    mov.l r11,@-r15
    mov.l r12,@-r15
    mov.l r13,@-r15
    mov.l r14,@-r15
    sts.l pr,@-r15
    add #-4,r15             ; @r15 = keep-mask for the first cell
    mov r6,r10              ; pitch
    mov r7,r11              ; colour
    extu.b r4,r12
    shll2 r12
    shll2 r12
    mov.l g_kana,r1
    add r1,r12              ; glyph rows
    mov r0,r13
    shlr2 r13
    shlr r13                ; cell index
    mov r6,r2
    shlr2 r2                ; cells per row
    mov r13,r3
    add #1,r3
    mov #0,r9
    cmp/hs r2,r3            ; next cell outside the row?
    movt r9                 ; r9 = 1: never write the second cell
    shll2 r13
    add r5,r13              ; dst = base + cell*4
    mov #7,r14
    and r0,r14              ; s = x & 7
    mov #-1,r1
    tst r14,r14
    bt g_mask0
    mov r14,r2
g_mask:
    shlr2 r1
    dt r2
    bf/s g_mask
    shlr2 r1
    not r1,r1               ; keep the s leftmost pixels
    bra g_mask1
    nop
g_mask0:
    mov #0,r1
g_mask1:
    mov.l r1,@r15
    mov #16,r8              ; rows
g_row:
    mov.b @r12+,r4
    extu.b r4,r4
    mov r11,r5
    mov.l g_expand,r1
    jsr @r1
    nop
    mov r0,r2               ; hi = v >> 4s
    mov r0,r3               ; lo = v << 4(8-s)
    tst r14,r14
    bt g_hi
    mov r14,r5
g_shr:
    shlr2 r2
    dt r5
    bf/s g_shr
    shlr2 r2
    mov #8,r5
    sub r14,r5
g_shl:
    shll2 r3
    dt r5
    bf/s g_shl
    shll2 r3
    tst r9,r9
    bf g_hi
    mov.l r3,@(4,r13)
g_hi:
    mov.l @r13,r1
    mov.l @r15,r0
    and r0,r1
    or r2,r1
    mov.l r1,@r13
    dt r8
    bf/s g_row
    add r10,r13
    add #4,r15
    lds.l @r15+,pr
    mov.l @r15+,r14
    mov.l @r15+,r13
    mov.l @r15+,r12
    mov.l @r15+,r11
    mov.l @r15+,r10
    mov.l @r15+,r9
    rts
    mov.l @r15+,r8
.align 4
g_kana:     .long KANA
g_expand:   .long EXPAND

; ---------------------------------------------------------------- vwf_tw_draw
; Replaces the typewriter's call to 0x06013BA4 (half-width glyph at x,y).
;   r4 = char, r5 = row bitmap, r6 = width px, r7 = colour,
;   @sp = col*8 (column counter, used only to spot the start of a row), @(4,sp) = y (0)
; Bytes 0x10-0x1F are pen-position codes from vwf_fmt: x = (c & 15) * 8.
.align 4
vwf_tw_draw:
    mov.l @r15,r0
    tst r0,r0
    bf tw_1
    mov.l tw_vwfx,r1        ; first char of the row: pen to 0
    mov #0,r2
    mov.l r2,@r1
tw_1:
    extu.b r4,r4
    mov r4,r0
    shlr2 r0
    shlr2 r0
    cmp/eq #1,r0
    bf tw_glyph
    mov r4,r0
    and #15,r0
    shll2 r0
    shll r0
    mov.l tw_vwfx,r1
    rts
    mov.l r0,@r1
tw_glyph:
    sts.l pr,@-r15
    mov.l r4,@-r15
    mov.l tw_vwfx,r1
    mov.l @r1,r0
    bsr vwf_glyph
    shlr r6                 ; pitch = width / 2
    mov.l @r15+,r4
    mov.l tw_wtab,r0
    mov.b @(r0,r4),r2
    extu.b r2,r2
    mov.l tw_vwfx,r1
    mov.l @r1,r3
    add r2,r3
    mov.l r3,@r1
    lds.l @r15+,pr
    rts
    nop
.align 4
tw_vwfx:    .long vwf_x
tw_wtab:    .long wtab

; ---------------------------------------------------------------- vwf_tw_fw
; Replaces the typewriter's call to FWDRAW. Keeps untranslated Japanese readable:
; glyph at the pen rounded up to 8 px, then pen += 16.
.align 4
vwf_tw_fw:
    mov.l @r15,r0
    tst r0,r0
    bf fw_1
    mov.l fw_vwfx,r1
    mov #0,r2
    mov.l r2,@r1
fw_1:
    sts.l pr,@-r15
    mov.l fw_vwfx,r1
    mov.l @r1,r0
    add #7,r0
    mov #-8,r2
    and r2,r0
    mov.l r0,@r1
    mov #0,r2
    mov.l r2,@-r15          ; y
    mov.l r0,@-r15          ; x
    mov.l fw_draw,r1
    jsr @r1
    nop
    add #8,r15
    mov.l fw_vwfx,r1
    mov.l @r1,r0
    add #16,r0
    mov.l r0,@r1
    lds.l @r15+,pr
    rts
    nop
.align 4
fw_vwfx:    .long vwf_x
fw_draw:    .long FWDRAW
vwf_x:      .long 0         ; typewriter pen x (px) inside the current row bitmap

; ---------------------------------------------------------------- is_lead
; T = (r4 is a Shift-JIS lead byte). Clobbers r1.
is_lead:
    mov.w il_81,r1
    cmp/hs r1,r4
    bf il_no
    mov.w il_9f,r1
    cmp/hi r1,r4
    bf il_yes
    mov.w il_e0,r1
    cmp/hs r1,r4
    bf il_no
    mov.w il_fc,r1
    cmp/hi r1,r4
    bt il_no
il_yes:
    rts
    sett
il_no:
    rts
    clrt
il_81:      .word 0x81
il_9f:      .word 0x9F
il_e0:      .word 0xE0
il_fc:      .word 0xFC

; ---------------------------------------------------------------- vwf_fmt
; Replacement for the message formatter at 0x0601675A.
;   r4 = source text, r5 = flags (bit0: speaker-name column, bit1: final WaitPad)
; Writes through PUTC/PUTS into the original buffer: the text with word wrap at
; LINEW px ('\n' row breaks) and pen codes 0x10+n (x = n*8) for indents.
; Source: '\n' next utterance (WaitPad+CLS, or raw '\n' after '~'), '~' Stop,
; '@cmd(...)' copied, '@@' literal '@', 0x01 end of speaker name (pen to NAMECOL,
; hanging indent; a plain space when flags bit0 is clear), 0x02/0x03 nn table string,
; 0x04 page break (WaitPad+CLS, indent kept; placed by tools/paging.py).
; Registers: r8 src, r9 flags, r10 x, r11 indent, r12 stop, r13 wtab, r14 skip-nl.
.align 4
vwf_fmt:
    mov.l r8,@-r15
    mov.l r9,@-r15
    mov.l r10,@-r15
    mov.l r11,@-r15
    mov.l r12,@-r15
    mov.l r13,@-r15
    mov.l r14,@-r15
    sts.l pr,@-r15
    mov r4,r8
    mov r5,r9
    mov.l fa_outlen,r1
    mov #0,r0
    mov.l r0,@r1
    mov #0,r10
    mov #0,r11
    mov #0,r12
    mov #1,r14
    mov.l fa_wtab,r13
f_loop:
    mov.b @r8+,r4
    extu.b r4,r4
    tst r4,r4
    bt f_end_j
    mov r4,r0
    cmp/eq #10,r0
    bt f_nl_j
    cmp/eq #0x7E,r0
    bt f_tilde_j
    cmp/eq #0x40,r0
    bt f_at
    cmp/eq #2,r0
    bt f_tab_j
    cmp/eq #3,r0
    bt f_tab_j
    mov #0,r14
    cmp/eq #1,r0
    bt f_name_j
    cmp/eq #4,r0
    bt f_page_j
    cmp/eq #0x20,r0
    bt f_space
    bsr is_lead
    nop
    bt f_sjis
f_char:                     ; r4 = byte
    mov r13,r0
    mov.b @(r0,r4),r5
    extu.b r5,r5
f_put_w:                    ; r4 = char, r5 = width
    mov r10,r1
    add r5,r1
    mov.w fa_linew,r2
    cmp/gt r2,r1
    bf f_put_ok
    mov.l r4,@-r15
    mov.l r5,@-r15
    bsr f_wrap
    nop
    mov.l @r15+,r5
    mov.l @r15+,r4
f_put_ok:
    add r5,r10
    mov.l fa_putc,r1
    jsr @r1
    nop
    bra f_loop
    nop
f_end_j:
    bra f_end
    nop
f_nl_j:
    bra f_nl
    nop
f_tilde_j:
    bra f_tilde
    nop
f_name_j:
    bra f_name
    nop
f_tab_j:
    bra f_tab
    nop
f_page_j:
    bra f_page
    nop

f_sjis:
    shll8 r4
    mov.b @r8+,r0
    extu.b r0,r0
    or r0,r4
    bra f_put_w
    mov #16,r5

f_at:
    mov.b @r8,r0
    extu.b r0,r0
    cmp/eq #0x40,r0
    bf f_cmd
    add #1,r8               ; '@@' -> literal '@' (typewriter wants '@@')
    mov #0,r14
    mov #0x40,r4
    mov.l fa_putc,r1
    jsr @r1
    nop
    bra f_char
    mov #0x40,r4
f_cmd:
    mov #0x40,r4
    mov.l fa_putc,r1
    jsr @r1
    nop
f_cmd_lp:
    mov.b @r8+,r4
    extu.b r4,r4
    tst r4,r4
    bt f_cmd_eos
    mov.l fa_putc,r1
    jsr @r1
    nop
    mov r8,r1
    add #-1,r1
    mov.b @r1,r0
    cmp/eq #0x29,r0
    bf f_cmd_lp
    bra f_loop
    nop
f_cmd_eos:
    add #-1,r8
    bra f_end
    nop

f_space:
    mov r13,r0
    mov #0x20,r1
    mov.b @(r0,r1),r5       ; space width
    extu.b r5,r5
    mov r8,r2               ; measure the next word
    mov #0,r6
f_word:
    mov.b @r2+,r3
    extu.b r3,r3
    mov r3,r0
    cmp/eq #0,r0
    bt f_word_end
    cmp/eq #0x20,r0
    bt f_word_end
    cmp/eq #10,r0
    bt f_word_end
    cmp/eq #0x7E,r0
    bt f_word_end
    cmp/eq #0x40,r0
    bt f_word_end
    cmp/eq #1,r0
    bt f_word_end
    cmp/eq #4,r0
    bt f_word_end
    mov r13,r0
    mov.b @(r0,r3),r7
    extu.b r7,r7
    bra f_word
    add r7,r6
f_word_end:
    mov r10,r1
    add r5,r1
    add r6,r1
    mov.w fa_linew,r2
    cmp/gt r2,r1
    bf f_space_put
    bsr f_wrap              ; the next word does not fit: break, drop the space
    nop
    bra f_loop
    nop
f_space_put:
    cmp/eq r10,r11          ; no space at the start of a row
    bt f_loop_j
    bra f_put_w
    mov #0x20,r4
f_loop_j:
    bra f_loop
    nop
.align 4
fa_outlen:  .long OUTLEN
fa_wtab:    .long wtab
fa_putc:    .long PUTC
fa_linew:   .word LINEW

.align 2
f_nl:
    tst r14,r14
    bf f_loop_j
    mov #1,r14
    tst r12,r12
    bf f_nl_raw
    mov.l fb_waitpad,r4
    mov.l fb_puts,r1
    jsr @r1
    nop
    mov.l fb_cls,r4
    mov.l fb_puts,r1
    jsr @r1
    nop
    mov #0,r10
    bra f_loop_j
    mov #0,r11
f_nl_raw:
    mov #10,r4
    mov.l fb_putc,r1
    jsr @r1
    nop
    mov #0,r10
    bra f_loop_j
    mov #0,r11

f_page:                     ; 0x04: wait for a button, clear the box, keep the indent
    mov.l fb_waitpad,r4
    mov.l fb_puts,r1
    jsr @r1
    nop
    mov.l fb_cls,r4
    mov.l fb_puts,r1
    jsr @r1
    nop
    bsr f_indent
    nop
    bra f_loop_j
    nop

f_tilde:
    mov #1,r12
    mov.l fb_stop,r4
    mov.l fb_puts,r1
    jsr @r1
    nop
    bra f_loop_j
    nop

f_name:
    mov r9,r0
    tst #1,r0
    bt f_name_sp
    mov r10,r11             ; column = max(NAMECOL, x + 4 rounded up to 8), <= 120
    add #11,r11
    mov #-8,r0
    and r0,r11
    mov.w fb_namecol,r1
    cmp/ge r11,r1
    bf f_name_1
    mov r1,r11
f_name_1:
    mov #120,r1
    cmp/gt r1,r11
    bf f_name_2
    mov r1,r11
f_name_2:
    mov r11,r10
    mov r11,r4
    shlr2 r4
    shlr r4
    add #0x10,r4
    mov.l fb_putc,r1
    jsr @r1
    nop
    bra f_loop_j
    nop
f_name_sp:
    bra f_char_j
    mov #0x20,r4

f_tab:                      ; 0x02 nn / 0x03 nn: continue with menutab string (see vwf_str)
    add #-2,r0
    mov r0,r2
    shll8 r0
    sub r2,r0
    mov.b @r8,r1
    extu.b r1,r1
    add r1,r0
    shll2 r0
    mov.l fb_menutab,r1
    bra f_loop_j
    mov.l @(r0,r1),r8

f_end:
    mov r9,r0
    tst #2,r0
    bt f_end2
    mov.l fb_waitpad,r4
    mov.l fb_puts,r1
    jsr @r1
    nop
f_end2:
    mov #0,r4
    mov.l fb_putc,r1
    jsr @r1
    nop
    lds.l @r15+,pr
    mov.l @r15+,r14
    mov.l @r15+,r13
    mov.l @r15+,r12
    mov.l @r15+,r11
    mov.l @r15+,r10
    mov.l @r15+,r9
    rts
    mov.l @r15+,r8

; f_wrap: new row: '\n', then a pen code for the hanging indent; x = indent.
; Clobbers r0-r7.
f_wrap:
    sts.l pr,@-r15
    mov #10,r4
    mov.l fb_putc,r1
    jsr @r1
    nop
    bra f_ind_1
    nop
f_indent:                   ; same without the '\n'
    sts.l pr,@-r15
f_ind_1:
    mov r11,r10
    tst r11,r11
    bt f_wrap_done
    mov r11,r4
    shlr2 r4
    shlr r4
    add #0x10,r4
    mov.l fb_putc,r1
    jsr @r1
    nop
f_wrap_done:
    lds.l @r15+,pr
    rts
    nop
f_char_j:
    mov.l fb_fchar,r1
    jmp @r1
    nop
.align 4
fb_waitpad: .long S_WAITPAD
fb_stop:    .long S_STOP
fb_cls:     .long S_CLS
fb_puts:    .long PUTS
fb_putc:    .long PUTC
fb_fchar:   .long f_char
fb_menutab: .long menutab
fb_namecol: .word NAMECOL

; ---------------------------------------------------------------- vwf_str
; Replacement for the mixed string drawer at 0x06013DA0 (menus, choices, date).
;   r4 = string, r5 = bitmap, r6 = width px (also the wrap limit), r7 = colour,
;   @sp = x0 (px), @(4,sp) = y (px)
; 0x02 nn / 0x03 nn: continue with English string nn / 256+nn of menutab (the rest
; of the source string is ignored, so in-place SCR strings keep their length).
.align 4
vwf_str:
    mov.l @r15,r0           ; x0
    mov.l @(4,r15),r1       ; y
    mov.l r8,@-r15
    mov.l r9,@-r15
    mov.l r10,@-r15
    mov.l r11,@-r15
    mov.l r12,@-r15
    mov.l r13,@-r15
    mov.l r14,@-r15
    sts.l pr,@-r15
    mov r4,r8               ; s
    mov r5,r9               ; bitmap
    mov r6,r10              ; width
    mov r7,r11              ; colour
    mov r0,r12              ; x
    mov r1,r13              ; y
    mov r0,r14              ; x0
s_loop:
    mov.b @r8+,r4
    extu.b r4,r4
    tst r4,r4
    bt s_end
    mov r4,r0
    cmp/eq #2,r0
    bt s_tab
    cmp/eq #3,r0
    bf s_1
s_tab:                      ; 0x02 nn -> string nn, 0x03 nn -> string 255+nn
    add #-2,r0
    mov r0,r2
    shll8 r0
    sub r2,r0
    mov.b @r8,r1
    extu.b r1,r1
    add r1,r0
    shll2 r0
    mov.l s_menutab,r1
    bra s_loop
    mov.l @(r0,r1),r8
s_1:
    cmp/eq #10,r0
    bf s_2
    mov r14,r12
    bra s_loop
    add #16,r13
s_2:
    bsr is_lead
    nop
    bt s_fw
    mov.l s_wtab,r0
    mov.b @(r0,r4),r5
    extu.b r5,r5
    mov r12,r1
    add r5,r1
    cmp/gt r10,r1
    bf s_hw_ok
    mov r14,r12
    add #16,r13
s_hw_ok:
    mov.l r5,@-r15
    mov r10,r6
    shlr r6                 ; pitch
    mulu.w r13,r6
    sts macl,r5
    add r9,r5               ; row base = bitmap + y * pitch
    mov r11,r7
    bsr vwf_glyph
    mov r12,r0
    mov.l @r15+,r5
    bra s_loop
    add r5,r12
s_fw:
    shll8 r4
    mov.b @r8+,r0
    extu.b r0,r0
    or r0,r4
    add #7,r12
    mov #-8,r0
    and r0,r12
    mov r12,r1
    add #16,r1
    cmp/gt r10,r1
    bf s_fw_ok
    mov r14,r12
    add #16,r13
s_fw_ok:
    mov.l r13,@-r15
    mov.l r12,@-r15
    mov r9,r5
    mov r10,r6
    mov r11,r7
    mov.l s_fwdraw,r1
    jsr @r1
    nop
    add #8,r15
    bra s_loop
    add #16,r12
s_end:
    lds.l @r15+,pr
    mov.l @r15+,r14
    mov.l @r15+,r13
    mov.l @r15+,r12
    mov.l @r15+,r11
    mov.l @r15+,r10
    mov.l @r15+,r9
    rts
    mov.l @r15+,r8
.align 4
s_menutab:  .long menutab
s_wtab:     .long wtab
s_fwdraw:   .long FWDRAW

; ---------------------------------------------------------------- generated data
.align 4
