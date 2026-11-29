/* Nushi Tsuri 64 English text engine.
 * Replaces the two string renderers 0x8003E508 (labels) and 0x8003E838 (message windows).
 * Strings in the game data are tokens "EC hi lo" pointing into an English bank in ROM;
 * native bytes (digits from number formatting, the player's name) are mapped to ASCII.
 * Text is drawn with a proportional 8x16 font straight into the game's 4bpp cell textures
 * (one 256x16 line = 4 bands of 64x16, ink = nibble 0, background = nibble 1). */

typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef signed short s16;
typedef signed int s32;

#include "font.h"
#include "native.h"

/* game globals */
#define CONT_FLAG   (*(volatile s16 *)0x80153200)  /* 1 = continue the current message */
#define MODE_FLAG   (*(volatile u16 *)0x8016C0BA)
#define MODE        (*(volatile u16 *)0x8016C0DC)
#define CONT_PTR    (*(u8 *volatile *)0x801B421C)
#define GLYPH_STATE (*(volatile s32 *)0x801A8C2C)
#define BAND_COUNT  (*(volatile s32 *)0x80164070)
#define NO_PAGING   (*(volatile u8 *)0x8016C7E0)
#define WAIT_TIMER  (*(volatile s16 *)0x80141FCC)
#define PLAYER_NAME ((const u8 *)0x8014FAEC)
#define KANJI_PAL   ((const u8 *)0x800ABDA0)

/* game functions */
/* Read cart ROM with the CPU (like osPiRawReadIo): interrupts off so no other thread can start
 * a PI DMA, and wait for any DMA already running to finish. */
#define PI_STATUS (*(volatile u32 *)0xA4600010)
static void rom_dma(u32 rom, void *ram, u32 n)
{
    volatile u32 *src = (volatile u32 *)(0xB0000000u + rom);
    u32 *dst = (u32 *)ram;
    u32 sr, k;
    __asm__ volatile("mfc0 %0, $12" : "=r"(sr));
    __asm__ volatile("mtc0 %0, $12\n\tnop\n\tnop\n\tnop" : : "r"(sr & ~1u));
    while (PI_STATUS & 3) ;
    for (k = (n + 3) >> 2; k; k--) *dst++ = *src++;
    __asm__ volatile("mtc0 %0, $12\n\tnop\n\tnop" : : "r"(sr));
}

#define EN_ROM   0x00F00000u   /* English bank: "ENG1", count, then {u32 off, u32 len}[count] */
#define EXPMAX   1600
#define LINE_W   256

static u8 g_exp[EXPMAX];
static u8 g_dma[1056] __attribute__((aligned(16)));
static u8 g_tab[16] __attribute__((aligned(16)));

/* small cache of short English strings */
#define CSLOTS 24
#define CSIZE  96
static u8 c_data[CSLOTS][CSIZE] __attribute__((aligned(16)));
static s16 c_id[CSLOTS];
static u8 c_len[CSLOTS];
static u8 c_cells[CSLOTS];
static int g_jpcells;   /* glyph count of the original Japanese, summed over the expanded string */
static u8 c_next;
static u8 c_init;

/* continuation state for the message window */
static const u8 *g_src;
static s32 g_pos;
static s32 g_fresh;

static void mset(u8 *d, int v, int n) { while (n-- > 0) *d++ = (u8)v; }
static void mcpy(u8 *d, const u8 *s, int n) { while (n-- > 0) *d++ = *s++; }

/* append a native (game-encoded) byte as ASCII; kana come out as romaji */
static u8 g_sok;
u8 g_namex = 8;   /* x of the name in the name-entry box, see label_cells */
static int put_native(u8 *out, int n, int max, u8 c)
{
    const char *m;
    if (c < 0x20 || c > 0xEB) return n;
    m = NATIVE[c - 0x20];
    if (*m == '%') { g_sok = 1; return n; }
    if (*m == '^') {
        m++;
        if (n > 0 && out[n - 1] == 'i') {
            n--;
            if (n > 0 && (out[n - 1] == 'h' || out[n - 1] == 'j')) m++;
        }
    }
    if (g_sok) {
        char f = *m;
        g_sok = 0;
        if (f >= 'b' && f <= 'z' && f != 'e' && f != 'i' && f != 'o' && f != 'u' && n < max)
            out[n++] = (u8)(f == 'c' ? 't' : f);
    }
    while (*m && n < max) out[n++] = (u8)*m++;
    return n;
}

static int put_name(u8 *out, int n, int max)
{
    const u8 *p = PLAYER_NAME;
    int k, n0 = n;
    g_sok = 0;
    for (k = 0; k < 16 && p[k]; k++) {
        u8 c = p[k];
        if (c >= 0xF0 && c <= 0xF5) { if (n < max) out[n++] = '?'; k++; continue; }
        n = put_native(out, n, max, c);
    }
    if (n > n0 && out[n0] >= 'a' && out[n0] <= 'z') out[n0] -= 32;
    return n;
}

