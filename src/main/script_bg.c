// Script backgrounds on both 2D engines. Configuration and brightness still
// come from the original object. See script_bg_load.c for the load callback.
#pragma thumb on

#include "heap.h"
#include "mi.h"
#include "registers.h"
#include "script.h"

typedef struct {
    /* 0x0 */ ScriptBg *objs;
    /* 0x4 */ s32 count;
} ScriptBgPool;

static inline ScriptBgPool *GetBgPool(void)
{
    static ScriptBgPool pool;

    return &pool;
}

BOOL ScriptBg_InitPool(s32 count)
{
    ScriptBgPool *pool = GetBgPool();

    MIi_CpuClear32(0, pool, sizeof(ScriptBgPool));
    GetBgPool()->count = count;
    if (GetBgPool()->objs == NULL) {
        u32 size = count * sizeof(ScriptBg);

        pool->objs = Heap_Alloc(size, 4, 0);
        MIi_CpuClear32(0, pool->objs, size);
    }
    return TRUE;
}

BOOL ScriptBg_FreePool(void)
{
    ScriptBgPool *pool = GetBgPool();
    s32 i;

    for (i = 0; i < pool->count; i++) {
        if (pool->objs[i].base.pc != NULL) {
            ScriptBg_Delete(&pool->objs[i]);
        }
    }
    if (pool->objs != NULL) {
        Heap_Free(pool->objs);
        pool->objs = NULL;
    }
    *(u16 *)MAIN_PALETTE = 0;
    *(u16 *)SUB_PALETTE = 0;
    return TRUE;
}

// A slot is free as soon as its command pointer is cleared.
ScriptBg *ScriptBg_Create(u32 arg)
{
    ScriptBgPool *pool = GetBgPool();
    ScriptBg *obj;
    s32 i;

    for (i = 0; i < GetBgPool()->count; i++) {
        if (pool->objs[i].base.pc == NULL) {
            break;
        }
    }
    if (i >= GetBgPool()->count) {
        return NULL;
    }
    obj = &pool->objs[i];
    MIi_CpuClear32(0, obj, sizeof(ScriptBg));
    obj->base.pc = (u32 *)arg;
    return obj;
}

BOOL ScriptBg_Delete(ScriptBg *obj)
{
    if (obj->base.pc == NULL) {
        return FALSE;
    }
    if (obj->configured) {
        ScriptBg_Release(obj);
    }
    obj->base.pc = NULL;
    return TRUE;
}

// The operand kind is either one byte or two independent nibbles.
#define ARG(obj, value)    ScriptObject_GetOperand(&(obj)->base, ((obj)->base.pc[0] >> 16) & 0xFF, (value))
#define ARG_HI(obj, value) ScriptObject_GetOperand(&(obj)->base, ((obj)->base.pc[0] >> 20) & 0xF, (value))
#define ARG_LO(obj, value) ScriptObject_GetOperand(&(obj)->base, ((obj)->base.pc[0] >> 16) & 0xF, (value))

#define KEEP_OFFSET 0x80000000

