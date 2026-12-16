#ifndef OVERLAY_H
#define OVERLAY_H

#include "types.h"

typedef s32 (*OverlayCallback)(void);
typedef void (*VBlankCallback)(void);

// These are request indices. The loader translates them to ROM overlay IDs.
#define OVERLAY_NO_SECOND (-1)
#define OVERLAY_DUEL_SECOND 4

typedef struct {
    /* 0x00 */ s32 id;
    /* 0x04 */ BOOL noDma;
} OverlayEntry;

extern OverlayEntry gOverlayEntries[];

typedef struct {
    /* 0x00 */ void *heap;
    /* 0x04 */ s32 previousIndex;
} OverlayContext;

extern OverlayContext gOverlayContext[];

// Absolute symbols supplied by the linker for FS_LoadOverlayInfo.
extern const char OVERLAY_5_ID[];
extern const char OVERLAY_49_ID[];

void Overlay_SetCallback(OverlayCallback callback);
void Overlay_SetVBlankCallback(VBlankCallback callback);
void Overlay_SetSecondVBlankCallback(VBlankCallback callback);
void Overlay_SetThirdVBlankCallback(VBlankCallback callback);
void Overlay_ClearVBlankCallback(void);
void Overlay_SetScanlineCallback(OverlayCallback callback);
void Overlay_RequestTransition(s32 firstIndex, s32 secondIndex, OverlayCallback callback);
void Overlay_ApplyTransition(void);
void Overlay_ConfigureHeap(BOOL reserveOverlays);
void Overlay_Init(void);
BOOL Overlay_LoadByIndex(s32 index);
void Overlay_LoadRequested(void);
void Overlay_UnloadExtra(void);
void Overlay_LoadExtra(s32 first, s32 second);
void Overlay_UnloadDuelSecond(void);
void Overlay_RestoreDuelSecond(void);
s32 Overlay_GetModelState(void);
void Overlay_SetModelState2(void);
void Overlay_SetModelState1(void);
void Overlay_LoadModels(void);
void Overlay_UnloadModels(void);

s32 func_ov042_0215cfbc(void);

#endif // OVERLAY_H
