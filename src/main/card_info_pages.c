// Card panel cursor, page controls, text and icons. The card update remains delinked.
#pragma thumb on

#include <gx.h>
#include <mi.h>
#include <os.h>

#include "card.h"
#include "card_info.h"
#include "display_target.h"
#include "file.h"
#include "functions.h"
#include "registers.h"
#include "save.h"
#include "variables.h"

#define BG_PRIORITY_MASK      3
#define PAGE_CHANGE_CUE       99
#define RUBY_SIZE             8
#define TEXT_SIZE             12
#define DESCRIPTION_MARGIN    2
#define DESCRIPTION_LIMIT     152
#define NAME_WIDTH_TILES      64
#define NAME_ROWS             3
#define MAP_WIDTH             32
#define NAME_COLUMNS          (Link_GetMode() ? 29 : 31)
#define NAME_MAP_BYTES        (NAME_COLUMNS * sizeof(u16))
#define INDICATOR_OBJ_32X16   0x80004000
#define INDICATOR_OBJ_OFFSET  0x1300
#define INDICATOR_FRAME_BYTES 256
#define INDICATOR_BG_TILE     0x2AE
#define INDICATOR_BG_PALETTE  13
#define INDICATOR_OBJ_PALETTE 15
#define INDICATOR_COLS        5
#define INDICATOR_ROWS        3
#define OBJ_AFFINE            0x100
#define OBJ_AFFINE_DOUBLE     0x300
#define OBJ_MODE_BITMAP       3
#define OBJ_TILE_MASK         0x3FF

// The sound driver still uses the original object.
s32 func_02034b80(s32 cue, s32 channel, s32 arg2, s32 arg3);

// The duel display reads a stored zero back as the card back ID.
s32 CardInfo_GetCardId(void)
{
    s32 cid = sCardInfoPanel.cardId;
    if (cid == 0) {
        return CARD_INFO_BACK_ID;
    }
    return cid;
}

// Restore the sub BG layers only when leaving a nonzero ID.
void CardInfo_ResetCard(void)
{
    if (sCardInfoPanel.cardId != 0) {
        GXS_SetGraphicsMode(0);
        REG_DB_BG2CNT = REG_DB_BG2CNT & ~BG_PRIORITY_MASK;
        CardInfo_SetSubBg2Control(0, 0, 18, 0);
        REG_DB_BG3CNT = REG_DB_BG3CNT & ~BG_PRIORITY_MASK;
        CardInfo_SetSubBg3Control(0, 1, 19, 6);
        sCardInfoPanel.cardId = 0;
    }
}

void CardInfo_SetCursor(s32 side, s32 zone, s32 index)
{
    if (sCardInfoPanel.cursorSide != side || sCardInfoPanel.cursorZone != zone || sCardInfoPanel.cursorIndex != index) {
        sCardInfoDescription.savedTextState = 0;
        gTextState[0] = 0;
    }
    sCardInfoPanel.cursorSide = side;
    sCardInfoPanel.cursorZone = zone;
    sCardInfoPanel.cursorIndex = index;
}

BOOL CardInfo_HasPagePrompt(void)
{
    return sCardInfoPanel.enabled && sCardInfoPanel.hasCard && sCardInfoPanel.continueText;
}

// The prompt can be enabled while the text renderer is still busy.
void CardInfo_AdvancePage(void)
{
    if (sCardInfoPanel.enabled && sCardInfoPanel.hasCard && sCardInfoPanel.continueText && !sCardInfoPanel.textPhase) {
        sCardInfoPanel.page++;
        if (sCardInfoPanel.wrapPage) {
            sCardInfoPanel.page = 0;
        }
        CardInfo_BeginPage(TRUE);
        func_02034b80(PAGE_CHANGE_CUE, -1, 0, 1);
    }
}

// Overlay 3 checks the previous cursor before committing the new one.
void CardInfo_ResetPageForCursor(s32 side, s32 zone, s32 index)
{
    if (sCardInfoPanel.enabled && sCardInfoPanel.hasCard && sCardInfoPanel.continueText && !sCardInfoPanel.textPhase && sCardInfoPanel.page != 0) {
        if (sCardInfoPanel.cursorSide != side || sCardInfoPanel.cursorZone != zone || sCardInfoPanel.cursorIndex != index) {
            sCardInfoPanel.page = 0;
            sCardInfoPanel.cardId = CARD_INFO_NO_CARD;
        }
    }
}

