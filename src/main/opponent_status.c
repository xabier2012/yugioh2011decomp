// Read opponent profiles by participant ID or explicit deck row.
#pragma thumb on

#include "duel_profile.h"

#include "deck.h"
#include "functions.h"
#include "mi.h"
#include "rom_file.h"
#include "variables.h"

#define FIRST_MAPPED_ROW 113
#define MAPPED_INDEX_LIMIT 284

static char sOpponentStatusPath[24] = "/Bin/EnemyStatus.bin";

// Suppress the secondary lookup while reading the canonical participant's value.
static u16 DuelProfile_ReadMappedValue(s32 index) {
    OpponentStatus status;
    u16 value = 0;
    u16 mode = gDuelSetup.unk_7AA;

    gDuelSetup.unk_7AA = 0;
    if (index < MAPPED_INDEX_LIMIT) {
        DuelProfile_ReadOpponentStatus(DeckList_MapIndexToParticipant(index + FIRST_MAPPED_ROW), &status);
        value = status.value;
    }
    gDuelSetup.unk_7AA = mode;
    return value;
}

// mwcc keeps an inline function with this loop out of line. Both readers
// contain the loop and the conditional lookup in their own bodies.
#define COPY_STATUS_DETAILS(participantId, out, record) {                           \
    s32 i;                                                                          \
    for (i = 0; i < PROFILE_WEIGHT_COUNT; i++) {                                    \
        (out)->weights[i] = (record)->weights[i];                                   \
    }                                                                               \
    (out)->markerCid = (record)->markerCid;                                         \
    if (gDuelSetup.unk_7AA) {                                                       \
        s32 index = DeckList_GetParticipantRow(participantId) - FIRST_MAPPED_ROW;   \
        if (index >= 0) {                                                           \
            (out)->value = DuelProfile_ReadMappedValue(index);                      \
        }                                                                           \
    }                                                                               \
}

// Read the requested row, but choose the selector using the participant's canonical row.
void DuelProfile_ReadOpponentStatusByRow(s32 participantId, s32 row, OpponentStatus *out) {
    OpponentStatus *record = NULL;

    MI_CpuFill8(out, 0, sizeof(*out));
    if (row <= 1) {
        return;
    }
    record = Heap_Alloc(sizeof(*record), 4, 0);
    RomFile_ReadRange(sOpponentStatusPath, row * sizeof(*record), sizeof(*record), record);
    out->row = record->row;
    out->value = record->value;
    switch (DeckList_GetParticipantRow(participantId)) {
    case 282:
        out->selector = 69;
        break;
    case 283:
        out->selector = 89;
        break;
    case 284:
        out->selector = 24;
        break;
    case 285:
        out->selector = 82;
        break;
    }
    COPY_STATUS_DETAILS(participantId, out, record);
    Heap_Free(record);
}

// Stored selectors are one-based. A story flag overrides the selector for row 78.
void DuelProfile_ReadOpponentStatus(s32 participantId, OpponentStatus *out) {
    OpponentStatus *record = NULL;
    s32 row;

    MI_CpuFill8(out, 0, sizeof(*out));
    row = DeckList_GetParticipantRow(participantId);
    if (row <= 1) {
        return;
    }
    record = Heap_Alloc(sizeof(*record), 4, 0);
    RomFile_ReadRange(sOpponentStatusPath, row * sizeof(*record), sizeof(*record), record);
    out->row = record->row;
    out->value = record->value;
    out->selector = record->selector - 1;
    if (row == 78 && Save_GetVariable(0x279A)) {
        out->selector = 131;
    }
    COPY_STATUS_DETAILS(participantId, out, record);
    Heap_Free(record);
}
