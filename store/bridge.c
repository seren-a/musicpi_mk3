/* Schwung -> LV2 bridge: runs an unmodified Schwung sound generator, audio FX or
 * MIDI FX module inside any LV2 host. One copy of this library sits in every generated
 * bundle; params.tsv (written by schwung2lv2.py) maps control ports to keys. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <lv2/core/lv2.h>
#include <lv2/atom/atom.h>
#include <lv2/atom/util.h>
#include <lv2/midi/midi.h>
#include <lv2/time/time.h>
#include <lv2/urid/urid.h>
#include <lv2/state/state.h>
#include <stdatomic.h>
#include "plugin_api_v1.h"
#include "audio_fx_api_v2.h"
#include "midi_fx_api_v1.h"
#include "sidechain.h"
#include <dirent.h>
#include <time.h>
static double now_ms(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e3 + t.tv_nsec / 1e6; }

#define BLK MOVE_FRAMES_PER_BLOCK
#define TAPS 16
#define PHASES 256
#define RING 4096            /* power of two */
#define MAXP 512
#define MAXFILES 500
#define MAXMIDI 256

typedef struct { float l[RING], r[RING]; unsigned w; double pos; double step; } Rs;
typedef struct { char key[96]; int type; float def; char **opt; int nopt, sel; } Param; /* 0 float 1 int 2 enum idx 3 enum name 4 file (opt = sorted paths) */
typedef struct { uint8_t d[3]; uint8_t n; } Midi;

typedef struct {
    void *dl; plugin_api_v2_t *gen; audio_fx_api_v2_t *fx; midi_fx_api_v1_t *mfx; void *inst; void (*fx_midi)(void *, const uint8_t *, int, int);
    int is_fx, is_mfx, np; uint32_t cap; LV2_Atom_Sequence *out; double tick, beat, hold; Sidechain *sc; uint32_t scpos; Rs side; int play, trig, since, note; float env; Param p[MAXP]; const float *port[MAXP]; float last[MAXP]; 
    const LV2_Atom_Sequence *in; const float *ain[2]; float *aout[2];
    LV2_URID seq, midi, tpos, tbpm, tspeed, tbeat, tbar, tbpb, aobj, ablank, aflt, adbl, aint, along;
    LV2_URID str, vals; atomic_int restored; int resync; double rate; Rs up, dn; int16_t buf[BLK * 2]; int fill;
    Midi q[MAXMIDI]; uint32_t qf[MAXMIDI]; int nq;
} Self;

/* Host callbacks. Schwung's API gives them no instance pointer, so transport is
 * process-wide, which is correct: every instance follows the same DAW clock. */
static float g_bpm = 120.f; static int g_play = 0; static double g_beat = -1;
static uint8_t g_mem[8192];
static void h_log(const char *m) { (void)m; }
static int h_midi(const uint8_t *m, int n) { (void)m; (void)n; return 0; }
static int h_clock(void) { return g_play ? MOVE_CLOCK_STATUS_RUNNING : MOVE_CLOCK_STATUS_STOPPED; }
static float h_bpm(void) { return g_bpm; }
static double h_beat(void) { return g_play ? g_beat : -1; }
static int h_ch(void *i) { (void)i; return -2; }
static host_api_v1_t g_host = { MOVE_PLUGIN_API_VERSION, MOVE_SAMPLE_RATE, BLK, g_mem,
    MOVE_AUDIO_OUT_OFFSET, MOVE_AUDIO_IN_OFFSET, h_log, h_midi, h_midi, h_clock,
    NULL, NULL, NULL, h_bpm, h_midi, h_ch, h_beat, {0} };

