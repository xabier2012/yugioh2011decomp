// FW and LCFont sheets, tile-based text pages and font palette setup.
#pragma thumb on

#include "text_page.h"

#include <mi.h>
#include <os.h>

#include "file.h"
#include "font.h"
#include "heap.h"
#include "variables.h"

#define TEXT_HALF_COLORS       0
#define TEXT_ADVANCE_SIZE      8
#define FONT_GROUP             2
#define FONT_PREFIX_SIZE       0x1000
#define FONT_PATH_SIZE         32
#define FONT_KOREAN_MIDDLE_DOT 0xA1A4

#define MAP_WIDTH          32
#define TEXT_DEFAULT_COLOR 15
#define TEXT_NO_RESUME     0xFF

enum {
    FONT_PATH_FW,
    FONT_PATH_LZ,
    FONT_PATH_RAW,
    FONT_PATH_COUNT
};

#define TEXT_WIDE_LATIN  3
#define TEXT_LATIN_NEXT  4
#define TEXT_WIDE_NEXT   5
#define FW_CACHE_SIZE    32
#define FW_ADVANCE_BYTES 128
#define FW_FIRST_HEIGHT  8
#define FW_KOREAN_PATH   5
#define FONT_FORCE_WIDE  0x10000
#define FONT_WIDE_STRIDE 188

extern const u8 *Font_ShiftKoreanGlyph(s32 code, s32 height, const u8 *src, u8 *dest);

extern const char sFontFWPath[]; // "/font/%s.bin"
extern const char sFontLCPath[]; // "/LCFont/%s.LZbin"
extern const char sFontKoreanPath[]; // "/LCFont/%s.bin"
extern const char sFontLC08Path[]; // "/LCFont/LC08.LZbin"

extern const char sFontWidePath08[]; // "font/fw_r0808a.bin"
extern const char sFontWidePath10[]; // "font/fw_r1010a.bin"
extern const char sFontWidePath12[]; // "font/fw_r1212a.bin"
extern const char sFontWidePath14[]; // "font/fw_r1414a.bin"
extern const char sFontWidePath16[]; // "font/fw_r1616a.bin"
extern const char sFontKoreanPath12[]; // "lcfont/LC_KOR12.bin"
extern const char sFontKoreanPath10[]; // "lcfont/LC_KOR10.bin"
extern const char sFontKoreanPath14[]; // "lcfont/LC_KOR14.bin"
extern const char sFontLatinPath[]; // "font/%s.bin"

const char *sFontWidePaths[] = {
    sFontWidePath08,
    sFontWidePath10,
    sFontWidePath12,
    sFontWidePath14,
    sFontWidePath16,
    sFontKoreanPath10,
    sFontKoreanPath12,
    sFontKoreanPath14,
};

#define FONT_PATHS { sFontFWPath, sFontLCPath, sFontKoreanPath }

// The file stems occupy word-padded slots. The compiler sorts these and the
// three independent path tables by size, including a tie between 12-byte entries.
static char sFontLC12[8] = "LC12";
static char sFontLC08[8] = "LC08";
static char sFontLC10[8] = "LC10";
static char sFontLC16[8] = "LC16";
static char sFontLCLatin16[12] = "lc_latin16";
static char sFontFWLatin12[12] = "fw_r1212l";
static char sFontKorean10[12] = "LC_KOR10";
static const char *sFontBufferPaths[FONT_PATH_COUNT] = FONT_PATHS;
static char sFontFWLatin16[12] = "fw_r1616l";
static const char *sFontMaskPaths[FONT_PATH_COUNT] = FONT_PATHS;
static char sFontFWWide12[12] = "fw_r1212a";
static char sFontKorean12[12] = "LC_KOR12";
static char sFontFWWide08[12] = "fw_r0808a";
static char sFontFWWide16[12] = "fw_r1616a";
static char sFontKorean14[12] = "LC_KOR14";
static const char *sFontPairPaths[FONT_PATH_COUNT] = FONT_PATHS;
static char sFontFWLatin08[12] = "fw_r0808l";
static char sFontLCLatin12[12] = "lc_latin12";
static char sFontFWLatin14[12] = "fw_r1414l";
static char sFontLCLatin08[12] = "lc_latin08";
static char sFontFWWide10[12] = "fw_r1010a";
static char sFontFWWide14[12] = "fw_r1414a";
static char sFontLCLatin10[12] = "lc_latin10";
static char sFontFWLatin10[12] = "fw_r1010l";

// LCFont stores the leftmost dot in the high bit. Expand each nibble
// into four pixel lanes, then multiply by the selected palette index.
const u16 gFontMask4bpp[16] = {
    0x0000,
    0x1000,
    0x0100,
    0x1100,
    0x0010,
    0x1010,
    0x0110,
    0x1110,
    0x0001,
    0x1001,
    0x0101,
    0x1101,
    0x0011,
    0x1011,
    0x0111,
    0x1111,
};

