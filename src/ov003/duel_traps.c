// Resolution callbacks for Drop Off, Fiend Comedian and Last Turn in the third effect table.
#pragma thumb on

#include "ov003/duel_traps.h"

#include "functions.h"
#include "variables.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x70];
    /* 0x70 */ s32 stage;
    /* 0x74 */ s32 keptSlot;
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

typedef BOOL (*DuelTargetFilter)(DuelEffectSource *source, s32 side, s32 slot);

typedef struct {
    /* 0x00 */ s32 selectedIndex;
    /* 0x04 */ u8 unk_04[8];
    /* 0x0C */ DuelTargetFilter filter;
} DuelFieldSelection;

extern DuelFieldSelection gDuelFieldSelection;
extern s32 Duel_CountEffectTargets(DuelEffectSource *source);
extern void Duel_ShowSelectionPrompt(s32 side, s32 message);
extern BOOL Duel_CheckEffectTarget(DuelEffectSource *source, s32 side, s32 slot);
extern void Duel_RequestFieldTarget(s32 side, s32 cid, s32 flags, DuelTargetFilter filter);
extern BOOL Duel_HasFieldSelection(void);
extern void Duel_QueueSlotEffect(s32 side, s32 slot, s32 cid, s32 effect, s32 instance);
extern void Duel_SendFieldMaskToGraveyard(DuelEffectSource *source, u32 mask);
extern BOOL Duel_SendHandCardToGraveyard(s32 side, const DuelHandEntry *card, u32 flags);
extern void Duel_QueuePlayerEffect(s32 side, s32 cid, s32 effect, s32 instance);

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

enum {
    LAST_REGISTER = 0x7B,
    LAST_DISCARD,
    LAST_CLEAR,
    LAST_KEEP,
    LAST_CONFIRM,
    LAST_CHOOSE,
    NO_SLOT = 16,
    LAST_TURN_PROMPT = 124,
};

s32 Duel_ResolveLastTurn(DuelEffectSource *source, const void *context) {
    if (source->effectKind == 0) {
        switch (gDuelEffectDispatch.stage) {
        case LAST_CHOOSE:
            if (gDuelState.fieldFlags & 1) {
                return EFFECT_DONE;
            }
            gDuelEffectDispatch.keptSlot = NO_SLOT;
            if (Duel_CountEffectTargets(source)) {
                Duel_ShowSelectionPrompt(source->side, LAST_TURN_PROMPT);
                Duel_RequestFieldTarget(source->side, source->cid, 0, Duel_CheckEffectTarget);
                return LAST_CONFIRM;
            }
            return LAST_CLEAR;
        case LAST_CONFIRM:
            if (Duel_HasFieldSelection()) {
                gDuelEffectDispatch.keptSlot = gDuelState.selectedZone + gDuelFieldSelection.selectedIndex;
                return LAST_KEEP;
            }
            return LAST_CHOOSE;
        case LAST_KEEP:
            if (gDuelEffectDispatch.keptSlot <= 4) {
                Duel_QueueSlotEffect(source->side, gDuelEffectDispatch.keptSlot, source->cid, 1, source->instance);
            }
            return LAST_CLEAR;
        case LAST_CLEAR: {
            // Keep the selected monster. Each player occupies 16 bits of the mask.
            u32 mask = ~0u;
            if (gDuelEffectDispatch.keptSlot != NO_SLOT) {
                mask &= ~(1u << (gDuelEffectDispatch.keptSlot + source->side * 16));
            }
            Duel_SendFieldMaskToGraveyard(source, mask);
            return LAST_DISCARD;
        }
        case LAST_DISCARD: {
            // Empty one hand before the other, starting with the active player.
            s32 i = 0;
            s32 first = gDuelState.activeSide;

            for (; i < 2; i++) {
                s32 side = first ^ i;
                if (gDuelState.players[side & 1].handCount != 0) {
                    Duel_SendHandCardToGraveyard(side, gDuelState.players[side & 1].hand, 0);
                    return LAST_DISCARD;
                }
            }
            return LAST_REGISTER;
        }
        case LAST_REGISTER:
            Duel_QueuePlayerEffect(1 - source->side, source->cid, 1, source->instance);
            return EFFECT_DONE;
        }
    }
    return EFFECT_DONE;
}