s32 CardInfo_GetPage(void)
{
    return sCardInfoPanel.page;
}

void CardInfo_SetNameWidth(s32 width)
{
    sCardInfoPanel.nameWidth = width;
}

void CardInfo_SetNamePalette(s32 palette)
{
    sCardInfoPanel.namePalette = palette;
}

// The getter supplies a writable copy. Split each $Rbase(reading) tag at
// two-byte character boundaries and center both runs in the wider span.
void CardInfo_DrawRubyName(char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    while (*text) {
        if (text[0] == '$' && text[1] == 'R') {
            s32 rubyCount = 0;
            s32 baseCount = 0;
            char *ruby;
            char *base;
            s32 baseWidth;
            s32 rubyWidth;
            s32 width;

            text += 2;
            base = text;
            while (*text != '(') {
                baseCount++;
                text += 2;
            }
            *text++ = 0;
            ruby = text;
            while (*text != ')') {
                rubyCount++;
                text += 2;
            }
            *text++ = 0;
            baseWidth = size * baseCount;
            rubyWidth = rubyCount * RUBY_SIZE;
            width = rubyWidth > baseWidth ? rubyWidth : baseWidth;
            TextPage_DrawOutlined(&gTextPage, base, tiles, x + (width - baseWidth) / 2, y + RUBY_SIZE, size);
            TextPage_SetColors(15, 0);
            TextPage_DrawSinglePass(&gTextPage, ruby, tiles, x + (width - rubyWidth) / 2, y, RUBY_SIZE);
            x += width;
            gTextPage.x = x;
        } else {
            char *start = text;
            char end;

            while (*text && *text != '$') {
                text += (*text < 0) + 1;
            }
            end = *text;
            *text = 0;
            TextPage_DrawOutlined(&gTextPage, start, tiles, x, y + RUBY_SIZE, size);
            x = gTextPage.x;
            *text = end;
        }
    }
}