// The fixed palette keeps the high bit at indices 5 and 15.
const u16 gTextGrayPalette[16] = {
    0x0000,
    0x0842,
    0x1084,
    0x18C6,
    0x2108,
    0xA94A,
    0x318C,
    0x39CE,
    0x4210,
    0x4A52,
    0x52B4,
    0x5AF6,
    0x6338,
    0x6B7A,
    0x73BC,
    0xFFFF,
};

const u32 gFontMask8bpp[16] = {
    0x00000000,
    0x01000000,
    0x00010000,
    0x01010000,
    0x00000100,
    0x01000100,
    0x00010100,
    0x01010100,
    0x00000001,
    0x01000001,
    0x00010001,
    0x01010001,
    0x00000101,
    0x01000101,
    0x00010101,
    0x01010101,
};

const char *const gFontNames[FONT_COUNT][FONT_SIDES] = {
    { sFontFWLatin08, sFontFWWide08 },
    { sFontFWLatin10, sFontFWWide10 },
    { sFontFWLatin12, sFontFWWide12 },
    { sFontFWLatin14, sFontFWWide14 },
    { sFontFWLatin16, sFontFWWide16 },
    { sFontLCLatin08, sFontLC08 },
    { sFontLCLatin10, sFontLC10 },
    { sFontLCLatin12, sFontLC12 },
    { sFontLCLatin16, sFontLC16 },
    { sFontLCLatin10, sFontKorean10 },
    { sFontLCLatin12, sFontKorean12 },
    { sFontLCLatin12, sFontKorean14 },
};

// The compiler also sorts equal-sized BSS entries. Latin and wide glyphs
// use separate rings, each with its own code and tag arrays.
u8 sFontLatinCodes[FW_CACHE_SIZE];
u8 sFontLatinTags[FW_CACHE_SIZE];
u8 sFontWideTags[FW_CACHE_SIZE];
u16 sFontWideCodes[FW_CACHE_SIZE];
TextPage gTextPage;
void *gFontSheets[FONT_COUNT][FONT_SIDES];
u8 sFontFWGlyph[FW_GLYPH_SIZE];
u8 sFontLatinAdvances[FW_ADVANCE_BYTES];
u8 sFontLatinGlyphs[FW_CACHE_SIZE][FW_GLYPH_SIZE];
u8 sFontWideGlyphs[FW_CACHE_SIZE][FW_GLYPH_SIZE];

#pragma optimize_for_size off

// A hit requires both the character code and the packed language and height.
#define FONT_CACHE_TAG(height, language) ((u8)((height) & 15) | ((u8)((s32)(language) & 15) << 4))

// Each byte holds the advances of two consecutive Latin glyphs.
s32 Font_GetFWLatinAdvance(s32 code, s32 height)
{
    if (gTextState[TEXT_ADVANCE_SIZE] != height) {
        char path[FONT_PATH_SIZE];

        OS_SPrintf(path, sFontLatinPath, gFontNames[height / 2 - FW_FIRST_HEIGHT / 2][FONT_LATIN]);
        File_ReadPart(path, sFontLatinAdvances, 0, sizeof(sFontLatinAdvances));
        gTextState[TEXT_ADVANCE_SIZE] = height;
    }
    return (sFontLatinAdvances[code >> 1] >> ((code & 1) * 4)) & 0xF;
}

const u8 *Font_GetFWLatinGlyph(s32 code, s32 height)
{
    s32 size = height * height / 2;
    s32 offset = size * code + FW_ADVANCE_BYTES;
    s32 slot;
    u8 *sheet;
    s32 i;
    char path[FONT_PATH_SIZE];

    slot = height / 2 - FW_FIRST_HEIGHT / 2;
    sheet = gFontSheets[slot][FONT_LATIN];
    if (sheet == NULL) {
        u32 language;

        for (i = 0; i < FW_CACHE_SIZE; i++) {
            if (sFontLatinCodes[i] == code && sFontLatinTags[i] == FONT_CACHE_TAG(height, gTextState[TEXT_LANGUAGE])) {
                return sFontLatinGlyphs[i];
            }
        }
        language = gTextState[TEXT_LANGUAGE];
        i = gTextState[TEXT_LATIN_NEXT];
        gTextState[TEXT_LATIN_NEXT] = (i + 1) % FW_CACHE_SIZE;
        sFontLatinCodes[i] = code;
        sFontLatinTags[i] = FONT_CACHE_TAG(height, language);
        OS_SPrintf(path, sFontLatinPath, gFontNames[slot][FONT_LATIN]);
        u8 *glyph = sFontLatinGlyphs[i];
        File_ReadPart(path, glyph, offset, size);
        return glyph;
    }
    // The original adds the byte offset to the 32-bit sheet address.
    return (u8 *)(offset + (u32)sheet);
}

