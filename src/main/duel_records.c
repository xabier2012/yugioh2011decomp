// Ordered pairs of deck indices and the reverse lookup used for team names.
#pragma thumb on

#include "duel_records.h"
#include "functions.h"

#define PAIR_COUNT 49

#define DECK_PAIR(first, second) ((first) | ((u32)(second) << 16))

static const u32 sDeckPairs[PAIR_COUNT] = {
    DECK_PAIR(173, 174), DECK_PAIR(175, 176), DECK_PAIR(177, 178), DECK_PAIR(179, 180),
    DECK_PAIR(181, 182), DECK_PAIR(183, 184), DECK_PAIR(185, 186), DECK_PAIR(187, 188),
    DECK_PAIR(189, 190), DECK_PAIR(191, 192), DECK_PAIR(193, 194), DECK_PAIR(195, 196),
    DECK_PAIR(197, 198), DECK_PAIR(199, 200), DECK_PAIR(201, 202), DECK_PAIR(203, 204),
    DECK_PAIR(205, 206), DECK_PAIR(207, 208), DECK_PAIR(209, 210), DECK_PAIR(211, 212),
    DECK_PAIR(233, 234), DECK_PAIR(235, 236), DECK_PAIR(237, 238), DECK_PAIR(239, 240),
    DECK_PAIR(241, 242), DECK_PAIR(243, 244), DECK_PAIR(245, 246), DECK_PAIR(247, 248),
    DECK_PAIR(249, 250), DECK_PAIR(251, 252), DECK_PAIR(64, 66), DECK_PAIR(70, 68),
    DECK_PAIR(85, 86), DECK_PAIR(106, 107), DECK_PAIR(45, 97), DECK_PAIR(12, 4),
    DECK_PAIR(40, 44), DECK_PAIR(20, 41), DECK_PAIR(62, 42), DECK_PAIR(11, 10),
    DECK_PAIR(50, 37), DECK_PAIR(34, 33), DECK_PAIR(65, 67), DECK_PAIR(71, 69),
    DECK_PAIR(56, 3), DECK_PAIR(79, 80), DECK_PAIR(88, 90), DECK_PAIR(92, 91),
    DECK_PAIR(94, 95),
};

s32 DuelRecords_GetParticipantId(s32 deckIndex) {
    return DeckList_MapIndexToParticipant(deckIndex);
}

s32 DuelRecords_GetDeckIndex(s32 participantId) {
    return DeckList_GetParticipantRow(participantId);
}

u32 DuelRecords_GetPackedPair(s32 index) {
    return sDeckPairs[index];
}

s32 DuelRecords_FindPackedPair(u32 pair) {
    s32 i;

    for (i = 0; i < PAIR_COUNT; i++) {
        if (sDeckPairs[i] == pair) {
            return i;
        }
    }
    return -1;
}

// The script passes both indices, but only the low half selects the name.
s32 DuelRecords_FindPairByDeck(u32 pair) {
    s32 i;

    pair &= 0xFFFF;
    for (i = 0; i < PAIR_COUNT; i++) {
        u32 entry = sDeckPairs[i];
        u16 first = entry;
        u16 second = entry >> 16;

        if (second == pair || first == pair) {
            return i;
        }
    }
    return -1;
}

s32 DuelRecords_FindPair(s32 first, s32 second) {
    return DuelRecords_FindPackedPair(DECK_PAIR(first, second));
}

s32 DuelRecords_FindPairAlt(s32 first, s32 second) {
    return DuelRecords_FindPackedPair(DECK_PAIR(first, second));
}
