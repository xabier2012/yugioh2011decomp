// .pac index cache, part 2: path normalization and the directory hash (see pac_block.c).
#pragma thumb on

#include "pac.h"

extern const u8 data_020a243c[]; // MSL lower-case map, used for 0x00-0x7F
extern const char data_020ab35c[]; // "/"

s32 func_02094be4(const char *a, const char *b);

// Lower-case copy of path with '\\' turned into '/', without a leading or trailing '/'.
s32 Pac_NormalizePath(const char *path, char *dest) {
    s32 max = PAC_PATH_SIZE - 1;
    s32 i;
    s32 last;

    if (path[0] == '/' && path[1] != 0) {
        path++;
        max--;
    }
    for (i = 0; i < max; i++) {
        BOOL notAscii;
        s32 c = path[i];

        if (c == 0) {
            dest[i] = 0;
            break;
        }
        if (c == '\\') {
            c = '/';
        }
        notAscii = TRUE;
        if (c >= 0 && c < 0x80) {
            notAscii = FALSE;
        }
        if (!notAscii) {
            c = data_020a243c[c];
        }
        dest[i] = c;
    }
    last = i - 1;
    if (dest[last] == '/') {
        dest[last] = 0;
        i = last;
    }
    return i;
}

// Hash of a directory path; NULL and "/" hash to 0.
u32 Pac_HashDir(const char *dir) {
    u32 hash;
    s32 shift;
    s8 c;

    if (dir == NULL || func_02094be4(dir, data_020ab35c) == 0) {
        hash = 0;
    } else {
        shift = 0;
        hash = -1;
        while ((c = *dir) != 0) {
            hash ^= c << shift;
            dir++;
            shift = (shift + 7) % 24;
        }
    }
    return hash;
}
