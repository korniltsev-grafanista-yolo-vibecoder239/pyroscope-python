/* Minimal SIGPROF control: counting handler, ITIMER_PROF at the given rate; counts deliveries per thread kind. */
#include <signal.h>
#include <sys/time.h>
#include <pthread.h>
static volatile long total;
static void h(int s, siginfo_t *i, void *c) { (void)s; (void)i; (void)c; total++; }
int start(int rate) {
    struct sigaction sa = {0}; sa.sa_sigaction = h; sa.sa_flags = SA_SIGINFO | SA_RESTART; sigemptyset(&sa.sa_mask);
    if (sigaction(SIGPROF, &sa, 0)) return -1;
    struct itimerval it = {{0, 1000000 / rate}, {0, 1000000 / rate}}; return setitimer(ITIMER_PROF, &it, 0);
}
long stop(void) { struct itimerval it = {{0, 0}, {0, 0}}; setitimer(ITIMER_PROF, &it, 0); signal(SIGPROF, SIG_IGN); return total; }
