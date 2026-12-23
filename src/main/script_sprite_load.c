// Queue graphics for a single OBJ. The callback clears the loading flag.
#pragma thumb on

#include "mi.h"
#include "os.h"
#include "script_sprite.h"

#define SPRITE_LOAD_TYPE 2

extern const char data_020aafb0[]; // "%s%s"
extern const char data_020aafb8[]; // "%s"

BOOL ScriptSprite_QueueLoad(ScriptSprite *obj)
{
    ScriptLoadRequest request;
    ScriptSpriteDesc *desc = &obj->desc;
    ScriptLoadTarget *target = &obj->data.obj.target;

    if (desc->name != NULL) {
        MIi_CpuClear32(0, &request, sizeof(ScriptLoadRequest));
        request.type = SPRITE_LOAD_TYPE;
        if (desc->prefix != NULL) {
            OS_SPrintf(request.path, data_020aafb0, desc->prefix, desc->name);
        } else {
            OS_SPrintf(request.path, data_020aafb8, desc->name);
        }
        request.target = target;
        request.textureOffset = target->charOffset;
        request.paletteOffset = target->paletteOffset;
        request.callback = ScriptSprite_FinishLoad;
        request.callbackArg = obj;
        if (request.textureOffset >= 0 || request.paletteOffset >= 0) {
            // A rejected request still sets the loading flag.
            ScriptLoad_Queue(&request);
            obj->loading = TRUE;
        }
    }
    return TRUE;
}

void ScriptSprite_FinishLoad(void *arg)
{
    ScriptSprite *obj = arg;

    obj->loading = FALSE;
}