// Invalidate the wide keys without touching the ring cursor or the glyphs.
void Font_ClearWideCodes(void)
{
    s32 i;

    for (i = 0; i < FW_CACHE_SIZE; i++) {
        sFontWideCodes[i] = 0;
    }
}

// LCFont packs several disjoint runs into one sheet. The Korean branch first
// translates punctuation, digits and letters to single bytes or CP932 codes.
static inline s32 Font_GetWideSlot(u32 code)
{
    if (gTextState[TEXT_LANGUAGE] == TEXT_KOREAN) {
        u32 ch = (u16)code;
        switch (ch) {
        case 0x7E:
            ch = 0x8160;
            break;
        case 0xA1A1:
            ch = 0x20;
            break;
        case 0xA1A4:
            ch = 0xB7;
            break;
        case 0xA1A6:
            ch = 0x8163;
            break;
        case 0xA1B8:
            ch = 0x8175;
            break;
        case 0xA1B9:
            ch = 0x8176;
            break;
        case 0xA1BF:
            ch = 0xD7;
            break;
        case 0xA1D8:
            ch = 0x81A6;
            break;
        case 0xA1D9:
            ch = 0x8199;
            break;
        case 0xA1DA:
            ch = 0x819A;
            break;
        case 0xA1DB:
            ch = 0x819B;
            break;
        case 0xA1DC:
            ch = 0x819C;
            break;
        case 0xA1DD:
            ch = 0x819D;
            break;
        case 0xA1E0:
            ch = 0x81A0;
            break;
        case 0xA1E1:
            ch = 0x81A1;
            break;
        case 0xA1E2:
            ch = 0x81A2;
            break;
        case 0xA1E3:
            ch = 0x81A3;
            break;
        case 0xA1E6:
            ch = 0x81A8;
            break;
        case 0xA2A6:
            ch = 0x8160;
            break;
        case 0xA2DC:
            ch = 0x81F4;
            break;
        case 0xA3AB:
            ch = 0x817B;
            break;
        case 0xA3BD:
            ch = 0x8181;
            break;
        case 0xA1C4:
            ch = 0x8187;
            break;
        case 0xA3A3:
            ch = 0x8194;
            break;
        case 0xA3AD:
            ch = 0x817C;
            break;
        case 0xA3A1:
            ch = 0x21;
            break;
        case 0xA3A5:
            ch = 0x25;
            break;
        case 0xA3A6:
            ch = 0x26;
            break;
        case 0xA3A8:
            ch = 0x28;
            break;
        case 0xA3A9:
            ch = 0x29;
            break;
        case 0xA3B0:
            ch = gTextState[TEXT_WIDE_LATIN] == 0 ? '0' : 0x824F;
            break;
        case 0xA3B1:
            ch = gTextState[TEXT_WIDE_LATIN] == 0 ? '1' : 0x8250;
            break;
        case 0xA3B2:
            ch = gTextState[TEXT_WIDE_LATIN] == 0 ? '2' : 0x8251;
            break;
        case 0xA3B3:
            ch = gTextState[TEXT_WIDE_LATIN] == 0 ? '3' : 0x8252;
            break;
        case 0xA3B4:
            ch = gTextState[TEXT_WIDE_LATIN] == 0 ? '4' : 0x8253;
            break;
        case 0xA3B5:
            ch = gTextState[TEXT_WIDE_LATIN] == 0 ? '5' : 0x8254;
            break;
        case 0xA3B6:
            ch = gTextState[TEXT_WIDE_LATIN] == 0 ? '6' : 0x8255;
            break;
        case 0xA3B7:
            ch = gTextState[TEXT_WIDE_LATIN] == 0 ? '7' : 0x8256;
            break;
        case 0xA3B8:
            ch = gTextState[TEXT_WIDE_LATIN] == 0 ? '8' : 0x8257;
            break;
        case 0xA3B9:
            ch = gTextState[TEXT_WIDE_LATIN] == 0 ? '9' : 0x8258;
            break;
        case 0xA3BA:
            ch = 0x3A;
            break;
        case 0xA3BC:
            ch = 0x3C;
            break;
        case 0xA3BE:
            ch = 0x3E;
            break;
        case 0xA3BF:
            ch = 0x3F;
            break;
        case 0xA3C1:
            ch = 0x8260;
            break;
        case 0xA3C2:
            ch = 0x8261;
            break;
        case 0xA3C3:
            ch = 0x8262;
            break;
        case 0xA3C4:
            ch = 0x8263;
            break;
        case 0xA3C5:
            ch = 0x8264;
            break;
        case 0xA3C6:
            ch = 0x8265;
            break;
        case 0xA3C7:
            ch = 0x8266;
            break;
        case 0xA3C8:
            ch = 0x8267;
            break;
        case 0xA3C9:
            ch = 0x8268;
            break;
        case 0xA3CA:
            ch = 0x8269;
            break;
        case 0xA3CB:
            ch = 0x826A;
            break;
        case 0xA3CC:
            ch = gTextState[TEXT_WIDE_LATIN] == 0 ? 'L' : 0x826B;
            break;
        case 0xA3CD:
            ch = 0x826C;
            break;
        case 0xA3CE:
            ch = 0x826D;
            break;
        case 0xA3CF:
            ch = 0x826E;
            break;
        case 0xA3D0:
            ch = gTextState[TEXT_WIDE_LATIN] == 0 ? 'P' : 0x826F;
            break;
        case 0xA3D1:
            ch = 0x8270;
            break;
        case 0xA3D2:
            ch = 0x8271;
            break;
        case 0xA3D3:
            ch = 0x8272;
            break;
        case 0xA3D4:
            ch = 0x8273;
            break;
        case 0xA3D5:
            ch = 0x8274;
            break;
        case 0xA3D6:
            ch = 0x8275;
            break;
        case 0xA3D7:
            ch = 0x8276;
            break;
        case 0xA3D8:
            ch = 0x8277;
            break;
        case 0xA3D9:
            ch = 0x8278;
            break;
        case 0xA3DA:
            ch = 0x8279;
            break;
        case 0xA3E1:
            ch = 0x8281;
            break;
        case 0xA3E2:
            ch = 0x8282;
            break;
        case 0xA3E3:
            ch = 0x8283;
            break;
        case 0xA3E4:
            ch = 0x8284;
            break;
        case 0xA3E5:
            ch = 0x8285;
            break;
        case 0xA3E6:
            ch = 0x8286;
            break;
        case 0xA3E7:
            ch = 0x8287;
            break;
        case 0xA3E8:
            ch = 0x8288;
            break;
        case 0xA3E9:
            ch = 0x8289;
            break;
        case 0xA3EA:
            ch = 0x828A;
            break;
        case 0xA3EB:
            ch = 0x828B;
            break;
        case 0xA3EC:
            ch = 0x828C;
            break;
        case 0xA3ED:
            ch = 0x828D;
            break;
        case 0xA3EE:
            ch = 0x828E;
            break;
        case 0xA3EF:
            ch = 0x828F;
            break;
        case 0xA3F0:
            ch = 0x8290;
            break;
        case 0xA3F1:
            ch = 0x8291;
            break;
        case 0xA3F2:
            ch = 0x8292;
            break;
        case 0xA3F3:
            ch = 0x8293;
            break;
        case 0xA3F4:
            ch = 0x8294;
            break;
        case 0xA3F5:
            ch = 0x8295;
            break;
        case 0xA3F6:
            ch = 0x8296;
            break;
        case 0xA3F7:
            ch = 0x8297;
            break;
        case 0xA3F8:
            ch = 0x8298;
            break;
        case 0xA3F9:
            ch = 0x8299;
            break;
        case 0xA3FA:
            ch = 0x829A;
            break;
        case 0xA5B0:
            ch = 0x8754;
            break;
        case 0xA5B1:
            ch = 0x8755;
            break;
        case 0xA5B2:
            ch = 0x8756;
            break;
        case 0xA5B3:
            ch = 0x8757;
            break;
        case 0xA5B4:
            ch = 0x8758;
            break;
        case 0xA5B5:
            ch = 0x8759;
            break;
        case 0xA5B6:
            ch = 0x875A;
            break;
        case 0xA5B7:
            ch = 0x875B;
            break;
        case 0xA5B8:
            ch = 0x875C;
            break;
        case 0xA5B9:
            ch = 0x875D;
            break;
        case 0xA1AF:
            ch = 0x27;
            break;
        case 0x2026:
            ch = 0x8163;
            break;
        case 0xA5E1:
            ch = 0x83BF;
            break;
        case 0xA5E2:
            ch = 0x83C0;
            break;
        case 0xA5E3:
            ch = 0x83C1;
            break;
        case 0xA5D8:
            ch = 0x83B6;
            break;
        }
        // Each Hangul row occupies 94 slots in a 256-code page.
        if (ch >= 0xB0A1 && ch <= 0xC8FE) {
            return ch - (0xB0A1 - 959) - ((ch >> 8) - 0xB0) * (256 - 94);
        }
        if (ch >= 0x8140 && ch <= 0x879C) {
            s32 adjust = 0;
            s32 lead = (u8)((u16)ch >> 8);
            s32 trail;
            // Remove holes in the CP932 rows before converting to a glyph index.
            switch (lead) {
            case 0x87:
                if (ch >= 0x877E) {
                    adjust = -613;
                } else if (ch >= 0x875F) {
                    adjust = -605;
                } else if (ch >= 0x8740) {
                    adjust = -604;
                }
                break;
            case 0x84:
                if (ch >= 0x849F) {
                    adjust -= 166;
                } else if (ch >= 0x8470) {
                    adjust -= 153;
                } else if (ch >= 0x8440) {
                    adjust -= 138;
                }
                break;
            case 0x83:
                if (ch >= 0x83BF) {
                    adjust -= 100;
                } else if (ch >= 0x839F) {
                    adjust -= 92;
                } else if (ch >= 0x8340) {
                    adjust -= 84;
                }
                break;
            case 0x82:
                if (ch >= 0x829F) {
                    adjust -= 73;
                } else if (ch >= 0x8281) {
                    adjust = -69;
                } else if (ch >= 0x8260) {
                    adjust = -63;
                } else if (ch >= 0x824F) {
                    adjust -= 56;
                }
                break;
            case 0x81:
                if (ch >= 0x81FC) {
                    adjust -= 41;
                } else if (ch >= 0x81F0) {
                    adjust -= 37;
                } else if (ch >= 0x81DA) {
                    adjust -= 30;
                } else if (ch >= 0x81C8) {
                    adjust -= 19;
                } else if (ch >= 0x81B8) {
                    adjust -= 11;
                }
                break;
            }
            trail = (u8)ch;
            return adjust + (trail + 288 + (lead - 0x81) * FONT_WIDE_STRIDE - (trail >> 7));
        }
        if (ch <= 255) {
            s32 adjust = 0;
            if (ch >= 128) {
                adjust += 96;
            } else if (ch >= 32) {
                adjust += 32;
            }
            return ch + adjust;
        }
        return 360;
    }
    // The same lookup also handles the non-Korean LCFont sheets.
    if (code < 0x8754) {
        s32 lead = (u8)((u16)code >> 8);
        s32 trail = (u8)code;
        return trail - 0x40 + (lead - 0x81) * FONT_WIDE_STRIDE - (trail >> 7);
    }
    if (code <= 0x875D) {
        return code - (0x8754 - 752);
    }
    if (code < 0x989F) {
        s32 lead = (u8)((u16)code >> 8);
        s32 trail = (u8)code;
        return trail + (762 - 0x9F + 1) + (lead - 0x88) * FONT_WIDE_STRIDE - (trail >> 7);
    }
    if (code < 0xE040) {
        s32 lead = (u8)((u16)code >> 8);
        s32 trail = (u8)code;
        return trail + (3727 - 0x9F + 1) + (lead - 0x98) * FONT_WIDE_STRIDE - (trail >> 7);
    }
    {
        s32 lead = (u8)((u16)code >> 8);
        s32 trail = (u8)code;
        return trail + (5137 - 0x40) + (lead - 0xE0) * FONT_WIDE_STRIDE - (trail >> 7);
    }
}

