// Ad-hoc discovery, connection and error handling. The call that disconnects
// all peers still links from the original object between this file and link_adhoc_control.c.
#pragma thumb on

#include "link_adhoc.h"

#include "functions.h"
#include "mi.h"
#include "os.h"
#include "variables.h"

#define LINK_AD_HOC_PARENT_COUNT  32
#define LINK_AD_HOC_VISIBLE_TICKS 15
#define LINK_AD_HOC_PLAYER_COUNT  4

enum {
    LINK_ROLE_INACTIVE,
    LINK_ROLE_PARENT,
    LINK_ROLE_CHILD,
};

enum {
    LINK_RECOVERY_NONE,
    LINK_RECOVERY_RESET,
    LINK_RECOVERY_CLEAR,
    LINK_RECOVERY_SHUTDOWN,
};

// Only the prefix through the last scan payload is needed by these callers.
struct KtNetAdHocContext {
    /* 0x000 */ s32 status;
    /* 0x004 */ s32 target;
    /* 0x008 */ s32 previousStatus;
    /* 0x00C */ s32 activeRole;
    /* 0x010 */ s32 pending;
    /* 0x014 */ s32 error;
    /* 0x018 */ u32 recovery;
    /* 0x01C */ s32 errorCode;
    /* 0x020 */ u16 peerMask;
    /* 0x022 */ u16 skippedChannels;
    /* 0x024 */ u8 unk_024[0x120 - 0x24];
    /* 0x120 */ u16 visibleMask;
    /* 0x122 */ u16 capacity;
    /* 0x124 */ u16 timers[LINK_AD_HOC_PARENT_COUNT];
    /* 0x164 */ u8 unk_164[0x700 - 0x164];
    /* 0x700 */ u8 parentData[LINK_AD_HOC_PARENT_COUNT][LINK_AD_HOC_PAYLOAD_SIZE];
};

s32 KtNetAdHoc_RecoverError(KtNetAdHocContext *ctx);
s32 KtNetAdHoc_GetError(KtNetAdHocContext *ctx, u32 *kind, s32 *code);
void KtNetAdHoc_DisableAutoConnect(KtNetAdHocContext *ctx);
s32 KtNetAdHoc_StartChild(KtNetAdHocContext *ctx);
u16 KtNetAdHoc_GetPeerMask(KtNetAdHocContext *ctx);
s32 KtNetAdHoc_ConnectToParent(KtNetAdHocContext *ctx, u16 index, const void *data);
s32 KtNetAdHoc_StartParent(KtNetAdHocContext *ctx);
s32 KtNetAdHoc_GetActiveRole(KtNetAdHocContext *ctx);
BOOL KtNetAdHoc_IsIdle(KtNetAdHocContext *ctx);
s32 KtNetAdHoc_CancelScan(KtNetAdHocContext *ctx);

BOOL Link_HasAdHocDisconnect(void)
{
    if (sLinkAdHocTask == NULL) {
        return FALSE;
    }
    if (sLinkAdHocTask->disconnected) {
        return TRUE;
    }
    return FALSE;
}

BOOL Link_RecoverAdHocError(void)
{
    s32 result = KtNetAdHoc_RecoverError(KtNetAdHoc_GetContext());

    if (sLinkAdHocTask != NULL) {
        sLinkAdHocTask->disconnected = FALSE;
    }
    if (result == 0) {
        return TRUE;
    }
    return FALSE;
}

s32 Link_StartAdHocScan(void)
{
    KtNetAdHoc_DisableAutoConnect(KtNetAdHoc_GetContext());
    return KtNetAdHoc_StartChild(KtNetAdHoc_GetContext());
}

BOOL Link_IsAdHocParentAvailable(u32 index)
{
    if (KtNetAdHoc_GetContext()->timers[(u16)index] >= LINK_AD_HOC_VISIBLE_TICKS) {
        return TRUE;
    }
    return FALSE;
}

