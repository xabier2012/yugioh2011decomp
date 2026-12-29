// Run an effect check to completion for callers that need the result immediately.
#pragma thumb on

#include "ov005/duel_ai_effect.h"

typedef struct {
    /* 0x000 */ s16 phase;
    /* 0x002 */ s16 subphase;
    /* 0x004 */ u8 unk_004[0xC - 4];
    /* 0x00C */ s16 savedSlot;
    /* 0x00E */ s16 context;
    /* 0x010 */ u8 unk_010[0x1C - 0x10];
    /* 0x01C */ DuelAIEffectResult result;
    /* 0x040 */ u8 unk_040[0x270 - 0x40];
    /* 0x270 */ DuelAIEffectDetails details;
} DuelAIEffectState;

// Contexts are stacked while the AI evaluates a card from another perspective.
typedef struct {
    s16 idPlusOne;
    s16 side;
    u8 unk_004[0x448 - 4];
} EffectContext;

typedef struct {
    /* 0x00000 */ s16 id;
    /* 0x00002 */ s16 side;
    /* 0x00004 */ u8 unk_004[0x824 - 4];
    /* 0x00824 */ EffectContext stack[16];
    /* 0x04CA4 */ u8 unk_4CA4[0x24B30 - 0x4CA4];
    /* 0x24B30 */ DuelAIEffectDetails snapshots[10];
} EffectWork;

typedef struct {
    u8 unk_00[0x20];
    u32 unk_20 : 8;
    s32 depth : 6;
} EffectStackState;

typedef struct {
    u8 unk_00[0x16];
    u16 flags;
} EffectRequest;

typedef struct {
    u8 unk_00[0x58];
    EffectRequest *current;
} EffectRequests;

extern u8 data_ov003_0229deac[];
#define EFFECT_WORK ((EffectWork *)data_ov003_0229deac)
extern EffectStackState data_ov003_0229e6ac;
extern EffectRequests data_ov003_022c432c;
extern DuelAIEffectDetails data_ov003_022c33b4;

extern void Duel_ClearMemory(void *dest, u32 size);
extern s32 func_ov005_022dc718(s32 slot);
extern void func_ov005_022dc78c(s32 slot);
extern void func_ov005_023802e0(s32 id, s32 side);
extern void func_ov005_0238034c(void);
extern void func_ov005_0238462c(s32 side);
extern void func_ov005_0238e3e0(s32 cid, s32 index);
extern void func_ov005_0238e5b4(void);
extern void func_ov005_0238e648(void);
extern s32 func_ov005_023681dc(s32 side, s32 mode, s32 cid, s32 argument, s32 retry, DuelAIEffectState *state);

s32 DuelAI_StepEffectCheck(s32 side, s32 mode, s32 cid, s32 argument, s32 allowRetry, DuelAIEffectState *state)
{
    s32 status = -1;

    if (state->phase == 0) {
        EffectContext *top;
        s32 depth;

        switch (mode) {
        case 0:
        case 1:
        case 2:
        case 3:
        case 4:
        case 5:
        case 39:
        case 73:
        case 75:
            return 0;
        }

        Duel_ClearMemory(state, sizeof(*state));
        state->savedSlot = func_ov005_022dc718(-1);
        state->phase++;
        top = NULL;
        depth = data_ov003_0229e6ac.depth;
        // Reuse a matching context. A different top needs an extra push and pop.
        if (depth) {
            top = &EFFECT_WORK->stack[depth - 1];
            state->context = top->idPlusOne - 1 != EFFECT_WORK->id || top->side != EFFECT_WORK->side;
        } else {
            state->context = 2;
        }
        if (state->context) {
            if (state->context == 1) {
                func_ov005_023802e0(top->idPlusOne - 1, top->side);
            }
            func_ov005_0238462c(side);
            func_ov005_023802e0(EFFECT_WORK->id, side);
        }
        func_ov005_0238e3e0(cid, -1);
        data_ov003_022c432c.current->flags |= 2;
        if (state->context) {
            return -1;
        }
    }

    // A negative result leaves the work area live for the next update.
    switch (state->phase) {
    case 1:
        status = func_ov005_023681dc(side, mode, cid, argument, 0, state);
        if (status < 0) {
            break;
        }
        if (status == 0 && allowRetry) {
            func_ov005_0238e648();
            state->phase++;
            status = -1;
        }
        break;
    case 2:
        status = func_ov005_023681dc(side, mode, cid, argument, 1, state);
        break;
    }
    if (status >= 0) {
        if ((data_ov003_022c432c.current->flags & 0x40) > 0) {
            data_ov003_022c432c.current->flags &= ~0x40;
        }
        func_ov005_0238e5b4();
        state->phase = 0;
        if (state->context) {
            func_ov005_0238034c();
            if (state->context == 1) {
                func_ov005_0238034c();
            }
            state->context = 0;
        }
        data_ov003_022c33b4 = EFFECT_WORK->snapshots[state->savedSlot];
        func_ov005_022dc78c(-2);
    }
    return status;
}

s32 DuelAI_RunEffectCheck(s32 side, s32 mode, s32 cid, s32 argument, s32 allowRetry,
                          DuelAIEffectResult *result, DuelAIEffectDetails *details)
{
    DuelAIEffectState state = {0};
    s32 status;

    do {
        status = DuelAI_StepEffectCheck(side, mode, cid, argument, allowRetry, &state);
    } while (status < 0);
    if (result) {
        *result = state.result;
    }
    if (details) {
        *details = state.details;
    }
    return status;
}
