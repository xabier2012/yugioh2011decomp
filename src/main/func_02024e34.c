// Script interpreter. The state (data_0211e564) holds the pool of type-0 script objects (see
// func_02024778.c), 32 global variables, 256 data slots and the random seed. func_02024f30 runs
// an object's commands; the rest are its helpers: variables, arithmetic, conditions, slots.
#pragma thumb on

#include "functions.h"
#include "script.h"

// A value moved by script commands: three components eased towards a target over some
// frames. While a move runs, it holds a data slot with the start frame as its id.
typedef struct {
    /* 0x0 */ s32 x;
    /* 0x4 */ s32 y;
    /* 0x8 */ s32 z;
} Vec32;

typedef struct {
    /* 0x0 */ Vec32 value;
    /* 0xC */ s16 slot;  // -1: none
    /* 0xE */ s8 interp; // index into data_020ab39c; 1 also ends the move at 0
    /* 0xF */ u8 active : 1;
} UnkStruct_020254d0;

typedef BOOL (*UnkFunc_020ab39c)(s32 elapsed, s32 duration, Vec32 *from, Vec32 *to, Vec32 *out);

typedef struct {
    /* 0x00 */ u8 unk_00[0x38];
    /* 0x38 */ u32 unk_38;
} UnkStruct_020b7c8c;

extern UnkFunc_020ab39c data_020ab39c[]; // {func_02025780, func_020257dc}
extern UnkStruct_020b7c8c data_020b7c8c;
extern const s16 data_0209d568[]; // 4096 {sin, cos} pairs, 1.3.12 fixed point (0x1000 = 1.0)

BOOL func_02024e34(s32 objCount) {
    UnkStruct_0211e564 *state = &data_0211e564;
    s32 i = 0;

    func_020894c8(0, state, sizeof(UnkStruct_0211e564));
    data_0211e564.objCount = objCount;
    state->seed = (u16)data_020b7c8c.unk_38;
    for (; i < 0x100; i++) {
        state->slots[i].id = -1;
    }
    return TRUE;
}

BOOL func_02024e7c(void) {
    UnkStruct_0211e564 *state = &data_0211e564;
    s32 i;

    for (i = 0; i < state->objCount; i++) {
        UnkStruct_02024e34_Obj *obj = &state->objs[i];

        if (obj->pc != NULL) {
            func_02024f1c(obj);
        }
    }
    return TRUE;
}

BOOL func_02024eb0(void) {
    data_0211e564.frame++;
    return TRUE;
}

BOOL func_02024ec0(void) {
    return TRUE;
}

UnkStruct_02024e34_Obj *func_02024ec4(u32 *pc) {
    UnkStruct_0211e564 *state = &data_0211e564;
    UnkStruct_02024e34_Obj *obj;
    s32 i;

    for (i = 0; i < data_0211e564.objCount; i++) {
        if (state->objs[i].pc == NULL) {
            break;
        }
    }
    if (i >= data_0211e564.objCount) {
        return NULL;
    }
    obj = &state->objs[i];
    func_020894c8(0, obj, sizeof(UnkStruct_02024e34_Obj));
    obj->pc = pc;
    obj->idleFrames = 0;
    return obj;
}

BOOL func_02024f1c(UnkStruct_02024e34_Obj *obj) {
    if (obj->pc == NULL) {
        return FALSE;
    }
    obj->pc = NULL;
    return TRUE;
}