/* Windowed-sinc resampler: the modules are hard-wired to 44.1 kHz / 128 frames. */
static void rs_init(Rs *s, double step) { memset(s, 0, sizeof *s); s->step = step; s->w = TAPS; s->pos = TAPS / 2; }
static void rs_table(float t[PHASES + 1][TAPS], double cut) {
    for (int p = 0; p <= PHASES; p++) { double sum = 0;
        for (int i = 0; i < TAPS; i++) {
            double x = (i - (TAPS / 2 - 1)) - (double)p / PHASES;
            double s = fabs(x) < 1e-9 ? cut : sin(M_PI * cut * x) / (M_PI * x);
            double w = .5 + .5 * cos(M_PI * x / (TAPS / 2)); if (fabs(x) >= TAPS / 2) w = 0;
            t[p][i] = (float)(s * w); sum += s * w; }
        for (int i = 0; i < TAPS; i++) t[p][i] /= (float)sum; }
}
static float g_up[PHASES + 1][TAPS], g_dn[PHASES + 1][TAPS]; static double g_rate = 0;
static void rs_push(Rs *s, float l, float r) { s->l[s->w & (RING - 1)] = l; s->r[s->w & (RING - 1)] = r; s->w++; }
static int rs_ready(const Rs *s) { return (unsigned)floor(s->pos) + TAPS / 2 < s->w; }
static void rs_pull(Rs *s, float t[PHASES + 1][TAPS], float *l, float *r) {
    unsigned b = (unsigned)s->pos; double f = (s->pos - b) * PHASES; int p = (int)f; float a = (float)(f - p), x = 0, y = 0;
    for (int i = 0; i < TAPS; i++) { float c = t[p][i] + a * (t[p + 1][i] - t[p][i]);
        unsigned k = (b + i - (TAPS / 2 - 1)) & (RING - 1); x += c * s->l[k]; y += c * s->r[k]; }
    *l = x; *r = y; s->pos += s->step;
    if (s->pos > 1e9) { unsigned sh = ((unsigned)s->pos / RING - 1) * RING; s->pos -= sh; s->w -= sh; }
}

static int ext_ok(const char *n, char **ext, int k) { size_t l = strlen(n); if (!k) return 1;
    for (int i = 0; i < k; i++) { size_t e = strlen(ext[i]); if (l > e && !strcasecmp(n + l - e, ext[i])) return 1; } return 0; }
static void scan(const char *dir, char **ext, int k, char ***o, int *n, int depth) {
    DIR *d = opendir(dir); if (!d) return; struct dirent *e;
    while ((e = readdir(d)) && *n < MAXFILES * 8) { if (e->d_name[0] == '.') continue; char p[1024]; struct stat st;
        if (snprintf(p, sizeof p, "%s/%s", dir, e->d_name) >= (int)sizeof p || stat(p, &st)) continue;
        if (S_ISDIR(st.st_mode)) { if (depth < 5) scan(p, ext, k, o, n, depth + 1); }
        else if (S_ISREG(st.st_mode) && ext_ok(e->d_name, ext, k)) { *o = realloc(*o, sizeof(char *) * (*n + 1)); (*o)[(*n)++] = strdup(p); } }
    closedir(d); }
static int by_name(const void *a, const void *b) { return strcasecmp(*(char *const *)a, *(char *const *)b); }
/* A file parameter lists its folder and file endings; turn that into the sorted file list. */
static void list_files(Param *p) {
    char **e = p->opt, **f = NULL; int k = p->nopt, n = 0; if (k) scan(e[0], e + 1, k - 1, &f, &n, 0);
    if (n) qsort(f, n, sizeof *f, by_name); for (int i = 0; i < k; i++) free(e[i]); free(e); p->opt = f; p->nopt = n; }

static int16_t i16(float x) { x *= 32768.f; return x > 32767 ? 32767 : x < -32768 ? -32768 : (int16_t)lrintf(x); }
static void load_params(Self *s, const char *bundle) {
    char path[1024]; snprintf(path, sizeof path, "%s/params.tsv", bundle);
    FILE *f = fopen(path, "r"); if (!f) return; char *line = NULL; size_t cap = 0;
    while (getline(&line, &cap, f) > 0 && s->np < MAXP) {
        line[strcspn(line, "\n")] = 0; char *sv, *k = strtok_r(line, "\t", &sv), *ty = strtok_r(NULL, "\t", &sv), *d = strtok_r(NULL, "\t", &sv);
        if (!k || !ty || !d) continue; Param *p = &s->p[s->np];
        p->sel = *k == '!'; snprintf(p->key, sizeof p->key, "%s", k + p->sel); p->type = atoi(ty); p->def = strtof(d, NULL);
        for (char *o; (o = strtok_r(NULL, "\t", &sv));) { p->opt = realloc(p->opt, sizeof(char *) * (p->nopt + 1)); p->opt[p->nopt++] = strdup(o); }
        if (p->type == 4) list_files(p);
        s->last[s->np++] = p->def; }
    free(line); fclose(f);
}
static void send_param(Self *s, int i, float v) {
    Param *p = &s->p[i]; char b[64]; const char *o = b; int n = (int)lrintf(v);
    if (p->type == 0) snprintf(b, sizeof b, "%.6f", v);
    else if (p->type == 4) { if (n < 1 || n > p->nopt) return; o = p->opt[n - 1]; }
    else if (p->type == 3 && n >= 0 && n < p->nopt) o = p->opt[n];
    else snprintf(b, sizeof b, "%d", n);
    if (s->is_mfx) s->mfx->set_param(s->inst, p->key, o); else if (s->is_fx) s->fx->set_param(s->inst, p->key, o); else s->gen->set_param(s->inst, p->key, o);
}

