// Parent-side packet options, pending assignments and shared peer state.
#pragma thumb on

#include "link_assignment.h"

#include "functions.h"

BOOL Link_SendPeerLists(LinkMessageState *state, s32 sender);

void Link_ClearPeerList(LinkMessageState *state)
{
    s32 i;

    for (i = 0; i < LINK_PEER_COUNT; i++) {
        state->present[i] = FALSE;
    }
}

s32 Link_CountPeerList(const LinkMessageState *state)
{
    s32 count = 0;
    s32 i;

    for (i = 0; i < LINK_PEER_COUNT; i++) {
        if (state->present[i]) {
            count++;
        }
    }
    return count;
}

void Link_ScheduleNewPeers(LinkMessageState *state)
{
    u32 added;
    s32 i;

    if (!Link_IsParent()) {
        return;
    }
    added = ~state->connected & Link_GetConnectedPeerMask();
    state->connected = Link_GetConnectedPeerMask();
    for (i = 0; i < LINK_PEER_COUNT; i++) {
        if ((1 << i) & added) {
            Link_ScheduleAssignment(state, i);
        }
    }
}

void Link_RefreshAssignedPeers(LinkMessageState *state)
{
    state->connected = Link_GetConnectedPeerMask();
    state->assigned &= (u8)state->connected;
    Link_ClearUnusedOptions(state);
}

__declspec(noinline) void Link_ResetAssignmentState(LinkMessageState *state)
{
    state->unk_26 = 0;
    state->connected = 0;
    state->assigned = 0;
    state->unk_14 = 0;
    state->sequence = 0;
}

void Link_InitAssignments(LinkMessageState *state)
{
    Link_ResetAssignmentState(state);
    Link_ClearPendingAssignments(state);
    state->localOption = Link_NextPacketOption(state);
    Link_SetPacketOption(state->localOption);
    Link_PauseSend(FALSE);
}

void Link_RenewLocalOption(LinkMessageState *state)
{
    state->localOption = Link_NextPacketOption(state);
    Link_SetPacketOption(state->localOption);
    Link_PauseSend(FALSE);
}

__declspec(noinline) u8 Link_NextPacketOption(LinkMessageState *state)
{
    if (state->lastOption < 255) {
        state->lastOption++;
    } else {
        state->lastOption = 1;
    }
    return state->lastOption;
}

__declspec(noinline) void Link_ClearUnusedOptions(LinkMessageState *state)
{
    s32 assigned = state->assigned;
    s32 i;

    for (i = 0; i < LINK_PEER_COUNT; i++) {
        if (!((1 << i) & assigned)) {
            state->options[i] = 0;
        }
    }
}

u8 Link_GetPeerOption(const LinkMessageState *state, u8 peer)
{
    if (Link_IsParent()) {
        return state->options[peer];
    }
    return state->localOption;
}

__declspec(noinline) void Link_ClearPendingAssignments(LinkMessageState *state)
{
    s32 i;

    for (i = 0; i < LINK_PEER_COUNT; i++) {
        state->pending[i] = 0;
        state->delay[i] = LINK_ASSIGNMENT_DELAY;
    }
    state->pendingCount = 0;
}

__declspec(noinline) void Link_ScheduleAssignment(LinkMessageState *state, u8 peer)
{
    s32 i;

    for (i = 0; i < LINK_PEER_COUNT; i++) {
        if (peer == state->pending[i]) {
            state->delay[i] = LINK_ASSIGNMENT_DELAY;
            return;
        }
        if (!state->pending[i]) {
            // The game appends at the count, even if the empty slot is earlier.
            state->pending[state->pendingCount] = peer;
            state->delay[state->pendingCount] = LINK_ASSIGNMENT_DELAY;
            state->pendingCount++;
            return;
        }
    }
}

__declspec(noinline) BOOL Link_IsAssignmentReady(LinkMessageState *state, u8 index)
{
    BOOL ready = TRUE;

    if (!state->pending[index]) {
        return FALSE;
    }
    if (state->delay[index]) {
        state->delay[index]--;
        ready = FALSE;
    }
    return ready;
}

__declspec(noinline) void Link_AssignPendingPeer(LinkMessageState *state, u8 index)
{
    s32 peer = state->pending[index];

    if (peer) {
        state->options[peer] = Link_NextPacketOption(state);
        Link_SendAssignment(state, state->pending[index], Link_GetLocalPeer(), state->options[state->pending[index]]);
        Link_SetPeerAssigned(state, state->pending[index], TRUE);
        state->pending[index] = 0;
        state->pendingCount--;
    }
}

void Link_ProcessPendingAssignments(LinkMessageState *state)
{
    u8 i;

    for (i = 0; i < LINK_PEER_COUNT; i++) {
        if (Link_IsAssignmentReady(state, i)) {
            Link_AssignPendingPeer(state, i);
            Link_SendPeerLists(state, Link_GetLocalPeer());
        }
    }
}

s32 Link_CountAssignedPeers(const LinkMessageState *state)
{
    s32 mask = state->assigned;
    s32 count = 0;
    s32 i;

    // The original loop uses the mask value itself as the upper bound.
    for (i = 0; i < mask; i++) {
        if ((1 << i) & mask) {
            count++;
        }
    }
    return count;
}

__declspec(noinline) void Link_SetPeerAssigned(LinkMessageState *state, s32 peer, BOOL assigned)
{
    u8 bit = 1 << peer;

    if (assigned) {
        state->assigned |= bit;
    } else {
        state->assigned &= (u8)~bit;
    }
}
