// Trophy value next to each player in the duel menu.
#pragma optimize_for_size off

#include "ov007/duel_messages.h"

#include "font.h"
#include "save.h"
#include "text_page.h"
#include "variables.h"

#include <mi.h>
#include <os.h>

extern s32 data_ov007_0215faf0[];
extern const char data_ov007_0215eab8[]; // "%d"

void DuelMenu_DrawTrophyValue(DuelMenu *menu, s32 player)
{
    s32 slot = DuelMenu_GetPlayerSlot(menu, player);
    s32 pair = player > 1 ? 2 : 0;
    s32 column = 10;
    s32 row = 9;
    u16 *map;
    u16 tile;
    char text[8];

    // The alternate layout places even players two rows lower.
    if (data_ov007_0215faf0[1] && !(player & 1)) {
        column = 10;
        row = 11;
    }
    if (pair) {
        row += 10;
    }
    TextPage_Init(&gTextPage, 16, 2);
    if (SAVE_PROFILE->language == TEXT_KOREAN) {
        Font_SetLanguage(1); // Use the English digit font.
    } else {
        Font_SetLanguage(SAVE_PROFILE->language);
    }
    map = DuelMenu_GetPlayerTilemap(menu, player) + column + row * 32;
    tile = pair ? 0x1D0 : 0x1B0;
    TextPage_FillTilemap(&gTextPage, map, tile, 0);
    {
        u8 *tiles = DuelMenu_GetPlayerTiles(menu, player) + tile * 32;
        MIi_CpuClearFast(0, tiles, 0x400);
    }
    OS_SPrintf(text, data_ov007_0215eab8, gDuelSetup.values[slot]);
    TextPage_DrawOutlined(&gTextPage, text, DuelMenu_GetPlayerTiles(menu, player) + tile * 32, 6, 3, 12);
    Font_SetLanguage(SAVE_PROFILE->language);
}