/* fetch English string `id` (raw bytes, may contain 0x01 and 0x06) into a buffer; returns pointer + length */
static const u8 *fetch_en(int id, int *len)
{
    u32 off, l, ent, cells;
    int i;
    if (!c_init) {
        for (i = 0; i < CSLOTS; i++) c_id[i] = -1;
        c_init = 1;
    }
    for (i = 0; i < CSLOTS; i++)
        if (c_id[i] == id) { *len = c_len[i]; g_jpcells += c_cells[i]; return c_data[i]; }
    ent = EN_ROM + 8 + (u32)id * 8;
    rom_dma(ent & ~7u, g_tab, 16);
    off = *(u32 *)(g_tab + (ent & 7));
    l   = *(u32 *)(g_tab + (ent & 7) + 4);
    cells = l >> 24;
    l &= 0xFFFF;
    g_jpcells += cells;
    if (l > 1024) l = 1024;
    rom_dma(EN_ROM + off, g_dma, (l + 15) & ~15u);
    if (l < CSIZE) {
        i = c_next;
        c_next = (u8)((c_next + 1) % CSLOTS);
        mcpy(c_data[i], g_dma, (int)l);
        c_id[i] = (s16)id;
        c_len[i] = (u8)l;
        c_cells[i] = (u8)cells;
        *len = (int)l;
        return c_data[i];
    }
    *len = (int)l;
    return g_dma;
}

/* Copy one English string to the output.  A string starting with 0x10 is a template for the
   Japanese "<thing> + verb ending" messages the game builds by concatenation (item name, then
   "wo tsuketa."): the text already on the current line is taken back and put where the
   template has 0x11, so the English reads "Attached the Worm." instead of "Worm attached." */
static int emit_en(u8 *out, int n, int max, const u8 *e, int len)
{
    int k = 0, j, an = 0;
    u8 arg[48];
    if (len > 0 && e[0] == 0x10) {
        int ls = n;
        while (ls > 0 && out[ls - 1] != 1 && out[ls - 1] != 0x0C) ls--;
        for (j = ls; j < n && an < 48; j++) arg[an++] = out[j];
        n = ls;
        k = 1;
    }
    for (; k < len && n < max; k++) {
        if (e[k] == 6) n = put_name(out, n, max);
        else if (e[k] == 0x11) { for (j = 0; j < an && n < max; j++) out[n++] = arg[j]; }
        else out[n++] = e[k];
    }
    return n;
}

/* expand a game string into ASCII (0x01 = new line, 0x0C = new page) */
static int expand(const u8 *s, u8 *out, int max)
{
    int n = 0;
    max--;
    g_jpcells = 0;
    while (*s && n < max) {
        u8 c = *s;
        if (c == 0xEC) {
            int len;
            const u8 *e = fetch_en((s[1] - 0x80) * 112 + (s[2] - 0x80), &len);
            n = emit_en(out, n, max, e, len);
            s += 3;
            continue;
        }
        if (c == 0x1F) { s++; continue; }   /* filler before a string that continues this one */
        if (c == 0x1C && s[1] >= 0x80) {   /* short token: id 5900 + (b - 0x80) */
            int len;
            const u8 *e = fetch_en(5900 + (s[1] - 0x80), &len);
            n = emit_en(out, n, max, e, len);
            s += 2;
            continue;
        }
        if (c >= 0xF0 && c <= 0xF5) { out[n++] = '?'; s += 2; g_jpcells++; continue; }
        if (c == 1) { out[n++] = 1; s++; g_jpcells++; continue; }
        if (c == 6) { n = put_name(out, n, max); s++; continue; }
        if (c < 0x20) break;
        g_jpcells++;
        n = put_native(out, n, max, c);
        s++;
    }
    out[n] = 0;
    return n;
}

/* season symbols (tools/icons.py) are extra glyphs after the font: codes ICON0.. */
#include "icons.h"
static int cw(u8 c)
{
    if (c >= ICON0 && c < ICON0 + NICONS) return ICONW;
    if (c < 0x20 || c > 0x7E) return 0;
    return FONTW[c - 0x20];
}
static const u16 *glyph(u8 c)
{
    if (c >= ICON0) return ICON[c - ICON0];
    return FONT[c - 0x20];
}

/* Find the end of the line starting at pos. Returns the end index (exclusive) and sets *next
 * to where the following line starts; *brk = 0 end of text, 1 line break, 2 page break. */
static int wrap_w(const u8 *t, int pos, int *next, int *brk, int lw)
{
    int x = 0, i = pos, last_sp = -1;
    for (;;) {
        u8 c = t[i];
        if (c == 0) { *next = i; *brk = 0; return i; }
        if (c == 1) { *next = i + 1; *brk = 1; return i; }
        if (c == 0x0C) { *next = i + 1; *brk = 2; return i; }
        if (c == ' ') last_sp = i;
        x += cw(c);
        if (x > lw + 1 && i > pos) {
            int end;
            if (last_sp > pos) { end = last_sp; i = last_sp + 1; }
            else { end = i; }
            while (t[i] == ' ') i++;
            *next = i; *brk = 1;
            return end;
        }
        i++;
    }
}

static int wrap(const u8 *t, int pos, int *next, int *brk) { return wrap_w(t, pos, next, brk, LINE_W); }

/* set the background bit of cells [c0, c1) of one line */
static void fill_cells(u8 *tex, int c0, int c1)
{
    int c, y;
    if (c1 > 16) c1 = 16;
    for (c = c0; c < c1; c++) {
        u8 *p = tex + (c >> 2) * 0x200 + (c & 3) * 8;
        for (y = 0; y < 16; y++, p += 32) {
            p[0] |= 0x11; p[1] |= 0x11; p[2] |= 0x11; p[3] |= 0x11;
            p[4] |= 0x11; p[5] |= 0x11; p[6] |= 0x11; p[7] |= 0x11;
        }
    }
}

