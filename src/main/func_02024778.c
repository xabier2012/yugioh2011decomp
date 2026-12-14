// Script contexts: up to 8 running scripts, each owning up to 162 objects of 7 types.
// A script is a list of u32 commands whose top byte is the opcode: 0xF1 starts the object list
// (pairs of {arg, type} words), 0xF0 ends it, and 0x00 ends the script.
#pragma thumb on

#include "functions.h"
#include "script.h"

typedef struct {
    /* 0x00 */ s32 state; // 0: idle, 1: running, 2: paused
    /* 0x04 */ s32 current;
    /* 0x08 */ s32 activeCount;
    /* 0x0C */ void *unk_0C[3];
    /* 0x18 */ s32 unk_18[7]; // per object type, the argument of its init function
                              // (type 0: number of objects)
    /* 0x34 */ UnkStruct_0211a79c_Elem elems[8];
} UnkStruct_0211a79c;

extern UnkStruct_0211a79c data_0211a79c;
extern s32 data_020ab380[7];

void func_02082b38(void);
void func_0201e08c(s32 arg0);
void func_0201e0d0(void);
void *func_0201e11c(u32 arg);
void func_0201e164(void *obj);
void func_0201e18c(void *obj);
void func_0201e54c(void *obj);
void func_0201ef98(s32 arg0);
void func_0201f030(void);
void func_0201f09c(void);
void *func_0201f0c4(u32 arg);
void func_0201f110(void *obj);
void func_0201f140(void *obj);
void func_0201f71c(void *obj);
void func_02025dd4(s32 arg0);
void func_02025f24(void);
void *func_02025f78(u32 arg);
void func_02025fc0(void *obj);
void func_02025fdc(void *obj);
void func_020263c8(void *obj);
void func_02026720(s32 arg0);
void func_02026764(void);
void *func_02026788(u32 arg);
void func_020267d8(void *obj);
void func_020267ec(void *obj);
void func_0202692c(void *obj);
void func_02026a0c(s32 arg0);
void func_02026a7c(void);
void func_02026ab8(void);
void *func_02026ac8(u32 arg);
void func_02026b14(void *obj);
void func_02026b40(void *obj);
void func_0202771c(void *obj);
void func_02028f0c(s32 arg0);
void func_02028f54(void);
void *func_02028f7c(u32 arg);
void func_02028fcc(void *obj);
void func_02028fe4(void *obj);
void func_020292b4(void *obj);

BOOL func_02024904(UnkStruct_0211a79c_Elem *elem);
BOOL func_020249dc(UnkStruct_0211a79c_Elem *elem);
BOOL func_02024a0c(UnkStruct_0211a79c_Elem *elem);
BOOL func_02024b88(UnkStruct_0211a79c *work);
BOOL func_02024d0c(UnkStruct_0211a79c *work);
s32 func_02024db0(UnkStruct_0211a79c_Elem *elem, u32 *script);

BOOL func_02024778(void) {
    UnkStruct_0211a79c *work = &data_0211a79c;
    s32 i;

    func_020894c8(0, work, sizeof(UnkStruct_0211a79c));
    for (i = 0; i < 7; i++) {
        work->unk_18[i] = data_020ab380[i];
    }
    func_02024e34(work->unk_18[0]);
    return TRUE;
}

BOOL func_020247b0(void) {
    UnkStruct_0211a79c *work = &data_0211a79c;
    UnkStruct_0211a79c_Elem *elem;
    s32 i;

    for (i = 0; i < 8; i++) {
        elem = &work->elems[i];
        if (elem->script != NULL) {
            func_02024904(elem);
        }
    }
    func_02025d4c();
    func_02024e7c();
    func_020894c8(0, work, sizeof(UnkStruct_0211a79c));
    return TRUE;
}

BOOL func_020247f4(void) {
    UnkStruct_0211a79c *work = &data_0211a79c;

    switch (work->state) {
    case 0:
        break;
    case 1:
        func_02024b88(work);
        break;
    case 2:
        break;
    }
    return TRUE;
}

BOOL func_02024814(void) {
    UnkStruct_0211a79c *work = &data_0211a79c;

    switch (work->state) {
    case 0:
        break;
    case 1:
    case 2:
        func_02024d0c(work);
        break;
    }
    return TRUE;
}

BOOL func_02024834(s32 index, void *value) {
    data_0211a79c.unk_0C[index] = value;
    return TRUE;
}

void *func_02024844(s32 index) {
    return data_0211a79c.unk_0C[index];
}

BOOL func_02024850(s32 index, s32 value) {
    data_0211a79c.unk_18[index] = value;
    return TRUE;
}

