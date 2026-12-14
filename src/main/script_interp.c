// Script interpreter. The state (sScriptState) holds the pool of base script objects (see
// script.c), 32 global variables, 256 data slots and the random seed. ScriptObject_Run runs
// an object's commands; the rest are its helpers: variables, arithmetic, conditions, slots.
#pragma thumb on

#include "functions.h"
#include "mi.h"
#include "script.h"
#include "variables.h"

typedef BOOL (*ScriptInterpFunc)(s32 elapsed, s32 duration, VecFx32 *from, VecFx32 *to, VecFx32 *out);

typedef struct {
    /* 0x00 */ u8 unk_00[0x38];
    /* 0x38 */ u32 unk_38;
} UnkStruct_020b7c8c;

extern ScriptInterpFunc sScriptInterpFuncs[]; // {ScriptTrack_Lerp, ScriptTrack_Shake}
extern UnkStruct_020b7c8c data_020b7c8c;

BOOL ScriptState_Init(s32 objCount) {
    ScriptState *state = &sScriptState;
    s32 i = 0;

    MIi_CpuClear32(0, state, sizeof(ScriptState));
    sScriptState.objCount = objCount;
    state->seed = (u16)data_020b7c8c.unk_38;
    for (; i < 0x100; i++) {
        state->slots[i].id = -1;
    }
    return TRUE;
}

BOOL ScriptObject_DeleteAll(void) {
    ScriptState *state = &sScriptState;
    s32 i;

    for (i = 0; i < state->objCount; i++) {
        ScriptObject *obj = &state->objs[i];

        if (obj->pc != NULL) {
            ScriptObject_Delete(obj);
        }
    }
    return TRUE;
}

BOOL ScriptState_AdvanceFrame(void) {
    sScriptState.frame++;
    return TRUE;
}

BOOL func_02024ec0(void) {
    return TRUE;
}

ScriptObject *ScriptObject_Create(u32 *pc) {
    ScriptState *state = &sScriptState;
    ScriptObject *obj;
    s32 i;

    for (i = 0; i < sScriptState.objCount; i++) {
        if (state->objs[i].pc == NULL) {
            break;
        }
    }
    if (i >= sScriptState.objCount) {
        return NULL;
    }
    obj = &state->objs[i];
    MIi_CpuClear32(0, obj, sizeof(ScriptObject));
    obj->pc = pc;
    obj->idleFrames = 0;
    return obj;
}

BOOL ScriptObject_Delete(ScriptObject *obj) {
    if (obj->pc == NULL) {
        return FALSE;
    }
    obj->pc = NULL;
    return TRUE;
}

