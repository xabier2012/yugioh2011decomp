// Collection coverage, selection and cost of booster packs and structure decks.
#pragma optimize_for_size off

#include "ov010/shop_list.h"

#include "array.h"
#include "card.h"
#include "heap.h"
#include "save.h"

// Each box uses its own collection percentage. Zero applies the price immediately.
#define SHOP_PACK_6_PRICE 150
#define SHOP_PACK_6_MIN_PERCENT 0
#define SHOP_PACK_32_PRICE 150
#define SHOP_PACK_32_MIN_PERCENT 0
#if SHOP_PACK_32_MIN_PERCENT < 0 || SHOP_PACK_32_MIN_PERCENT > 100
#error SHOP_PACK_32_MIN_PERCENT must be between 0 and 100
#endif
#if SHOP_PACK_6_PRICE < 0 || SHOP_PACK_6_PRICE > 65535 || SHOP_PACK_32_PRICE < 0 || SHOP_PACK_32_PRICE > 65535
#error Booster prices must fit in a ShopRow price field
#endif
#if SHOP_PACK_6_MIN_PERCENT < 0 || SHOP_PACK_6_MIN_PERCENT > 100
#error SHOP_PACK_6_MIN_PERCENT must be between 0 and 100
#endif
#define SHOP_DRAGONS_ROAR_PRICE 2000

typedef struct {
    /* 0x0000 */ u8 unk_0000[0x2264];
    /* 0x2264 */ u8 packs[SHOP_ROW_COUNT][4];
} ShopProfile;

#define SHOP_PROFILE ((ShopProfile *)gSaveProfile)

#if SHOP_PACK_6_PRICE != 150 || SHOP_PACK_32_PRICE != 150
static inline void ApplyBoosterPrice(ShopRow *row, s32 minimum, u16 price)
{
    row->price = row->percent >= minimum ? price : 150;
}
#endif

void ShopList_UpdateCompletion(ShopList *list)
{
    s32 i = 0;
    s32 j;
    s32 *cards = Heap_Alloc(CARD_RECORD_COUNT * sizeof(s32), 4, 0);

    for (; i < list->count; i++) {
        s32 pack = list->rows[i].pack;
        s32 owned = 0;

        if (pack < CARD_PACK_ALL + 1) {
            Card_ListPackCards(pack, cards, CARD_RECORD_COUNT);
            for (j = 0; cards[j] != 0; j++) {
                if (Card_WasAcquired(cards[j])) {
                    owned++;
                }
            }
            list->rows[i].percent = j == 0 ? 0 : owned * 100 / j;
            SHOP_PROFILE->packs[list->rows[i].pack - 1][2] = list->rows[i].percent;
#if SHOP_PACK_6_PRICE != 150
            if (pack == 6) {
                ApplyBoosterPrice(&list->rows[i], SHOP_PACK_6_MIN_PERCENT, SHOP_PACK_6_PRICE);
            }
#endif
#if SHOP_PACK_32_PRICE != 150
            if (pack == 32) {
                ApplyBoosterPrice(&list->rows[i], SHOP_PACK_32_MIN_PERCENT, SHOP_PACK_32_PRICE);
            }
#endif
        } else {
#if SHOP_DRAGONS_ROAR_PRICE != 2000
            if (pack == 61) {
                list->rows[i].price = SHOP_DRAGONS_ROAR_PRICE;
            }
#endif
            list->rows[i].percent = -1;
        }
    }
    Heap_Free(cards);
}

u32 ShopList_CountBits(ShopList *list, u32 bits)
{
    return Bits_CountSet(bits);
}

u32 ShopList_CountSelected(ShopList *list, s32 index)
{
    u32 count = ShopList_CountBits(list, list->rows[index].selected[0]);

    count += ShopList_CountBits(list, list->rows[index].selected[1]);
    return count;
}

u32 ShopList_NextRandom(ShopList *list)
{
    list->seed = list->seed * 0x343FD + 0x269EC3;
    return (list->seed >> 16) & 0x7FFF;
}

void ShopList_UpdateTotal(ShopList *list)
{
    s32 i;
    u32 total = 0;

    for (i = 0; i < SHOP_ROW_COUNT; i++) {
        u32 price = list->rows[i].price;
        u32 selected = ShopList_CountSelected(list, i);

        total += selected * price;
    }
    list->total = total;
}