// Starts a script in the first free context.
UnkStruct_0211a79c_Elem *func_02024860(u32 *script) {
    UnkStruct_0211a79c *work = &data_0211a79c;
    UnkStruct_0211a79c_Elem *elem;
    s32 i;

    for (i = 0; i < 8; i++) {
        if (work->elems[i].script == NULL) {
            break;
        }
    }
    elem = &work->elems[i];
    func_020894c8(0, elem, sizeof(UnkStruct_0211a79c_Elem));
    elem->script = script;
    if (work->activeCount == 0) {
        func_02024e34(work->unk_18[0]);
        if (data_0211a79c.unk_0C[1] == NULL) {
            func_02025dd4(work->unk_18[1]);
            func_02026720(work->unk_18[2]);
            func_02026a0c(work->unk_18[3]);
        }
        if (data_0211a79c.unk_0C[2] == NULL) {
            func_0201e08c(work->unk_18[4]);
            func_0201ef98(work->unk_18[5]);
        }
        func_02028f0c(work->unk_18[6]);
    }
    while (TRUE) {
        u32 op = *script >> 24;

        if (op == 0) {
            return NULL;
        }
        if (op == 0xF1) {
            elem->entryCount = func_02024db0(elem, script);
            break;
        }
        script++;
    }
    work->activeCount++;
    return elem;
}

BOOL func_02024904(UnkStruct_0211a79c_Elem *elem) {
    UnkStruct_0211a79c *work = &data_0211a79c;
    s32 i;

    if (work->state == 0) {
        return TRUE;
    }
    if (elem->script == NULL) {
        return FALSE;
    }
    for (i = 0; i < elem->entryCount; i++) {
        UnkStruct_0211a79c_Entry *entry = &elem->entries[i];

        switch (entry->type) {
        case 0:
            func_02024f1c(entry->obj);
            break;
        case 1:
            func_02025fc0(entry->obj);
            break;
        case 2:
            func_020267d8(entry->obj);
            break;
        case 3:
            func_02026b14(entry->obj);
            break;
        case 4:
            func_0201e164(entry->obj);
            break;
        case 5:
            func_0201f110(entry->obj);
            break;
        case 6:
            func_02028fcc(entry->obj);
            break;
        }
    }
    if (elem->callback != NULL) {
        elem->callback(elem->callbackArg);
    }
    func_020894c8(0, elem, sizeof(UnkStruct_0211a79c_Elem));
    if (--work->activeCount == 0) {
        work->state = 0;
        func_02024e7c();
        if (data_0211a79c.unk_0C[1] == NULL) {
            func_02025f24();
            func_02026764();
            func_02026a7c();
        }
        if (data_0211a79c.unk_0C[2] == NULL) {
            func_0201e0d0();
            func_0201f030();
        }
        func_02028f54();
    }
    return TRUE;
}

BOOL func_020249dc(UnkStruct_0211a79c_Elem *elem) {
    UnkStruct_0211a79c *work = &data_0211a79c;

    if (work->state != 1) {
        return TRUE;
    }
    if (elem->script == NULL) {
        return FALSE;
    }
    elem->paused = TRUE;
    work->state = 2;
    return TRUE;
}

BOOL func_02024a0c(UnkStruct_0211a79c_Elem *elem) {
    UnkStruct_0211a79c *work = &data_0211a79c;

    if (elem->script == NULL) {
        return FALSE;
    }
    elem->paused = FALSE;
    work->state = 1;
    return TRUE;
}

// Replaces the script of a context (the current one if elem is NULL).
BOOL func_02024a2c(UnkStruct_0211a79c_Elem *elem, u32 *script) {
    UnkStruct_0211a79c *work = &data_0211a79c;
    s32 i;

    if (elem == NULL) {
        elem = &work->elems[work->current];
    }
    for (i = 0; i < elem->entryCount; i++) {
        UnkStruct_0211a79c_Entry *entry = &elem->entries[i];

        switch (entry->type) {
        case 0:
            func_02024f1c(entry->obj);
            break;
        case 1:
            func_02025fc0(entry->obj);
            break;
        case 2:
            func_020267d8(entry->obj);
            break;
        case 3:
            func_02026b14(entry->obj);
            break;
        case 4:
            func_0201e164(entry->obj);
            break;
        case 5:
            func_0201f110(entry->obj);
            break;
        case 6:
            func_02028fcc(entry->obj);
            break;
        }
    }
    func_020894c8(0, elem, sizeof(UnkStruct_0211a79c_Elem));
    elem->script = script;
    while (TRUE) {
        u32 op = *script >> 24;

        if (op == 0) {
            return FALSE;
        }
        if (op == 0xF1) {
            elem->entryCount = func_02024db0(elem, script);
            break;
        }
        script++;
    }
    elem->requests |= 8;
    return TRUE;
}

BOOL func_02024aec(UnkStruct_0211a79c_Elem *elem) {
    if (elem->script != NULL) {
        return TRUE;
    }
    return FALSE;
}

BOOL func_02024afc(u32 requests) {
    UnkStruct_0211a79c_Elem *elem = &data_0211a79c.elems[data_0211a79c.current];

    elem->requests |= requests;
    if (elem->script != NULL) {
        return TRUE;
    }
    return FALSE;
}

UnkStruct_0211a79c_Elem *func_02024b28(void) {
    return &data_0211a79c.elems[data_0211a79c.current];
}

BOOL func_02024b40(UnkStruct_0211a79c_Elem *elem, void (*callback)(void *arg), void *arg) {
    elem->callback = callback;
    elem->callbackArg = arg;
    return TRUE;
}

