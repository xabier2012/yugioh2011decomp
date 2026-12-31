// Pack availability for story command 0xB00. Other menus have separate checks.
#pragma optimize_for_size off

#include "ov031/story_packs.h"

#include "card.h"
#include "card_lists.h"
#include "save_stats.h"
#include "duel_records.h"
#include "save.h"

// Pair IDs use the low halfword for the first participant.
#define PAIR(first, second) ((first) | ((u32)(second) << 16))

u32 gStoryPack35Pairs[] = { PAIR(45, 97) };
u32 gStoryPack31Pairs[] = { PAIR(94, 95) };
u32 gStoryPack36Pairs[] = { PAIR(92, 91) };
u32 gStoryPack37Pairs[] = { PAIR(56, 3), PAIR(106, 107) };
s32 gStoryPack25Singles[] = { 58, 49 };
u32 gStoryPack42Pairs[] = { PAIR(64, 66), PAIR(65, 67) };
u32 gStoryPack30Pairs[] = { PAIR(70, 68), PAIR(71, 69) };
s32 gStoryPack20Singles[] = { 43, 79, 80 };
s32 gStoryPack31Singles[] = { 94, 95, 96 };
s32 gStoryPack36Singles[] = { 91, 92, 93 };
s32 gStoryPack35Singles[] = { 45, 110, 97 };
s32 gStoryPack42Singles[] = { 63, 64, 65, 66, 67 };
s32 gStoryPack38Singles[] = { 5, 109, 83, 81, 82 };
s32 gStoryPack18Singles[] = { 13, 6, 2, 11, 10 };
s32 gStoryPack28Singles[] = { 86, 85, 78, 87, 84 };
s32 gStoryPack37Singles[] = { 3, 55, 56, 107, 106 };
s32 gStoryPack30Singles[] = { 68, 69, 70, 71, 73, 74 };
s32 gStoryPack46Singles[] = { 113, 114, 115, 116, 117, 118 };
s32 gStoryPack12Singles[] = { 15, 59, 14, 31, 57, 8 };
s32 gStoryPack8Singles[] = { 48, 102, 101, 98, 103, 99, 100 };
s32 gStoryPack16Singles[] = { 21, 18, 36, 61, 35, 40, 44, 20, 41 };
s32 gStoryPack40Singles[] = { 22, 23, 24, 25, 26, 27, 28, 29, 30 };

// Pack 46 also checks indices 113..118 beyond the startup loop's 113 entries.
typedef struct {
    /* 0x000 */ u8 unk_000[0x2EC];
    /* 0x2EC */ DuelRecord singles[119];
} StoryPackRecords;

#define PACK_RECORDS ((StoryPackRecords *)gSaveProfile)

BOOL StoryPack_CheckSingles(const s32 *indices, s32 count, s32 minimum)
{
    s32 i;

    for (i = 0; i < count; i++) {
        if (PACK_RECORDS->singles[indices[i]].result < minimum) {
            return FALSE;
        }
    }
    return TRUE;
}

BOOL StoryPack_CheckPairs(const u32 *pairs, s32 count, s32 minimum)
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

BOOL StoryPack_HasSingleResult(s32 index)
{
    if (PACK_RECORDS->singles[index].result || PACK_RECORDS->singles[index].losses
        || PACK_RECORDS->singles[index].draws) {
        return TRUE;
    }
    return FALSE;
}

BOOL StoryPack_HasPairResult(s32 index)
{
    if (SAVE_PROFILE->pairRecords[index].result || SAVE_PROFILE->pairRecords[index].losses
        || SAVE_PROFILE->pairRecords[index].draws) {
        return TRUE;
    }
    return FALSE;
}

// This view includes the first three flag words before SaveProfile.flags.
typedef struct {
    /* 0x0000 */ u8 unk_0000[0x2264];
    /* 0x2264 */ u8 packs[59][4];
    /* 0x2350 */ u8 unk_2350[0x2818 - 0x2350];
    /* 0x2818 */ u32 singles[12];
    /* 0x2848 */ u32 pairs[5];
} StoryPackFlags;

#define PACK_FLAGS ((StoryPackFlags *)gSaveProfile)
#define STORY_PACK_6_MINIMUM 50

