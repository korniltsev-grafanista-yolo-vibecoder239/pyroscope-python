# NOT an SDK finding: CPU-timer signals land on the wake/block call site when CPU bursts are shorter than the tick

Coordinator angle (3): threads switching between CPU-hungry and idle phases very fast. Result: per-thread total weight is
correct, but within a thread almost all weight lands on the wake/yield call site, not on the burst code. A plain C
program with per-thread CPU timers shows the same bias, so the kernel delivers the signals there (tick/nohz behaviour on
this host, kernel 7.0 VMware guest, HZ=1000). It is not caused by the SDK. PySpy (wall-clock GIL sampling) is not affected.

Python (pingpong.py, MODE=event: two threads ping-pong with threading.Event and burn BURST_A/BURST_B us per turn;
3.12, CTimer, 100 Hz; per-thread and in-burst CPU measured with time.thread_time()):

    bursts (A/B)       CPU in bursts   Signal CTimer weight on burst stacks   rest on ...;loop;Event.set;Condition.notify_all;Condition.notify
    100/300 us         86%             6%   (ITimer 4%, PySpy 86%)            3.69 of 3.91 s
    1000/3000 us       97%             69%                                    1.16 s
    5000/15000 us      99%             90%                                    0.41 s
    MODE=yield (time.sleep(0) between 100/300 us bursts): 90% of CPU in bursts, CTimer 5% (stack ends at loop, the sleep
    call site), PySpy 100%.
Totals stay right: CTimer profile total 3.910 s for 3.924 s of thread CPU.

C baseline (pp.c: pthread mutex/condvar ping-pong, timer_create on each thread's CPU clock, SIGEV_THREAD_ID, handler
counts 1+si_overrun into "in burst" or "other" using a thread-local flag):

    bursts 100/300 us:     thread0 84% of CPU in burst -> 4% of signal weight in burst; thread1 93% -> 8%
    bursts 1000/3000 us:   97% -> 13%;  99% -> 65%
    bursts 5000/15000 us:  99% -> 70%;  100% -> 96%
    sched_yield mode (threads overlap, no blocking): 99-100% -> 98%
    per-thread weight totals correct (thread0 1.05 s for 1.059 s CPU, thread1 2.82 s for 2.829 s)

Commands: gcc -O1 -o pp pp.c -lpthread -lrt && ./pp 0 100 100 300 4 ; SCRIPT=pingpong.py ./run.sh 3.12 OUT MODE=event TIMER=CTimer
(analyze with analyze_pp.py OUT). Possibly worth a README caveat for the Signal profiler: with short CPU bursts and
frequent blocking, CPU is attributed to the blocking/wake call site.
