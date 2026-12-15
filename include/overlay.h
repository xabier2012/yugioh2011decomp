#ifndef OVERLAY_H
#define OVERLAY_H

#include "types.h"

typedef s32 (*OverlayCallback)(void);
typedef void (*VBlankCallback)(void);

// These are request indices. The loader translates them to ROM overlay IDs.
#define OVERLAY_NO_SECOND (-1)

void Overlay_SetCallback(OverlayCallback callback);
void Overlay_SetVBlankCallback(VBlankCallback callback);
void Overlay_SetSecondVBlankCallback(VBlankCallback callback);
void Overlay_SetThirdVBlankCallback(VBlankCallback callback);
void Overlay_ClearVBlankCallback(void);
void Overlay_SetScanlineCallback(OverlayCallback callback);
void Overlay_RequestTransition(s32 firstIndex, s32 secondIndex, OverlayCallback callback);
void Overlay_ApplyTransition(void);
void Overlay_Init(void);
BOOL Overlay_LoadByIndex(s32 index);
void Overlay_LoadRequested(void);
void Overlay_UnloadExtra(void);
void Overlay_LoadExtra(s32 first, s32 second);

#endif // OVERLAY_H