/* What the module itself says a knob stands at. A preset moves knobs without telling the host. 0: it does not say. */
static int read_param(Self *s, int i, float *v) {
    Param *p = &s->p[i]; char b[1024] = "", *e; if (p->type == 4) return 0;
    int n = s->is_mfx ? (s->mfx->get_param ? s->mfx->get_param(s->inst, p->key, b, sizeof b) : -1) : s->is_fx ? (s->fx->get_param ? s->fx->get_param(s->inst, p->key, b, sizeof b) : -1) : s->gen->get_param ? s->gen->get_param(s->inst, p->key, b, sizeof b) : -1;
    if (n <= 0) return 0; b[n < (int)sizeof b ? n : (int)sizeof b - 1] = 0;
    for (int k = 0; k < p->nopt; k++) if (!strcmp(b, p->opt[k])) { *v = (float)k; return 1; }
    float x = strtof(b, &e); if (e == b || !isfinite(x)) return 0;
    *v = p->type ? roundf(x) : x; return 1;
}
/* The state holds one line with what every knob stands at, "x" where the module does not say. The DAW reads it after a preset
 * was chosen; the ports themselves are saved by the host. */
static LV2_State_Status st_save(LV2_Handle h, LV2_State_Store_Function store, LV2_State_Handle sh, uint32_t fl, const LV2_Feature *const *ft) {
    (void)fl; (void)ft; Self *s = h; char *b = malloc(s->np * 24 + 8); size_t n = 0; if (!b) return LV2_STATE_ERR_NO_SPACE; n = sprintf(b, "v1");
    for (int i = 0; i < s->np; i++) { float v; int wait = s->port[i] && *s->port[i] != s->last[i]; /* turned, but not told to the module yet */
        n += !wait && !s->resync && read_param(s, i, &v) && fabsf(v) < 1e9f ? sprintf(b + n, " %.6g", v) : sprintf(b + n, " x"); }
    LV2_State_Status r = store(sh, s->vals, b, n + 1, s->str, LV2_STATE_IS_POD | LV2_STATE_IS_PORTABLE); free(b); return r;
}
static LV2_State_Status st_restore(LV2_Handle h, LV2_State_Retrieve_Function get, LV2_State_Handle sh, uint32_t fl, const LV2_Feature *const *ft) {
    (void)fl; (void)ft; Self *s = h; size_t n = 0; uint32_t t = 0, f = 0;
    if (get(sh, s->vals, &n, &t, &f)) atomic_store(&s->restored, 1); /* not in projects from before: their ports did not follow presets */
    return LV2_STATE_SUCCESS;
}
static const void *extension(const char *uri) { static const LV2_State_Interface S = { st_save, st_restore }; return strcmp(uri, LV2_STATE__interface) ? NULL : &S; }

