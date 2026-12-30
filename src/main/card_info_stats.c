// Card panel statistics, timers and byte search in the description.
#pragma thumb on

#include <mi.h>
#include <os.h>
#include <std.h>
#include <string.h>

#include "card.h"
#include "card_info.h"
#include "display_target.h"
#include "file.h"

#include "variables.h"

#define MAP_WIDTH           32
#define TEXT_SIZE           12
#define GENRE_SLOTS         6
#define STATS_TILE          0xC1
#define ATTRIBUTE_TEXT_TILE 0xFD
#define LEVEL_TILE          0x135
#define STAR_TILE           0x13E
#define STAR_PALETTE        12
#define NAME_PAUSE          96
#define FIRST_SPELL_ZONE    5

// Swap the two complete fields on the background panel, including unknown values.
#define CARD_INFO_DEF_FIRST 0
#if CARD_INFO_DEF_FIRST != 0 && CARD_INFO_DEF_FIRST != 1
#error CARD_INFO_DEF_FIRST must be 0 or 1
#endif

#define DRAW_ICON(map, base) do {                       \
    (map)[0] = (base);                                  \
    (map)[1] = (base) + 1;                              \
    (map)[MAP_WIDTH] = (base) + 2;                      \
    (map)[MAP_WIDTH + 1] = (base) + 3;                  \
} while (0)

static const s32 sCardInfoGenreBits[CARD_INFO_GENRE_ICON_COUNT] = {
    2, 5, 6, 37, 15, 0, 1, 10, 11, 12, 13, 14, 7, 16, 17, 18, 19, 20, 9,
    8, 4, 3, 32, 30, 29, 36, 35, 38, 34, 39, 40, 41, 42, 43, 44,
};

static struct {
    /* 0x00 */ char unknownAtk[12];
    /* 0x0C */ char atk[8];
    /* 0x14 */ char unknownDef[12];
    /* 0x20 */ char def[8];
    /* 0x28 */ char star[24];
    /* 0x40 */ char level[4];
} sCardInfoStats = {
    "ATK/   ?", "ATK/%4d", "DEF/   ?", "DEF/%4d", "/trunk/info_icon.LZ5bg", "%4d",
};

