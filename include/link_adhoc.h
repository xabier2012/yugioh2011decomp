#ifndef LINK_ADHOC_H
#define LINK_ADHOC_H

#include "types.h"

#define LINK_AD_HOC_DATA_SIZE    112
#define LINK_AD_HOC_HEADER_SIZE  16
#define LINK_AD_HOC_PAYLOAD_SIZE (LINK_AD_HOC_HEADER_SIZE + LINK_AD_HOC_DATA_SIZE)

typedef void (*LinkAdHocCallback)(void);

typedef struct LinkAdHocParentParams {
    /* 0x00 */ void *data;
    /* 0x04 */ u16 size;
    /* 0x06 */ u16 unk_06;
    /* 0x08 */ u32 group;
    /* 0x0C */ u16 temporaryId;
    /* 0x0E */ u16 unk_0E;
    /* 0x10 */ u16 maxChildren;
    /* 0x12 */ u16 unk_12[3];
    /* 0x18 */ u16 interval;
    /* 0x1A */ u16 unk_1A[12];
    /* 0x32 */ u16 channel;
    /* 0x34 */ u16 parentSendSize;
    /* 0x36 */ u16 childSendSize;
    /* 0x38 */ u16 unk_38[4];
} LinkAdHocParentParams;

BOOL Link_HasAdHocDisconnect(void);
BOOL Link_RecoverAdHocError(void);
s32 Link_StartAdHocScan(void);
BOOL Link_IsAdHocParentAvailable(u32 index);
void Link_CopyAdHocParentData(void *dest, u32 size, u32 index);
s32 Link_AdvertiseAdHocParentData(const void *data, u32 size, s32 unused);
s32 Link_GetAdHocListSize(void);
s32 Link_CountAdHocPeers(void);
s32 Link_ConnectToAdHocParent(u32 index);
s32 Link_StartAdHocParent(void);
BOOL Link_IsAdHocConnected(void);
BOOL Link_IsAdHocBusy(void);
BOOL Link_NeedsAdHocResetOrShutdown(void);
BOOL Link_IsAdHocParent(void);
s32 Link_CancelAdHocScan(void);

s32 Link_DisconnectAdHocPeer(u32 aid);
void Link_RequestAdHocTaskEnd(void);
void Link_SetAdHocEntryState(BOOL enabled);
void Link_SetAdHocConnectCallback(LinkAdHocCallback callback);
void Link_SetAdHocDisconnectCallback(LinkAdHocCallback callback);
BOOL Link_EndAdHocParent(void);
BOOL Link_EndAdHocChild(void);
void Link_SetAdHocPacketOption(u8 option);
void Link_PauseAdHocSend(BOOL paused);

LinkAdHocParentParams *Link_GetAdHocParentParams(void);
void Link_SetAdHocParentData(const void *data, u32 size);

#endif // LINK_ADHOC_H
