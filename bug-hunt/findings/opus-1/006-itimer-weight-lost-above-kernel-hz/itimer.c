#define _GNU_SOURCE
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <pthread.h>
#include <sys/time.h>
#include <unistd.h>
#include <sys/syscall.h>
static volatile long hits, overruns;
static void h(int s, siginfo_t *si, void *u) { __sync_fetch_and_add(&hits, 1); if (si->si_code == SI_TIMER) __sync_fetch_and_add(&overruns, si->si_overrun); }
static double dur;
static double cpu(clockid_t c){struct timespec t; clock_gettime(c,&t); return t.tv_sec+t.tv_nsec/1e9;}
static int mode; static long rate;
static void arm_ctimer(void){
  struct sigevent sev; memset(&sev,0,sizeof sev); sev.sigev_notify=SIGEV_THREAD_ID; sev.sigev_signo=SIGPROF; sev._sigev_un._tid=syscall(SYS_gettid);
  timer_t id; clockid_t c; pthread_getcpuclockid(pthread_self(), &c);
  if (timer_create(c,&sev,&id)) { perror("tc"); exit(1);} 
  struct itimerspec sp; sp.it_interval.tv_sec=0; sp.it_interval.tv_nsec=1000000000L/rate; sp.it_value=sp.it_interval; timer_settime(id,0,&sp,0);
}
static void *burn(void*a){ if(mode==1) arm_ctimer(); double t0=cpu(CLOCK_THREAD_CPUTIME_ID); volatile unsigned long x=0; while(cpu(CLOCK_THREAD_CPUTIME_ID)-t0<dur) x++; return 0;}
int main(int argc,char**argv){
  mode=atoi(argv[1]); rate=atol(argv[2]); int n=atoi(argv[3]); dur=atof(argv[4]);
  struct sigaction sa; memset(&sa,0,sizeof sa); sa.sa_sigaction=h; sa.sa_flags=SA_SIGINFO|SA_RESTART; sigaction(SIGPROF,&sa,0);
  if(mode==0){ struct itimerval v; v.it_interval.tv_sec=0; v.it_interval.tv_usec=1000000/rate; v.it_value=v.it_interval; setitimer(ITIMER_PROF,&v,0);} 
  double p0=cpu(CLOCK_PROCESS_CPUTIME_ID);
  pthread_t t[64]; for(int i=0;i<n;i++) pthread_create(&t[i],0,burn,0); for(int i=0;i<n;i++) pthread_join(t[i],0);
  double p=cpu(CLOCK_PROCESS_CPUTIME_ID)-p0;
  printf("mode=%s rate=%ld threads=%d cpu=%.3fs signals=%ld overruns=%ld weight=%.3fs ratio=%.3f\n", mode?"ctimer":"itimer", rate,n,p,hits,overruns,(hits+overruns)/(double)rate,(hits+overruns)/(double)rate/p);
}