// The FW sheets skip a different set of gaps. The second kanji run
// resumes at 0xE040 and the trail byte skips 0x7F in every full row.
static inline s32 Font_GetFWSlot(s32 code)
{
    if (code >= 0x889F) {
        s32 lead = (u8)((u16)code >> 8);
        s32 skip = (u8)lead >= 0xE0 ? 0x40 : 0;
        s32 trail = (u8)code;
        return trail + (536 - 0x9F + 1) + ((u8)lead - 0x88 - skip) * FONT_WIDE_STRIDE - (trail >> 7);
    }
    if (code >= 0x8754) {
        return code - (0x8754 - 526);
    }
    {
        s32 lead = (u8)((u16)code >> 8);
        s32 trail = (u8)code;
        return trail - 0x40 + (lead - 0x81) * FONT_WIDE_STRIDE - (trail >> 7);
    }
}

const u8 *Font_GetFWGlyph(s32 code, s32 height)
{
    s32 size;
    s32 slot;
    s32 offset;
    s32 i;
    s32 language;
    u8 *sheet;

    if (gTextState[TEXT_SINGLE_BYTE] || code < 128) {
        return Font_GetFWLatinGlyph(code, height);
    }
    language = gTextState[TEXT_LANGUAGE];
    if (language == TEXT_KOREAN) {
        if (code & FONT_FORCE_WIDE) {
            code = (u16)code;
        }
        // Korean glyphs are read as 16 monochrome bits per row even
        // when a wide FW sheet is resident.
        size = height * 2;
        offset = Font_GetWideSlot(code) * size;
        switch (height) {
        case 10:
            slot = 0;
            break;
        case 14:
            slot = 2;
            break;
        default:
            slot = 1;
            break;
        }
        for (i = 0; i < FW_CACHE_SIZE; i++) {
            if (sFontWideCodes[i] == code && sFontWideTags[i] == FONT_CACHE_TAG(height, gTextState[TEXT_LANGUAGE])) {
                return sFontWideGlyphs[i];
            }
        }
        i = gTextState[TEXT_WIDE_NEXT];
        gTextState[TEXT_WIDE_NEXT] = (i + 1) % FW_CACHE_SIZE;
        sFontWideCodes[i] = code;
        sFontWideTags[i] = FONT_CACHE_TAG(height, language);
        File_ReadPart(sFontWidePaths[slot + FW_KOREAN_PATH], sFontWideGlyphs[i], offset, size);
        Font_ShiftKoreanGlyph(code, height, sFontWideGlyphs[i], sFontWideGlyphs[i]);
        Font_ExpandKoreanGlyph(height, sFontWideGlyphs[i]);
        return sFontWideGlyphs[i];
    } else {
        s32 byteCount;
        s32 byteOffset;
        s32 font;
        s32 entry;

        byteCount = height * height / 2;
        byteOffset = byteCount * Font_GetFWSlot(code);
        font = height / 2 - FW_FIRST_HEIGHT / 2;
        // Only the sheet subscript is unsigned. The path index stays signed.
        sheet = gFontSheets[(u32)font][FONT_WIDE];
        if (sheet == NULL) {
            for (entry = 0; entry < FW_CACHE_SIZE; entry++) {
                if (sFontWideCodes[entry] == code && sFontWideTags[entry] == FONT_CACHE_TAG(height, gTextState[TEXT_LANGUAGE])) {
                    return sFontWideGlyphs[entry];
                }
            }
            entry = gTextState[TEXT_WIDE_NEXT];
            gTextState[TEXT_WIDE_NEXT] = (entry + 1) % FW_CACHE_SIZE;
            sFontWideCodes[entry] = code;
            sFontWideTags[entry] = FONT_CACHE_TAG(height, language);
            File_ReadPart(sFontWidePaths[font], sFontWideGlyphs[entry], byteOffset, byteCount);
            return sFontWideGlyphs[entry];
        }
        return (u8 *)(byteOffset + (u32)sheet);
    }
}

