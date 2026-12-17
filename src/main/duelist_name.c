// Participant and team display names for duels.
#pragma thumb on

#include "card.h"
#include "duelist.h"
#include "functions.h"

#define PARTICIPANT_TEXT_LAST 112
#define PARTICIPANT_CARD_LAST 252
#define PARTICIPANT_MIXED_LAST 277
#define PARTICIPANT_CARD_THRESHOLD 1000
#define TEAM_NAME_BASE 0x129B
#define TEAM_NAME_TABLE_FIRST 30

extern u16 gParticipantNameIds[];
extern u16 gTeamNameIds[];

const char *DeckList_GetParticipantName(s32 deckIndex) {
    return Duelist_GetName(DeckList_MapIndexToParticipant(deckIndex & 0x7FFFFFFF));
}

const char *Duelist_GetName(s32 participantId) {
    u16 *names = gParticipantNameIds;
    s32 row = DeckList_GetParticipantRow(participantId);

    // The first two rows and the mixed range select a bank by the ID itself.
    if (row > 1) {
        if (row <= PARTICIPANT_TEXT_LAST) {
            // The story flag substitutes another participant's name.
            if (row == 108 && Save_GetVariable(0x2798)) {
                row = 70;
            }
            return GameText_Get(names[row]);
        }
        if (row <= PARTICIPANT_CARD_LAST) {
            return Card_GetName(names[row]);
        }
        if (row == 280 || row == 281) {
            return GameText_Get(names[row]);
        }
        if (row == 278 || row == 279) {
            return Card_GetName(names[row]);
        }
    }
    if (row <= PARTICIPANT_MIXED_LAST) {
        if (names[row] < PARTICIPANT_CARD_THRESHOLD) {
            return GameText_Get(names[row]);
        }
        return Card_GetName(names[row]);
    }
    return GameText_Get(names[row]);
}

const char *Duelist_GetTeamName(s32 pair) {
    if (pair >= TEAM_NAME_TABLE_FIRST) {
        return GameText_Get(gTeamNameIds[pair - TEAM_NAME_TABLE_FIRST]);
    }
    return GameText_Get(TEAM_NAME_BASE + pair);
}
