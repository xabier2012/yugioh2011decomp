// Visibility of the whole hand and of individual card instances.
#pragma thumb on

#include "ov003/duel_hand_visibility.h"

#include "card.h"
#include "functions.h"
#include "ov003/duel_field_resolver.h"
#include "variables.h"

extern s32 Duel_CountMonstersWithAttribute(s32 side, s32 attribute);

#define CLEAR_WORLD 0x215B
#define CLEAR_VICE_DRAGON 0x215A
#define THE_EYE_OF_TRUTH 0x137B
#define BOTH_HANDS_REVEAL_CID 0x1340 // Ceremonial Bell
#define MIND_ON_AIR 0x17E7
#define THOUSAND_EYES_JELLYFISH 0x1CA6
#define RESPECT_PLAY 0x135E
#define GOLDEN_LADYBUG 0x1DB9
#define HAND_REVEAL_EFFECT 0x0FE0
#define HAND_ZONE 11
#define HAND_REVEAL_BIT 1

BOOL Duel_IsHandRevealed(s32 side)
{
    return (gDuelState.players[side & 1].field[HAND_ZONE].flags >> HAND_REVEAL_BIT) & 1;
}

// The whole-hand flag takes precedence even for an index beyond the end.
BOOL Duel_IsHandCardRevealed(s32 side, u32 index)
{
    if ((gDuelState.players[side & 1].field[HAND_ZONE].flags >> HAND_REVEAL_BIT) & 1) {
        return TRUE;
    }
    if (index < gDuelState.players[side & 1].handCount) {
        DuelHandEntry *card = &gDuelState.players[side & 1].hand[index];
        s32 instance = card->instanceLow + (card->instanceHigh << 1);

        if (Duel_HasSlotEffectValue(side, HAND_ZONE, HAND_REVEAL_EFFECT, instance)) {
            return TRUE;
        }
        if (Duel_HasSlotEffectValue(side, HAND_ZONE, GOLDEN_LADYBUG, instance)) {
            return TRUE;
        }
    }
    return FALSE;
}

// Evaluate continuous effects independently of the current reveal flag.
BOOL Duel_ShouldRevealHand(s32 side)
{
    if (Duel_CountActiveCopiesOnBothFields(CLEAR_WORLD) && Duel_CountMonstersWithAttribute(side, CARD_ATTRIBUTE_LIGHT) &&
        !Duel_CountActiveFieldCopies(side, CLEAR_VICE_DRAGON, -1)) {
        return TRUE;
    }
    if (Duel_CountActiveFieldCopies(1 - side, THE_EYE_OF_TRUTH, -1)) {
        return TRUE;
    }
    if (Duel_CountActiveCopiesOnBothFields(BOTH_HANDS_REVEAL_CID)) {
        return TRUE;
    }
    if (Duel_CountActiveFieldCopies(1 - side, MIND_ON_AIR, -1)) {
        return TRUE;
    }
    if (Duel_CountActiveFieldCopies(1 - side, THOUSAND_EYES_JELLYFISH, -1)) {
        return TRUE;
    }
    if (side == gDuelState.activeSide && Duel_CountActiveCopiesOnBothFields(RESPECT_PLAY)) {
        return TRUE;
    }
    return FALSE;
}