void Link_CopyAdHocParentData(void *dest, u32 size, u32 index)
{
    u8 data[LINK_AD_HOC_PAYLOAD_SIZE];

    if (dest == NULL) {
        OS_Terminate();
    }
    if (!Link_IsAdHocParentAvailable(index)) {
        MI_CpuFill8(dest, 0, size);
    } else {
        MI_CpuCopy8(KtNetAdHoc_GetContext()->parentData[(u16)index], data, sizeof(data));
        MI_CpuCopy8(data + LINK_AD_HOC_HEADER_SIZE, dest, size);
    }
}

s32 Link_AdvertiseAdHocParentData(const void *data, u32 size, s32 unused)
{
    Link_SetAdHocParentData(data, size);
    return 0;
}

// Holes below the highest visible entry still count.
s32 Link_GetAdHocListSize(void)
{
    s32 size = 0;
    u16 i;

    for (i = 0; i < LINK_AD_HOC_PARENT_COUNT; i++) {
        if (Link_IsAdHocParentAvailable(i)) {
            size = i + 1;
        }
    }
    return size;
}

s32 Link_CountAdHocPeers(void)
{
    u16 mask = KtNetAdHoc_GetPeerMask(KtNetAdHoc_GetContext());
    s32 count = 0;
    s32 i;

    for (i = 0; i < LINK_AD_HOC_PLAYER_COUNT; i++) {
        if (mask & (1 << i)) {
            count++;
        }
    }
    return count;
}

s32 Link_ConnectToAdHocParent(u32 index)
{
    LinkAdHocTask *task = sLinkAdHocTask;
    s32 result;

    task->parent = FALSE;
    task->disconnected = FALSE;
    if (Link_IsAdHocParentAvailable(index)) {
        result = KtNetAdHoc_ConnectToParent(KtNetAdHoc_GetContext(), index, NULL);
    } else {
        result = -1;
    }
    if (result == 0) {
        return 0;
    }
    return -1;
}

s32 Link_StartAdHocParent(void)
{
    LinkAdHocTask *task = sLinkAdHocTask;

    task->parent = TRUE;
    task->disconnected = FALSE;
    if (KtNetAdHoc_StartParent(KtNetAdHoc_GetContext()) == 0
        && KtNetAdHoc_WaitForIdle(KtNetAdHoc_GetContext()) == 0) {
        return 0;
    }
    return -1;
}

BOOL Link_IsAdHocConnected(void)
{
    BOOL connected;

    switch (KtNetAdHoc_GetActiveRole(KtNetAdHoc_GetContext())) {
    case LINK_ROLE_INACTIVE:
        connected = FALSE;
        break;
    case LINK_ROLE_PARENT:
        connected = KtNetAdHoc_GetPeerMask(KtNetAdHoc_GetContext()) != 0 ? TRUE : FALSE;
        break;
    case LINK_ROLE_CHILD:
        connected = TRUE;
        break;
    default:
        OS_Terminate();
        break;
    }
    return connected;
}

BOOL Link_IsAdHocBusy(void)
{
    if (!KtNetAdHoc_IsIdle(KtNetAdHoc_GetContext())) {
        return TRUE;
    }
    return FALSE;
}

BOOL Link_NeedsAdHocResetOrShutdown(void)
{
    u32 kind;
    s32 code;

    KtNetAdHoc_GetError(KtNetAdHoc_GetContext(), &kind, &code);
    switch (kind) {
    case LINK_RECOVERY_NONE:
    case LINK_RECOVERY_CLEAR:
        return FALSE;
    case LINK_RECOVERY_RESET:
    case LINK_RECOVERY_SHUTDOWN:
        return TRUE;
    default:
        OS_Terminate();
        return FALSE;
    }
}

BOOL Link_IsAdHocParent(void)
{
    return sLinkAdHocTask->parent;
}

s32 Link_CancelAdHocScan(void)
{
    KtNetAdHoc_CancelScan(KtNetAdHoc_GetContext());
    // A switch keeps the two separate returns in the Thumb code.
    switch (KtNetAdHoc_WaitForIdle(KtNetAdHoc_GetContext())) {
    case 0:
        return 0;
    default:
        return -1;
    }
}