/* draw t[a..b) at pixel x of one line texture (ink only); returns the end x */
static int draw_at(u8 *tex, int x, const u8 *t, int a, int b)
{
    int i;
    for (i = a; i < b; i++) {
        u8 c = t[i];
        int w = cw(c), y, k;
        const u16 *g;
        if (w == 0) continue;
        g = glyph(c);
        for (y = 0; y < 16; y++) {
            u16 row = g[y];
            if (!row) continue;
            for (k = 0; k < w; k++) {
                int px = x + k;
                u8 *p;
                if (!(row & (0x8000 >> k))) continue;
                if (px >= LINE_W) break;
                p = tex + (px >> 6) * 0x200 + y * 32 + ((px & 63) >> 1);
                *p &= (px & 1) ? 0xFE : 0xEF;
            }
        }
        x += w;
    }
    return x;
}

/* draw t[a..b) squeezed horizontally into maxw pixels starting at pixel x (ink only) */
static void draw_scaled(u8 *tex, int x0, const u8 *t, int a, int b, int w, int maxw)
{
    int i, sx = 0;
    for (i = a; i < b; i++) {
        u8 c = t[i];
        int cwid = cw(c), y, k;
        const u16 *g;
        if (cwid == 0) continue;
        g = glyph(c);
        for (y = 0; y < 16; y++) {
            u16 row = g[y];
            if (!row) continue;
            for (k = 0; k < cwid; k++) {
                int px;
                u8 *p;
                if (!(row & (0x8000 >> k))) continue;
                px = x0 + ((sx + k) * maxw) / w;
                if (px >= LINE_W) break;
                p = tex + (px >> 6) * 0x200 + y * 32 + ((px & 63) >> 1);
                *p &= (px & 1) ? 0xFE : 0xEF;
            }
        }
        sx += cwid;
    }
}

/* text wider than its room is squeezed, down to 60%; returns the width drawn */
static int fit_at(u8 *tex, int x, const u8 *t, int a, int b, int w, int maxw)
{
    if (maxw <= 0 || w <= maxw) { draw_at(tex, x, t, a, b); return w; }
    if (maxw * 5 < w * 3) maxw = (w * 3 + 4) / 5;
    draw_scaled(tex, x, t, a, b, w, maxw);
    return maxw;
}

/* draw text t[a..b) into one line texture, defining at least `mincells` cells and squeezing it
   into `mincells` cells when it is wider (labels keep the width of the Japanese); returns width */
static int draw_line(u8 *tex, const u8 *t, int a, int b, int mincells)
{
    int x = 0, i, col;
    for (i = a; i < b; i++) x += cw(t[i]);
    if (mincells > 16) mincells = 16;
    if (mincells > 0 && x > mincells * 16 - 1) {
        int m = mincells * 16 - 1;
        if (m * 5 < x * 3) m = (x * 3 + 4) / 5;
        col = (m + 15) >> 4;
        if (col < mincells) col = mincells;
        fill_cells(tex, 0, col);
        return fit_at(tex, 0, t, a, b, x, m);
    }
    col = (x + 15) >> 4;
    if (col < mincells) col = mincells;
    fill_cells(tex, 0, col);
    return draw_at(tex, 0, t, a, b);
}

/* Packed tables (one texture the game cuts into words by cell ranges): the English is a list of
   segments 0x0E, start+0x20, count+0x20, text. Each segment is drawn centred in its own cells
   (squeezed when wider), through a one-line scratch texture so a word may cross a line. */
static void set_state(int cells);
static u8 g_strip[0x800] __attribute__((aligned(8)));
static s32 layout(const u8 *p, u8 *tex)
{
    int total = 0, l;
    const u8 *q;
    for (q = p; *q == 0x0E; ) {
        int st = q[1] - 0x20, n = q[2] - 0x20;
        if (st + n > total) total = st + n;
        q += 3;
        while (*q && *q != 0x0E) q++;
    }
    if (total < g_jpcells) total = g_jpcells;
    for (l = 0; 16 * l < total; l++) fill_cells(tex + l * 0x800, 0, total - 16 * l);
    while (*p == 0x0E) {
        int st = p[1] - 0x20, n = p[2] - 0x20, a = 3, b, w = 0, i, k, y;
        const u8 *t = p;
        for (b = a; t[b] && t[b] != 0x0E; b++) w += cw(t[b]);
        p += b;
        mset(g_strip, 0x11, 0x800);
        i = n * 16 - 1;
        if (w <= i) draw_at(g_strip, (n * 16 - w) / 2, t, a, b);
        else fit_at(g_strip, 0, t, a, b, w, i);
        for (k = 0; k < n && k < 16; k++) {
            int c = st + k;
            u8 *d = tex + (c >> 4) * 0x800 + ((c & 15) >> 2) * 0x200 + (c & 3) * 8;
            const u8 *s2 = g_strip + (k >> 2) * 0x200 + (k & 3) * 8;
            for (y = 0; y < 16; y++) mcpy(d + y * 32, s2 + y * 32, 8);
        }
    }
    set_state(((total - 1) & 15) + 1);
    return total;
}

/* leave the game's glyph-state globals as the original would after `cells` cells on a line */
static void set_state(int cells)
{
    if (cells <= 0) { GLYPH_STATE = 0; BAND_COUNT = 0; return; }
    BAND_COUNT = (cells + 3) >> 2;
    GLYPH_STATE = ((cells - 1) >> 2) * 128 + (((cells - 1) & 3) + 1) * 2;
}

