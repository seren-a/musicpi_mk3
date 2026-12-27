/* Loads one generated LV2 plugin and listens to it.
   check PLUGIN.so SPEC RATE BLOCK [out.f32] ; SPEC: one line per control: port min max default integer */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <lv2/core/lv2.h>
#include <lv2/atom/atom.h>
#include <lv2/atom/forge.h>
#include <lv2/atom/util.h>
#include <lv2/midi/midi.h>
#include <lv2/time/time.h>
#include <lv2/urid/urid.h>
static char *uris[512]; static int nu;
static LV2_URID map(void *h, const char *u) { (void)h; for (int i = 0; i < nu; i++) if (!strcmp(uris[i], u)) return i + 1; uris[nu++] = strdup(u); return nu; }
static LV2_URID_Map um = { NULL, map };
typedef struct { int port, whole; float lo, hi, def, v; } C;
static C c[64]; static int nc, fx, first; static const LV2_Descriptor *d; static LV2_Handle h; static LV2_Atom_Forge fg;
static uint8_t abuf[8192]; static float inL[8192], inR[8192], oL[8192], oR[8192]; static double rate, beat = 0; static int bs, playing = 1; static float bpm = 126;
static double cpu; static long done;
static uint32_t rs = 7; static float rnd(void) { rs = rs * 1664525u + 1013904223u; return (rs >> 8) / 16777216.f; }
typedef struct { int frame; uint8_t m[3]; } Ev;
static int bad;
static float step(const Ev *e, int ne, int n, FILE *f) {           /* one block; returns the peak */
    LV2_Atom_Forge_Frame fr, of; lv2_atom_forge_set_buffer(&fg, abuf, sizeof abuf); lv2_atom_forge_sequence_head(&fg, &fr, 0);
    lv2_atom_forge_frame_time(&fg, 0); lv2_atom_forge_object(&fg, &of, 0, map(0, LV2_TIME__Position));
    lv2_atom_forge_key(&fg, map(0, LV2_TIME__speed)); lv2_atom_forge_float(&fg, playing); lv2_atom_forge_key(&fg, map(0, LV2_TIME__beatsPerMinute)); lv2_atom_forge_float(&fg, bpm);
    lv2_atom_forge_key(&fg, map(0, LV2_TIME__bar)); lv2_atom_forge_long(&fg, (int64_t)(beat / 4)); lv2_atom_forge_key(&fg, map(0, LV2_TIME__barBeat)); lv2_atom_forge_float(&fg, (float)fmod(beat, 4)); lv2_atom_forge_key(&fg, map(0, LV2_TIME__beatsPerBar)); lv2_atom_forge_float(&fg, 4);
    lv2_atom_forge_pop(&fg, &of);
    for (int i = 0; i < ne; i++) { lv2_atom_forge_frame_time(&fg, e[i].frame); lv2_atom_forge_atom(&fg, 3, map(0, LV2_MIDI__MidiEvent)); lv2_atom_forge_write(&fg, e[i].m, 3); }
    lv2_atom_forge_pop(&fg, &fr); struct timespec a, b; clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &a); d->run(h, n); clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &b);
    cpu += (b.tv_sec - a.tv_sec) + (b.tv_nsec - a.tv_nsec) * 1e-9; done += n; if (playing) beat += n / rate * bpm / 60; float p = 0;
    for (int i = 0; i < n; i++) { if (!isfinite(oL[i]) || !isfinite(oR[i])) bad++; p = fmaxf(p, fmaxf(fabsf(oL[i]), fabsf(oR[i]))); if (f) { float z[2] = { oL[i], oR[i] }; fwrite(z, 4, 2, f); } }
    return p; }
static float seconds(double s, FILE *f) { float p = 0; for (long k = 0; k < s * rate; k += bs) p = fmaxf(p, step(0, 0, bs, f)); return p; }
static float note(int on, int k, FILE *f) { Ev e = { bs / 3, { on ? 0x90 : 0x80, k, 100 } }; return step(&e, 1, bs, f); }
static double pitch(double s) {                                    /* autocorrelation of what sounds now */
    int n = (int)(s * rate), w = 0; float *x = malloc(n * sizeof *x); while (w < n) { step(0, 0, bs, 0); for (int i = 0; i < bs && w < n; i++) x[w++] = oL[i] + oR[i]; }
    int lo = rate / 1000, hi = rate / 40; double best = 0; int at = 0; double *r = calloc(hi + 2, sizeof *r); int m = n - hi - 1; double e0 = 1e-12; for (int i = 0; i < m; i++) e0 += x[i] * x[i];
    for (int t = lo; t <= hi; t++) { double q = 0, e = 1e-12; for (int i = 0; i < m; i++) { q += x[i] * x[i + t]; e += x[i + t] * x[i + t]; } r[t] = q / sqrt(e0 * e); if (r[t] > best) best = r[t]; }
    for (int t = lo + 1; t < hi; t++) if (r[t] > .93 * best && r[t] >= r[t - 1] && r[t] >= r[t + 1]) { at = t; break; } double u = 0; if (at) { double A = r[at - 1], B = r[at], D = r[at + 1]; u = rate / (at + .5 * (A - D) / (A - 2 * B + D)); } free(x); free(r); return best > .5 ? u : 0; }
