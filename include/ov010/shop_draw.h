#ifndef OV010_SHOP_DRAW_H
#define OV010_SHOP_DRAW_H

#include "card.h"
#include "deck.h"
#include "types.h"

#define SHOP_DRAW_CARDS 5

enum {
    SHOP_DRAW_COMMON = 1,
    SHOP_DRAW_RARITY_4 = 2,
    SHOP_DRAW_RARITY_3 = 4,
    SHOP_DRAW_RARITY_1_OR_2 = 8,
    SHOP_DRAW_UNOWNED = 16
};

typedef struct {
    /* 0x0000 */ u8 unk_0000[0x22C];
    /* 0x022C */ s32 pool[CARD_RECORD_COUNT];
    /* 0x4574 */ s32 missing[CARD_RECORD_COUNT];
    /* 0x88BC */ s32 packCards[CARD_RECORD_COUNT];
    /* 0xCC04 */ u8 unk_CC04[0xC];
    /* 0xCC10 */ s16 boosterCount;
    /* 0xCC12 */ u16 firstBooster;
    /* 0xCC14 */ u16 column;
    /* 0xCC16 */ u16 cursorRow;
    /* 0xCC18 */ u8 unk_CC18[4];
    /* 0xCC1C */ Deck structureDeck;
} ShopDraw;

s32 ShopDraw_GetRowOffset(ShopDraw *draw, s32 order);
s32 ShopDraw_GetTier(ShopDraw *draw, s32 order, BOOL clear);
s32 ShopDraw_FilterCards(ShopDraw *draw, s32 row, s32 *out, u16 mask);
void ShopDraw_FillBooster(ShopDraw *draw, u16 *out, s32 order);
s32 ShopDraw_GetRowIndex(ShopDraw *draw, s32 order);

void ShopDraw_UpdateCursor(ShopDraw *draw, s32 row);
void ShopDraw_ShowBoosterCursor(ShopDraw *draw, s32 x, s32 y);
void ShopDraw_ShowCardCursor(ShopDraw *draw, s32 x, s32 y);

void ShopDraw_LoadStructureDeck(ShopDraw *draw, s32 index);

#endif // OV010_SHOP_DRAW_H
