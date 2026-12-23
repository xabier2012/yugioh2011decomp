// Type 5 script sprites. The single OBJ renderer still separates this unit
// from the load queue and cell animations in script_sprite_load.c.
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

// The operand kind is either one byte or two independent nibbles.
#define ARG(obj, value)    ScriptObject_GetOperand(&(obj)->base, ((obj)->base.pc[0] >> 16) & 0xFF, (value))
#define ARG_HI(obj, value) ScriptObject_GetOperand(&(obj)->base, ((obj)->base.pc[0] >> 20) & 0xF, (value))
#define ARG_LO(obj, value) ScriptObject_GetOperand(&(obj)->base, ((obj)->base.pc[0] >> 16) & 0xF, (value))

#define KEEP_OFFSET 0x80000000

BOOL ScriptSprite_Run(ScriptSprite *obj)
{
    // Keeping the palette offset here preserves the interpreter's stack layout.
    s32 offset;
    BOOL yield = FALSE;
    u32 *start = obj->base.pc;

    while (!yield && !ScriptObject_Run(&obj->base)) {
        switch (SCRIPT_OPCODE(obj->base.pc[0])) {
        case SCRIPT_SPRITE_CMD_CONFIGURE_OBJ: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);
            ScriptSpriteDesc *desc = &((ScriptSpriteDesc *)obj->base.pc[1])[index];

            ScriptSprite_ConfigureObj(obj, desc);
            obj->source = desc;
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_SPRITE_CMD_CONFIGURE_OBJ_AT: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);
            s32 chars = obj->base.pc[2];
            s32 palette = obj->base.pc[3];
            ScriptSpriteDesc *desc = &((ScriptSpriteDesc *)obj->base.pc[1])[index];
            ScriptSpriteDesc copy = *desc;

            if (chars != KEEP_OFFSET) {
                copy.charOffset += chars;
            }
            if (palette != KEEP_OFFSET) {
                copy.paletteOffset += palette;
            }
            ScriptSprite_ConfigureObj(obj, &copy);
            obj->source = desc;
            obj->base.pc += 4;
            break;
        }
        case SCRIPT_SPRITE_CMD_CONFIGURE_CELLS: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);
            ScriptSpriteDesc *desc = &((ScriptSpriteDesc *)obj->base.pc[1])[index];

            ScriptSprite_ConfigureCells(obj, desc, -1);
            obj->source = desc;
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_SPRITE_CMD_CONFIGURE_CELLS_AT: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);
            s32 chars = obj->base.pc[2];
            s32 palette = obj->base.pc[3];
            ScriptSpriteDesc *desc = &((ScriptSpriteDesc *)obj->base.pc[1])[index];
            ScriptSpriteDesc copy = *desc;

            if (chars != KEEP_OFFSET) {
                copy.charOffset += chars;
            }
            if (palette != KEEP_OFFSET) {
                copy.paletteOffset += palette;
            }
            ScriptSprite_ConfigureCells(obj, &copy, -1);
            obj->source = desc;
            obj->base.pc += 4;
            break;
        }
        case SCRIPT_SPRITE_CMD_SHARE_CELLS: {
            s32 index = ARG(obj, obj->base.pc[0] & 0xFFFF);
            ScriptSpriteDesc *desc = &((ScriptSpriteDesc *)obj->base.pc[1])[index];

            ScriptSprite_ConfigureCells(obj, desc, (s16)obj->base.pc[2]);
            obj->source = desc;
            obj->base.pc += 3;
            break;
        }
        // Offsets are relative to the original descriptor, even after CONFIGURE_AT.
        case SCRIPT_SPRITE_CMD_SET_OFFSETS: {
            s32 chars = obj->base.pc[1];
            s32 palette = obj->base.pc[2];

            // The original keeps separate branches even though both layouts agree.
            if (obj->singleObj) {
                if (chars != KEEP_OFFSET) {
                    obj->desc.charOffset = obj->source->charOffset + chars;
                }
                if (palette != KEEP_OFFSET) {
                    obj->desc.paletteOffset = obj->source->paletteOffset + palette;
                }
            } else {
                if (chars != KEEP_OFFSET) {
                    obj->desc.charOffset = obj->source->charOffset + chars;
                }
                if (palette != KEEP_OFFSET) {
                    obj->desc.paletteOffset = obj->source->paletteOffset + palette;
                }
            }
            obj->base.pc += 3;
            break;
        }
        case SCRIPT_SPRITE_CMD_RELEASE:
            if (obj->loading) {
                ScriptLoadCancel cancel;

                cancel.by = 0;
                cancel.key = obj;
                cancel.what = 0;
                ScriptLoad_Cancel(&cancel);
            }
            if (obj->singleObj) {
                ScriptSprite_ReleaseObj(obj);
            } else {
                ScriptSprite_ReleaseCells(obj);
            }
            obj->base.pc++;
            break;
        case SCRIPT_SPRITE_CMD_SET_SCREEN:
            obj->screen = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case SCRIPT_SPRITE_CMD_SET_VISIBLE:
            obj->visible = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case SCRIPT_SPRITE_CMD_SET_POS: {
            VecFx32 *pos = &obj->pos;

            pos->x = (s16)ARG(obj, obj->base.pc[1] & 0xFFFF) << 4;
            pos->y = (s16)ARG(obj, (obj->base.pc[1] >> 16) & 0xFFFF) << 4;
            obj->track.value = *pos;
            obj->base.pc += 3;
            break;
        }
        case SCRIPT_SPRITE_CMD_MOVE_POS:
            if (ScriptTrack_RunCommand(&obj->base, &obj->track, &obj->pos)) {
                yield = TRUE;
            }
            break;
        case SCRIPT_SPRITE_CMD_SET_PRIORITY: {
            s32 priority = ARG(obj, obj->base.pc[1] & 0xFFFF);
            s32 bucket = ARG(obj, (obj->base.pc[1] >> 16) & 0xFFFF);

            obj->priority = priority;
            obj->bucket = bucket;
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_SPRITE_CMD_SET_TRANSLUCENT:
            obj->translucent = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case SCRIPT_SPRITE_CMD_DEFER_DRAW:
            obj->waitForLoad = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case SCRIPT_SPRITE_CMD_SET_CELL_PLAYBACK: {
            s16 index = ARG_HI(obj, obj->base.pc[2] & 0xFFFF);
            s32 frame = ARG_LO(obj, (obj->base.pc[2] >> 16) & 0xFFFF);

            ScriptSprite_SetCellPlayback(obj, obj->base.pc[1] & 0xFFFF,
                                         (obj->base.pc[1] >> 16) & 0xFFFF, index, frame);
            obj->base.pc += 3;
            break;
        }
        case SCRIPT_SPRITE_CMD_SET_CELL_MASK: {
            s16 index = ARG_HI(obj, obj->base.pc[0] & 0xFFFF);
            BOOL enabled = ARG_LO(obj, obj->base.pc[1] & 0xFFFF);

            ScriptSprite_SetCellMask(obj, index, enabled);
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_SPRITE_CMD_SET_FRAME:
            obj->data.obj.frame = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        case SCRIPT_SPRITE_CMD_SET_IMAGE:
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
            ScriptSprite_QueueLoad(obj);
            break;
        case SCRIPT_SPRITE_CMD_SKIP:
            obj->base.pc += 4;
            break;
        case SCRIPT_SPRITE_CMD_FILL_PALETTE:
            if (obj->loading) {
                yield = TRUE;
            } else {
                // The offset is in bytes, the count is in colors.
                offset = obj->base.pc[1];
                u32 size = obj->base.pc[2] * sizeof(u16);
                s32 base = obj->desc.paletteOffset;
                s32 r = ARG(obj, obj->base.pc[3] & 0xFFFF);
                s32 g = ARG(obj, (obj->base.pc[3] >> 16) & 0xFFFF);
                s32 b = ARG(obj, obj->base.pc[4] & 0xFFFF);
                u16 *colors = Heap_Alloc(size, 4, 0);

                MIi_CpuClear16(r | (g << 5) | (b << 10), colors, size);
                ScriptSprite_LoadPalette(obj, colors, base + offset, size);
                Heap_Free(colors);
                obj->base.pc += 5;
            }
            break;
        case SCRIPT_SPRITE_CMD_BRIGHTNESS: {
            s32 brightness = ARG_HI(obj, obj->base.pc[1] & 0xFFFF);
            s16 duration = ARG_LO(obj, (obj->base.pc[1] >> 16) & 0xFFFF);

            ScriptSprite_SetBrightness(obj, brightness, duration);
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_SPRITE_CMD_WAIT_LOADED:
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
    if (obj->active && !obj->singleObj) {
        ScriptSprite_TickCells(obj);
    }
    if (obj->active && obj->track.active) {
        ScriptTrack_Update(&obj->base, &obj->track, &obj->pos);
    }
    obj->base.idleFrames++;
    return TRUE;
}

// Only a single OBJ can defer drawing until its queued load finishes.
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

#define SPRITE_SKIP_TILES 4
#define SPRITE_SKIP_PALETTE 8

BOOL ScriptSprite_ConfigureObj(ScriptSprite *obj, ScriptSpriteDesc *desc)
{
    ScriptLoadTarget *target;

    ScriptSprite_InitDisplay(obj, desc, TRUE);
    target = &obj->data.obj.target;
    Display_InitLoadTarget(target);
    target->layer = obj->screen == 0 ? DISPLAY_MAIN_OBJ : DISPLAY_SUB_OBJ;
    target->charOffset = desc->flags & SPRITE_SKIP_TILES ? -1 : desc->charOffset;
    target->paletteOffset = desc->flags & SPRITE_SKIP_PALETTE ? -1 : (s16)desc->paletteOffset;
    target->extendedPalette = desc->color256 == 1;
    ScriptSprite_QueueLoad(obj);
    return TRUE;
}

// A single OBJ owns neither animation players nor cell files.
BOOL ScriptSprite_ReleaseObj(ScriptSprite *obj)
{
    return ScriptSprite_ReleaseShared(obj);
}
