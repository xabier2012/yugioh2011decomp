// The script system: up to SCRIPT_MAX_CONTEXTS running scripts (contexts), each owning up to
// SCRIPT_MAX_OBJECTS objects of SCRIPT_OBJECT_TYPE_COUNT kinds. The script format and its
// commands are described in include/script.h: SCRIPT_CMD_OBJECTS starts the object list (pairs
// of {argument, type} words), SCRIPT_CMD_END ends it, and SCRIPT_CMD_EOF ends the script.
#pragma thumb on

#include "functions.h"
#include "gx.h"
#include "mi.h"
#include "script.h"

enum {
    SCRIPT_SYSTEM_IDLE,
    SCRIPT_SYSTEM_RUNNING,
    SCRIPT_SYSTEM_PAUSED
};

typedef struct {
    /* 0x00 */ s32 state; // SCRIPT_SYSTEM_*
    /* 0x04 */ s32 current;
    /* 0x08 */ s32 activeCount;
    /* 0x0C */ void *unk_0C[3];
    // Per object type, the argument of its init function (the number of objects to allocate).
    /* 0x18 */ s32 initArgs[SCRIPT_OBJECT_TYPE_COUNT];
    /* 0x34 */ ScriptContext elems[SCRIPT_MAX_CONTEXTS];
} ScriptSystem;

extern ScriptSystem sScriptSystem;
extern s32 sScriptDefaultInitArgs[SCRIPT_OBJECT_TYPE_COUNT];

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

BOOL Script_Stop(ScriptContext *elem);
BOOL Script_Pause(ScriptContext *elem);
BOOL Script_Resume(ScriptContext *elem);
BOOL Script_UpdateContexts(ScriptSystem *work);
BOOL Script_DrawContexts(ScriptSystem *work);
s32 Script_CreateObjects(ScriptContext *elem, u32 *script);

BOOL Script_Init(void) {
    ScriptSystem *work = &sScriptSystem;
    s32 i;

    MIi_CpuClear32(0, work, sizeof(ScriptSystem));
    for (i = 0; i < SCRIPT_OBJECT_TYPE_COUNT; i++) {
        work->initArgs[i] = sScriptDefaultInitArgs[i];
    }
    ScriptState_Init(work->initArgs[SCRIPT_OBJECT_BASE]);
    return TRUE;
}

BOOL Script_Exit(void) {
    ScriptSystem *work = &sScriptSystem;
    ScriptContext *elem;
    s32 i;

    for (i = 0; i < SCRIPT_MAX_CONTEXTS; i++) {
        elem = &work->elems[i];
        if (elem->script != NULL) {
            Script_Stop(elem);
        }
    }
    ScriptLoad_Flush();
    ScriptObject_DeleteAll();
    MIi_CpuClear32(0, work, sizeof(ScriptSystem));
    return TRUE;
}

BOOL Script_Update(void) {
    ScriptSystem *work = &sScriptSystem;

    switch (work->state) {
    case SCRIPT_SYSTEM_IDLE:
        break;
    case SCRIPT_SYSTEM_RUNNING:
        Script_UpdateContexts(work);
        break;
    case SCRIPT_SYSTEM_PAUSED:
        break;
    }
    return TRUE;
}

BOOL Script_Draw(void) {
    ScriptSystem *work = &sScriptSystem;

    switch (work->state) {
    case SCRIPT_SYSTEM_IDLE:
        break;
    case SCRIPT_SYSTEM_RUNNING:
    case SCRIPT_SYSTEM_PAUSED:
        Script_DrawContexts(work);
        break;
    }
    return TRUE;
}

BOOL func_02024834(s32 index, void *value) {
    sScriptSystem.unk_0C[index] = value;
    return TRUE;
}

void *func_02024844(s32 index) {
    return sScriptSystem.unk_0C[index];
}

BOOL Script_SetInitArg(s32 index, s32 value) {
    sScriptSystem.initArgs[index] = value;
    return TRUE;
}

