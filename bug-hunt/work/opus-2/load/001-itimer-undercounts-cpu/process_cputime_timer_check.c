#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <pthread.h>
#include <time.h>
#include <unistd.h>
#include <stdatomic.h>
static atomic_long cnt, ov;
static volatile int stop;
static timer_t tid;
static void h(int s, siginfo_t *si, void *u){ atomic_fetch_add(&cnt,1); atomic_fetch_add(&ov, si->si_overrun); }
static void *burn(void *a){ struct timespec t0,t1; clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t0); volatile unsigned long x=0; while(!stop) x++; clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t1); double *d=a; *d=(t1.tv_sec-t0.tv_sec)+(t1.tv_nsec-t0.tv_nsec)/1e9; return 0;}
int main(int argc,char**argv){ int rate=atoi(argv[1]);
 struct sigaction sa={0}; sa.sa_sigaction=h; sa.sa_flags=SA_RESTART|SA_SIGINFO; sigaction(SIGPROF,&sa,0);
 struct sigevent sev={0}; sev.sigev_notify=SIGEV_SIGNAL; sev.sigev_signo=SIGPROF; timer_create(CLOCK_PROCESS_CPUTIME_ID,&sev,&tid);
 long ns=1000000000L/rate; struct itimerspec its={{ns/1000000000,ns%1000000000},{ns/1000000000,ns%1000000000}}; timer_settime(tid,0,&its,0);
 pthread_t t; double cpu; pthread_create(&t,0,burn,&cpu); sleep(5); stop=1; pthread_join(t,0);
 printf("timer_create(CLOCK_PROCESS_CPUTIME_ID) rate=%d cpu=%.3f signals=%ld +overruns=%ld ratio=%.3f\n",rate,cpu,cnt,cnt+ov,(cnt+ov)/(cpu*rate)); }
