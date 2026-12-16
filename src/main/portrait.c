// Duel portrait orientation, face and hair tiles, and NPC numbers for portrait paths.
#pragma thumb on

#include "portrait.h"

#include "file.h"
#include "heap.h"
#include "mi.h"
#include "os.h"

#define PORTRAIT_NPC_PERIOD 1000
#define PORTRAIT_NPC_FLAG 0x80000000
#define PORTRAIT_FACE_MASK 0x1F
#define PORTRAIT_STYLE_MASK 0x3E0
#define PORTRAIT_FEMALE_FLAG 0x100000
#define PORTRAIT_MARK_FLAG 0x08000000
#define PORTRAIT_RIGHT_FLAG 0x10000
#define PORTRAIT_MARK_STYLE_OFFSET 16
#define PORTRAIT_FACE_BYTES 0xA00
#define PORTRAIT_TAG_FACE_BYTES 0x500
#define PORTRAIT_HAIR_BYTES 0x500
#define PORTRAIT_TAG_HAIR_BYTES 0x280
#define PORTRAIT_PATH_SIZE 52

extern void *Ntbg_GetObjectTiles(void *file);

extern const char sPortraitExpressionS[]; // "s"
extern const char sPortraitExpressionA[]; // "a"
extern const char sPortraitExpressionN[]; // "n"
extern const char sPortraitLeft[]; // "_l"
extern const char sPortraitRight[]; // "_r"
extern const char sPortraitTagHairDir[]; // "editHair_tag/"
extern const char sPortraitHairDir[]; // "editHair/"
extern const char sPortraitFemale[]; // "F"
extern const char sPortraitMale[]; // "M"
extern const char sPortraitFemaleDir[]; // "/Duel2D/F/"
extern const char sPortraitMaleDir[]; // "/Duel2D/M/"
extern const char sPortraitHairSideFormat[]; // "%s%shair_%s%02d%02d%s%s.LZ5bg"
extern const char sPortraitHairFormat[]; // "%s%shair_%s%02d%02d%s.LZ5bg"
extern const char sPortraitTagNpcDir[]; // "/Duel2D/chr_tag/"
extern const char sPortraitNpcDir[]; // "/Duel2D/chr/"
extern const char sPortraitNpcSideFormat[]; // "%snpc_%03d%s%s.LZ5bg"
extern const char sPortraitNpcFormat[]; // "%snpc_%03d%s.LZ5bg"
extern const char sPortraitTagMarkDir[]; // "/Duel2D/mark_editface_tag/"
extern const char sPortraitMarkDir[]; // "/Duel2D/mark_editface/"
extern const char sPortraitTagFaceDir[]; // "editface_tag/"
extern const char sPortraitFaceDir[]; // "editface/"
extern const char sPortraitFaceSideFormat[]; // "%s%sface_%s%02d%02d%s%s.LZ5bg"
extern const char sPortraitFaceFormat[]; // "%s%sface_%s%02d%02d%s.LZ5bg"

#define PORTRAIT_EXPRESSIONS { sPortraitExpressionN, sPortraitExpressionS, sPortraitExpressionA }
#define PORTRAIT_SIDES { sPortraitLeft, sPortraitRight }

// Four copies of each table exist. The last expression table lies beyond this unit.
// The compiler groups the local tables by size, so check both loaders after edits.
static const char *sUnusedSidesA[] = PORTRAIT_SIDES;
static const char *sUnusedSidesB[] = PORTRAIT_SIDES;
static const char *sUnusedExpressions[] = PORTRAIT_EXPRESSIONS;

// Edited faces use the same style and face numbers as the face_%s%02d%02d paths.
// Each style has two exceptions. Face 7 is shared by both sets.
#define MIRRORED_FACES(style, other) case (style) * 100 + 7: case (style) * 100 + (other)