u8 *Font_AdjustFWColors(u8 *glyph, s32 length)
{
    s32 i;
    u8 *p;

    if (gTextState[TEXT_HALF_COLORS] != 0) {
        p = glyph;
        for (i = 0; i < length; i++, p++) {
            u8 high = (*p & 0xF0) >> 4;
            u8 low = *p & 0xF;

            // Halve each palette index without carrying a bit into the next pixel.
            *p = ((high >> 1) << 4) | (low >> 1);
        }
    }
    return glyph;
}

u8 *Font_CopyFWGlyph(s32 code, s32 height)
{
    // Even the smaller fonts copy the full buffer. Only the leading rows are drawn.
    MI_CpuCopy8(Font_GetFWGlyph(code, height), sFontFWGlyph, sizeof(sFontFWGlyph));
    return Font_AdjustFWColors(sFontFWGlyph, sizeof(sFontFWGlyph));
}

s32 Font_GetKoreanShift(s32 code, s32 height)
{
    s32 pixels = 0;

    switch ((u16)code) {
    case '"':
        switch (height) {
        case 10:
            pixels = 3;
            break;
        case 12:
            pixels = 4;
            break;
        case 14:
            pixels = 4;
            break;
        }
        break;
    case '.':
        switch (height) {
        case 10:
            pixels = 4;
            break;
        case 12:
            pixels = 5;
            break;
        case 14:
            pixels = 3;
            break;
        }
        break;
    case ',':
        switch (height) {
        case 10:
            pixels = 3;
            break;
        case 12:
            pixels = 4;
            break;
        case 14:
            pixels = 3;
            break;
        }
        break;
    case FONT_KOREAN_MIDDLE_DOT:
        switch (height) {
        case 10:
            pixels = 3;
            break;
        case 12:
            pixels = 4;
            break;
        case 14:
            pixels = 4;
            break;
        }
        break;
    }
    return pixels;
}