static int is_two_line_mode(void)
{
    u16 m = MODE;
    if (MODE_FLAG && m == 0x17) return 1;
    return m == 0x25 || m == 0x23 || m == 0x30 || m == 0x26 || m == 0x29 || m == 0x31;
}

/* message window renderer (replaces 0x8003E838) */
static void rec_fix(void);
s32 en_msg(u8 *s, u8 *tex, u8 *pal)
{
    int maxl = is_two_line_mode() ? 2 : 3;
    int modeA = MODE_FLAG && MODE == 0x17;
    int cells = 0, lines = 0, stop = 0, pos = 0;

    rec_fix();

    if (CONT_FLAG == 1) {
        s = (u8 *)g_src;
        pos = g_pos;
        if (!modeA) {
            if (g_fresh) {
                mset(tex, 0x11, 0x800 * (maxl - 1));
            } else {
                tex += 0x800 * (maxl - 1);
                lines = maxl - 1;
                cells = 16 * (maxl - 1);
            }
        }
    } else {
        g_src = s;
    }
    expand(s, g_exp, EXPMAX);
    if (pos > EXPMAX - 1) pos = EXPMAX - 1;
    GLYPH_STATE = 0;
    BAND_COUNT = 0;
    mcpy(pal, KANJI_PAL, 0x20);

    for (;;) {
        int next, brk, end, w, col;
        end = wrap(g_exp, pos, &next, &brk);
        w = draw_line(tex, g_exp, pos, end, 0);
        col = (w + 15) >> 4;
        if (col > 16) col = 16;
        if (brk == 0) { cells += col; set_state(col); break; }
        lines++;
        if (lines < maxl) cells += 16;
        if (brk == 2 || lines >= maxl) {
            if (!NO_PAGING && (lines >= maxl || brk == 2)) {
                if (lines >= maxl) cells += col;
                WAIT_TIMER = 15;
                stop = 1;
                CONT_FLAG = 1;
                CONT_PTR = s;
                g_pos = next;
                g_fresh = (brk == 2);
                break;
            }
        }
        tex += 0x800;
        BAND_COUNT = 0;
        GLYPH_STATE = 0;
        pos = next;
    }
    if (stop != 1) CONT_FLAG = 0;
    return cells;
}

/* label renderer (replaces 0x8003E508). The original wrapped every 16 glyphs onto the next
 * 0x800 line, so the English may use as many lines as the Japanese did (at least one). */
static int has_token(const u8 *s)
{
    while (*s) {
        if (*s == 0xEC || *s == 0x1C) return 1;
        if (*s >= 0xF0 && *s <= 0xF5) { if (!s[1]) break; s += 2; }
        else s++;
    }
    return 0;
}

/* Native-only strings (the name grid, typed names, numbers) keep one glyph per cell like the
   original, because screens such as name entry map cells to positions. */
static s32 label_cells(const u8 *s, u8 *tex)
{
    int c = 0;
    u8 buf[8];
    const u8 *p;
    /* A typed name (Latin letters, digits and the grid's . - ' ! ? & and space; one line): letters are drawn proportionally, but the
       string still reports one cell per letter, since callers size the quad by character count.
       At least 4 cells get a background (the name-entry box always shows 4), and g_namex is the
       x that centres the name in that 64-pixel box (read by the patched name-entry code). */
    {   int letters = 0;
        for (p = s; (*p >= 0x30 && *p <= 0x66) || (*p >= 0x20 && *p <= 0x2B) || *p == 0xCA || *p == 0xCB; p++)
            if (*p >= 0x30) letters++;
        if (!letters) p = s;            /* numbers only: keep one digit per cell */
    }
    if (*p == 0 && p > s) {
        int n = 0, w = 0, k;
        u8 t[16];
        for (p = s; *p && n < 15; p++) { g_sok = 0; n = put_native(t, n, 15, *p); }
        c = p - s;
        if (c > 16) c = 16;
        fill_cells(tex, 0, c > 4 ? c : 4);
        for (k = 0; k < n; k++) w += cw(t[k]);
        draw_at(tex, 0, t, 0, n);
        g_namex = (u8)(w < 64 ? 8 + ((64 - w) >> 1) : 8);
        set_state(c);
        return c;
    }
    while (*s) {
        int n = 0, w = 0, k;
        u8 *line;
        if (*s >= 0xF0 && *s <= 0xF5) { buf[n++] = '?'; s += 2; }
        else if (*s == 1) { s++; }
        else if (*s < 0x20) break;
        else { g_sok = 0; n = put_native(buf, 0, 4, *s); s++; }
        line = tex + (c >> 4) * 0x800;
        fill_cells(line, c & 15, (c & 15) + 1);
        for (k = 0; k < n; k++) w += cw(buf[k]);
        draw_at(line, (c & 15) * 16 + (17 - w) / 2, buf, 0, n);
        c++;
        if ((c & 15) == 0) { BAND_COUNT = 0; GLYPH_STATE = 0; }
    }
    set_state(((c - 1) & 15) + 1);
    return c;
}

/* Tournament records (6 boards x 6 ranks, 0x801A1B90..0x801A1D22, part of the save).  The game
   copies the default record holders' names into them as raw string bytes, which for us are
   tokens, so a save made by an older build carries token ids that have since moved (the board
   then showed whatever strings own those ids now).  The k-th default name still on a board is
   always default k of that board, because the player's own results only push the rest down, so
   rec_fix() rewrites the saved tokens from the name table (0x800BC7A0, 8-byte entries). */
