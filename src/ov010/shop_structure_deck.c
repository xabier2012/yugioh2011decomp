// The shop uses a zero-based index into the 21 structure deck names.
#pragma optimize_for_size off

#include "ov010/shop_draw.h"

#include "os.h"

static char sShopStructureDeckPath[16] = "/deck/%s.ydc";

void ShopDraw_LoadStructureDeck(ShopDraw *draw, s32 index)
{
    char path[32];

    OS_SPrintf(path, sShopStructureDeckPath, DeckList_GetStructureDeckStem(index));
    Deck_Load(&draw->structureDeck, path);
}
