// Display initialization and startup logos in overlay 2.
#include "ov002/startup.h"

#include <string.h>

#include "card.h"
#include "functions.h"
#include "gx.h"
#include "mi.h"
#include "ov016/transition.h"
#include "overlay.h"
#include "registers.h"
#include "save.h"
#include "script.h"
#include "variables.h"

enum {
    DISPLAY_MAIN = 1,
    DISPLAY_SUB = 2,
    OVERLAY_16 = 16
};

enum {
    LOGO_PLAY = 0,
    LOGO_WAIT_FOR_FADE = 10,
    LOGO_LAST_PAIR = 3,
    LOGO_FADE_FRAMES = 30,
    LOGO_FADE_OUT_START = 90,
    LOGO_PAIR_END = 120,
    LOGO_FIRST_DELAY = 300,
    LOGO_SKIP_FRAMES = 16,
    LOGO_BLACK = 16,
    LOGO_SPRITE_Y = 192, // below the visible area
    LOGO_BG0 = 1,
    LOGO_MAIN_LAYER = 0,
    LOGO_SUB_LAYER = 5,
    LOGO_VISIBLE_PLANES = 0x1F00,
    LOGO_PROFILE_MODE = 0x3004
};

typedef struct {
    u32 phase : 8;
    s32 frame;
    u32 pair : 8;
} LogoSequence;

typedef struct {
    BOOL skip;
    LogoSequence sequence;
} LogoState;

typedef struct {
    const char *sub;
    const char *main;
} LogoPair;

typedef struct {
    LogoPair rows[3][4];
} LogoPaths;

LogoState gStartupLogos;

static LogoPaths sLogoPaths = {{
    {
        {"/logo/CESA_Attention.LZ5bg", ""},
        {"/logo/nintendo.LZ5bg", ""},
        {"/logo/konamilogo256.LZ5bg", ""},
        {"/logo/yuugilogo1_256.LZ5bg", "/logo/yuugilogo2_256.LZ5bg"}
    },
    {
        {"/logo/nintendo.LZ5bg", ""},
        {"/logo/konamilogo256.LZ5bg", ""},
        {"", ""},
        {"", ""}
    },
    {
        {"/logo/nintendo.LZ5bg", ""},
        {"/logo/konamilogo256.LZ5bg", ""},
        {"", ""},
        {"", ""}
    }
}};

void Display_ResetBanksAndScroll(void);
void Display_AllocBuffers(s32 displays);
void Display_ResetEffects(void);
void Display_FreeBuffer(s32 display);
void Display_FlushSprites(s32 display);
void Display_ClearSprites(s32 display);
void Display_SetTargetValue(s32 target, s32 value);
void Display_EnablePlanes(s32 engine, s32 planes);
void Display_SelectBrightnessPlanes(s32 engine, s32 planes);
void Display_SetPlaneBrightness(s32 engine, s32 level);
BOOL Display_IsFadeIdle(void);
void Display_StartFade(s32 mode, s32 duration);
void Display_ApplyEffects(void);
BOOL func_02011b84(void); // also tested before choosing the initial pair
s32 func_02015bbc(void); // reads the word at data_020b6a30 + 0x30
s32 func_ov018_0214e104(void); // callback for the profile path

enum {
    POWER_SWAP_DISPLAYS = 0x8000,
    BG_CHAR_BASE_MASK = 0x07000000,
    BG_SCREEN_BASE_MASK = 0x38000000,
    DISP3D_HIGHLIGHT = 1 << 1,
    DISP3D_ALPHA_TEST = 1 << 2,
    DISP3D_ALPHA_BLEND = 1 << 3,
    DISP3D_ANTIALIAS = 1 << 4,
    DISP3D_STATUS = 0x3000
};

