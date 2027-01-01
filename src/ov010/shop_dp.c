// Draw the shop balance, unit price and cart total on the lower screen.
#pragma optimize_for_size off

#include "ov010/shop_list.h"

#include "display_sprites.h"
#include "display_target.h"

#include <gx.h>
#include <mi.h>

// Shift the unit price and its DP suffix together, in pixels.
#define SHOP_UNIT_PRICE_X_OFFSET 0

// Shift the cart total and its suffix once the amount reaches four digits.
#define SHOP_LARGE_TOTAL_X_OFFSET 0

#define SHOP_DP_DIGIT_TILE 0x2D1
#define SHOP_DP_UNIT_TILE 0x2DB

static inline void DrawSprite(GXOamAttr *attr)
{
    DisplaySprite *sprite = Display_AllocSprite(DISPLAY_SUB, 0);
    MIi_CpuCopy16(attr, sprite, sizeof(*attr));
}

void ShopList_DrawDP(ShopList *list, s32 x, s32 y, s32 value, s32 palette, BOOL hideUnit)
{
    GXOamAttr attr;

    if (value > 9999999) {
        value = 9999999;
    }
    if (!hideUnit) {
        // Only the unit price shares the balance row and has a suffix.
        if (y == 5) {
            x += SHOP_UNIT_PRICE_X_OFFSET;
        } else if (y == 172 && value >= 1000) {
            x += SHOP_LARGE_TOTAL_X_OFFSET;
        }
        attr.attr01 = ((x & 511) << 16) | ((y & 255) | 0x40000000u);
        attr.attr2 = SHOP_DP_UNIT_TILE | 0x400 | (palette << 12);
        DrawSprite(&attr);
        x -= 14;
    }
    do {
        attr.attr01 = ((x & 511) << 16) | ((y & 255) | 0x40000000u);
        attr.attr2 = (SHOP_DP_DIGIT_TILE + value % 10) | 0x400 | (palette << 12);
        DrawSprite(&attr);
        value /= 10;
        x -= 11;
    } while (value > 0);
}
