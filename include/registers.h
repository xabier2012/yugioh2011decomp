#ifndef REGISTERS_H
#define REGISTERS_H

// Hardware I/O registers used by game code, named as in GBATEK. Only the registers that
// decompiled code touches are listed; the address is all that the binary shows.

#include "types.h"

#define REG_VCOUNT (*(vu16 *)0x04000006)
#define REG_KEYINPUT (*(vu16 *)0x04000130)
#define REG_IME (*(vu16 *)0x04000208)
#define REG_IE (*(vu32 *)0x04000210)
#define REG_POWCNT1 (*(vu16 *)0x04000304)
#define POWER_GRAPHICS 0x020E
#define POWER_SWAP_DISPLAYS 0x8000

// CPU mappings for LCDC VRAM, object attributes and standard palettes.
#define VRAM_LCDC ((void *)0x06800000)
#define VRAM_LCDC_SIZE 0xA4000
#define MAIN_OAM ((void *)0x07000000)
#define SUB_OAM ((void *)0x07000400)
#define OAM_SIZE 0x400
#define MAIN_PALETTE ((void *)0x05000000)
#define SUB_PALETTE ((void *)0x05000400)
#define PALETTE_SIZE 0x400

// 2D engine A
#define REG_DISPCNT (*(vu32 *)0x04000000)
#define REG_BG0CNT (*(vu16 *)0x04000008)
#define REG_BG1CNT (*(vu16 *)0x0400000A)
#define REG_BG2CNT (*(vu16 *)0x0400000C)
#define REG_BG3CNT (*(vu16 *)0x0400000E)
#define REG_BG_SCROLL ((vu32 *)0x04000010) // paired horizontal and vertical offsets per BG
#define REG_WIN0H (*(vu16 *)0x04000040)
#define REG_WIN1H (*(vu16 *)0x04000042)
#define REG_WIN0V (*(vu16 *)0x04000044)
#define REG_WIN1V (*(vu16 *)0x04000046)
#define REG_WININ (*(vu16 *)0x04000048)
#define REG_WINOUT (*(vu16 *)0x0400004A)
#define REG_BLDCNT (*(vu16 *)0x04000050)
#define REG_BLDALPHA (*(vu16 *)0x04000052)
#define REG_MASTER_BRIGHT (*(vu16 *)0x0400006C)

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
#define REG_DB_BG0CNT (*(vu16 *)0x04001008)
#define REG_DB_BG1CNT (*(vu16 *)0x0400100A)
#define REG_DB_BG2CNT (*(vu16 *)0x0400100C)
#define REG_DB_BG3CNT (*(vu16 *)0x0400100E)
#define REG_DB_BG_SCROLL ((vu32 *)0x04001010)
#define REG_DB_WIN0H (*(vu16 *)0x04001040)
#define REG_DB_WIN1H (*(vu16 *)0x04001042)
#define REG_DB_WIN0V (*(vu16 *)0x04001044)
#define REG_DB_WIN1V (*(vu16 *)0x04001046)
#define REG_DB_WININ (*(vu16 *)0x04001048)
#define REG_DB_WINOUT (*(vu16 *)0x0400104A)
#define REG_DB_BLDCNT (*(vu16 *)0x04001050)
#define REG_DB_MASTER_BRIGHT (*(vu16 *)0x0400106C)

#endif // REGISTERS_H
