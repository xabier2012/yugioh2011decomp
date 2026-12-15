// Startup logos in overlay 2. Display initialization still uses an original object.
#include "ov002/startup.h"

#include <string.h>

#include "card.h"
#include "functions.h"
#include "gx.h"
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
BOOL Startup_InitDisplays(void);

#pragma optimize_for_size off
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
