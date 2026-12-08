/* Native launcher. Keep the executable next to room_editor.py and the project. */
#include <Python.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv) {
    char script[PATH_MAX];
    ssize_t n = readlink("/proc/self/exe", script, sizeof(script)-1);
    if (n < 0 || n >= (ssize_t)sizeof(script)-1) return 1;
    script[n] = '\0';
    char *slash = strrchr(script, '/');
    if (!slash || (size_t)(slash-script)+sizeof("/room_editor.py") > sizeof(script)) return 1;
    strcpy(slash+1, "room_editor.py");
    char **args = calloc((size_t)argc+2, sizeof(*args));
    if (!args) return 1;
    args[0] = "python3";
    args[1] = script;
    for (int i=1; i<argc; ++i) args[i+1] = argv[i];
    int result = Py_BytesMain(argc+1, args);
    free(args);
    return result;
}
