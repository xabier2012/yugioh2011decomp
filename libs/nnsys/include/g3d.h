#ifndef NNSYS_G3D_H
#define NNSYS_G3D_H

// NitroSystem 3D library (NNS_G3d), declared from what the binary shows (docs/arm9_main.md).
// Only the functions that decompiled code calls.

#include "types.h"

// Calls G3X_Init, sets up the library's global state and makes the geometry FIFO interrupt
// fire when it is less than half full.
void NNS_G3dInit(void);

#endif // NNSYS_G3D_H
