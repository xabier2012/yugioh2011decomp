// Horizontal hand scrolling. Both BG0 and touch coordinates use the same inset.
#include "ov003/duel_field.h"

#include "gx.h"
#include "touch.h"

#define MAP_WIDTH      32
#define MARKER_COLUMN  3
#define RIGHT_COLUMN   (MAP_WIDTH - 2 - MARKER_COLUMN)
#define ROW_GAP        22
#define MARKER_GAP     (RIGHT_COLUMN - MARKER_COLUMN)
#define MARKER_SIZE    16
#define MARKER_TILE    0x191
#define PRESSED_TILE   0x195
#define MARKER_PALETTE 0x9000
#define FLIP_X         0x400
#define BLANK_TILE     0x706F

// Field updates between moves while holding a hand arrow.
#define HAND_REPEAT_TICKS 2

#if HAND_REPEAT_TICKS < 2 || HAND_REPEAT_TICKS > 2147483647
#error "HAND_REPEAT_TICKS must fit in a signed word and be at least two"
#endif

extern struct {
    /* 0x0 */ u32 unk_0;
    /* 0x4 */ u32 flags;
} data_ov003_02299114;

HandMarkerPos gDuelHandMarkerPos[2][2] = {
    { { MARKER_COLUMN * 8, ROW_GAP * 8 }, { RIGHT_COLUMN * 8, ROW_GAP * 8 } },
    { { MARKER_COLUMN * 8, 0 }, { RIGHT_COLUMN * 8, 0 } }
};

// The right arrow writes each pair of tiles in reverse order.
static inline void WriteHandMarker(u16 *map, s32 arrow, u16 tile)
{
    s32 i;

    for (i = 0; i < 2; i++) {
        map[arrow] = tile | (arrow << 10);
        tile++;
        *(map + 1 - arrow) = tile | (arrow << 10);
        tile++;
        map += MAP_WIDTH;
    }
}

void DuelField_DrawHandMarker(DuelField *field, s32 row, s32 arrow, BOOL pressed)
{
    u16 *map;
    u16 tile;

    if (!field->handMarkers[row]) {
        return;
    }
    map = G2_GetBG0ScrPtr() + MAP_WIDTH;
    map += (row == 0 ? 1 : 0) * (ROW_GAP * MAP_WIDTH) + MARKER_COLUMN + arrow * MARKER_GAP;
    tile = (pressed ? PRESSED_TILE : MARKER_TILE) | MARKER_PALETTE | (arrow << 10);
    if (map[arrow] == tile) {
        return;
    }
    WriteHandMarker(map, arrow, tile);
}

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
        if (HAND_REPEAT_TICKS > 2 && field->handRepeat < 0) {
            // Ignore the release itself, then allow the next input.
            field->handRepeat = 1;
        }
        for (row = 0; row < 2; row++) {
            for (arrow = 0; arrow < 2; arrow++) {
                DuelField_DrawHandMarker(field, row, arrow, FALSE);
            }
        }
    } else if (HAND_REPEAT_TICKS > 2) {
        // The input handler stores 2 on a move and checks for that exact value.
        // On the next held sample, count up to zero to avoid reloading at 2.
        if (field->handRepeat == 1) {
            field->handRepeat = 1 - HAND_REPEAT_TICKS;
        } else if (field->handRepeat < 0) {
            field->handRepeat++;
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
