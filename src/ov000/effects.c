// Window control, visible planes and brightness for the two 2D engines.
#include "ov000/effects.h"

#include "mi.h"
#include "registers.h"

enum {
    WINDOW_MASK = 7 << 13,
    WINDOW_PLANES = 0x3F,
    WINDOW_EFFECTS = 0x20,
    ALL_PLANES = 0x3F,
    FADE_MAX = 255,
    BRIGHTNESS_MAX = 16,
    BLEND_MODE_MASK = 0xC0,
    BLEND_BRIGHTEN = 2
};

typedef struct {
    s16 left;
    s16 top;
    s16 right;
    s16 bottom;
} WindowRect;

typedef struct {
    WindowRect rect;
    u32 planes : 5;
    u32 dirty : 1;
} DisplayWindow;

typedef struct {
    /* 0x00 */ u32 firstTargets : 7;
    u32 secondTargets : 7;
    u32 alphaPending : 1;
    u32 unk_00_15 : 1; // cleared on every update
    u32 firstWeight : 5;
    u32 secondWeight : 5;
    u32 : 6;
    /* 0x04 */ u32 previousWeights : 10;
    u32 : 22;
    /* 0x08 */ u32 brightnessPlanes : 8;
    u32 brightnessPending : 1;
    u32 masterBrightness : 1;
    s32 level : 6;
    s32 previousLevel : 6;
    u32 : 10;
    /* 0x0C */ u32 planes : 8;
    u32 previousPlanes : 8;
    /* 0x10 */ DisplayWindow windows[2];
    /* 0x28 */ u32 enabledWindows : 3;
    u32 previousWindows : 3;
    u32 outsidePlanes : 5;
} EngineEffects;

typedef struct {
    u32 remaining : 8;
    u32 reverse : 2;
    u32 mode : 2;
    u32 step : 8;
} DisplayFade;

typedef struct {
    EngineEffects engines[2];
    DisplayFade fade;
} DisplayEffectState;

DisplayEffectState gDisplayEffects;

void Display_ResetEffects(void) {
    MIi_CpuClear32(0, &gDisplayEffects, sizeof(gDisplayEffects));
    REG_DISPCNT &= ~WINDOW_MASK;
    REG_DB_DISPCNT &= ~WINDOW_MASK;
}

// Speed optimization unrolls the four halfword loads and stores of the rectangle.
#pragma optimize_for_size off
void Display_WriteWindow(s32 engine, s32 window, s32 inside, s32 outside) {
    WindowRect rect = gDisplayEffects.engines[engine].windows[window].rect;

    switch (engine) {
    case 0:
        switch (window) {
        case 0:
            REG_WININ = (REG_WININ & ~WINDOW_PLANES) | inside | WINDOW_EFFECTS;
            REG_WIN0H = (((u32)rect.left << 8) & 0xFF00) | (rect.right & 0xFF);
            REG_WIN0V = (((u32)rect.top << 8) & 0xFF00) | (rect.bottom & 0xFF);
            break;
        case 1:
            REG_WININ = (REG_WININ & ~(WINDOW_PLANES << 8)) | (inside << 8) | (WINDOW_EFFECTS << 8);
            REG_WIN1H = (((u32)rect.left << 8) & 0xFF00) | (rect.right & 0xFF);
            REG_WIN1V = (((u32)rect.top << 8) & 0xFF00) | (rect.bottom & 0xFF);
            break;
        }
        REG_WINOUT = (REG_WINOUT & ~WINDOW_PLANES) | outside | WINDOW_EFFECTS;
        break;
    case 1:
        switch (window) {
        case 0:
            REG_DB_WININ = (REG_DB_WININ & ~WINDOW_PLANES) | inside | WINDOW_EFFECTS;
            REG_DB_WIN0H = (((u32)rect.left << 8) & 0xFF00) | (rect.right & 0xFF);
            REG_DB_WIN0V = (((u32)rect.top << 8) & 0xFF00) | (rect.bottom & 0xFF);
            break;
        case 1:
            REG_DB_WININ = (REG_DB_WININ & ~(WINDOW_PLANES << 8)) | (inside << 8) | (WINDOW_EFFECTS << 8);
            REG_DB_WIN1H = (((u32)rect.left << 8) & 0xFF00) | (rect.right & 0xFF);
            REG_DB_WIN1V = (((u32)rect.top << 8) & 0xFF00) | (rect.bottom & 0xFF);
            break;
        }
        REG_DB_WINOUT = (REG_DB_WINOUT & ~WINDOW_PLANES) | outside | WINDOW_EFFECTS;
        break;
    }
}

