// Type 5 script sprites, single OBJ frames, animated cells and palette effects.
#pragma thumb on

#include "script_sprite.h"

#include "card.h"
#include "file.h"
#include "gx.h"
#include "heap.h"
#include "mi.h"
#include "ntbg.h"
#include "os.h"
#include "registers.h"
#include "script_palette.h"

#define OBJ_MAPPING_MASK    0x00300010
#define OBJ_MAPPING_1D_128K 0x00200010
#define OBJ_BOUNDARY_128K   2

#define SPRITE_LOAD_TYPE         2
#define SPRITE_BANKS_ONLY        2
#define SPRITE_PATH_SIZE         64
#define SPRITE_PALETTE_256_BYTES 512
#define SPRITE_PALETTE_16_BYTES  32

#define OBJ_MODE_NORMAL      0
#define OBJ_MODE_TRANSLUCENT 1
#define OBJ_MODE_BITMAP      3

#define OBJ_DIMENSIONS(shape) ((((shape) & 12) << 12) | ((shape) << 30))

typedef struct {
    /* 0x0 */ ScriptSprite *objs;
    /* 0x4 */ s32 count;
} ScriptSpritePool;

// Each path format starts on a word boundary. The palette code also uses this table.
typedef struct {
    /* 0x00 */ char path[8];
    /* 0x08 */ char name[4];
    /* 0x0C */ char cell[12];
    /* 0x18 */ char anim[12];
    /* 0x24 */ char tile[12];
    /* 0x30 */ char palette[12];
    /* 0x3C */ char card24[12];
} ScriptSpriteFormats;

typedef struct {
    /* 0x0 */ s32 width;
    /* 0x4 */ s32 height;
} SpriteSize;

typedef struct {
    /* 0x00 */ SpriteSize sizes[12];
    /* 0x60 */ ScriptSpriteFormats formats;
} SpriteGraphics;

// Keep the dimensions and aligned path strings together in their original order.
static SpriteGraphics sSpriteGraphics = {
    {
        { 8, 8 },
        { 16, 16 },
        { 32, 32 },
        { 64, 64 },
        { 16, 8 },
        { 32, 8 },
        { 32, 16 },
        { 64, 32 },
        { 8, 16 },
        { 8, 32 },
        { 16, 32 },
        { 32, 64 },
    },
    {
        "%s%s",
        "%s",
        "%s%s.LZncer",
        "%s%s.LZnanr",
        "%s%s.LZncgr",
        "%s%s.LZnclr",
        "/card24/",
    },
};

// mwcc emits calls when a branching inline has two callers. Both setup paths in the ROM
// specialize the OBJ flag and keep the display register writes in the caller.
#define SCRIPT_SPRITE_INIT_DISPLAY(obj, descriptor, isObj)                                           \
    {                                                                                                \
        ScriptObject base = obj->base;                                                               \
        s16 screen = obj->screen;                                                                    \
        u32 planes;                                                                                  \
                                                                                                     \
        MIi_CpuClear32(0, obj, sizeof(ScriptSprite));                                                \
        obj->base = base;                                                                            \
        obj->screen = screen;                                                                        \
        obj->desc = *descriptor;                                                                     \
        obj->pos = descriptor->pos;                                                                  \
        obj->singleObj = isObj;                                                                      \
        obj->visible = TRUE;                                                                         \
        obj->active = TRUE;                                                                          \
        obj->track.slot = -1;                                                                        \
        obj->track.active = FALSE;                                                                   \
                                                                                                     \
        if (obj->screen == 0) {                                                                      \
            planes = (REG_DISPCNT & 0x1F00) >> 8;                                                    \
            REG_DISPCNT = (REG_DISPCNT & ~0x1F00) | ((planes | SCRIPT_SPRITE_OBJ_PLANE) << 8);       \
        } else {                                                                                     \
            planes = (REG_DB_DISPCNT & 0x1F00) >> 8;                                                 \
            REG_DB_DISPCNT = (REG_DB_DISPCNT & ~0x1F00) | ((planes | SCRIPT_SPRITE_OBJ_PLANE) << 8); \
        }                                                                                            \
    }

