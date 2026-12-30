// Mode 2 peer profiles shared between the link session and overlay 6.
#pragma thumb on

#include "link_profile.h"

#include "mi.h"
#include "string.h"

typedef struct {
    /* 0x00 */ s8 slot;
    /* 0x01 */ u8 state;
    /* 0x02 */ u8 scm;
    /* 0x03 */ u8 scn;
} PeerStatus;

typedef struct {
    /* 0x00 */ u8 mode;
    /* 0x01 */ u8 unk_01[2];
    /* 0x03 */ s8 count;
    /* 0x04 */ u8 unk_04[8];
    /* 0x0C */ PeerStatus *statuses;
    /* 0x10 */ PeerProfileMessage *messages;
} PeerProfileList;

typedef struct {
    /* 0x000 */ u8 unk_000[0x580];
    /* 0x580 */ PeerProfileList list;
    /* 0x594 */ PeerStatus statuses[SAVE_RECORD3_COUNT];
    /* 0x694 */ PeerProfileMessage messages[SAVE_RECORD3_COUNT];
} PeerSession;

extern PeerSession *data_020b69e4;
extern BOOL func_0205dc6c(const void *data, s32 size);
extern BOOL func_02013d24(PeerStatus *status);

// Keep the four received options instead of substituting the saved ones.
#define PEER_KEEP_RECEIVED_OPTIONS 0

BOOL Link_SendProfile(const PeerProfile *profile)
{
    return func_0205dc6c(profile, sizeof(PeerProfile));
}

BOOL Link_ReadPeerProfile(s32 index, PeerProfile *out)
{
    PeerSession *session = data_020b69e4;
    PeerProfileList *list;
    PeerStatus *status;
    PeerProfileMessage *message;
    SaveRecord3 *record;

    if (!session) {
        return FALSE;
    }
    if (!out) {
        return FALSE;
    }
    out->state = 0;
    list = &session->list;
    if (!list->mode) {
        return FALSE;
    }
    if (index >= list->count) {
        return FALSE;
    }
    status = &list->statuses[(s8)index];
    if (!list->messages || (message = &list->messages[index])->size != sizeof(PeerProfile)) {
        out->state = 0;
        return FALSE;
    }
    MI_CpuCopy8(message, out, sizeof(PeerProfile));
    if (func_02013d24(status)) {
        out->state = 6;
    } else if (!status->state) {
        out->state = 0;
        return FALSE;
    }

    record = PeerRecords_ApplyProfile(PeerRecords_GetState(), session->statuses[index].slot, message);
    if (record) {
        out->nameLanguage = record->nameLanguage;
        out->appearance = record->appearance;
        out->facePartColor = record->facePartColor;
        out->thirdPartColor = record->thirdPartColor;
        if (!PEER_KEEP_RECEIVED_OPTIONS) {
            out->options[0] = record->options[0];
            out->options[1] = record->options[1];
            out->options[2] = record->options[2];
            out->options[3] = record->options[3];
        }
        strcpy(out->name.text, record->name);
        out->unk_2F = record->unk_62;
    }
    return TRUE;
}

// Include gaps before the last nonzero profile. Reading can update the saved table in RAM.
s32 Link_GetProfileSpan(void)
{
    PeerSession *session = data_020b69e4;
    s32 i;
    s32 span = 0;
    s32 count;
    PeerProfile profile;

    if (!session) {
        return span;
    }
    count = session->list.count;

    for (i = 0; i < count; i++) {
        Link_ReadPeerProfile(i, &profile);
        if (profile.state) {
            span = i + 1;
        }
    }
    return span;
}
