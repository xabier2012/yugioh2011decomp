// Horizontal orientation of the 64 by 64 duel portraits in overlay 21.
#pragma thumb on

#include "portrait.h"

#define PORTRAIT_NPC_FLAG 0x80000000
#define PORTRAIT_FACE_MASK 0x1F
#define PORTRAIT_STYLE_MASK 0x3E0
#define PORTRAIT_FEMALE_FLAG 0x100000

// Edited faces use the same style and face numbers as the face_%s%02d%02d paths.
// Each style has two exceptions. Face 7 is shared by both sets.
#define MIRRORED_FACES(style, other) case (style) * 100 + 7: case (style) * 100 + (other)

// A false result makes the caller reverse every row of the portrait.
BOOL Portrait_KeepOrientation(u32 appearance) {
    s32 pair;

    if ((appearance & PORTRAIT_NPC_FLAG) >> 31) {
        // NPC variants with the same last three digits share this decision.
        switch ((s32)(appearance & ~PORTRAIT_NPC_FLAG) % 1000) {
        case 1:
        case 2:
        case 30:
        case 54:
        case 55:
        case 56:
        case 58:
        case 59:
        case 68:
        case 106:
        case 123:
        case 124:
        case 125:
        case 300:
        case 407:
        case 416:
        case 423:
            return FALSE;
        }
    } else {
        pair = (appearance & PORTRAIT_FACE_MASK) + ((appearance & PORTRAIT_STYLE_MASK) >> 5) * 100;
        if ((appearance & PORTRAIT_FEMALE_FLAG) >> 20) {
            switch (pair) {
            MIRRORED_FACES(1, 10):
            MIRRORED_FACES(2, 10):
            MIRRORED_FACES(3, 10):
            MIRRORED_FACES(4, 10):
            MIRRORED_FACES(5, 10):
            MIRRORED_FACES(6, 10):
            MIRRORED_FACES(7, 10):
            MIRRORED_FACES(8, 10):
            MIRRORED_FACES(9, 10):
            MIRRORED_FACES(10, 10):
            MIRRORED_FACES(11, 10):
            MIRRORED_FACES(12, 10):
            MIRRORED_FACES(13, 10):
            MIRRORED_FACES(14, 10):
            MIRRORED_FACES(15, 10):
                return FALSE;
            }
        } else {
            switch (pair) {
            MIRRORED_FACES(1, 11):
            MIRRORED_FACES(2, 11):
            MIRRORED_FACES(3, 11):
            MIRRORED_FACES(4, 11):
            MIRRORED_FACES(5, 11):
            MIRRORED_FACES(6, 11):
            MIRRORED_FACES(7, 11):
            MIRRORED_FACES(8, 11):
            MIRRORED_FACES(9, 11):
            MIRRORED_FACES(10, 11):
            MIRRORED_FACES(11, 11):
            MIRRORED_FACES(12, 11):
            MIRRORED_FACES(13, 11):
            MIRRORED_FACES(14, 11):
            MIRRORED_FACES(15, 11):
                return FALSE;
            }
        }
    }
    return TRUE;
}