#define LIST_TEX 0x8019F180u
#define REC_LO 0x801A1B90u
#define REC_HI 0x801A1D22u
static void rec_fix(void)
{
    static const u16 TB[6] = {0x1B90, 0x1BD2, 0x1C14, 0x1C56, 0x1C9E, 0x1CE0};
    int t, r, k;
    for (t = 0; t < 6; t++) {
        int sz = (t == 3) ? 12 : 11;
        u8 *p = (u8 *)(0x801A0000u + TB[t]);
        for (r = 0, k = 0; r < 6; r++, p += sz) {
            const u8 *src;
            if (p[0] != 0xEC) continue;
            src = *(const u8 *const *)(0x800BC7A0u + (u32)(t * 6 + k) * 8u);
            k++;
            if (src[0] == 0xEC && (p[1] != src[1] || p[2] != src[2] || p[3])) {
                p[1] = src[1]; p[2] = src[2]; p[3] = 0;
            }
        }
    }
}

/* a record holder's name on the board: natural width from the left, up to `maxpx` pixels (the
   board shows as many cells as we return), instead of being squeezed into two kanji cells */
static s32 rec_label(u8 *s, u8 *tex, u8 *pal, int maxpx)
{
    int w = 0, i, col;
    mcpy(pal, KANJI_PAL, 0x20);
    expand(s, g_exp, EXPMAX);
    for (i = 0; g_exp[i] && g_exp[i] != 1 && g_exp[i] != 0x0C; i++) w += cw(g_exp[i]);
    col = ((w > maxpx ? maxpx : w) + 15) >> 4;
    if (col < 1) col = 1;
    fill_cells(tex, 0, col);            /* background first: ink is drawn by clearing its bit */
    fit_at(tex, 0, g_exp, 0, i, w, maxpx);
    set_state(col);
    return col;
}

s32 en_label(u8 *s, u8 *tex, u8 *pal)
{
    int pos = 0, cells = 0, line = 0, maxl;
    GLYPH_STATE = 0;
    BAND_COUNT = 0;
#ifdef TRACE
    { u32 *L = (u32 *)0x80780000; u32 n = L[0] & 63; L[1 + 3 * n] = (u32)__builtin_return_address(0); L[2 + 3 * n] = (u32)s; L[3 + 3 * n] = (u32)tex; L[0]++; }
#endif
    rec_fix();
    if (!has_token(s)) {
        mcpy(pal, KANJI_PAL, 0x20);
        if (!*s) return 0;
        return label_cells(s, tex);
    }
    if ((u32)s - REC_LO < REC_HI - REC_LO) return rec_label(s, tex, pal, 76);
    /* Names in lists.  Eight callers (0x8000D548 .. 0x80010C28) render one item or fish name per row
       into the row textures at 0x8019F180 + row * 0x800, and the Storage lists (Creel, Bug Box,
       Flowers) render theirs from 0x8003109C / 0x80031128 / 0x800311B4.  The row is laid out by the
       cell count we return, so a one-line name keeps its natural width instead of being squeezed
       into the kana width.  Room (HUD item lists, notes/progress.md 2026-11-24): receipts and bag
       lists show 8 cells from x 34 / 40 and the next column starts at 172 or later, except the
       fish sale receipt (caller 0x8000E480), whose length digits start at 156; the Storage lists
       show 16 cells and the size column starts at 242.  The Items window's two lines (0x8001EA8C
       name, 0x8001EAC4 help) are full rows as well. */
    {
        u32 ra = (u32)__builtin_return_address(0);
        int lim = 0;
        if ((u32)tex - LIST_TEX < 0x4000u && !(((u32)tex - LIST_TEX) & 0x7FF)) lim = (ra == 0x8000E488u) ? 119 : 127;
        else if (ra - 0x800310A4u <= 0x118u) lim = 191;
        else if (ra == 0x8001EA94u || ra == 0x8001EACCu) lim = 255;   /* Items window: name line and help line, a full row each */
        if (lim) {
            int i;
            expand(s, g_exp, EXPMAX);
            for (i = 0; g_exp[i] && g_exp[i] != 1 && g_exp[i] != 0x0C; i++) ;
            if (g_jpcells * 16 - 1 > lim) lim = g_jpcells * 16 - 1;   /* never less room than the Japanese name had */
            if (!g_exp[i] && g_exp[0] != 0x0E) return rec_label(s, tex, pal, lim);
        }
    }
    expand(s, g_exp, EXPMAX);
    if (g_exp[0] == 0x0E) { mcpy(pal, KANJI_PAL, 0x20); return layout(g_exp, tex); }
    maxl = (g_jpcells + 15) >> 4;
    if (maxl < 1) maxl = 1;
    mcpy(pal, KANJI_PAL, 0x20);
    for (;;) {
        int next, brk, end, w, col;
        end = wrap(g_exp, pos, &next, &brk);
        if (line == maxl - 1 && brk == 1 && g_exp[end] != 1) {
            /* last line the Japanese had: keep the rest of the text on it, squeezed */
            for (end = pos; g_exp[end] && g_exp[end] != 1 && g_exp[end] != 0x0C; end++) ;
            brk = 0;
        }
        w = draw_line(tex, g_exp, pos, end, g_jpcells - 16 * line);
        col = (w + 15) >> 4;
        if (col > 16) col = 16;
        line++;
        if (brk == 0 || line >= maxl) {
            cells += col;
            set_state(col);
            break;
        }
        cells += 16;
        tex += 0x800;
        BAND_COUNT = 0;
        GLYPH_STATE = 0;
        pos = next;
    }
    /* define the remaining cells the Japanese would have drawn */
    while (g_jpcells - 16 * line > 0) {
        tex += 0x800;
        draw_line(tex, g_exp, 0, 0, g_jpcells - 16 * line);
        line++;
    }
    return cells;
}

