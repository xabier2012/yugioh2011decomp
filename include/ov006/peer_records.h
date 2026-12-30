#ifndef OV006_PEER_RECORDS_H
#define OV006_PEER_RECORDS_H

#include "save_lists.h"

typedef struct {
    /* 0x00 */ u8 pending;
    /* 0x01 */ u8 unk_01[3];
    /* 0x04 */ SaveRecord3 *records;
    /* 0x08 */ s8 slots[SAVE_RECORD3_COUNT];
} PeerRecords;

BOOL PeerRecords_Save(PeerRecords *state);
void PeerRecords_Reset(PeerRecords *state);
void PeerRecords_Free(PeerRecords *state);
void PeerRecords_Close(PeerRecords *state);

#endif // OV006_PEER_RECORDS_H
