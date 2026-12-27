// Resolution callbacks for Drop Off and Fiend Comedian in the third effect table.
// Last Turn follows at 0x02214EE4 and still uses the original object.
#pragma thumb on

#include "ov003/duel_traps.h"

#include "functions.h"
#include "variables.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x70];
    /* 0x70 */ s32 stage;
} DuelEffectDispatch;

typedef struct {
    /* 0x00 */ u8 unk_00[6];
    /* 0x06 */ u16 coinBits;
    /* 0x08 */ u16 coinMatchCount;
} DuelSelectionResult;

extern DuelEffectDispatch gDuelEffectDispatch;
extern DuelSelectionResult gDuelSelectionResult;
extern s32 Duel_DiscardHandCard(s32 side, s32 index, BOOL flag);
extern void Duel_RequestChoice(s32 side, s32 cid, s32 kind);
extern void Duel_RequestCoinToss(s32 side, s32 slot, s32 cid, s32 count, u32 answer);
extern void Duel_BeginEffectBatch(void);
extern void Duel_EndEffectBatch(void);
extern BOOL Duel_BanishGraveyardCard(DuelEffectSource *source, u32 *card, u32 flags);
extern void Duel_SendDeckToGraveyard(DuelEffectSource *source, s32 side, u32 count);

#define FIEND_COIN_PROMPT 56

enum {
    EFFECT_DONE = 0,
    FIEND_FINISH = 0x7C,
    FIEND_TRANSFER,
    FIEND_BEGIN,
    FIEND_TOSS,
    FIEND_CHOOSE,
};

// The drawn instance may have left the hand since activation.
s32 Duel_ResolveDropOff(DuelEffectSource *source, const void *context) {
    s32 index = Duel_FindHandInstance(1 - source->side, source->eventData.instance);

    if (index >= 0) {
        Duel_DiscardHandCard(1 - source->side, index, TRUE);
    }
    return EFFECT_DONE;
}

// The dispatcher calls this again with the returned stage after each queued action.
s32 Duel_ResolveFiendComedian(DuelEffectSource *source, const void *context) {
    switch (gDuelEffectDispatch.stage) {
    case FIEND_CHOOSE:
        if (gDuelState.players[(1 - source->side) & 1].graveyardCount == 0) {
            return EFFECT_DONE;
        }
        Duel_RequestChoice(source->side, source->cid, FIEND_COIN_PROMPT);
        return FIEND_TOSS;
    case FIEND_TOSS:
        Duel_RequestCoinToss(source->side, source->slot, source->cid, 1, gDuelState.queryAnswer);
        return FIEND_BEGIN;
    case FIEND_BEGIN:
        Duel_BeginEffectBatch();
        return FIEND_TRANSFER;
    case FIEND_TRANSFER:
        // The result counts correct guesses, independent of which face was chosen.
        if (gDuelSelectionResult.coinMatchCount != 0) {
            // Recheck the size and field restrictions before removing each card.
            u32 count = gDuelState.players[(1 - source->side) & 1].graveyardCount;
            if (count != 0) {
                if (!Duel_CanBanishFromGraveyard(source->side, 1 - source->side)) {
                    return FIEND_FINISH;
                }
                Duel_BanishGraveyardCard(source, &gDuelState.players[(1 - source->side) & 1].graveyard[count - 1], 0);
                return FIEND_TRANSFER;
            }
        } else {
            Duel_SendDeckToGraveyard(source, source->side, gDuelState.players[(1 - source->side) & 1].graveyardCount);
        }
        return FIEND_FINISH;
    case FIEND_FINISH:
        Duel_EndEffectBatch();
        return EFFECT_DONE;
    }
    return EFFECT_DONE;
}
