// 2D screen effects of the scripts (SCRIPT_OBJECT_SCREEN_FX, see script.c): a pool of
// ScriptScreenFx, each run by its own commands, that set the master brightness, the windows
// or the color blending of the 2D engines.
#pragma thumb on

#include "functions.h"
#include "registers.h"
#include "script.h"

typedef struct {
    /* 0x0 */ ScriptScreenFx *objs;
    /* 0x4 */ s32 count;
} ScriptScreenFxPool;

// A global display state; only the fields this file uses.
typedef struct {
    /* 0x00 */ u8 unk_00[0x24];
    /* 0x24 */ s16 brightness;    // last value written to REG_MASTER_BRIGHT
    /* 0x26 */ s16 subBrightness; // to REG_DB_MASTER_BRIGHT
} UnkStruct_020b910c;

extern UnkStruct_020b910c data_020b910c;

// Library code (not identified yet), called with the register as first argument.
void func_0208278c(vu16 *reg, s32 brightness);
void func_02082888(vu16 *reg, s32 targets1, s32 targets2, s32 coef1, s32 coef2);
void func_020828c0(vu16 *reg, s32 targets1, s32 targets2, s32 coef1, s32 coef2, s32 brightness);

BOOL ScriptScreenFx_ResetWindows(void);
void ScriptScreenFx_SetWin0Inside(s32 layers, BOOL effects);
void ScriptScreenFx_SetWin1Inside(s32 layers, BOOL effects);
void ScriptScreenFx_SetWinOutside(s32 layers, BOOL effects);
BOOL ScriptScreenFx_Reset(ScriptScreenFx *obj);
BOOL ScriptScreenFx_Stop(ScriptScreenFx *obj);
BOOL ScriptScreenFx_OpenWindow(ScriptScreenFx *obj);
BOOL ScriptScreenFx_CloseWindow(ScriptScreenFx *obj);
BOOL ScriptScreenFx_UpdateWindowVisibility(ScriptScreenFx *obj);
BOOL ScriptScreenFx_UpdateWindowLayers(ScriptScreenFx *obj);
void ScriptScreenFx_SetSubWinOutside(s32 layers, BOOL effects);

// The pool: a static local reached through an inline getter, as for the cameras
// (script_camera_pool.c).
static inline ScriptScreenFxPool *GetScreenFxPool(void) {
    static ScriptScreenFxPool pool;

    return &pool;
}

// The windows shown on each screen (DISPCNT bits 13-15: window 0, window 1, object window).
static inline u32 GetMainWindows(void) {
    return (REG_DISPCNT & 0xE000) >> 13;
}

static inline void SetMainWindows(u32 windows) {
    REG_DISPCNT = (REG_DISPCNT & ~0xE000) | (windows << 13);
}

static inline u32 GetSubWindows(void) {
    return (REG_DB_DISPCNT & 0xE000) >> 13;
}

static inline void SetSubWindows(u32 windows) {
    REG_DB_DISPCNT = (REG_DB_DISPCNT & ~0xE000) | (windows << 13);
}

// Allocates `count` screen effect objects and resets the windows and the blending.
BOOL ScriptScreenFx_InitPool(s32 count) {
    ScriptScreenFxPool *pool = GetScreenFxPool();

    func_020894c8(0, pool, sizeof(ScriptScreenFxPool));
    GetScreenFxPool()->count = count;
    if (GetScreenFxPool()->objs == NULL) {
        u32 size = count * sizeof(ScriptScreenFx);

        pool->objs = Heap_Alloc(size, 4, 5);
        func_020894c8(0, pool->objs, size);
    }
    ScriptScreenFx_ResetWindows();
    return TRUE;
}

BOOL ScriptScreenFx_FreePool(void) {
    ScriptScreenFxPool *pool = GetScreenFxPool();

    if (GetScreenFxPool()->objs != NULL) {
        Heap_Free(pool->objs);
        pool->objs = NULL;
    }
    ScriptScreenFx_ResetWindows();
    return TRUE;
}

// Takes a free screen effect object and points it at the commands at `arg`.
ScriptScreenFx *ScriptScreenFx_Create(u32 arg) {
    ScriptScreenFxPool *pool = GetScreenFxPool();
    ScriptScreenFx *obj;
    s32 i;

    for (i = 0; i < GetScreenFxPool()->count; i++) {
        if (pool->objs[i].base.pc == NULL) {
            break;
        }
    }
    if (i >= GetScreenFxPool()->count) {
        return NULL;
    }
    obj = &pool->objs[i];
    func_020894c8(0, obj, sizeof(ScriptScreenFx));
    obj->base.pc = (u32 *)arg;
    ScriptScreenFx_Reset(obj);
    return obj;
}

