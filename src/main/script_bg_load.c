// Script background lifetime, file requests and hardware state.
#pragma thumb on

#include "gx.h"
#include "heap.h"
#include "mi.h"
#include "os.h"
#include "registers.h"
#include "script.h"
#include "string.h"

// RELEASE keeps the command pointer live. Only Delete returns the slot to the pool.
BOOL ScriptBg_Release(ScriptBg *obj)
{
    obj->visible = FALSE;
    ScriptBg_ApplyVisibility(obj);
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

BOOL ScriptBg_QueueLoad(ScriptBg *obj)
{
    ScriptLoadRequest request;
    ScriptBgDesc *desc = &obj->desc;
    ScriptLoadTarget *target = &obj->target;

    if (desc->name != NULL) {
        MIi_CpuClear32(0, &request, sizeof(ScriptLoadRequest));
        request.type = 1;
        if (desc->prefix != NULL) {
            strcpy(request.path, desc->prefix);
            strcat(request.path, desc->name);
        } else {
            strcpy(request.path, desc->name);
        }
        request.target = target;
        request.textureOffset = target->charOffset;
        request.paletteOffset = target->paletteOffset;
        request.callback = ScriptBg_FinishLoad;
        request.callbackArg = obj;
        if (request.textureOffset >= 0 || request.paletteOffset >= 0) {
            // Even a rejected request leaves the object waiting for its callback.
            ScriptLoad_Queue(&request);
            obj->loading = TRUE;
        }
    }
    return TRUE;
}

void ScriptBg_FinishLoad(void *arg)
{
    ScriptBg *obj = arg;

    obj->loading = FALSE;
}

#define SET_PLANE(obj, control, mask)                                      \
    do {                                                                   \
        u32 planes;                                                        \
        if ((obj)->active && (obj)->visible) {                             \
            planes = ((control) & 0x1F00) >> 8;                            \
            (control) = ((control) & ~0x1F00) | ((planes | (mask)) << 8);  \
        } else {                                                           \
            planes = ((control) & 0x1F00) >> 8;                            \
            (control) = ((control) & ~0x1F00) | ((planes & ~(mask)) << 8); \
        }                                                                  \
    } while (0)

BOOL ScriptBg_ApplyVisibility(ScriptBg *obj)
{
    u32 plane;

    switch (obj->layer) {
    case SCRIPT_BG_MAIN_0:
        plane = 1;
        goto mainEngine;
    case SCRIPT_BG_MAIN_1:
        plane = 2;
        goto mainEngine;
    case SCRIPT_BG_MAIN_2:
        plane = 4;
        goto mainEngine;
    case SCRIPT_BG_MAIN_3:
        plane = 8;
mainEngine:
        SET_PLANE(obj, REG_DISPCNT, plane);
        break;
    case SCRIPT_BG_SUB_0:
        plane = 1;
        goto subEngine;
    case SCRIPT_BG_SUB_1:
        plane = 2;
        goto subEngine;
    case SCRIPT_BG_SUB_2:
        plane = 4;
        goto subEngine;
    case SCRIPT_BG_SUB_3:
        plane = 8;
subEngine:
        SET_PLANE(obj, REG_DB_DISPCNT, plane);
        break;
    }
    return TRUE;
}

BOOL ScriptBg_ApplyPriority(ScriptBg *obj)
{
    s32 priority = obj->priority;

    switch (obj->layer) {
    case SCRIPT_BG_MAIN_0:
        REG_BG0CNT = (REG_BG0CNT & ~3) | priority;
        break;
    case SCRIPT_BG_MAIN_1:
        REG_BG1CNT = (REG_BG1CNT & ~3) | priority;
        break;
    case SCRIPT_BG_MAIN_2:
        REG_BG2CNT = (REG_BG2CNT & ~3) | priority;
        break;
    case SCRIPT_BG_MAIN_3:
        REG_BG3CNT = (REG_BG3CNT & ~3) | priority;
        break;
    case SCRIPT_BG_SUB_0:
        REG_DB_BG0CNT = (REG_DB_BG0CNT & ~3) | priority;
        break;
    case SCRIPT_BG_SUB_1:
        REG_DB_BG1CNT = (REG_DB_BG1CNT & ~3) | priority;
        break;
    case SCRIPT_BG_SUB_2:
        REG_DB_BG2CNT = (REG_DB_BG2CNT & ~3) | priority;
        break;
    case SCRIPT_BG_SUB_3:
        REG_DB_BG3CNT = (REG_DB_BG3CNT & ~3) | priority;
        break;
    }
    return TRUE;
}

BOOL ScriptBg_LoadPalette(ScriptBg *obj, const u16 *colors, s32 offset, u32 size)
{
    BOOL extended;

    if (obj->configured) {
        extended = obj->desc.flags & SCRIPT_BG_EXTENDED_PALETTE;
        if (extended) {
            offset += obj->target.paletteSlot * 0x2000;
        }
    } else {
        // Before configuration the flag is taken from +0x74, not +0x88.
        extended = obj->desc.charOffset & SCRIPT_BG_EXTENDED_PALETTE;
    }
    DC_FlushRange(colors, size);
    switch (obj->layer) {
    case SCRIPT_BG_MAIN_0:
    case SCRIPT_BG_MAIN_1:
    case SCRIPT_BG_MAIN_2:
    case SCRIPT_BG_MAIN_3:
        if (extended) {
            GX_BeginLoadBGExtPltt();
            GX_LoadBGExtPltt(colors, offset, size);
            GX_EndLoadBGExtPltt();
        } else {
            GX_LoadBGPltt(colors, offset, size);
        }
        break;
    case SCRIPT_BG_SUB_0:
    case SCRIPT_BG_SUB_1:
    case SCRIPT_BG_SUB_2:
    case SCRIPT_BG_SUB_3:
        if (extended) {
            GXS_BeginLoadBGExtPltt();
            GXS_LoadBGExtPltt(colors, offset, size);
            GXS_EndLoadBGExtPltt();
        } else {
            GXS_LoadBGPltt(colors, offset, size);
        }
        break;
    }
    return TRUE;
}
