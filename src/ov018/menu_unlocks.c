// Profile checks run on entering the main menu.
#pragma optimize_for_size off

#include "ov001/shop_packs.h"

#include "card.h"
#include "save.h"

#define CARD_LIST_MIN_PERCENT 80
#if CARD_LIST_MIN_PERCENT < 1 || CARD_LIST_MIN_PERCENT > 100
#error "Choose a Card List threshold from 1 to 100"
#endif

typedef struct {
    /* 0x0000 */ u8 unk_0000[0x2264];
    /* 0x2264 */ u8 packs[81][4];
    /* 0x23A8 */ u8 unk_23A8[0x2818 - 0x23A8];
    /* 0x2818 */ u32 singles[12];
    /* 0x2848 */ u32 pairs[5];
    /* 0x285C */ u8 unk_285C[0x28AC - 0x285C];
    /* 0x28AC */ u16 unlocks;
} MenuProfile;

#define MENU_PROFILE ((MenuProfile *)gSaveProfile)

s32 MainMenu_RegisterPacks(void *context)
{
    // Bit 0 announces boosters and bit 1 announces structure decks.
    s32 result = 0;
    u32 mask[3] = {0};
    s32 i;

    ShopPack_AddAvailable(mask, 0);
    for (i = 0; i < 81; i++) {
        if (ShopPack_RegisterNew(i + 1, 0, mask)) {
            result |= i + 1 >= 61 ? 2 : 1;
        }
    }
    return result;
}

// The five variables set independent groups of bits in the same profile field.
BOOL MainMenu_ApplyStoryUnlocks(void *context)
{
    MenuProfile *profile = MENU_PROFILE;
    BOOL changed = FALSE;
    u16 previous = profile->unlocks;
    u16 *unlocks = &profile->unlocks;

    if ((previous & 0x1) != 0x1 && Save_GetVariable(0x4E7F)) {
        *unlocks |= 0x1;
        changed = TRUE;
    }
    if ((previous & 0x42) != 0x42 && Save_GetVariable(0x4E80)) {
        *unlocks |= 0x42;
        changed = TRUE;
    }
    if ((previous & 0x4) != 0x4 && Save_GetVariable(0x4E81)) {
        *unlocks |= 0x4;
        changed = TRUE;
    }
    if ((previous & 0x20) != 0x20 && Save_GetVariable(0x4E82)) {
        *unlocks |= 0x20;
        changed = TRUE;
    }
    if ((previous & 0x380) != 0x380 && Save_GetVariable(0x4E83)) {
        *unlocks |= 0x380;
        changed = TRUE;
    }
    return changed;
}

// Each regular booster has an independent percentage and a one-time event flag.
BOOL MainMenu_UnlockCardLists(void *context)
{
    BOOL changed = FALSE;
    s32 i;

    for (i = 0; i < 81; i++) {
        if (i < CARD_PACK_ALL - 1 && MENU_PROFILE->packs[i][2] >= CARD_LIST_MIN_PERCENT && !Save_TestEventFlag(i)) {
            Save_SetEventFlag(i, TRUE);
            changed = TRUE;
        }
    }
    return changed;
}

// Both checks below cover two ranges of singles and the first 30 pairs.
BOOL MainMenu_HasDuelFlags(void *context)
{
    s32 i;

    for (i = 113; i <= 172; i++) {
        if (!(MENU_PROFILE->singles[i / 32] & (1u << (i % 32)))) {
            return FALSE;
        }
    }
    for (i = 213; i <= 232; i++) {
        if (!(MENU_PROFILE->singles[i / 32] & (1u << (i % 32)))) {
            return FALSE;
        }
    }
    for (i = 0; i < 30; i++) {
        if (!(MENU_PROFILE->pairs[i / 32] & (1u << (i % 32)))) {
            return FALSE;
        }
    }
    return TRUE;
}

// This check extends past the 113 single records used by profile startup.
typedef struct {
    /* 0x000 */ u8 unk_000[0x2E8];
    /* 0x2E8 */ DuelRecord singles[233];
    /* 0x68C */ u8 unk_68C[0x758 - 0x68C];
    /* 0x758 */ DuelRecord pairs[30];
} MenuRecords;

typedef struct {
    /* 0x000 */ u32 tag;
    /* 0x004 */ MenuRecords records;
} RecordProfile;

BOOL MainMenu_HasDuelResults(void *context)
{
    RecordProfile *profile = (RecordProfile *)gSaveProfile;
    MenuRecords *records = &profile->records;
    s32 i;

    for (i = 113; i <= 172; i++) {
        if (!records->singles[i].result) {
            return FALSE;
        }
    }
    for (i = 213; i <= 232; i++) {
        if (!records->singles[i].result) {
            return FALSE;
        }
    }
    for (i = 0; i < 30; i++) {
        if (!records->pairs[i].result) {
            return FALSE;
        }
    }
    return TRUE;
}
