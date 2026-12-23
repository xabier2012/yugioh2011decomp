// Save error messages, recovery and the Wi-Fi settings notice.
// SaveNotice_Draw immediately precedes this code and still uses the original object.
#pragma thumb on

#include "save_notice.h"

#include "card.h"
#include "display_reset.h"
#include "functions.h"
#include "gx.h"
#include "mi.h"
#include "os.h"
#include "overlay.h"
#include "pm.h"
#include "registers.h"
#include "save.h"
#include "sound.h"
#include "touch.h"
#include "variables.h"

#define BG1_VISIBLE               (1 << 9)
#define DISPLAY_PLANES            (31 << 8)
#define DISPLAY_WINDOWS           (7 << 13)
#define BG_CHAR_BASE              (7 << 24)
#define BG_SCREEN_BASE            (7 << 27)
#define DISPLAY_ON                (1 << 16)
#define BG_PRIORITY_MOSAIC        ((1 << 6) | 3)
#define SAVE_TEXT_LANGUAGE_KOREAN 6
#define SAVE_TEXT_PALETTE         15
#define SAVE_SCREEN_WIDTH         256
#define SAVE_SCREEN_HEIGHT        192
#define SAVE_TEXT_COLUMNS         15
#define SAVE_TEXT_ROWS            3
#define SAVE_NOTICE_READ_ERROR    1
#define SAVE_NOTICE_WRITE_ERROR   4
#define SAVE_NOTICE_DELETED       5
#define SAVE_NOTICE_CORRUPT       6
#define SAVE_NOTICE_DELAY_MS      3000
#define SAVE_TEXT_WIFI            1614
#define SAVE_NOTICE_WIFI          10000
#define SAVE_NOTICE_CUE           0x08F00004

typedef struct TextPage TextPage;
extern TextPage gTextPage;
extern const u16 gTextGrayPalette[16];

void Font_Reset(void);
void TextPage_Init(TextPage *page, s32 width, s32 height);
void Font_LoadMask(s32 mask);
void Font_SetLanguage(s32 language);
void TextPage_FillTilemap(TextPage *page, u16 *map, s32 firstTile, s32 palette);
void TextPage_Draw(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);
void Link_Cleanup(void);

// The original repeats the setup and wait sequences at each call site.
#pragma always_inline on
static inline s32 FontSize(void)
{
    return SAVE_PROFILE->language == SAVE_TEXT_LANGUAGE_KOREAN ? 12 : 14;
}

static inline s32 LeftMargin(void)
{
    return (SAVE_SCREEN_WIDTH - (FontSize() * SAVE_TEXT_COLUMNS + 1)) / 2;
}

// Both engines use BG1. The main engine supplies the character buffer for the text.
static inline void SetupScreen(CardFiles *files)
{
    Font_Reset();
    Overlay_ClearVBlankCallback();
    Overlay_SetScanlineCallback(NULL);
    Display_SetScreenSwap(0);
    Display_ResetBanksAndScroll();
    GX_SetBankForLCDC(VRAM_BANK_ALL);
    MIi_CpuClearFast(0, VRAM_LCDC, VRAM_LCDC_SIZE);
    GX_DisableBankForLCDC();
    // Put each object below the visible area.
    MIi_CpuClearFast(SAVE_SCREEN_HEIGHT, MAIN_OAM, OAM_SIZE);
    MIi_CpuClearFast(SAVE_SCREEN_HEIGHT, SUB_OAM, OAM_SIZE);
    MIi_CpuClearFast(0, MAIN_PALETTE, PALETTE_SIZE);
    MIi_CpuClearFast(0, SUB_PALETTE, PALETTE_SIZE);
    GX_SetBankForBG(VRAM_BANK_D);
    GX_SetBankForSubBG(VRAM_BANK_C);
    GX_SetGraphicsMode(1, 0, 1);
    REG_DISPCNT = (REG_DISPCNT & ~DISPLAY_PLANES) | BG1_VISIBLE;
    REG_DISPCNT &= ~DISPLAY_WINDOWS;
    REG_DB_DISPCNT &= ~DISPLAY_WINDOWS;
    REG_DISPCNT &= ~BG_CHAR_BASE;
    REG_DISPCNT &= ~BG_SCREEN_BASE;
    REG_BG_SCROLL[1] = 0;
    Display_SetMainBG1(0, 0, 0, 1, 0);
    GXS_SetGraphicsMode(0);
    REG_DB_DISPCNT = (REG_DB_DISPCNT & ~DISPLAY_PLANES) | BG1_VISIBLE;
    REG_DB_BG_SCROLL[1] = 0;
    Display_SetSubBG1(0, 0, 0, 1, 0);
    REG_BLDCNT = 0;
    REG_DB_BLDCNT = 0;
    data_020b910c.brightness = 0;
    GXx_SetMasterBrightness_(&REG_MASTER_BRIGHT, data_020b910c.brightness);
    data_020b910c.subBrightness = 0;
    GXx_SetMasterBrightness_(&REG_DB_MASTER_BRIGHT, data_020b910c.subBrightness);
    GX_DispOn();
    REG_DB_DISPCNT |= DISPLAY_ON;

    // Round the margin up to a whole tile before subtracting it from the page width.
    TextPage_Init(&gTextPage, SAVE_SCREEN_WIDTH / 8 - (((LeftMargin() + 7) & ~7u) >> 3), SAVE_SCREEN_HEIGHT / 8);
    Font_LoadMask(SAVE_PROFILE->language == SAVE_TEXT_LANGUAGE_KOREAN ? (1 << 2) : (1 << 3));
    Font_SetLanguage(SAVE_PROFILE->language);
    Card_InitFiles(files);
    GX_LoadBGPltt(gTextGrayPalette, SAVE_TEXT_PALETTE * sizeof(gTextGrayPalette), sizeof(gTextGrayPalette));
    TextPage_FillTilemap(&gTextPage, G2_GetBG1ScrPtr(), 0, SAVE_TEXT_PALETTE);
    GXS_LoadBGPltt(gTextGrayPalette, SAVE_TEXT_PALETTE * sizeof(gTextGrayPalette), sizeof(gTextGrayPalette));
    TextPage_FillTilemap(&gTextPage, G2S_GetBG1ScrPtr(), 0, SAVE_TEXT_PALETTE);
}