// Runs commands until one yields (TRUE: wait for the next frame) or an unknown one is found.
BOOL func_02024f30(UnkStruct_02024e34_Obj *obj) {
    BOOL done = FALSE;
    u32 *start = obj->pc;
    BOOL yield = FALSE;

    while (!yield && !done) {
        u32 *pc = obj->pc;
        u32 cmd = *pc;

        switch (cmd >> 24) {
        case 0x12:
            func_020253c4(obj, (*obj->pc >> 16) & 0xFF, *obj->pc & 0xFFFF);
            obj->pc++;
            break;
        case 0xF0:
            yield = TRUE;
            break;
        case 0x10: {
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
        case 0x11: {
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
        case 0xF2:
            if (obj->idleFrames < func_020253c4(obj, (cmd >> 16) & 0xFF, cmd & 0xFFFF)) {
                yield = TRUE;
            } else {
                obj->pc++;
            }
            break;
        case 0xF5: {
            s32 index = (cmd >> 16) & 0xFF;

            if (index >= 0x20) {
                (obj->vars - 0x20)[index] = cmd;
            } else if (index < 0x1C) {
                data_0211e564.vars[index] = cmd;
            }
            obj->pc++;
            break;
        }
        case 0xF6: {
            s32 index = (cmd >> 16) & 0xFF;
            s32 src = cmd & 0xFF;

            if (index >= 0x20) {
                (obj->vars - 0x20)[index] = func_020253c4(obj, 1, src);
            } else if (index < 0x1C) {
                data_0211e564.vars[index] = func_020253c4(obj, 1, src);
            }
            obj->pc++;
            break;
        }
        case 0xF7: {
            s16 value = func_020253c4(obj, (cmd >> 16) & 0xFF, pc[1] & 0xFFFF);

            func_02025284(obj, (cmd >> 8) & 0xFF, cmd & 0xFF, value);
            obj->pc += 2;
            break;
        }
        case 0xF8:
            obj->pc = (u32 *)pc[1];
            break;
        case 0xF9: {
            s32 mode = (cmd >> 16) & 0xFF;
            s32 count = cmd & 0xFF;
            s16 index = func_020253c4(obj, 1, (cmd >> 8) & 0xFF);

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
                    func_02024a2c(NULL, (u32 *)obj->pc[index + 1]);
                    func_02024afc(8);
                    yield = TRUE;
                    break;
                }
            }
            break;
        }
        case 0xFA: {
            s16 value = func_020253c4(obj, (cmd >> 16) & 0xFF, pc[1] & 0xFFFF);

            if (!func_0202535c(obj, (cmd >> 8) & 0xFF, cmd & 0xFF, value)) {
                yield = TRUE;
            } else {
                obj->pc += 2;
            }
            break;
        }
        case 0xFB: {
            s16 value = func_020253c4(obj, (cmd >> 16) & 0xFF, pc[1] & 0xFFFF);
            u16 timeout = obj->pc[1] >> 16;

            if (func_0202535c(obj, (cmd >> 8) & 0xFF, cmd & 0xFF, value)) {
                obj->pc = (u32 *)obj->pc[2];
            } else if (obj->idleFrames < timeout) {
                yield = TRUE;
            } else {
                obj->pc += 3;
            }
            break;
        }
        case 0xFC: {
            s32 i;

            for (i = 0; i < 4; i++) {
                if ((UnkStruct_02024e34_Trigger *)pc == obj->triggers[i] ||
                    obj->triggers[i] == NULL) {
                    break;
                }
            }
            if (i < 4) {
                obj->triggers[i] = (UnkStruct_02024e34_Trigger *)pc;
            }
            obj->pc += 3;
            break;
        }
        case 0xFD: {
            s32 i;

            for (i = 0; i < 4; i++) {
                obj->triggers[i] = NULL;
            }
            obj->pc++;
            break;
        }
        case 0xFE:
            obj->pc = pc + 1;
            func_02024a2c(NULL, (u32 *)pc[1]);
            func_02024afc(8);
            yield = TRUE;
            break;
        case 0xFF:
            switch (func_020253c4(obj, (cmd >> 16) & 0xFF, cmd & 0xFFFF)) {
            case 0:
                func_02024afc(1);
                break;
            case 1:
                func_02024afc(2);
                break;
            case 2:
                func_02024afc(4);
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

s32 func_02025228(void) {
    return data_0211e564.frame;
}

BOOL func_02025234(s32 index, s16 value) {
    data_0211e564.vars[index] = value;
    return TRUE;
}

s16 func_02025244(s32 index) {
    return data_0211e564.vars[index];
}

BOOL func_02025250(UnkStruct_02024e34_Obj *obj, s32 index, s16 value) {
    obj->vars[index] = value;
    return TRUE;
}

s16 func_0202525c(UnkStruct_02024e34_Obj *obj, s32 index) {
    return obj->vars[index];
}

BOOL func_02025268(s32 index, u32 value) {
    data_0211e564.unk_10B4[index] = value;
    return TRUE;
}

u32 func_02025278(s32 index) {
    return data_0211e564.unk_10B4[index];
}

// dest = current op value; ops 0-7 arithmetic, 8 random, 9 abs, 10 digit count, 11/12 cos/sin.
BOOL func_02025284(UnkStruct_02024e34_Obj *obj, s32 op, s32 dest, s32 value) {
    s32 digits = 1;
    s32 current = func_020253c4(obj, 1, dest);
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
        current = func_020253f0();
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
        data_0211e564.vars[dest] = result;
    }
    return TRUE;
}

BOOL func_0202535c(UnkStruct_02024e34_Obj *obj, u8 cond, u8 index, s16 value) {
    s32 current = func_020253c4(obj, 1, index);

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
s32 func_020253c4(UnkStruct_02024e34_Obj *obj, s32 kind, s32 value) {
    s32 result = 0;

    if (kind != 0) {
        if (kind == 1) {
            if (value >= 0x20) {
                result = (obj->vars - 0x20)[value];
            } else {
                result = data_0211e564.vars[value];
            }
        }
    } else {
        result = value;
    }
    return result;
}

u32 func_020253f0(void) {
    data_0211e564.seed = data_0211e564.seed * 0x343FD + 0x269EC3;
    return (data_0211e564.seed >> 16) & 0x7FFF;
}

s32 func_02025418(s32 id) {
    UnkStruct_0211e564 *state = &data_0211e564;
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

BOOL func_02025450(s32 slot) {
    UnkStruct_0211e564 *state = &data_0211e564;

    if (data_0211e564.slots[slot].id < 0) {
        return FALSE;
    }
    state->slots[slot].id = -1;
    return TRUE;
}

BOOL func_02025474(s32 slot, const u32 *src, s32 count) {
    UnkStruct_0211e564 *state = &data_0211e564;
    s32 i;

    if (data_0211e564.slots[slot].id < 0) {
        return FALSE;
    }
    for (i = 0; i < count; i++) {
        state->slots[slot].data[i] = src[i];
    }
    return TRUE;
}

u32 *func_020254a8(s32 slot, s32 *id) {
    UnkStruct_0211e564 *state = &data_0211e564;

    if (data_0211e564.slots[slot].id < 0) {
        return NULL;
    }
    if (id != NULL) {
        *id = state->slots[slot].id;
    }
    return state->slots[slot].data;
}

// Runs a move command: word 0 = duration (s16), mode (bits 16-19), operand kind (bits 20-23);
// words 1-2 = target x, y, z (s16 each, scaled by 16). Mode 0 eases towards the target, mode 1
// starts a move that func_02025688 carries on, mode 2 stops it. TRUE while the move goes on.
BOOL func_020254d0(UnkStruct_02024e34_Obj *obj, UnkStruct_020254d0 *track, Vec32 *out) {
    Vec32 target;
    Vec32 current;
    s32 start;
    s32 duration;
    s32 frame = data_0211e564.frame;
    BOOL result = FALSE;

    target.x = (s16)func_020253c4(obj, (obj->pc[0] >> 20) & 0xF, obj->pc[1] & 0xFFFF) << 4;
    target.y = (s16)func_020253c4(obj, (obj->pc[0] >> 20) & 0xF, (obj->pc[1] >> 16) & 0xFFFF) << 4;
    target.z = (s16)func_020253c4(obj, (obj->pc[0] >> 20) & 0xF, obj->pc[2] & 0xFFFF) << 4;
    duration = (s16)obj->pc[0];
    if (duration == 0) {
        if (track->active) {
            func_02025450(track->slot);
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
            func_02025450(track->slot);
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
            track->slot = func_02025418(frame);
        }
        func_020254a8(track->slot, &start);
        if (frame - start >= duration) {
            if (track->interp == 1) {
                target.x = 0;
                target.y = 0;
                target.z = 0;
            }
            track->value = target;
            *out = target;
            func_02025450(track->slot);
            track->slot = -1;
            track->active = FALSE;
            obj->pc += 3;
            break;
        }
        data_020ab39c[track->interp](frame - start, duration, &track->value, &target, &current);
        *out = current;
        result = TRUE;
        break;
    case 1:
        if (track->active) {
            result = TRUE;
            break;
        }
        track->slot = func_02025418(data_0211e564.frame);
        func_02025474(track->slot, (u32 *)obj, 1);
        track->active = TRUE;
        obj->pc += 3;
        break;
    }
    return result;
}

// Carries on a move started with mode 1, from the command saved in its slot.
BOOL func_02025688(UnkStruct_02024e34_Obj *obj, UnkStruct_020254d0 *track, Vec32 *out) {
    Vec32 target;
    Vec32 current;
    s32 start;
    s32 frame = data_0211e564.frame;
    u32 **data;
    u32 *pc;
    s32 duration;

    data = (u32 **)func_020254a8(track->slot, &start);
    if (data == NULL) {
        return FALSE;
    }
    pc = *data;
    duration = (s16)pc[0];
    target.x = (s16)func_020253c4(obj, (pc[0] >> 20) & 0xF, pc[1] & 0xFFFF) << 4;
    target.y = (s16)func_020253c4(obj, (pc[0] >> 20) & 0xF, (pc[1] >> 16) & 0xFFFF) << 4;
    target.z = (s16)func_020253c4(obj, (pc[0] >> 20) & 0xF, pc[2] & 0xFFFF) << 4;
    if (duration >= 0) {
        if (frame - start >= duration) {
            if (track->interp == 1) {
                target.x = 0;
                target.y = 0;
                target.z = 0;
            }
            track->value = target;
            *out = target;
            func_02025450(track->slot);
            track->slot = -1;
            track->active = FALSE;
        } else {
            data_020ab39c[track->interp](frame - start, duration, &track->value, &target, &current);
            *out = current;
        }
    }
    return TRUE;
}

// Linear interpolation from `from` to `to`.
BOOL func_02025780(s32 elapsed, s32 duration, Vec32 *from, Vec32 *to, Vec32 *out) {
    s32 remaining = duration - elapsed;

    out->x = (from->x * remaining + to->x * elapsed) / duration;
    out->y = (from->y * remaining + to->y * elapsed) / duration;
    out->z = (from->z * remaining + to->z * elapsed) / duration;
    return TRUE;
}

// Shake: `to` scaled down to 0 over the duration, the sign flipping every 2 frames.
BOOL func_020257dc(s32 elapsed, s32 duration, Vec32 *from, Vec32 *to, Vec32 *out) {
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
BOOL func_0202582c(UnkStruct_0211e564_Request *request) {
    s16 head;
    s32 first = request->path[0];
    s16 tail;
    UnkStruct_0211e564 *state = &data_0211e564;

    if (first == 0) {
        return FALSE;
    }
    tail = state->requestTail;
    head = state->requestHead;
    if (head != tail) {
        s32 i = head;
        BOOL same = FALSE;

        while (i != tail) {
            UnkStruct_0211e564_Request *entry = &state->requests[i];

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
                    func_02016aa8(entry->handle);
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