// Returns the object of the nth entry of the given type.
void *func_02024b48(UnkStruct_0211a79c_Elem *elem, s32 type, s32 nth) {
    s32 i;
    s32 n = 0;

    for (i = 0; i < elem->entryCount; i++) {
        UnkStruct_0211a79c_Entry *entry = &elem->entries[i];

        if (entry->type == type) {
            if (n == nth) {
                return entry->obj;
            }
            n++;
        }
    }
    return NULL;
}

BOOL func_02024b78(void *arg0, s32 arg1, s16 arg2) {
    return func_02025250(arg0, arg1, arg2);
}

s16 func_02024b80(void *arg0, s32 arg1) {
    return func_0202525c(arg0, arg1);
}

BOOL func_02024b88(UnkStruct_0211a79c *work) {
    for (work->current = 0; work->current < 8; work->current++) {
        UnkStruct_0211a79c_Elem *elem = &work->elems[work->current];
        s32 i;

        if (elem->script == NULL || elem->paused) {
            continue;
        }
        for (i = 0; i < elem->entryCount; i++) {
            UnkStruct_0211a79c_Entry *entry = &elem->entries[i];
            UnkStruct_02024e34_Obj *obj = entry->obj;

            if (elem->unk_000_1) {
                s32 j;

                for (j = 0; j < 4; j++) {
                    UnkStruct_02024e34_Trigger *trigger = obj->triggers[j];

                    if (trigger != NULL) {
                        u32 value = trigger->unk_00;
                        s16 result = func_020253c4(obj, (value >> 16) & 0xFF, trigger->unk_04 & 0xFFFF);

                        if (func_0202535c(obj, value >> 8, value, result)) {
                            obj->pc = trigger->target;
                            for (j = 0; j < 4; j++) {
                                obj->triggers[j] = NULL;
                            }
                            obj->idleFrames = 0;
                        }
                    }
                }
            }
            switch (entry->type) {
            case 0: {
                u32 *start = obj->pc;

                while ((*obj->pc >> 24) != 0xF0) {
                    if (func_02024f30(obj)) {
                        break;
                    }
                }
                if (obj->pc != start) {
                    obj->idleFrames = 0;
                } else {
                    obj->idleFrames++;
                }
                break;
            }
            case 1:
                func_02025fdc(entry->obj);
                break;
            case 2:
                func_020267ec(entry->obj);
                break;
            case 3:
                func_02026b40(entry->obj);
                break;
            case 4:
                func_0201e18c(entry->obj);
                break;
            case 5:
                func_0201f140(entry->obj);
                break;
            case 6:
                func_02028fe4(entry->obj);
                break;
            }
            if (elem->requests & 8) {
                break;
            }
        }
        if (elem->requests & 1) {
            func_02024904(elem);
        } else if (elem->requests & 4) {
            func_02024a0c(elem);
        } else if (elem->requests & 2) {
            func_020249dc(elem);
        }
        elem->requests = 0;
    }
    func_02024eb0();
    return TRUE;
}

BOOL func_02024d0c(UnkStruct_0211a79c *work) {
    s32 i;

    func_02082b38();
    func_02026ab8();
    for (work->current = 0; work->current < 8; work->current++) {
        UnkStruct_0211a79c_Elem *elem = &work->elems[work->current];

        if (elem->script == NULL || elem->paused) {
            continue;
        }
        for (i = 0; i < elem->entryCount; i++) {
            UnkStruct_0211a79c_Entry *entry = &elem->entries[i];

            switch (entry->type) {
            case 1:
                func_020263c8(entry->obj);
                break;
            case 2:
                func_0202692c(entry->obj);
                break;
            case 3:
                func_0202771c(entry->obj);
                break;
            case 4:
                func_0201e54c(entry->obj);
                break;
            case 5:
                func_0201f71c(entry->obj);
                break;
            case 6:
                func_020292b4(entry->obj);
                break;
            }
        }
    }
    func_0201f09c();
    func_02024ec0();
    return TRUE;
}

// Creates the objects listed after the 0xF1 command; returns how many were created.
s32 func_02024db0(UnkStruct_0211a79c_Elem *elem, u32 *script) {
    UnkStruct_0211a79c_Entry *entry = elem->entries;
    s32 i;

    script++;
    for (i = 0; i < 162; entry++, i++) {
        if ((*script >> 24) == 0xF0) {
            break;
        }
        entry->arg = *script++;
        entry->type = *script++;
        switch (entry->type) {
        case 0:
            entry->obj = func_02024ec4((u32 *)entry->arg);
            break;
        case 1:
            entry->obj = func_02025f78(entry->arg);
            break;
        case 2:
            entry->obj = func_02026788(entry->arg);
            break;
        case 3:
            entry->obj = func_02026ac8(entry->arg);
            break;
        case 4:
            entry->obj = func_0201e11c(entry->arg);
            break;
        case 5:
            entry->obj = func_0201f0c4(entry->arg);
            break;
        case 6:
            entry->obj = func_02028f7c(entry->arg);
            break;
        default:
            i--;
            entry--;
            break;
        }
    }
    return i;
}