// A false result makes the caller reverse every row of the portrait.
BOOL Portrait_KeepOrientation(u32 appearance) {
    s32 pair;

    // Preserve the unreferenced copies alongside the tables used by the loaders.
    (void)sUnusedSidesA;
    (void)sUnusedSidesB;
    (void)sUnusedExpressions;

    if ((appearance & PORTRAIT_NPC_FLAG) >> 31) {
        // NPC variants with the same last three digits share this decision.
        switch ((s32)(appearance & ~PORTRAIT_NPC_FLAG) % PORTRAIT_NPC_PERIOD) {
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

// Prefer a side-specific file, then fall back to the same expression without a side.
// The original frame leaves 52 bytes before the alignment word. A marked tag path
// needs 56 including NUL. Keep that combination out of new callers.
s32 Portrait_LoadFace(u32 appearance, s32 expression, void *dest, BOOL tag) {
    static const char *expressions[] = PORTRAIT_EXPRESSIONS;
    static const char *sides[] = PORTRAIT_SIDES;
    char path[PORTRAIT_PATH_SIZE];
    void *file;
    s32 size = tag ? PORTRAIT_TAG_FACE_BYTES : PORTRAIT_FACE_BYTES;
    s32 side = (expression & PORTRAIT_RIGHT_FLAG) >> 16;

    expression &= ~PORTRAIT_RIGHT_FLAG;
    if ((appearance & PORTRAIT_NPC_FLAG) >> 31) {
        s32 npc = appearance & ~PORTRAIT_NPC_FLAG;
        const char *dir = tag ? sPortraitTagNpcDir : sPortraitNpcDir;

        OS_SPrintf(path, sPortraitNpcSideFormat, dir, npc, expressions[expression], sides[side]);
        if (!File_GetStoredSize(path)) {
            OS_SPrintf(path, sPortraitNpcFormat, dir, npc, expressions[expression]);
        }
    } else {
        const char *dir;
        s32 offset = 0;
        s32 female;

        // Face 9 always uses the ordinary directory and style number.
        if (((appearance & PORTRAIT_MARK_FLAG) >> 27) && (appearance & PORTRAIT_FACE_MASK) != 9) {
            dir = tag ? sPortraitTagMarkDir : sPortraitMarkDir;
            offset = PORTRAIT_MARK_STYLE_OFFSET;
        } else {
            dir = tag ? sPortraitTagFaceDir : sPortraitFaceDir;
        }
        female = (appearance & PORTRAIT_FEMALE_FLAG) >> 20;
        OS_SPrintf(path, sPortraitFaceSideFormat, female ? sPortraitFemaleDir : sPortraitMaleDir,
                   dir, female ? sPortraitFemale : sPortraitMale,
                   ((appearance & PORTRAIT_STYLE_MASK) >> 5) + offset, appearance & PORTRAIT_FACE_MASK,
                   expressions[expression], sides[side]);
        if (!File_GetStoredSize(path)) {
            OS_SPrintf(path, sPortraitFaceFormat, female ? sPortraitFemaleDir : sPortraitMaleDir,
                       dir, female ? sPortraitFemale : sPortraitMale,
                       ((appearance & PORTRAIT_STYLE_MASK) >> 5) + offset,
                       appearance & PORTRAIT_FACE_MASK, expressions[expression]);
        }
    }
    file = File_Load(path, 4, 0);
    MI_CpuCopy8(Ntbg_GetObjectTiles(file), dest, size);
    Heap_Free(file);
    return size;
}

// NPCs have no separate hair layer. Edited hair always uses the original style number.
s32 Portrait_LoadHair(u32 appearance, s32 expression, void *dest, BOOL tag) {
    static const char *expressions[] = PORTRAIT_EXPRESSIONS;
    static const char *sides[] = PORTRAIT_SIDES;
    char path[PORTRAIT_PATH_SIZE];
    void *file;
    s32 size = tag ? PORTRAIT_TAG_HAIR_BYTES : PORTRAIT_HAIR_BYTES;
    const char *dir = tag ? sPortraitTagHairDir : sPortraitHairDir;
    s32 female;
    s32 side = (expression & PORTRAIT_RIGHT_FLAG) >> 16;

    expression &= ~PORTRAIT_RIGHT_FLAG;
    if ((appearance & PORTRAIT_NPC_FLAG) >> 31) {
        return 0;
    }
    female = (appearance & PORTRAIT_FEMALE_FLAG) >> 20;
    OS_SPrintf(path, sPortraitHairSideFormat, female ? sPortraitFemaleDir : sPortraitMaleDir,
               dir, female ? sPortraitFemale : sPortraitMale,
               (appearance & PORTRAIT_STYLE_MASK) >> 5, appearance & PORTRAIT_FACE_MASK,
               expressions[expression], sides[side]);
    if (!File_GetStoredSize(path)) {
        OS_SPrintf(path, sPortraitHairFormat, female ? sPortraitFemaleDir : sPortraitMaleDir,
                   dir, female ? sPortraitFemale : sPortraitMale,
                   (appearance & PORTRAIT_STYLE_MASK) >> 5, appearance & PORTRAIT_FACE_MASK,
                   expressions[expression]);
    }
    file = File_Load(path, 4, 0);
    MI_CpuCopy8(Ntbg_GetObjectTiles(file), dest, size);
    Heap_Free(file);
    return size;
}

// Portrait variants share the last three digits of the NPC number.
s32 Portrait_GetBaseNpcId(s32 npc) {
    return npc % PORTRAIT_NPC_PERIOD;
}

// BustupL and BustupR use four explicit substitutions before reducing other IDs.
s16 Portrait_GetBustupId(s32 npc) {
    if (npc == 278) {
        return 300;
    }
    if (npc == 279) {
        return 1388;
    }
    if (npc == 280) {
        return 22;
    }
    if (npc == 281) {
        return 220;
    }
    return npc % PORTRAIT_NPC_PERIOD;
}