// Zero asks the caller to use the normal advance.
s32 Font_GetKoreanAdvance(s32 code, s32 height)
{
    s32 pixels = 0;

    switch ((u16)code) {
    case '"':
        switch (height) {
        case 10:
            pixels = 5;
            break;
        case 12:
            pixels = 5;
            break;
        case 14:
            pixels = 7;
            break;
        }
        break;
    case '.':
        switch (height) {
        case 10:
            pixels = 3;
            break;
        case 12:
            pixels = 3;
            break;
        case 14:
            pixels = 4;
            break;
        }
        break;
    case ',':
        switch (height) {
        case 10:
            pixels = 4;
            break;
        case 12:
            pixels = 4;
            break;
        case 14:
            pixels = 4;
            break;
        }
        break;
    case FONT_KOREAN_MIDDLE_DOT:
        switch (height) {
        case 10:
            pixels = 5;
            break;
        case 12:
            pixels = 5;
            break;
        case 14:
            pixels = 7;
            break;
        }
        break;
    case '0':
    case '1':
    case '2':
    case '3':
    case '4':
    case '5':
    case '6':
    case '7':
    case '8':
    case '9':
    case '~':
        if (height != 0) {
            pixels = height;
        }
        break;
    }
    return pixels;
}

s32 Font_RemapMask(s32 mask)
{
    if (gTextState[TEXT_LANGUAGE] == TEXT_KOREAN) {
        if (mask & (1 << FONT_LC10)) {
            mask &= ~(1 << FONT_LC10);
            mask |= 1 << FONT_KOR10;
        }
        if (mask & (1 << FONT_LC12)) {
            mask &= ~(1 << FONT_LC12);
            mask |= 1 << FONT_KOR12;
        }
    }
    return mask;
}