BOOL ScriptScreenFx_Delete(ScriptScreenFx *obj) {
    if (obj->base.pc == NULL) {
        return FALSE;
    }
    obj->base.pc = NULL;
    ScriptScreenFx_Stop(obj);
    return TRUE;
}

// The value of a command operand: kind in bits 16-23 of the command word (see ScriptObject_GetOperand).
#define ARG(obj, value) ScriptObject_GetOperand(&(obj)->base, ((obj)->base.pc[0] >> 16) & 0xFF, (value))

// Runs the object's commands for this frame: the common ones (ScriptObject_Run) and
// SCRIPT_SCREEN_FX_CMD_*.
BOOL ScriptScreenFx_Run(ScriptScreenFx *obj) {
    BOOL yield = FALSE;
    u32 *start = obj->base.pc;
    Vec32 *vec;

    while (!yield && !ScriptObject_Run(&obj->base)) {
        switch (SCRIPT_OPCODE(obj->base.pc[0])) {
        case SCRIPT_SCREEN_FX_CMD_MOVE_BRIGHTNESS:
            obj->mode = SCRIPT_SCREEN_FX_MODE_BRIGHTNESS;
            if (ScriptTrack_RunCommand(&obj->base, &obj->tracks[0], &obj->brightness)) {
                yield = TRUE;
            }
            break;
        case SCRIPT_SCREEN_FX_CMD_OPEN_WINDOW:
            obj->window = ARG(obj, obj->base.pc[0] & 0xFFFF);
            ScriptScreenFx_OpenWindow(obj);
            obj->base.pc++;
            break;
        case SCRIPT_SCREEN_FX_CMD_CLOSE_WINDOW:
            ScriptScreenFx_CloseWindow(obj);
            obj->base.pc++;
            break;
        case SCRIPT_SCREEN_FX_CMD_SET_WINDOW_RECT:
            vec = &obj->winStart;
            vec->x = (s16)ARG(obj, obj->base.pc[1] & 0xFFFF) << 4;
            vec->y = (s16)ARG(obj, (obj->base.pc[1] >> 16) & 0xFFFF) << 4;
            obj->tracks[1].value = *vec;
            vec = &obj->winEnd;
            vec->x = (s16)ARG(obj, obj->base.pc[2] & 0xFFFF) << 4;
            vec->y = (s16)ARG(obj, (obj->base.pc[2] >> 16) & 0xFFFF) << 4;
            obj->tracks[2].value = *vec;
            obj->base.pc += 3;
            break;
        case SCRIPT_SCREEN_FX_CMD_MOVE_WINDOW_START:
            if (ScriptTrack_RunCommand(&obj->base, &obj->tracks[1], &obj->winStart)) {
                yield = TRUE;
            }
            break;
        case SCRIPT_SCREEN_FX_CMD_MOVE_WINDOW_END:
            if (ScriptTrack_RunCommand(&obj->base, &obj->tracks[2], &obj->winEnd)) {
                yield = TRUE;
            }
            break;
        case SCRIPT_SCREEN_FX_CMD_SET_WINDOW_INSIDE:
            obj->winInside = ARG(obj, obj->base.pc[0] & 0xFFFF);
            ScriptScreenFx_UpdateWindowLayers(obj);
            obj->base.pc++;
            break;
        case SCRIPT_SCREEN_FX_CMD_SET_WINDOW_OUTSIDE:
            obj->winOutside = ARG(obj, obj->base.pc[0] & 0xFFFF);
            ScriptScreenFx_UpdateWindowLayers(obj);
            obj->base.pc++;
            break;
        case SCRIPT_SCREEN_FX_CMD_MOVE_BLEND:
            obj->mode = SCRIPT_SCREEN_FX_MODE_BLEND;
            if (ScriptTrack_RunCommand(&obj->base, &obj->tracks[3], &obj->blend)) {
                yield = TRUE;
            }
            break;
        case SCRIPT_SCREEN_FX_CMD_SET_BLEND_TARGETS: {
            s32 screen = ARG(obj, obj->base.pc[0] & 0xFFFF);
            s32 targets1 = ARG(obj, obj->base.pc[1] & 0xFFFF);
            s32 targets2 = ARG(obj, (obj->base.pc[1] >> 16) & 0xFFFF);

            obj->blendScreen = screen;
            obj->blendTargets1 = targets1;
            obj->blendTargets2 = targets2;
            obj->base.pc += 2;
            break;
        }
        case SCRIPT_SCREEN_FX_CMD_SET_BLEND_MODE:
            obj->blendMode = ARG(obj, obj->base.pc[0] & 0xFFFF);
            obj->base.pc++;
            break;
        }
        if (obj->base.pc != start) {
            obj->base.idleFrames = 0;
        }
    }
    if (obj->active) {
        if (obj->tracks[0].active) {
            ScriptTrack_Update(&obj->base, &obj->tracks[0], &obj->brightness);
        }
        if (obj->tracks[1].active) {
            ScriptTrack_Update(&obj->base, &obj->tracks[1], &obj->winStart);
        }
        if (obj->tracks[2].active) {
            ScriptTrack_Update(&obj->base, &obj->tracks[2], &obj->winEnd);
        }
        if (obj->tracks[3].active) {
            ScriptTrack_Update(&obj->base, &obj->tracks[3], &obj->blend);
        }
    }
    obj->base.idleFrames++;
    return TRUE;
}