static void cleanup(LV2_Handle h) {
    Self *s = h; if (s->inst) { if (s->is_mfx) s->mfx->destroy_instance(s->inst); else if (s->is_fx) s->fx->destroy_instance(s->inst); else s->gen->destroy_instance(s->inst); }
    for (int i = 0; i < s->np; i++) { for (int j = 0; j < s->p[i].nopt; j++) free(s->p[i].opt[j]); free(s->p[i].opt); }
    if (s->sc) munmap(s->sc, sizeof *s->sc); if (s->dl) dlclose(s->dl); free(s);
}
static LV2_Handle instantiate(const LV2_Descriptor *d, double rate, const char *bundle, const LV2_Feature *const *ft) {
    (void)d; Self *s = calloc(1, sizeof *s); LV2_URID_Map *m = NULL; if (!s) return NULL;
    for (; ft && *ft; ft++) if (!strcmp((*ft)->URI, LV2_URID__map)) m = (*ft)->data;
    if (!m) { free(s); return NULL; }
#define U(x) m->map(m->handle, x)
    s->seq = U(LV2_ATOM__Sequence); s->midi = U(LV2_MIDI__MidiEvent); s->tpos = U(LV2_TIME__Position); s->tbpm = U(LV2_TIME__beatsPerMinute);
    s->tspeed = U(LV2_TIME__speed); s->tbeat = U(LV2_TIME__barBeat); s->tbar = U(LV2_TIME__bar); s->tbpb = U(LV2_TIME__beatsPerBar);
    s->aobj = U(LV2_ATOM__Object); s->ablank = U(LV2_ATOM__Blank); s->aflt = U(LV2_ATOM__Float); s->adbl = U(LV2_ATOM__Double);
    s->aint = U(LV2_ATOM__Int); s->along = U(LV2_ATOM__Long); s->str = U(LV2_ATOM__String); s->vals = U("urn:schwung-lv2:values");
    char path[1024], dir[1024], so[256] = "dsp.so";
    snprintf(dir, sizeof dir, "%s/module", bundle);
    snprintf(path, sizeof path, "%s/dsp_name", bundle); FILE *f = fopen(path, "r");
    if (f) { if (fgets(so, sizeof so, f)) so[strcspn(so, "\n")] = 0; fclose(f); }
    snprintf(path, sizeof path, "%s/%s", dir, so);
    s->dl = dlopen(path, RTLD_NOW | RTLD_LOCAL | RTLD_NODELETE); /* some modules clean up at exit, so their code has to stay */
    if (!s->dl) { fprintf(stderr, "schwung-lv2: %s\n", dlerror()); cleanup(s); return NULL; }
    move_plugin_init_v2_fn gi = (move_plugin_init_v2_fn)dlsym(s->dl, MOVE_PLUGIN_INIT_V2_SYMBOL);
    audio_fx_init_v2_fn fi = (audio_fx_init_v2_fn)dlsym(s->dl, AUDIO_FX_INIT_V2_SYMBOL);
    midi_fx_init_fn mi = (midi_fx_init_fn)dlsym(s->dl, MIDI_FX_INIT_SYMBOL);
    /* Helm and Vial point HOME at a folder of their own, and the DAW would then keep its projects there. */
    char home[1024]; const char *h0 = getenv("HOME"); if (h0) snprintf(home, sizeof home, "%s", h0);
    if (mi && !fi && !gi) { s->mfx = mi((const struct host_api_v1 *)&g_host); s->is_mfx = 1; if (s->mfx) s->inst = s->mfx->create_instance(dir, NULL); }
    else if (fi) { *(void **)&s->fx_midi = dlsym(s->dl, "move_audio_fx_on_midi"); s->fx = fi(&g_host); s->is_fx = 1; if (s->fx) s->inst = s->fx->create_instance(dir, NULL);
        /* on_midi came later: modules built before it hand over a shorter struct, so only believe a pointer into the module itself */
        Dl_info a, b; if (s->fx && !s->fx_midi && s->fx->on_midi && dladdr((void *)fi, &a) && dladdr((void *)s->fx->on_midi, &b) && a.dli_fbase == b.dli_fbase) s->fx_midi = s->fx->on_midi; }
    else if (gi) { s->gen = gi(&g_host); if (s->gen) s->inst = s->gen->create_instance(dir, NULL); }
    const char *h1 = getenv("HOME"); if (h0 && (!h1 || strcmp(home, h1))) setenv("HOME", home, 1);
    if (!s->inst) { fprintf(stderr, "schwung-lv2: module did not start: %s\n", path); cleanup(s); return NULL; }
    load_params(s, bundle); s->rate = rate; s->beat = -1;
    double cut = .92 * fmin(1, rate / MOVE_SAMPLE_RATE);
    if (g_rate != rate) { rs_table(g_dn, cut); rs_table(g_up, .92 * fmin(1, MOVE_SAMPLE_RATE / rate)); g_rate = rate; }
    rs_init(&s->up, rate / MOVE_SAMPLE_RATE);     /* host -> 44.1k */
    rs_init(&s->dn, MOVE_SAMPLE_RATE / rate);     /* 44.1k -> host */
    if (s->is_fx) for (int i = 0; i < BLK + TAPS; i++) rs_push(&s->dn, 0, 0);
    /* Modules that load in the background ignore knobs until they are ready. */
    snprintf(path, sizeof path, "%s/wait_ms", bundle); if ((f = fopen(path, "r"))) { double w = 0; if (fscanf(f, "%lf", &w) == 1) s->hold = now_ms() + w; fclose(f); }
    snprintf(path, sizeof path, "%s/sidechain", bundle);
    if (!access(path, F_OK) && (s->sc = sc_open())) { s->scpos = atomic_load(&s->sc->w); rs_init(&s->side, rate / MOVE_SAMPLE_RATE); snprintf(path, sizeof path, "%s/sidechain_trigger", bundle); s->trig = !access(path, F_OK); }
    return s;
}
static void connect(LV2_Handle h, uint32_t p, void *d) {
    Self *s = h; int a = s->is_fx || s->is_mfx ? 2 : 0;
    if (s->is_mfx && p) { if (p == 1) { s->out = d; return; } p--; }
    if (p == 0) s->in = d; else if (p <= (uint32_t)a) s->ain[p - 1] = d;
    else if (p <= (uint32_t)a + 2) s->aout[p - 1 - a] = d;
    else if (p - 3 - a < MAXP) s->port[p - 3 - a] = d;
}
static void emit(Self *s, uint32_t frame, uint8_t m[][3], int *len, int n) {
    for (int i = 0; i < n && s->out; i++) { struct { LV2_Atom_Event e; uint8_t d[8]; } E;
        if (len[i] < 1 || len[i] > 3 || m[i][0] < 0x80 || m[i][0] >= 0xf0) continue;
        E.e.time.frames = frame; E.e.body.type = s->midi; E.e.body.size = len[i]; memcpy(&E.e + 1, m[i], len[i]);
        lv2_atom_sequence_append_event(s->out, s->cap, &E.e); }
}
static void midi(Self *s, const uint8_t *m, int n, int src) {
    if (s->is_fx) { if (s->fx_midi) s->fx_midi(s->inst, m, n, src); } else s->gen->on_midi(s->inst, m, n, src);
}
static double num(Self *s, const LV2_Atom *a, double d) {
    if (!a) return d;
    if (a->type == s->aflt) return ((const LV2_Atom_Float *)a)->body; if (a->type == s->adbl) return ((const LV2_Atom_Double *)a)->body;
    if (a->type == s->aint) return ((const LV2_Atom_Int *)a)->body; if (a->type == s->along) return (double)((const LV2_Atom_Long *)a)->body;
    return d;
}
static void block(Self *s) {
    for (int i = 0; i < s->nq; i++) midi(s, s->q[i].d, s->q[i].n, MOVE_MIDI_SOURCE_EXTERNAL);
    s->nq = 0;
    if (s->sc) { int16_t *in = (int16_t *)(g_mem + MOVE_AUDIO_IN_OFFSET);
        for (int i = 0; i < BLK; i++) { float l = 0, r = 0; if (rs_ready(&s->side)) rs_pull(&s->side, g_up, &l, &r); in[2 * i] = i16(l); in[2 * i + 1] = i16(r); }
        if (s->trig) { /* a hit on the bus plays the module's trigger note, e.g. kick -> ducker */
            float p = 0; for (int i = 0; i < 2 * BLK; i++) p = fmaxf(p, abs(in[i]) / 32768.f);
            int ch = 0, n = 36; for (int i = 0; i < s->np; i++) { if (!strcmp(s->p[i].key, "trigger_note")) n = (int)s->last[i]; if (!strcmp(s->p[i].key, "channel") && s->last[i] > 0) ch = (int)s->last[i] - 1; }
            if (p > .05f && p > 2 * s->env && s->since > 17) { uint8_t m[3] = { 0x90 | (ch & 15), n & 127, (uint8_t)fminf(127, 40 + p * 90) }; midi(s, m, 3, MOVE_MIDI_SOURCE_EXTERNAL); s->note = n | ch << 8 | 1 << 16; s->since = 0; }
            else if (s->note && p < .02f) { uint8_t m[3] = { 0x80 | (s->note >> 8 & 15), s->note & 127, 0 }; midi(s, m, 3, MOVE_MIDI_SOURCE_EXTERNAL); s->note = 0; }
            s->env = fmaxf(p, s->env * .93f); s->since++; } }
    if (s->is_fx) s->fx->process_block(s->inst, s->buf, BLK); else s->gen->render_block(s->inst, s->buf, BLK);
    for (int i = 0; i < BLK; i++) rs_push(&s->dn, s->buf[2 * i] / 32768.f, s->buf[2 * i + 1] / 32768.f);
}

