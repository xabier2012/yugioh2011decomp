#ifndef SCRIPT_SPRITE_H
#define SCRIPT_SPRITE_H

#include "display_cell.h"
#include "heap.h"
#include "mi.h"
#include "registers.h"
#include "script.h"

#define SCRIPT_SPRITE_OBJ_PLANE 0x10
#define SCRIPT_SPRITE_MAX_CELLS 24
#define SCRIPT_SPRITE_CELL_LOOP 1
#define SCRIPT_SPRITE_EXTENDED_PALETTE 1

// Type 5 uses the same descriptor area for a single OBJ or a group of animated cells.
typedef struct {
    /* 0x00 */ const char *prefix;
    /* 0x04 */ const char *name;
    /* 0x08 */ u8 color256;
    /* 0x09 */ u8 shapeOrCount;
    /* 0x0A */ u8 unk_0A[2];
    /* 0x0C */ u32 charOffset;
    /* 0x10 */ u32 paletteOffset;
    /* 0x14 */ VecFx32 pos;
    /* 0x20 */ u32 flags;
} ScriptSpriteDesc; // size 0x24

typedef struct {
    /* 0x00 */ NNSG2dAnimBankData *animations;
    /* 0x04 */ NNSG2dCellDataBank *cells;
    /* 0x08 */ NNSG2dCellAnimation *players;
    /* 0x0C */ void *files[DISPLAY_CELL_FILE_COUNT];
    /* 0x14 */ u16 paused[SCRIPT_SPRITE_MAX_CELLS];
    /* 0x44 */ u16 flags[SCRIPT_SPRITE_MAX_CELLS];
    /* 0x74 */ u32 mask;
} ScriptSpriteCells;

typedef struct {
    /* 0x000 */ ScriptObject base;
    /* 0x068 */ ScriptSpriteDesc desc;
    /* 0x08C */ const ScriptSpriteDesc *source;
    /* 0x090 */ union {
        ScriptSpriteCells cells;
        struct {
            /* 0x00 */ s16 frame;
            /* 0x04 */ ScriptLoadTarget target;
        } obj;
    } data;
    /* 0x108 */ VecFx32 pos;
    /* 0x114 */ ScriptTrack track;
    /* 0x124 */ u16 *palette;
    /* 0x128 */ s16 screen;
    /* 0x12A */ s16 priority;
    /* 0x12C */ s16 bucket;
    /* 0x12E */ s16 brightness;
    /* 0x130 */ s16 duration;
    /* 0x132 */ s16 paletteFrame;
    /* 0x134 */ s16 unk_134;
    /* 0x136 */ u16 active : 1;
    /* 0x136 */ u16 visible : 1;
    /* 0x136 */ u16 singleObj : 1;
    /* 0x136 */ u16 translucent : 1;
    /* 0x136 */ u16 pulsing : 1;
    /* 0x136 */ u16 waitForLoad : 1;
    /* 0x136 */ u16 loading : 1;
} ScriptSprite; // size 0x138

// Each path format starts on a word boundary. The palette code also uses this table.
typedef struct {
    /* 0x00 */ char path[8];
    /* 0x08 */ char name[4];
    /* 0x0C */ char cell[12];
    /* 0x18 */ char anim[12];
    /* 0x24 */ char tile[12];
    /* 0x30 */ char palette[12];
} ScriptSpriteFormats;

extern ScriptSpriteFormats gSpriteFormats;

BOOL ScriptSprite_InitPool(s32 count);
BOOL ScriptSprite_FreePool(void);
BOOL ScriptSprite_Flush(void);
ScriptSprite *ScriptSprite_Create(u32 arg);
BOOL ScriptSprite_Delete(ScriptSprite *obj);
BOOL ScriptSprite_Run(ScriptSprite *obj);
BOOL ScriptSprite_Draw(ScriptSprite *obj);
BOOL ScriptSprite_ConfigureObj(ScriptSprite *obj, ScriptSpriteDesc *desc);
BOOL ScriptSprite_ReleaseObj(ScriptSprite *obj);
BOOL ScriptSprite_DrawObj(ScriptSprite *obj);
BOOL ScriptSprite_QueueLoad(ScriptSprite *obj);
void ScriptSprite_FinishLoad(void *arg);
BOOL ScriptSprite_ConfigureCells(ScriptSprite *obj, ScriptSpriteDesc *desc, s32 owner);
BOOL ScriptSprite_ReleaseCells(ScriptSprite *obj);
BOOL ScriptSprite_TickCells(ScriptSprite *obj);
BOOL ScriptSprite_DrawCells(ScriptSprite *obj);
BOOL ScriptSprite_SetCellPlayback(ScriptSprite *obj, s32 paused, s32 flags, s32 index, s32 frame);
BOOL ScriptSprite_SetCellMask(ScriptSprite *obj, s32 index, BOOL enabled);
BOOL ScriptSprite_LoadPalette(ScriptSprite *obj, const u16 *colors, s32 offset, u32 size);
BOOL ScriptSprite_SetBrightness(ScriptSprite *obj, s32 brightness, s32 duration);
BOOL ScriptSprite_UpdatePalette(ScriptSprite *obj);

// Both configuration commands preserve the interpreter and display selection.
// Keep the two register writes separate. mwcc merges their common tail after scheduling.
static inline void ScriptSprite_InitDisplay(ScriptSprite *obj, ScriptSpriteDesc *desc, BOOL singleObj)
{
    ScriptObject base = obj->base;
    s16 screen = obj->screen;
    u32 planes;

    MIi_CpuClear32(0, obj, sizeof(ScriptSprite));
    obj->base = base;
    obj->screen = screen;
    obj->desc = *desc;
    obj->pos = desc->pos;
    obj->singleObj = singleObj;
    obj->visible = TRUE;
    obj->active = TRUE;
    obj->track.slot = -1;
    obj->track.active = FALSE;

    if (obj->screen == 0) {
        planes = (REG_DISPCNT & 0x1F00) >> 8;
        REG_DISPCNT = (REG_DISPCNT & ~0x1F00) | ((planes | SCRIPT_SPRITE_OBJ_PLANE) << 8);
    } else {
        planes = (REG_DB_DISPCNT & 0x1F00) >> 8;
        REG_DB_DISPCNT = (REG_DB_DISPCNT & ~0x1F00) | ((planes | SCRIPT_SPRITE_OBJ_PLANE) << 8);
    }
}

// Releasing either kind leaves its script running. Delete clears the command pointer.
static inline BOOL ScriptSprite_ReleaseShared(ScriptSprite *obj)
{
    if (obj->track.slot >= 0) {
        ScriptSlot_Free(obj->track.slot);
        obj->track.slot = -1;
        obj->track.active = FALSE;
    }
    if (obj->palette != NULL) {
        Heap_Free(obj->palette);
        obj->palette = NULL;
    }
    obj->active = FALSE;
    return TRUE;
}

#endif // SCRIPT_SPRITE_H