// Runs commands until one yields (TRUE: wait for the next frame) or an unknown one is found.
BOOL ScriptObject_Run(ScriptObject *obj) {
    BOOL done = FALSE;
    u32 *start = obj->pc;
    BOOL yield = FALSE;

    while (!yield && !done) {
        u32 *pc = obj->pc;
        u32 cmd = *pc;

        switch (SCRIPT_OPCODE(cmd)) {
        case SCRIPT_CMD_NOP:
            ScriptObject_GetOperand(obj, (*obj->pc >> 16) & 0xFF, *obj->pc & 0xFFFF);
            obj->pc++;
            break;
        case SCRIPT_CMD_END:
            yield = TRUE;
            break;
        case SCRIPT_CMD_CALL: {
            s32 i;

            for (i = 0; i < 4; i++) {
                if (obj->returnStack[i] == NULL) {
                    break;
                }
            }
            obj->returnStack[i] = pc + 2;
            obj->pc = (u32 *)obj->pc[1];
            break;
        }
        case SCRIPT_CMD_RETURN: {
            s32 i;

            for (i = 3; i >= 0; i--) {
                if (obj->returnStack[i] != NULL) {
                    break;
                }
            }
            obj->pc = obj->returnStack[i];
            obj->returnStack[i] = NULL;
            break;
        }
        case SCRIPT_CMD_WAIT:
            if (obj->idleFrames < ScriptObject_GetOperand(obj, (cmd >> 16) & 0xFF, cmd & 0xFFFF)) {
                yield = TRUE;
            } else {
                obj->pc++;
            }
            break;
        case SCRIPT_CMD_SET_VAR: {
            s32 index = (cmd >> 16) & 0xFF;

            if (index >= 0x20) {
                (obj->vars - 0x20)[index] = cmd;
            } else if (index < 0x1C) {
                sScriptState.vars[index] = cmd;
            }
            obj->pc++;
            break;
        }
        case SCRIPT_CMD_COPY_VAR: {
            s32 index = (cmd >> 16) & 0xFF;
            s32 src = cmd & 0xFF;

            if (index >= 0x20) {
                (obj->vars - 0x20)[index] = ScriptObject_GetOperand(obj, 1, src);
            } else if (index < 0x1C) {
                sScriptState.vars[index] = ScriptObject_GetOperand(obj, 1, src);
            }
            obj->pc++;
            break;
        }
        case SCRIPT_CMD_CALC: {
            s16 value = ScriptObject_GetOperand(obj, (cmd >> 16) & 0xFF, pc[1] & 0xFFFF);

            ScriptObject_Calculate(obj, (cmd >> 8) & 0xFF, cmd & 0xFF, value);
            obj->pc += 2;
            break;
        }
        case SCRIPT_CMD_JUMP:
            obj->pc = (u32 *)pc[1];
            break;
        case SCRIPT_CMD_SWITCH: {
            s32 mode = (cmd >> 16) & 0xFF;
            s32 count = cmd & 0xFF;
            s16 index = ScriptObject_GetOperand(obj, 1, (cmd >> 8) & 0xFF);

            if (index < 0) {
                yield = TRUE;
            } else if (index >= count) {
                obj->pc += count + 1;
            } else {
                switch (mode) {
                case 0:
                    obj->pc = (u32 *)obj->pc[index + 1];
                    break;
                case 1: {
                    s32 i;

                    for (i = 0; i < 4; i++) {
                        if (obj->returnStack[i] == NULL) {
                            break;
                        }
                    }
                    obj->returnStack[i] = obj->pc + count + 1;
                    obj->pc = (u32 *)obj->pc[index + 1];
                    break;
                }
                case 2:
                    Script_Replace(NULL, (u32 *)obj->pc[index + 1]);
                    Script_Request(SCRIPT_REQUEST_RESTARTED);
                    yield = TRUE;
                    break;
                }
            }
            break;
        }
        case SCRIPT_CMD_WAIT_UNTIL: {
            s16 value = ScriptObject_GetOperand(obj, (cmd >> 16) & 0xFF, pc[1] & 0xFFFF);

            if (!ScriptObject_TestCondition(obj, (cmd >> 8) & 0xFF, cmd & 0xFF, value)) {
                yield = TRUE;
            } else {
                obj->pc += 2;
            }
            break;
        }
        case SCRIPT_CMD_JUMP_IF: {
            s16 value = ScriptObject_GetOperand(obj, (cmd >> 16) & 0xFF, pc[1] & 0xFFFF);
            u16 timeout = obj->pc[1] >> 16;

            if (ScriptObject_TestCondition(obj, (cmd >> 8) & 0xFF, cmd & 0xFF, value)) {
                obj->pc = (u32 *)obj->pc[2];
            } else if (obj->idleFrames < timeout) {
                yield = TRUE;
            } else {
                obj->pc += 3;
            }
            break;
        }
        case SCRIPT_CMD_TRIGGER: {
            s32 i;

            for (i = 0; i < 4; i++) {
                if ((ScriptTrigger *)pc == obj->triggers[i] ||
                    obj->triggers[i] == NULL) {
                    break;
                }
            }
            if (i < 4) {
                obj->triggers[i] = (ScriptTrigger *)pc;
            }
            obj->pc += 3;
            break;
        }
        case SCRIPT_CMD_CLEAR_TRIGGERS: {
            s32 i;

            for (i = 0; i < 4; i++) {
                obj->triggers[i] = NULL;
            }
            obj->pc++;
            break;
        }
        case SCRIPT_CMD_REPLACE:
            obj->pc = pc + 1;
            Script_Replace(NULL, (u32 *)pc[1]);
            Script_Request(SCRIPT_REQUEST_RESTARTED);
            yield = TRUE;
            break;
        case SCRIPT_CMD_REQUEST:
            switch (ScriptObject_GetOperand(obj, (cmd >> 16) & 0xFF, cmd & 0xFFFF)) {
            case 0:
                Script_Request(SCRIPT_REQUEST_STOP);
                break;
            case 1:
                Script_Request(SCRIPT_REQUEST_PAUSE);
                break;
            case 2:
                Script_Request(SCRIPT_REQUEST_RESUME);
                break;
            }
            yield = TRUE;
            obj->pc++;
            done = TRUE;
            break;
        default:
            done = TRUE;
            break;
        }
        if (obj->pc != start) {
            obj->idleFrames = 0;
        }
    }
    return yield;
}