// The caller can stop at the first line break or fill the rest of the page.
void CardInfo_DrawRubyDescription(BOOL singleLine)
{
    u8 *tiles;
    s32 x = DESCRIPTION_MARGIN;
    u32 y = sCardInfoPanel.description.y;
    char *text;
    BOOL hasRuby;

    tiles = Display_GetCharBase(sCardInfoSprites.useSprites ? sCardInfoPanel.layer : sCardInfoPanel.secondLayer);
    text = sCardInfoPanel.description.next;
    hasRuby = FALSE;

    while (*text) {
        if (sCardInfoPanel.description.full) {
            break;
        }
        if (text[0] == '$' && text[1] == 'R') {
            s32 rubyCount = 0;
            s32 baseCount = 0;
            char *ruby;
            char *base;
            char *start = text;
            s32 baseWidth;
            s32 rubyWidth;
            s32 width;

            text += 2;
            base = text;
            while (*text != '(') {
                baseCount++;
                text += 2;
            }
            *text++ = 0;
            ruby = text;
            while (*text != ')') {
                rubyCount++;
                text += 2;
            }
            *text++ = 0;
            baseWidth = TEXT_SIZE * baseCount;
            rubyWidth = rubyCount * RUBY_SIZE;
            width = rubyWidth > baseWidth ? rubyWidth : baseWidth;

            // Keep trailing punctuation with the tag when both fit on a fresh line.
            if (x + width > DESCRIPTION_LIMIT || (x + width + TEXT_SIZE > DESCRIPTION_LIMIT && Text_CannotStartLine(text) && DESCRIPTION_MARGIN + width + TEXT_SIZE <= DESCRIPTION_LIMIT)) {
                // Leave the entire tag intact for the next call or line.
                text[-1] = ')';
                ruby[-1] = '(';
                text = start;
                sCardInfoPanel.description.next = text;
                sCardInfoPanel.description.y += TEXT_SIZE;
                if (hasRuby) {
                    sCardInfoPanel.description.y += RUBY_SIZE;
                }
                if (sCardInfoPanel.description.y + TEXT_SIZE + RUBY_SIZE > DESCRIPTION_LIMIT) {
                    sCardInfoPanel.description.full = TRUE;
                }
                x = DESCRIPTION_MARGIN;
                sCardInfoPanel.description.x = x;
                if (singleLine) {
                    break;
                }
                y = sCardInfoPanel.description.y;
                continue;
            }
            TextPage_DrawOutlined(&sCardInfoPanel.description, base, (u8 *)((u32)tiles + CARD_INFO_TEXT_OFFSET), x + (width - baseWidth) / 2, y + RUBY_SIZE, TEXT_SIZE);
            TextPage_SetColors(15, 0);
            TextPage_DrawSinglePass(&sCardInfoPanel.description, ruby, (u8 *)((u32)tiles + CARD_INFO_TEXT_OFFSET), x + (width - rubyWidth) / 2, y, RUBY_SIZE);
            x += width;
            sCardInfoPanel.description.x = x;
            if (sCardInfoPanel.description.y > y + RUBY_SIZE) {
                if (singleLine) {
                    break;
                }
                text = sCardInfoPanel.description.next;
                x = DESCRIPTION_MARGIN;
                y = sCardInfoPanel.description.y;
            } else {
                hasRuby = TRUE;
            }
        } else if (text[0] == '@' && text[1] == 'T') {
            gTextState[0] = text[2] - '0';
            text += 3;
        } else {
            char *start = text;
            char end;

            while (*text && *text != '$') {
                text += (*text < 0) + 1;
            }
            end = *text;
            *text = 0;
            TextPage_DrawOutlined(&sCardInfoPanel.description, start, (u8 *)((u32)tiles + CARD_INFO_TEXT_OFFSET), x, y + RUBY_SIZE, TEXT_SIZE);
            *text = end;
            x = sCardInfoPanel.description.x;
            if (sCardInfoPanel.description.y > y + RUBY_SIZE) {
                if (singleLine) {
                    break;
                }
                text = sCardInfoPanel.description.next;
                x = DESCRIPTION_MARGIN;
                y = sCardInfoPanel.description.y;
            } else {
                hasRuby = FALSE;
            }
        }
    }
}

void CardInfo_DrawName(void)
{
    u16 map[NAME_ROWS][MAP_WIDTH];
    s32 row, column;
    u8 *tiles;
    s32 left;

    if (sCardInfoSprites.useSprites) {
        sCardInfoSprites.slots[3] = 1;
    } else {
        tiles = Display_GetCharBase(sCardInfoPanel.layer) + 32;
        MI_CpuFill8(Display_GetScreenBase(sCardInfoPanel.layer), 0, NAME_MAP_BYTES);
        MI_CpuFill8(Display_GetScreenBase(sCardInfoPanel.layer) + 32, 0, NAME_MAP_BYTES);
        MI_CpuFill8(Display_GetScreenBase(sCardInfoPanel.layer) + 64, 0, NAME_MAP_BYTES);
        MIi_CpuClearFast(0, tiles, NAME_WIDTH_TILES * NAME_ROWS * 32);
        TextPage_Init(&gTextPage, NAME_WIDTH_TILES, NAME_ROWS);
        if (SAVE_PROFILE->language == 0) {
            CardInfo_DrawRubyName((char *)Card_GetRubyName(sCardInfoPanel.cardId), tiles, 1, 1, TEXT_SIZE);
        } else {
            TextPage_DrawOutlined(&gTextPage, Card_GetName(sCardInfoPanel.cardId), tiles, 1, 6, TEXT_SIZE);
        }

        // The extra pixels and downward alignment also apply to overlong names.
        sCardInfoPanel.nameWidth = (gTextPage.x + 12) & ~7;
        left = 0;
        if (sCardInfoPanel.nameWidth <= sCardInfoPanel.width) {
            left = (sCardInfoPanel.width - sCardInfoPanel.nameWidth) / 8 / 2;
        }
        for (row = 0; row < NAME_ROWS; row++) {
            for (column = 0; column < MAP_WIDTH; column++) {
                if (column < NAME_COLUMNS) {
                    map[row][column] = column < left ? 0 : (u16)(row * NAME_WIDTH_TILES + 1 + (column - left));
                } else {
                    map[row][column] = 0;
                }
            }
        }
        MI_CpuCopy8(map[0], Display_GetScreenBase(sCardInfoPanel.layer), NAME_MAP_BYTES);
        MI_CpuCopy8(map[1], Display_GetScreenBase(sCardInfoPanel.layer) + 32, NAME_MAP_BYTES);
        MI_CpuCopy8(map[2], Display_GetScreenBase(sCardInfoPanel.layer) + 64, NAME_MAP_BYTES);
    }
    sCardInfoPanel.nameTimer = 0;
}

