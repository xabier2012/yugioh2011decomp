// Pack eligibility, notifications and the rotating shop selection.
#pragma optimize_for_size off

#include "ov001/shop_packs.h"

#include "card.h"
#include "card_lists.h"
#include "duel_records.h"
#include "msl_rand.h"
#include "save.h"
#include "save_events.h"
#include "save_stats.h"
#include "variables.h"

// Pair IDs use the low halfword for the first participant.
#define PAIR(first, second) ((first) | ((u32)(second) << 16))

u32 gShopPack36Pairs[] = { PAIR(92, 91) };
u32 gShopPack35Pairs[] = { PAIR(45, 97) };
u32 gShopPack31Pairs[] = { PAIR(94, 95) };
u32 gShopPack37Pairs[] = { PAIR(56, 3), PAIR(106, 107) };
u32 gShopPack42Pairs[] = { PAIR(64, 66), PAIR(65, 67) };
u32 gShopPack30Pairs[] = { PAIR(70, 68), PAIR(71, 69) };
s32 gShopPack25Singles[] = { 58, 49 };
s32 gShopPack35Singles[] = { 45, 110, 97 };
s32 gShopPack20Singles[] = { 43, 79, 80 };
s32 gShopPack36Singles[] = { 91, 92, 93 };
s32 gShopPack31Singles[] = { 94, 95, 96 };
s32 gShopPack28Singles[] = { 86, 85, 78, 87, 84 };
s32 gShopPack38Singles[] = { 5, 109, 83, 81, 82 };
s32 gShopPack37Singles[] = { 3, 55, 56, 107, 106 };
s32 gShopPack42Singles[] = { 63, 64, 65, 66, 67 };
s32 gShopPack18Singles[] = { 13, 6, 2, 11, 10 };
s32 gShopPack12Singles[] = { 15, 59, 14, 31, 57, 8 };
s32 gShopPack46Singles[] = { 113, 114, 115, 116, 117, 118 };
s32 gShopPack30Singles[] = { 68, 69, 70, 71, 73, 74 };
s32 gShopPack8Singles[] = { 48, 102, 101, 98, 103, 99, 100 };
s32 gShopPack16Singles[] = { 21, 18, 36, 61, 35, 40, 44, 20, 41 };
s32 gShopPack40Singles[] = { 22, 23, 24, 25, 26, 27, 28, 29, 30 };

// Pack 46 also checks indices 113..118 beyond the startup loop's 113 entries.
typedef struct {
    /* 0x000 */ u8 unk_000[0x2EC];
    /* 0x2EC */ DuelRecord singles[119];
} ShopPackRecords;

#define PACK_RECORDS ((ShopPackRecords *)gSaveProfile)

BOOL ShopPack_CheckSingles(const s32 *indices, s32 count, s32 minimum)
{
    s32 i;

    for (i = 0; i < count; i++) {
        if (PACK_RECORDS->singles[indices[i]].result < minimum) {
            return FALSE;
        }
    }
    return TRUE;
}

BOOL ShopPack_CheckPairs(const u32 *pairs, s32 count, s32 minimum)
{
    s32 i;

    for (i = 0; i < count; i++) {
        s32 index = DuelRecords_FindPackedPair(pairs[i]);

        if (SAVE_PROFILE->pairRecords[index].result < minimum) {
            return FALSE;
        }
    }
    return TRUE;
}

BOOL ShopPack_HasSingleResult(s32 index)
{
    if (PACK_RECORDS->singles[index].result || PACK_RECORDS->singles[index].losses
        || PACK_RECORDS->singles[index].draws) {
        return TRUE;
    }
    return FALSE;
}

BOOL ShopPack_HasPairResult(s32 index)
{
    if (SAVE_PROFILE->pairRecords[index].result || SAVE_PROFILE->pairRecords[index].losses
        || SAVE_PROFILE->pairRecords[index].draws) {
        return TRUE;
    }
    return FALSE;
}

typedef struct {
    /* 0x0 */ u16 ready : 8;
    /* 0x0 */ u16 selected : 8;
} ShopPackStatus;

// This view includes the first three flag words before SaveProfile.flags.
typedef struct {
    /* 0x0000 */ u8 unk_0000[0x2264];
    /* 0x2264 */ u8 packs[81][4];
    /* 0x23A8 */ u8 unk_23A8[0x2814 - 0x23A8];
    /* 0x2814 */ ShopPackStatus status;
    /* 0x2816 */ u16 unk_2816;
    /* 0x2818 */ u32 singles[12];
    /* 0x2848 */ u32 pairs[5];
    /* 0x285C */ u8 unk_285C[0x3324 - 0x285C];
    /* 0x3324 */ u8 previous;
    /* 0x3325 */ u8 age;
} ShopPackFlags;

