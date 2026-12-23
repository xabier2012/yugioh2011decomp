// Cell animation controls and the basic sprite submission path.
#pragma thumb on

#include "display_cell.h"
#include "display_target.h"

#include <mi.h>

// The two following draw paths share this staging buffer.
GXOamAttr gCellObjects[128];

// Empty in BYYP. The display setup calls this after setting both OBJ mapping shifts.
void func_0201d094(void) {}

BOOL Display_IsCellAnimationActive(const NNSG2dCellAnimation *animation) {
    return animation->active;
}

void Display_SetCellAnimationActive(NNSG2dCellAnimation *animation, BOOL active) {
    animation->active = active;
}

void Display_SetCellFrame(NNSG2dCellAnimation *animation, u16 frame) {
    NNS_G2dSetCellAnimationCurrentFrame(animation, frame);
}

void Display_SetCellFrameTime(NNSG2dCellAnimation *animation, s32 time) {
    animation->frameTime = time;
}

u16 Display_GetCellFrameCount(const NNSG2dCellAnimation *animation) {
    return animation->sequence->frameCount;
}

s32 Display_GetObjectLayer(s32 display) {
    switch (display) {
    case DISPLAY_MAIN:
        return DISPLAY_MAIN_OBJ;
    case DISPLAY_SUB:
        return DISPLAY_SUB_OBJ;
    default:
        return 0;
    }
}

// Requires a nonempty cell and enough free sprites. Inserting in reverse preserves
// the order of the objects because each allocation prepends to the bucket.
DisplaySprite *Display_DrawCell(s32 display, const NNSG2dCellData *cell, const s32 *position,
                                u16 affineIndex, BOOL doubleSize, const s32 *matrix, s32 bucket,
                                s32 priority, s32 tileOffset, s32 paletteOffset, s32 mode, s32 mosaic) {
    s32 tile = tileOffset >> (Display_GetTargetValue(Display_GetObjectLayer(display)) + 5);
    s32 bank = paletteOffset >> 9;
    DisplaySprite *sprite;
    s32 i, count;

    // The first 512 bytes use 16-color banks, larger offsets use 256-color banks.
    if (paletteOffset < 512) {
        bank = paletteOffset >> 5;
    }
    count = NNS_G2dMakeCellToOams(gCellObjects, ARRAY_COUNT(gCellObjects), cell, matrix,
                                   position, affineIndex, doubleSize);
    for (i = 0; i < count; i++) {
        sprite = Display_AllocSprite(display, bucket);
        MIi_CpuCopy16(&gCellObjects[count - i - 1], sprite, sizeof(sprite->entry.attributes));
        sprite->entry.fields.tile += tile;
        sprite->entry.fields.palette += bank;
        sprite->entry.fields.priority = priority;
        sprite->entry.fields.mosaic = mosaic;
        sprite->entry.fields.mode = mode;
    }
    return sprite;
}