#define SCRIPT_SPRITE_RELEASE_RESOURCES(obj)  \
    {                                         \
        if (obj->track.slot >= 0) {           \
            ScriptSlot_Free(obj->track.slot); \
            obj->track.slot = -1;             \
            obj->track.active = FALSE;        \
        }                                     \
        if (obj->palette != NULL) {           \
            Heap_Free(obj->palette);          \
            obj->palette = NULL;              \
        }                                     \
        obj->active = FALSE;                  \
    }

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

            ScriptSprite_SetCellPlayback(obj, obj->base.pc[1] & 0xFFFF, (obj->base.pc[1] >> 16) & 0xFFFF, index, frame);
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

#define SPRITE_SKIP_TILES   4
#define SPRITE_SKIP_PALETTE 8

BOOL ScriptSprite_ConfigureObj(ScriptSprite *obj, ScriptSpriteDesc *desc)
{
    ScriptLoadTarget *target;

    SCRIPT_SPRITE_INIT_DISPLAY(obj, desc, TRUE);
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
    SCRIPT_SPRITE_RELEASE_RESOURCES(obj);
    return TRUE;
}

// Bitmap OBJ mode uses the palette field for alpha and omits the color depth bit.
static inline void SetSpriteAttrs(GXOamAttr *attr, s32 x, s32 y, s32 priority, u32 mode, u32 shape, u32 color256, u32 tile, u32 palette)
{
    if (mode == OBJ_MODE_BITMAP) {
        attr->attr01 = OBJ_DIMENSIONS(shape) | ((y & 255) | (mode << 10)) | ((x & 511) << 16);
    } else {
        attr->attr01 = OBJ_DIMENSIONS(shape) | ((color256 << 13) | (y & 255) | (mode << 10)) | ((x & 511) << 16);
    }
    attr->attr2 = (palette << 12) | (tile | (priority << 10));
}

