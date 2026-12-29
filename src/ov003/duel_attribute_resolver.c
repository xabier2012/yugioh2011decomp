// Resolve the effective attribute and the order of the field source.
#pragma thumb on

#include "ov003/duel_field_attribute.h"

#include "card.h"
#include "card_archetype.h"
#include "card_lists.h"
#include "ov003/duel_field_order.h"
#include "variables.h"

#define CID_DNA_TRANSPLANT 0x171F

typedef struct {
    /* 0x00 */ u16 source; // CID or packed side and zone, depending on kind.
    /* 0x02 */ u16 kind : 4;
    /* 0x02 */ u16 unk_02 : 12;
    /* 0x04 */ u16 value;
    /* 0x06 */ u16 order;
    /* 0x08 */ u16 next;
} DuelAttributeEffect; // size 0xA

typedef struct {
    u8 unk_00[6];
    s16 attribute;
    u8 unk_08[0x1C];
} DuelAttributeInfo;

extern DuelAttributeEffect data_ov003_0229d33c[];

s32 func_ov003_021af7a4(s32 side, s32 zone);
s32 func_ov003_021afa20(s32 side, s32 zone);
s32 func_ov003_021a0df8(s32 side, s32 zone);
BOOL func_ov003_021a1c54(s32 side, s32 zone);
void func_ov003_021b3794(s32 cid, DuelAttributeInfo *info);
s32 func_ov003_021a3320(s32 side, s32 zone);

#define FIELD(s, z) gDuelState.players[(s) & 1].field[z]
#define NODE(i) data_ov003_0229d33c[i]

s32 Duel_ResolveFieldAttribute(s32 side, s32 zone, s32 *order)
{
    s32 cid;
    s32 attribute;
    s32 bestOrder = 0;
    s32 blockedSpells, blockedTraps;
    BOOL base;
    s32 owner;
    s32 slot;
    s32 index;

    cid = FIELD(side, zone).cid;
    base = FALSE;
    gDuelState.unk_3128++;
    blockedSpells = func_ov003_021af7a4(side, zone);
    blockedTraps = func_ov003_021afa20(side, zone);
    gDuelState.unk_3128--;

    if (order == (s32 *)1) {
        order = NULL;
        base = TRUE;
    }
    if (order) {
        *order = 0;
    }
    if (!cid) {
        return 0;
    }
    attribute = Card_GetAttribute(cid);
    if (zone >= 5) {
        return attribute;
    }
    if (!FIELD(side, zone).position) {
        return attribute;
    }
    if (Card_IsToken(cid)) {
        switch (cid) {
        case CID_OPTION_TOKEN: {
            s32 source = func_ov003_021a0df8(side, zone);

            if (source != 0xFFFF) {
                return Duel_ResolveFieldAttribute(source & 0xFF, ((u16)source >> 8) & 0xFF, NULL);
            }
            break;
        }
        case 0xF47: // Clone Token
        case 0xF49: // Mirage Token
        case 0xF82: // Waltz Token
            index = FIELD(side, zone).effectHead;
            while (index) {
                DuelAttributeEffect *effect = &NODE(index);

                index = effect->next;
                if (effect->kind == 5 && effect->source == cid) {
                    attribute = (u8)(effect->value & 0xF);
                    index = NODE(NODE(index).next).next;
                }
            }
            break;
        }
    }

    if (func_ov003_021a1c54(side, zone)) {
        DuelAttributeInfo info = { 0 };

        func_ov003_021b3794(cid, &info);
        attribute = info.attribute;
    }
    if ((FIELD(side, zone).flags >> 21) & 1) {
        return attribute;
    }
    if (base) {
        return attribute;
    }
    if (!((FIELD(side, zone).flags >> 6) & 1) && attribute == CARD_ATTRIBUTE_DARK
        && Archetype_IsClear(Duel_GetFieldCid(side, zone)) && Duel_GetFieldCid(side, zone) != 0x215A) { // Clear Vice Dragon
        attribute = 0;
    }

    // Bit 0 covers the monster's side, bit 1 the opponent's. Equal orders keep the first source.
    for (owner = 0; owner < 2; owner++) {
        for (slot = 5; slot <= 10; slot++) {
            if (!FIELD(owner, slot).cid || !Duel_IsFieldEffectEnabled(owner, slot)
                || ((FIELD(owner, slot).flags >> 26) & 1) || FIELD(owner, slot).order <= bestOrder) {
                continue;
            }
            if ((blockedTraps & ((side != owner) + 1)) <= 0 && Duel_GetFieldCid(owner, slot) == CID_DNA_TRANSPLANT
                && FIELD(owner, slot).effectValue) {
                bestOrder = FIELD(owner, slot).order;
                attribute = FIELD(owner, slot).effectValue;
            }
            // CID 0xEAD has no card record in BYYP.
            if ((blockedSpells & ((side != owner) + 1)) <= 0 && Duel_GetFieldCid(owner, slot) == 0xEAD
                && Archetype_IsCrystalBeast(func_ov003_021a3320(side, zone))) {
                bestOrder = FIELD(owner, slot).order;
                attribute = CARD_ATTRIBUTE_DARK;
            }
        }
    }

    // Attached changes can tie the field order without replacing the order reported to the caller.
    index = FIELD(side, zone).effectHead;
    while (index) {
        DuelAttributeEffect *effect = &NODE(index);
        s32 source = effect->source;
        s32 player = source & 0xFF;
        s32 target = (source >> 8) & 0xFF;
        s32 card;
        s32 nextAttribute;

        index = effect->next;
        switch (effect->kind) {
        case 2:
        case 3:
            switch (source) {
            case 0x183B: // Homunculus the Alchemic Being
                if (effect->order < bestOrder) {
                    continue;
                }
                nextAttribute = FIELD(side, zone).effectValue;
                goto applyAttribute;
            case 0x1F5B: // Scanner
                if (effect->order < bestOrder) {
                    continue;
                }
                attribute = (u8)(NODE(index).value & 0xF);
                index = NODE(NODE(index).next).next;
                index = NODE(index).next;
                continue;
            case 0x2167: // Genex Ally Changer
            case 0x2204: // Genex Ally Chemistrer
            case 0x246D: // Symphonic Warrior Drumss
                if (effect->order < bestOrder) {
                    continue;
                }
                nextAttribute = effect->value;
                goto applyAttribute;
            default:
                continue;
            }
        case 7:
        case 10:
            if (!FIELD(player, target).cid || !Duel_IsFieldEffectEnabled(player, target)
                || ((FIELD(player, target).flags >> 26) & 1)) {
                continue;
            }
            card = Duel_GetFieldCid(player, target);
            if (Card_IsTrap(card)) {
                if ((blockedTraps & ((side != player) + 1)) > 0) {
                    continue;
                }
            } else if ((blockedSpells & ((side != player) + 1)) > 0) {
                continue;
            }
            switch (card) {
            case 0x145B: // Scroll of Bewitchment
                if (FIELD(player, target).order <= bestOrder || !FIELD(player, target).effectValue) {
                    continue;
                }
                bestOrder = FIELD(player, target).order;
                nextAttribute = FIELD(player, target).effectValue;
            applyAttribute:
                attribute = nextAttribute;
                break;
            case 0xEC8: // No card record in BYYP
                if (effect->value) {
                    bestOrder = FIELD(player, target).order;
                    attribute = effect->value;
                }
                continue;
            default:
                continue;
            }
            break;
        default:
            continue;
        }
    }
    if (order) {
        *order = bestOrder;
    }
    return attribute;
}