// The sprite panel still uses BG tiles for the attribute and type icons.
void CardInfo_DrawStats(s32 cid)
{
    s32 attribute = Card_GetAttribute(cid);
    u16 *map;
    u8 *tiles;

    if (sCardInfoSprites.useSprites) {
        map = Display_GetScreenBase(sCardInfoPanel.layer) + 3 * MAP_WIDTH + 9;
    } else {
        map = Display_GetScreenBase(sCardInfoPanel.secondLayer) + 22 * MAP_WIDTH;
    }
    CardInfo_LoadAttributeIcon(attribute);
    DRAW_ICON(map, (CARD_INFO_ATTRIBUTE_PALETTE << 12) | CARD_INFO_ATTRIBUTE_TILE);
    if (!sCardInfoSprites.useSprites) {
        tiles = Display_GetCharBase(sCardInfoPanel.secondLayer);
        MIi_CpuClearFast(0, tiles + ATTRIBUTE_TEXT_TILE * CARD_INFO_ICON_TILE_BYTES, 10 * 2 * CARD_INFO_ICON_TILE_BYTES);
        TextPage_Init(&gTextPage, 10, 2);
        TextPage_DrawOutlined(&gTextPage, Card_GetAttributeText(Card_GetAttribute(cid)), tiles + ATTRIBUTE_TEXT_TILE * CARD_INFO_ICON_TILE_BYTES, 2, 2, TEXT_SIZE);
        TextPage_FillTilemap(&gTextPage, Display_GetScreenBase(sCardInfoPanel.secondLayer) + 22 * MAP_WIDTH + 2, ATTRIBUTE_TEXT_TILE, 0);
    } else {
        sCardInfoSprites.slots[CARD_INFO_SLOT_ATTRIBUTE] = 1;
    }

    if (sCardInfoSprites.useSprites) {
        tiles = Display_GetCharBase(sCardInfoPanel.layer) + STATS_TILE * CARD_INFO_ICON_TILE_BYTES;
    } else {
        tiles = Display_GetCharBase(sCardInfoPanel.secondLayer) + STATS_TILE * CARD_INFO_ICON_TILE_BYTES;
    }
    MIi_CpuClearFast(0, tiles, 30 * CARD_INFO_ICON_TILE_BYTES * 2);
    if (sCardInfoSprites.useSprites) {
        s32 column = 29;
        s32 race;
        if (!Card_GetInternalIdBit15(cid) && sCardInfoPanel.cursorZone >= FIRST_SPELL_ZONE) {
            s32 icon = Card_GetIcon(cid);
            map = Display_GetScreenBase(sCardInfoPanel.layer) + 17 * MAP_WIDTH + 29;
            CardInfo_LoadSpellTrapIcon(icon);
            DRAW_ICON(map, (CARD_INFO_TYPE_PALETTE << 12) | CARD_INFO_TYPE_TILE);
            if (icon) {
                column -= 2;
            }
        }
        race = Card_GetRace(cid);
        map = Display_GetScreenBase(sCardInfoPanel.layer) + 17 * MAP_WIDTH + column;
        if (Card_GetInternalIdBit15(cid) || sCardInfoPanel.cursorZone <= FIRST_SPELL_ZONE - 1) {
            CardInfo_LoadRaceIcon(race);
            DRAW_ICON(map, (CARD_INFO_TYPE_PALETTE << 12) | CARD_INFO_TYPE_TILE);
        }
        if (Card_GetInternalIdBit15(cid) || sCardInfoPanel.cursorZone <= FIRST_SPELL_ZONE - 1) {
            sCardInfoSprites.slots[0] = 1;
        }
    } else if (Card_GetInternalIdBit15(cid)) {
        char attack[32];
        char defense[32];
        BOOL saved = gTextSingleByte;
        s32 atk = Card_GetShownAtk(cid);
        s32 def = Card_GetShownDef(cid);
        if (atk == CARD_STAT_UNKNOWN_SHOWN) {
            strcpy(attack, sCardInfoStats.unknownAtk);
        } else {
            OS_SPrintf(attack, sCardInfoStats.atk, atk);
        }
        if (def == CARD_STAT_UNKNOWN_SHOWN) {
            strcpy(defense, sCardInfoStats.unknownDef);
        } else {
            OS_SPrintf(defense, sCardInfoStats.def, def);
        }
        TextPage_Init(&gTextPage, 17, 2);
        TextPage_SetAdvances(&gTextPage, 8, 0);
        gTextSingleByte = 1;
        TextPage_DrawOutlined(&gTextPage, attack, tiles, CARD_INFO_DEF_FIRST ? 71 : 1, 2, TEXT_SIZE);
        TextPage_DrawOutlined(&gTextPage, defense, tiles, CARD_INFO_DEF_FIRST ? 1 : 71, 2, TEXT_SIZE);
        gTextSingleByte = saved;
        TextPage_FillTilemap(&gTextPage, Display_GetScreenBase(sCardInfoPanel.secondLayer) + 22 * MAP_WIDTH + 14, STATS_TILE, 0);
    } else {
        s32 icon = Card_GetIcon(cid);
        map = Display_GetScreenBase(sCardInfoPanel.secondLayer) + 22 * MAP_WIDTH + 14;
        CardInfo_LoadSpellTrapIcon(icon);
        DRAW_ICON(map, (CARD_INFO_TYPE_PALETTE << 12) | CARD_INFO_TYPE_TILE);
        TextPage_Init(&gTextPage, 15, 2);
        TextPage_DrawOutlined(&gTextPage, Card_GetIconText(icon), tiles, 2, 2, TEXT_SIZE);
        TextPage_FillTilemap(&gTextPage, Display_GetScreenBase(sCardInfoPanel.secondLayer) + 22 * MAP_WIDTH + 16, STATS_TILE, 0);
    }

    if (sCardInfoSprites.useSprites) {
        sCardInfoSprites.slots[7] = 1;
        sCardInfoSprites.slots[8] = 1;
    } else {
        u32 genres[2];
        s32 count;
        s32 i;
        map = Display_GetScreenBase(sCardInfoPanel.secondLayer) + 20 * MAP_WIDTH;
        Card_GetGenres(cid, genres);
        // File indices follow the priority table, while palette banks follow visible slots.
        count = 0;
        for (i = 0; i < ARRAY_COUNT(sCardInfoGenreBits); i++) {
            s32 bit = sCardInfoGenreBits[i];
            if ((genres[bit / 32] >> (bit & 31)) & 1) {
                u16 tile = ((count + CARD_INFO_GENRE_FIRST_PALETTE) << 12) | (CARD_INFO_GENRE_FIRST_TILE + count * CARD_INFO_ICON_TILES);
                CardInfo_LoadGenreIcon(count, i);
                DRAW_ICON(map, tile);
                map += 2;
                if (++count >= GENRE_SLOTS) {
                    break;
                }
            }
        }
        while (count < GENRE_SLOTS) {
            map[0] = map[1] = 0;
            map[MAP_WIDTH] = map[MAP_WIDTH + 1] = 0;
            map += 2;
            count++;
        }
    }
    if (!sCardInfoSprites.useSprites) {
        MIi_CpuClearFast(0, Display_GetCharBase(sCardInfoPanel.secondLayer) + LEVEL_TILE * CARD_INFO_ICON_TILE_BYTES, 9 * CARD_INFO_ICON_TILE_BYTES);
        tiles = Display_GetCharBase(sCardInfoPanel.secondLayer);
        MIi_CpuClearFast(0, tiles + STAR_TILE * CARD_INFO_ICON_TILE_BYTES, 7 * CARD_INFO_ICON_TILE_BYTES);
        if (Card_GetInternalIdBit15(cid)) {
            ScriptLoadTarget target = {0};
            s32 level = Card_GetLevel(cid);
            BOOL saved;
            char text[32];

            map = Display_GetScreenBase(sCardInfoPanel.secondLayer) + 6 * MAP_WIDTH + 8;
            Display_InitLoadTarget(&target);
            target.handle = File_Load(sCardInfoStats.star, 4, 0);
            target.layer = sCardInfoPanel.secondLayer;
            target.screenDest = -1;
            target.charOffset = STAR_TILE * CARD_INFO_ICON_TILE_BYTES;
            target.paletteOffset = STAR_PALETTE * CARD_INFO_ICON_PALETTE_BYTES;
            Display_LoadGraphics(&target);
            File_Free(target.handle);
            // Single-digit levels move the star and the number one tile to the right.
            if (level < 10) {
                MIi_CpuClearFast(0, tiles + STAR_TILE * CARD_INFO_ICON_TILE_BYTES, CARD_INFO_ICON_TILE_BYTES);
                map[0] = STAR_TILE;
                map[1 - MAP_WIDTH] = STAR_TILE;
                map[1 + MAP_WIDTH] = STAR_TILE;
                map++;
            }
            map[0] = (STAR_PALETTE << 12) | (STAR_TILE + 2);
            saved = gTextSingleByte;
            OS_SPrintf(text, sCardInfoStats.level, Card_GetLevel(cid));
            TextPage_Init(&gTextPage, 3, 3);
            gTextSingleByte = 1;
            tiles = Display_GetCharBase(sCardInfoPanel.secondLayer) + LEVEL_TILE * CARD_INFO_ICON_TILE_BYTES;
            TextPage_DrawOutlined(&gTextPage, text, tiles, 1, 7, 10);
            gTextSingleByte = saved;
            TextPage_FillTilemap(&gTextPage, map + 1 - MAP_WIDTH, LEVEL_TILE, 0);
        }
    }
}

BOOL CardInfo_UpdateTimers(void)
{
    if (!sCardInfoPanel.enabled) {
        return FALSE;
    }
    sCardInfoPanel.indicatorTimer++;
    if (sCardInfoPanel.hasCard) {
        if (++sCardInfoPanel.nameTimer >= sCardInfoPanel.nameWidth + NAME_PAUSE) {
            sCardInfoPanel.nameTimer = 0;
        }
    }
    return TRUE;
}

char *CardInfo_FindDescriptionMarker(const char *key, char *text)
{
    s32 length;
    s8 first, second;

    // The original measures both strings but only tests the first one or two key bytes.
    STD_GetStringLength(key);
    length = STD_GetStringLength(text);
    first = key[0];
    second = key[1];
    if (second) {
        char *end = text + length;
        while (text < end) {
            s8 a = text[0];
            s8 b = text[1];
            if (a == first && b == second) {
                return text;
            }
            text++;
        }
    } else {
        char *end = text + length;
        while (text < end) {
            if ((s8)*text == first) {
                return text;
            }
            text++;
        }
    }
    return NULL;
}
