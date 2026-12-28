// Memory board tile movement, animation and drawing.
#pragma optimize_for_size off

#include "ov042/memory_game.h"
#include "display_sprites.h"
#include "sound.h"

#define MEMORY_MOVE_CUE 98
#define MEMORY_BACK 0
#define MEMORY_PRIZE_ART 2
#define MEMORY_KEEP_FRAME (-1)
#define MEMORY_HINT_BLINK 1

s32 MemoryTile_GetTileBase(s32 kind);
s32 MemoryTile_GetPalette(s32 kind);
void MemoryGame_DrawCell(MemoryGame *game, s32 display, NNSG2dCellAnimation *animation, s32 frame,
                         s32 x, s32 y, s32 bucket, s32 priority, s32 tileOffset, s32 paletteOffset,
                         s32 affineIndex);
void func_0203ed70(NNSG2dCellAnimation *animation);

void MemoryTile_SetOwner(MemoryTile *tile, MemoryGame *game, s32 index)
{
    tile->game = game;
    tile->affineIndex = index;
}

void MemoryTile_Move(MemoryTile *tile, s32 x, s32 y, s32 toX, s32 toY, s32 ticks, s32 delay)
{
    if (x == MEMORY_CURRENT_POSITION) {
        tile->startX = tile->x;
        tile->startY = tile->y;
    } else {
        tile->startX = x;
        tile->startY = y;
    }
    tile->targetX = toX;
    tile->targetY = toY;
    tile->moveDuration = ticks;
    tile->moveTick = 0;
    tile->moveDelay = delay;
    tile->moving = TRUE;
    tile->moveCuePlayed = FALSE;
}

__declspec(noinline) void MemoryTile_InitAnimation(MemoryTile *tile, s32 sequence)
{
    const NNSG2dCellDataBank *cells = tile->game->graphics[tile->kind].cellBank;
    const NNSG2dAnimSequenceData *seq =
        NNS_G2dGetAnimSequenceByIdx(tile->game->graphics[tile->kind].animBank, sequence);

    NNS_G2dInitCellAnimation(&tile->animation, seq, cells);
}

void MemoryTile_LoadFace(MemoryTile *tile)
{
    const NNSG2dCellAnimation *face = tile->game->graphics[tile->kind].animation;

    tile->animation.controller = face->controller;
    tile->animation.cell = face->cell;
    tile->animation.bank = face->bank;
    tile->animation.unk_38 = face->unk_38;
    tile->animation.transform = face->transform;
    MemoryTile_InitAnimation(tile, 0);
}

void MemoryTile_Update(MemoryTile *tile)
{
    MemoryTile_UpdateMovement(tile);
}

__declspec(noinline) void MemoryTile_UpdateMovement(MemoryTile *tile)
{
    s32 dx;
    s32 dy;

    if (tile->moving != TRUE) {
        return;
    }
    if (tile->moveDelay != 0) {
        tile->moveDelay--;
        return;
    }
    if (!tile->moveCuePlayed) {
        func_02034b80(MEMORY_MOVE_CUE, -1, 0, 1);
        tile->moveCuePlayed = TRUE;
    }
    dx = tile->targetX - tile->startX;
    dy = tile->targetY - tile->startY;
    // The target is drawn for one tick before the move finishes.
    if (++tile->moveTick > tile->moveDuration) {
        tile->moveTick = tile->moveDuration;
        tile->moving = FALSE;
    }

    tile->x = dx * tile->moveTick / tile->moveDuration + tile->startX;
    tile->y = dy * tile->moveTick / tile->moveDuration + tile->startY;
}

void MemoryTile_Draw(MemoryTile *tile)
{
    if (tile->state == 0) {
        return;
    }
    switch (tile->state) {
    case MEMORY_TILE_HIDDEN:
        MemoryTile_DrawHidden(tile);
        break;
    case 2:
        MemoryTile_DrawFlip(tile);
        break;
    case 3:
        MemoryTile_DrawFlip(tile);
        break;
    case MEMORY_TILE_REVEALED:
        MemoryTile_DrawFace(tile);
        break;
    default:
        MemoryTile_DrawHidden(tile);
        break;
    }
}

void MemoryTile_DrawFace(MemoryTile *tile)
{
    MemoryGame *game;
    s32 palette;
    s32 base;

    // Prize tiles draw the card artwork under the regular face.
    if (tile->kind >= MEMORY_FIRST_PRIZE && tile->kind <= MEMORY_LAST_PRIZE) {
        switch (tile->kind) {
        case MEMORY_FIRST_PRIZE:
            palette = 3;
            base = 0x20;
            break;
        case MEMORY_FIRST_PRIZE + 1:
            palette = 4;
            base = 0x120;
            break;
        case MEMORY_LAST_PRIZE:
            palette = 5;
            base = 0x140;
            break;
        }
        MemoryGame_DrawCell(tile->game, DISPLAY_SUB, tile->game->graphics[MEMORY_PRIZE_ART].animation,
                            MEMORY_KEEP_FRAME, tile->x, tile->y, 1, 1, base << 7, palette << 9,
                            tile->kind - 5);
    }
    game = tile->game;
    base = MemoryTile_GetTileBase(tile->kind);
    palette = MemoryTile_GetPalette(tile->kind);
    MemoryGame_DrawCell(game, DISPLAY_SUB, game->graphics[tile->kind].animation, MEMORY_KEEP_FRAME,
                        tile->x, tile->y, 1, 1, base << 7, palette << 9, tile->affineIndex);
}

void MemoryTile_DrawHidden(MemoryTile *tile)
{
    MemoryGame *game;
    s32 base;
    s32 palette;

    if (tile->revealTicks != 0) {
        if (!MEMORY_HINT_BLINK || (tile->revealTicks & 1)) {
            MemoryTile_DrawFace(tile);
        }
        tile->revealTicks--;
        return;
    }
    game = tile->game;
    base = MemoryTile_GetTileBase(MEMORY_BACK);
    palette = MemoryTile_GetPalette(MEMORY_BACK);
    MemoryGame_DrawCell(game, DISPLAY_SUB, game->graphics[MEMORY_BACK].animation, 0,
                        tile->x, tile->y, 1, 1, base << 7, palette << 9, tile->affineIndex);
}

void MemoryTile_DrawFlip(MemoryTile *tile)
{
    s32 base = MemoryTile_GetTileBase(MEMORY_BACK);
    s32 palette = MemoryTile_GetPalette(MEMORY_BACK);

    MemoryGame_DrawCell(tile->game, DISPLAY_SUB, &tile->animation, MEMORY_KEEP_FRAME,
                        tile->x, tile->y, 1, 1, base << 7, palette << 9, tile->affineIndex);
    func_0203ed70(&tile->animation);
    tile->state = MEMORY_TILE_REVEALED;
}
