// Translate a purchase order into a box slot and build the draw pools.
#pragma optimize_for_size off

#include "ov010/shop_draw.h"

#include "ov010/shop_list.h"

// Ignore structure deck quantities when locating the selected booster within its row.
#define SHOP_BOOSTER_OFFSETS_ONLY FALSE

// Zero keeps the box distribution. Tiers 1, 2 and 3 select masks 2, 4 and 8.
#define SHOP_PACK_6_TIER 0
#if SHOP_PACK_6_TIER < 0 || SHOP_PACK_6_TIER > 3
#error SHOP_PACK_6_TIER must be between 0 and 3
#endif
#define SHOP_PACK_32_TIER 0
#if SHOP_PACK_32_TIER < 0 || SHOP_PACK_32_TIER > 3
#error SHOP_PACK_32_TIER must be between 0 and 3
#endif

// The filter addresses the rows directly, 0x30 bytes into gShopList.
extern ShopList gShopList;
extern ShopRow gShopRows[SHOP_ROW_COUNT];

s32 ShopDraw_GetRowOffset(ShopDraw *draw, s32 order)
{
    s32 remaining = draw->boosterCount;
    s32 i;

    for (i = 0; i < CARD_PACK_ALL; i++) {
        s32 row = CARD_PACK_ALL - 1 - i;

#if SHOP_BOOSTER_OFFSETS_ONLY
        if (gShopList.rows[row].pack > CARD_PACK_ALL) {
            continue;
        }
#endif
        if (ShopList_CountSelected(&gShopList, row)) {
            remaining -= ShopList_CountSelected(&gShopList, row);
            if (order >= remaining) {
                return order - remaining;
            }
        }
    }
    return -1;
}

s32 ShopDraw_GetTier(ShopDraw *draw, s32 order, BOOL clear)
{
    ShopList *list = &gShopList;
    s32 row = ShopDraw_GetRowIndex(draw, order);
    s32 offset = ShopDraw_GetRowOffset(draw, order);
    s32 selected = 0;
    s32 i;
    s32 tier;

    for (i = 0; i < 64; i++) {
        if (list->rows[row].selected[i / 32] & (1u << (i % 32))) {
            if (selected == offset) {
                break;
            }
            selected++;
        }
    }
    tier = (list->rows[row].distribution[i / 16] >> (2 * (i % 16))) & 3;
    if (clear) {
        list->rows[row].distribution[i / 16] &= ~(3u << (2 * (i % 16)));
    }
#if SHOP_PACK_6_TIER != 0
    if (list->rows[row].pack == 6) {
        return SHOP_PACK_6_TIER;
    }
#endif
#if SHOP_PACK_32_TIER != 0
    if (list->rows[row].pack == 32) {
        return SHOP_PACK_32_TIER;
    }
#endif
    if (tier == 0) {
        tier++;
    }
    return tier;
}

// The original tests the group before deciding whether to skip owned cards.
#define ADD_MATCHING_CARD(group) \
    if (mask & (group)) { \
        if (mask & SHOP_DRAW_UNOWNED) { \
            if (!Card_WasAcquired(*cards)) { \
                *out++ = *cards; \
                count++; \
            } \
        } else { \
            *out++ = *cards; \
            count++; \
        } \
    }

s32 ShopDraw_FilterCards(ShopDraw *draw, s32 row, s32 *out, u16 mask)
{
    s32 pack = gShopRows[row].pack;
    s32 count = 0;
    s32 *cards = draw->packCards;

    while (*cards > 0) {
        s32 slot = pack >= CARD_PACK_SLOT1_FIRST && pack <= CARD_PACK_SLOT1_LAST ? 1 : 0;

        switch (Card_GetSlotRarity(*cards, slot)) {
        case 4:
            ADD_MATCHING_CARD(SHOP_DRAW_RARITY_4);
            break;
        case 3:
            ADD_MATCHING_CARD(SHOP_DRAW_RARITY_3);
            break;
        case 1:
        case 2:
            ADD_MATCHING_CARD(SHOP_DRAW_RARITY_1_OR_2);
            break;
        default:
            ADD_MATCHING_CARD(SHOP_DRAW_COMMON);
            break;
        }
        cards++;
    }
    *out = 0;
    return count;
}