// Both pair loaders try the raw LCFont path if the compressed member is missing.
// Every requested member must exist in one of the formats.
void Font_LoadPairs(s32 mask)
{
    char path[FONT_PATH_SIZE];
    s32 slot, side, format;
    void *data;

    Font_Reset();
    mask = Font_RemapMask(mask);
    for (slot = 0; slot < FONT_COUNT; slot++) {
        if ((mask >> slot) & 1) {
            for (side = 0; side < FONT_SIDES; side++) {
                format = slot >= FONT_LC08 ? FONT_PATH_LZ : FONT_PATH_FW;
                for (;;) {
                    OS_SPrintf(path, sFontPairPaths[format], gFontNames[slot][side]);
                    if (RomFile_Exists(path)) {
                        data = File_Load(path, 4, FONT_GROUP);
                        if (data) {
                            gFontSheets[slot][side] = data;
                        }
                        break;
                    }
                    format++;
                }
            }
        }
    }
}

// Overlay 6 tests this bitwise intersection against zero.
u32 Font_GetPairBits(s32 slot)
{
    return (u32)gFontSheets[slot][FONT_LATIN] & (u32)gFontSheets[slot][FONT_WIDE];
}

// The caller must supply empty slots and enough storage for both sheets.
// A populated slot makes the original retry the same pointer indefinitely.
void Font_LoadInto(s32 mask, u8 *dest, s32 remaining)
{
    char path[FONT_PATH_SIZE];
    s32 slot, side, format, size;

    mask = Font_RemapMask(mask);
    for (slot = 0; slot < FONT_COUNT; slot++) {
        if ((mask >> slot) & 1) {
            for (side = 0; side < FONT_SIDES; side++) {
                format = slot >= FONT_LC08 ? FONT_PATH_LZ : FONT_PATH_FW;
                for (;;) {
                    if (gFontSheets[slot][side]) {
                        continue;
                    }
                    OS_SPrintf(path, sFontBufferPaths[format], gFontNames[slot][side]);
                    if (RomFile_Exists(path)) {
                        size = File_LoadInto(path, dest, remaining);
                        gFontSheets[slot][side] = dest;
                        dest += size;
                        dest = (u8 *)(((u32)dest + 3) & ~3);
                        remaining -= (size + 3) & ~3;
                        break;
                    }
                    format++;
                }
            }
        }
    }
}

void Font_LoadLC08Prefix(void)
{
    void *sheet;

    Font_Reset();
    if (!gFontSheets[FONT_LC08][FONT_WIDE]) {
        gFontSheets[FONT_LC08][FONT_WIDE] = Heap_Alloc(FONT_PREFIX_SIZE, 4, FONT_GROUP);
        sheet = File_Load(sFontLC08Path, 4, FONT_GROUP);
        MIi_CpuCopyFast(sheet, gFontSheets[FONT_LC08][FONT_WIDE], FONT_PREFIX_SIZE);
        Heap_Free(sheet);
    }
}

// Unlike the pair loaders, this takes literal slot bits and loads just one side.
void Font_LoadMask(s32 mask)
{
    char path[FONT_PATH_SIZE];
    s32 slot, format;
    void *data;

    Font_Reset();
    for (slot = 0; slot < FONT_COUNT; slot++) {
        if ((mask >> slot) & 1) {
            format = FONT_PATH_FW;
            if (slot >= FONT_KOR10) {
                format = FONT_PATH_RAW;
            } else if (slot >= FONT_LC08) {
                format = FONT_PATH_LZ;
            }
            if (gTextState[TEXT_LANGUAGE] == TEXT_KOREAN && slot >= FONT_KOR10) {
                OS_SPrintf(path, sFontMaskPaths[format], gFontNames[slot][FONT_WIDE]);
            } else {
                OS_SPrintf(path, sFontMaskPaths[format], gFontNames[slot][FONT_LATIN]);
            }
            data = File_Load(path, 4, FONT_GROUP);
            if (gTextState[TEXT_LANGUAGE] == TEXT_KOREAN && slot >= FONT_KOR10) {
                if (data) {
                    gFontSheets[slot][FONT_WIDE] = data;
                }
            } else {
                if (data) {
                    gFontSheets[slot][FONT_LATIN] = data;
                }
            }
        }
    }
}

