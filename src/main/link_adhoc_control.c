// Ad-hoc task controls and shutdown. Earlier task routines still link
// from the original object.
#pragma thumb on

#include "functions.h"
#include "link_adhoc.h"
#include "variables.h"

s32 KtNetAdHoc_EndParent(KtNetAdHocContext *ctx);
s32 KtNetAdHoc_EndChild(KtNetAdHocContext *ctx);
s32 KtNetAdHoc_SetEntryState(KtNetAdHocContext *ctx, BOOL enabled);
void KtNetAdHoc_SetSendBuffer(KtNetAdHocContext *ctx, const void *data, u32 size);
s32 KtNetAdHoc_DisconnectChildren(KtNetAdHocContext *ctx, u16 mask);
s32 KtNetAdHoc_Disconnect(KtNetAdHocContext *ctx, u16 aid);

s32 Link_DisconnectAdHocPeer(u32 aid)
{
    s32 result;

    if (sLinkAdHocTask->parent) {
        result = KtNetAdHoc_DisconnectChildren(KtNetAdHoc_GetContext(), 1u << aid);
    } else {
        result = KtNetAdHoc_Disconnect(KtNetAdHoc_GetContext(), 0);
    }
    if (result == 0) {
        return 0;
    }
    return -1;
}

void Link_RequestAdHocTaskEnd(void)
{
    if (sLinkAdHocTask != NULL) {
        KtNetAdHocContext *ctx;

        sLinkAdHocTask->endRequested = TRUE;
        ctx = KtNetAdHoc_GetContext();
        if (ctx != NULL) {
            KtNetAdHoc_WaitForIdle(ctx);
        }
    }
}

void Link_SetAdHocEntryState(BOOL enabled)
{
    if (KtNetAdHoc_GetContext() != NULL) {
        KtNetAdHoc_SetEntryState(KtNetAdHoc_GetContext(), enabled);
    }
}

void Link_SetAdHocConnectCallback(LinkAdHocCallback callback)
{
    if (sLinkAdHocTask != NULL) {
        sLinkAdHocTask->onConnect = callback;
    }
}

void Link_SetAdHocDisconnectCallback(LinkAdHocCallback callback)
{
    if (sLinkAdHocTask != NULL) {
        sLinkAdHocTask->onDisconnect = callback;
    }
}

// Both roles report success when there is no context or no shutdown started.
// Only a failed wait returns FALSE. Clear the queued packet after a successful wait.
BOOL Link_EndAdHocParent(void)
{
    BOOL started = FALSE;

    sLinkAdHocTask->parent = FALSE;
    if (KtNetAdHoc_GetContext() != NULL) {
        if (KtNetAdHoc_EndParent(KtNetAdHoc_GetContext()) >= 0) {
            started = TRUE;
        }
        if (started) {
            if (KtNetAdHoc_WaitForIdle(KtNetAdHoc_GetContext()) == 0) {
                KtNetAdHoc_SetSendBuffer(KtNetAdHoc_GetContext(), NULL, 0);
                return TRUE;
            }
            return FALSE;
        }
    }
    return TRUE;
}

BOOL Link_EndAdHocChild(void)
{
    if (KtNetAdHoc_GetContext() != NULL) {
        BOOL started = KtNetAdHoc_EndChild(KtNetAdHoc_GetContext()) >= 0 ? TRUE : FALSE;
        if (started) {
            if (KtNetAdHoc_WaitForIdle(KtNetAdHoc_GetContext()) == 0) {
                KtNetAdHoc_SetSendBuffer(KtNetAdHoc_GetContext(), NULL, 0);
                return TRUE;
            }
            return FALSE;
        }
    }
    return TRUE;
}

void Link_SetAdHocPacketOption(u8 option)
{
    if (sLinkAdHocTask != NULL) {
        sLinkAdHocTask->packetOption = option;
    }
}

void Link_PauseAdHocSend(BOOL paused)
{
    if (sLinkAdHocTask != NULL) {
        sLinkAdHocTask->sendPaused = paused;
    }
}
