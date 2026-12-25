#ifndef CARD_INFO_H
#define CARD_INFO_H

#include <g2d.h>

#include "text_page.h"
#include "types.h"

#define CARD_INFO_NO_CARD          (-1)
#define CARD_INFO_BACK_ID          1
#define CARD_INFO_NO_MASK          (-1)
#define CARD_INFO_SLOT_COUNT       9
#define CARD_INFO_SLOT_ATTRIBUTE   4
#define CARD_INFO_SLOT_TYPE        5
#define CARD_INFO_RACE_COUNT       22
#define CARD_INFO_ATTRIBUTE_COUNT  9
#define CARD_INFO_SPELL_TRAP_COUNT 6
#define CARD_INFO_ANIMATION_COUNT  3
#define CARD_INFO_TEXT_START       1
#define CARD_INFO_TEXT_OFFSET      0x28A0
#define CARD_INFO_TEXT_SIZE        0x2140
#define CARD_INFO_BG_TEXT_SIZE     0x2D20
#define CARD_INFO_OBJ_MAPPING_UNIT 128

#define CARD_INFO_ICON_TILE_BYTES     32
#define CARD_INFO_ICON_TILES          4
#define CARD_INFO_ICON_PALETTE_BYTES  32
#define CARD_INFO_ATTRIBUTE_TILE      0x111
#define CARD_INFO_ATTRIBUTE_PALETTE   1
#define CARD_INFO_TYPE_TILE           0x115
#define CARD_INFO_TYPE_PALETTE        2
#define CARD_INFO_GENRE_FIRST_TILE    0x119
#define CARD_INFO_GENRE_FIRST_PALETTE 3
#define CARD_INFO_GENRE_ICON_COUNT    35

typedef struct {
    /* 0x00 */ BOOL useSprites;
    /* 0x04 */ BOOL drawAnimations;
    /* 0x08 */ NNSG2dOamManagerInstance *oamManager;
    /* 0x0C */ NNSG2dOamManagerInstance *animationManager;
    /* 0x10 */ NNSG2dCellDataBank *cells[CARD_INFO_ANIMATION_COUNT];
    /* 0x1C */ void *animFiles[CARD_INFO_ANIMATION_COUNT];
    /* 0x28 */ void *cellFiles[CARD_INFO_ANIMATION_COUNT];
    /* 0x34 */ NNSG2dAnimBankData *animBanks[CARD_INFO_ANIMATION_COUNT];
    /* 0x40 */ s32 slots[CARD_INFO_SLOT_COUNT];
} CardInfoSprites;

typedef struct {
    /* 0x00 */ BOOL enabled;
    /* 0x04 */ s32 cardId;
    /* 0x08 */ s32 nameWidth;
    /* 0x0C */ s32 width;
    /* 0x10 */ s32 nameTimer;
    /* 0x14 */ s32 namePalette;
    /* 0x18 */ s32 textPhase;
    /* 0x1C */ BOOL continueText;
    /* 0x20 */ s32 page;
    /* 0x24 */ BOOL wrapPage;
    /* 0x28 */ s32 attribute;
    /* 0x2C */ s32 typeIcon;
    /* 0x30 */ s32 extraIcon;
    /* 0x34 */ BOOL hasCard;
    /* 0x38 */ s32 displayMode;
    /* 0x3C */ BOOL refresh;
    /* 0x40 */ TextPage description;
    /* 0x98 */ s32 indicatorTimer;
    /* 0x9C */ s32 layer;
    /* 0xA0 */ s32 secondLayer;
    /* 0xA4 */ s32 cursorSide;
    /* 0xA8 */ s32 cursorZone;
    /* 0xAC */ s32 cursorIndex;
    /* 0xB0 */ s32 duelMode;
} CardInfoPanel;

typedef struct {
    // The 0x800-byte copy from the card text buffer ends immediately before the mask.
    /* 0x00 */ char textTail[0x34];
    /* 0x34 */ s32 descriptionMask;
    /* 0x38 */ s32 savedTextState;
    /* 0x3C */ s32 unk_3C;
} CardInfoDescription;

// Suffixes are word-aligned, with "god" shared by two tables.
typedef struct {
    /* 0x000 */ char god[4];
    /* 0x004 */ char dino[8];
    /* 0x00C */ char bird[8];
    /* 0x014 */ char wind[8];
    /* 0x01C */ char aqua[8];
    /* 0x024 */ char fish[8];
    /* 0x02C */ char rock[8];
    /* 0x034 */ char dark[8];
    /* 0x03C */ char fire[8];
    /* 0x044 */ char trap[8];
    /* 0x04C */ char equip[8];
    /* 0x054 */ char quick[8];
    /* 0x05C */ char beast[8];
    /* 0x064 */ char light[8];
    /* 0x06C */ char frame[8];
    /* 0x074 */ char water[8];
    /* 0x07C */ char plant[8];
    /* 0x084 */ char earth[8];
    /* 0x08C */ char angel[8];
    /* 0x094 */ char magic[8];
    /* 0x09C */ char devil[8];
    /* 0x0A4 */ char field[8];
    /* 0x0AC */ char ritual[8];
    /* 0x0B4 */ char dragon[8];
    /* 0x0BC */ char undead[8];
    /* 0x0C4 */ char kairyu[8];
    /* 0x0CC */ char insect[8];
    /* 0x0D4 */ char beastw[8];
    /* 0x0DC */ char wizard[8];
    /* 0x0E4 */ char machine[8];
    /* 0x0EC */ char warrior[8];
    /* 0x0F4 */ char thunder[8];
    /* 0x0FC */ char reptile[8];
    /* 0x104 */ char psychic[8];
    /* 0x10C */ char counter[8];
    /* 0x114 */ char permanent[12];
} CardInfoSuffixes;

