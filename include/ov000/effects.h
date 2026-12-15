// Display effects shared by the startup and utility overlays.
#ifndef OV000_EFFECTS_H
#define OV000_EFFECTS_H

#include "types.h"

void Display_ResetEffects(void);
void Display_WriteWindow(s32 engine, s32 window, s32 inside, s32 outside);
void Display_SetWindowMask(s32 engine, s32 windows);
void Display_EnablePlanes(s32 engine, s32 planes);
void Display_SelectBrightnessPlanes(s32 engine, s32 planes);
void Display_SetPlaneBrightness(s32 engine, s32 level);
BOOL Display_IsFadeIdle(void);
void Display_StartFade(s32 mode, s32 duration);
void Display_UpdateFade(void);
void Display_ClearBrightnessMode(s32 engine);
void Display_ApplyEffects(void);

#endif // OV000_EFFECTS_H
