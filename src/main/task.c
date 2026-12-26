// Frame tasks, message propagation and deferred release.
#pragma thumb on

#include "task.h"

#include "os.h"

#define TASK_DEFAULT_GROUP 6
#define TASK_HEAD_PRIORITY 0xFF000000

typedef struct TaskManager {
    /* 0x000 */ Task *next;
    /* 0x004 */ u32 serial;
    /* 0x008 */ u32 paused;
    /* 0x00C */ TaskAlloc alloc;
    /* 0x010 */ TaskFree release;
    /* 0x014 */ TaskGroup groups[TASK_GROUP_COUNT];
    /* 0x4C4 */ Task retired;
} TaskManager;

static TaskManager sTasks;
static u8 sTaskMasks[] = { 0, 0, 1, 1, 7, 7, 7, 1, 7, 7, 1, 0 };

void Memory_ClearWithIrqDisabled(void *dest, u32 size);

void Task_InitList(Task *head)
{
    head->prev = head;
    head->next = head;
    head->flags = TASK_HEAD_PRIORITY;
}

void Task_Init(void)
{
    s32 i;
    TaskGroup *group = sTasks.groups;

    Memory_ClearWithIrqDisabled(&sTasks, sizeof(sTasks));
    for (i = 0; i < TASK_GROUP_COUNT; i++, group++) {
        Task_InitList(&group->active);
        Task_InitList(&group->pending);
        group->mask = sTaskMasks[i];
    }
    Task_InitList(&sTasks.retired);
    sTasks.serial = 1;
}

void Task_SetAlloc(TaskAlloc alloc)
{
    sTasks.alloc = alloc;
}

void Task_SetFree(TaskFree release)
{
    sTasks.release = release;
}

// A wildcard handler receives ordinary messages only. The default action
// propagates the message to children or retires the task itself.
void Task_Send(Task *task, u32 event, u32 first, u32 second)
{
    TaskHandler *handler = task->handlers;
    u32 flags = 0;

    if (handler != NULL) {
        for (; handler->handle != NULL; handler++) {
            if ((event != TASK_EVENT_RETIRE && handler->event == TASK_EVENT_ANY) || handler->event == event) {
                flags |= handler->handle(task, event, first, second, handler->parameter);
                if (flags & TASK_STOP_HANDLERS) {
                    break;
                }
            }
        }
    }
    if (!(flags & TASK_STOP_DEFAULT)) {
        if (event == TASK_EVENT_RETIRE) {
            Task_Retire(task);
        } else {
            Task_SendChildren(task, event, first, second);
        }
    }
}

void Task_SendChildren(Task *parent, u32 event, u32 first, u32 second)
{
    Task *child;
    for (child = parent->child; child; child = child->sibling) {
        Task_Send(child, event, first, second);
    }
}

// The sentinel has maximum priority. A new task precedes older ties.
void Task_InsertSorted(Task *head, Task *task)
{
    Task *before = head;
    u32 priority = task->flags >> TASK_PRIORITY_SHIFT;
    do {
        before = before->next;
        if ((before->flags >> TASK_PRIORITY_SHIFT) >= priority) {
            Task_InsertBefore(before, task);
            return;
        }
    } while (before != head);
    OS_Terminate();
}

void Task_InsertBefore(Task *before, Task *task)
{
    before->prev->next = task;
    task->next = before;
    task->prev = before->prev;
    before->prev = task;
}

u64 Task_Register(Task *task, u64 options, TaskProc update, TaskEnd end)
{
    s32 group = options >> TASK_GROUP_SHIFT;
    if (group == 0) {
        group = TASK_DEFAULT_GROUP;
    } else {
        group--;
    }
    task->update = update;
    task->end = end;
    task->flags = (u32)options;
    if (options & TASK_IMMEDIATE) {
        Task_InsertSorted(&sTasks.groups[group].active, task);
    } else {
        // The original checks the upper word even on the 32-bit ARM9.
        u64 address = (u32)task;
        if (address & 0xFFFFFFFF00000000ULL) {
            OS_Terminate();
        }
        // Store the serial above the high 28 bits of the task address.
        u64 id = ((u64)sTasks.serial << 28) | ((u32)task >> 4);
        sTasks.serial++;
        task->id = id;
        TaskGroup *bucket = &sTasks.groups[group];
        Task_InsertBefore(&bucket->pending, task);
    }
    return task->id;
}

