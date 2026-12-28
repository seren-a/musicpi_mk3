/* How late does a real-time thread wake up? One thread per core sleeps for a
   millisecond again and again and notes by how much it was late. That is the time
   by which the sound can be delayed through no fault of its own.
   rtprobe SECONDS PRIORITY  prints one line of JSON. */
#define _GNU_SOURCE
#include <errno.h>
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

#define BINS 100000                      /* one per microsecond */
typedef struct { pthread_t t; int cpu, prio, rt; long seconds, max, n; double sum; unsigned *bins; } Job;

static long long now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000000000LL + t.tv_nsec; }

static void *run(void *v)
{
    Job *j = v; cpu_set_t set; struct sched_param p = { .sched_priority = j->prio };
    CPU_ZERO(&set); CPU_SET(j->cpu, &set); pthread_setaffinity_np(pthread_self(), sizeof set, &set);
    j->rt = pthread_setschedparam(pthread_self(), SCHED_FIFO, &p) == 0;
    long long next = now() + 1000000, end = next + j->seconds * 1000000000LL;
    while (next < end)
    {
        struct timespec t = { next / 1000000000LL, next % 1000000000LL };
        while (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &t, NULL) == EINTR) { }
        long late = (long) ((now() - next) / 1000); if (late < 0) late = 0;
        if (late > j->max) j->max = late;
        j->bins[late < BINS ? late : BINS - 1]++; j->n++; j->sum += late;
        next += 1000000;
        long long n = now(); if (n > next) next += ((n - next) / 1000000 + 1) * 1000000;   /* those that were slept through count once */
    }
    return NULL;
}

/* atol of a new glibc would ask for just that new glibc */
static long number(const char *s) { long n = 0; while (*s >= '0' && *s <= '9' && n < 1000000) n = n * 10 + *s++ - '0'; return *s ? -1 : n; }

int main(int c, char **v)
{
    long seconds = c > 1 ? number(v[1]) : 10; int prio = c > 2 ? (int) number(v[2]) : 80, cpus = (int) sysconf(_SC_NPROCESSORS_ONLN);
    if (seconds < 1 || seconds > 86400 || prio < 1 || prio > 95 || cpus < 1) { fprintf(stderr, "rtprobe SECONDS PRIORITY\n"); return 2; }
    Job *j = calloc((size_t) cpus, sizeof *j); unsigned *all = calloc(BINS, sizeof *all);
    for (int i = 0; i < cpus; ++i) { j[i].cpu = i; j[i].prio = prio; j[i].seconds = seconds; j[i].bins = calloc(BINS, sizeof(unsigned)); }
    int locked = mlockall(MCL_CURRENT) == 0;
    for (int i = 0; i < cpus; ++i) if (pthread_create(&j[i].t, NULL, run, &j[i])) return 1;
    long max = 0, n = 0, seen = 0, p = 0; double sum = 0; int rt = 1;
    for (int i = 0; i < cpus; ++i)
    {
        pthread_join(j[i].t, NULL); if (j[i].max > max) max = j[i].max;
        n += j[i].n; sum += j[i].sum; rt &= j[i].rt; for (int b = 0; b < BINS; ++b) all[b] += j[i].bins[b];
    }
    for (; p < BINS - 1; ++p) { seen += all[p]; if (seen >= n - n / 10000) break; }
    printf("{\"realtime\": %s, \"locked\": %s, \"samples\": %ld, \"average\": %.1f, \"p9999\": %ld, \"max\": %ld, \"cores\": [", rt ? "true" : "false", locked ? "true" : "false", n, n ? sum / n : 0, p, max);
    for (int i = 0; i < cpus; ++i) printf("%s%ld", i ? ", " : "", j[i].max);
    puts("]}");
    return 0;
}
