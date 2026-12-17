// Graphics load defaults and the map, character and OBJ targets of both engines.
#pragma thumb on

#include "display_target.h"

#include <gx.h>
#include <mi.h>

#define MAIN_OBJ_BASE ((u8 *)0x06400000)
#define SUB_OBJ_BASE ((u8 *)0x06600000)

// OBJ tile indices use byte offsets shifted right by 5 plus this value.
static s32 sObjMappingShift[2];

s32 Display_InitLoadTarget(ScriptLoadTarget *target) {
    MIi_CpuClear16(0, target, sizeof(*target));
    target->mapWidth = 32;
    target->mapHeight = 32;
    return 0;
}

u16 *Display_GetScreenBase(s32 layer) {
    switch (layer) {
    case DISPLAY_MAIN_BG0:
        return G2_GetBG0ScrPtr();
    case DISPLAY_MAIN_BG1:
        return G2_GetBG1ScrPtr();
    case DISPLAY_MAIN_BG2:
        return G2_GetBG2ScrPtr();
    case DISPLAY_MAIN_BG3:
        return G2_GetBG3ScrPtr();
    case DISPLAY_SUB_BG0:
        return G2S_GetBG0ScrPtr();
    case DISPLAY_SUB_BG1:
        return G2S_GetBG1ScrPtr();
    case DISPLAY_SUB_BG2:
        return G2S_GetBG2ScrPtr();
    case DISPLAY_SUB_BG3:
        return G2S_GetBG3ScrPtr();
    default:
        return NULL;
    }
}

u8 *Display_GetCharBase(s32 layer) {
    switch (layer) {
    case DISPLAY_MAIN_BG0:
        return G2_GetBG0CharPtr();
    case DISPLAY_MAIN_BG1:
        return G2_GetBG1CharPtr();
    case DISPLAY_MAIN_BG2:
        return G2_GetBG2CharPtr();
    case DISPLAY_MAIN_BG3:
        return G2_GetBG3CharPtr();
    case DISPLAY_MAIN_OBJ:
        return MAIN_OBJ_BASE;
    case DISPLAY_SUB_BG0:
        return G2S_GetBG0CharPtr();
    case DISPLAY_SUB_BG1:
        return G2S_GetBG1CharPtr();
    case DISPLAY_SUB_BG2:
        return G2S_GetBG2CharPtr();
    case DISPLAY_SUB_BG3:
        return G2S_GetBG3CharPtr();
    case DISPLAY_SUB_OBJ:
        return SUB_OBJ_BASE;
    default:
        return NULL;
    }
}

void Display_SetTargetValue(s32 target, s32 value) {
    switch (target) {
    case DISPLAY_MAIN_OBJ:
        sObjMappingShift[0] = value;
        break;
    case DISPLAY_SUB_OBJ:
        sObjMappingShift[1] = value;
        break;
    }
}

s32 Display_GetTargetValue(s32 target) {
    switch (target) {
    case DISPLAY_MAIN_OBJ:
        return sObjMappingShift[0];
    case DISPLAY_SUB_OBJ:
        return sObjMappingShift[1];
    default:
        return 0;
    }
}
