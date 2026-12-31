/* Lets a program believe that it is another time: CLOCK_SHIFT seconds later, or earlier. */
#define _GNU_SOURCE
#include <pthread.h>
#include <stdlib.h>
#include <sys/syscall.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

static long shift;

__attribute__((constructor)) static void begin(void) {
    const char *a = getenv("CLOCK_SHIFT");
    shift = a ? atol(a) : 0;
}

int clock_gettime(clockid_t which, struct timespec *t) {
    int r = syscall(SYS_clock_gettime, which, t);
    if (!r && (which == CLOCK_REALTIME || which == CLOCK_REALTIME_COARSE)) t->tv_sec += shift;
    return r;
}
time_t time(time_t *out) {
    struct timespec t;
    clock_gettime(CLOCK_REALTIME, &t);
    if (out) *out = t.tv_sec;
    return t.tv_sec;
}
int gettimeofday(struct timeval *restrict v, void *restrict zone) {
    struct timespec t;
    clock_gettime(CLOCK_REALTIME, &t);
    v->tv_sec = t.tv_sec;
    v->tv_usec = t.tv_nsec / 1000;
    return 0;
}
/* "Wait until": a program works out the end from the moved time, but the system counts in the real one. Without this, every wait of
   MariaDB would be over at once, and when the disk needs a moment, it takes that for a wait of ten minutes and gives up.
   A small number is the time since the computer started, and that isn't moved. */
int pthread_cond_timedwait(pthread_cond_t *restrict c, pthread_mutex_t *restrict m, const struct timespec *restrict end) {
    struct timespec t = *end;
    if (t.tv_sec < 1000000000) return pthread_cond_clockwait(c, m, CLOCK_MONOTONIC, &t);
    t.tv_sec -= shift;
    return pthread_cond_clockwait(c, m, CLOCK_REALTIME, &t);
}
