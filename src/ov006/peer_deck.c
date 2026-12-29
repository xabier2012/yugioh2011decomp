// The two named decks in overlay 6 message 4.
#pragma optimize_for_size off

#include "ov006/peer_deck.h"

#include "mi.h"

extern void PeerStream_ReadU32(PeerStream *stream, u32 *value);
extern void PeerStream_ReadU8(PeerStream *stream, u8 *value);
extern void PeerStream_ReadU16(PeerStream *stream, u16 *value);
extern void PeerStream_ReadBlock(PeerStream *stream, void *data);
extern void PeerStream_WriteU32(PeerStream *stream, u32 value, u32 bits);
extern void PeerStream_WriteU8(PeerStream *stream, u8 value, u32 bits);
extern void PeerStream_WriteU16(PeerStream *stream, u16 value, u32 bits);
extern void PeerStream_WriteBlock(PeerStream *stream, const void *data, u16 size);

enum { CHUNK_SIZE = 127 };

static inline void ReadDeck(PeerStream *stream, NamedDeck *named)
{
    u8 extraCount, sideCount, mainCount;

    PeerStream_ReadU8(stream, &named->nameLanguage);
    PeerStream_ReadU8(stream, &named->unk_18);
    PeerStream_ReadBlock(stream, named->name);
    PeerStream_ReadU16(stream, &named->markerCid);
    PeerStream_ReadU8(stream, &mainCount);
    PeerStream_ReadU8(stream, &sideCount);
    PeerStream_ReadU8(stream, &extraCount);
    named->deck.mainCount = mainCount;
    named->deck.sideCount = sideCount;
    named->deck.extraCount = extraCount;
    PeerStream_ReadBlock(stream, named->deck.main);
    PeerStream_ReadBlock(stream, named->deck.side);
    PeerStream_ReadBlock(stream, named->deck.extra);
}

static inline u16 TrailerSize(const PeerDeckMessage *message)
{
    u16 count;

    MI_CpuCopy8(message->trailer + 2, &count, sizeof(count));
    return 24 + count * 8;
}

void PeerDeck_Read(PeerDeckMessage *message, PeerStream *stream)
{
    u16 size;
    s32 offset;

    PeerStream_ReadU32(stream, &message->slot);
    ReadDeck(stream, &message->first);
    ReadDeck(stream, &message->second);
    PeerStream_ReadBlock(stream, message->trailer);
    size = TrailerSize(message);
    // The original uses the block writer for the continuation, even on this read path.
    if (size > CHUNK_SIZE) {
        for (offset = CHUNK_SIZE; offset < size; offset += CHUNK_SIZE) {
            s32 left = size - offset;
            if (left > CHUNK_SIZE) {
                left = CHUNK_SIZE;
            }
            PeerStream_WriteBlock(stream, message->trailer + offset, left);
        }
    }
}

static inline void WriteDeck(PeerStream *stream, const NamedDeck *named, BOOL signedCounts)
{
    u8 extraCount, sideCount, mainCount;

    PeerStream_WriteU8(stream, named->nameLanguage, 0);
    PeerStream_WriteU8(stream, named->unk_18, 0);
    PeerStream_WriteBlock(stream, named->name, sizeof(named->name));
    PeerStream_WriteU16(stream, named->markerCid, 0);
    // The first deck passes its counts through signed bytes before writing.
    if (signedCounts) {
        mainCount = (s8)named->deck.mainCount;
        sideCount = (s8)named->deck.sideCount;
        extraCount = (s8)named->deck.extraCount;
    } else {
        mainCount = named->deck.mainCount;
        sideCount = named->deck.sideCount;
        extraCount = named->deck.extraCount;
    }
    PeerStream_WriteU8(stream, mainCount, 0);
    PeerStream_WriteU8(stream, sideCount, 0);
    PeerStream_WriteU8(stream, extraCount, 0);
    PeerStream_WriteBlock(stream, named->deck.main, named->deck.mainCount * sizeof(u16));
    PeerStream_WriteBlock(stream, named->deck.side, sizeof(named->deck.side));
    PeerStream_WriteBlock(stream, named->deck.extra, sizeof(named->deck.extra));
}

void PeerDeck_Write(PeerDeckMessage *message, PeerStream *stream)
{
    u16 size;
    s32 offset;

    PeerStream_WriteU32(stream, message->slot, 0);
    WriteDeck(stream, &message->first, TRUE);
    WriteDeck(stream, &message->second, FALSE);
    size = TrailerSize(message);
    for (offset = 0; offset < size; offset += CHUNK_SIZE) {
        s32 left = size - offset;
        if (left > CHUNK_SIZE) {
            left = CHUNK_SIZE;
        }
        PeerStream_WriteBlock(stream, message->trailer + offset, left);
    }
}
