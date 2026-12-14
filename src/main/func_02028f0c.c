// 2D screen effects of the scripts (script object type 6, see func_02024778.c): a pool of
// UnkStruct_02028f7c, each run by its own commands, that set the master brightness, the windows
// or the color blending of the 2D engines.
#pragma thumb on

#include "functions.h"
#include "registers.h"
#include "script.h"

typedef struct {
    /* 0x0 */ UnkStruct_02028f7c *objs;
    /* 0x4 */ s32 count;
} UnkStruct_02121a54;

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

BOOL func_02029454(void);
void func_02029488(s32 layers, BOOL effects);
void func_020294a8(s32 layers, BOOL effects);
void func_020294d0(s32 layers, BOOL effects);
BOOL func_020294f0(UnkStruct_02028f7c *obj);
BOOL func_02029554(UnkStruct_02028f7c *obj);
BOOL func_0202959c(UnkStruct_02028f7c *obj);
BOOL func_020295d4(UnkStruct_02028f7c *obj);
BOOL func_0202960c(UnkStruct_02028f7c *obj);
BOOL func_0202969c(UnkStruct_02028f7c *obj);
void func_02029724(s32 layers, BOOL effects);

// The pool: a static local reached through an inline getter, as for the cameras
// (func_02025dd4.c).
static inline UnkStruct_02121a54 *GetScreenFxPool(void) {
    static UnkStruct_02121a54 pool;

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
BOOL func_02028f0c(s32 count) {
    UnkStruct_02121a54 *pool = GetScreenFxPool();

    func_020894c8(0, pool, sizeof(UnkStruct_02121a54));
    GetScreenFxPool()->count = count;
    if (GetScreenFxPool()->objs == NULL) {
        u32 size = count * sizeof(UnkStruct_02028f7c);

        pool->objs = func_02016468(size, 4, 5);
        func_020894c8(0, pool->objs, size);
    }
    func_02029454();
    return TRUE;
}

BOOL func_02028f54(void) {
    UnkStruct_02121a54 *pool = GetScreenFxPool();

    if (GetScreenFxPool()->objs != NULL) {
        func_020164dc(pool->objs);
        pool->objs = NULL;
    }
    func_02029454();
    return TRUE;
}

// Takes a free screen effect object and points it at the commands at `arg`.
UnkStruct_02028f7c *func_02028f7c(u32 arg) {
    UnkStruct_02121a54 *pool = GetScreenFxPool();
    UnkStruct_02028f7c *obj;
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
    func_020894c8(0, obj, sizeof(UnkStruct_02028f7c));
    obj->base.pc = (u32 *)arg;
    func_020294f0(obj);
    return obj;
}

BOOL func_02028fcc(UnkStruct_02028f7c *obj) {
    if (obj->base.pc == NULL) {
        return FALSE;
    }
    obj->base.pc = NULL;
    func_02029554(obj);
    return TRUE;
}

// The value of a command operand: kind in bits 16-23 of the command word (see func_020253c4).
#define ARG(obj, value) func_020253c4(&(obj)->base, ((obj)->base.pc[0] >> 16) & 0xFF, (value))

// Runs the object's commands for this frame: the common ones (func_02024f30) and 0xB0-0xBA.
BOOL func_02028fe4(UnkStruct_02028f7c *obj) {
    BOOL yield = FALSE;
    u32 *start = obj->base.pc;
    Vec32 *vec;

    while (!yield && !func_02024f30(&obj->base)) {
        switch (obj->base.pc[0] >> 24) {
        case 0xB0:
            obj->mode = 1;
            if (func_020254d0(&obj->base, &obj->tracks[0], &obj->brightness)) {
                yield = TRUE;
            }
            break;
        case 0xB1:
            obj->window = ARG(obj, obj->base.pc[0] & 0xFFFF);
            func_0202959c(obj);
            obj->base.pc++;
            break;
        case 0xB2:
            func_020295d4(obj);
            obj->base.pc++;
            break;
        case 0xB3:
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
        case 0xB4:
            if (func_020254d0(&obj->base, &obj->tracks[1], &obj->winStart)) {
                yield = TRUE;
            }
            break;
        case 0xB5:
            if (func_020254d0(&obj->base, &obj->tracks[2], &obj->winEnd)) {
                yield = TRUE;
            }
            break;
        case 0xB6:
            obj->winInside = ARG(obj, obj->base.pc[0] & 0xFFFF);
            func_0202969c(obj);
            obj->base.pc++;
            break;
        case 0xB7:
            obj->winOutside = ARG(obj, obj->base.pc[0] & 0xFFFF);
            func_0202969c(obj);
            obj->base.pc++;
            break;
        case 0xB8:
            obj->mode = 3;
            if (func_020254d0(&obj->base, &obj->tracks[3], &obj->blend)) {
                yield = TRUE;
            }
            break;
        case 0xB9: {
            s32 screen = ARG(obj, obj->base.pc[0] & 0xFFFF);
            s32 targets1 = ARG(obj, obj->base.pc[1] & 0xFFFF);
            s32 targets2 = ARG(obj, (obj->base.pc[1] >> 16) & 0xFFFF);

            obj->blendScreen = screen;
            obj->blendTargets1 = targets1;
            obj->blendTargets2 = targets2;
            obj->base.pc += 2;
            break;
        }
        case 0xBA:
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
            func_02025688(&obj->base, &obj->tracks[0], &obj->brightness);
        }
        if (obj->tracks[1].active) {
            func_02025688(&obj->base, &obj->tracks[1], &obj->winStart);
        }
        if (obj->tracks[2].active) {
            func_02025688(&obj->base, &obj->tracks[2], &obj->winEnd);
        }
        if (obj->tracks[3].active) {
            func_02025688(&obj->base, &obj->tracks[3], &obj->blend);
        }
    }
    obj->base.idleFrames++;
    return TRUE;
}

// Writes the object's current values to the 2D engines.
BOOL func_020292b4(UnkStruct_02028f7c *obj) {
    if (obj->active) {
        switch (obj->mode) {
        case 1:
            data_020b910c.brightness = obj->brightness.x >> 4;
            func_0208278c(&REG_MASTER_BRIGHT, data_020b910c.brightness);
            data_020b910c.subBrightness = obj->brightness.y >> 4;
            func_0208278c(&REG_DB_MASTER_BRIGHT, data_020b910c.subBrightness);
            break;
        case 2: {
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
            func_0202960c(obj);
            break;
        }
        case 3: {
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
BOOL func_02029454(void) {
    SetMainWindows(0);
    func_02029488(0, TRUE);
    func_020294a8(0, TRUE);
    func_020294d0(0, TRUE);
    REG_BLDCNT = 0;
    return TRUE;
}

#pragma optimize_for_size off

// Layers inside window 0 of the main screen; `effects` enables the color effects there.
void func_02029488(s32 layers, BOOL effects) {
    u32 value = (REG_WININ & ~0x3F) | layers;

    if (effects) {
        value |= 0x20;
    }
    REG_WININ = value;
}

// Layers inside window 1 of the main screen.
void func_020294a8(s32 layers, BOOL effects) {
    u32 value = (REG_WININ & ~0x3F00) | (layers << 8);

    if (effects) {
        value |= 0x2000;
    }
    REG_WININ = value;
}

// Layers outside the windows of the main screen.
void func_020294d0(s32 layers, BOOL effects) {
    u32 value = (REG_WINOUT & ~0x3F) | layers;

    if (effects) {
        value |= 0x20;
    }
    REG_WINOUT = value;
}

#pragma optimize_for_size reset

// Resets everything but the type-0 object part.
BOOL func_020294f0(UnkStruct_02028f7c *obj) {
    UnkStruct_02024e34_Obj base = obj->base;
    s32 i;

    func_020894c8(0, obj, sizeof(UnkStruct_02028f7c));
    obj->base = base;
    obj->active = TRUE;
    for (i = 0; i < 4; i++) {
        obj->tracks[i].slot = -1;
        obj->tracks[i].active = FALSE;
    }
    return TRUE;
}

// Stops the object's moves and deactivates it.
BOOL func_02029554(UnkStruct_02028f7c *obj) {
    s32 i;

    for (i = 0; i < 4; i++) {
        if (obj->tracks[i].slot >= 0) {
            func_02025450(obj->tracks[i].slot);
            obj->tracks[i].slot = -1;
            obj->tracks[i].active = FALSE;
        }
    }
    obj->active = FALSE;
    return TRUE;
}

// Turns the object into a window (command 0xB1) with no layers inside or outside.
BOOL func_0202959c(UnkStruct_02028f7c *obj) {
    obj->mode = 2;
    obj->winEnabled = TRUE;
    func_0202960c(obj);
    obj->winInside = 0;
    obj->winOutside = 0;
    func_0202969c(obj);
    return TRUE;
}

// Turns the window off (command 0xB2).
BOOL func_020295d4(UnkStruct_02028f7c *obj) {
    obj->mode = 0;
    obj->winEnabled = FALSE;
    func_0202960c(obj);
    obj->winInside = 0;
    obj->winOutside = 0;
    func_0202969c(obj);
    return TRUE;
}

// Shows the object's window (DISPCNT bits 13-14) if it is active and has an area; hides it
// otherwise. The two windows of each screen share one body, reached with the window's bit in a
// variable: the ROM loads the bit in each case and jumps to the shared code, so it cannot be a
// constant folded into it (an inline helper called twice is not inlined; called once, the
// constant is folded).
BOOL func_0202960c(UnkStruct_02028f7c *obj) {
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
BOOL func_0202969c(UnkStruct_02028f7c *obj) {
    switch (obj->window) {
    case 0:
        func_02029488(obj->winInside, TRUE);
        func_020294d0(obj->winOutside, TRUE);
        break;
    case 1:
        func_020294a8(obj->winInside, TRUE);
        func_020294d0(obj->winOutside, TRUE);
        break;
    case 2:
        REG_DB_WININ = (REG_DB_WININ & ~0x3F) | obj->winInside | 0x20;
        func_02029724(obj->winOutside, TRUE);
        break;
    case 3:
        REG_DB_WININ = (REG_DB_WININ & ~0x3F00) | (obj->winInside << 8) | 0x2000;
        func_02029724(obj->winOutside, TRUE);
        break;
    }
    return TRUE;
}

#pragma optimize_for_size off

// Layers outside the windows of the sub screen.
void func_02029724(s32 layers, BOOL effects) {
    u32 value = (REG_DB_WINOUT & ~0x3F) | layers;

    if (effects) {
        value |= 0x20;
    }
    REG_DB_WINOUT = value;
}

#pragma optimize_for_size reset