// Starts a script in the first free context.
ScriptContext *Script_Start(u32 *script) {
    ScriptSystem *work = &sScriptSystem;
    ScriptContext *elem;
    s32 i;

    for (i = 0; i < SCRIPT_MAX_CONTEXTS; i++) {
        if (work->elems[i].script == NULL) {
            break;
        }
    }
    elem = &work->elems[i];
    MIi_CpuClear32(0, elem, sizeof(ScriptContext));
    elem->script = script;
    if (work->activeCount == 0) {
        ScriptState_Init(work->initArgs[SCRIPT_OBJECT_BASE]);
        if (sScriptSystem.unk_0C[1] == NULL) {
            ScriptCamera_InitPool(work->initArgs[SCRIPT_OBJECT_CAMERA]);
            ScriptLights_InitPool(work->initArgs[SCRIPT_OBJECT_LIGHTS]);
            ScriptObj3d_InitPool(work->initArgs[SCRIPT_OBJECT_OBJ3D]);
        }
        if (sScriptSystem.unk_0C[2] == NULL) {
            func_0201e08c(work->initArgs[SCRIPT_OBJECT_TYPE4]);
            func_0201ef98(work->initArgs[SCRIPT_OBJECT_TYPE5]);
        }
        ScriptScreenFx_InitPool(work->initArgs[SCRIPT_OBJECT_SCREEN_FX]);
    }
    while (TRUE) {
        u32 op = SCRIPT_OPCODE(*script);

        if (op == SCRIPT_CMD_EOF) {
            return NULL;
        }
        if (op == SCRIPT_CMD_OBJECTS) {
            elem->entryCount = Script_CreateObjects(elem, script);
            break;
        }
        script++;
    }
    work->activeCount++;
    return elem;
}

BOOL Script_Stop(ScriptContext *elem) {
    ScriptSystem *work = &sScriptSystem;
    s32 i;

    if (work->state == SCRIPT_SYSTEM_IDLE) {
        return TRUE;
    }
    if (elem->script == NULL) {
        return FALSE;
    }
    for (i = 0; i < elem->entryCount; i++) {
        ScriptEntry *entry = &elem->entries[i];

        switch (entry->type) {
        case SCRIPT_OBJECT_BASE:
            ScriptObject_Delete(entry->obj);
            break;
        case SCRIPT_OBJECT_CAMERA:
            ScriptCamera_Delete(entry->obj);
            break;
        case SCRIPT_OBJECT_LIGHTS:
            ScriptLights_Delete(entry->obj);
            break;
        case SCRIPT_OBJECT_OBJ3D:
            ScriptObj3d_Delete(entry->obj);
            break;
        case SCRIPT_OBJECT_TYPE4:
            func_0201e164(entry->obj);
            break;
        case SCRIPT_OBJECT_TYPE5:
            func_0201f110(entry->obj);
            break;
        case SCRIPT_OBJECT_SCREEN_FX:
            ScriptScreenFx_Delete(entry->obj);
            break;
        }
    }
    if (elem->callback != NULL) {
        elem->callback(elem->callbackArg);
    }
    MIi_CpuClear32(0, elem, sizeof(ScriptContext));
    if (--work->activeCount == 0) {
        work->state = SCRIPT_SYSTEM_IDLE;
        ScriptObject_DeleteAll();
        if (sScriptSystem.unk_0C[1] == NULL) {
            ScriptCamera_FreePool();
            ScriptLights_FreePool();
            ScriptObj3d_FreePool();
        }
        if (sScriptSystem.unk_0C[2] == NULL) {
            func_0201e0d0();
            func_0201f030();
        }
        ScriptScreenFx_FreePool();
    }
    return TRUE;
}

BOOL Script_Pause(ScriptContext *elem) {
    ScriptSystem *work = &sScriptSystem;

    if (work->state != SCRIPT_SYSTEM_RUNNING) {
        return TRUE;
    }
    if (elem->script == NULL) {
        return FALSE;
    }
    elem->paused = TRUE;
    work->state = SCRIPT_SYSTEM_PAUSED;
    return TRUE;
}

BOOL Script_Resume(ScriptContext *elem) {
    ScriptSystem *work = &sScriptSystem;

    if (elem->script == NULL) {
        return FALSE;
    }
    elem->paused = FALSE;
    work->state = SCRIPT_SYSTEM_RUNNING;
    return TRUE;
}