#pragma optimize_for_size off
BOOL Startup_InitDisplays(void) {
    LogoSequence *seq = &gStartupLogos.sequence;

    MIi_CpuClear32(0, seq, sizeof(*seq));
    if (func_02011b84() && gGameState.region == 0) {
        seq->pair = 1;
    }

    // Map all nine banks to LCDC for the clear, then release them for 2D use.
    REG_POWCNT1 = REG_POWCNT1 & ~POWER_SWAP_DISPLAYS;
    Display_ResetBanksAndScroll();
    GX_SetBankForLCDC(VRAM_BANK_ALL);
    MIi_CpuClearFast(0, VRAM_LCDC, VRAM_LCDC_SIZE);
    GX_DisableBankForLCDC();
    MIi_CpuClearFast(LOGO_SPRITE_Y, MAIN_OAM, OAM_SIZE);
    MIi_CpuClearFast(LOGO_SPRITE_Y, SUB_OAM, OAM_SIZE);
    MIi_CpuClearFast(0, MAIN_PALETTE, PALETTE_SIZE);
    MIi_CpuClearFast(0, SUB_PALETTE, PALETTE_SIZE);

    Display_ResetEffects();
    REG_DISPCNT &= ~LOGO_VISIBLE_PLANES;
    REG_DB_DISPCNT &= ~LOGO_VISIBLE_PLANES;
    Display_SelectBrightnessPlanes(0, LOGO_BG0);
    Display_SelectBrightnessPlanes(1, LOGO_BG0);
    Display_SetPlaneBrightness(0, -LOGO_BLACK);
    Display_SetPlaneBrightness(1, -LOGO_BLACK);
    Display_ApplyEffects();
    data_020b908c.effects.brightness = 0;
    GXx_SetMasterBrightness_(&REG_MASTER_BRIGHT, 0);
    data_020b908c.effects.subBrightness = 0;
    GXx_SetMasterBrightness_(&REG_DB_MASTER_BRIGHT, 0);

    GX_SetBankForBG(VRAM_BANK_A);
    GX_SetBankForOBJ(VRAM_BANK_B);
    GX_SetGraphicsMode(1, 0, 0);
    REG_DISPCNT &= ~BG_CHAR_BASE_MASK;
    REG_DISPCNT &= ~BG_SCREEN_BASE_MASK;

    // Leave the write-one-to-clear status bits low on each DISP3DCNT write.
    REG_DISP3DCNT = REG_DISP3DCNT & ~(DISP3D_STATUS | DISP3D_HIGHLIGHT);
    REG_DISP3DCNT = (REG_DISP3DCNT & ~DISP3D_STATUS) | DISP3D_ANTIALIAS;
    REG_DISP3DCNT &= ~(DISP3D_STATUS | DISP3D_ALPHA_TEST);
    REG_DISP3DCNT = (REG_DISP3DCNT & ~DISP3D_STATUS) | DISP3D_ALPHA_BLEND;

    GX_SetBankForSubBG(VRAM_BANK_C);
    GX_SetBankForSubOBJ(VRAM_BANK_D);
    GXS_SetGraphicsMode(0);
    Display_AllocBuffers(DISPLAY_MAIN);
    Display_AllocBuffers(DISPLAY_SUB);
    return TRUE;
}

void Startup_LoadLogoPair(s32 pair) {
    LogoPaths paths = sLogoPaths;
    s32 row = 0;
    const char *mainPath;

    switch (gGameState.region) {
    case 0:
        row = 0;
        break;
    case 1:
        row = 1;
        break;
    case 2:
        row = 1;
        break;
    case 3:
        row = 2;
        break;
    }

    // Only the last pair in row zero also draws a main-screen image.
    mainPath = paths.rows[row][pair].main;
    if (strcmp(mainPath, "") != 0) {
        ScriptLoadTarget target;
        Display_InitLoadTarget(&target);
        target.handle = File_Load(mainPath, 4, 0);
        target.layer = LOGO_MAIN_LAYER;
        target.mapX = 0;
        target.mapY = 0;
        target.unk_08 = 0;
        target.unk_0C = 0;
        target.unk_14_4 = 0;
        target.unk_10 = 0;
        Display_LoadGraphics(&target);
        File_Free(target.handle);
    }
    {
        ScriptLoadTarget target;
        Display_InitLoadTarget(&target);
        target.handle = File_Load(paths.rows[row][pair].sub, 4, 0);
        target.layer = LOGO_SUB_LAYER;
        target.mapX = 0;
        target.mapY = 0;
        target.unk_08 = 0;
        target.unk_0C = 0;
        target.unk_14_4 = 0;
        target.unk_10 = 0;
        Display_LoadGraphics(&target);
        File_Free(target.handle);
    }
}

BOOL Startup_ShowLogos(void) {
    REG_BG0CNT = (REG_BG0CNT & 0x43) | 0x84;
    REG_DB_BG0CNT = (REG_DB_BG0CNT & 0x43) | 0x84;
    Startup_LoadLogoPair(gStartupLogos.sequence.pair);
    Display_EnablePlanes(0, LOGO_BG0);
    Display_EnablePlanes(1, LOGO_BG0);
    REG_DISPCNT = (REG_DISPCNT & 0xFFCFFFEF) | 0x200010;
    REG_DB_DISPCNT = (REG_DB_DISPCNT & 0xFFCFFFEF) | 0x200010;
    Display_SetTargetValue(4, 2);
    Display_SetTargetValue(9, 2);
    GX_DispOn();
    REG_DB_DISPCNT |= 0x10000;
    return TRUE;
}

