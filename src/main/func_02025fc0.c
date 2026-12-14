// Script cameras, part 2 of 3: deleting a camera and running its commands. See
// func_02025dd4.c for the pool and why the original file is split; func_020263c8 (load the
// camera's matrices) does not match yet and sits between this file and func_020265a0.c.
#pragma thumb on

#include "functions.h"
#include "script.h"

void func_01fff418(u16 arg0);
void func_01fff43c(u16 arg0, u16 color);
void func_01fff474(u16 arg0, u16 color);
void func_01fff4ac(u16 arg0, u16 color);
void func_01fff4e4(u16 arg0, u16 color);

BOOL func_02025fc0(UnkStruct_02025f78 *cam) {
    if (cam->base.pc == NULL) {
        return FALSE;
    }
    func_02026670(cam);
    cam->base.pc = NULL;
    return TRUE;
}

// The value of a command operand: kind in bits 16-23 of the command word (see func_020253c4).
#define ARG(cam, value) func_020253c4(&(cam)->base, ((cam)->base.pc[0] >> 16) & 0xFF, (value))

// Runs the camera's commands for this frame: the common ones (func_02024f30) and 0x20-0x2C.
BOOL func_02025fdc(UnkStruct_02025f78 *cam) {
    BOOL yield = FALSE;
    u32 *start = cam->base.pc;
    Vec32 *vec;

    while (!yield && !func_02024f30(&cam->base)) {
        switch (cam->base.pc[0] >> 24) {
        case 0x20:
            func_020265d8(cam);
            cam->base.pc++;
            break;
        case 0x21:
            func_02026670(cam);
            cam->base.pc++;
            break;
        case 0x22:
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
        case 0x23:
            vec = &cam->pos;
            vec->x = (s16)ARG(cam, cam->base.pc[1] & 0xFFFF) << 4;
            vec->y = (s16)ARG(cam, (cam->base.pc[1] >> 16) & 0xFFFF) << 4;
            vec->z = (s16)ARG(cam, cam->base.pc[2] & 0xFFFF) << 4;
            cam->tracks[0].value = *vec;
            cam->base.pc += 3;
            break;
        case 0x24:
            if (func_020254d0(&cam->base, &cam->tracks[0], &cam->pos)) {
                yield = TRUE;
            }
            break;
        case 0x25:
            vec = &cam->target;
            vec->x = (s16)ARG(cam, cam->base.pc[1] & 0xFFFF) << 4;
            vec->y = (s16)ARG(cam, (cam->base.pc[1] >> 16) & 0xFFFF) << 4;
            vec->z = (s16)ARG(cam, cam->base.pc[2] & 0xFFFF) << 4;
            cam->tracks[1].value = *vec;
            cam->base.pc += 3;
            break;
        case 0x26:
            if (func_020254d0(&cam->base, &cam->tracks[1], &cam->target)) {
                yield = TRUE;
            }
            break;
        case 0x27:
            cam->tracks[2].interp = 1;
            if (func_020254d0(&cam->base, &cam->tracks[2], &cam->offset)) {
                yield = TRUE;
            }
            break;
        case 0x28:
            cam->bg0Visible = ARG(cam, cam->base.pc[0] & 0xFFFF);
            func_020266b8(cam);
            cam->base.pc++;
            break;
        case 0x29:
            cam->bg0Priority = ARG(cam, cam->base.pc[0] & 0xFFFF);
            func_02026708(cam);
            cam->base.pc++;
            break;
        case 0x2A: {
            s32 alpha = ARG(cam, cam->base.pc[1] & 0xFFFF);
            s32 r = ARG(cam, (cam->base.pc[1] >> 16) & 0xFFFF);
            s32 g = ARG(cam, cam->base.pc[2] & 0xFFFF);
            s32 b = ARG(cam, (cam->base.pc[2] >> 16) & 0xFFFF);

            cam->clearAlpha = alpha;
            cam->clearColor = r | (g << 5) | (b << 10);
            func_02082cf8(cam->clearColor, cam->clearAlpha, 0x7FFF, 0x3F, FALSE);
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
            func_02025688(&cam->base, &cam->tracks[0], &cam->pos);
        }
        if (cam->tracks[1].active) {
            func_02025688(&cam->base, &cam->tracks[1], &cam->target);
        }
        if (cam->tracks[2].active) {
            func_02025688(&cam->base, &cam->tracks[2], &cam->offset);
        }
    }
    cam->base.idleFrames++;
    return TRUE;
}
