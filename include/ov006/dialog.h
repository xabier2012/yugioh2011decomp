#ifndef OV006_DIALOG_H
#define OV006_DIALOG_H

#include "types.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x2C];
    /* 0x2C */ s32 state;
    /* 0x30 */ s32 pressed;
    /* 0x34 */ s32 choice;
    /* 0x38 */ s32 buttonWidth;
    /* 0x3C */ s32 height;
    /* 0x40 */ s32 buttonY;
    /* 0x44 */ s32 timer;
    /* 0x48 */ u32 planes;
    /* 0x4C */ u16 flash;
    /* 0x4E */ u16 mode;
    /* 0x50 */ u8 unk_50[0x6C - 0x50];
    /* 0x6C */ u32 paletteOffset;
    /* 0x70 */ u8 unk_70[0xC8 - 0x70];
    /* 0xC8 */ u16 colors[2];
} DownloadDialog;

extern DownloadDialog data_ov006_02258f6c;
BOOL LinkDialog_Show(DownloadDialog *dialog, const char *text, s32 mode);
void LinkDialog_Close(DownloadDialog *dialog);
BOOL LinkDialog_Shutdown(DownloadDialog *dialog);
BOOL func_ov006_02192024(DownloadDialog *dialog);
BOOL LinkDialog_DrawButtons(DownloadDialog *dialog);
void LinkDialog_SetScroll(DownloadDialog *dialog, s32 y);

static inline BOOL DialogBusy(void)
{
    switch (data_ov006_02258f6c.state) {
    default:
        return TRUE;
    case 0:
        return FALSE;
    }
}

#endif // OV006_DIALOG_H
