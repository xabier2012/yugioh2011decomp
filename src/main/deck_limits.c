// Validate the deck against the selected Forbidden and Limited List.
#pragma thumb on

#include "deck.h"
#include "card.h"
#include "card_lists.h"

BOOL Deck_CheckLimits(const Deck *deck, u8 selection) {
    s32 i, j;
    // The exception is shared by all three sections.
    BOOL allowOne = (LimitList_GetFlags(selection % 2, selection / 2) & CARD_LIMIT_ALLOW_ONE) != 0;

    if (deck->mainCount < DECK_MAIN_MIN) {
        return FALSE;
    }
    if (deck->mainCount > DECK_MAIN_MAX) {
        return FALSE;
    }
    for (i = 0; i < deck->mainCount; i++) {
        s32 cid = deck->main[i];
        s32 limit = Card_GetLimitBySelection(cid, selection);

        if (Card_IsToken(cid)) {
            return FALSE;
        }
        if (limit != 0) {
            s32 copies = 1;

            for (j = 0; j < i; j++) {
                if (Card_IsSameName(deck->main[j], cid)) {
                    copies++;
                }
            }
            if (copies > limit) {
                return FALSE;
            }
        } else {
            if (!allowOne) {
                return FALSE;
            }
            allowOne = FALSE;
        }
    }

    // Extra deck copies are counted separately from main deck copies.
    if (deck->extraCount > DECK_EXTRA_MAX) {
        return FALSE;
    }
    for (i = 0; i < deck->extraCount; i++) {
        s32 cid = deck->extra[i];
        s32 limit = Card_GetLimitBySelection(cid, selection);

        if (Card_IsToken(cid)) {
            return FALSE;
        }
        if (limit != 0) {
            s32 copies = 1;

            for (j = 0; j < i; j++) {
                if (Card_IsSameName(deck->extra[j], cid)) {
                    copies++;
                }
            }
            if (copies > limit) {
                return FALSE;
            }
        } else {
            if (!allowOne) {
                return FALSE;
            }
            allowOne = FALSE;
        }
    }

    // Each side deck card counts both other sections and earlier side deck cards.
    if (deck->sideCount > DECK_SIDE_MAX) {
        return FALSE;
    }
    for (i = 0; i < deck->sideCount; i++) {
        s32 cid = deck->side[i];
        s32 limit = Card_GetLimitBySelection(cid, selection);

        if (Card_IsToken(cid)) {
            return FALSE;
        }
        if (limit != 0) {
            s32 copies = 1;

            for (j = 0; j < deck->mainCount; j++) {
                if (Card_IsSameName(deck->main[j], cid)) {
                    copies++;
                }
            }
            for (j = 0; j < deck->extraCount; j++) {
                if (Card_IsSameName(deck->extra[j], cid)) {
                    copies++;
                }
            }
            for (j = 0; j < i; j++) {
                if (Card_IsSameName(deck->side[j], cid)) {
                    copies++;
                }
            }
            if (copies > limit) {
                return FALSE;
            }
        } else {
            if (!allowOne) {
                return FALSE;
            }
            allowOne = FALSE;
        }
    }
    return TRUE;
}