// Writes the object's current values to the 2D engines.
BOOL ScriptScreenFx_Draw(ScriptScreenFx *obj) {
    if (obj->active) {
        switch (obj->mode) {
        case SCRIPT_SCREEN_FX_MODE_BRIGHTNESS:
            data_020b910c.brightness = obj->brightness.x >> 4;
            func_0208278c(&REG_MASTER_BRIGHT, data_020b910c.brightness);
            data_020b910c.subBrightness = obj->brightness.y >> 4;
            func_0208278c(&REG_DB_MASTER_BRIGHT, data_020b910c.subBrightness);
            break;
        case SCRIPT_SCREEN_FX_MODE_WINDOW: {
            s32 left = obj->winStart.x >> 4;
            s32 top = obj->winStart.y >> 4;
            s32 right = obj->winEnd.x >> 4;
            s32 bottom = obj->winEnd.y >> 4;

            switch (obj->window) {
            case 0:
                REG_WIN0H = ((left << 8) & 0xFF00) | (u8)right;
                REG_WIN0V = ((top << 8) & 0xFF00) | (u8)bottom;
                break;
            case 1:
                REG_WIN1H = ((left << 8) & 0xFF00) | (u8)right;
                REG_WIN1V = ((top << 8) & 0xFF00) | (u8)bottom;
                break;
            case 2:
                REG_DB_WIN0H = ((left << 8) & 0xFF00) | (u8)right;
                REG_DB_WIN0V = ((top << 8) & 0xFF00) | (u8)bottom;
                break;
            case 3:
                REG_DB_WIN1H = ((left << 8) & 0xFF00) | (u8)right;
                REG_DB_WIN1V = ((top << 8) & 0xFF00) | (u8)bottom;
                break;
            }
            if ((left <= 0 && right >= 0x100) || left >= right || top >= bottom) {
                obj->winEnabled = FALSE;
            } else {
                obj->winEnabled = TRUE;
            }
            ScriptScreenFx_UpdateWindowVisibility(obj);
            break;
        }
        case SCRIPT_SCREEN_FX_MODE_BLEND: {
            s32 targets1 = obj->blendTargets1;
            s32 targets2 = obj->blendTargets2;
            s32 coef1 = obj->blend.x >> 4;
            s32 coef2 = obj->blend.y >> 4;
            s32 brightness = obj->blend.z >> 4;

            switch (obj->blendScreen) {
            case 0:
                switch (obj->blendMode) {
                case 0:
                    func_02082888(&REG_BLDCNT, targets1, targets2, coef1, coef2);
                    break;
                case 1:
                    func_020828c0(&REG_BLDCNT, targets1, targets2, coef1, coef2, brightness);
                    break;
                }
                break;
            case 1:
                switch (obj->blendMode) {
                case 0:
                    func_02082888(&REG_DB_BLDCNT, targets1, targets2, coef1, coef2);
                    break;
                case 1:
                    func_020828c0(&REG_DB_BLDCNT, targets1, targets2, coef1, coef2, brightness);
                    break;
                }
                break;
            }
            break;
        }
        }
    }
    return TRUE;
}

// Hides both windows of the main screen, shows every layer inside and outside them and turns
// the blending off.
BOOL ScriptScreenFx_ResetWindows(void) {
    SetMainWindows(0);
    ScriptScreenFx_SetWin0Inside(0, TRUE);
    ScriptScreenFx_SetWin1Inside(0, TRUE);
    ScriptScreenFx_SetWinOutside(0, TRUE);
    REG_BLDCNT = 0;
    return TRUE;
}

#pragma optimize_for_size off

// Layers inside window 0 of the main screen; `effects` enables the color effects there.
void ScriptScreenFx_SetWin0Inside(s32 layers, BOOL effects) {
    u32 value = (REG_WININ & ~0x3F) | layers;

    if (effects) {
        value |= 0x20;
    }
    REG_WININ = value;
}

// Layers inside window 1 of the main screen.
void ScriptScreenFx_SetWin1Inside(s32 layers, BOOL effects) {
    u32 value = (REG_WININ & ~0x3F00) | (layers << 8);

    if (effects) {
        value |= 0x2000;
    }
    REG_WININ = value;
}