// Sheets in caller storage are forgotten here. Only group 2 is freed.
void Font_Reset(void)
{
    Heap_FreeGroup(FONT_GROUP);
    MIi_CpuClear32(0, gFontSheets, sizeof(gFontSheets));
    gTextState[TEXT_ADVANCE_SIZE] = 0;
}

// The two endpoints are exact. Intermediate colors use sixteenths, not fifteenths.

void TextPage_BuildPalette(u16 *palette, s32 foreground, s32 background)
{
    s32 endpoints[2][3];
    s32 color[3];
    s32 i, channel;

    endpoints[0][0] = background & 31;
    endpoints[0][1] = (background & 0x3E0) >> 5;
    endpoints[0][2] = (background & 0x7C00) >> 10;
    endpoints[1][0] = foreground & 31;
    endpoints[1][1] = (foreground & 0x3E0) >> 5;
    endpoints[1][2] = (foreground & 0x7C00) >> 10;
    palette[0] = background;
    for (i = 1; i < 15; i++) {
        for (channel = 0; channel < 3; channel++) {
            color[channel] = (endpoints[0][channel] * (16 - i) + endpoints[1][channel] * i + 8) / 16;
        }
        palette[i] = color[0] | (color[1] << 5) | (color[2] << 10);
    }
    palette[i] = foreground;
}

void TextPage_SetColors(s32 color, s32 shadow)
{
    gTextPage.color = color;
    gTextPage.shadow = shadow;
    gTextState[TEXT_COLOR] = color;
    gTextState[TEXT_SHADOW] = shadow;
}

void TextPage_SetPageColors(TextPage *page, s32 color, s32 shadow)
{
    page->color = color;
    page->shadow = shadow;
    gTextState[TEXT_COLOR] = color;
    gTextState[TEXT_SHADOW] = shadow;
}

s32 TextPage_GetColor(void)
{
    return gTextPage.color;
}

void TextPage_Init(TextPage *page, s32 width, s32 height)
{
    MIi_CpuClear32(0, page, sizeof(TextPage));
    page->width = (u16)width;
    page->height = (u16)height;
    page->color = TEXT_DEFAULT_COLOR;
    page->resumeDelay = TEXT_NO_RESUME;
}

void Font_SetLanguage(s32 language)
{
    gTextState[TEXT_LANGUAGE] = language;
    gTextState[TEXT_SINGLE_BYTE] = language != TEXT_JAPANESE && language != TEXT_KOREAN;
}

void TextPage_SetAdvances(TextPage *page, s32 glyph, s32 line)
{
    page->glyphAdvance = (u8)glyph;
    page->lineAdvance = (u8)line;
}

// Negative values disable the override without changing its stored width.
void TextPage_SetSpaceAdvance(TextPage *page, s32 advance)
{
    if (advance >= 0) {
        page->spaceAdvance = (u8)advance;
        page->useSpaceAdvance = TRUE;
    } else {
        page->useSpaceAdvance = FALSE;
    }
}

void TextPage_SetWrapWidth(TextPage *page, u32 width)
{
    page->wrapWidth = width;
}

void TextPage_GetPen(TextPage *page, u32 *x, u32 *y)
{
    *x = page->x;
    *y = page->y;
}

char *TextPage_GetNext(const TextPage *page)
{
    return page->next;
}

BOOL TextPage_IsAtEnd(const TextPage *page)
{
    return !(page->next && *page->next);
}

BOOL TextPage_IsFull(const TextPage *page)
{
    return page->full;
}

void TextPage_FillTilemap(TextPage *page, u16 *map, s32 firstTile, s32 palette)
{
    u32 row, column;

    for (row = 0; row < page->height; row++) {
        for (column = 0; column < page->width; column++) {
            *map++ = firstTile++ | ((u32)palette << 12);
        }
        map += MAP_WIDTH - page->width;
    }
}

// The rectangle has its own dimensions. Keep tile numbers and flip bits.
void TextPage_SetTilemapPalette(TextPage *page, u16 *map, s32 width, s32 height, s32 palette)
{
    s32 row, column;

    for (row = 0; row < height; row++) {
        for (column = 0; column < width; column++) {
            *map = (*map & 0xFFF) | ((u32)palette << 12);
            map++;
        }
        map += MAP_WIDTH - width;
    }
}

#pragma optimize_for_size reset

void TextPage_SetMargins(TextPage *page, s32 right, s32 bottom)
{
    page->rightMargin = right;
    page->bottomMargin = bottom;
}
