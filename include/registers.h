#ifndef REGISTERS_H
#define REGISTERS_H

// Hardware I/O registers used by game code, named as in GBATEK. Only the registers that
// decompiled code touches are listed; the address is all that the binary shows.

#include "types.h"

// 2D engine A
#define REG_DISPCNT (*(vu32 *)0x04000000)
#define REG_BG0CNT (*(vu16 *)0x04000008)

// 3D engine
#define REG_DISP3DCNT (*(vu16 *)0x04000060)
#define REG_MTX_MODE (*(vu32 *)0x04000440)
#define REG_MTX_IDENTITY (*(vu32 *)0x04000454)
#define REG_LIGHT_VECTOR (*(vu32 *)0x040004C8)
#define REG_LIGHT_COLOR (*(vu32 *)0x040004CC)
#define REG_SWAP_BUFFERS (*(vu32 *)0x04000540)
#define REG_VIEWPORT (*(vu32 *)0x04000580)

// 2D engine B
#define REG_DB_DISPCNT (*(vu32 *)0x04001000)

#endif // REGISTERS_H
