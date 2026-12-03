#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <pthread.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>
#include <stdatomic.h>
static atomic_long cnt;
static volatile int stop;
static void h(int s){ atomic_fetch_add(&cnt,1); }
static void *burn(void *a){ struct timespec t0,t1; clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t0); volatile unsigned long x=0; while(!stop) x++; clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t1); double *d=a; *d=(t1.tv_sec-t0.tv_sec)+(t1.tv_nsec-t0.tv_nsec)/1e9; return 0;}
int main(int argc,char**argv){ int rate=atoi(argv[1]); int nth=argc>2?atoi(argv[2]):1;
 struct sigaction sa={0}; sa.sa_handler=h; sa.sa_flags=SA_RESTART; sigaction(SIGPROF,&sa,0);
 long us=1000000/rate; struct itimerval v={{us/1000000,us%1000000},{us/1000000,us%1000000}}; setitimer(ITIMER_PROF,&v,0);
 pthread_t t[64]; double cpu[64]; for(int i=0;i<nth;i++) pthread_create(&t[i],0,burn,&cpu[i]);
 sleep(5); stop=1; double tot=0; for(int i=0;i<nth;i++){pthread_join(t[i],0); tot+=cpu[i];}
 printf("rate=%d threads=%d cpu=%.3f signals=%ld expected=%.0f ratio=%.3f\n",rate,nth,tot,cnt,tot*rate,cnt/(tot*rate)); }
