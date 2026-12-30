#ifndef OV006_PEER_RECORDS_H
#define OV006_PEER_RECORDS_H

#include "duelist.h"
#include "save_lists.h"

typedef struct {
    /* 0x00 */ u8 pending;
    /* 0x01 */ u8 unk_01[3];
    /* 0x04 */ SaveRecord3 *records;
    /* 0x08 */ s8 slots[SAVE_RECORD3_COUNT];
} PeerRecords;

typedef struct {
    /* 0x000 */ u8 unk_000[0x128];
    /* 0x128 */ u32 flags;
} PeerRecordContext;

typedef struct {
    /* 0x00 */ char text[21];
} PeerProfileName;

typedef struct {
    /* 0x00 */ u32 state;
    /* 0x04 */ u32 unk_04;
    /* 0x08 */ u32 appearance;
    /* 0x0C */ u16 facePartColor;
    /* 0x0E */ u16 thirdPartColor;
    /* 0x10 */ u32 unk_10;
    /* 0x14 */ s8 nameLanguage;
    /* 0x15 */ s8 unk_15;
    /* 0x16 */ PeerProfileName name;
    /* 0x2B */ u8 options[4];
    /* 0x2F */ u8 unk_2F;
} PeerProfile;

typedef struct {
    /* 0x000 */ PeerProfile profile;
    /* 0x030 */ u8 unk_030[0x100 - 0x30];
    /* 0x100 */ u32 size;
} PeerProfileMessage;

PeerRecords *PeerRecords_GetState(void);
void PeerRecords_Refresh(PeerRecords *state, Duelist *duelist);
SaveRecord3 *PeerRecords_ApplyProfile(PeerRecords *state, s32 slot, PeerProfileMessage *message);
BOOL PeerRecords_Save(PeerRecords *state);
void PeerRecords_Reset(PeerRecords *state);
void PeerRecords_Free(PeerRecords *state);
void PeerRecords_Close(PeerRecords *state);

#endif // OV006_PEER_RECORDS_H
