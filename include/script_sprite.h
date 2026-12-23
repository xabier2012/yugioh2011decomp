#ifndef SCRIPT_SPRITE_H
#define SCRIPT_SPRITE_H

#include "display_cell.h"
#include "heap.h"
#include "script.h"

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
    /* 0x14 */ u8 unk_14[0x60];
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
    /* 0x12E */ s16 unk_12E[4];
    /* 0x136 */ u16 active : 1;
    /* 0x136 */ u16 visible : 1;
    /* 0x136 */ u16 singleObj : 1;
    /* 0x136 */ u16 translucent : 1;
    /* 0x136 */ u16 pulsing : 1;
    /* 0x136 */ u16 waitForLoad : 1;
    /* 0x136 */ u16 loading : 1;
} ScriptSprite; // size 0x138

BOOL ScriptSprite_InitPool(s32 count);
BOOL ScriptSprite_FreePool(void);
BOOL ScriptSprite_Flush(void);
ScriptSprite *ScriptSprite_Create(u32 arg);
BOOL ScriptSprite_Delete(ScriptSprite *obj);
BOOL ScriptSprite_Run(ScriptSprite *obj);
BOOL ScriptSprite_Draw(ScriptSprite *obj);
BOOL ScriptSprite_ConfigureObj(ScriptSprite *obj, const ScriptSpriteDesc *desc);
BOOL ScriptSprite_ReleaseObj(ScriptSprite *obj);
BOOL ScriptSprite_DrawObj(ScriptSprite *obj);
BOOL ScriptSprite_QueueLoad(ScriptSprite *obj);
void ScriptSprite_FinishLoad(void *arg);
BOOL ScriptSprite_ReleaseCells(ScriptSprite *obj);
BOOL ScriptSprite_DrawCells(ScriptSprite *obj);
BOOL ScriptSprite_UpdatePalette(ScriptSprite *obj);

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
