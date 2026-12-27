/* "Sidechain Send": passes audio through and feeds the shared sidechain bus. */
#define _GNU_SOURCE
#include <stdlib.h>
#include <string.h>
#include <lv2/core/lv2.h>
#include "sidechain.h"
typedef struct { const float *in[2], *mute; float *out[2]; Sidechain *b; } S;
static LV2_Handle inst(const LV2_Descriptor *d, double r, const char *p, const LV2_Feature *const *f) { (void)d; (void)r; (void)p; (void)f; S *s = calloc(1, sizeof *s); if (s) s->b = sc_open(); return s; }
static void con(LV2_Handle h, uint32_t p, void *d) { S *s = h; if (p < 2) s->in[p] = d; else if (p < 4) s->out[p - 2] = d; else if (p == 4) s->mute = d; }
static void run(LV2_Handle h, uint32_t n) { S *s = h; if (s->b) sc_write(s->b, s->in[0], s->in[1], n);
    for (int c = 0; c < 2; c++) { if (s->mute && *s->mute > .5f) memset(s->out[c], 0, n * sizeof(float)); else if (s->out[c] != s->in[c]) memmove(s->out[c], s->in[c], n * sizeof(float)); } }
static void clean(LV2_Handle h) { S *s = h; if (s->b) munmap(s->b, sizeof *s->b); free(s); }
static const LV2_Descriptor D = { "urn:schwung-lv2:sidechain-send", inst, con, NULL, run, NULL, clean, NULL };
LV2_SYMBOL_EXPORT const LV2_Descriptor *lv2_descriptor(uint32_t i) { return i ? NULL : &D; }