/* MIDI FX: every input event, clock pulse and 128-frame tick in time order. */
static void run_midi(Self *s, uint32_t n, double b0, int was) {
    uint8_t m[MIDI_FX_MAX_OUT_MSGS][3]; int len[MIDI_FX_MAX_OUT_MSGS]; double tk = BLK * s->rate / MOVE_SAMPLE_RATE, bpf = g_bpm / 60 / s->rate;
    if (s->out) { s->cap = s->out->atom.size - sizeof(LV2_Atom_Sequence_Body); s->out->atom.type = s->seq; s->out->atom.size = sizeof(LV2_Atom_Sequence_Body); s->out->body.unit = 0; s->out->body.pad = 0; }
#define PUT(f, d, l) emit(s, f, m, len, s->mfx->process_midi(s->inst, d, l, m, len, MIDI_FX_MAX_OUT_MSGS))
    if (g_play != was) { uint8_t c = g_play ? 0xfa : 0xfc; PUT(0, &c, 1); }
    double clk = g_play && b0 >= 0 ? ceil(b0 * 24 - 1e-9) : -1; int q = 0;
    for (;;) { double tq = q < s->nq ? s->qf[q] : 1e18, tc = clk >= 0 ? fmax(0, (clk / 24 - b0) / bpf) : 1e18, t = fmin(tq, fmin(tc, s->tick)); if (t >= n) break; uint32_t f = (uint32_t)t;
        if (g_play && b0 >= 0) g_beat = b0 + t * bpf;
        if (t == tc) { uint8_t c = 0xf8; PUT(f, &c, 1); clk++; }
        else if (t == tq) { PUT(f, s->q[q].d, s->q[q].n); q++; }
        else { if (s->mfx->tick) emit(s, f, m, len, s->mfx->tick(s->inst, BLK, MOVE_SAMPLE_RATE, m, len, MIDI_FX_MAX_OUT_MSGS)); s->tick += tk; } }
    s->nq = 0; s->tick -= n; if (b0 >= 0) g_beat = b0;
    for (int c = 0; c < 2; c++) if (s->aout[c] && s->ain[c] && s->aout[c] != s->ain[c]) memmove(s->aout[c], s->ain[c], n * sizeof(float));
}
static void run(LV2_Handle h, uint32_t n) {
    Self *s = h; int was = s->play; double b0 = s->beat;
    if (s->in) LV2_ATOM_SEQUENCE_FOREACH(s->in, ev) {
        if (ev->body.type == s->midi) { const uint8_t *m = (const uint8_t *)(ev + 1);
            if (ev->body.size && ev->body.size <= 3 && m[0] < 0xf0 && s->nq < MAXMIDI) { s->qf[s->nq] = (uint32_t)ev->time.frames < n ? ev->time.frames : n - 1; Midi *q = &s->q[s->nq++]; q->n = ev->body.size; memcpy(q->d, m, q->n); }
        } else if (ev->body.type == s->aobj || ev->body.type == s->ablank) {
            const LV2_Atom_Object *o = (const LV2_Atom_Object *)&ev->body; if (o->body.otype != s->tpos) continue;
            const LV2_Atom *bpm = 0, *sp = 0, *bb = 0, *bar = 0, *bpb = 0;
            lv2_atom_object_get(o, s->tbpm, &bpm, s->tspeed, &sp, s->tbeat, &bb, s->tbar, &bar, s->tbpb, &bpb, 0);
            double t = num(s, bpm, g_bpm); if (t > 0) g_bpm = (float)t;
            g_play = num(s, sp, g_play) > 0; double x = num(s, bb, -1); if (x >= 0) g_beat = num(s, bar, 0) * num(s, bpb, 4) + x; b0 = g_beat; } }
    if (b0 >= 0) { g_beat = b0; s->beat = g_play ? b0 + n * g_bpm / 60 / s->rate : b0; } /* carry on if the host reports only changes */
    /* Send only what differs from the module's own state. Preset, bank, kit ... go first; the
     * other knobs follow 400 ms later, or a restored project would be overwritten by its preset. */
    double t = now_ms(); if (atomic_exchange(&s->restored, 0)) s->resync = 1;
    if (t >= s->hold) { int sel = 0;
        for (int k = 1; k >= 0; k--) { if (!k && sel) { s->hold = t + 400; break; }
            /* After a restore the ports are right, and the preset has moved knobs away from them */
            if (!k && s->resync) { s->resync = 0; for (int i = 0; i < s->np; i++) { float v; if (!s->p[i].sel && read_param(s, i, &v)) s->last[i] = v; } }
            for (int i = 0; i < s->np; i++) if (s->p[i].sel == k && s->port[i] && *s->port[i] != s->last[i]) { s->last[i] = *s->port[i]; send_param(s, i, s->last[i]); sel |= k; } } }
    if (s->is_mfx) { run_midi(s, n, b0, was); s->play = g_play; return; }
    if (s->sc) { float t[256][2]; sc_sync(s->sc, &s->scpos, n); for (uint32_t o = 0; o < n;) { uint32_t k = n - o < 256 ? n - o : 256; sc_read(s->sc, &s->scpos, t, k); for (uint32_t i = 0; i < k; i++) rs_push(&s->side, t[i][0], t[i][1]); o += k; } }
    if (g_play != was) { uint8_t c = g_play ? 0xfa : 0xfc; midi(s, &c, 1, MOVE_MIDI_SOURCE_HOST); }
    s->play = g_play;
    if (g_play && b0 >= 0) { /* 24 PPQN clock for tempo-synced modules */
        double b1 = b0 + n / s->rate * g_bpm / 60; uint8_t c = 0xf8;
        for (long k = (long)ceil(b0 * 24 - 1e-9); k < b1 * 24 - 1e-9; k++) midi(s, &c, 1, MOVE_MIDI_SOURCE_HOST); }
    for (uint32_t i = 0; i < n; i++) {
        if (s->is_fx) { rs_push(&s->up, s->ain[0][i], s->ain[1][i]);
            while (rs_ready(&s->up)) { float l, r; rs_pull(&s->up, g_up, &l, &r); s->buf[2 * s->fill] = i16(l); s->buf[2 * s->fill + 1] = i16(r);
                if (++s->fill == BLK) { block(s); s->fill = 0; } }
        } else while (!rs_ready(&s->dn)) block(s);
        float l = 0, r = 0; if (rs_ready(&s->dn)) rs_pull(&s->dn, g_dn, &l, &r);
        s->aout[0][i] = l; s->aout[1][i] = r; }
}
static LV2_Descriptor D = { NULL, instantiate, connect, NULL, run, NULL, cleanup, extension };
/* The plugin URI depends on the bundle, so read it from the file next to us. */
LV2_SYMBOL_EXPORT const LV2_Descriptor *lv2_descriptor(uint32_t i) {
    static char uri[512]; if (i) return NULL;
    if (!D.URI) { Dl_info in; char p[1024]; if (!dladdr((void *)lv2_descriptor, &in)) return NULL;
        snprintf(p, sizeof p, "%s", in.dli_fname); char *e = strrchr(p, '/'); if (!e) return NULL; snprintf(e, sizeof p - (e - p), "/uri");
        FILE *f = fopen(p, "r"); if (!f) return NULL; if (fgets(uri, sizeof uri, f)) uri[strcspn(uri, "\n")] = 0; fclose(f); D.URI = uri; }
    return &D;
}
