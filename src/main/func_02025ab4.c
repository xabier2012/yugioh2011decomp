// Queue of resource loads in the script state (see include/script.h): runs the oldest
// request (func_02025ab4), counts, flushes, and saves/restores a 0x30-byte block of the state.
// func_0202582c (queue a request) is in func_02024e34.c; func_020259b4 (cancel) does not
// match yet.
#pragma thumb on

#include "functions.h"
#include "script.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x08];
    /* 0x08 */ u32 size;
    /* 0x0C */ void *data;
} UnkStruct_02025ab4;

extern const char data_020ab3a4[]; // "/card16/"
extern const char data_020ab3b0[]; // "/card128/"
extern const char data_020ab3bc[]; // "/card64/"
extern const char data_020ab3c8[]; // "/monmini/"
extern const char data_020ab3d4[]; // "/card24/"

s32 func_02016c98(const char *str, const char *sub);
void *func_0202b2bc(s32 id);
void *func_0202b368(s32 id);
void *func_0202b3c0(s32 id);
void *func_0202b420(s32 id);
void *func_0202b82c(const char *path, u32 unk);
void func_0201c03c(UnkStruct_0211e564_RequestTarget *target);
void func_0201c0b4(void *handle, s32 unk1, s32 unk2);
void func_02083a80(void);
void func_02083a90(void *data, s32 dest, u32 size);
void func_02083ad4(void);

// The four decimal digits at s.
#define DIGITS4(s) \
    (((s)[0] - '0') * 1000 + ((s)[1] - '0') * 100 + ((s)[2] - '0') * 10 + ((s)[3] - '0'))

// Runs the oldest request: loads it (mode 0, 1), then uses and releases it (mode 0, 2).
// mode 1 only loads; mode 2 does nothing until the load is done. FALSE if the queue is empty.
BOOL func_02025ab4(s32 mode) {
    UnkStruct_0211e564 *state = &data_0211e564;
    UnkStruct_0211e564_Request *entry;

    if (data_0211e564.requestHead == data_0211e564.requestTail) {
        return FALSE;
    }
    entry = &state->requests[state->requestHead];
    if (entry->handle == NULL) {
        if (mode == 2) {
            return FALSE;
        }
        switch (entry->type) {
        case 0:
            if (func_02016c98(entry->path, data_020ab3a4) >= 0) {
                entry->handle = func_0202b3c0(DIGITS4(&entry->path[8]));
            } else if (func_02016c98(entry->path, data_020ab3b0) >= 0) {
                entry->handle = func_0202b420(DIGITS4(&entry->path[9]));
            } else if (func_02016c98(entry->path, data_020ab3bc) >= 0) {
                entry->handle = func_0202b368(DIGITS4(&entry->path[8]));
            } else if (func_02016c98(entry->path, data_020ab3c8) >= 0) {
                entry->handle = func_0202b82c(entry->path, (u32)(entry->unk_24 - 0x36000) >> 12);
            } else {
                entry->handle = func_020168e8(entry->path, 4, 0);
            }
            break;
        case 1:
            entry->handle = func_020168e8(entry->path, 4, 0);
            entry->target->handle = entry->handle;
            break;
        case 2:
            if (func_02016c98(entry->path, data_020ab3d4) >= 0) {
                entry->handle = func_0202b2bc(DIGITS4(&entry->path[8]));
            } else {
                entry->handle = func_020168e8(entry->path, 4, 0);
            }
            entry->target->handle = entry->handle;
            break;
        case 3:
        case 4:
            break;
        }
        if (mode == 1) {
            return TRUE;
        }
    } else if (mode == 1) {
        return TRUE;
    }
    switch (entry->type) {
    case 0:
        func_0201c0b4(entry->handle, entry->unk_24, entry->unk_28);
        break;
    case 1:
    case 2:
        func_0201c03c(entry->target);
        break;
    case 3:
        if (entry->target->unk_10 != -1) {
            func_0201c03c(entry->target);
        }
        break;
    case 4:
        func_02083a80();
        func_02083a90(((UnkStruct_02025ab4 *)entry->callbackArg)->data, entry->unk_28,
                      ((UnkStruct_02025ab4 *)entry->callbackArg)->size);
        func_02083ad4();
        break;
    }
    func_02016aa8(entry->handle);
    entry->handle = NULL;
    if (entry->callback != NULL) {
        entry->callback(entry->callbackArg);
    }
    state->requestHead++;
    if (state->requestHead >= 0x90) {
        state->requestHead = 0;
    }
    return TRUE;
}


// Number of queued type-3 requests.
s32 func_02025cfc(void) {
    s32 count = 0;
    UnkStruct_0211e564 *state = &data_0211e564;

    if (data_0211e564.requestHead != data_0211e564.requestTail) {
        s32 i = state->requestHead;

        while (i != state->requestTail) {
            if (state->requests[i].type == 3) {
                count++;
            }
            i++;
            if (i >= 0x90) {
                i = 0;
            }
        }
    }
    return count;
}

// Empties the queue. As written it advances requestTail, not requestHead: only the oldest
// entry's handle is released, then the loop runs until the tail wraps round to the head.
BOOL func_02025d4c(void) {
    UnkStruct_0211e564 *state = &data_0211e564;

    while (state->requestHead != state->requestTail) {
        UnkStruct_0211e564_Request *request = &state->requests[state->requestHead];

        if (request->handle != NULL) {
            func_02016aa8(request->handle);
            request->handle = NULL;
        }
        state->requestTail++;
        if (state->requestTail >= 0x90) {
            state->requestTail = 0;
        }
    }
    return TRUE;
}

BOOL func_02025da4(UnkStruct_0211e564_3478 *src) {
    data_0211e564.unk_3478 = *src;
    return TRUE;
}

BOOL func_02025dbc(UnkStruct_0211e564_3478 *dest) {
    *dest = data_0211e564.unk_3478;
    return TRUE;
}
