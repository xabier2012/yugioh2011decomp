#ifndef OV006_PEER_DECK_H
#define OV006_PEER_DECK_H

#include "deck.h"

typedef struct PeerStream PeerStream;

typedef struct {
    /* 0x000 */ u8 unk_000[8];
    /* 0x008 */ u32 slot;
    /* 0x00C */ NamedDeck first;
    /* 0x0E8 */ NamedDeck second;
    /* 0x1C4 */ u8 trailer[0x248];
} PeerDeckMessage;

void PeerDeck_Read(PeerDeckMessage *message, PeerStream *stream);
void PeerDeck_Write(PeerDeckMessage *message, PeerStream *stream);

#endif // OV006_PEER_DECK_H