// Center the selected frame at the script position. OBJ tile numbers use 128-byte units.
BOOL ScriptSprite_DrawObj(ScriptSprite *obj)
{
    ScriptSpriteDesc *desc = &obj->desc;
    u32 shape = desc->shapeOrCount;
    s32 frame = obj->data.obj.frame;
    s32 offset;
    GXOamAttr attr;
    DisplaySprite *sprite;

    if (frame != 0) {
        s32 shift = desc->color256 == 1 ? 1 : 2;

        offset = ((sSpriteGraphics.sizes[shape].width >> 3) * (sSpriteGraphics.sizes[shape].height >> 3) * frame) >> shift;
    } else {
        offset = 0;
    }
    SetSpriteAttrs(&attr, (obj->pos.x >> 4) - (sSpriteGraphics.sizes[shape].width >> 1), (obj->pos.y >> 4) - (sSpriteGraphics.sizes[shape].height >> 1), obj->priority, obj->translucent ? OBJ_MODE_TRANSLUCENT : OBJ_MODE_NORMAL, shape, desc->color256, (desc->charOffset >> 7) + offset, desc->color256 == 1 ? desc->paletteOffset >> 9 : desc->paletteOffset >> 5);
    if (obj->screen == 0) {
        sprite = Display_AllocSprite(DISPLAY_MAIN, obj->bucket);
    } else {
        sprite = Display_AllocSprite(DISPLAY_SUB, obj->bucket);
    }
    MIi_CpuCopy16(&attr, sprite, sizeof(attr.attributes));
    return TRUE;
}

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
            OS_SPrintf(request.path, sSpriteGraphics.formats.path, desc->prefix, desc->name);
        } else {
            OS_SPrintf(request.path, sSpriteGraphics.formats.name, desc->name);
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

    SCRIPT_SPRITE_INIT_DISPLAY(obj, desc, FALSE);
    OS_SPrintf(cellPath, sSpriteGraphics.formats.cell, desc->prefix, desc->name);
    OS_SPrintf(animPath, sSpriteGraphics.formats.anim, desc->prefix, desc->name);
    OS_SPrintf(tilePath, sSpriteGraphics.formats.tile, desc->prefix, desc->name);
    OS_SPrintf(palettePath, sSpriteGraphics.formats.palette, desc->prefix, desc->name);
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

        Display_LoadCellResources(&cells->animations, &cells->cells, &cells->players, desc->charOffset, desc->paletteOffset, obj->screen == 0 ? DISPLAY_MAIN : DISPLAY_SUB, &paths, desc->flags & SCRIPT_SPRITE_EXTENDED_PALETTE, paletteSize, cells->files);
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
    SCRIPT_SPRITE_RELEASE_RESOURCES(obj);
    return TRUE;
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
                Display_DrawCellAnimation(obj->screen == 0 ? DISPLAY_MAIN : DISPLAY_SUB, player, pos, 0, FALSE, NULL, obj->bucket, obj->priority, desc->charOffset, desc->paletteOffset, obj->translucent ? 1 : 0, FALSE);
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

// A negative duration frees the original palette. Zero applies the peak once.
BOOL ScriptSprite_SetBrightness(ScriptSprite *obj, s32 brightness, s32 duration)
{
    obj->pulsing = FALSE;
    if (duration < 0) {
        if (obj->palette != NULL) {
            Heap_Free(obj->palette);
            obj->palette = NULL;
        }
    } else {
        if (obj->palette == NULL) {
            if (obj->singleObj) {
                char path[SPRITE_PATH_SIZE];
                s32 size;
                NtbgHeader *file;
                u16 *dest;

                OS_SPrintf(path, sSpriteGraphics.formats.path, obj->desc.prefix, obj->desc.name);
                size = (obj->desc.color256 == 1 ? 256 : 16) * sizeof(u16);
                obj->palette = Heap_Alloc(size, 4, 0);
                MIi_CpuClear32(0, obj->palette, size);
                // The four digits follow the eight-byte /card24/ prefix.
                if (Str_Find(path, sSpriteGraphics.formats.card24) >= 0) {
                    file = Card_LoadPicture24((path[8] - '0') * 1000 + (path[9] - '0') * 100
                        + (path[10] - '0') * 10 + (path[11] - '0'));
                } else {
                    file = File_Load(path, 4, 0);
                }
                dest = obj->palette;
                u16 *colors = Ntbg_GetPalette(file);
                MIi_CpuCopy32(colors, dest, size);
                Heap_Free(file);
            } else {
                char path[SPRITE_PATH_SIZE];
                NNSG2dPaletteData *palette;
                s32 size = (obj->desc.color256 == 1 ? 256 : 16) * sizeof(u16);
                void *file;

                obj->palette = Heap_Alloc(size, 4, 0);
                MIi_CpuClear32(0, obj->palette, size);
                OS_SPrintf(path, sSpriteGraphics.formats.palette, obj->desc.prefix, obj->desc.name);
                file = Display_LoadCellPalette(&palette, path);
                MIi_CpuCopy32(palette->colors, obj->palette, size);
                Heap_Free(file);
            }
        }
        obj->brightness = brightness;
        obj->duration = duration;
        obj->paletteFrame = 0;
        obj->pulsing = duration != 0;
        if (duration == 0 && obj->palette != NULL) {
            ScriptLoadCancel cancel;

            cancel.by = 0;
            cancel.key = obj;
            cancel.what = SPRITE_LOAD_TYPE;
            ScriptLoad_Cancel(&cancel);
            // Apply the peak of a two-frame pulse once.
            obj->duration = 2;
            obj->paletteFrame = 1;
            ScriptSprite_UpdatePalette(obj);
            obj->duration = 0;
            obj->paletteFrame = 0;
        }
    }
    return TRUE;
}

BOOL ScriptSprite_UpdatePalette(ScriptSprite *obj)
{
    s32 offset, count;
    s32 size;
    u16 *colors;
    s32 i;
    s32 half, frame, amount;

    // Both resource paths select the same range, even when the cells share banks.
    if (obj->singleObj) {
        offset = obj->desc.paletteOffset;
        count = obj->desc.color256 == 1 ? 256 : 16;
    } else {
        offset = obj->desc.paletteOffset;
        count = obj->desc.color256 == 1 ? 256 : 16;
    }
    size = count * sizeof(u16);
    colors = Heap_Alloc(size, 4, 0);
    half = obj->duration / 2;
    frame = obj->paletteFrame;
    if (frame > half) {
        frame = obj->duration - frame;
    }
    amount = obj->brightness;
    if (amount < 0) {
        amount = -amount;
    }
    s32 weight = 16 - amount;

    for (i = 0; i < count; i++) {
        s32 color = obj->palette[i];

        colors[i] = ScriptPalette_Blend(color, obj->brightness, amount, weight, frame, half);
    }
    ScriptSprite_LoadPalette(obj, colors, offset, size);
    Heap_Free(colors);
    obj->paletteFrame++;
    if (obj->paletteFrame >= obj->duration) {
        obj->paletteFrame = 0;
    }
    return TRUE;
}