void CardInfo_BeginPage(BOOL continueText)
{
    if (sCardInfoSprites.useSprites) {
        MIi_CpuClearFast(0, Display_GetCharBase(sCardInfoPanel.layer) + CARD_INFO_TEXT_OFFSET, CARD_INFO_TEXT_SIZE);
    } else {
        MIi_CpuClearFast(0, Display_GetCharBase(sCardInfoPanel.secondLayer) + CARD_INFO_TEXT_OFFSET, CARD_INFO_BG_TEXT_SIZE);
    }
    sCardInfoPanel.continueText = continueText;
    sCardInfoPanel.textPhase = CARD_INFO_TEXT_START;
}

void CardInfo_DrawPageIndicator(BOOL visible)
{
    s32 frames[] = { 0, 0, 0, 0, 1, 2, 3, 4, 5, -1, -1, 5, 4, 3, 2, 1, 0, 0, 0, 0 };
    s32 frame = frames[(sCardInfoPanel.indicatorTimer / 4) % ARRAY_COUNT(frames)];

    if (sCardInfoSprites.useSprites) {
        if (visible && frame >= 0) {
            GXOamAttr obj;

            CardInfo_InitObj(&obj, 225, 119, 0, 0, 0, 0, INDICATOR_OBJ_32X16, 0, 0, INDICATOR_OBJ_PALETTE, 0);
            CardInfo_SetObjTile(&obj, (INDICATOR_OBJ_OFFSET + frame * INDICATOR_FRAME_BYTES) / CARD_INFO_OBJ_MAPPING_UNIT);
            NNS_G2dEntryOamManagerOam(sCardInfoSprites.oamManager, &obj, 1);
        }
    } else {
        u16 *map = Display_GetScreenBase(sCardInfoPanel.layer) + 19 * MAP_WIDTH + 27;

        if (!visible || frame < 0) {
            s32 row, column;

            for (row = 0; row < INDICATOR_ROWS; row++) {
                for (column = 0; column < INDICATOR_COLS; column++) {
                    *map++ = 0;
                }
                map += MAP_WIDTH - INDICATOR_COLS;
            }
        } else {
            s32 row, column;
            s32 tile = INDICATOR_BG_TILE + frame * INDICATOR_COLS * INDICATOR_ROWS;

            for (row = 0; row < INDICATOR_ROWS; row++) {
                for (column = 0; column < INDICATOR_COLS; column++) {
                    *map++ = (INDICATOR_BG_PALETTE << 12) | tile++;
                }
                map += MAP_WIDTH - INDICATOR_COLS;
            }
        }
    }
}

// Size optimization saves three extra argument registers instead of allocating the stack frame.
#pragma optimize_for_size off
void CardInfo_InitObj(GXOamAttr *obj, s32 x, s32 y, s32 priority, s32 mode, s32 mosaic, s32 effect, u32 shape, s32 colorMode, s32 tile, s32 palette, s32 affineIndex)
{
    // Bitmap sprites omit the color depth bit. Only affine sprites take a matrix index.
    if (effect == OBJ_AFFINE || effect == OBJ_AFFINE_DOUBLE) {
        if (mode == OBJ_MODE_BITMAP) {
            obj->attr01 = ((u32)affineIndex << 25) | (y & 0xFF) | (mode << 10) | (mosaic << 12)
                | shape | ((x & 0x1FF) << 16) | effect;
        } else {
            obj->attr01 = ((u32)affineIndex << 25) | (colorMode << 13) | (y & 0xFF) | (mode << 10) | (mosaic << 12)
                | shape | ((x & 0x1FF) << 16) | effect;
        }
    } else {
        if (mode == OBJ_MODE_BITMAP) {
            obj->attr01 = (y & 0xFF) | (mode << 10) | (mosaic << 12)
                | shape | ((x & 0x1FF) << 16) | effect;
        } else {
            obj->attr01 = (colorMode << 13) | (y & 0xFF) | (mode << 10) | (mosaic << 12)
                | shape | ((x & 0x1FF) << 16) | effect;
        }
    }
    obj->attr2 = tile | (priority << 10) | (palette << 12);
}

