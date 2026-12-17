// Deck rows and participant IDs share one list, with aliases only in the forward lookup.
#pragma thumb on

#include "deck.h"
#include "portrait.h"

// Separate cases preserve the branch for each alias in the Thumb jump table.
s32 DeckList_MapIndexToParticipant(s32 deckIndex) {
    s32 participantId;

    switch (deckIndex) {
#define PARTICIPANT(index, id) case index: participantId = id; break;
#define DECK_ALIAS(index, id) PARTICIPANT(index, id)
#include "deck_participants.inc"
#undef DECK_ALIAS
#undef PARTICIPANT
    default:
        participantId = 0;
        break;
    }
    return participantId;
}

// Only marked portraits carry a deck index. NPC variants share the last three digits.
u32 DeckList_ResolvePortrait(u32 appearance) {
    if (appearance & PORTRAIT_NPC_FLAG) {
        appearance = DeckList_MapIndexToParticipant(appearance & ~PORTRAIT_NPC_FLAG) % PORTRAIT_NPC_PERIOD;
        appearance |= PORTRAIT_NPC_FLAG;
    }
    return appearance;
}

// ID zero has an explicit entry even though unrecognized IDs also return row zero.
s32 DeckList_GetParticipantRow(s32 participantId) {
    s32 row;

    switch (participantId) {
#define PARTICIPANT(index, id) case id: row = index; break;
#define DECK_ALIAS(index, id)
#include "deck_participants.inc"
#undef DECK_ALIAS
#undef PARTICIPANT
    default:
        row = 0;
        break;
    }
    return row;
}