s32 ScriptState_GetFrame(void) {
    return sScriptState.frame;
}

BOOL ScriptState_SetVar(s32 index, s16 value) {
    sScriptState.vars[index] = value;
    return TRUE;
}

s16 ScriptState_GetVar(s32 index) {
    return sScriptState.vars[index];
}

BOOL ScriptObject_SetVar(ScriptObject *obj, s32 index, s16 value) {
    obj->vars[index] = value;
    return TRUE;
}

s16 ScriptObject_GetVar(ScriptObject *obj, s32 index) {
    return obj->vars[index];
}

BOOL func_02025268(s32 index, u32 value) {
    sScriptState.unk_10B4[index] = value;
    return TRUE;
}

u32 func_02025278(s32 index) {
    return sScriptState.unk_10B4[index];
}

// dest = current op value; ops 0-7 arithmetic, 8 random, 9 abs, 10 digit count, 11/12 cos/sin.
BOOL ScriptObject_Calculate(ScriptObject *obj, s32 op, s32 dest, s32 value) {
    s32 digits = 1;
    s32 current = ScriptObject_GetOperand(obj, 1, dest);
    s32 result;

    switch (op) {
    case 0:
        result = current + value;
        break;
    case 1:
        result = current - value;
        break;
    case 2:
        result = current * value;
        break;
    case 3:
        result = current / value;
        break;
    case 4:
        result = current % value;
        break;
    case 5:
        result = current & value;
        break;
    case 6:
        result = current | value;
        break;
    case 7:
        result = current ^ value;
        break;
    case 8:
        current = ScriptState_Random();
        result = current % value;
        break;
    case 9:
        result = value;
        if (result < 0) {
            result = -result;
        }
        break;
    case 10:
        if (value < 0) {
            value = -value;
        }
        while (value >= 10) {
            digits++;
            value /= 10;
        }
        result = digits;
        break;
    case 11:
        result = data_0209d568[(((u16)(value << 8) >> 4) << 1) + 1] >> 4;
        break;
    case 12:
        result = data_0209d568[((u16)(value << 8) >> 4) << 1] >> 4;
        break;
    default:
        return FALSE;
    }
    if (dest >= 0x20) {
        (obj->vars - 0x20)[dest] = result;
    } else {
        sScriptState.vars[dest] = result;
    }
    return TRUE;
}

BOOL ScriptObject_TestCondition(ScriptObject *obj, u8 cond, u8 index, s16 value) {
    s32 current = ScriptObject_GetOperand(obj, 1, index);

    if ((cond & 1) && current == value) {
        return TRUE;
    }
    if ((cond & 2) && current != value) {
        return TRUE;
    }
    if ((cond & 4) && current > value) {
        return TRUE;
    }
    if ((cond & 8) && current < value) {
        return TRUE;
    }
    if ((cond & 0x10) && (current & value)) {
        return TRUE;
    }
    if ((cond & 0x20) && !(current & value)) {
        return TRUE;
    }
    return FALSE;
}

// kind 0: the value itself; kind 1: variable `value` (0x00-0x1F global, 0x20-0x3F the object's).
s32 ScriptObject_GetOperand(ScriptObject *obj, s32 kind, s32 value) {
    s32 result = 0;

    if (kind != 0) {
        if (kind == 1) {
            if (value >= 0x20) {
                result = (obj->vars - 0x20)[value];
            } else {
                result = sScriptState.vars[value];
            }
        }
    } else {
        result = value;
    }
    return result;
}

u32 ScriptState_Random(void) {
    sScriptState.seed = sScriptState.seed * 0x343FD + 0x269EC3;
    return (sScriptState.seed >> 16) & 0x7FFF;
}