#pragma optimize_for_size reset

void CardInfo_SetObjTile(GXOamAttr *obj, s32 tile)
{
    obj->attr2 = (obj->attr2 & ~OBJ_TILE_MASK) | tile;
}

#define ICON_PATH_SIZE         32
#define ICON_TILE_BYTES        32
#define ICON_TILES             4
#define ICON_BYTES             (ICON_TILES * ICON_TILE_BYTES)
#define ICON_PALETTE_BYTES     32
#define ATTRIBUTE_OFFSET       0x2220
#define ATTRIBUTE_PALETTE      1
#define TYPE_OFFSET            0x22A0
#define TYPE_PALETTE           2
#define SPELL_TRAP_KEY_BASE    (CARD_INFO_RACE_COUNT + 1)
#define GENRE_FIRST_TILE       0x119
#define GENRE_FIRST_PALETTE    3
#define GENRE_FIRST_FILE       2
#define GENRE_ICON_COUNT       35
#define INFO_OBJ_16X16         (1 << 30)
#define INFO_OBJ_PALETTE       14
#define INFO_OBJ_OFFSET        0x200
#define INFO_OBJ_SECOND_OFFSET 0x380
#define EXTRA_ICON_TILE        0x131
#define EXTRA_ICON_PALETTE     11
#define OBJ_POSITION_MASK      0x01FF00FF
#define EXTRA_ICON_X           27
#define EXTRA_ICON_Y           17

// The six Duel2D paths start on word boundaries.
static struct {
    /* 0x00 */ char race[24];
    /* 0x18 */ char icon[24];
    /* 0x30 */ char attribute[24];
    /* 0x48 */ char genre[28];
    /* 0x64 */ char info[28];
    /* 0x80 */ char info31[28];
} sCardInfoIconPaths = {
    "/Duel2D/type16_%s.LZ5bg",
    "/Duel2D/icon16_%s.LZ5bg",
    "/Duel2D/attr16_%s.LZ5bg",
    "/Duel2D/eff16_%02d.LZ5bg",
    "/Duel2D/info_icons_3.LZ5bg",
    "/Duel2D/info_icons_31.LZ5bg",
};

static const char *const sCardInfoRaceNames[CARD_INFO_RACE_COUNT] = {
    sCardInfoSuffixes.dragon, sCardInfoSuffixes.undead, sCardInfoSuffixes.devil, sCardInfoSuffixes.frame,
    sCardInfoSuffixes.kairyu, sCardInfoSuffixes.rock, sCardInfoSuffixes.machine, sCardInfoSuffixes.fish,
    sCardInfoSuffixes.dino, sCardInfoSuffixes.insect, sCardInfoSuffixes.beast, sCardInfoSuffixes.beastw,
    sCardInfoSuffixes.plant, sCardInfoSuffixes.aqua, sCardInfoSuffixes.warrior, sCardInfoSuffixes.bird,
    sCardInfoSuffixes.angel, sCardInfoSuffixes.wizard, sCardInfoSuffixes.thunder, sCardInfoSuffixes.reptile,
    sCardInfoSuffixes.psychic, sCardInfoSuffixes.god,
};

// These transfers are inlined in BYYP. The compiler emits out-of-line
// calls for shared inline helpers when optimizing for size.
// Compute the destination in each branch. Choosing only the layer makes
// mwcc copy the character base to an extra register before clearing it.
#define CLEAR_ICON(offset) {                                                                        \
    u8 *tiles;                                                                                      \
    if (sCardInfoSprites.useSprites) {                                                              \
        tiles = Display_GetCharBase(sCardInfoPanel.layer) + (offset);                               \
    } else {                                                                                        \
        tiles = Display_GetCharBase(sCardInfoPanel.secondLayer) + (offset);                         \
    }                                                                                               \
    MIi_CpuClearFast(0, tiles, ICON_BYTES);                                                         \
}

