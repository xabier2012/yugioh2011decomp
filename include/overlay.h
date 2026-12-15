#ifndef OVERLAY_H
#define OVERLAY_H

#include "types.h"

typedef s32 (*OverlayCallback)(void);

// These are request indices. The loader translates them to ROM overlay IDs.
#define OVERLAY_NO_SECOND (-1)

void Overlay_RequestTransition(s32 firstIndex, s32 secondIndex, OverlayCallback callback);
void Overlay_ApplyTransition(void);

#endif // OVERLAY_H