// Replaces the script of a context (the current one if elem is NULL).
BOOL Script_Replace(ScriptContext *elem, u32 *script) {
    ScriptSystem *work = &sScriptSystem;
    s32 i;

    if (elem == NULL) {
        elem = &work->elems[work->current];
    }
    for (i = 0; i < elem->entryCount; i++) {
        ScriptEntry *entry = &elem->entries[i];

        switch (entry->type) {
        case SCRIPT_OBJECT_BASE:
            ScriptObject_Delete(entry->obj);
            break;
        case SCRIPT_OBJECT_CAMERA:
            ScriptCamera_Delete(entry->obj);
            break;
        case SCRIPT_OBJECT_LIGHTS:
            ScriptLights_Delete(entry->obj);
            break;
        case SCRIPT_OBJECT_OBJ3D:
            ScriptObj3d_Delete(entry->obj);
            break;
        case SCRIPT_OBJECT_TYPE4:
            func_0201e164(entry->obj);
            break;
        case SCRIPT_OBJECT_TYPE5:
            func_0201f110(entry->obj);
            break;
        case SCRIPT_OBJECT_SCREEN_FX:
            ScriptScreenFx_Delete(entry->obj);
            break;
        }
    }
    MIi_CpuClear32(0, elem, sizeof(ScriptContext));
    elem->script = script;
    while (TRUE) {
        u32 op = SCRIPT_OPCODE(*script);

        if (op == SCRIPT_CMD_EOF) {
            return FALSE;
        }
        if (op == SCRIPT_CMD_OBJECTS) {
            elem->entryCount = Script_CreateObjects(elem, script);
            break;
        }
        script++;
    }
    elem->requests |= SCRIPT_REQUEST_RESTARTED;
    return TRUE;
}

BOOL Script_IsActive(ScriptContext *elem) {
    if (elem->script != NULL) {
        return TRUE;
    }
    return FALSE;
}

BOOL Script_Request(u32 requests) {
    ScriptContext *elem = &sScriptSystem.elems[sScriptSystem.current];

    elem->requests |= requests;
    if (elem->script != NULL) {
        return TRUE;
    }
    return FALSE;
}

ScriptContext *Script_GetCurrent(void) {
    return &sScriptSystem.elems[sScriptSystem.current];
}

BOOL Script_SetCallback(ScriptContext *elem, void (*callback)(void *arg), void *arg) {
    elem->callback = callback;
    elem->callbackArg = arg;
    return TRUE;
}

// Returns the object of the nth entry of the given type.
void *Script_GetObject(ScriptContext *elem, s32 type, s32 nth) {
    s32 i;
    s32 n = 0;

    for (i = 0; i < elem->entryCount; i++) {
        ScriptEntry *entry = &elem->entries[i];

        if (entry->type == type) {
            if (n == nth) {
                return entry->obj;
            }
            n++;
        }
    }
    return NULL;
}

BOOL Script_SetObjectVar(void *obj, s32 index, s16 value) {
    return ScriptObject_SetVar(obj, index, value);
}

s16 Script_GetObjectVar(void *obj, s32 index) {
    return ScriptObject_GetVar(obj, index);
}