#define LOAD_ICON_TILES(target, path, offset, palette) {                                            \
    Display_InitLoadTarget(&(target));                                                              \
    (target).handle = File_Load(path, 4, 0);                                                        \
    (target).layer = sCardInfoPanel.secondLayer;                                                    \
    (target).charOffset = (offset);                                                                 \
    (target).screenDest = -1;                                                                       \
    (target).paletteOffset = (palette) * ICON_PALETTE_BYTES;                                        \
    Display_LoadGraphics(&(target));                                                                \
    File_Free((target).handle);                                                                     \
}

void CardInfo_LoadRaceIcon(s32 race)
{
    if (sCardInfoPanel.typeIcon != race) {
        sCardInfoPanel.typeIcon = race;
        if (race) {
            if (sCardInfoSprites.useSprites) {
                sCardInfoSprites.slots[CARD_INFO_SLOT_TYPE] = 1;
            } else {
                ScriptLoadTarget target;
                char path[ICON_PATH_SIZE];

                OS_SPrintf(path, sCardInfoIconPaths.race, sCardInfoRaceNames[race - 1]);
                LOAD_ICON_TILES(target, path, TYPE_OFFSET, TYPE_PALETTE);
            }
        } else {
            CLEAR_ICON(TYPE_OFFSET);
        }
    }
}

// Races and spell/trap icons share a cache key and a tile destination.
void CardInfo_LoadSpellTrapIcon(s32 icon)
{
    if (sCardInfoPanel.typeIcon != icon + SPELL_TRAP_KEY_BASE) {
        sCardInfoPanel.typeIcon = icon + SPELL_TRAP_KEY_BASE;
        if (icon) {
            if (sCardInfoSprites.useSprites) {
                sCardInfoSprites.slots[CARD_INFO_SLOT_TYPE] = 1;
            } else {
                ScriptLoadTarget target;
                char path[ICON_PATH_SIZE];

                OS_SPrintf(path, sCardInfoIconPaths.icon, sCardInfoIconNames[icon - 1]);
                LOAD_ICON_TILES(target, path, TYPE_OFFSET, TYPE_PALETTE);
            }
        } else {
            CLEAR_ICON(TYPE_OFFSET);
        }
    }
}

// Here the load target precedes the path on the stack, unlike the two loaders above.
void CardInfo_LoadAttributeIcon(s32 attribute)
{
    if (sCardInfoPanel.attribute != attribute) {
        sCardInfoPanel.attribute = attribute;
        if (attribute) {
            if (sCardInfoSprites.useSprites) {
                sCardInfoSprites.slots[CARD_INFO_SLOT_ATTRIBUTE] = 1;
            } else {
                char path[ICON_PATH_SIZE];
                ScriptLoadTarget target;

                OS_SPrintf(path, sCardInfoIconPaths.attribute, sCardInfoAttributeNames[attribute - 1]);
                LOAD_ICON_TILES(target, path, ATTRIBUTE_OFFSET, ATTRIBUTE_PALETTE);
            }
        } else {
            CLEAR_ICON(ATTRIBUTE_OFFSET);
        }
    }
}

#undef CLEAR_ICON
#undef LOAD_ICON_TILES

// The stats loop passes a display index, not the genre bit number.
void CardInfo_LoadGenreIcon(s32 slot, s32 index)
{
    char path[ICON_PATH_SIZE];
    ScriptLoadTarget target;

    if (index > GENRE_ICON_COUNT - 1) {
        index = 0;
    }
    OS_SPrintf(path, sCardInfoIconPaths.genre, index + GENRE_FIRST_FILE);
    Display_InitLoadTarget(&target);
    target.handle = File_Load(path, 4, 0);
    if (sCardInfoSprites.useSprites) {
        target.layer = sCardInfoPanel.layer;
    } else {
        target.layer = sCardInfoPanel.secondLayer;
    }
    target.screenDest = -1;
    target.charOffset = (GENRE_FIRST_TILE + slot * ICON_TILES) * ICON_TILE_BYTES;
    target.paletteOffset = (slot + GENRE_FIRST_PALETTE) * ICON_PALETTE_BYTES;
    Display_LoadGraphics(&target);
    File_Free(target.handle);
}

