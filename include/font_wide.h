// Shared character lookup for the LCFont readers and Korean FW cache.
#ifndef FONT_WIDE_H
#define FONT_WIDE_H

#include "font.h"
#include "variables.h"

#define FONT_WIDE_STRIDE 188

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

#endif // FONT_WIDE_H
