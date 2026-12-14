// State shared by overlays 6 and 17. The timer is compared with the current RTC in overlay 6.
#pragma thumb on

#include "overlay_session.h"

OverlaySession sOverlaySession;

// Only the low twelve bits belong to the options.
void OverlaySession_ClearOptions(OverlaySession *session) {
    session->options.unk_00_0 = 0;
    session->options.unk_00_1 = 0;
    session->options.unk_00_2 = 0;
    session->options.unk_00_4 = 0;
    session->options.unk_00_6 = 0;
    session->options.unk_00_8 = 0;
    session->options.unk_00_9 = 0;
    session->options.unk_00_10 = 0;
}

// Initializes the four slots to -1. The time itself is set only when the timer is started.
OverlaySession *OverlaySession_Init(OverlaySession *session) {
    s32 i;

    session->unk_00 = 0;
    session->unk_14 = 0;
    for (i = 0; i < 4; i++) {
        session->slots[i] = -1;
    }
    session->timerMode = 0;
    session->unk_2C = 0;
    session->unk_30 = 0;
    session->unk_34 = 0;
    session->unk_38 = 0;
    OverlaySession_ClearOptions(session);
    session->unk_40 = 0;
    return session;
}

s32 OverlaySession_GetField00(void) {
    return sOverlaySession.unk_00;
}

void OverlaySession_SetField00(s32 value) {
    sOverlaySession.unk_00 = value;
}

void OverlaySession_SetSlot(s32 index, s32 value) {
    sOverlaySession.slots[index] = value;
}

s32 OverlaySession_GetSlot(s32 index) {
    return sOverlaySession.slots[index];
}

void OverlaySession_SetField14(s32 value) {
    sOverlaySession.unk_14 = value;
}

s32 OverlaySession_GetField14(void) {
    return sOverlaySession.unk_14;
}

void OverlaySession_SetField18(s32 value) {
    sOverlaySession.unk_18 = value;
}

s32 OverlaySession_GetField18(void) {
    return sOverlaySession.unk_18;
}

void OverlaySession_SetTimer(u32 mode, s64 seconds) {
    sOverlaySession.timerMode = mode;
    sOverlaySession.startSeconds = seconds;
}

u32 OverlaySession_GetTimerMode(void) {
    return sOverlaySession.timerMode;
}

s64 OverlaySession_GetStartSeconds(void) {
    return sOverlaySession.startSeconds;
}

void OverlaySession_SetField2C(u32 value) {
    sOverlaySession.unk_2C = value;
}

u32 OverlaySession_GetField2C(void) {
    return sOverlaySession.unk_2C;
}

void OverlaySession_SetField30(u32 value) {
    sOverlaySession.unk_30 = value;
}

u32 OverlaySession_GetField30(void) {
    return sOverlaySession.unk_30;
}

void OverlaySession_SetField34(u32 value) {
    sOverlaySession.unk_34 = value;
}

u32 OverlaySession_GetField34(void) {
    return sOverlaySession.unk_34;
}

void OverlaySession_SetField38(u32 value) {
    sOverlaySession.unk_38 = value;
}

u32 OverlaySession_GetField38(void) {
    return sOverlaySession.unk_38;
}

void OverlaySession_SetOptions(SessionOptions *options) {
    if (options != NULL) {
        sOverlaySession.options.unk_00_0 = options->unk_00_0;
        sOverlaySession.options.unk_00_1 = options->unk_00_1;
        sOverlaySession.options.unk_00_2 = options->unk_00_2;
        sOverlaySession.options.unk_00_4 = options->unk_00_4;
        sOverlaySession.options.unk_00_6 = options->unk_00_6;
        sOverlaySession.options.unk_00_8 = options->unk_00_8;
        sOverlaySession.options.unk_00_9 = options->unk_00_9;
        sOverlaySession.options.unk_00_10 = options->unk_00_10;
    }
}

void OverlaySession_GetOptions(SessionOptions *options) {
    if (options != NULL) {
        options->unk_00_0 = sOverlaySession.options.unk_00_0;
        options->unk_00_1 = sOverlaySession.options.unk_00_1;
        options->unk_00_2 = sOverlaySession.options.unk_00_2;
        options->unk_00_4 = sOverlaySession.options.unk_00_4;
        options->unk_00_6 = sOverlaySession.options.unk_00_6;
        options->unk_00_8 = sOverlaySession.options.unk_00_8;
        options->unk_00_9 = sOverlaySession.options.unk_00_9;
        options->unk_00_10 = sOverlaySession.options.unk_00_10;
    }
}

void OverlaySession_SetField40(u32 value) {
    sOverlaySession.unk_40 = value;
}

u32 OverlaySession_GetField40(void) {
    return sOverlaySession.unk_40;
}
