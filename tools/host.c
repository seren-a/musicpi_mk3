/* host <bundle> <out.f32> <rate> <blk> <secs> <note|-1> [key=val...] : minimal LV2 host for tests */
#include <dlfcn.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <lv2/core/lv2.h>
#include <lv2/atom/atom.h>
#include <lv2/atom/util.h>
#include <lv2/midi/midi.h>
#include <lv2/urid/urid.h>
#include <lv2/time/time.h>
#include <lv2/atom/forge.h>
static char *U[99]; static int nu;
static LV2_URID map(void *h, const char *u) { (void)h; for (int i = 0; i < nu; i++) if (!strcmp(U[i], u)) return i + 1; U[nu++] = strdup(u); return nu; }
int main(int c, char **v) { (void)c; char p[1024], bd[1024]; snprintf(bd, sizeof bd, "%s/", v[1]); snprintf(p, sizeof p, "%s/bridge.so", v[1]);
    void *d = dlopen(p, RTLD_NOW); if (!d) { puts(dlerror()); return 1; }
    const LV2_Descriptor *D = ((LV2_Descriptor_Function)dlsym(d, "lv2_descriptor"))(0); LV2_URID_Map m = { 0, map }; LV2_Feature f = { LV2_URID__map, &m }; const LV2_Feature *F[] = { &f, 0 };
    double sr = atof(v[3]); int n = atoi(v[4]), note = atoi(v[6]); LV2_Handle h = D->instantiate(D, sr, bd, F); if (!h) return 2;
    snprintf(p, sizeof p, "%s/module/module.json", v[1]); FILE *j = fopen(p, "r"); static char js[1 << 20]; if (fread(js, 1, sizeof js - 1, j)) {} int mf = strstr(js, "\"midi_fx\"") != 0, fx = mf || strstr(js, "\"audio_fx\"") != 0, play = getenv("PLAY") != 0; static union { LV2_Atom_Sequence s; char b[16384]; } O; long nout = 0; LV2_Atom_Forge fg; lv2_atom_forge_init(&fg, &m);
    static float ctl[1024], in[8192], o[2][8192]; snprintf(p, sizeof p, "%s/params.tsv", v[1]); FILE *t = fopen(p, "r"); char *L = 0; size_t z = 0; int np = 0;
    while (getline(&L, &z, t) > 0) { char *s, *k = strtok_r(L, "\t", &s); k += *k == '!'; strtok_r(0, "\t", &s); ctl[np] = atof(strtok_r(0, "\t\n", &s)); for (int i = 7; i < c; i++) { char *e = strchr(v[i], '='); if ((size_t)(e - v[i]) == strlen(k) && !strncmp(v[i], k, e - v[i])) ctl[np] = atof(e + 1); } np++; }
    static union { LV2_Atom_Sequence s; char b[1024]; } A; int a = fx ? 2 : 0; D->connect_port(h, 0, &A); if (mf) { D->connect_port(h, 1, &O); a = 3; } if (fx) { D->connect_port(h, a - 1, in); D->connect_port(h, a, in); }
    D->connect_port(h, 1 + a, o[0]); D->connect_port(h, 2 + a, o[1]); for (int i = 0; i < np; i++) D->connect_port(h, 3 + a + i, &ctl[i]);
    { static char z[64]; LV2_Atom_Sequence *e = (void *)z; e->atom.type = map(0, LV2_ATOM__Sequence); e->atom.size = sizeof(LV2_Atom_Sequence_Body); D->connect_port(h, 0, z); long wb = getenv("WARM") ? (long)(atof(getenv("WARM")) * sr / n) : 0;
        for (long q = 0; q < wb; q++) { O.s.atom.size = sizeof O - 8; D->run(h, n); struct timespec d = { 0, (long)(1e9 * n / sr * .8) }; nanosleep(&d, 0); } D->connect_port(h, 0, &A); }
    FILE *w = fopen(v[2], "wb"); long tot = (long)(atof(v[5]) * sr), off = tot * 3 / 4; struct timespec x, y; clock_gettime(CLOCK_MONOTONIC, &x);
    for (long q = 0; q < tot; q += n) { A.s.atom.type = map(0, LV2_ATOM__Sequence); A.s.atom.size = sizeof(LV2_Atom_Sequence_Body); A.s.body.unit = 0; A.s.body.pad = 0;
        if (play) { static char fb[512]; lv2_atom_forge_set_buffer(&fg, (uint8_t *)fb, sizeof fb); LV2_Atom_Forge_Frame fr; lv2_atom_forge_frame_time(&fg, 0); lv2_atom_forge_object(&fg, &fr, 0, map(0, LV2_TIME__Position)); double bt = q / sr * 2; int stop = q > tot * 7 / 8;
            lv2_atom_forge_key(&fg, map(0, LV2_TIME__speed)); lv2_atom_forge_float(&fg, stop ? 0 : 1); lv2_atom_forge_key(&fg, map(0, LV2_TIME__beatsPerMinute)); lv2_atom_forge_float(&fg, 120); lv2_atom_forge_key(&fg, map(0, LV2_TIME__bar)); lv2_atom_forge_long(&fg, (long)(bt / 4)); lv2_atom_forge_key(&fg, map(0, LV2_TIME__beatsPerBar)); lv2_atom_forge_float(&fg, 4); lv2_atom_forge_key(&fg, map(0, LV2_TIME__barBeat)); lv2_atom_forge_double(&fg, fmod(bt, 4)); lv2_atom_forge_pop(&fg, &fr);
            lv2_atom_sequence_append_event(&A.s, sizeof A - 16, (LV2_Atom_Event *)fb); }
        O.s.atom.size = sizeof O - 8; int on = q == 0, of = q <= off && q + n > off; if (note >= 0 && (on || of)) { struct { LV2_Atom_Event e; uint8_t m[8]; } E = { { { 0 }, { 3, map(0, LV2_MIDI__MidiEvent) } }, { on ? 0x90 : 0x80, note, 100 } }; lv2_atom_sequence_append_event(&A.s, sizeof A - 16, &E.e); }
        for (int i = 0; i < n; i++) in[i] = .4f * sinf(2 * M_PI * 440 * (q + i) / sr); D->run(h, n); if (mf) LV2_ATOM_SEQUENCE_FOREACH(&O.s, e) { nout++; if (getenv("DUMP")) { const uint8_t *z = (const uint8_t *)(e + 1); fprintf(stderr, "%.4f %02x %d %d\n", (q + e->time.frames) / sr, z[0], z[1], z[2]); } } for (int i = 0; i < n; i++) { fwrite(&o[0][i], 4, 1, w); fwrite(&o[1][i], 4, 1, w); } }
    clock_gettime(CLOCK_MONOTONIC, &y); printf("cpu %.1f%% params %d fx %d midi %ld\n", 100 * ((y.tv_sec - x.tv_sec) + (y.tv_nsec - x.tv_nsec) / 1e9) / atof(v[5]), np, fx, nout); fclose(w); D->cleanup(h); return 0; }