void Task_Detach(Task *task)
{
    if (task->flags & TASK_ATTACHED) {
        task->flags &= ~TASK_ATTACHED;
        if (task->flags & TASK_FIRST_CHILD) {
            Task *parent = task->parentOrPrev;
            if ((parent->child = task->sibling) != NULL) {
                task->sibling->parentOrPrev = parent;
                task->sibling->flags |= TASK_FIRST_CHILD;
            } else {
                parent->flags &= ~TASK_HAS_CHILD;
            }
        } else {
            task->parentOrPrev->sibling = task->sibling;
            if (task->parentOrPrev->sibling) {
                task->sibling->parentOrPrev = task->parentOrPrev;
            }
        }
    }
}

// Retry on the next frame if a child declined the retirement message.
void Task_Retire(Task *task)
{
    if (task->flags & TASK_HAS_CHILD) {
        Task_SendChildren(task, TASK_EVENT_RETIRE, 0, 0);
    }
    if (task->flags & TASK_ATTACHED) {
        Task_Detach(task);
    }
    if (task->child == NULL) {
        if (sTasks.next == task) {
            sTasks.next = task->next;
        }
        task->prev->next = task->next;
        task->next->prev = task->prev;
        task->prev = task->next = NULL;
        Task_InsertBefore(&sTasks.retired, task);
        task->id = 0;
    } else {
        task->update = Task_Retire;
    }
}

// All four callers pass the same options to allocation and registration.
// Only the byte count reaches the allocator installed at startup.
void *Task_Alloc(s32 size, u64 options)
{
    (void)options;
    return sTasks.alloc(size);
}

void Task_RunFrame(void)
{
    TaskGroup *group = sTasks.groups;
    Task *task;
    Task *next;
    s32 i;

    Task_Activate(group, TASK_GROUP_COUNT);
    for (i = 0; i < TASK_GROUP_COUNT; i++, group++) {
        if (group->mask & sTasks.paused) {
            continue;
        }
        task = group->active.next;
        while (task != &group->active) {
            if (task->flags & TASK_SKIP_UPDATE) {
                task = task->next;
            } else {
                // A callback can retire the next task and advance this cursor.
                sTasks.next = task->next;
                if (task->update) {
                    task->update(task);
                }
                task = sTasks.next;
            }
        }
    }
    for (task = sTasks.retired.next; task != &sTasks.retired; task = next) {
        Task *prev;
        u32 flags;
        s32 result = 0;
        // The end callback can replace the default release operation.
        task->release = sTasks.release;
        next = task->next;
        prev = task->prev;
        flags = task->flags;
        if (task->end) {
            result = task->end(task);
        }
        if ((flags & TASK_ALLOW_DEFER) && result == 1) {
            continue;
        }
        prev->next = next;
        next->prev = prev;
        if (!(flags & TASK_KEEP_STORAGE) && task->release) {
            task->release(task);
        }
    }
}

// Move each pending list into priority order before dispatching any group.
void Task_Activate(TaskGroup *group, s32 count)
{
    s32 i;
    for (i = 0; i < count; i++, group++) {
        Task *task;
        Task *next;
        for (task = group->pending.next; task != &group->pending; task = next) {
            next = task->next;
            Task_InsertSorted(&group->active, task);
        }
        Task_InitList(&group->pending);
    }
}

void Task_RetireThrough(u32 level)
{
    s32 i;
    TaskGroup *group = sTasks.groups;
    Task *saved;
    Task_Activate(group, TASK_GROUP_COUNT);
    saved = sTasks.next;
    for (i = 0; i < TASK_GROUP_COUNT; i++, group++) {
        Task *task;
        for (task = group->active.next; task != &group->active; task = sTasks.next) {
            sTasks.next = task->next;
            if (((task->flags >> TASK_LEVEL_SHIFT) & TASK_LEVEL_MASK) <= level) {
                Task_Retire(task);
            }
        }
    }
    sTasks.next = saved;
}
