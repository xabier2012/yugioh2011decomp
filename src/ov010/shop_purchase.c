// Write booster counters and purchase state to the active profile.
#pragma optimize_for_size off

#include "ov010/shop_list.h"

#include "card.h"
#include "save.h"

#define SHOP_SAVE_COUNTERS_BY_PACK FALSE

// Index by pack ID. Slot zero covers four opaque bytes before the first record.
typedef struct {
    /* 0x00 */ u8 state;
    /* 0x01 */ u8 drawCounters;
    /* 0x02 */ u8 percent;
    /* 0x03 */ u8 isNew;
} ShopPackRecord;

typedef struct {
    /* 0x00 */ u16 ready : 8;
    /* 0x00 */ u16 deck : 8;
} ShopSelection;

typedef struct {
    /* 0x0000 */ u8 unk_0000[0x2260];
    /* 0x2260 */ ShopPackRecord packs[SHOP_ROW_COUNT + 1];
    /* 0x23A8 */ u8 unk_23A8[0x2814 - 0x23A8];
    /* 0x2814 */ ShopSelection selection;
    /* 0x2816 */ u8 unk_2816[0x3326 - 0x2816];
    /* 0x3326 */ u8 deckStock;
} ShopPurchaseProfile;

void ShopList_SavePurchases(ShopList *list)
{
    ShopPurchaseProfile *profile = (ShopPurchaseProfile *)gSaveProfile;
    s32 i;
    ShopSelection *selection = &profile->selection;
    u8 *stock = &profile->deckStock;

    for (i = 0; i < SHOP_ROW_COUNT; i++) {
#if SHOP_SAVE_COUNTERS_BY_PACK
        s32 pack = list->rows[i].pack;
        s32 bit = pack - 1;

        if (i >= list->count || pack == 0 || pack > SHOP_ROW_COUNT) {
            continue;
        }
        if (pack <= CARD_PACK_ALL && (list->mask[bit / 32] & (1u << (bit % 32)))) {
#else
        // The original checks the visible row against the pack availability mask.
        if (list->mask[i / 32] & (1u << (i % 32))) {
#endif
            profile->packs[list->rows[i].pack].drawCounters = list->rows[i].drawCounters;
        }
        if (list->rows[i].pack <= CARD_PACK_ALL) {
            if ((s32)ShopList_CountSelected(list, i) > 0) {
                profile->packs[list->rows[i].pack].isNew = 0;
                profile->packs[list->rows[i].pack].state = 1;
            }
        } else {
            if ((s32)ShopList_CountSelected(list, i) > 0) {
                profile->packs[list->rows[i].pack].isNew = 0;
                profile->packs[list->rows[i].pack].state = 1;
                selection->deck = 0;
                *stock = 0;
            }
        }
    }
}
