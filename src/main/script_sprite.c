// Type 5 script sprites. The interpreter and lower-level renderers still use the original
// object. The matching pieces share script_sprite.h until the gaps can be joined.
#pragma thumb on

#include "script_sprite.h"

#include "mi.h"
#include "registers.h"

#define OBJ_MAPPING_MASK    0x00300010
#define OBJ_MAPPING_1D_128K 0x00200010
#define OBJ_BOUNDARY_128K   2

typedef struct {
    /* 0x0 */ ScriptSprite *objs;
    /* 0x4 */ s32 count;
} ScriptSpritePool;

static inline ScriptSpritePool *GetSpritePool(void)
{
    static ScriptSpritePool pool;

    return &pool;
}

BOOL ScriptSprite_InitPool(s32 count)
{
    ScriptSpritePool *pool = GetSpritePool();

    MIi_CpuClear32(0, pool, sizeof(ScriptSpritePool));
    GetSpritePool()->count = count;
    if (GetSpritePool()->objs == NULL) {
        u32 size = count * sizeof(ScriptSprite);

        pool->objs = Heap_Alloc(size, 4, 0);
        MIi_CpuClear32(0, pool->objs, size);
    }
    if (Script_GetOption(SCRIPT_OPTION_MANAGE_SPRITES) != NULL) {
        REG_DISPCNT = (REG_DISPCNT & ~OBJ_MAPPING_MASK) | OBJ_MAPPING_1D_128K;
        REG_DB_DISPCNT = (REG_DB_DISPCNT & ~OBJ_MAPPING_MASK) | OBJ_MAPPING_1D_128K;
        Display_SetTargetValue(DISPLAY_MAIN_OBJ, OBJ_BOUNDARY_128K);
        Display_SetTargetValue(DISPLAY_SUB_OBJ, OBJ_BOUNDARY_128K);
        func_0201d094();
        Display_AllocBuffers(DISPLAY_MAIN);
        Display_AllocBuffers(DISPLAY_SUB);
    }
    return TRUE;
}

BOOL ScriptSprite_FreePool(void)
{
    ScriptSpritePool *pool = GetSpritePool();
    s32 i;

    for (i = 0; i < pool->count; i++) {
        if (pool->objs[i].base.pc != NULL) {
            ScriptSprite_Delete(&pool->objs[i]);
        }
    }
    if (pool->objs != NULL) {
        Heap_Free(pool->objs);
        pool->objs = NULL;
    }
    if (Script_GetOption(SCRIPT_OPTION_MANAGE_SPRITES) != NULL) {
        Display_ClearSprites(DISPLAY_MAIN);
        Display_ClearSprites(DISPLAY_SUB);
        Display_FlushSprites(DISPLAY_MAIN);
        Display_FlushSprites(DISPLAY_SUB);
        Display_FreeBuffer(DISPLAY_MAIN);
        Display_FreeBuffer(DISPLAY_SUB);
    }
    return TRUE;
}

BOOL ScriptSprite_Flush(void)
{
    if (Script_GetOption(SCRIPT_OPTION_MANAGE_SPRITES) != NULL) {
        Display_FlushSprites(DISPLAY_MAIN);
        Display_FlushSprites(DISPLAY_SUB);
        Display_ClearSprites(DISPLAY_MAIN);
        Display_ClearSprites(DISPLAY_SUB);
    }
    return TRUE;
}

// A slot is free as soon as its command pointer is cleared.
ScriptSprite *ScriptSprite_Create(u32 arg)
{
    ScriptSpritePool *pool = GetSpritePool();
    ScriptSprite *obj;
    s32 i;

    for (i = 0; i < GetSpritePool()->count; i++) {
        if (pool->objs[i].base.pc == NULL) {
            break;
        }
    }
    if (i >= GetSpritePool()->count) {
        return NULL;
    }
    obj = &pool->objs[i];
    MIi_CpuClear32(0, obj, sizeof(ScriptSprite));
    obj->base.pc = (u32 *)arg;
    return obj;
}

BOOL ScriptSprite_Delete(ScriptSprite *obj)
{
    if (obj->base.pc == NULL) {
        return FALSE;
    }
    if (obj->singleObj) {
        ScriptSprite_ReleaseObj(obj);
    } else {
        ScriptSprite_ReleaseCells(obj);
    }
    obj->base.pc = NULL;
    return TRUE;
}
