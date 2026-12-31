// Place the cursor on a booster or one of its five cards.
#pragma optimize_for_size off

#include "ov010/shop_draw.h"

typedef struct {
    /* 0x00 */ BOOL visible;
    /* 0x04 */ s32 unk_04;
    /* 0x08 */ s32 x;
    /* 0x0C */ s32 y;
    /* 0x10 */ BOOL unk_10;
    /* 0x14 */ u8 unk_14[8];
} ShopCursor;

typedef struct {
    /* 0x00 */ u8 unk_00[0x10];
    /* 0x10 */ ShopCursor card;
    /* 0x2C */ ShopCursor booster;
} ShopDrawCursors;

extern ShopDrawCursors gShopDrawCursors;

void ShopDraw_UpdateCursor(ShopDraw *draw, s32 row)
{
    s32 count = draw->boosterCount;
    s32 half;
    s32 top;

    if (count > 3) {
        count = 3;
    }
    half = 138 / (count * 2);
    top = row * (half * 2) + 24;
    if (draw->column == 0) {
        gShopDrawCursors.card.visible = FALSE;
        ShopDraw_ShowBoosterCursor(draw, 36, top + half - 22);
    } else {
        gShopDrawCursors.booster.visible = FALSE;
        ShopDraw_ShowCardCursor(draw, (draw->column - 1) * 26 + 71, top + half - 12);
    }
}

void ShopDraw_ShowBoosterCursor(ShopDraw *draw, s32 x, s32 y)
{
    gShopDrawCursors.booster.x = x;
    gShopDrawCursors.booster.y = y;
    gShopDrawCursors.booster.visible = TRUE;
    gShopDrawCursors.booster.unk_10 = TRUE;
    gShopDrawCursors.booster.unk_04 = 0;
}

void ShopDraw_ShowCardCursor(ShopDraw *draw, s32 x, s32 y)
{
    gShopDrawCursors.card.x = x - 2;
    gShopDrawCursors.card.y = y - 3;
    gShopDrawCursors.card.visible = TRUE;
    gShopDrawCursors.card.unk_10 = TRUE;
    gShopDrawCursors.card.unk_04 = 0;
}
