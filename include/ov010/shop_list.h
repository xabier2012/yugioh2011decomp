#ifndef OV010_SHOP_LIST_H
#define OV010_SHOP_LIST_H

#include "types.h"

#define SHOP_ROW_COUNT 81

typedef struct {
    /* 0x00 */ u16 pack;
    /* 0x02 */ u16 unk_02;
    /* 0x04 */ s32 percent;
    /* 0x08 */ u16 price;
    /* 0x0A */ u16 state;
    /* 0x0C */ u16 stock;
    /* 0x0E */ u16 unk_0E;
    /* 0x10 */ u32 selected[2];
    /* 0x18 */ u32 distribution[4];
    /* 0x28 */ u32 drawCounters;
    /* 0x2C */ u8 unk_2C[8];
} ShopRow;

typedef struct {
    /* 0x0000 */ u8 unk_0000[0x30];
    /* 0x0030 */ ShopRow rows[SHOP_ROW_COUNT];
    /* 0x10A4 */ u16 count;
    /* 0x10A6 */ u16 unk_10A6;
    /* 0x10A8 */ u32 total;
    /* 0x10AC */ u32 mask[3];
    /* 0x10B8 */ BOOL hasStock;
    /* 0x10BC */ u32 seed;
    /* 0x10C0 */ s32 unk_10C0;
    /* 0x10C4 */ u32 distribution[4];
    /* 0x10D4 */ u16 stock;
    /* 0x10D6 */ u16 unk_10D6;
    /* 0x10D8 */ s32 mode;
    /* 0x10DC */ s32 structureDeck;
} ShopList;

void ShopList_SavePurchases(ShopList *list);
void ShopList_DrawDP(ShopList *list, s32 x, s32 y, s32 value, s32 palette, BOOL hideUnit);
void ShopList_UpdateCompletion(ShopList *list);
u32 ShopList_CountBits(ShopList *list, u32 bits);
u32 ShopList_CountSelected(ShopList *list, s32 index);
u32 ShopList_NextRandom(ShopList *list);
void ShopList_UpdateTotal(ShopList *list);

#endif // OV010_SHOP_LIST_H
