#pragma thumb on

#include "display_sprites.h"
#include "functions.h"
#include "gx.h"
#include "mi.h"
#include "os.h"

enum {
    SPRITE_COUNT = 128,
    SPRITE_BUCKETS = 32,
    SPRITE_END = -1,
    SPRITE_HIDDEN_Y = 192
};

typedef struct {
    union {
        DisplayOamEntry entries[SPRITE_COUNT];
        DisplayAffineSlot slots[SPRITE_COUNT / 4];
    } oam;
    DisplaySprite sprites[SPRITE_COUNT];
    u16 count;
    s16 heads[SPRITE_BUCKETS];
    s32 display;
    void (*loadOam)(const void *src, u32 offset, u32 size);
} DisplayBuffer;

static DisplayBuffer *sDisplayBuffers[2];

DisplayBuffer *Display_GetBuffer(s32 display);

DisplayAffineSlot *Display_GetAffineSlot(s32 display, s32 index) {
    return &Display_GetBuffer(display)->oam.slots[index];
}

DisplayBuffer *Display_GetBuffer(s32 display) {
    switch (display) {
    case DISPLAY_MAIN:
        return sDisplayBuffers[0];
    case DISPLAY_SUB:
        return sDisplayBuffers[1];
    default:
        return NULL;
    }
}

void Display_InitBuffer(s32 display) {
    DisplayBuffer *buffer = Display_GetBuffer(display);
    MIi_CpuClear16(0, buffer, sizeof(*buffer));
    Display_ClearSprites(display);
    buffer->display = display;
    switch (display) {
    case DISPLAY_MAIN:
        buffer->loadOam = GX_LoadOAM;
        break;
    case DISPLAY_SUB:
        buffer->loadOam = GXS_LoadOAM;
        break;
    }
}

void Display_AllocBuffers(s32 displays) {
    if (displays & DISPLAY_MAIN) {
        sDisplayBuffers[0] = Heap_Alloc(sizeof(DisplayBuffer), 4, 1);
        Display_InitBuffer(DISPLAY_MAIN);
    }
    if (displays & DISPLAY_SUB) {
        sDisplayBuffers[1] = Heap_Alloc(sizeof(DisplayBuffer), 4, 1);
        Display_InitBuffer(DISPLAY_SUB);
    }
}

void Display_FreeBuffer(s32 display) {
    Heap_Free(Display_GetBuffer(display));
}

void Display_ClearSprites(s32 display) {
    DisplayBuffer *buffer = Display_GetBuffer(display);
    s32 i;

    for (i = 0; i < SPRITE_BUCKETS; i++) {
        buffer->heads[i] = SPRITE_END;
    }
    buffer->count = 0;
    MIi_CpuClearFast(SPRITE_HIDDEN_Y, &Display_GetBuffer(display)->oam, sizeof(buffer->oam));
}

void Display_LinkSprite(s32 index, s32 bucket, s32 display) {
    DisplayBuffer *buffer = Display_GetBuffer(display);
    buffer->sprites[index].next = buffer->heads[bucket];
    buffer->heads[bucket] = index;
}

DisplaySprite *Display_AllocSprite(s32 display, s32 bucket) {
    DisplayBuffer *buffer = Display_GetBuffer(display);
    if (buffer->count < SPRITE_COUNT) {
        Display_LinkSprite(buffer->count, bucket, display);
        return &buffer->sprites[buffer->count++];
    }
    return NULL;
}

void Display_FlushSprites(s32 display) {
    DisplayBuffer *buffer = Display_GetBuffer(display);
    s32 out = 0;
    s32 bucket;
    s32 index;

    // Leave the fourth halfword of each entry for the affine coefficients.
    for (bucket = 0; bucket < SPRITE_BUCKETS; bucket++) {
        for (index = buffer->heads[bucket]; index != SPRITE_END; index = buffer->sprites[index].next) {
            MIi_CpuCopy16(&buffer->sprites[index], &buffer->oam.entries[out++],
                          sizeof(buffer->oam.entries[0].attributes));
        }
    }
    DC_FlushRange(&buffer->oam, sizeof(buffer->oam));
    buffer->loadOam(&buffer->oam, 0, sizeof(buffer->oam));
}
