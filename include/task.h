#ifndef TASK_H
#define TASK_H

#include "types.h"

#define TASK_GROUP_COUNT    12
#define TASK_GROUP_SHIFT    56
#define TASK_PRIORITY_SHIFT 24
#define TASK_LEVEL_SHIFT    20
#define TASK_LEVEL_MASK     3
#define TASK_EVENT_RETIRE   0xFFFF0000
#define TASK_EVENT_ANY      0xFFFFFFFF

#define TASK_HAS_CHILD    1
#define TASK_FIRST_CHILD  2
#define TASK_ATTACHED     4
#define TASK_SKIP_UPDATE  0x30
#define TASK_KEEP_STORAGE 0x4000
#define TASK_ALLOW_DEFER  0x8000
#define TASK_IMMEDIATE    (1ULL << 32)

#define TASK_STOP_HANDLERS 2
#define TASK_STOP_DEFAULT  4

typedef struct Task Task;
typedef struct TaskHandler TaskHandler;
typedef void (*TaskProc)(Task *);
typedef s32 (*TaskEnd)(Task *);
typedef void *(*TaskAlloc)(s32);
typedef void (*TaskFree)(void *);

struct TaskHandler {
    /* 0x00 */ u32 event;
    /* 0x04 */ u32 (*handle)(Task *task, u32 event, u32 first, u32 second, u32 parameter);
    /* 0x08 */ u32 parameter;
};

struct Task {
    /* 0x00 */ Task *prev;
    /* 0x04 */ Task *next;
    /* 0x08 */ union {
        TaskProc update;
        TaskFree release;
    };
    /* 0x0C */ TaskEnd end;
    /* 0x10 */ u64 id;
    /* 0x18 */ Task *child;
    /* 0x1C */ Task *parentOrPrev;
    /* 0x20 */ Task *sibling;
    /* 0x24 */ TaskHandler *handlers;
    /* 0x28 */ u32 unk_28;
    /* 0x2C */ u32 flags;
};

typedef struct TaskGroup {
    /* 0x00 */ Task active;
    /* 0x30 */ Task pending;
    /* 0x60 */ u32 mask;
} TaskGroup;

void Task_InitList(Task *head);
void Task_Init(void);
void Task_SetAlloc(TaskAlloc alloc);
void Task_SetFree(TaskFree release);
void Task_Send(Task *task, u32 event, u32 first, u32 second);
void Task_SendChildren(Task *parent, u32 event, u32 first, u32 second);
void Task_InsertSorted(Task *head, Task *task);
void Task_InsertBefore(Task *before, Task *task);
u64 Task_Register(Task *task, u64 options, TaskProc update, TaskEnd end);
void Task_Detach(Task *task);
void Task_Retire(Task *task);
void *Task_Alloc(s32 size, u64 options);
void Task_RunFrame(void);
void Task_Activate(TaskGroup *group, s32 count);
void Task_RetireThrough(u32 level);

#endif // TASK_H
