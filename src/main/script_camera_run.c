// Script cameras, part 2 of 3: deleting a camera and running its commands. See
// script_camera_pool.c for the pool and why the original file is split; ScriptCamera_Draw (load the
// camera's matrices) does not match yet and sits between this file and script_camera_state.c.
#pragma thumb on

#include "functions.h"
#include "gx.h"
#include "script.h"

void func_01fff418(u16 arg0);
void func_01fff43c(u16 arg0, u16 color);
void func_01fff474(u16 arg0, u16 color);
void func_01fff4ac(u16 arg0, u16 color);
void func_01fff4e4(u16 arg0, u16 color);

BOOL ScriptCamera_Delete(ScriptCamera *cam) {
    if (cam->base.pc == NULL) {
        return FALSE;
    }
    ScriptCamera_Stop(cam);
    cam->base.pc = NULL;
    return TRUE;
}

// The value of a command operand: kind in bits 16-23 of the command word (see ScriptObject_GetOperand).
#define ARG(cam, value) ScriptObject_GetOperand(&(cam)->base, ((cam)->base.pc[0] >> 16) & 0xFF, (value))

// Runs the camera's commands for this frame: the common ones (ScriptObject_Run) and
// SCRIPT_CAMERA_CMD_* (0x2B and 0x2C call functions in ITCM whose effect is not known yet).
BOOL ScriptCamera_Run(ScriptCamera *cam) {
    BOOL yield = FALSE;
    u32 *start = cam->base.pc;
    VecFx32 *vec;

    while (!yield && !ScriptObject_Run(&cam->base)) {
        switch (SCRIPT_OPCODE(cam->base.pc[0])) {
        case SCRIPT_CAMERA_CMD_RESET:
            ScriptCamera_Reset(cam);
            cam->base.pc++;
            break;
        case SCRIPT_CAMERA_CMD_STOP:
            ScriptCamera_Stop(cam);
            cam->base.pc++;
            break;
        case SCRIPT_CAMERA_CMD_DEFAULT_VIEW:
            cam->pos.x = 0;
            cam->pos.y = 0x1000;
            cam->pos.z = 0x1000;
            cam->target.x = 0;
            cam->target.y = 0;
            cam->target.z = 0;
            cam->up.x = 0;
            cam->up.y = 0x1000;
            cam->up.z = 0;
            cam->base.pc++;
            break;
        case SCRIPT_CAMERA_CMD_SET_POS:
            vec = &cam->pos;
            vec->x = (s16)ARG(cam, cam->base.pc[1] & 0xFFFF) << 4;
            vec->y = (s16)ARG(cam, (cam->base.pc[1] >> 16) & 0xFFFF) << 4;
            vec->z = (s16)ARG(cam, cam->base.pc[2] & 0xFFFF) << 4;
            cam->tracks[0].value = *vec;
            cam->base.pc += 3;
            break;
        case SCRIPT_CAMERA_CMD_MOVE_POS:
            if (ScriptTrack_RunCommand(&cam->base, &cam->tracks[0], &cam->pos)) {
                yield = TRUE;
            }
            break;
        case SCRIPT_CAMERA_CMD_SET_TARGET:
            vec = &cam->target;
            vec->x = (s16)ARG(cam, cam->base.pc[1] & 0xFFFF) << 4;
            vec->y = (s16)ARG(cam, (cam->base.pc[1] >> 16) & 0xFFFF) << 4;
            vec->z = (s16)ARG(cam, cam->base.pc[2] & 0xFFFF) << 4;
            cam->tracks[1].value = *vec;
            cam->base.pc += 3;
            break;
        case SCRIPT_CAMERA_CMD_MOVE_TARGET:
            if (ScriptTrack_RunCommand(&cam->base, &cam->tracks[1], &cam->target)) {
                yield = TRUE;
            }
            break;
        case SCRIPT_CAMERA_CMD_SHAKE:
            cam->tracks[2].interp = 1;
            if (ScriptTrack_RunCommand(&cam->base, &cam->tracks[2], &cam->offset)) {
                yield = TRUE;
            }
            break;
        case SCRIPT_CAMERA_CMD_SET_BG0_VISIBLE:
            cam->bg0Visible = ARG(cam, cam->base.pc[0] & 0xFFFF);
            ScriptCamera_UpdateBg0Visibility(cam);
            cam->base.pc++;
            break;
        case SCRIPT_CAMERA_CMD_SET_BG0_PRIORITY:
            cam->bg0Priority = ARG(cam, cam->base.pc[0] & 0xFFFF);
            ScriptCamera_UpdateBg0Priority(cam);
            cam->base.pc++;
            break;
        case SCRIPT_CAMERA_CMD_SET_CLEAR_COLOR: {
            s32 alpha = ARG(cam, cam->base.pc[1] & 0xFFFF);
            s32 r = ARG(cam, (cam->base.pc[1] >> 16) & 0xFFFF);
            s32 g = ARG(cam, cam->base.pc[2] & 0xFFFF);
            s32 b = ARG(cam, (cam->base.pc[2] >> 16) & 0xFFFF);

            cam->clearAlpha = alpha;
            cam->clearColor = r | (g << 5) | (b << 10);
            G3X_SetClearColor(cam->clearColor, cam->clearAlpha, 0x7FFF, 0x3F, FALSE);
            cam->base.pc += 3;
            break;
        }
        case 0x2B:
            func_01fff418(cam->base.pc[0] & 0xFFFF);
            cam->base.pc++;
            break;
        case 0x2C: {
            u16 id = cam->base.pc[0] & 0xFFFF;
            u32 arg = cam->base.pc[1];
            s32 r = ARG(cam, (arg >> 16) & 0xFFFF);
            s32 g = ARG(cam, cam->base.pc[2] & 0xFFFF);
            s32 b = ARG(cam, (cam->base.pc[2] >> 16) & 0xFFFF);

            switch (arg & 0xFFFF) {
            case 0:
                func_01fff43c(id, r | (g << 5) | (b << 10));
                break;
            case 1:
                func_01fff474(id, r | (g << 5) | (b << 10));
                break;
            case 2:
                func_01fff4ac(id, r | (g << 5) | (b << 10));
                break;
            case 3:
                func_01fff4e4(id, r | (g << 5) | (b << 10));
                break;
            }
            cam->base.pc += 3;
            break;
        }
        }
        if (cam->base.pc != start) {
            cam->base.idleFrames = 0;
        }
    }
    if (cam->active) {
        if (cam->tracks[0].active) {
            ScriptTrack_Update(&cam->base, &cam->tracks[0], &cam->pos);
        }
        if (cam->tracks[1].active) {
            ScriptTrack_Update(&cam->base, &cam->tracks[1], &cam->target);
        }
        if (cam->tracks[2].active) {
            ScriptTrack_Update(&cam->base, &cam->tracks[2], &cam->offset);
        }
    }
    cam->base.idleFrames++;
    return TRUE;
}
