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
#define REG_MTX_PUSH (*(vu32 *)0x04000444)
#define REG_MTX_POP (*(vu32 *)0x04000448)
#define REG_MTX_IDENTITY (*(vu32 *)0x04000454)
#define REG_MTX_SCALE (*(vu32 *)0x0400046C)
#define REG_MTX_TRANS (*(vu32 *)0x04000470)
#define REG_NORMAL (*(vu32 *)0x04000484)
#define REG_TEXCOORD (*(vu32 *)0x04000488)
#define REG_VTX_16 (*(vu32 *)0x0400048C)
#define REG_POLYGON_ATTR (*(vu32 *)0x040004A4)
#define REG_TEXIMAGE_PARAM (*(vu32 *)0x040004A8)
#define REG_PLTT_BASE (*(vu32 *)0x040004AC)
#define REG_DIF_AMB (*(vu32 *)0x040004C0)
#define REG_SPE_EMI (*(vu32 *)0x040004C4)
#define REG_LIGHT_VECTOR (*(vu32 *)0x040004C8)
#define REG_LIGHT_COLOR (*(vu32 *)0x040004CC)
#define REG_BEGIN_VTXS (*(vu32 *)0x04000500)
#define REG_END_VTXS (*(vu32 *)0x04000504)
#define REG_SWAP_BUFFERS (*(vu32 *)0x04000540)
#define REG_VIEWPORT (*(vu32 *)0x04000580)

// 2D engine B
#define REG_DB_DISPCNT (*(vu32 *)0x04001000)

#endif // REGISTERS_H
