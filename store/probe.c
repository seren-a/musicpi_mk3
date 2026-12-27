/* Asks a module for its live parameter list; many modules do not put it in module.json. */
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "plugin_api_v1.h"
#include "audio_fx_api_v2.h"
#include "midi_fx_api_v1.h"
static uint8_t mem[8192];
static void lg(const char *m) { (void)m; }
static int md(const uint8_t *m, int n) { (void)m; (void)n; return 0; }
static int ck(void) { return 1; }
static float bp(void) { return 120; }
static host_api_v1_t H = { 1, 44100, 128, mem, 256, 2304, lg, md, md, ck, 0, 0, 0, bp, md, 0, 0, {0} };
int main(int c, char **v) { /* probe <module dir> <so> [key...] */
    char p[1024]; static char b[262144]; if (c < 3) return 2; snprintf(p, sizeof p, "%s/%s", v[1], v[2]);
    void *d = dlopen(p, RTLD_NOW); if (!d) { fprintf(stderr, "%s\n", dlerror()); return 1; }
    audio_fx_init_v2_fn f = (audio_fx_init_v2_fn)dlsym(d, AUDIO_FX_INIT_V2_SYMBOL); move_plugin_init_v2_fn g = (move_plugin_init_v2_fn)dlsym(d, MOVE_PLUGIN_INIT_V2_SYMBOL);
    void (*run)(void *, int16_t *, int) = 0; int (*get)(void *, const char *, char *, int) = 0; void *i = 0;
    if (f) { audio_fx_api_v2_t *a = f(&H); if (a) { i = a->create_instance(v[1], 0); get = a->get_param; run = a->process_block; } }
    else if (g) { plugin_api_v2_t *a = g(&H); if (a) { i = a->create_instance(v[1], 0); get = a->get_param; run = a->render_block; } }
    else if (dlsym(d, MIDI_FX_INIT_SYMBOL)) { midi_fx_api_v1_t *a = ((midi_fx_init_fn)dlsym(d, MIDI_FX_INIT_SYMBOL))((const struct host_api_v1 *)&H); if (a) { i = a->create_instance(v[1], 0); get = a->get_param; } }
    else { fprintf(stderr, "no v2 entry point\n"); return 3; }
    if (!i) { fprintf(stderr, "create_instance failed\n"); return 4; }
    static int16_t au[256]; const char *w = getenv("PROBE_WAIT"); /* ms: let background loading finish */
    for (int t = w ? atoi(w) / 3 : 0; t > 0; t--) { memset(au, 0, sizeof au); if (run) run(i, au, 128); usleep(3000); }
    for (int k = 3; k < c; k++) { memset(b, 0, sizeof b); int n = get ? get(i, v[k], b, sizeof b - 1) : -1;
        printf("@@%s\t%s\n", v[k], n >= 0 ? b : ""); }
    fflush(stdout); _Exit(0); }