#undef ADD_MATCHING_CARD

void ShopDraw_FillBooster(ShopDraw *draw, u16 *out, s32 order)
{
    ShopList *list = &gShopList;
    s32 row = ShopDraw_GetRowIndex(draw, order);
    u8 tier = ShopDraw_GetTier(draw, order, FALSE);
    s32 *pool = draw->pool;
    s32 *missing = draw->missing;
    u16 count = ShopDraw_FilterCards(draw, row, pool, SHOP_DRAW_COMMON);
    u16 missingCount = ShopDraw_FilterCards(draw, row, missing, SHOP_DRAW_COMMON | SHOP_DRAW_UNOWNED);
    u8 misses;
    u8 owned = 0;
    s32 i;

    for (i = 0; i < SHOP_DRAW_CARDS; i++) {
        BOOL retry = TRUE;
        BOOL forceMissing = FALSE;

        switch (i) {
        case SHOP_DRAW_CARDS - 1:
            // The fifth card uses the tier pool and its two-bit counter.
            count = ShopDraw_FilterCards(draw, row, pool, 1 << tier);
            missingCount = ShopDraw_FilterCards(draw, row, missing, (1 << tier) | SHOP_DRAW_UNOWNED);
            misses = (list->rows[row].drawCounters >> (tier * 2)) & 3;
            if (missingCount && misses >= 2) {
                forceMissing = TRUE;
                list->rows[row].drawCounters &= ~(3u << (tier * 2));
            }
            if (forceMissing) {
                out[i] = missing[ShopList_NextRandom(list) % missingCount];
            } else {
                out[i] = pool[ShopList_NextRandom(list) % count];
                list->rows[row].drawCounters &= ~(3u << (tier * 2));
                if (Card_WasAcquired(out[i])) {
                    misses++;
                    list->rows[row].drawCounters |= (misses & 3) << (tier * 2);
                }
            }
            break;
        case SHOP_DRAW_CARDS - 2:
            // Three previously acquired cards can trigger a missing common.
            if (owned == SHOP_DRAW_CARDS - 2) {
                if (missingCount) {
                    misses = (list->rows[row].drawCounters >> (tier * 2)) & 3;
                    list->rows[row].drawCounters &= ~(3u << (tier * 2));
                    if (misses >= 2) {
                        forceMissing = TRUE;
                    } else {
                        misses++;
                        list->rows[row].drawCounters |= (misses & 3) << (tier * 2);
                    }
                }
            } else {
                list->rows[row].drawCounters &= ~(3u << (tier * 2));
            }
            if (forceMissing) {
                out[i] = missing[ShopList_NextRandom(list) % missingCount];
                break;
            }
            // Fall through.
        default:
            // The four commons must be distinct within this booster.
            do {
                s32 j;

                out[i] = pool[ShopList_NextRandom(list) % count];
                for (j = 0; j < i; j++) {
                    if (out[i] == out[j]) {
                        break;
                    }
                }
                if (j == i) {
                    retry = FALSE;
                }
            } while (retry);
            if (Card_WasAcquired(out[i])) {
                owned++;
            }
            break;
        }
    }
}

s32 ShopDraw_GetRowIndex(ShopDraw *draw, s32 order)
{
    s32 remaining = draw->boosterCount;
    s32 i;

    for (i = 0; i < CARD_PACK_ALL; i++) {
        s32 row = CARD_PACK_ALL - 1 - i;

        if (ShopList_CountSelected(&gShopList, row) && gShopList.rows[row].pack < CARD_PACK_ALL + 1) {
            remaining -= ShopList_CountSelected(&gShopList, row);
            if (order >= remaining) {
                return row;
            }
        }
    }
    return -1;
}
