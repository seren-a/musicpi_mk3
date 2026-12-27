/* One stereo audio bus shared by all plugins of the same user: the "Sidechain Send" plugin
 * writes, modules that read a line/mic input (vocoder modulator, Belt In ...) read. */
#ifndef SIDECHAIN_H
#define SIDECHAIN_H
#include <fcntl.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#define SC_LEN 32768u          /* power of two */
typedef struct { _Atomic uint32_t w; float s[SC_LEN][2]; } Sidechain;
static inline Sidechain *sc_open(void) {
    char n[64]; snprintf(n, sizeof n, "/schwung-sidechain-%u", (unsigned)getuid());
    int fd = shm_open(n, O_RDWR | O_CREAT | O_CLOEXEC, 0600); if (fd < 0) return NULL;
    struct stat st; if (fstat(fd, &st) || st.st_uid != getuid() || (st.st_size < (off_t)sizeof(Sidechain) && ftruncate(fd, sizeof(Sidechain)))) { close(fd); return NULL; }
    void *p = mmap(NULL, sizeof(Sidechain), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0); close(fd); return p == MAP_FAILED ? NULL : p;
}
static inline void sc_write(Sidechain *b, const float *l, const float *r, uint32_t n) {
    uint32_t w = atomic_load_explicit(&b->w, memory_order_relaxed);
    for (uint32_t i = 0; i < n; i++) { float *f = b->s[(w + i) & (SC_LEN - 1)]; f[0] = l[i]; f[1] = r[i]; }
    atomic_store_explicit(&b->w, w + n, memory_order_release);
}
/* Follow the writer: at most three blocks behind, never ahead. */
static inline void sc_sync(Sidechain *b, uint32_t *pos, uint32_t n) {
    uint32_t w = atomic_load_explicit(&b->w, memory_order_acquire); if (w - *pos > 3 * n) *pos = w - n; }
static inline void sc_read(Sidechain *b, uint32_t *pos, float (*o)[2], uint32_t n) {
    if (atomic_load_explicit(&b->w, memory_order_acquire) - *pos < n) { memset(o, 0, n * sizeof *o); return; }
    for (uint32_t i = 0; i < n; i++) { float *f = b->s[(*pos + i) & (SC_LEN - 1)]; o[i][0] = f[0]; o[i][1] = f[1]; }
    *pos += n;
}
#endif
