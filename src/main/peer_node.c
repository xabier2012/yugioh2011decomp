#pragma thumb on

#include "ov006/peer_list.h"

// Only the first name byte is cleared. The option bytes and trailer are left alone.
void PeerProfile_Reset(PeerProfile *profile)
{
    profile->state = 0;
    profile->appearance = 0;
    profile->facePartColor = 0;
    profile->thirdPartColor = 0;
    profile->nameLanguage = 0;
    profile->unk_15 = -1;
    profile->unk_10 = 0;
    profile->name.text[0] = 0;
    profile->unk_04 = 0;
}

void PeerList_ResetNode(PeerListNode *node)
{
    PeerProfile_Reset(&node->profile);
    node->index = -1;
    node->remaining = -1;
    node->next = NULL;
}