#define PACK_FLAGS ((ShopPackFlags *)gSaveProfile)
#define SHOP_PACK_6_MINIMUM 50

void ShopPack_AdvanceState(s32 pack)
{
    u32 *rows = (u32 *)gSaveProfile;
    u8 *state = (u8 *)&rows[pack - 1] + 0x2264;

    switch (*state) {
    case 0:
        *state = 4;
        if (pack > 4 && pack != 28 && pack != 29 && pack != 30) {
            PACK_FLAGS->packs[pack - 1][3] = 1;
        }
        break;
    case 1:
    case 2:
        break;
    case 4:
        *state = 3;
        break;
    case 3:
        *state = 2;
        break;
    }
}

BOOL ShopPack_RegisterNew(s32 pack, s32 unused, const u32 *mask)
{
    if (pack > 0) {
        s32 index = pack - 1;

        if ((mask[index / 32] & (1u << (index % 32))) && PACK_FLAGS->packs[index][0] == 0) {
            ShopPack_AdvanceState(pack);
            if (PACK_FLAGS->packs[index][3] == 1) {
                return TRUE;
            }
        }
    }
    return FALSE;
}

// Callers supply three words. Bits 60..80 belong to the rotating selection.
void ShopPack_AddAvailable(u32 *mask, s32 mode)
{
    s32 i;

    for (i = 0; i < CARD_PACK_ALL; i++) {
        switch (i + 1) {
        case 1:
        case 2:
        case 3:
        case 4:
            mask[i / 32] |= 1u << (i % 32);
            break;
        case 5:
            if (Save_GetVariable(0x4E40)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 6:
            if (Save_GetStat(STAT_REMAINDER) >= SHOP_PACK_6_MINIMUM) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 7:
            if (Save_GetVariable(0x4E41)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 8:
            if (ShopPack_CheckSingles(gShopPack8Singles, ARRAY_COUNT(gShopPack8Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 9:
            if (Save_GetVariable(0x4E42)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 10:
            if (Save_GetStat(STAT_REMAINDER) >= 100) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 11:
            if (Save_GetVariable(0x4E43)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 12:
            if (ShopPack_CheckSingles(gShopPack12Singles, ARRAY_COUNT(gShopPack12Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 13:
            if (Save_GetVariable(0x4E44)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 14:
            if (Save_GetStat(STAT_REMAINDER) >= 200) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 15:
            if (Save_GetVariable(0x4E45)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 16:
            if (ShopPack_CheckSingles(gShopPack16Singles, ARRAY_COUNT(gShopPack16Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 17:
            if (Save_GetVariable(0x4E46)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 18:
            if (ShopPack_CheckSingles(gShopPack18Singles, ARRAY_COUNT(gShopPack18Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 19:
            if (Save_GetVariable(0x4E47)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 20:
            if (ShopPack_CheckSingles(gShopPack20Singles, ARRAY_COUNT(gShopPack20Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 21:
            if (Save_GetVariable(0x4E48)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 22:
            if (Save_GetVariable(0x4E49)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 23:
            if (Save_GetVariable(0x4E4A)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 24:
            if (Save_GetVariable(0x4E4B)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 25:
            if (ShopPack_CheckSingles(gShopPack25Singles, ARRAY_COUNT(gShopPack25Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 26:
            if (Save_GetVariable(0x4E4C)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 27:
            if (Save_GetVariable(0x4E4D)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 28:
            if (ShopPack_CheckSingles(gShopPack28Singles, ARRAY_COUNT(gShopPack28Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 29:
            if (Save_GetVariable(0x4E4E)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 30:
            if (ShopPack_CheckSingles(gShopPack30Singles, ARRAY_COUNT(gShopPack30Singles), 3)
                && ShopPack_CheckPairs(gShopPack30Pairs, ARRAY_COUNT(gShopPack30Pairs), 3)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 31:
            if (ShopPack_CheckSingles(gShopPack31Singles, ARRAY_COUNT(gShopPack31Singles), 3)
                && ShopPack_CheckPairs(gShopPack31Pairs, ARRAY_COUNT(gShopPack31Pairs), 3)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 32:
        case 33:
        case 34:
            mask[i / 32] |= 1u << (i % 32);
            break;
        case 35:
            if (ShopPack_CheckSingles(gShopPack35Singles, ARRAY_COUNT(gShopPack35Singles), 3)
                && ShopPack_CheckPairs(gShopPack35Pairs, ARRAY_COUNT(gShopPack35Pairs), 3)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 36:
            if (ShopPack_CheckSingles(gShopPack36Singles, ARRAY_COUNT(gShopPack36Singles), 3)
                && ShopPack_CheckPairs(gShopPack36Pairs, ARRAY_COUNT(gShopPack36Pairs), 3)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 37:
            if (ShopPack_CheckSingles(gShopPack37Singles, ARRAY_COUNT(gShopPack37Singles), 3)
                && ShopPack_CheckPairs(gShopPack37Pairs, ARRAY_COUNT(gShopPack37Pairs), 3)
                && Save_GetVariable(0x27E0)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 38:
            if (ShopPack_CheckSingles(gShopPack38Singles, ARRAY_COUNT(gShopPack38Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        // Unlike the minimum checks, a loss or a draw also counts here.
        case 39:
        {
            BOOL singles = TRUE;
            BOOL pairs;
            s32 j;

            for (j = 0; j < 113; j++) {
                if (j != 0 && j != 1 && j != 72 && j != 111 && !ShopPack_HasSingleResult(j)) {
                    singles = FALSE;
                    break;
                }
            }
            pairs = TRUE;
            for (j = 0; j < 19; j++) {
                if (!ShopPack_HasPairResult(j + 30)) {
                    pairs = FALSE;
                    break;
                }
            }
            if (singles && pairs) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        }
        case 40:
            if (ShopPack_CheckSingles(gShopPack40Singles, ARRAY_COUNT(gShopPack40Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 41:
            if (Save_GetVariable(0x4E55)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 42:
            if (ShopPack_CheckSingles(gShopPack42Singles, ARRAY_COUNT(gShopPack42Singles), 3)
                && ShopPack_CheckPairs(gShopPack42Pairs, ARRAY_COUNT(gShopPack42Pairs), 3)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 43:
            if (Save_GetVariable(0x4E4F)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 44:
            if (Save_GetVariable(0x4E50)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 45:
            if (Save_GetVariable(0x4E51)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 46:
            if (ShopPack_CheckSingles(gShopPack46Singles, ARRAY_COUNT(gShopPack46Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 47:
        {
            s32 count, j;

            count = 0;
            for (j = 113; j < 173; j++) {
                if (PACK_FLAGS->singles[j / 32] & (1u << (j % 32))) {
                    count++;
                }
            }
            if (count >= 36) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        }
        case 48:
        {
            s32 count, j;

            count = 0;
            for (j = 113; j < 173; j++) {
                if (PACK_FLAGS->singles[j / 32] & (1u << (j % 32))) {
                    count++;
                }
            }
            if (count >= 48) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        }
        case 49:
        {
            s32 count, j;

            count = 0;
            for (j = 0; j < 20; j++) {
                if (PACK_FLAGS->pairs[j / 32] & (1u << (j % 32))) {
                    count++;
                }
            }
            if (count >= 7) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        }
        case 50:
        {
            s32 count, j;

            count = 0;
            for (j = 0; j < 20; j++) {
                if (PACK_FLAGS->pairs[j / 32] & (1u << (j % 32))) {
                    count++;
                }
            }
            if (count >= 12) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        }
        case 51:
        {
            s32 count, j;

            count = 0;
            for (j = 0; j < 20; j++) {
                if (PACK_FLAGS->pairs[j / 32] & (1u << (j % 32))) {
                    count++;
                }
            }
            if (count >= 16) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        }
        case 52:
        {
            s32 count, j;

            count = 0;
            for (j = 213; j < 233; j++) {
                if (PACK_FLAGS->singles[j / 32] & (1u << (j % 32))) {
                    count++;
                }
            }
            if (count >= 12) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        }
        case 53:
        {
            s32 count, j;

            count = 0;
            for (j = 213; j < 233; j++) {
                if (PACK_FLAGS->singles[j / 32] & (1u << (j % 32))) {
                    count++;
                }
            }
            if (count >= 16) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        }
        case 54:
        {
            s32 count, j;

            count = 0;
            for (j = 20; j < 30; j++) {
                if (PACK_FLAGS->pairs[j / 32] & (1u << (j % 32))) {
                    count++;
                }
            }
            if (count >= 8) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        }
        case 55:
        {
            s32 count, j;

            count = 0;
            for (j = 20; j < 30; j++) {
                if (PACK_FLAGS->pairs[j / 32] & (1u << (j % 32))) {
                    count++;
                }
            }
            if (count >= 9) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        }
        // Combine the higher thresholds of the four flag ranges with the story flag.
        case 56:
        {
            BOOL milestone = FALSE;
            BOOL earlySingles = FALSE;
            BOOL earlyPairs = FALSE;
            BOOL lateSingles = FALSE;
            BOOL latePairs = FALSE;
            s32 count, j;

            if (Save_GetVariable(0x27E0)) {
                milestone = TRUE;
            }
            count = 0;
            for (j = 113; j < 173; j++) {
                if (PACK_FLAGS->singles[j / 32] & (1u << (j % 32))) {
                    count++;
                }
            }
            if (count >= 48) {
                earlySingles = TRUE;
            }
            count = 0;
            for (j = 0; j < 20; j++) {
                if (PACK_FLAGS->pairs[j / 32] & (1u << (j % 32))) {
                    count++;
                }
            }
            if (count >= 16) {
                earlyPairs = TRUE;
            }
            count = 0;
            for (j = 213; j < 233; j++) {
                if (PACK_FLAGS->singles[j / 32] & (1u << (j % 32))) {
                    count++;
                }
            }
            if (count >= 16) {
                lateSingles = TRUE;
            }
            count = 0;
            for (j = 20; j < 30; j++) {
                if (PACK_FLAGS->pairs[j / 32] & (1u << (j % 32))) {
                    count++;
                }
            }
            if (count >= 9) {
                latePairs = TRUE;
            }
            if (milestone && earlySingles && earlyPairs && lateSingles && latePairs) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        }
        case 57:
            if (Save_GetVariable(0x4E52)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 58:
            if (Save_GetVariable(0x4E53)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        case 59:
            if (Save_GetVariable(0x4E54)) {
                mask[i / 32] |= 1u << (i % 32);
                SaveEvent_TryAppend(127 + i);
            }
            break;
        // The extra bit also requires a nonzero byte for each of the 59 packs.
        case 60:
            if (mode == 0) {
                s32 total;
                BOOL missing = FALSE;
                s32 owned;
                s32 j, count;

                total = 0;
                owned = 0;
                for (j = 0; j < 59; j++) {
                    if (PACK_FLAGS->packs[j][0] == 0) {
                        missing = TRUE;
                    }
                }
                for (j = 1; j < CARD_RECORD_COUNT; j++) {
                    s32 cid = Card_GetCid(j);

                    if (cid == CID_OBELISK_THE_TORMENTOR || cid == CID_SLIFER_THE_SKY_DRAGON
                        || cid == CID_THE_WINGED_DRAGON_OF_RA || cid == CID_SPEED_WORLD_2
                        || cid == CID_SPEED_WORLD || cid == CID_BLUE_EYES_WHITE_DRAGON_ART4
                        || cid == CID_SUMMONED_SKULL_ART3 || cid == CID_DARK_MAGICIAN_ART4
                        || cid == CID_RED_EYES_B_DRAGON_ART4 || cid == CID_BUSTER_BLADER_ART1
                        || cid == CID_OBELISK_THE_TORMENTOR_ART1 || cid == CID_THE_WINGED_DRAGON_OF_RA_ART1
                        || cid == CID_SHIBA_WARRIOR_TARO || Card_IsToken(cid)) {
                        continue;
                    }
                    if (Card_WasAcquired(cid)) {
                        owned++;
                    }
                    total++;
                }
                count = owned * 100 / total;
                if (missing) {
                    count = 0;
                }
                if (count >= 95) {
                    mask[i / 32] |= 1u << (i % 32);
                    SaveEvent_TryAppend(127 + i);
                }
            }
            break;
        }
    }

    {
        // A negative entry makes the slot eligible without a profile flag.
        s32 flags[] = {
            -1, -1, -1, 0x4E59, 0x4E5A, 0x4E5B, 0x4E5C, 0x4E5D, 0x4E5E, 0x4E5F,
            0x4E60, 0x4E61, 0x4E62, 0x4E63, 0x4E64, 0x4E65, 0x4E66, 0x4E67, 0x4E69, 0x4E6A, -1,
        };
        s32 candidates[21];
        BOOL refresh = FALSE;
        s32 count = 0;
        s32 j;
        ShopPackStatus *selection;
        u8 *age, *previous;

        for (j = 0; j < 21; j++) {
            candidates[j] = -1;
        }
        for (j = 0; j < 21; j++) {
            if (PACK_FLAGS->packs[60 + j][0] == 1) {
                continue;
            }
            if (flags[j] < 0) {
                candidates[count++] = j;
            } else if (Save_GetVariable(flags[j])) {
                candidates[count++] = j;
            }
        }
        age = &PACK_FLAGS->age;
        if (*age >= 10) {
            refresh = TRUE;
        }
        previous = &PACK_FLAGS->previous;
        if (*previous == 0) {
            refresh = TRUE;
        }
        if (count > 0) {
            s32 index;

            if (refresh == TRUE) {
                srand(gGameState.unk_38);
                selection = &PACK_FLAGS->status;
                PACK_FLAGS->status.selected = candidates[rand() % count] + 1;
                index = selection->selected + 59;
                mask[index / 32] |= 1u << (index % 32);
                *age = 0;
                *previous = selection->selected;
            } else {
                selection = &PACK_FLAGS->status;
                PACK_FLAGS->status.selected = *previous;
                index = selection->selected + 59;
                mask[index / 32] |= 1u << (index % 32);
            }
            SaveEvent_TryAppend(185 + selection->selected);
        }
        PACK_FLAGS->status.ready = 1;
    }
}
