#ifndef LINK_PROFILE_H
#define LINK_PROFILE_H

#include "ov006/peer_records.h"

BOOL Link_SendProfile(const PeerProfile *profile);
BOOL Link_ReadPeerProfile(s32 index, PeerProfile *out);
s32 Link_GetProfileSpan(void);

#endif // LINK_PROFILE_H
