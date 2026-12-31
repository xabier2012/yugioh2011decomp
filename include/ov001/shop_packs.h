#ifndef OV001_SHOP_PACKS_H
#define OV001_SHOP_PACKS_H

#include "types.h"

extern u32 gShopPack36Pairs[1];
extern u32 gShopPack35Pairs[1];
extern u32 gShopPack31Pairs[1];
extern u32 gShopPack37Pairs[2];
extern u32 gShopPack42Pairs[2];
extern u32 gShopPack30Pairs[2];
extern s32 gShopPack25Singles[2];
extern s32 gShopPack35Singles[3];
extern s32 gShopPack20Singles[3];
extern s32 gShopPack36Singles[3];
extern s32 gShopPack31Singles[3];
extern s32 gShopPack28Singles[5];
extern s32 gShopPack38Singles[5];
extern s32 gShopPack37Singles[5];
extern s32 gShopPack42Singles[5];
extern s32 gShopPack18Singles[5];
extern s32 gShopPack12Singles[6];
extern s32 gShopPack46Singles[6];
extern s32 gShopPack30Singles[6];
extern s32 gShopPack8Singles[7];
extern s32 gShopPack16Singles[9];
extern s32 gShopPack40Singles[9];

BOOL ShopPack_CheckSingles(const s32 *indices, s32 count, s32 minimum);
BOOL ShopPack_CheckPairs(const u32 *pairs, s32 count, s32 minimum);
BOOL ShopPack_HasSingleResult(s32 index);
BOOL ShopPack_HasPairResult(s32 index);
void ShopPack_AdvanceState(s32 pack);
BOOL ShopPack_RegisterNew(s32 pack, s32 unused, const u32 *mask);
void ShopPack_AddAvailable(u32 *mask, s32 mode);

#endif // OV001_SHOP_PACKS_H
