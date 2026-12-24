// Card panel resources. The delinked quad renderer between this file and
// card_info_animation.c uses these size tables. Rejoin the files when it matches.
#pragma thumb on

#include "card_info.h"
#include "file.h"

// Rows are square, horizontal and vertical OBJ shapes. Columns are the four sizes.
// The texture size fields encode powers of two starting at eight pixels.
const s32 sCardInfoTextureWidths[3][4] = {
    { 0, 1, 2, 3 },
    { 1, 2, 2, 3 },
    { 0, 0, 1, 2 },
};
const s32 sCardInfoTextureHeights[3][4] = {
    { 0, 1, 2, 3 },
    { 0, 0, 1, 2 },
    { 1, 2, 2, 3 },
};
s32 sCardInfoTextureSizes[8] = { 8, 16, 32, 64, 128, 256, 512, 1024 };

// Completion callback stored in the panel's queued graphics requests.
void CardInfo_FreeQueuedFile(void *data)
{
    File_Free(data);
}
