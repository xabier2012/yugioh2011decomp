#ifndef TWL_OS_H
#define TWL_OS_H

// TwlSDK OS functions, declared from what the binary shows (docs/arm9_main.md). Only the ones
// used by game code or exercised in the linked checks.

#include "types.h"

#define OS_IE_V_BLANK (1u << 0)
#define OS_IE_FIFO_RECV (1u << 18)
void OS_WaitVBlankIntr(void);
void OS_Sleep(u32 milliseconds);
void OS_SetIrqFunction(u32 mask, void (*handler)(void));
u32 OS_SetIrqMask(u32 mask);
u32 OS_EnableIrqMask(u32 mask);
u32 OS_EnableInterrupts(void);
u32 OS_DisableInterrupts(void);
u32 OS_RestoreInterrupts(u32 mask);

// Lock IDs 0x40-0x7F for the card and cartridge buses. OS_GetLockID returns -3 when none is
// free.
s32 OS_GetLockID(void);
void OS_ReleaseLockID(u16 lockId);

// Slot-2 cartridge bus. Unlock returns -2 for a different owner.
s32 OS_LockCartridge(u16 lockId);
s32 OS_UnlockCartridge(u16 lockId);

// sprintf. The formatter behind it is the game's own OS_VSNPrintf (0x02007690), not the SDK's.
s32 OS_SPrintf(char *dest, const char *format, ...);

// Data cache: writes back the lines that cover `size` bytes from `addr` (ARM code).
void DC_StoreRange(const void *addr, u32 size);
void DC_StoreAll(void);
// Drain the write buffer, clean and invalidate each covered cache line.
void DC_FlushRange(const void *addr, u32 size);

// Timer 0 extended by the overflow counter.
u64 OS_GetTick(void);

// The first byte is the owner's language. The two strings have room for a terminator.
typedef struct {
    /* 0x00 */ u8 language;
    /* 0x01 */ u8 favoriteColor;
    /* 0x02 */ u8 birthdayMonth;
    /* 0x03 */ u8 birthdayDay;
    /* 0x04 */ u16 nickname[11];
    /* 0x1A */ u16 nicknameLength;
    /* 0x1C */ u16 comment[27];
    /* 0x52 */ u16 commentLength;
} OSOwnerInfo; // size 0x54

void OS_GetOwnerInfo(OSOwnerInfo *info);
u32 OS_GetConsoleType(void);
void *OS_GetArenaHi(s32 arena);
void *OS_GetArenaLo(s32 arena);

void OS_Terminate(void);

#endif // TWL_OS_H