void CardInfo_LoadInfoSprites(void)
{
    ScriptLoadTarget first, second;

    Display_InitLoadTarget(&first);
    first.handle = File_Load(sCardInfoIconPaths.info, 4, 0);
    first.layer = DISPLAY_SUB_OBJ;
    first.charOffset = INFO_OBJ_OFFSET;
    first.paletteOffset = INFO_OBJ_PALETTE * ICON_PALETTE_BYTES;
    Display_LoadGraphics(&first);
    File_Free(first.handle);

    Display_InitLoadTarget(&second);
    second.handle = File_Load(sCardInfoIconPaths.info31, 4, 0);
    second.layer = DISPLAY_SUB_OBJ;
    second.charOffset = INFO_OBJ_SECOND_OFFSET;
    second.paletteOffset = INFO_OBJ_PALETTE * ICON_PALETTE_BYTES;
    Display_LoadGraphics(&second);
    File_Free(second.handle);
}

// Keep the coordinates as separate arguments to load X before the attribute mask.
static inline void CardInfo_SetObjPosition(GXOamAttr *obj, s32 x, s32 y)
{
    obj->attr01 = (obj->attr01 & ~OBJ_POSITION_MASK) | (y & 0xFF) | ((x & 0x1FF) << 16);
}

void CardInfo_DrawInfoSprite(s32 index)
{
    s32 frames[] = { 0, 1, 2 };
    GXOamAttr obj;

    CardInfo_InitObj(&obj, 0, 0, 0, 0, 0, 0, INFO_OBJ_16X16, 0, 0, INFO_OBJ_PALETTE, 0);
    CardInfo_SetObjPosition(&obj, sCardInfoPositions[index].x, sCardInfoPositions[index].y);
    CardInfo_SetObjTile(&obj, (INFO_OBJ_OFFSET + frames[index] * ICON_BYTES) / CARD_INFO_OBJ_MAPPING_UNIT);
    NNS_G2dEntryOamManagerOam(sCardInfoSprites.oamManager, &obj, 1);
}

// The draw loop checks for a nonzero key before requesting this separate BG icon.
void CardInfo_LoadExtraIcon(void)
{
    if (sCardInfoSprites.useSprites) {
        char path[ICON_PATH_SIZE];
        ScriptLoadTarget target;
        u16 *map = Display_GetScreenBase(sCardInfoPanel.layer) + EXTRA_ICON_Y * MAP_WIDTH + EXTRA_ICON_X;
        s32 key = sCardInfoPanel.extraIcon;

        if (key <= CARD_INFO_ATTRIBUTE_COUNT) {
            OS_SPrintf(path, sCardInfoIconPaths.attribute, sCardInfoAttributeNames[key - 1]);
        } else if (key <= CARD_INFO_ATTRIBUTE_COUNT + CARD_INFO_RACE_COUNT) {
            OS_SPrintf(path, sCardInfoIconPaths.race, sCardInfoRaceNames[key - CARD_INFO_ATTRIBUTE_COUNT - 1]);
        }
        Display_InitLoadTarget(&target);
        target.handle = File_Load(path, 4, 0);
        target.layer = sCardInfoPanel.layer;
        target.charOffset = EXTRA_ICON_TILE * ICON_TILE_BYTES;
        target.screenDest = -1;
        target.paletteOffset = EXTRA_ICON_PALETTE * ICON_PALETTE_BYTES;
        Display_LoadGraphics(&target);
        File_Free(target.handle);

        map[0] = (EXTRA_ICON_PALETTE << 12) | EXTRA_ICON_TILE;
        map[1] = (EXTRA_ICON_PALETTE << 12) | (EXTRA_ICON_TILE + 1);
        map[MAP_WIDTH] = (EXTRA_ICON_PALETTE << 12) | (EXTRA_ICON_TILE + 2);
        map[MAP_WIDTH + 1] = (EXTRA_ICON_PALETTE << 12) | (EXTRA_ICON_TILE + 3);
    }
}
