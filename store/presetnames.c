/* Asks a module for the names of its presets, by going through them once.
   presetnames <module dir> <so> <key> <count key> <name key> [...]   prints key, number, name */
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "plugin_api_v1.h"
#include "audio_fx_api_v2.h"
#include "midi_fx_api_v1.h"
#define MOST 1024
static uint8_t mem[8192];
static void lg(const char *m) { (void)m; }
static int md(const uint8_t *m, int n) { (void)m; (void)n; return 0; }
static int ck(void) { return 1; }
static float bp(void) { return 120; }
static host_api_v1_t H = { 1, 44100, 128, mem, 256, 2304, lg, md, md, ck, 0, 0, 0, bp, md, 0, 0, {0} };
static void *inst; static int16_t au[256];
static void (*run)(void *, int16_t *, int); static int (*get)(void *, const char *, char *, int); static void (*set)(void *, const char *, const char *);
static void wait_ms(int ms) { for (int t = ms / 3; t >= 0; t--) { memset(au, 0, sizeof au); if (run) run(inst, au, 128); if (ms > 0) usleep(3000); } }
static int ask(const char *k, char *b, int n) { memset(b, 0, n); int r = get(inst, k, b, n - 1); if (r < 0) return 0; for (char *c = b; *c; c++) if ((unsigned char)*c < 32) *c = ' '; return b[0] != 0; }
int main(int c, char **v) {
    char p[1024]; if (c < 6) return 2; snprintf(p, sizeof p, "%s/%s", v[1], v[2]);
    void *d = dlopen(p, RTLD_NOW); if (!d) { fprintf(stderr, "%s\n", dlerror()); return 1; }
    audio_fx_init_v2_fn f = (audio_fx_init_v2_fn)dlsym(d, AUDIO_FX_INIT_V2_SYMBOL); move_plugin_init_v2_fn g = (move_plugin_init_v2_fn)dlsym(d, MOVE_PLUGIN_INIT_V2_SYMBOL);
    if (f) { audio_fx_api_v2_t *a = f(&H); if (a) { inst = a->create_instance(v[1], 0); get = a->get_param; set = a->set_param; run = a->process_block; } }
    else if (g) { plugin_api_v2_t *a = g(&H); if (a) { inst = a->create_instance(v[1], 0); get = a->get_param; set = a->set_param; run = a->render_block; } }
    else if (dlsym(d, MIDI_FX_INIT_SYMBOL)) { midi_fx_api_v1_t *a = ((midi_fx_init_fn)dlsym(d, MIDI_FX_INIT_SYMBOL))((const struct host_api_v1 *)&H); if (a) { inst = a->create_instance(v[1], 0); get = a->get_param; set = a->set_param; } }
    if (!inst || !get || !set) return 4;
    wait_ms(1500);
    for (int k = 3; k + 2 < c; k += 3) {
        static char b[4096], last[4096], first[4096]; char no[16];
        int n = ask(v[k + 1], b, sizeof b) ? atoi(b) : 0; if (n > MOST) n = MOST;
        last[0] = first[0] = 0;
        for (int i = 0; i < n; i++) {
            snprintf(no, sizeof no, "%d", i); set(inst, v[k], no); wait_ms(0);
            /* some load in the background: a name that did not change gets a moment */
            int ok = ask(v[k + 2], b, sizeof b); if (i < 3 && ok && !strcmp(b, last)) { wait_ms(60); ok = ask(v[k + 2], b, sizeof b); }
            printf("%s\t%d\t%.80s\n", v[k], i, ok ? b : ""); if (ok) snprintf(last, sizeof last, "%s", b); if (!i) snprintf(first, sizeof first, "%s", last);
        }
        fflush(stdout);
    }
    fflush(stdout); _Exit(0); }
