#include "ov003/duel_hand.h"

extern u8 data_ov003_022963f8[];
extern u8 data_ov003_022972d4[];

void DuelField_SetHandMarkers(void *field, s32 side, BOOL enabled);
void func_ov003_02189500(void *hud, s32 side, s32 kind, BOOL update);

BOOL DuelHand_IsVisible(DuelHand *hand, s32 index)
{
    if (index < hand->first) {
        return FALSE;
    }
    return index < hand->first + DUEL_HAND_VISIBLE;
}

BOOL DuelHand_ScrollTo(DuelHand *hand, s32 index)
{
    if (index < hand->first) {
        DuelHand_Refresh(hand, index, FALSE);
        return TRUE;
    }
    if (index < hand->first + DUEL_HAND_VISIBLE) {
        return FALSE;
    }
    DuelHand_Refresh(hand, index - (DUEL_HAND_VISIBLE - 1), FALSE);
    return TRUE;
}

DuelCardDisplay *DuelHand_GetCard(DuelHand *hand, s32 index)
{
    DuelHand_ScrollTo(hand, index);
    return &hand->cards[index - hand->first];
}

void DuelHand_Append(DuelHand *hand, const DuelCardDisplay *card)
{
    s32 index;
    DuelCardDisplay *dest;

    hand->count++;
    DuelHand_ScrollTo(hand, hand->count - 1);
    dest = &hand->cards[hand->count - 1 - hand->first];
    // The display fields are copied individually, then the sprite as a block.
    dest->active = card->active;
    dest->unk_01 = card->unk_01;
    dest->unk_02 = card->unk_02;
    dest->flip = card->flip;
    dest->unk_04 = card->unk_04;
    dest->movement = card->movement;
    dest->x = card->x;
    dest->y = card->y;
    dest->location = card->location;
    dest->cid = card->cid;
    dest->delay = card->delay;
    dest->unk_14 = card->unk_14;
    dest->sprite = card->sprite;
    index = hand->count - 1;
    hand->revealed[index / 32] &= ~(1u << (index & 31));
    if (hand->count >= DUEL_HAND_VISIBLE + 1) {
        DuelField_SetHandMarkers(data_ov003_022963f8, hand->side, TRUE);
    } else {
        DuelField_SetHandMarkers(data_ov003_022963f8, hand->side, FALSE);
    }
    func_ov003_02189500(data_ov003_022972d4, hand->side, 2, TRUE);
}

#pragma optimize_for_size off
void DuelHand_Remove(DuelHand *hand, s32 index)
{
    s32 i;

    // Each word shifts independently. Bit 0 never carries into the preceding word.
    for (i = 0; i < DUEL_HAND_MASK_WORDS; i++) {
        if (i == index / 32) {
            u32 below = (1u << (index & 31)) - 1;
            u32 value = hand->revealed[i];
            hand->revealed[i] = (value & below) | ((value >> 1) & ~below);
        } else if (i > index / 32) {
            hand->revealed[i] >>= 1;
        }
    }
    hand->count--;
    DuelHand_Refresh(hand, hand->first, FALSE);
    if (hand->count >= DUEL_HAND_VISIBLE + 1) {
        DuelField_SetHandMarkers(data_ov003_022963f8, hand->side, TRUE);
    } else {
        DuelField_SetHandMarkers(data_ov003_022963f8, hand->side, FALSE);
    }
    func_ov003_02189500(data_ov003_022972d4, hand->side, 2, TRUE);
}
#pragma optimize_for_size reset
