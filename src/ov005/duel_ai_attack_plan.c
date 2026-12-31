#pragma thumb on

#include "ov005/duel_ai_battle.h"
#include "ov005/duel_ai_field_score.h"

void Duel_ClearMemory(void *dest, u32 size);
void func_ov003_0214c1e8(void *dest, const void *src, u32 size);
BOOL func_ov005_022c5bb8(s32 side, s32 zone);
BOOL func_ov005_02356c94(s32 mode);
BOOL func_ov003_0224d441_unk(s32 side, s32 zone);

// Limit the value of a projected Guaiba only when comparing multiple attackers.
// Zero keeps the original scores. Leave target selection and single attacks alone.
#define DUEL_AI_GUAIBA_EXTRA_CAP 0
#if DUEL_AI_GUAIBA_EXTRA_CAP < 0
#error DUEL_AI_GUAIBA_EXTRA_CAP must be nonnegative
#endif

// The two terms added to predicted damage still have unknown units.
#define TOTAL(side) ((side).damage + (side).value + (side).extra)

__declspec(noinline) s32 DuelAI_StepAttackPlan(s32 side, u32 excluded, s32 mode, s32 option,
                                              BOOL yieldAfterInit, DuelAIAttackPlan *plan)
{
    DuelAIFieldWork *work = FIELD_WORK;
    DuelAIBattleResult *current = &work->currentAttack;
    s32 pause = 0;
    DuelAIAttackQueue *queue = &plan->queue;
    DuelAIAttackSearch *search = &queue->search;

    if (!queue->cursor) {
        Duel_ClearMemory(queue, sizeof(*queue));
        DuelAI_InitBattleResult(current, side, 5, 5);
        queue->count = DuelAI_ListAttackers(side, option, queue->attackers, plan->mask);
        if (queue->count <= 0) {
            return 0;
        }
        if (plan->state && plan->mask && (plan->mask & (1u << (side * 16 + queue->attackers[0])))) {
            return 0;
        }
        if (!plan->mask) {
            queue->compareAll = (u8)DuelAI_AdjustAttackers(side, (u8)queue->count, queue->attackers);
        }
        queue->saved = gDuelAIBattleContext.fallback;
        queue->cursor++;
        if (yieldAfterInit) {
            return -1;
        }
    }

    // Try ordinary attacks first. A negative return preserves the cursor for the next update.
    if (queue->cursor <= queue->count) {
        do {
            switch (DuelAI_AdvanceAttackSearch(side, queue->attackers[queue->cursor - 1], excluded, mode,
                                               FALSE, queue->cursor == queue->count, search)) {
            case 1: {
                s32 target;

                pause = 1;
                target = DuelAI_GetBattleZone(&search->best, 1 - side);
#if DUEL_AI_GUAIBA_EXTRA_CAP
                if (queue->compareAll && queue->count > 1 && target < 5
                    && search->best.sides[side].projectedCid == 0x20CD
                    && search->best.sides[1 - side].extra > DUEL_AI_GUAIBA_EXTRA_CAP) {
                    search->best.sides[1 - side].extra = DUEL_AI_GUAIBA_EXTRA_CAP;
                }
#endif
                if (DuelAI_PreferAttackResult(side, &search->best, current, option)) {
                    func_ov003_0214c1e8(current, &search->best, sizeof(*current));
                    if (plan->mask) {
                        return 1;
                    }
                    if (!queue->compareAll) {
                        if (queue->cursor == queue->count) {
                            return 1;
                        }
                        if (target <= 4 && search->best.outcome >= 3 && !func_ov005_022c5bb8(1 - side, target)) {
                            if (search->best.outcome == 7 || TOTAL(search->best.sides[side]) == 0) {
                                return 1;
                            }
                        }
                    }
                    queue->accepted = TRUE;
                }
                break;
            }
            case 0:
                pause = 1;
                break;
            default:
                return -1;
            }
            queue->cursor++;
            if (queue->cursor > queue->count) {
                if (current->outcome && queue->accepted) {
                    return 1;
                }
                if (option <= 0 || func_ov005_02356c94(-1)) {
                    return 0;
                }
                pause = 1;
                gDuelAIBattleContext.fallback = 1;
            }
        } while (!pause);
    } else if (queue->cursor <= 2 * queue->count) {
        // Search with force enabled in list order. Skip an ineligible zone without yielding.
        while (!pause) {
            u8 zone = queue->attackers[queue->cursor - queue->count - 1];
            if (!search->cursor && func_ov003_0224d441_unk(side, zone)) {
                pause = -1;
            }
            if (!pause) {
                switch (DuelAI_AdvanceAttackSearch(side, zone, excluded, mode, TRUE,
                                                   queue->cursor == 2 * queue->count, search)) {
                case 1:
                    func_ov003_0214c1e8(current, &search->best, sizeof(*current));
                    gDuelAIBattleContext.fallback = queue->saved;
                    return 1;
                case 0:
                    pause = 1;
                    break;
                default:
                    return -1;
                }
            } else {
                pause = 0;
            }
            queue->cursor++;
            if (queue->cursor > 2 * queue->count) {
                if (queue->count <= 1) {
                    return 0;
                }
                pause = 1;
            }
        }
    } else {
        // The last pass works backwards and stops when the cursor reaches three times the count.
        s16 index = 3 * queue->count - queue->cursor;

        if (index >= 0) {
            while (!pause) {
                index = queue->attackers[index];
                switch (DuelAI_AdvanceAttackSearch(side, index, excluded, mode, TRUE,
                                                   queue->cursor == 3 * queue->count, search)) {
                case 1:
                    func_ov003_0214c1e8(current, &search->best, sizeof(*current));
                    return 1;
                case 0:
                    pause = 1;
                    break;
                default:
                    return -1;
                }
                queue->cursor++;
                if (queue->cursor == 3 * queue->count) {
                    return 0;
                }
            }
        } else {
            return 0;
        }
    }
    return -1;
}

#undef TOTAL

s32 DuelAI_UpdateAttackPlan(s32 side, u32 excluded, s32 mode, s32 option, BOOL yieldAfterInit,
                            DuelAIAttackPlan *plan)
{
    s32 result = DuelAI_StepAttackPlan(side, excluded, mode, option, yieldAfterInit, plan);

    if (result >= 0) {
        plan->queue.cursor = 0;
    }
    return result;
}