// Accumulate bits without clearing the caller's mask. The story draw uses bits 0..58.
void StoryPack_AddAvailable(u32 *mask, s32 mode)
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
            }
            break;
        case 6:
            if (Save_GetStat(STAT_REMAINDER) >= STORY_PACK_6_MINIMUM) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 7:
            if (Save_GetVariable(0x4E41)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 8:
            if (StoryPack_CheckSingles(gStoryPack8Singles, ARRAY_COUNT(gStoryPack8Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 9:
            if (Save_GetVariable(0x4E42)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 10:
            if (Save_GetStat(STAT_REMAINDER) >= 100) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 11:
            if (Save_GetVariable(0x4E43)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 12:
            if (StoryPack_CheckSingles(gStoryPack12Singles, ARRAY_COUNT(gStoryPack12Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 13:
            if (Save_GetVariable(0x4E44)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 14:
            if (Save_GetStat(STAT_REMAINDER) >= 200) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 15:
            if (Save_GetVariable(0x4E45)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 16:
            if (StoryPack_CheckSingles(gStoryPack16Singles, ARRAY_COUNT(gStoryPack16Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 17:
            if (Save_GetVariable(0x4E46)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 18:
            if (StoryPack_CheckSingles(gStoryPack18Singles, ARRAY_COUNT(gStoryPack18Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 19:
            if (Save_GetVariable(0x4E47)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 20:
            if (StoryPack_CheckSingles(gStoryPack20Singles, ARRAY_COUNT(gStoryPack20Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 21:
            if (Save_GetVariable(0x4E48)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 22:
            if (Save_GetVariable(0x4E49)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 23:
            if (Save_GetVariable(0x4E4A)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 24:
            if (Save_GetVariable(0x4E4B)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 25:
            if (StoryPack_CheckSingles(gStoryPack25Singles, ARRAY_COUNT(gStoryPack25Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 26:
            if (Save_GetVariable(0x4E4C)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 27:
            if (Save_GetVariable(0x4E4D)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 28:
            if (StoryPack_CheckSingles(gStoryPack28Singles, ARRAY_COUNT(gStoryPack28Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 29:
            if (Save_GetVariable(0x4E4E)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 30:
            if (StoryPack_CheckSingles(gStoryPack30Singles, ARRAY_COUNT(gStoryPack30Singles), 3)
                && StoryPack_CheckPairs(gStoryPack30Pairs, ARRAY_COUNT(gStoryPack30Pairs), 3)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 31:
            if (StoryPack_CheckSingles(gStoryPack31Singles, ARRAY_COUNT(gStoryPack31Singles), 3)
                && StoryPack_CheckPairs(gStoryPack31Pairs, ARRAY_COUNT(gStoryPack31Pairs), 3)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 32:
        case 33:
        case 34:
            mask[i / 32] |= 1u << (i % 32);
            break;
        case 35:
            if (StoryPack_CheckSingles(gStoryPack35Singles, ARRAY_COUNT(gStoryPack35Singles), 3)
                && StoryPack_CheckPairs(gStoryPack35Pairs, ARRAY_COUNT(gStoryPack35Pairs), 3)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 36:
            if (StoryPack_CheckSingles(gStoryPack36Singles, ARRAY_COUNT(gStoryPack36Singles), 3)
                && StoryPack_CheckPairs(gStoryPack36Pairs, ARRAY_COUNT(gStoryPack36Pairs), 3)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 37:
            if (StoryPack_CheckSingles(gStoryPack37Singles, ARRAY_COUNT(gStoryPack37Singles), 3)
                && StoryPack_CheckPairs(gStoryPack37Pairs, ARRAY_COUNT(gStoryPack37Pairs), 3)
                && Save_GetVariable(0x27E0)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 38:
            if (StoryPack_CheckSingles(gStoryPack38Singles, ARRAY_COUNT(gStoryPack38Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        // Unlike the minimum checks, a loss or a draw also counts here.
        case 39:
        {
            BOOL singles = TRUE;
            BOOL pairs;
            s32 j;

            for (j = 0; j < 113; j++) {
                if (j != 0 && j != 1 && j != 72 && j != 111 && !StoryPack_HasSingleResult(j)) {
                    singles = FALSE;
                    break;
                }
            }
            pairs = TRUE;
            for (j = 0; j < 19; j++) {
                if (!StoryPack_HasPairResult(j + 30)) {
                    pairs = FALSE;
                    break;
                }
            }
            if (singles && pairs) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        }
        case 40:
            if (StoryPack_CheckSingles(gStoryPack40Singles, ARRAY_COUNT(gStoryPack40Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 41:
            if (Save_GetVariable(0x4E55)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 42:
            if (StoryPack_CheckSingles(gStoryPack42Singles, ARRAY_COUNT(gStoryPack42Singles), 3)
                && StoryPack_CheckPairs(gStoryPack42Pairs, ARRAY_COUNT(gStoryPack42Pairs), 3)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 43:
            if (Save_GetVariable(0x4E4F)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 44:
            if (Save_GetVariable(0x4E50)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 45:
            if (Save_GetVariable(0x4E51)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 46:
            if (StoryPack_CheckSingles(gStoryPack46Singles, ARRAY_COUNT(gStoryPack46Singles), 3)) {
                mask[i / 32] |= 1u << (i % 32);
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
            }
            break;
        }
        case 57:
            if (Save_GetVariable(0x4E52)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 58:
            if (Save_GetVariable(0x4E53)) {
                mask[i / 32] |= 1u << (i % 32);
            }
            break;
        case 59:
            if (Save_GetVariable(0x4E54)) {
                mask[i / 32] |= 1u << (i % 32);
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
                }
            }
            break;
        }
    }
}