/* status panel location name: called from the boot code's location switch (0x800094D0)
   with the location id and the caller's frame; sets texel offset, x and width of the item */
#include "hudloc.h"
void hud_loc(int id, unsigned char *fp)
{
    const unsigned short *e = HUD_LOC[id];
    *(unsigned short *)(fp + 0x1a) = e[0];
    *(unsigned short *)(fp + 0x18) = e[1];
    *(unsigned short *)(fp + 0x1c) = e[2];
}

/* Notes (fishing / animal-plant / bug): the overlays copied fixed-width label cells into the
   note's 4bpp text layer (288 px wide, 0x90 bytes a row; ink = clear bit 0 of the nibble).
   Their copy loops now call note_list() with a table from tools/build.py, and the area-page
   title routines jump to note_title_*().  English is drawn straight from the font. */
typedef struct { u32 dest; s16 maxw; s16 center; const char *text; } NoteEnt;
#include "hudnote.h"

static void note_draw(u8 *dst, const u8 *s, int maxw, int center)
{
    int w = 0, i, y, k, sx = 0, x0 = 0;
    for (i = 0; s[i]; i++) w += cw(s[i]);
    if (center) {
        for (i = 0; i < 16 * 0x90; i++) dst[i] = 0x11;
        maxw = 280;
    }
    if (w < maxw) maxw = w;
    if (center) x0 = (288 - maxw) / 2;
    for (i = 0; s[i]; i++) {
        int cwid = cw(s[i]);
        const u16 *g;
        if (cwid == 0) continue;
        g = glyph(s[i]);
        for (y = 0; y < 16; y++) {
            u16 row = g[y];
            if (!row) continue;
            for (k = 0; k < cwid; k++) {
                int px;
                u8 *p;
                if (!(row & (0x8000 >> k))) continue;
                px = x0 + ((sx + k) * maxw) / w;
                p = dst + y * 0x90 + (px >> 1);
                *p &= (px & 1) ? 0xFE : 0xEF;
            }
        }
        sx += cwid;
    }
}

void note_list(const NoteEnt *t)
{
    for (; t->dest; t++)
        note_draw((u8 *)t->dest, (const u8 *)t->text, t->maxw, t->center);
}

static void note_title(const u8 *src, int n, u32 lbase, const char *const *seg, u8 *dst)
{
    u32 off = (u32)src - lbase;
    int row, col;
    if (off < 0x1000) {
        const char *s = seg[(off >> 9) * 4 + ((off & 0x1F) >> 3)];
        if (s) {
            note_draw(dst, (const u8 *)s, 280, 1);
            return;
        }
    }
    {
        int x0 = (0x80 - n * 8 + 0x10) / 2;
        for (row = 0; row < 16; row++)
            for (col = 0; col < n * 8; col++)
                dst[row * 0x90 + x0 + col] = src[row * 32 + col];
    }
}

void note_title_f(const u8 *src, int n) { note_title(src, n, 0x8036C000, NOTE_SEG_F, (u8 *)0x803638C0); }
void note_title_a(const u8 *src, int n) { note_title(src, n, 0x8036C000, NOTE_SEG_A, (u8 *)0x803638C0); }
void note_title_i(const u8 *src, int n) { note_title(src, n, 0x80319F50, NOTE_SEG_I, (u8 *)0x803060C0); }

/* ---- title screen: English "Start" button and copyright line (tools/title.py) ---- */
#include "titletex.h"
#define LOGO_ROM 0x00EE0000u   /* tools/logo.py: 9 x 0x800 CI4 logo pieces, then their 16-colour palette */
void title_tex(int idx, int set, u8 *dst, u16 *pal)
{
    const u8 *s = idx == 7 ? TITLE_TEX7 : TITLE_TEX8;
    const u16 *p = idx == 7 ? TITLE_PAL7 : TITLE_PAL8;
    int n = idx == 7 ? (int)sizeof(TITLE_TEX7) : (int)sizeof(TITLE_TEX8), i;
    (void)set;
    if (idx >= 9 && idx <= 17) {            /* English logo pieces straight from the cart */
        rom_dma(LOGO_ROM + (u32)(idx - 9) * 0x800u, dst, 0x800);
        rom_dma(LOGO_ROM + 9u * 0x800u, g_dma, 32);
        for (i = 0; i < 16; i++) pal[i] = ((const u16 *)g_dma)[i];
        return;
    }
    for (i = 0; i < n; i++) dst[i] = s[i];
    for (i = 0; i < 16; i++) pal[i] = p[i];
}

/* ---- fishing newspaper: hand-lettered "Fishing NEWS" masthead (tools/newsmast.py) ----
   The newspaper's 288x216 CI4 background (bottom-up rows) carries つり新聞 on a brown plaque.
   news_bg() runs the game's own loader, then repaints the plaque area pixel by pixel. */