// Layers outside the windows of the main screen.
void ScriptScreenFx_SetWinOutside(s32 layers, BOOL effects) {
    u32 value = (REG_WINOUT & ~0x3F) | layers;

    if (effects) {
        value |= 0x20;
    }
    REG_WINOUT = value;
}

#pragma optimize_for_size reset

// Resets everything but the ScriptObject part.
BOOL ScriptScreenFx_Reset(ScriptScreenFx *obj) {
    ScriptObject base = obj->base;
    s32 i;

    func_020894c8(0, obj, sizeof(ScriptScreenFx));
    obj->base = base;
    obj->active = TRUE;
    for (i = 0; i < 4; i++) {
        obj->tracks[i].slot = -1;
        obj->tracks[i].active = FALSE;
    }
    return TRUE;
}

// Stops the object's moves and deactivates it.
BOOL ScriptScreenFx_Stop(ScriptScreenFx *obj) {
    s32 i;

    for (i = 0; i < 4; i++) {
        if (obj->tracks[i].slot >= 0) {
            ScriptSlot_Free(obj->tracks[i].slot);
            obj->tracks[i].slot = -1;
            obj->tracks[i].active = FALSE;
        }
    }
    obj->active = FALSE;
    return TRUE;
}

// Turns the object into a window (SCRIPT_SCREEN_FX_CMD_OPEN_WINDOW) with no layers inside or outside.
BOOL ScriptScreenFx_OpenWindow(ScriptScreenFx *obj) {
    obj->mode = SCRIPT_SCREEN_FX_MODE_WINDOW;
    obj->winEnabled = TRUE;
    ScriptScreenFx_UpdateWindowVisibility(obj);
    obj->winInside = 0;
    obj->winOutside = 0;
    ScriptScreenFx_UpdateWindowLayers(obj);
    return TRUE;
}

// Turns the window off (SCRIPT_SCREEN_FX_CMD_CLOSE_WINDOW).
BOOL ScriptScreenFx_CloseWindow(ScriptScreenFx *obj) {
    obj->mode = SCRIPT_SCREEN_FX_MODE_NONE;
    obj->winEnabled = FALSE;
    ScriptScreenFx_UpdateWindowVisibility(obj);
    obj->winInside = 0;
    obj->winOutside = 0;
    ScriptScreenFx_UpdateWindowLayers(obj);
    return TRUE;
}

// Shows the object's window (DISPCNT bits 13-14) if it is active and has an area; hides it
// otherwise. The two windows of each screen share one body, reached with the window's bit in a
// variable: the ROM loads the bit in each case and jumps to the shared code, so it cannot be a
// constant folded into it (an inline helper called twice is not inlined; called once, the
// constant is folded).
BOOL ScriptScreenFx_UpdateWindowVisibility(ScriptScreenFx *obj) {
    u32 window;

    switch (obj->window) {
    case 0:
        window = 1;
        goto main;
    case 1:
        window = 2;
    main:
        if (obj->active && obj->winEnabled) {
            SetMainWindows(GetMainWindows() | window);
        } else {
            SetMainWindows(GetMainWindows() & ~window);
        }
        break;
    case 2:
        window = 1;
        goto sub;
    case 3:
        window = 2;
    sub:
        if (obj->active && obj->winEnabled) {
            SetSubWindows(GetSubWindows() | window);
        } else {
            SetSubWindows(GetSubWindows() & ~window);
        }
        break;
    }
    return TRUE;
}

// Writes the layers inside and outside the object's window.
BOOL ScriptScreenFx_UpdateWindowLayers(ScriptScreenFx *obj) {
    switch (obj->window) {
    case 0:
        ScriptScreenFx_SetWin0Inside(obj->winInside, TRUE);
        ScriptScreenFx_SetWinOutside(obj->winOutside, TRUE);
        break;
    case 1:
        ScriptScreenFx_SetWin1Inside(obj->winInside, TRUE);
        ScriptScreenFx_SetWinOutside(obj->winOutside, TRUE);
        break;
    case 2:
        REG_DB_WININ = (REG_DB_WININ & ~0x3F) | obj->winInside | 0x20;
        ScriptScreenFx_SetSubWinOutside(obj->winOutside, TRUE);
        break;
    case 3:
        REG_DB_WININ = (REG_DB_WININ & ~0x3F00) | (obj->winInside << 8) | 0x2000;
        ScriptScreenFx_SetSubWinOutside(obj->winOutside, TRUE);
        break;
    }
    return TRUE;
}

#pragma optimize_for_size off

// Layers outside the windows of the sub screen.
void ScriptScreenFx_SetSubWinOutside(s32 layers, BOOL effects) {
    u32 value = (REG_DB_WINOUT & ~0x3F) | layers;

    if (effects) {
        value |= 0x20;
    }
    REG_DB_WINOUT = value;
}

#pragma optimize_for_size reset
