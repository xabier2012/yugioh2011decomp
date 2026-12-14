// Script cameras, part 3 of 3: reading the vectors, reset, stop, and BG0 visibility and
// priority. See script_camera_pool.c for why the original file is split.
#pragma thumb on

#include "functions.h"
#include "gx.h"
#include "mi.h"
#include "registers.h"
#include "script.h"

// Copies out the camera's position, target and up vector (any of them can be NULL).
BOOL ScriptCamera_GetVectors(ScriptCamera *cam, VecFx32 *pos, VecFx32 *target, VecFx32 *up) {
    if (pos != NULL) {
        *pos = cam->pos;
    }
    if (target != NULL) {
        *target = cam->target;
    }
    if (up != NULL) {
        *up = cam->up;
    }
    return TRUE;
}

// Resets everything but the ScriptObject part: shown on BG0 with priority 0, black.
BOOL ScriptCamera_Reset(ScriptCamera *cam) {
    ScriptObject base = cam->base;
    s32 i;

    MIi_CpuClear32(0, cam, sizeof(ScriptCamera));
    cam->base = base;
    cam->active = TRUE;
    cam->bg0Visible = TRUE;
    ScriptCamera_UpdateBg0Visibility(cam);
    ScriptCamera_UpdateBg0Priority(cam);
    G3X_SetClearColor(cam->clearColor, cam->clearAlpha, 0x7FFF, 0x3F, FALSE);
    for (i = 0; i < 3; i++) {
        cam->tracks[i].slot = -1;
        cam->tracks[i].active = FALSE;
    }
    return TRUE;
}

// Stops the camera's moves and deactivates it.
BOOL ScriptCamera_Stop(ScriptCamera *cam) {
    s32 i;

    for (i = 0; i < 3; i++) {
        if (cam->tracks[i].slot >= 0) {
            ScriptSlot_Free(cam->tracks[i].slot);
            cam->tracks[i].slot = -1;
            cam->tracks[i].active = FALSE;
        }
    }
    cam->active = FALSE;
    return TRUE;
}

// Shows BG0 if the camera is active and visible; otherwise leaves only BG0's bit as it was
// and clears the other planes (as written: `& 1`, not `& ~1`).
BOOL ScriptCamera_UpdateBg0Visibility(ScriptCamera *cam) {
    u32 planes;

    if (cam->active && cam->bg0Visible) {
        planes = (REG_DISPCNT & 0x1F00) >> 8;
        planes |= 1;
        REG_DISPCNT = (REG_DISPCNT & ~0x1F00) | (planes << 8);
    } else {
        planes = (REG_DISPCNT & 0x1F00) >> 8;
        REG_DISPCNT = (REG_DISPCNT & ~0x1F00) | ((planes & 1) << 8);
    }
    return TRUE;
}

BOOL ScriptCamera_UpdateBg0Priority(ScriptCamera *cam) {
    REG_BG0CNT = (REG_BG0CNT & ~3) | cam->bg0Priority;
    return TRUE;
}
