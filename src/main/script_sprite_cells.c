// Cell banks may be shared. Only the loading sprite owns the backing files.
#pragma thumb on

#include "file.h"
#include "script_sprite.h"

BOOL ScriptSprite_ReleaseCells(ScriptSprite *obj)
{
    ScriptSpriteCells *cells = &obj->data.cells;
    s32 i;

    Heap_Free(cells->players);
    for (i = 0; i < DISPLAY_CELL_FILE_COUNT; i++) {
        if (cells->files[i] != NULL) {
            File_Free(cells->files[i]);
            cells->files[i] = NULL;
        }
    }
    return ScriptSprite_ReleaseShared(obj);
}
