// App-side SIGSEGV recovery handler, installed before pyroscope.configure().
// Pattern: SA_NODEFER handler that recovers a probing read with setjmp/longjmp (glibc setjmp does not save the signal mask).
#include <setjmp.h>
#include <signal.h>
#include <stdlib.h>
#include <string.h>
static __thread jmp_buf jb;
static __thread sigjmp_buf sjb;
static __thread int armed;   // 1 = longjmp, 2 = siglongjmp
static long recovered;
static void handler(int sig, siginfo_t *si, void *uc) {
    (void)si; (void)uc;
    int a = armed;
    if (a) { armed = 0; recovered++; if (a == 1) longjmp(jb, 1); siglongjmp(sjb, 1); }
    signal(sig, SIG_DFL);  // not ours: default action on return
}
int install(int flags_extra, long altstack) {
    if (altstack > 0) { stack_t ss; ss.ss_sp = malloc(altstack); ss.ss_size = altstack; ss.ss_flags = 0; if (sigaltstack(&ss, 0)) return -1; }
    struct sigaction sa; memset(&sa, 0, sizeof sa);
    sa.sa_sigaction = handler; sa.sa_flags = SA_SIGINFO | SA_NODEFER | flags_extra; sigemptyset(&sa.sa_mask);
    return sigaction(SIGSEGV, &sa, 0);
}
// Returns 1 if reading *p faulted and was recovered.
int probe(volatile long *p, int use_siglongjmp) {
    if (use_siglongjmp) { if (sigsetjmp(sjb, 1)) return 1; armed = 2; }
    else { if (setjmp(jb)) return 1; armed = 1; }
    long v = *p; (void)v; armed = 0; return 0;
}
int sigprof_blocked(void) { sigset_t s; pthread_sigmask(SIG_BLOCK, 0, &s); return sigismember(&s, SIGPROF); }
long recovered_count(void) { return recovered; }
