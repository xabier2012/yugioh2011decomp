// Card panel resources. The delinked quad renderer between this file and
// card_info_animation.c uses these size tables. Rejoin the files when it matches.
#pragma thumb on

#include "card_info.h"
#include "file.h"

CardInfoSuffixes sCardInfoSuffixes = {
    "god", "dino", "bird", "wind", "aqua", "fish",
    "rock", "dark", "fire", "trap", "equip", "quick",
    "beast", "light", "frame", "water", "plant", "earth",
    "angel", "magic", "devil", "field", "ritual", "dragon",
    "undead", "kairyu", "insect", "beastw", "wizard", "machine",
    "warrior", "thunder", "reptile", "psychic", "counter", "permanent",
};

const char *const sCardInfoIconNames[CARD_INFO_SPELL_TRAP_COUNT] = {
    sCardInfoSuffixes.counter, sCardInfoSuffixes.field, sCardInfoSuffixes.equip, sCardInfoSuffixes.permanent,
    sCardInfoSuffixes.quick, sCardInfoSuffixes.ritual,
};
const char *const sCardInfoAttributeNames[CARD_INFO_ATTRIBUTE_COUNT] = {
    sCardInfoSuffixes.light, sCardInfoSuffixes.dark, sCardInfoSuffixes.water, sCardInfoSuffixes.fire,
    sCardInfoSuffixes.earth, sCardInfoSuffixes.wind, sCardInfoSuffixes.god, sCardInfoSuffixes.magic,
    sCardInfoSuffixes.trap,
};

// Rows are square, horizontal and vertical OBJ shapes. Columns are the four sizes.
// The texture size fields encode powers of two starting at eight pixels.
// The compiler emits the two equal-sized tables in reverse order here.
const s32 sCardInfoTextureHeights[3][4] = {
    { 0, 1, 2, 3 },
    { 0, 0, 1, 2 },
    { 1, 2, 2, 3 },
};
const s32 sCardInfoTextureWidths[3][4] = {
    { 0, 1, 2, 3 },
    { 1, 2, 2, 3 },
    { 0, 0, 1, 2 },
};

// Completion callback stored in the panel's queued graphics requests.
void CardInfo_FreeQueuedFile(void *data)
{
    File_Free(data);
}
