// File callbacks for the Flash player in overlay 0.
#include "ov000/flash_file.h"

#include <string.h>

#include "functions.h"
#include "rom_file.h"

void Flash_FreeFile(void *data) {
    Heap_Free(data);
}

// The player supplies short paths with an extension. Try the given name first,
// then insert LZ after the first dot, as in .ntf -> .LZntf.
#pragma optimize_for_size off
void *Flash_LoadFile(const char *path) {
    char buffer[64];
    u32 dot;

    if (RomFile_Exists(path)) {
        return File_Load(path, -4, 0);
    }

    strcpy(buffer, path);
    dot = strcspn(buffer, ".");
    if (dot != 0) {
        strncpy(buffer, path, dot);
        buffer[dot] = '\0';
        strcat(buffer, ".LZ");
        strcat(buffer, path + dot + 1);
    }
    return File_Load(buffer, -4, 0);
}
#pragma optimize_for_size reset
