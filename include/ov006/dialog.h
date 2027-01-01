#ifndef OV006_DIALOG_H
#define OV006_DIALOG_H

#include "types.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x2C];
    /* 0x2C */ s32 state;
    /* 0x30 */ u8 unk_30[4];
    /* 0x34 */ s32 choice;
} DownloadDialog;

extern DownloadDialog data_ov006_02258f6c;
extern void func_ov006_02191f94(DownloadDialog *dialog, const char *text, s32 mode);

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
