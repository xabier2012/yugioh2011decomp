// Only a single OBJ can defer drawing until its queued load finishes.
#pragma thumb on

#include "script_sprite.h"

BOOL ScriptSprite_Draw(ScriptSprite *obj)
{
    if (obj->active && obj->visible) {
        if (obj->singleObj) {
            if (!obj->waitForLoad || !obj->loading) {
                ScriptSprite_DrawObj(obj);
            }
        } else {
            ScriptSprite_DrawCells(obj);
        }
        if (obj->pulsing && obj->palette != NULL) {
            ScriptSprite_UpdatePalette(obj);
        }
    }
    return TRUE;
}
