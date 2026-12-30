#include "ov003/duel_field.h"

#define HAND_ZONE 11

extern struct {
    /* 0x0 */ s32 active;
} data_ov003_022952e4;

void func_ov003_0214f0c4(void);
void func_ov003_0216ea6c(DuelField *field);
void func_ov003_0216f678(DuelField *field);
void func_ov003_0216eb90(DuelField *field);
void func_ov003_0216f0bc(DuelField *field);
void func_ov003_0216fa00(DuelField *field);
void func_ov003_0216fb74(DuelField *field);

// Set up the sprite rotations and draw the field before updating the BG0 arrows.
#pragma optimize_for_size off
void DuelField_Draw(DuelField *field)
{
    s32 side;

    func_ov003_0214f0c4();
    func_ov003_0216ea6c(field);
    func_ov003_0216f678(field);
    if (data_ov003_022952e4.active) {
        field->unk_914 = 0;
    } else {
        func_ov003_0216eb90(field);
    }
    func_ov003_0216f0bc(field);
    func_ov003_0216fa00(field);
    func_ov003_0216fb74(field);

    for (side = 0; side < 2; side++) {
        if (DuelHand_GetSlotCount(&field->hands[side]) > DUEL_HAND_MARKER_MIN - 1 &&
            side == field->cursor.side && field->cursor.zone == HAND_ZONE) {
            if (field->handMarkers[DuelField_HandRow(side)] == FALSE) {
                DuelField_SetHandMarkers(field, DuelField_HandRow(side), TRUE);
            }
        } else if (field->handMarkers[DuelField_HandRow(side)] == TRUE) {
            DuelField_SetHandMarkers(field, DuelField_HandRow(side), FALSE);
        }
    }
}
#pragma optimize_for_size reset