// The BG1 setters save only the working registers and return through LR.
#pragma optimize_for_size off
void Display_SetScreenSwap(u32 swap)
{
    REG_POWCNT1 = (REG_POWCNT1 & ~POWER_SWAP_DISPLAYS) | (swap << 15);
}

void Display_SetMainBG1(u32 size, u32 colors, u32 screen, u32 chars, u32 palette)
{
    REG_BG1CNT = (REG_BG1CNT & BG_PRIORITY_MOSAIC) | (size << 14) | (colors << 7) | (screen << 8) | (chars << 2) | (palette << 13);
}

void Display_SetSubBG1(u32 size, u32 colors, u32 screen, u32 chars, u32 palette)
{
    REG_DB_BG1CNT = (REG_DB_BG1CNT & BG_PRIORITY_MOSAIC) | (size << 14) | (colors << 7) | (screen << 8) | (chars << 2) | (palette << 13);
}

#pragma optimize_for_size reset
// The two fatal paths keep running tasks after link cleanup and never return.
void SaveNotice_HaltOnReadError(void)
{
    SaveNotice_Draw(SAVE_NOTICE_READ_ERROR);
    func_02033b5c(SAVE_NOTICE_CUE, 0);
    Link_Cleanup();
    for (;;) {
        Task_RunFrame();
    }
}

// Recovery branches here on a write failure, even with the inline helpers enabled.
__declspec(noinline) void SaveNotice_HaltOnWriteError(void)
{
    SaveNotice_Draw(SAVE_NOTICE_WRITE_ERROR);
    func_02033b5c(SAVE_NOTICE_CUE, 0);
    Link_Cleanup();
    for (;;) {
        Task_RunFrame();
    }
}

static inline void WaitForPress(void)
{
    for (;;) {
        Buttons_Update();
        Touch_Update();
        if (Touch_WasPressed() || (gDuelSetup.pressedButtons & KEY_A)) {
            break;
        }
        if ((SHARED_BUTTONS & LID_CLOSED) >> 15) {
            PM_GoSleepMode(LID_SLEEP_TRIGGERS, 0, 0);
            GX_DispOn();
        }
        OS_WaitVBlankIntr();
    }
}

BOOL SaveNotice_RecoverCorruptData(void)
{
    SaveNotice_Draw(SAVE_NOTICE_CORRUPT);
    OS_Sleep(SAVE_NOTICE_DELAY_MS);
    if (Save_WriteSignature()) {
        SaveNotice_HaltOnWriteError();
    }
    Save_InvalidateBackup();
    SaveNotice_Draw(SAVE_NOTICE_DELETED);
    WaitForPress();
    return TRUE;
}

// Wait for the player to release every button and lift the stylus before continuing.
BOOL SaveNotice_WaitForWifiAcknowledgement(void)
{
    SaveNotice_Draw(SAVE_NOTICE_WIFI);
    WaitForPress();
    for (;;) {
        Buttons_Update();
        Touch_Update();
        if (!Touch_HasContact() && !gDuelSetup.heldButtons) {
            break;
        }
        if ((SHARED_BUTTONS & LID_CLOSED) >> 15) {
            PM_GoSleepMode(LID_SLEEP_TRIGGERS, 0, 0);
            GX_DispOn();
        }
        OS_WaitVBlankIntr();
    }
    return TRUE;
}

// The profile path uses the same Wi-Fi text with a shorter layout and polls A directly.
BOOL SaveNotice_WaitForWifiButton(void)
{
    CardFiles files;
    s32 size;
    u8 *tiles;

    SetupScreen(&files);
    size = FontSize();
    tiles = G2_GetBG1CharPtr();
    TextPage_Draw(&gTextPage, GameText_Get(SAVE_TEXT_WIFI), tiles, LeftMargin(), (SAVE_SCREEN_HEIGHT - FontSize() * SAVE_TEXT_ROWS) / 2, size);
    for (;;) {
        u16 keys = ((REG_KEYINPUT | SHARED_BUTTONS) ^ KEY_MASK) & KEY_MASK;
        // Up and left override their opposites, as in Buttons_Update.
        keys = keys & ~((keys & KEY_UP) << 1) & ~((keys & KEY_LEFT) >> 1);
        if (keys & KEY_A) {
            break;
        }
        if ((SHARED_BUTTONS & LID_CLOSED) >> 15) {
            PM_GoSleepMode(LID_SLEEP_TRIGGERS, 0, 0);
        }
        Task_RunFrame();
    }
    GX_DispOn();
    return TRUE;
}
