// Horizontal hand scrolling. The single-arrow tile update at 0x0217111C
// still comes from the original object.
#include "ov003/duel_field.h"

#include "gx.h"
#include "touch.h"

#define MAP_WIDTH      32
#define MARKER_COLUMN  3
#define ROW_GAP        22
#define MARKER_GAP     24
#define MARKER_SIZE    16
#define MARKER_TILE    0x191
#define MARKER_PALETTE 0x9000
#define FLIP_X         0x400
#define BLANK_TILE     0x706F

extern struct {
    /* 0x0 */ u32 unk_0;
    /* 0x4 */ u32 flags;
} data_ov003_02299114;

HandMarkerPos gDuelHandMarkerPos[2][2] = {
    { { 24, 176 }, { 216, 176 } },
    { { 24, 0 }, { 216, 0 } }
};

// The upper hand belongs to the player opposite the viewer. The hit box
// includes both ends even though the tile image is only 16 pixels wide.
BOOL DuelField_TouchHandMarker(DuelField *field, s32 side, s32 arrow, s32 x, s32 y)
{
    s32 row = side == ((data_ov003_02299114.flags & 1) ^ 1);
    s32 left, top, right, bottom;

    if (!field->handMarkers[row]) {
        return FALSE;
    }
    left = gDuelHandMarkerPos[row][arrow].x;
    top = gDuelHandMarkerPos[row][arrow].y;
    right = left + MARKER_SIZE;
    bottom = top + MARKER_SIZE;
    if (left <= x && x <= right && top <= y && y <= bottom) {
        DuelField_DrawHandMarker(field, row, arrow, TRUE);
        return TRUE;
    }
    return FALSE;
}

#pragma optimize_for_size off
void DuelField_UpdateHandMarkers(DuelField *field)
{
    s32 row;
    s32 arrow;

    if (field->handRepeat > 0) {
        field->handRepeat--;
    }
    if (!Touch_HasContact()) {
        for (row = 0; row < 2; row++) {
            for (arrow = 0; arrow < 2; arrow++) {
                DuelField_DrawHandMarker(field, row, arrow, FALSE);
            }
        }
    }
}
#pragma optimize_for_size reset

// Both markers use the same two rows of tiles. The right pair is mirrored.
void DuelField_SetHandMarkers(DuelField *field, s32 row, BOOL enabled)
{
    u16 *map;
    s32 i;
    u16 tile;

    field->handMarkers[row] = enabled;
    map = G2_GetBG0ScrPtr() + MAP_WIDTH;
    map += (row == 0 ? 1 : 0) * (ROW_GAP * MAP_WIDTH) + MARKER_COLUMN;
    tile = MARKER_PALETTE | MARKER_TILE;
    if (enabled) {
        for (i = 0; i < 2; i++) {
            map[0] = tile;
            map[MARKER_GAP + 1] = tile | FLIP_X;
            tile++;
            map[1] = tile;
            map[MARKER_GAP] = tile | FLIP_X;
            tile++;
            map += MAP_WIDTH;
        }
    } else if (!enabled) {
        // The game tests the flag again before erasing both markers.
        for (i = 0; i < 2; i++) {
            map[0] = map[1] = map[MARKER_GAP] = map[MARKER_GAP + 1] = BLANK_TILE;
            map += MAP_WIDTH;
        }
    }
}
