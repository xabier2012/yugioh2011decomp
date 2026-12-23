// A single OBJ owns neither animation players nor cell files.
#pragma thumb on

#include "script_sprite.h"

BOOL ScriptSprite_ReleaseObj(ScriptSprite *obj)
{
    return ScriptSprite_ReleaseShared(obj);
}
