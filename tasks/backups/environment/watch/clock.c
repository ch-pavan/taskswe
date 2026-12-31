/* Loaded into every program while the grading plays several nights. Each line of /run/clock.txt says
   "from this real moment on, the clock is ahead by this many seconds". File dates are shifted in the same way. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

static long from[64], ahead[64];
static int n = -1;

static void load(void) {
    char buf[4096], *p = buf;
    int fd = syscall(SYS_openat, AT_FDCWD, "/run/clock.txt", O_RDONLY | O_CLOEXEC), k = 0;
    long len = fd < 0 ? 0 : syscall(SYS_read, fd, buf, sizeof buf - 1);
    if (fd >= 0) syscall(SYS_close, fd);
    buf[len > 0 ? len : 0] = 0;
    while (k < 64 && *p) {
        char *e;
        from[k] = strtol(p, &e, 10);
        if (e == p) break;
        ahead[k++] = strtol(e, &p, 10);
    }
    n = k;
}
static long now(void) { struct timespec t; syscall(SYS_clock_gettime, CLOCK_REALTIME, &t); return t.tv_sec; }
static long shift(long t, long today) {
    if (n < 0) load();
    if (t > today) return 0; /* a date somebody set by hand */
    for (int i = n - 1; i >= 0; i--) if (t >= from[i]) return ahead[i];
    return 0;
}
int clock_gettime(clockid_t c, struct timespec *t) {
    int r = syscall(SYS_clock_gettime, c, t);
    if (!r && (c == CLOCK_REALTIME || c == CLOCK_REALTIME_COARSE)) t->tv_sec += shift(t->tv_sec, t->tv_sec);
    return r;
}
int gettimeofday(struct timeval *restrict t, void *restrict z) {
    struct timespec s;
    (void)z;
    clock_gettime(CLOCK_REALTIME, &s);
    if (t) { t->tv_sec = s.tv_sec; t->tv_usec = s.tv_nsec / 1000; }
    return 0;
}
time_t time(time_t *t) { struct timespec s; clock_gettime(CLOCK_REALTIME, &s); if (t) *t = s.tv_sec; return s.tv_sec; }
int timespec_get(struct timespec *t, int base) { clock_gettime(CLOCK_REALTIME, t); return base; }

static int fix(int r, struct stat *s) {
    if (!r) {
        long d = now();
        s->st_mtim.tv_sec += shift(s->st_mtim.tv_sec, d);
        s->st_ctim.tv_sec += shift(s->st_ctim.tv_sec, d);
        s->st_atim.tv_sec += shift(s->st_atim.tv_sec, d);
    }
    return r;
}
int fstatat(int d, const char *restrict p, struct stat *restrict s, int f) { return fix(syscall(SYS_newfstatat, d, p, s, f), s); }
int stat(const char *restrict p, struct stat *restrict s) { return fstatat(AT_FDCWD, p, s, 0); }
int lstat(const char *restrict p, struct stat *restrict s) { return fstatat(AT_FDCWD, p, s, AT_SYMLINK_NOFOLLOW); }
int fstat(int d, struct stat *s) { return fix(syscall(SYS_fstat, d, s), s); }
int fstatat64(int d, const char *restrict p, struct stat64 *restrict s, int f) { return fstatat(d, p, (struct stat *)s, f); }
int stat64(const char *restrict p, struct stat64 *restrict s) { return stat(p, (struct stat *)s); }
int lstat64(const char *restrict p, struct stat64 *restrict s) { return lstat(p, (struct stat *)s); }
int fstat64(int d, struct stat64 *s) { return fstat(d, (struct stat *)s); }
int statx(int d, const char *restrict p, int f, unsigned m, struct statx *restrict s) {
    int r = syscall(SYS_statx, d, p, f, m, s);
    if (!r) {
        long t = now();
        s->stx_mtime.tv_sec += shift(s->stx_mtime.tv_sec, t);
        s->stx_ctime.tv_sec += shift(s->stx_ctime.tv_sec, t);
        s->stx_atime.tv_sec += shift(s->stx_atime.tv_sec, t);
        s->stx_btime.tv_sec += shift(s->stx_btime.tv_sec, t);
    }
    return r;
}
