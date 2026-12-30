#ifndef OV006_PEER_IMPORT_H
#define OV006_PEER_IMPORT_H

#include "duelist.h"

typedef struct PeerExchange PeerExchange;

typedef struct {
    /* 0x00 */ BOOL (*callback)(PeerExchange *exchange);
    /* 0x04 */ u32 unk_04;
} PeerStep;

struct PeerExchange {
    /* 0x00 */ u8 unk_00[0x10];
    /* 0x10 */ s32 slot;
    /* 0x14 */ s32 mode;
    /* 0x18 */ u32 unk_18;
    /* 0x1C */ u8 unk_1C[0x38 - 0x1C];
    /* 0x38 */ PeerStep step;
    /* 0x40 */ u8 unk_40[4];
    /* 0x44 */ u16 limitListId;
    /* 0x46 */ u8 unk_46[2];
    /* 0x48 */ u32 limitListCrc;
};

void Peer_PublishProfile(PeerExchange *exchange, u32 state, u32 value);
BOOL Duelist_PrepareLocalPeer(PeerExchange *exchange);
s32 Duelist_ImportPeer(s32 unused, const Duelist *duelist, const NamedDeck *deck, s32 unused3, s32 unused4);
BOOL Duelist_CommitPeerProfile(void);

#endif // OV006_PEER_IMPORT_H
