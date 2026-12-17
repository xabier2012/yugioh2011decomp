// Overlay 3 counts cards with the same name as the target for the current mode 5 index.
#pragma thumb on

#include "duel_target.h"
#include "card.h"

s32 Duel_GetMode5TargetCid(s32 index) {
    switch (index) {
    case 0:
        return CID_MASTER_OF_OZ;
    case 1:
        return CID_OCEAN_DRAGON_LORD_NEO_DAEDALUS;
    case 2:
        return CID_EXXOD_MASTER_OF_THE_GUARD;
    case 3:
        return CID_VWXYZ_DRAGON_CATAPULT_CANNON;
    case 4:
        return CID_VENNOMINAGA_THE_DEITY_OF_POISONOUS_SNAKES;
    case 5:
        return CID_RAINBOW_DRAGON;
    case 6:
        return CID_EXODIUS_THE_ULTIMATE_FORBIDDEN_LORD;
    case 7:
        return CID_ELEMENTAL_HERO_CHAOS_NEOS;
    case 8:
        return CID_ARMITYLE_THE_CHAOS_PHANTOM;
    case 9:
        return CID_BLUE_EYES_WHITE_DRAGON;
    case 35:
        return CID_FUH_RIN_KA_ZAN;
    case 37:
        return CID_FIVE_HEADED_DRAGON;
    case 42:
        return CID_ELEMENTAL_HERO_TEMPEST;
    case 43:
        return CID_VICTORY_DRAGON;
    case 53:
        return CID_URIA_LORD_OF_SEARING_FLAMES;
    case 54:
        return CID_HAMON_LORD_OF_STRIKING_THUNDER;
    case 55:
        return CID_RAVIEL_LORD_OF_PHANTASMS;
    case 56:
        return CID_ELEMENTAL_HERO_ELECTRUM;
    case 68:
        return CID_ELEMENTAL_BURST;
    case 69:
        return CID_THE_LAW_OF_THE_NORMAL;
    case 45:
        return CID_THE_WICKED_DREADROOT;
    case 46:
        return CID_CYBERDARK_DRAGON;
    case 60:
        return CID_MEGA_TON_MAGICAL_CANNON;
    default:
        return 0;
    }
}