#include "newsmast.h"
void news_bg(int idx, int set, u8 *dst, u16 *pal)
{
    int x, y;
    ((void (*)(int, int, u8 *, u16 *))0x8037D000)(idx, set, dst, pal);
    for (y = 0; y < NM_H; y++) {
        u8 *row = dst + (NM_IMG_H - 1 - (NM_Y0 + y)) * (NM_IMG_W / 2);
        for (x = 0; x < NM_W; x++) {
            int v = NM_PIX[y * (NM_W / 2) + (x >> 1)], X = NM_X0 + x;
            v = (x & 1) ? (v & 15) : (v >> 4);
            row[X >> 1] = (X & 1) ? ((row[X >> 1] & 0xF0) | v) : ((row[X >> 1] & 0x0F) | (v << 4));
        }
    }
}

/* Newspaper header (blue box, 160 px, two lines of the 288 px text layer at 0x80363EA0 /
   0x803647A0).  The original put the fish name there, glued the two cells of "tsuri" after it
   when the name was under 8 cells and cut a 2-cell status word (kouchou / tannou / junchou) out
   of a packed table for line 2; English needs free widths.  news_name() replaces the name's label
   call (0x8020F2C0): it draws "<fish> Fishing" (ordinary articles) or the bare name (tournament
   results) across the 10 cells the caller copies and returns 10, which also switches the
   original "tsuri" paste off.  news_status() replaces the status paste (0x8020F590): the status
   table's English is three lines, one per article type, drawn straight onto line 2. */
#define NEWS_TYPE (*(volatile u8 *)0x80258C50)
static void note_draw(u8 *dst, const u8 *s, int maxw, int center);
s32 news_name(u8 *s, u8 *tex, u8 *pal)
{
    static const char FISHING[] = " Fishing";
    int n, a = 0, w = 0, i;
    GLYPH_STATE = 0;
    BAND_COUNT = 0;
    mcpy(pal, KANJI_PAL, 0x20);
    n = expand(s, g_exp, 64);
    while (g_exp[a] == ' ') a++;
    while (n > a && g_exp[n - 1] == ' ') n--;
    if (NEWS_TYPE < 3)
        for (i = 0; FISHING[i]; i++) g_exp[n++] = (u8)FISHING[i];
    g_exp[n] = 0;
    for (i = a; i < n; i++) w += cw(g_exp[i]);
    fill_cells(tex, 0, 10);
    fit_at(tex, 0, g_exp, a, n, w, 142);   /* the blue box shows 144 px */
    set_state(10);
    return 10;
}

void news_status(void)
{
    int a = 0, b, k;
    expand(*(u8 **)0x8016BC08, g_exp, 96);
    for (k = NEWS_TYPE; k > 0; k--) {
        while (g_exp[a] && g_exp[a] != 1) a++;
        if (g_exp[a]) a++;
    }
    for (b = a; g_exp[b] && g_exp[b] != 1; b++) ;
    g_exp[b] = 0;
    note_draw((u8 *)0x803647A0, g_exp + a, 142, 0);
}

/* ---- Fishing Note map: fish name tags (tools/maplabel.py) ----
   The overlay drew each name in an 8x9 katakana font (0x8020742C) on the note's 288 px layer
   (0x80363680 + dst, 0x90 bytes a row, nibble 2 = tag, 4 = ink), skipping kanji, so 大 fell
   out of "big" names.  map_label() draws the English name with a 9-row micro font instead and
   ml_more() tells the slot finder (0x802065C4) how many grid cells the tag covers. */
#include "maplabel.h"
#define ML_MODE (*(volatile s16 *)0x80258A4C)
static u8 g_ml[48];
static int ml_text(const u8 *s)
{
    int n, i, k, w;
    const u8 *t;
    n = expand(s, g_exp, 48);
    t = g_exp;
    if (n > 4 && t[0] == 'B' && t[1] == 'i' && t[2] == 'g' && t[3] == ' ') { t += 4; n -= 4; }
    for (i = 0; ML_SHORT[i][0]; i++) {
        const char *a = ML_SHORT[i][0];
        for (k = 0; a[k] && a[k] == t[k]; k++) ;
        if (!a[k] && !t[k]) { t = (const u8 *)ML_SHORT[i][1]; break; }
    }
    for (n = 0; t[n] && n < 47; n++) g_ml[n] = t[n];
    g_ml[n] = 0;
    w = 0;
    for (i = 0; i < n; i++) {
        u8 c = g_ml[i];
        if (c < 0x20 || c > 0x7F) continue;
        w += ML_W[c - 0x20];
        if (i + 1 < n && c != ' ' && g_ml[i + 1] != ' ') w++;
    }
    return w;
}

static int ml_more_m(const u8 *s, int i, int mode)
{
    int w = ml_text(s), unit = mode == 2 ? 8 : 12;
    return i + 1 < (w + 2 + unit - 1) / unit + 1;
}
int ml_more(const u8 *s, int i) { return ml_more_m(s, i, ML_MODE); }
int ml_more_i(const u8 *s, int i) { return ml_more_m(s, i, *(volatile s16 *)0x80231A0E); }   /* bug note */

static void ml_px(u8 *base, int col0, int x, int y, int v)
{
    u8 *p;
    x += col0;
    if (x < 0 || x >= 288) return;
    p = base + y * 0x90 + (x >> 1) - (col0 >> 1);
    if (x & 1) *p = (u8)((*p & 0xF0) | v);
    else *p = (u8)((*p & 0x0F) | (v << 4));
}

