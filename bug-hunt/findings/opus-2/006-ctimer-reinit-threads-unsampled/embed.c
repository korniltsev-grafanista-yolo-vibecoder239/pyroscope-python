#include <Python.h>
#include <stdio.h>
#include <stdlib.h>
int main(int argc, char **argv) {
    int rounds = argc > 2 ? atoi(argv[2]) : 2;
    for (int r = 0; r < rounds; r++) {
        Py_Initialize();
        char buf[1024];
        snprintf(buf, sizeof buf,
          "import os, runpy\nos.environ['RUN_ID'] = os.environ.get('RUN_PREFIX', 'embed') + '-r%d'\n"
          "os.environ['OUT_JSON'] = os.environ['RES_DIR'] + '/' + os.environ['RUN_ID'] + '.json'\n"
          "runpy.run_path('%s', run_name='__main__')\n", r, argv[1]);
        int rc = PyRun_SimpleString(buf);
        printf("round %d rc=%d\n", r, rc); fflush(stdout);
        if (Py_FinalizeEx() < 0) printf("finalize failed\n");
    }
    return 0;
}
