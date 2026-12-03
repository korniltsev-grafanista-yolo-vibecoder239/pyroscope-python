// Two threads ping-pong (mutex+condvar); each burns BURST us of CPU per turn. Per-thread CPU timer (SIGEV_THREAD_ID) at RATE Hz.
// The handler records whether the interrupted thread was inside its burst (thread-local flag), weighting by 1+si_overrun.
#define _GNU_SOURCE
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/syscall.h>
static __thread volatile int in_burst; static volatile long hit_burst[2], hit_other[2]; static __thread int me;
static int yieldmode; static long rate; static double burst_us[2]; static double dur;
static void h(int s, siginfo_t *si, void *u){ long w = 1 + (si->si_code == SI_TIMER ? si->si_overrun : 0); if (in_burst) __sync_fetch_and_add(&hit_burst[me], w); else __sync_fetch_and_add(&hit_other[me], w);}
static double tcpu(void){struct timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t); return t.tv_sec+t.tv_nsec/1e9;}
static double mono(void){struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t); return t.tv_sec+t.tv_nsec/1e9;}
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t c = PTHREAD_COND_INITIALIZER; static int turn; static double stop;
static double cpu_total[2], cpu_burst[2];
static void *run(void *a){ me = (int)(long)a;
  struct sigevent sev; memset(&sev,0,sizeof sev); sev.sigev_notify=SIGEV_THREAD_ID; sev.sigev_signo=SIGPROF; sev._sigev_un._tid=syscall(SYS_gettid);
  timer_t id; clockid_t ck; pthread_getcpuclockid(pthread_self(),&ck); timer_create(ck,&sev,&id);
  struct itimerspec sp; sp.it_interval.tv_sec=0; sp.it_interval.tv_nsec=1000000000L/rate; sp.it_value=sp.it_interval; timer_settime(id,0,&sp,0);
  double t0 = tcpu();
  while (mono() < stop) {
    if (!yieldmode) { pthread_mutex_lock(&m); while (turn != me && mono() < stop) { struct timespec ts; clock_gettime(CLOCK_REALTIME,&ts); ts.tv_nsec += 50000000; if (ts.tv_nsec >= 1000000000) { ts.tv_sec++; ts.tv_nsec -= 1000000000; } pthread_cond_timedwait(&c,&m,&ts);} pthread_mutex_unlock(&m); }
    double b0 = tcpu(); in_burst = 1; volatile unsigned long x = 0; while (tcpu() - b0 < burst_us[me] / 1e6) for (int i=0;i<50;i++) x+=i; in_burst = 0; cpu_burst[me] += tcpu() - b0;
    if (!yieldmode) { pthread_mutex_lock(&m); turn = 1 - me; pthread_cond_broadcast(&c); pthread_mutex_unlock(&m); } else sched_yield();
  }
  cpu_total[me] = tcpu() - t0; pthread_mutex_lock(&m); turn = 1 - me; pthread_cond_broadcast(&c); pthread_mutex_unlock(&m); timer_delete(id); return 0; }
int main(int argc, char **argv){ yieldmode = atoi(argv[1]); rate = atol(argv[2]); burst_us[0] = atof(argv[3]); burst_us[1] = atof(argv[4]); dur = atof(argv[5]);
  struct sigaction sa; memset(&sa,0,sizeof sa); sa.sa_sigaction=h; sa.sa_flags=SA_SIGINFO|SA_RESTART; sigaction(SIGPROF,&sa,0);
  stop = mono() + dur; pthread_t t[2]; for (long i=0;i<2;i++) pthread_create(&t[i],0,run,(void*)i); for (int i=0;i<2;i++) pthread_join(t[i],0);
  for (int i=0;i<2;i++) printf("%s thread%d: cpu=%.3f burst_cpu=%.3f (%.0f%%) | samples weight burst=%.3f other=%.3f (%.0f%% in burst)\n", yieldmode?"yield":"condvar", i, cpu_total[i], cpu_burst[i], 100*cpu_burst[i]/cpu_total[i], hit_burst[i]/(double)rate, hit_other[i]/(double)rate, 100.0*hit_burst[i]/(hit_burst[i]+hit_other[i]+1e-9)); }