int main(int ac, char **av) {
    if (ac < 5) return 2; rate = atof(av[3]); bs = atoi(av[4]); FILE *sp = fopen(av[2], "r"), *f = ac > 5 ? fopen(av[5], "wb") : 0; if (fscanf(sp, "%d", &fx) != 1) return 2; first = fx ? 5 : 3;
    while (fscanf(sp, "%d %f %f %f %d", &c[nc].port, &c[nc].lo, &c[nc].hi, &c[nc].def, &c[nc].whole) == 5) { c[nc].v = c[nc].def; nc++; }
    void *dl = dlopen(av[1], RTLD_NOW | RTLD_LOCAL); if (!dl) { puts(dlerror()); return 1; } LV2_Descriptor_Function g = (LV2_Descriptor_Function)dlsym(dl, "lv2_descriptor"); d = g(0);
    lv2_atom_forge_init(&fg, &um); LV2_Feature mf = { LV2_URID__map, &um }; const LV2_Feature *fe[] = { &mf, 0 };
    struct timespec a, b; clock_gettime(CLOCK_MONOTONIC, &a); h = d->instantiate(d, rate, "/tmp", fe); clock_gettime(CLOCK_MONOTONIC, &b); if (!h) { puts("no instance"); return 1; }
    printf("start %.0f ms", (b.tv_sec - a.tv_sec) * 1e3 + (b.tv_nsec - a.tv_nsec) * 1e-6);
    d->connect_port(h, 0, abuf); if (fx) { d->connect_port(h, 1, inL); d->connect_port(h, 2, inR); d->connect_port(h, 3, oL); d->connect_port(h, 4, oR); } else { d->connect_port(h, 1, oL); d->connect_port(h, 2, oR); }
    for (int i = 0; i < nc; i++) d->connect_port(h, c[i].port, &c[i].v); if (d->activate) d->activate(h);
    float quiet = seconds(.3, f);
    if (fx) {
        /* a burst, then the tail */
        double ph = 0; for (long k = 0; k < rate * .4; k += bs) { for (int i = 0; i < bs; i++) { ph += 220 / rate; inL[i] = .5f * (float)sin(2 * M_PI * ph) * (k + i < rate * .2); inR[i] = .3f * (float)sin(3 * M_PI * ph) * (k + i < rate * .2); } step(0, 0, bs, f); }
        memset(inL, 0, sizeof inL); memset(inR, 0, sizeof inR); float t1 = seconds(1, f); for (int i = 0; i < 40; i++) seconds(1, 0); float t2 = seconds(.5, 0);
        printf(" | before %.5f, tail after the burst %.4f, 40 s later %.5f", quiet, t1, t2);
        for (int i = 0; i < nc; i++) if (i == nc - 1) c[i].v = 0;   /* Mix 0: must be the input itself */
        seconds(.5, 0); double err = 0; for (int k = 0; k < 50; k++) { static double q; for (int i = 0; i < bs; i++) { q += 300 / rate; inL[i] = .5f * (float)sin(2 * M_PI * q); inR[i] = -inL[i]; } step(0, 0, bs, 0); if (rate == 48000) for (int i = 0; i < bs; i++) err = fmax(err, fabs(oL[i] - inL[i]) + fabs(oR[i] - inR[i])); }
        printf(", dry error %.5f", err); c[nc - 1].v = c[nc - 1].def;
    } else {
        note(1, 57, f); float on = seconds(1.2, f); double hz = pitch(.25); note(0, 57, f); seconds(1, f); for (int i = 0; i < 8; i++) seconds(1, 0); float off = seconds(.5, 0);
        note(1, 69, f); seconds(.8, f); double hz2 = pitch(.2); note(0, 69, f); seconds(3, 0);
        printf(" | before %.5f, note %.3f (%.1f Hz, an octave up %.1f Hz), 9 s after %.5f", quiet, on, hz, hz2, off);
        static const int ch[] = { 48, 55, 60, 63, 67, 70, 74, 79 }; float p = 0; for (int i = 0; i < 8; i++) p = fmaxf(p, note(1, ch[i], f)); cpu = 0; done = 0; p = fmaxf(p, seconds(1.5, f)); printf(", chord %.3f", p);
        printf(", cpu %.1f %%", 100 * cpu / (done / rate)); for (int i = 0; i < 8; i++) note(0, ch[i], f); seconds(2, f);
    }
    if (fx) { cpu = 0; done = 0; for (int k = 0; k < rate / bs; k++) { for (int i = 0; i < bs; i++) { inL[i] = rnd() - .5f; inR[i] = rnd() - .5f; } step(0, 0, bs, 0); } printf(", cpu %.1f %%", 100 * cpu / (done / rate)); }
    /* a rough hand: every knob anywhere, notes at random, blocks of odd sizes */
    float worst = 0; for (int k = 0; k < 1500; k++) {
        if (k % 5 == 0) { C *q = &c[(int)(rnd() * nc)]; q->v = q->lo + rnd() * (q->hi - q->lo); if (q->whole) q->v = roundf(q->v); } if (k % 97 == 0) { playing = !playing; bpm = 40 + rnd() * 200; beat = floor(rnd() * 64); }
        Ev e[4]; int ne = 0; int n = 1 + (int)(rnd() * bs); if (!fx) for (; ne < (int)(rnd() * 4); ne++) e[ne] = (Ev){ ne * n / 5, { rnd() < .6 ? 0x90 : 0x80, 24 + (int)(rnd() * 80), 1 + (int)(rnd() * 126) } };
        for (int i = 0; i < n; i++) { inL[i] = 2 * (rnd() - .5f); inR[i] = 2 * (rnd() - .5f); } worst = fmaxf(worst, step(e, ne, n, 0)); }
    printf(" | rough hand: peak %.2f%s\n", worst, bad ? " NOT FINITE" : ""); d->cleanup(h); if (f) fclose(f); return bad != 0; }
