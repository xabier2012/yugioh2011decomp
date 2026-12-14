#ifndef OVERLAY_SESSION_H
#define OVERLAY_SESSION_H

#include "types.h"

// Eight settings transferred separately by the overlays.
typedef struct {
    /* 0x00 */ u32 unk_00_0 : 1;
    /* 0x00 */ u32 unk_00_1 : 1;
    /* 0x00 */ u32 unk_00_2 : 2;
    /* 0x00 */ u32 unk_00_4 : 2;
    /* 0x00 */ u32 unk_00_6 : 2;
    /* 0x00 */ u32 unk_00_8 : 1;
    /* 0x00 */ u32 unk_00_9 : 1;
    /* 0x00 */ u32 unk_00_10 : 2;
} SessionOptions;

typedef struct {
    /* 0x00 */ s32 unk_00;
    /* 0x04 */ s32 slots[4];
    /* 0x14 */ s32 unk_14;
    /* 0x18 */ s32 unk_18;
    /* 0x1C */ u8 unk_1C[4];
    /* 0x20 */ u32 timerMode;
    /* 0x24 */ s64 startSeconds;
    /* 0x2C */ u32 unk_2C;
    /* 0x30 */ u32 unk_30;
    /* 0x34 */ u32 unk_34;
    /* 0x38 */ u32 unk_38;
    /* 0x3C */ SessionOptions options;
    /* 0x40 */ u32 unk_40;
} OverlaySession; // size 0x44

extern OverlaySession sOverlaySession;

void OverlaySession_ClearOptions(OverlaySession *session);
OverlaySession *OverlaySession_Init(OverlaySession *session);
s32 OverlaySession_GetField00(void);
void OverlaySession_SetField00(s32 value);
void OverlaySession_SetSlot(s32 index, s32 value);
s32 OverlaySession_GetSlot(s32 index);
void OverlaySession_SetField14(s32 value);
s32 OverlaySession_GetField14(void);
void OverlaySession_SetField18(s32 value);
s32 OverlaySession_GetField18(void);
void OverlaySession_SetTimer(u32 mode, s64 seconds);
u32 OverlaySession_GetTimerMode(void);
s64 OverlaySession_GetStartSeconds(void);
void OverlaySession_SetField2C(u32 value);
u32 OverlaySession_GetField2C(void);
void OverlaySession_SetField30(u32 value);
u32 OverlaySession_GetField30(void);
void OverlaySession_SetField34(u32 value);
u32 OverlaySession_GetField34(void);
void OverlaySession_SetField38(u32 value);
u32 OverlaySession_GetField38(void);
void OverlaySession_SetOptions(SessionOptions *options);
void OverlaySession_GetOptions(SessionOptions *options);
void OverlaySession_SetField40(u32 value);
u32 OverlaySession_GetField40(void);

#endif // OVERLAY_SESSION_H
