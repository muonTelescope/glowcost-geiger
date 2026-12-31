#include "shell.h"
#include "fx.h"

struct txt { char *p; unsigned n; };
static void ch(struct txt *t, char c) { if (t->n < OUT_MAX) t->p[t->n++] = c; }
static void str(struct txt *t, const char *s) { while (*s) ch(t, *s++); }
static void dec(struct txt *t, uint32_t v) { char b[10]; int n = 0; do b[n++] = (char)('0' + v % 10); while (v /= 10); while (n) ch(t, b[--n]); }
static void hex(struct txt *t, uint8_t v) { static const char d[] = "0123456789abcdef"; ch(t, d[v >> 4]); ch(t, d[v & 15]); }

static bool word(const char **p, const char *w) {
    const char *q = *p; while (*w) if (*q++ != *w++) return false;
    if (*q && *q != ' ') return false;
    *p = q; return true;
}
static bool num(const char **p, uint32_t *v) {      /* decimal or 0x..; false when missing, malformed or above 65535 */
    const char *q = *p; uint32_t x = 0; int n = 0; bool h = false;
    while (*q == ' ') q++;
    if (q[0] == '0' && q[1] == 'x') { h = true; q += 2; }
    for (;; q++, n++) {
        int d = *q >= '0' && *q <= '9' ? *q - '0' : h && *q >= 'a' && *q <= 'f' ? *q - 'a' + 10 : -1;
        if (d < 0) break;
        x = x * (h ? 16 : 10) + (uint32_t)d; if (x > 65535) return false;
    }
    if (!n || (*q && *q != ' ')) return false;
    *p = q; *v = x; return true;
}
static bool end(const char *p) { while (*p == ' ') p++; return !*p; }

unsigned log_line(const struct state *s, char *out) {
    struct txt t = { out, 0 }; uint8_t m[REG_LEN]; snapshot(s, m);
    str(&t, "s="); dec(&t, s->uptime); str(&t, " count="); dec(&t, s->n.total); str(&t, " cps="); dec(&t, s->n.cps); str(&t, " cpm="); dec(&t, s->n.cpm);
    str(&t, " hv="); dec(&t, s->hv.dv / 10u); ch(&t, '.'); dec(&t, s->hv.dv % 10u); str(&t, " status=0x"); hex(&t, m[REG_STATUS]); str(&t, " fault="); dec(&t, s->hv.fault); str(&t, " width="); dec(&t, s->shape.avg / 64); ch(&t, '.'); dec(&t, s->shape.avg / 16 % 4 * 25 / 10); str(&t, "\r\n");
    return t.n;
}

unsigned event_line(const struct event *e, char *out) {
    struct txt t = { out, 0 }; str(&t, "p="); dec(&t, e->ms); str(&t, " gap="); dec(&t, e->gap_us); str(&t, " width="); dec(&t, e->width / 4u); ch(&t, '.'); dec(&t, e->width % 4u * 25 / 10); str(&t, "\r\n");
    return t.n;
}
unsigned wave_line(const struct wave *w, char *out) {
    struct txt t = { out, 0 }; str(&t, "w="); dec(&t, w->ms); str(&t, " lag="); dec(&t, w->lag); str(&t, " took="); dec(&t, w->took); ch(&t, ' ');
    for (int i = 0; i < WAVE; i++) hex(&t, (uint8_t)(w->v[i] >> 4));
    str(&t, "\r\n"); return t.n;
}

unsigned shell_line(struct state *s, const char *p, char *out) {
    struct txt t = { out, 0 }; uint32_t a, b; uint8_t m[REG_LEN];
    while (*p == ' ') p++;
    if (!*p) return 0;
    if (word(&p, "hv") && num(&p, &a) && a <= 1 && end(p)) reg_write(s, REG_CTRL, (uint8_t)a);
    else if (word(&p, "clear") && end(p)) reg_write(s, REG_CMD, CMD_CLEAR);
    else if (word(&p, "save") && end(p)) reg_write(s, REG_CMD, CMD_SAVE);
    else if (word(&p, "boot") && end(p)) { reg_write(s, REG_CTRL, 0); s->boot = true; }
    else if (word(&p, "all") && num(&p, &a) && a <= 255 && end(p)) for (int i = 0; i < LEDS; i++) reg_write(s, (uint8_t)(REG_LED + i), (uint8_t)a);
    else if (word(&p, "led") && num(&p, &a) && a >= 1 && a <= LEDS && num(&p, &b) && b <= 255 && end(p)) reg_write(s, (uint8_t)(REG_LED + a - 1), (uint8_t)b);
    else if (word(&p, "fx") && num(&p, &a) && a <= EFFECTS && end(p)) reg_write(s, REG_LEDMODE, (uint8_t)(2 + a));
    else if (word(&p, "stream") && num(&p, &a) && a <= 1 && end(p)) s->stream = a;
    else if (word(&p, "check") && end(p) && !s->hv.on) s->check = true;
    else if (word(&p, "shape") && end(p)) { for (int i = 0; i < BINS; i++) { if (i) ch(&t, ' '); dec(&t, s->shape.bin[i]); } str(&t, "\r\n"); return t.n; }
    else if (word(&p, "r") && num(&p, &a) && num(&p, &b) && b >= 1 && b <= 32 && a + b <= REG_LEN && end(p)) {
        snapshot(s, m);
        for (uint32_t i = 0; i < b; i++) { if (i) ch(&t, ' '); hex(&t, m[a + i]); }
        str(&t, "\r\n"); return t.n;
    } else if (word(&p, "w") && num(&p, &a) && a < REG_LEN && !end(p)) {
        const char *q = p; uint32_t i = a;
        while (!end(q)) if (!num(&q, &b) || b > 255 || i++ >= REG_LEN) goto bad;     /* check everything before changing anything */
        for (i = a; num(&p, &b); i++) reg_write(s, (uint8_t)i, (uint8_t)b);
    } else goto bad;
    str(&t, "ok\r\n"); return t.n;
bad:
    str(&t, "? hv 0|1, clear, all 0-255, led 1-42 0-255, fx 0-11, shape, stream 0|1, check, r REG N, w REG VALUE..., save, boot\r\n"); return t.n;
}
