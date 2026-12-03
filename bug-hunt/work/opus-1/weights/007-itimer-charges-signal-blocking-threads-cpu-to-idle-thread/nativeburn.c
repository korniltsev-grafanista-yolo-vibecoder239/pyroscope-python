// Native worker thread that blocks all signals (like many C library thread pools) and burns CPU without Python.
#include <pthread.h>
#include <signal.h>
#include <time.h>
static double cpu_now(void){struct timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t); return t.tv_sec+t.tv_nsec/1e9;}
static volatile double burned; static volatile int done;
static void *run(void *arg){ double sec=*(double*)arg; double t0=cpu_now(); volatile unsigned long x=0;
  while(cpu_now()-t0<sec) for(int i=0;i<10000;i++) x+=i; burned=cpu_now()-t0; done=1; return 0;}
static double g_sec;
int start_burn(double sec, int block){ pthread_t t; sigset_t all, old; g_sec=sec; done=0;
  if(block){ sigfillset(&all); pthread_sigmask(SIG_BLOCK,&all,&old);}   // new thread inherits the mask
  int r=pthread_create(&t,0,run,&g_sec);
  if(block) pthread_sigmask(SIG_SETMASK,&old,0);
  pthread_detach(t); return r; }
int is_done(void){return done;}
double burned_sec(void){return burned;}
