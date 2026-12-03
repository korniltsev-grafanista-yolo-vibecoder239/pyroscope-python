#include <errno.h>
#include <unistd.h>
/* Fails close(-1) (errno=EBADF), spins, then checks errno; also checks errno=0 survives the spin. */
long errno_probe(long iters, long spin, long *zero_bad) {
    long bad = 0, zb = 0;
    for (long i = 0; i < iters; i++) {
        errno = 0;
        close(-1);
        for (volatile long k = 0; k < spin; k++) {}
        if (errno != EBADF) bad++;
        errno = 0;
        for (volatile long k = 0; k < spin; k++) {}
        if (errno != 0) zb++;
    }
    *zero_bad = zb;
    return bad;
}
