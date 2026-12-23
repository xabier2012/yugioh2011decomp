#ifndef SAVE_NOTICE_H
#define SAVE_NOTICE_H

#include "types.h"

void SaveNotice_Draw(s32 notice);
void Display_SetScreenSwap(u32 swap);
void Display_SetMainBG1(u32 size, u32 colors, u32 screen, u32 chars, u32 palette);
void Display_SetSubBG1(u32 size, u32 colors, u32 screen, u32 chars, u32 palette);
void SaveNotice_HaltOnReadError(void);
void SaveNotice_HaltOnWriteError(void);
BOOL SaveNotice_RecoverCorruptData(void);
BOOL SaveNotice_WaitForWifiAcknowledgement(void);
BOOL SaveNotice_WaitForWifiButton(void);

#endif // SAVE_NOTICE_H