BOOL ScriptBg_Run(ScriptBg *obj)
{
    BOOL yield = FALSE;
    u32 *start = obj->base.pc;

    while (!yield && !ScriptObject_Run(&obj->base)) {
        switch (SCRIPT_OPCODE(obj->base.pc[0])) {
        case SCRIPT_BG_CMD_CONFIGURE: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);
            const ScriptBgDesc *desc = &((const ScriptBgDesc *)obj->base.pc[1])[index];

            ScriptBg_Configure(obj, desc);
            obj->source = desc;
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_BG_CMD_CONFIGURE_AT: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);
            s32 chars = obj->base.pc[2];
            s32 palette = obj->base.pc[3];
            const ScriptBgDesc *desc = &((const ScriptBgDesc *)obj->base.pc[1])[index];
            ScriptBgDesc copy = *desc;

            if (chars != KEEP_OFFSET) {
                copy.charOffset += chars;
            }
            if (palette != KEEP_OFFSET) {
                copy.paletteOffset += palette;
            }
            ScriptBg_Configure(obj, &copy);
            obj->source = desc;
            obj->base.pc += 4;
            break;
        }
        // Offsets are relative to the original descriptor, even after CONFIGURE_AT.
        case SCRIPT_BG_CMD_SET_OFFSETS: {
            s32 chars = obj->base.pc[1];
            s32 palette = obj->base.pc[2];

            if (chars != KEEP_OFFSET) {
                obj->desc.charOffset = obj->source->charOffset + chars;
            }
            if (palette != KEEP_OFFSET) {
                obj->desc.paletteOffset = obj->source->paletteOffset + palette;
            }
            obj->base.pc += 3;
            break;
        }
        case SCRIPT_BG_CMD_RELEASE:
            if (obj->loading) {
                ScriptLoadCancel cancel;

                cancel.by = 0;
                cancel.key = obj;
                cancel.what = 0;
                ScriptLoad_Cancel(&cancel);
            }
            ScriptBg_Release(obj);
            obj->base.pc++;
            break;
        case SCRIPT_BG_CMD_SET_LAYER:
            obj->layer = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case SCRIPT_BG_CMD_SET_VISIBLE:
            obj->visible = ARG(obj, obj->base.pc[0] & 0xFFFF);
            ScriptBg_ApplyVisibility(obj);
            obj->base.pc++;
            break;
        case SCRIPT_BG_CMD_SET_POS: {
            VecFx32 *pos = &obj->pos;

            pos->x = (s16)ARG(obj, obj->base.pc[1] & 0xFFFF) << 4;
            pos->y = (s16)ARG(obj, (obj->base.pc[1] >> 16) & 0xFFFF) << 4;
            obj->track.value = *pos;
            obj->base.pc += 3;
            break;
        }
        case SCRIPT_BG_CMD_MOVE_POS:
            if (ScriptTrack_RunCommand(&obj->base, &obj->track, &obj->pos)) {
                yield = TRUE;
            }
            break;
        case SCRIPT_BG_CMD_SET_PRIORITY:
            obj->priority = ARG(obj, obj->base.pc[0] & 0xFFFF);
            ScriptBg_ApplyPriority(obj);
            obj->base.pc++;
            break;
        case SCRIPT_BG_CMD_SET_IMAGE:
            switch ((obj->base.pc[0] >> 16) & 0xF) {
            case 0:
                obj->desc.name = (const char *)obj->base.pc[1];
                obj->base.pc += 2;
                break;
            case 1: {
                s32 index = ARG_HI(obj, obj->base.pc[0] & 0xFFFF);

                obj->desc.name = ((const char **)obj->base.pc[1])[index];
                obj->base.pc += 2;
                break;
            }
            case 2: {
                s32 index = ARG_HI(obj, obj->base.pc[0] & 0xFFFF);

                obj->desc.name = (const char *)ScriptState_GetWord(index);
                obj->base.pc++;
                break;
            }
            }
            obj->desc.prefix = NULL;
            ScriptBg_QueueLoad(obj);
            break;
        case SCRIPT_BG_CMD_SKIP:
            obj->base.pc += 4;
            break;
        case SCRIPT_BG_CMD_FILL_PALETTE:
            if (obj->loading) {
                yield = TRUE;
            } else {
                s32 offset = obj->desc.paletteOffset + obj->base.pc[1];
                u32 size = obj->base.pc[2];
                s32 r = ARG(obj, obj->base.pc[3] & 0xFFFF);
                s32 g = ARG(obj, (obj->base.pc[3] >> 16) & 0xFFFF);
                s32 b = ARG(obj, obj->base.pc[4] & 0xFFFF);
                u16 *colors = Heap_Alloc(size, 4, 0);

                MIi_CpuClear16(r | (g << 5) | (b << 10), colors, size);
                ScriptBg_LoadPalette(obj, colors, offset, size);
                Heap_Free(colors);
                obj->base.pc += 5;
            }
            break;
        case SCRIPT_BG_CMD_BRIGHTNESS: {
            s32 brightness = ARG_HI(obj, obj->base.pc[1] & 0xFFFF);
            s16 duration = ARG_LO(obj, (obj->base.pc[1] >> 16) & 0xFFFF);

            ScriptBg_SetBrightness(obj, brightness, duration);
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_BG_CMD_WAIT_LOADED:
            if (obj->loading) {
                yield = TRUE;
            } else {
                obj->base.pc++;
            }
            break;
        }
        if (obj->base.pc != start) {
            obj->base.idleFrames = 0;
        }
    }
    if (obj->active && obj->track.active) {
        ScriptTrack_Update(&obj->base, &obj->track, &obj->pos);
    }
    obj->base.idleFrames++;
    return TRUE;
}

// The two nine-bit scroll fields wrap independently, including negative positions.
BOOL ScriptBg_Draw(ScriptBg *obj)
{
    s32 x, y;

    if (!obj->active) {
        return TRUE;
    }
    x = -(obj->pos.x >> 4);
    y = -(obj->pos.y >> 4);
    switch (obj->layer) {
    case SCRIPT_BG_MAIN_0:
        REG_BG_SCROLL[0] = (x & 0x1FF) | (((u32)y << 16) & 0x1FF0000);
        break;
    case SCRIPT_BG_MAIN_1:
        REG_BG_SCROLL[1] = (x & 0x1FF) | (((u32)y << 16) & 0x1FF0000);
        break;
    case SCRIPT_BG_MAIN_2:
        REG_BG_SCROLL[2] = (x & 0x1FF) | (((u32)y << 16) & 0x1FF0000);
        break;
    case SCRIPT_BG_MAIN_3:
        REG_BG_SCROLL[3] = (x & 0x1FF) | (((u32)y << 16) & 0x1FF0000);
        break;
    case SCRIPT_BG_SUB_0:
        REG_DB_BG_SCROLL[0] = (x & 0x1FF) | (((u32)y << 16) & 0x1FF0000);
        break;
    case SCRIPT_BG_SUB_1:
        REG_DB_BG_SCROLL[1] = (x & 0x1FF) | (((u32)y << 16) & 0x1FF0000);
        break;
    case SCRIPT_BG_SUB_2:
        REG_DB_BG_SCROLL[2] = (x & 0x1FF) | (((u32)y << 16) & 0x1FF0000);
        break;
    case SCRIPT_BG_SUB_3:
        REG_DB_BG_SCROLL[3] = (x & 0x1FF) | (((u32)y << 16) & 0x1FF0000);
        break;
    }
    if (obj->pulsing && obj->palette != NULL) {
        ScriptBg_UpdatePalette(obj);
    }
    return TRUE;
}
