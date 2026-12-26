// The game's bounded formatter and its three output helpers.
#pragma thumb on

#include "format.h"
#include "font.h"
#include "variables.h"

typedef struct FormatState {
    /* 0x00 */ char prefix[2];
    /* 0x04 */ FormatBuffer output;
    /* 0x0C */ char *start;
} FormatState;

enum {
    FORMAT_SPACE = 1,
    FORMAT_PLUS = 2,
    FORMAT_PREFIX = 4,
    FORMAT_LEFT = 8,
    FORMAT_ZERO = 16,
    FORMAT_LONG = 32,
    FORMAT_SHORT = 64,
    FORMAT_LONG_LONG = 128,
    FORMAT_BYTE = 256,
    FORMAT_UNSIGNED = 4096
};

// A narrow load still advances a whole slot. A 64-bit argument uses
// the next two slots with no extra alignment.
#define FORMAT_SLOT(type) ((sizeof(type) + 3) & ~3)
#define FORMAT_ARG(type) (*(type *)((args += FORMAT_SLOT(type)) - FORMAT_SLOT(type)))

void Format_WriteByte(FormatBuffer *out, char value)
{
    if (out->remaining != 0) {
        *(char *)out->cursor = value;
        out->remaining--;
    }
    out->cursor++;
}

// Both loops test the length before entry and return with bx lr.
#pragma optimize_for_size off

void Format_Pad(FormatBuffer *out, char value, s32 count)
{
    u32 i;
    u32 length;

    if (count > 0) {
        length = out->remaining;
        if (length > (u32)count) {
            length = count;
        }
        for (i = 0; i < length; i++) {
            ((char *)out->cursor)[i] = value;
        }
        out->remaining -= length;
        out->cursor += count;
    }
}

void Format_WriteString(FormatBuffer *out, const char *text, s32 count)
{
    u32 i;
    u32 length;

    if (count > 0) {
        length = out->remaining;
        if (length > (u32)count) {
            length = count;
        }
        for (i = 0; i < length; i++) {
            ((char *)out->cursor)[i] = text[i];
        }
        out->remaining -= length;
        out->cursor += count;
    }
}

