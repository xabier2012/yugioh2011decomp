// Memory board tile rendering and the timed hint on a hidden tile.
#pragma optimize_for_size off

#include "ov042/memory_game.h"
#include "display_sprites.h"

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