s32 ScriptSlot_Alloc(s32 id) {
    ScriptState *state = &sScriptState;
    s32 i;

    for (i = 1; i < 0x100; i++) {
        if (state->slots[i].id < 0) {
            break;
        }
    }
    if (i >= 0x100) {
        return -1;
    }
    state->slots[i].id = id;
    return i;
}

BOOL ScriptSlot_Free(s32 slot) {
    ScriptState *state = &sScriptState;

    if (sScriptState.slots[slot].id < 0) {
        return FALSE;
    }
    state->slots[slot].id = -1;
    return TRUE;
}

BOOL ScriptSlot_SetData(s32 slot, const u32 *src, s32 count) {
    ScriptState *state = &sScriptState;
    s32 i;

    if (sScriptState.slots[slot].id < 0) {
        return FALSE;
    }
    for (i = 0; i < count; i++) {
        state->slots[slot].data[i] = src[i];
    }
    return TRUE;
}

u32 *ScriptSlot_GetData(s32 slot, s32 *id) {
    ScriptState *state = &sScriptState;

    if (sScriptState.slots[slot].id < 0) {
        return NULL;
    }
    if (id != NULL) {
        *id = state->slots[slot].id;
    }
    return state->slots[slot].data;
}

// Runs a move command: word 0 = duration (s16), mode (bits 16-19), operand kind (bits 20-23);
// words 1-2 = target x, y, z (s16 each, scaled by 16). Mode 0 eases towards the target, mode 1
// starts a move that ScriptTrack_Update carries on, mode 2 stops it. TRUE while the move goes on.
BOOL ScriptTrack_RunCommand(ScriptObject *obj, ScriptTrack *track, VecFx32 *out) {
    VecFx32 target;
    VecFx32 current;
    s32 start;
    s32 duration;
    s32 frame = sScriptState.frame;
    BOOL result = FALSE;

    target.x = (s16)ScriptObject_GetOperand(obj, (obj->pc[0] >> 20) & 0xF, obj->pc[1] & 0xFFFF) << 4;
    target.y = (s16)ScriptObject_GetOperand(obj, (obj->pc[0] >> 20) & 0xF, (obj->pc[1] >> 16) & 0xFFFF) << 4;
    target.z = (s16)ScriptObject_GetOperand(obj, (obj->pc[0] >> 20) & 0xF, obj->pc[2] & 0xFFFF) << 4;
    duration = (s16)obj->pc[0];
    if (duration == 0) {
        if (track->active) {
            ScriptSlot_Free(track->slot);
            track->slot = -1;
            track->active = FALSE;
        }
        if (track->interp == 1) {
            target.x = 0;
            target.y = 0;
            target.z = 0;
        }
        track->value = target;
        *out = target;
        obj->pc += 3;
        return FALSE;
    }
    switch ((obj->pc[0] >> 16) & 0xF) {
    case 2:
        if (track->active) {
            ScriptSlot_Free(track->slot);
            track->slot = -1;
            track->active = FALSE;
        }
        obj->pc += 3;
        break;
    case 0:
        if (track->active) {
            result = TRUE;
            break;
        }
        if (track->slot < 0) {
            track->slot = ScriptSlot_Alloc(frame);
        }
        ScriptSlot_GetData(track->slot, &start);
        if (frame - start >= duration) {
            if (track->interp == 1) {
                target.x = 0;
                target.y = 0;
                target.z = 0;
            }
            track->value = target;
            *out = target;
            ScriptSlot_Free(track->slot);
            track->slot = -1;
            track->active = FALSE;
            obj->pc += 3;
            break;
        }
        sScriptInterpFuncs[track->interp](frame - start, duration, &track->value, &target, &current);
        *out = current;
        result = TRUE;
        break;
    case 1:
        if (track->active) {
            result = TRUE;
            break;
        }
        track->slot = ScriptSlot_Alloc(sScriptState.frame);
        ScriptSlot_SetData(track->slot, (u32 *)obj, 1);
        track->active = TRUE;
        obj->pc += 3;
        break;
    }
    return result;
}