// Return the full byte count, even if the buffer only holds a truncated string.
// The ARM wrappers supply a pointer to consecutive argument slots.
s32 OS_VSNPrintf(char *dest, u32 capacity, const char *format, char *args)
{
    char digits[24];
    FormatState state;
    s32 base;

    state.output.remaining = capacity;
    state.output.cursor = (u32)(state.start = dest);
    // The signed-byte test keeps mwcc's separate reads of the format character.
    while (*(const s8 *)format != '\0') {
        s32 prefixLength;
        s32 flags;
        s32 width;
        s32 precision;
        const char *specifier;
        s32 zeros;
        s32 hexOffset;
        s32 modifier;
        s32 length;
        s32 left;
        u64 value;

        // Copy a Shift-JIS lead byte and the next nonzero byte without parsing it.
        if (!gTextState[TEXT_SINGLE_BYTE] && (((u8)*format ^ 0x20) - 0xA1U < 0x3C)) {
            Format_WriteByte(&state.output, *format++);
            if (*format) {
                Format_WriteByte(&state.output, *format++);
            }
            continue;
        }
        flags = 0;
        if (*format != '%') {
            Format_WriteByte(&state.output, *format++);
            continue;
        }
        width = 0;
        precision = -1;
        base = 10;
        hexOffset = 'a' - 10;
        specifier = format;
        for (;;) {
            switch (*++format) {
            case '+':
                // Only a preceding space enables the plus flag.
                if (format[-1] != ' ') {
                    goto widthField;
                }
                flags |= FORMAT_PLUS;
                break;
            case ' ':
                flags |= FORMAT_SPACE;
                break;
            case '-':
                flags |= FORMAT_LEFT;
                break;
            case '0':
                flags |= FORMAT_ZERO;
                break;
            default:
                goto widthField;
            }
        }
    widthField:
        if (*format == '*') {
            format++;
            width = FORMAT_ARG(s32);
            if (width < 0) {
                width = -width;
                flags |= FORMAT_LEFT;
            }
        } else {
            while (*format >= '0' && *format <= '9') {
                width = *format++ + 10 * width;
                width -= '0';
            }
        }
        if (*format == '.') {
            format++;
            precision = 0;
            if (*format == '*') {
                format++;
                precision = FORMAT_ARG(s32);
                if (precision < 0) {
                    precision = -1;
                }
            } else {
                while (*format >= '0' && *format <= '9') {
                    precision = *format++ + 10 * precision;
                    precision -= '0';
                }
            }
        }
        // Select the length modifier before merging it with the padding and sign flags.
        switch (*format) {
        case 'h':
            if (*++format != 'h') {
                modifier = FORMAT_SHORT;
            } else {
                format++;
                modifier = FORMAT_BYTE;
            }
            goto applyLength;
        case 'l':
            if (*++format != 'l') {
                modifier = FORMAT_LONG;
            } else {
                format++;
                modifier = FORMAT_LONG_LONG;
            }
        applyLength:
            flags |= modifier;
            break;
        }
        switch (*format) {
        case 'd':
        case 'i':
            break;
        case 'o':
            base = 8;
            modifier = FORMAT_UNSIGNED;
            goto unsignedValue;
        case 'u':
            modifier = FORMAT_UNSIGNED;
            goto unsignedValue;
        case 'X':
            hexOffset = 'A' - 10;
            goto hex;
        case 'p':
            flags |= FORMAT_PREFIX;
            precision = 8;
            goto hex;
        case 'c': {
            s32 c;
            if (precision >= 0) {
                goto literal;
            }
            c = FORMAT_ARG(s32);
            if (flags & FORMAT_LEFT) {
                Format_WriteByte(&state.output, c);
                Format_Pad(&state.output, ' ', width - 1);
            } else {
                Format_Pad(&state.output, flags & FORMAT_ZERO ? '0' : ' ', width - 1);
                Format_WriteByte(&state.output, c);
            }
            // The common increment causes mwcc to merge the trailing pad calls.
            format++;
            continue;
        }
        case 's': {
            const char *text = FORMAT_ARG(const char *);
            s32 count = 0;
            if (precision < 0) {
                while (text[count]) {
                    count++;
                }
            } else {
                while (count < precision && text[count]) {
                    count++;
                }
            }
            width -= count;
            if (flags & FORMAT_LEFT) {
                Format_WriteString(&state.output, text, count);
                Format_Pad(&state.output, ' ', width);
            } else {
                Format_Pad(&state.output, flags & FORMAT_ZERO ? '0' : ' ', width);
                Format_WriteString(&state.output, text, count);
            }
            format++;
            continue;
        }
        case 'n': {
            s32 count = state.output.cursor - (u32)state.start;
            // %hhn skips both the argument and the store.
            if (!(flags & FORMAT_BYTE)) {
                if (flags & FORMAT_SHORT) {
                    *FORMAT_ARG(s16 *) = count;
                } else if (flags & FORMAT_LONG_LONG) {
                    *FORMAT_ARG(s64 *) = count;
                } else {
                    *FORMAT_ARG(s32 *) = count;
                }
            }
            format++;
            continue;
        }
        case '%':
            if (specifier + 1 == format) {
                Format_WriteByte(&state.output, *format++);
                continue;
            }
            // fall through
        default:
        literal:
            Format_WriteString(&state.output, specifier, format - specifier);
            continue;
        case 'x':
        hex:
            base = 16;
            modifier = FORMAT_UNSIGNED;
        unsignedValue:
            flags |= modifier;
            break;
        }

        prefixLength = 0;
        if (flags & FORMAT_LEFT) {
            flags &= ~FORMAT_ZERO;
        }
        if (precision < 0) {
            precision = 1;
        } else {
            flags &= ~FORMAT_ZERO;
        }
        if (flags & FORMAT_UNSIGNED) {
            if (flags & FORMAT_BYTE) {
                value = FORMAT_ARG(u8);
            } else if (flags & FORMAT_SHORT) {
                value = FORMAT_ARG(u16);
            } else if (flags & FORMAT_LONG_LONG) {
                value = FORMAT_ARG(u64);
            } else {
                value = FORMAT_ARG(u32);
            }
            flags &= ~(FORMAT_SPACE | FORMAT_PLUS);
            if (flags & FORMAT_PREFIX) {
                if (base == 16) {
                    if (value) {
                        state.prefix[0] = hexOffset + 10 + 'x' - 'a';
                        state.prefix[1] = '0';
                        prefixLength = 2;
                    }
                } else if (base == 8) {
                    state.prefix[0] = '0';
                    prefixLength = 1;
                }
            }
        } else {
            if (flags & FORMAT_BYTE) {
                value = FORMAT_ARG(s8);
            } else if (flags & FORMAT_SHORT) {
                value = FORMAT_ARG(s16);
            } else if (flags & FORMAT_LONG_LONG) {
                value = FORMAT_ARG(s64);
            } else {
                value = FORMAT_ARG(s32);
            }
            // Test the high word and take the magnitude without signed overflow.
            if ((value >> 32) & 0x80000000U) {
                value = ~value + 1;
                state.prefix[0] = '-';
                prefixLength = 1;
            } else if (value || precision != 0) {
                if (flags & FORMAT_PLUS) {
                    state.prefix[0] = '+';
                    prefixLength = 1;
                } else if (flags & FORMAT_SPACE) {
                    state.prefix[0] = ' ';
                    prefixLength = 1;
                }
            }
        }
        // Collect digits least significant first. Both buffers are emitted in reverse.
        length = 0;
        switch (base) {
        case 8:
            while (value) {
                u32 digit = (u32)value & 7;
                value >>= 3;
                digits[length++] = '0' + digit;
            }
            break;
        case 10:
            // Select the division width once, before extracting the first digit.
            if ((value >> 32) == 0) {
                u32 small = value;
                while (small) {
                    u32 quotient = small / 10;
                    u32 digit = small - quotient * 10;
                    small = quotient;
                    digits[length++] = '0' + digit;
                }
            } else {
                while (value) {
                    u64 quotient = value / 10;
                    u32 digit = value - quotient * 10;
                    value = quotient;
                    digits[length++] = '0' + digit;
                }
            }
            break;
        case 16:
            while (value) {
                s32 digit = value & 15;
                value >>= 4;
                digits[length++] = digit < 10 ? digit + '0' : digit + hexOffset;
            }
            break;
        }
        if (prefixLength > 0 && state.prefix[0] == '0') {
            prefixLength = 0;
            digits[length++] = '0';
        }
        zeros = precision - length;
        if ((flags & FORMAT_ZERO) && zeros < width - length - prefixLength) {
            zeros = width - length - prefixLength;
        }
        if (zeros > 0) {
            width -= zeros;
        }
        width -= prefixLength + length;
        left = flags & FORMAT_LEFT;
        if (!left) {
            Format_Pad(&state.output, ' ', width);
        }
        while (prefixLength > 0) {
            Format_WriteByte(&state.output, state.prefix[--prefixLength]);
        }
        Format_Pad(&state.output, '0', zeros);
        while (length > 0) {
            Format_WriteByte(&state.output, digits[--length]);
        }
        if (left) {
            Format_Pad(&state.output, ' ', width);
        }
        format++;
    }
    // When the buffer fills, the terminator replaces its last byte.
    if (state.output.remaining) {
        *(char *)state.output.cursor = 0;
    } else if (capacity) {
        *(state.start + capacity - 1) = 0;
    }
    return state.output.cursor - (u32)state.start;
}

#pragma optimize_for_size reset