static void map_label_at(u8 *base, const u8 *s, int dst)
{
    int col0 = (dst % 0x90) * 2, w = ml_text(s), x, y, i;
    for (y = 0; y < 9; y++)
        for (x = 0; x < w + 2; x++) ml_px(base, col0, x, y, 2);
    x = 1;
    for (i = 0; g_ml[i]; i++) {
        u8 c = g_ml[i];
        int cw2, k;
        if (c < 0x20 || c > 0x7F) continue;
        cw2 = ML_W[c - 0x20];
        for (y = 0; y < 9; y++) {
            u8 r = ML_G[c - 0x20][y];
            for (k = 0; k < cw2; k++)
                if (r & (0x80 >> k)) ml_px(base, col0, x + k, y, 4);
        }
        x += cw2;
        if (c != ' ' && g_ml[i + 1] && g_ml[i + 1] != ' ') x++;
    }
}
void map_label(const u8 *s, int dst) { map_label_at((u8 *)0x80363680 + dst, s, dst); }     /* fishing, animal note */
void map_label_i(const u8 *s, int dst) { map_label_at((u8 *)0x80305E80 + dst, s, dst); }   /* bug note */

/* ---- note detail pages: the description is a stream of cells ----
   The fishing note copies a 4-line label texture so that the first screen row shows cells 0-13
   of line 0 (right of the "Habitat" caption) and each later row shows the last two cells of the
   line before followed by cells 0-13 of the next line.  en_desc() wraps the English to those
   rows (first0 cells, then 16) and scatters each row's cells to its place in the stream. */
static s32 desc_stream(u8 *s, u8 *tex, u8 *pal, int first0, int rest, int rows)
{
    int pos = 0, v, st = 0, last = 0;
    GLYPH_STATE = 0;
    BAND_COUNT = 0;
    mcpy(pal, KANJI_PAL, 0x20);
    expand(s, g_exp, EXPMAX);
    for (v = 0; v < rows && g_exp[pos]; v++) {
        int next, brk, end, k, y, n = v == 0 ? first0 : rest;
        end = wrap_w(g_exp, pos, &next, &brk, n * 16 - 2);
        if (v == rows - 1) {
            for (end = pos; g_exp[end] && g_exp[end] != 0x0C; end++) if (g_exp[end] == 1) g_exp[end] = ' ';
            brk = 0;
        }
        mset(g_strip, 0x11, 0x800);
        {
            int w = 0, i;
            for (i = pos; i < end; i++) w += cw(g_exp[i]);
            fit_at(g_strip, 0, g_exp, pos, end, w, n * 16 - 1);
        }
        for (k = 0; k < n; k++) {
            int c = st + k;
            u8 *d = tex + (c >> 4) * 0x800 + ((c & 15) >> 2) * 0x200 + (c & 3) * 8;
            const u8 *s2 = g_strip + (k >> 2) * 0x200 + (k & 3) * 8;
            for (y = 0; y < 16; y++) mcpy(d + y * 32, s2 + y * 32, 8);
        }
        st += n;
        last = st;
        if (brk == 0) break;
        pos = next;
    }
    set_state(((last - 1) & 15) + 1);
    return last;
}

s32 en_desc(u8 *s, u8 *tex, u8 *pal) { return desc_stream(s, tex, pal, 14, 16, 4); }    /* fishing note */
s32 en_desc3(u8 *s, u8 *tex, u8 *pal) { return desc_stream(s, tex, pal, 14, 16, 3); }   /* bug note */
s32 en_desc8(u8 *s, u8 *tex, u8 *pal) { return desc_stream(s, tex, pal, 8, 8, 5); }     /* animal/plant note */

/* one-line label that may use up to `maxc` cells whatever the Japanese width was (the caller
   centres or places it by the returned cell count) */
static s32 wide_label(u8 *s, u8 *tex, u8 *pal, int maxc, int maxpx)
{
    int w = 0, i, col;
    GLYPH_STATE = 0;
    BAND_COUNT = 0;
    mcpy(pal, KANJI_PAL, 0x20);
    expand(s, g_exp, EXPMAX);
    for (i = 0; g_exp[i] && g_exp[i] != 1 && g_exp[i] != 0x0C; i++) w += cw(g_exp[i]);
    if (maxpx > maxc * 16 - 1) maxpx = maxc * 16 - 1;
    if (w > maxpx) {
        col = (maxpx + 15) >> 4;
        fill_cells(tex, 0, col);
        fit_at(tex, 0, g_exp, 0, i, w, maxpx);
    } else {
        col = (w + 15) >> 4;
        if (col < 1) col = 1;
        fill_cells(tex, 0, col);
        draw_at(tex, (col * 16 - w) >> 1, g_exp, 0, i);
    }
    set_state(col);
    return col;
}
s32 en_wide8(u8 *s, u8 *tex, u8 *pal) { return wide_label(s, tex, pal, 8, 127); }
s32 en_diet(u8 *s, u8 *tex, u8 *pal) { return wide_label(s, tex, pal, 8, 80); }   /* animal/plant: half-page panel */
s32 en_wide10(u8 *s, u8 *tex, u8 *pal) { return wide_label(s, tex, pal, 10, 159); }
s32 en_wide14(u8 *s, u8 *tex, u8 *pal) { return wide_label(s, tex, pal, 14, 223); }
s32 en_wide16(u8 *s, u8 *tex, u8 *pal) { return wide_label(s, tex, pal, 16, 255); }
