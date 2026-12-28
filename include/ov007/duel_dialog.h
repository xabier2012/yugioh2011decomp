#ifndef OV007_DUEL_DIALOG_H
#define OV007_DUEL_DIALOG_H

#include "types.h"

typedef struct {
    /* 0x00 */ s32 phase;
    /* 0x04 */ BOOL active;
    /* 0x08 */ BOOL touching;
    /* 0x0C */ s32 choice;
    /* 0x10 */ s32 height;
    /* 0x14 */ s32 buttonY;
    /* 0x18 */ s32 tick;
    /* 0x1C */ s32 wait;
    /* 0x20 */ u16 blink;
    /* 0x22 */ u16 flags;
    /* 0x24 */ s32 unk_24;
    /* 0x28 */ BOOL confirm;
    /* 0x2C */ BOOL forceYes;
    /* 0x30 */ BOOL forceNo;
} DuelDialog;

BOOL DuelDialog_Hide(DuelDialog *dialog);
BOOL DuelDialog_Update(DuelDialog *dialog);

#endif // OV007_DUEL_DIALOG_H
