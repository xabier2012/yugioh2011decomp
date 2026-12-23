// Type 5 sprite resources, cell playback and palette transfers.
// ScriptSprite_DrawObj still separates these functions from script_sprite.c.
#pragma thumb on

#include "file.h"
#include "gx.h"
#include "mi.h"
#include "os.h"
#include "script_sprite.h"

#define SPRITE_LOAD_TYPE 2
#define SPRITE_BANKS_ONLY 2
#define SPRITE_PATH_SIZE 64
#define SPRITE_PALETTE_256_BYTES 512
#define SPRITE_PALETTE_16_BYTES 32

// The brightness commands also build OBJ and palette paths.
ScriptSpriteFormats gSpriteFormats = {
    "%s%s", "%s", "%s%s.LZncer", "%s%s.LZnanr", "%s%s.LZncgr", "%s%s.LZnclr",
};

// Queue graphics for a single OBJ. The callback clears the loading flag.
BOOL ScriptSprite_QueueLoad(ScriptSprite *obj)
{
    ScriptLoadRequest request;
    ScriptSpriteDesc *desc = &obj->desc;
    ScriptLoadTarget *target = &obj->data.obj.target;

    if (desc->name != NULL) {
        MIi_CpuClear32(0, &request, sizeof(ScriptLoadRequest));
        request.type = SPRITE_LOAD_TYPE;
        if (desc->prefix != NULL) {
            OS_SPrintf(request.path, gSpriteFormats.path, desc->prefix, desc->name);
        } else {
            OS_SPrintf(request.path, gSpriteFormats.name, desc->name);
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

// A nonnegative owner shares the two banks but each sprite runs its own players.
BOOL ScriptSprite_ConfigureCells(ScriptSprite *obj, ScriptSpriteDesc *desc, s32 owner)
{
    char palettePath[SPRITE_PATH_SIZE];
    char tilePath[SPRITE_PATH_SIZE];
    char animPath[SPRITE_PATH_SIZE];
    char cellPath[SPRITE_PATH_SIZE];
    DisplayCellPaths paths;
    ScriptSpriteCells *cells;

    ScriptSprite_InitDisplay(obj, desc, FALSE);
    OS_SPrintf(cellPath, gSpriteFormats.cell, desc->prefix, desc->name);
    OS_SPrintf(animPath, gSpriteFormats.anim, desc->prefix, desc->name);
    OS_SPrintf(tilePath, gSpriteFormats.tile, desc->prefix, desc->name);
    OS_SPrintf(palettePath, gSpriteFormats.palette, desc->prefix, desc->name);
    paths.cells = cellPath;
    paths.animations = animPath;
    if (desc->flags & SPRITE_BANKS_ONLY) {
        paths.tiles = NULL;
        paths.palette = NULL;
    } else {
        paths.tiles = tilePath;
        paths.palette = palettePath;
    }
    cells = &obj->data.cells;
    if (owner >= 0) {
        ScriptSprite *other = Script_GetObject(Script_GetCurrent(), SCRIPT_OBJECT_SPRITE, owner);

        cells->animations = other->data.cells.animations;
        cells->cells = other->data.cells.cells;
        Display_AllocCellAnimations(cells->animations, cells->cells, &cells->players);
    } else {
        s32 paletteSize = desc->color256 == 1 ? SPRITE_PALETTE_256_BYTES : SPRITE_PALETTE_16_BYTES;

        Display_LoadCellResources(&cells->animations, &cells->cells, &cells->players,
                                  desc->charOffset, desc->paletteOffset,
                                  obj->screen == 0 ? DISPLAY_MAIN : DISPLAY_SUB,
                                  &paths, desc->flags & SCRIPT_SPRITE_EXTENDED_PALETTE,
                                  paletteSize, cells->files);
    }
    obj->data.cells.mask = ~0u;
    return TRUE;
}

// Cell banks may be shared. Only the loading sprite owns the backing files.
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

#define CELL_FRAME_STEP 0x1000

// A masked cell neither draws nor advances. A paused cell can still draw.
BOOL ScriptSprite_TickCells(ScriptSprite *obj)
{
    ScriptSpriteDesc *desc = &obj->desc;
    ScriptSpriteCells *cells = &obj->data.cells;
    NNSG2dCellAnimation *player;
    s32 i;

    for (i = 0; i < SCRIPT_SPRITE_MAX_CELLS; i++) {
        if (i < desc->shapeOrCount && (cells->mask & (1u << i))) {
            u16 paused, flags;

            player = &cells->players[i];
            paused = cells->paused[i];
            flags = cells->flags[i];

            if (player != NULL && !paused) {
                NNS_G2dTickCellAnimation(player, CELL_FRAME_STEP);
                if (!Display_IsCellAnimationActive(player)) {
                    if (flags & SCRIPT_SPRITE_CELL_LOOP) {
                        Display_SetCellFrame(player, 0);
                        Display_SetCellAnimationActive(player, TRUE);
                    } else {
                        Display_SetCellFrame(player, Display_GetCellFrameCount(player) - 1);
                    }
                }
            }
        }
    }
    return TRUE;
}

BOOL ScriptSprite_DrawCells(ScriptSprite *obj)
{
    ScriptSpriteDesc *desc = &obj->desc;
    ScriptSpriteCells *cells = &obj->data.cells;
    fx32 pos[2];
    s32 i;

    pos[0] = (obj->pos.x >> 4) << 12;
    pos[1] = (obj->pos.y >> 4) << 12;
    for (i = 0; i < SCRIPT_SPRITE_MAX_CELLS; i++) {
        if (i < desc->shapeOrCount && (cells->mask & (1u << i))) {
            NNSG2dCellAnimation *player = &cells->players[i];

            if (player != NULL) {
                Display_DrawCellAnimation(obj->screen == 0 ? DISPLAY_MAIN : DISPLAY_SUB, player,
                                          pos, 0, FALSE, NULL, obj->bucket, obj->priority,
                                          desc->charOffset, desc->paletteOffset,
                                          obj->translucent ? 1 : 0, FALSE);
            }
        }
    }
    return TRUE;
}

// Negative indices address all players in the descriptor.
BOOL ScriptSprite_SetCellPlayback(ScriptSprite *obj, s32 paused, s32 flags, s32 index, s32 frame)
{
    ScriptSpriteDesc *desc = &obj->desc;
    ScriptSpriteCells *cells = &obj->data.cells;
    NNSG2dCellAnimation *players;
    s32 i;

    if (index < 0) {
        for (i = 0; i < desc->shapeOrCount; i++) {
            players = cells->players;
            Display_SetCellFrame(&players[i], frame);
            Display_SetCellAnimationActive(&players[i], TRUE);
            cells->paused[i] = paused;
            cells->flags[i] = flags;
        }
    } else {
        players = cells->players;
        Display_SetCellFrame(&players[index], frame);
        Display_SetCellAnimationActive(&players[index], TRUE);
        cells->paused[index] = paused;
        cells->flags[index] = flags;
    }
    return TRUE;
}

BOOL ScriptSprite_SetCellMask(ScriptSprite *obj, s32 index, BOOL enabled)
{
    ScriptSpriteCells *cells = &obj->data.cells;

    if (index < 0) {
        cells->mask = enabled ? ~0u : 0;
    } else if (enabled) {
        cells->mask |= 1u << index;
    } else {
        cells->mask &= ~(1u << index);
    }
    return TRUE;
}

BOOL ScriptSprite_LoadPalette(ScriptSprite *obj, const u16 *colors, s32 offset, u32 size)
{
    BOOL extended = obj->desc.flags & SCRIPT_SPRITE_EXTENDED_PALETTE;

    DC_FlushRange(colors, size);
    if (obj->screen == 0) {
        if (extended) {
            GX_BeginLoadOBJExtPltt();
            GX_LoadOBJExtPltt(colors, offset, size);
            GX_EndLoadOBJExtPltt();
        } else {
            GX_LoadOBJPltt(colors, offset, size);
        }
    } else {
        if (extended) {
            GXS_BeginLoadOBJExtPltt();
            GXS_LoadOBJExtPltt(colors, offset, size);
            GXS_EndLoadOBJExtPltt();
        } else {
            GXS_LoadOBJPltt(colors, offset, size);
        }
    }
    return TRUE;
}
