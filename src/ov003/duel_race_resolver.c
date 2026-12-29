// Resolve the monster type from field sources and effects attached to this slot.
#pragma thumb on

#include "ov003/duel_field_race.h"

#include "card.h"
#include "card_lists.h"
#include "ov003/duel_field_order.h"
#include "ov003/duel_field_resolver.h"
#include "variables.h"

#define CID_DNA_SURGERY 0x1357
#define CID_SYMPHONIC_WARRIOR_PIAANO 0x246E

s32 func_ov003_021afbdc(s32 side, s32 zone);
BOOL func_ov003_021a14b4(s32 player, s32 slot, s32 cid, s32 side);

#define FIELD(s, z) gDuelState.players[(s) & 1].field[z]
#define ENABLED(s, z) (Duel_IsFieldEffectEnabled(s, z) && !((FIELD(s, z).flags >> 26) & 1))
#define NODE(i) data_ov003_0229d33c[i]

s32 Duel_ResolveFieldRace(s32 side, s32 zone, s32 mode)
{
    s32 order = 0;
    s32 cid = FIELD(side, zone).cid;
    BOOL base = mode == -3;
    s32 blockedSpells;
    s32 blockedTraps;
    s32 blockedMonsters;
    s32 player;
    s32 i;
    s32 index;
    s32 race;

    gDuelState.unk_3128++;
    blockedSpells = func_ov003_021af7a4(side, zone);
    blockedTraps = func_ov003_021afa20(side, zone);
    blockedMonsters = func_ov003_021afbdc(side, zone);
    gDuelState.unk_3128--;

    if (!cid) {
        return 0;
    }
    race = Card_GetRace(cid);
    if (zone >= 5) {
        return race;
    }
    if (!FIELD(side, zone).position) {
        return race;
    }
    if (Card_IsToken(cid)) {
        switch (cid) {
        case CID_OPTION_TOKEN: {
            s32 target = func_ov003_021a0df8(side, zone);

            if (target != 0xFFFF) {
                return Duel_ResolveFieldRace((u8)target, (u8)((u16)target >> 8), -1);
            }
            break;
        }
        case 0x0F47: // Clone Token
        case 0x0F49: // Mirage Token
        case 0x0F82: // Waltz Token
            index = FIELD(side, zone).effectHead;
            while (index) {
                DuelEffectNode *effect = &NODE(index);

                index = effect->next;
                if (effect->kind == 5 && effect->source == cid) {
                    race = (u8)(effect->value >> 8);
                    index = NODE(NODE(index).next).next;
                }
            }
            break;
        }
    }
    if (func_ov003_021a1c54(side, zone)) {
        DuelMonsterInfo stats = { 0 };

        func_ov003_021b3794(cid, &stats);
        race = stats.race;
    }
    if ((FIELD(side, zone).flags >> 21) & 1) {
        return race;
    }
    if (base) {
        return race;
    }

    // Field sources must be strictly newer than the current winner.
    for (player = 0; player < 2; player++) {
        for (i = 0; i <= 10; i++) {
            s32 source;

            if (!FIELD(player, i).position || FIELD(player, i).order <= order || mode == FIELD(player, i).order) {
                continue;
            }
            source = Duel_GetFieldCid(player, i);
            switch (source) {
            case 0x12A1: // Parasite Paracide
                if (i <= 4 && (blockedMonsters & (1 + (side != player))) <= 0 && ENABLED(player, i)
                    && func_ov003_021a14b4(player, i, 0x12A1, side)) {
                    order = FIELD(player, i).order;
                    race = CARD_RACE_INSECT;
                }
                break;
            case CID_DNA_SURGERY:
                if (i >= 5 && (blockedTraps & (1 + (side != player))) <= 0 && ENABLED(player, i)
                    && FIELD(player, i).effectValue) {
                    order = FIELD(player, i).order;
                    race = FIELD(player, i).effectValue;
                }
                break;
            case 0x1EB1: // Zombie World
                if (i == 10 && (blockedSpells & (1 + (side != player))) <= 0 && ENABLED(player, i)) {
                    order = FIELD(player, i).order;
                    race = CARD_RACE_ZOMBIE;
                }
                break;
            case 0x1F81: // Ivy Shackles
                if (i >= 5 && (blockedTraps & (1 + (side != player))) <= 0 && ENABLED(player, i)
                    && side != player && gDuelState.activeSide == player) {
                    order = FIELD(player, i).order;
                    race = CARD_RACE_PLANT;
                }
                break;
            }
        }
    }

    // Attached changes of kinds 1 through 4 can win a tie, even at order zero.
    index = FIELD(side, zone).effectHead;
    while (index) {
        DuelEffectNode *effect = &NODE(index);
        s32 source = effect->source;
        s32 owner = (u8)source;
        s32 slot = (u8)(source >> 8);

        index = effect->next;
        switch (effect->kind) {
        case 1:
        case 2:
        case 3:
        case 4:
            switch (source) {
            case 0x15AE: // D. Tribe
                if (effect->order >= order) {
                    order = effect->order;
                    goto dragon;
                }
                break;
            case 0x21EE: // Alien Brain
                if (effect->order >= order) {
                    order = effect->order;
                    goto reptile;
                }
                break;
            case CID_SYMPHONIC_WARRIOR_PIAANO:
                if (effect->order >= order) {
                    order = effect->order;
                    race = effect->value;
                    continue;
                }
                break;
            }
            break;
        case 10:
            if (!FIELD(owner, slot).cid || !ENABLED(owner, slot)
                || FIELD(owner, slot).order <= order || mode == FIELD(owner, slot).order) {
                break;
            }
            source = Duel_GetFieldCid(owner, slot);
            if (Card_IsTrap(source)) {
                if ((blockedTraps & (1 + (side != owner))) > 0) {
                    break;
                }
            } else if ((blockedSpells & (1 + (side != owner))) > 0) {
                break;
            }
            switch (source) {
            case 0x149F: // Dragonic Attack
                order = FIELD(owner, slot).order;
            dragon:
                race = CARD_RACE_DRAGON;
                break;
            case 0x21D2: // Reptilianne Rage
                order = FIELD(owner, slot).order;
            reptile:
                race = CARD_RACE_REPTILE;
                break;
            }
            break;
        }
    }

    // The mask reader uses bit 8 to suppress additional types.
    if (mode == -2) {
        return (u16)((u8)race | ((u8)(order != 0) << 8));
    }
    return race;
}