// Carries on a move started with mode 1, from the command saved in its slot.
BOOL ScriptTrack_Update(ScriptObject *obj, ScriptTrack *track, VecFx32 *out) {
    VecFx32 target;
    VecFx32 current;
    s32 start;
    s32 frame = sScriptState.frame;
    u32 **data;
    u32 *pc;
    s32 duration;

    data = (u32 **)ScriptSlot_GetData(track->slot, &start);
    if (data == NULL) {
        return FALSE;
    }
    pc = *data;
    duration = (s16)pc[0];
    target.x = (s16)ScriptObject_GetOperand(obj, (pc[0] >> 20) & 0xF, pc[1] & 0xFFFF) << 4;
    target.y = (s16)ScriptObject_GetOperand(obj, (pc[0] >> 20) & 0xF, (pc[1] >> 16) & 0xFFFF) << 4;
    target.z = (s16)ScriptObject_GetOperand(obj, (pc[0] >> 20) & 0xF, pc[2] & 0xFFFF) << 4;
    if (duration >= 0) {
        if (frame - start >= duration) {
            if (track->interp == 1) {
                target.x = 0;
                target.y = 0;
                target.z = 0;
            }
            track->value = target;
            *out = target;
            ScriptSlot_Free(track->slot);
            track->slot = -1;
            track->active = FALSE;
        } else {
            sScriptInterpFuncs[track->interp](frame - start, duration, &track->value, &target, &current);
            *out = current;
        }
    }
    return TRUE;
}

// Linear interpolation from `from` to `to`.
BOOL ScriptTrack_Lerp(s32 elapsed, s32 duration, VecFx32 *from, VecFx32 *to, VecFx32 *out) {
    s32 remaining = duration - elapsed;

    out->x = (from->x * remaining + to->x * elapsed) / duration;
    out->y = (from->y * remaining + to->y * elapsed) / duration;
    out->z = (from->z * remaining + to->z * elapsed) / duration;
    return TRUE;
}

// Shake: `to` scaled down to 0 over the duration, the sign flipping every 2 frames.
BOOL ScriptTrack_Shake(s32 elapsed, s32 duration, VecFx32 *from, VecFx32 *to, VecFx32 *out) {
    s32 remaining = duration - elapsed;

    out->x = to->x * remaining / duration;
    out->y = to->y * remaining / duration;
    out->z = to->z * remaining / duration;
    if (remaining & 2) {
        out->x = -out->x;
        out->y = -out->y;
        out->z = -out->z;
    }
    return TRUE;
}

// Queues a copy of request. A queued request for the same thing (see the cases) is replaced
// instead, releasing what it had loaded. FALSE if the path is empty or the queue is full.
BOOL ScriptLoad_Queue(ScriptLoadRequest *request) {
    s16 head;
    s32 first = request->path[0];
    s16 tail;
    ScriptState *state = &sScriptState;

    if (first == 0) {
        return FALSE;
    }
    tail = state->requestTail;
    head = state->requestHead;
    if (head != tail) {
        s32 i = head;
        BOOL same = FALSE;

        while (i != tail) {
            ScriptLoadRequest *entry = &state->requests[i];

            switch (entry->type) {
            case 0:
                same = entry->type == request->type && entry->unk_24 == request->unk_24 &&
                       entry->unk_28 == request->unk_28;
                break;
            case 1:
            case 2:
                same = entry->type == request->type &&
                       entry->target->unk_14_0 == request->target->unk_14_0 &&
                       entry->target->unk_0C == request->target->unk_0C &&
                       entry->target->unk_10 == request->target->unk_10 &&
                       entry->target->unk_14_4 == request->target->unk_14_4;
                break;
            case 3:
                same = entry->type == request->type &&
                       entry->target->unk_14_0 == request->target->unk_14_0 &&
                       entry->path[0] == first;
                break;
            case 4:
                same = entry->type == request->type && entry->unk_28 == request->unk_28;
                break;
            }
            if (same) {
                if (entry->handle != NULL) {
                    File_Free(entry->handle);
                }
                if (entry->type == 3 && entry->callback != NULL) {
                    entry->callback(entry->callbackArg);
                }
                *entry = *request;
                return TRUE;
            }
            i++;
            if (i >= 0x90) {
                i = 0;
            }
        }
    }
    if (tail == head - 1 || (tail == 0x8F && head == 0)) {
        return FALSE;
    }
    state->requests[tail] = *request;
    state->requestTail++;
    if (state->requestTail >= 0x90) {
        state->requestTail = 0;
    }
    return TRUE;
}