typedef struct {
    /* 0x00 */ s16 x;
    /* 0x02 */ s16 y;
} CardInfoPosition;

extern CardInfoSuffixes sCardInfoSuffixes;
extern CardInfoPosition sCardInfoPositions[3];
extern const char *const sCardInfoIconNames[CARD_INFO_SPELL_TRAP_COUNT];
extern const char *const sCardInfoAttributeNames[CARD_INFO_ATTRIBUTE_COUNT];

extern CardInfoPanel sCardInfoPanel;
extern CardInfoDescription sCardInfoDescription;

extern CardInfoSprites sCardInfoSprites;
extern const s32 sCardInfoTextureWidths[3][4];
extern const s32 sCardInfoTextureHeights[3][4];
extern s32 sCardInfoTextureSizes[8];

void CardInfo_FreeQueuedFile(void *data);
void CardInfo_SetTexCoord(fx32 s, fx32 t);
void CardInfo_LoadAnimation(s32 index, const char *path, u32 texture, u32 palette, s32 sequence);
void CardInfo_DrawAnimation(s32 index);
void CardInfo_FreeAnimation(s32 index);
void CardInfo_SetAnimationPosition(s32 index, s32 x, s32 y);

BOOL CardInfo_IsSubBackground(s32 layer);
u32 CardInfo_GetBackgroundMask(s32 layer);
void CardInfo_SetBackgroundScroll(s32 layer, s32 x, s32 y);

CardInfoPanel *CardInfo_GetPanel(void);
void CardInfo_InitPanel(s32 layer, s32 secondLayer);
BOOL CardInfo_HasCard(void);
BOOL CardInfo_IsEnabled(void);
void CardInfo_SetEnabled(BOOL enabled);
void CardInfo_SetSubBg2Control(u32 size, u32 color256, u32 screen, u32 character);
void CardInfo_SetSubBg3Control(u32 size, u32 color256, u32 screen, u32 character);
void CardInfo_LoadLinkIcons(void);
void CardInfo_SetDisplayMode(s32 mode);

s32 CardInfo_GetCardId(void);
void CardInfo_ResetCard(void);
void CardInfo_SetCursor(s32 side, s32 zone, s32 index);
BOOL CardInfo_HasPagePrompt(void);
void CardInfo_AdvancePage(void);
void CardInfo_ResetPageForCursor(s32 side, s32 zone, s32 index);
s32 CardInfo_GetPage(void);
void CardInfo_SetNameWidth(s32 width);
void CardInfo_SetNamePalette(s32 palette);
void CardInfo_DrawRubyName(char *text, u8 *tiles, s32 x, s32 y, s32 size);
void CardInfo_DrawRubyDescription(BOOL singleLine);
void CardInfo_DrawName(void);
void CardInfo_BeginPage(BOOL continueText);
void CardInfo_DrawPageIndicator(BOOL visible);
void CardInfo_InitObj(GXOamAttr *obj, s32 x, s32 y, s32 priority, s32 mode, s32 mosaic, s32 effect, u32 shape, s32 colorMode, s32 tile, s32 palette, s32 affineIndex);
void CardInfo_SetObjTile(GXOamAttr *obj, s32 tile);

void CardInfo_LoadRaceIcon(s32 race);
void CardInfo_LoadSpellTrapIcon(s32 icon);
void CardInfo_LoadAttributeIcon(s32 attribute);
void CardInfo_LoadGenreIcon(s32 slot, s32 index);
void CardInfo_LoadInfoSprites(void);
void CardInfo_DrawInfoSprite(s32 index);
void CardInfo_LoadExtraIcon(void);
void CardInfo_DrawStats(s32 cid);
BOOL CardInfo_UpdateTimers(void);
char *CardInfo_FindDescriptionMarker(const char *key, char *text);

void CardInfo_DrawLinkIcon(void);
void CardInfo_SetDuelMode(s32 mode);
s32 CardInfo_GetSlot(s32 index);
void CardInfo_SetSlot(s32 index, s32 value);
void CardInfo_EnableSprites(NNSG2dOamManagerInstance *oamManager);
void CardInfo_FreeAnimations(void);

// Each bit selects the text tag for one marked part of the description.
void CardInfo_SetDescriptionMask(s32 mask);

#endif // CARD_INFO_H