void Display_SetWindowMask(s32 engine, s32 windows) {
    switch (engine) {
    case 0:
        REG_DISPCNT = (REG_DISPCNT & ~WINDOW_MASK) | (windows << 13);
        break;
    case 1:
        REG_DB_DISPCNT = (REG_DB_DISPCNT & ~WINDOW_MASK) | (windows << 13);
        break;
    }
}

void Display_EnablePlanes(s32 engine, s32 planes) {
    EngineEffects *effects = &gDisplayEffects.engines[engine];
    s32 mask = effects->planes | planes;

    effects->planes = (u8)mask;
}

void Display_SelectBrightnessPlanes(s32 engine, s32 planes) {
    EngineEffects *effects = &gDisplayEffects.engines[engine];
    s32 mask = effects->brightnessPlanes | planes;

    if (mask == ALL_PLANES) {
        effects->masterBrightness = TRUE;
    }
    effects->brightnessPlanes = mask;
    effects->brightnessPending = TRUE;
}

void Display_SetPlaneBrightness(s32 engine, s32 level) {
    gDisplayEffects.engines[engine].level = (u8)level;
}

BOOL Display_IsFadeIdle(void) {
    return gDisplayEffects.fade.remaining == 0;
}

void Display_StartFade(s32 mode, s32 duration) {
    DisplayFade *fade = &gDisplayEffects.fade;

    fade->remaining = FADE_MAX;
    fade->reverse = 1;
    fade->mode = mode;
    fade->step = (FADE_MAX + (duration >> 1)) / duration;
    Display_ApplyEffects();
}

// Both engines use the same signed brightness ramp, measured before the step.
void Display_UpdateFade(void) {
    DisplayFade *fade = &gDisplayEffects.fade;
    s32 remaining = fade->remaining;
    s32 level;
    s32 step;

    if (remaining == 0) {
        return;
    }
    level = fade->reverse == 0 ? remaining : FADE_MAX - remaining;
    level = level * ((fade->mode == 0 ? -1 : 1) * BRIGHTNESS_MAX) / FADE_MAX;
    step = fade->step;
    Display_SelectBrightnessPlanes(0, ALL_PLANES);
    Display_SelectBrightnessPlanes(1, ALL_PLANES);
    Display_SetPlaneBrightness(0, level);
    Display_SetPlaneBrightness(1, level);
    remaining -= step;
    if (remaining < 0) {
        remaining = 0;
    }
    fade->remaining = remaining;
}

// Leave alpha blending alone. Only modes 2 and 3 change brightness.
void Display_ClearBrightnessMode(s32 engine) {
    s32 control;

    switch (engine) {
    case 0:
        control = REG_BLDCNT;
        if ((u32)(((control & BLEND_MODE_MASK) >> 6) - BLEND_BRIGHTEN) <= 1) {
            REG_BLDCNT = control & (u16)~BLEND_MODE_MASK;
        }
        break;
    case 1:
        control = REG_DB_BLDCNT;
        if ((u32)(((control & BLEND_MODE_MASK) >> 6) - BLEND_BRIGHTEN) <= 1) {
            REG_DB_BLDCNT = control & (u16)~BLEND_MODE_MASK;
        }
        break;
    }
}
#pragma optimize_for_size reset