BOOL Startup_UpdateLogos(void) {
    LogoSequence *seq = &gStartupLogos.sequence;
    BOOL finished = FALSE;
    BOOL fadingOut = FALSE;
    s32 delay = 0;
    s32 count = 2;
    s32 phase = gStartupLogos.sequence.phase;

    if (gGameState.region == 0) {
        count = 4;
        if (seq->pair == 0) {
            delay = LOGO_FIRST_DELAY;
        }
    }

    switch (phase) {
    case LOGO_PLAY: {
        s32 frame = seq->frame;
        s32 brightness;

        if (frame <= LOGO_FADE_FRAMES) {
            Display_SelectBrightnessPlanes(0, LOGO_BG0);
            Display_SelectBrightnessPlanes(1, LOGO_BG0);
            brightness = frame * LOGO_BLACK / LOGO_FADE_FRAMES - LOGO_BLACK;
            Display_SetPlaneBrightness(0, brightness);
            Display_SetPlaneBrightness(1, brightness);
        } else if (frame >= LOGO_FADE_OUT_START + delay) {
            if (frame <= LOGO_PAIR_END + delay) {
                fadingOut = TRUE;
                Display_SelectBrightnessPlanes(0, LOGO_BG0);
                Display_SelectBrightnessPlanes(1, LOGO_BG0);
                brightness = -((frame - (delay + LOGO_FADE_OUT_START)) * LOGO_BLACK) / LOGO_FADE_FRAMES;
                Display_SetPlaneBrightness(0, brightness);
                Display_SetPlaneBrightness(1, brightness);
            } else {
                s32 pair = seq->pair;
                if (pair + 1 < count) {
                    Startup_LoadLogoPair(pair + 1);
                    seq->pair = (u8)(pair + 1);
                    frame = 0;

                    // This path queues its own transition and bypasses the remaining stages.
                    if (func_02011b84()) {
                        CardFiles files;
                        Card_InitFiles(&files);
                        Card_LoadAll(-1);
                        Save_Load();
                        Card_SetFiles(&files);
                        Card_FreeAll();
                        if (Save_HasProfile()) {
                            gGameState.duelSetup.unk_7B0 = LOGO_PROFILE_MODE;
                            gGameState.duelSetup.unk_7AA = 1;
                            Overlay_RequestTransition(7, 18, func_ov018_0214e104);
                        } else {
                            Overlay_RequestTransition(28, 31, Overlay31_RunThreeStages);
                        }
                        return FALSE;
                    }
                } else {
                    REG_DISPCNT &= ~LOGO_VISIBLE_PLANES;
                    REG_DB_DISPCNT = REG_DB_DISPCNT & ~LOGO_VISIBLE_PLANES;
                    Display_SelectBrightnessPlanes(0, LOGO_BG0);
                    Display_SelectBrightnessPlanes(1, LOGO_BG0);
                    Display_SetPlaneBrightness(0, 0);
                    Display_SetPlaneBrightness(1, 0);
                    finished = TRUE;
                }
            }
        }
        seq->frame = frame + 1;
        break;
    }
    case LOGO_WAIT_FOR_FADE:
        if (Display_IsFadeIdle()) {
            REG_DISPCNT &= ~LOGO_VISIBLE_PLANES;
            REG_DB_DISPCNT = REG_DB_DISPCNT & ~LOGO_VISIBLE_PLANES;
            Display_SelectBrightnessPlanes(0, LOGO_BG0);
            Display_SelectBrightnessPlanes(1, LOGO_BG0);
            Display_SetPlaneBrightness(0, 0);
            Display_SetPlaneBrightness(1, 0);
            finished = TRUE;
        }
        break;
    }

    if ((gDuelSetup.unk_054 & 1 || func_02015bbc()) && seq->pair == LOGO_LAST_PAIR && seq->phase == LOGO_PLAY) {
        gStartupLogos.skip = TRUE;
        if (!fadingOut) {
            Display_StartFade(0, LOGO_SKIP_FRAMES);
        }
    }
    if (gStartupLogos.skip == TRUE && !fadingOut) {
        seq->phase = LOGO_WAIT_FOR_FADE;
    }

    Display_FlushSprites(DISPLAY_MAIN);
    Display_FlushSprites(DISPLAY_SUB);
    Display_ClearSprites(DISPLAY_MAIN);
    Display_ClearSprites(DISPLAY_SUB);
    Display_ApplyEffects();
    return finished;
}
#pragma optimize_for_size reset

static BOOL Startup_FreeDisplays(void) {
    Display_FreeBuffer(DISPLAY_MAIN);
    Display_FreeBuffer(DISPLAY_SUB);
    Heap_FreeTransitionGroups();
    return TRUE;
}

static OverlayCallback sStartupStages[] = {
    Startup_InitDisplays,
    Startup_ShowLogos,
    Startup_UpdateLogos,
    Startup_FreeDisplays,
    NULL
};

// A nonzero stage result advances the table. The terminator hands control to overlay 16.
s32 Startup_RunStages(void) {
    OverlayCallback stage;

    gGameState.unk_18 = 0;
    stage = sStartupStages[gGameState.duelSetup.overlayStage];
    if (stage != NULL) {
        if (stage()) {
            gGameState.duelSetup.overlayStage++;
        }
        return 0;
    }

    Overlay_RequestTransition(OVERLAY_16, OVERLAY_NO_SECOND, Overlay16_RequestOverlay31);
    return 0;
}