BOOL Script_UpdateContexts(ScriptSystem *work) {
    for (work->current = 0; work->current < SCRIPT_MAX_CONTEXTS; work->current++) {
        ScriptContext *elem = &work->elems[work->current];
        s32 i;

        if (elem->script == NULL || elem->paused) {
            continue;
        }
        for (i = 0; i < elem->entryCount; i++) {
            ScriptEntry *entry = &elem->entries[i];
            ScriptObject *obj = entry->obj;

            if (elem->unk_000_1) {
                s32 j;

                for (j = 0; j < 4; j++) {
                    ScriptTrigger *trigger = obj->triggers[j];

                    if (trigger != NULL) {
                        u32 value = trigger->unk_00;
                        s16 result = ScriptObject_GetOperand(obj, (value >> 16) & 0xFF, trigger->unk_04 & 0xFFFF);

                        if (ScriptObject_TestCondition(obj, value >> 8, value, result)) {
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
            case SCRIPT_OBJECT_BASE: {
                u32 *start = obj->pc;

                while (SCRIPT_OPCODE(*obj->pc) != SCRIPT_CMD_END) {
                    if (ScriptObject_Run(obj)) {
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
                ScriptCamera_Run(entry->obj);
                break;
            case 2:
                ScriptLights_Run(entry->obj);
                break;
            case 3:
                ScriptObj3d_Run(entry->obj);
                break;
            case 4:
                func_0201e18c(entry->obj);
                break;
            case 5:
                func_0201f140(entry->obj);
                break;
            case 6:
                ScriptScreenFx_Run(entry->obj);
                break;
            }
            if (elem->requests & SCRIPT_REQUEST_RESTARTED) {
                break;
            }
        }
        if (elem->requests & SCRIPT_REQUEST_STOP) {
            Script_Stop(elem);
        } else if (elem->requests & SCRIPT_REQUEST_RESUME) {
            Script_Resume(elem);
        } else if (elem->requests & SCRIPT_REQUEST_PAUSE) {
            Script_Pause(elem);
        }
        elem->requests = 0;
    }
    ScriptState_AdvanceFrame();
    return TRUE;
}

BOOL Script_DrawContexts(ScriptSystem *work) {
    s32 i;

    G3X_Reset();
    ScriptObj3d_BeginDraw();
    for (work->current = 0; work->current < SCRIPT_MAX_CONTEXTS; work->current++) {
        ScriptContext *elem = &work->elems[work->current];

        if (elem->script == NULL || elem->paused) {
            continue;
        }
        for (i = 0; i < elem->entryCount; i++) {
            ScriptEntry *entry = &elem->entries[i];

            switch (entry->type) {
            case SCRIPT_OBJECT_CAMERA:
                ScriptCamera_Draw(entry->obj);
                break;
            case SCRIPT_OBJECT_LIGHTS:
                ScriptLights_Draw(entry->obj);
                break;
            case SCRIPT_OBJECT_OBJ3D:
                ScriptObj3d_Draw(entry->obj);
                break;
            case SCRIPT_OBJECT_TYPE4:
                func_0201e54c(entry->obj);
                break;
            case SCRIPT_OBJECT_TYPE5:
                func_0201f71c(entry->obj);
                break;
            case SCRIPT_OBJECT_SCREEN_FX:
                ScriptScreenFx_Draw(entry->obj);
                break;
            }
        }
    }
    func_0201f09c();
    func_02024ec0();
    return TRUE;
}

// Creates the objects listed after the SCRIPT_CMD_OBJECTS command; returns how many were created.
s32 Script_CreateObjects(ScriptContext *elem, u32 *script) {
    ScriptEntry *entry = elem->entries;
    s32 i;

    script++;
    for (i = 0; i < SCRIPT_MAX_OBJECTS; entry++, i++) {
        if (SCRIPT_OPCODE(*script) == SCRIPT_CMD_END) {
            break;
        }
        entry->arg = *script++;
        entry->type = *script++;
        switch (entry->type) {
        case SCRIPT_OBJECT_BASE:
            entry->obj = ScriptObject_Create((u32 *)entry->arg);
            break;
        case SCRIPT_OBJECT_CAMERA:
            entry->obj = ScriptCamera_Create(entry->arg);
            break;
        case SCRIPT_OBJECT_LIGHTS:
            entry->obj = ScriptLights_Create(entry->arg);
            break;
        case SCRIPT_OBJECT_OBJ3D:
            entry->obj = ScriptObj3d_Create(entry->arg);
            break;
        case SCRIPT_OBJECT_TYPE4:
            entry->obj = func_0201e11c(entry->arg);
            break;
        case SCRIPT_OBJECT_TYPE5:
            entry->obj = func_0201f0c4(entry->arg);
            break;
        case SCRIPT_OBJECT_SCREEN_FX:
            entry->obj = ScriptScreenFx_Create(entry->arg);
            break;
        default:
            i--;
            entry--;
            break;
        }
    }
    return i;
}
