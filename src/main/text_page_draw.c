// Text layout, inline controls, drawing passes and measurements.
#pragma thumb on

#include "font.h"
#include "save.h"
#include "text_page.h"
#include "variables.h"

#define MEASURE_WIDTH_TILES  128
#define MEASURE_HEIGHT_TILES 2

#define TEXT_LATIN           1
#define TEXT_OPEN_PAREN      0x8169
#define TEXT_OPEN_QUOTE      0x8175
#define TEXT_ELLIPSIS        0x85
#define TEXT_KOREAN_ASCII    0x10000
#define TEXT_LOOKAHEAD       4
#define TEXT_PROFILE_VARIANT ((SAVE_PROFILE->appearance & 0x100000) >> 20)

extern void Font_DrawLC4bpp(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
extern void Font_DrawLCWideMask(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
extern void Font_DrawLC8bpp(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);

#pragma optimize_for_size off

// These expansions keep each wrap at its original decision point. A single
// shared wrap routine changes the long branches in the Thumb loop.
#define RECORD_LINE(endX)    \
    if ((endX) > maxLineX) { \
        maxLineX = (endX);   \
    }

#define WRAP_LINE(endX)        \
    {                          \
        RECORD_LINE(endX);     \
        offset = page->indent; \
        y += line;             \
    }

#define WRAP_WIDE_LINE(endX)                                          \
    {                                                                 \
        WRAP_LINE(endX);                                              \
        if (gTextState[TEXT_LANGUAGE] == TEXT_KOREAN && size == 12) { \
            y++;                                                      \
        }                                                             \
    }

// Only the first four advances are needed for punctuation, even for long words.
#define ADD_KOREAN_WIDTH(n)           \
    {                                 \
        remainingWidth += (n);        \
        if (count < TEXT_LOOKAHEAD) { \
            widths[count++] = (n);    \
        }                             \
    }

#define LATIN_ADVANCE(c) (advance ? advance : Font_GetFWLatinAdvance(c, size))
#define SPACE_ADVANCE(n) (page->useSpaceAdvance ? page->spaceAdvance : ((n) ? (n) : halfSize))
#define IS_OPENING(code) ((code) == TEXT_OPEN_PAREN || (code) == TEXT_OPEN_QUOTE)

// Look past one character and any two-byte controls before the next glyph.
static inline const char *Text_NextVisible(const char *p)
{
    do {
        p += ((*p & 0x80) || *p == '@') ? 2 : 1;
    } while (*p == '@');
    return p;
}

// Stop with next pointing at the first unread byte. All exit paths must
// save the pen and restore the caller's encoding, including single glyph draws.
void TextPage_Render(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size, DrawGlyph draw)
{
    // mwcc assigns stack slots in declaration order. The default space
    // width shares the unsigned type of the two advance fields.
    s32 offset;
    BOOL resume;
    s32 right;
    s32 bottom;
    s32 markers;
    s32 maxLineX;
    s32 previousMode;
    BOOL allowOpening;
    s32 wordWidth;
    const u8 *end;
    s32 code;
    s32 remainingWidth;
    BOOL stop;
    s32 latinWidth;
    u32 halfSize;
    s32 previousLanguage;
    s32 twoLines;
    s32 latinX, wideX;
    const char *next;
    s32 step;
    s32 advance;
    s32 line;
    s32 width;

    offset = 0;
    resume = FALSE;
    line = page->lineAdvance ? page->lineAdvance : size;
    right = page->rightMargin;
    bottom = page->bottomMargin;
    markers = 0;
    maxLineX = 0;
    width = page->wrapWidth ? page->wrapWidth : page->width * 8;
    previousMode = gTextState[TEXT_SINGLE_BYTE];
    previousLanguage = gTextState[TEXT_LANGUAGE];
    allowOpening = FALSE;

    if (page->resumeDelay != TEXT_NO_RESUME) {
        resume = TRUE;
        offset = page->resumeOffset;
        gTextState[TEXT_LANGUAGE] = page->language;
        gTextState[TEXT_SINGLE_BYTE] = page->language != TEXT_JAPANESE && page->language != TEXT_KOREAN;
    }
    advance = TextPage_GetGlyphAdvance(page, size);
    gTextState[TEXT_MAX_X] = 0;
    page->next = NULL;
    page->full = FALSE;
    if (*text) {
        halfSize = size >> 1;
        twoLines = line * 2;
        do {
            const u8 *scan;
            s32 i;

            wordWidth = 0;
            end = NULL;
            scan = (const u8 *)text + 1;

            switch (*text) {
            case '\n':
                WRAP_WIDE_LINE(x + offset);
                text++;
                if (page->singleLine) {
                    goto done;
                }
                continue;
            case ' ':
                if (offset > page->indent) {
                    offset += SPACE_ADVANCE(page->glyphAdvance);
                    if (x + offset + right > width) {
                        WRAP_LINE(x + offset);
                        if (page->singleLine) {
                            goto done;
                        }
                    }
                }
                text++;
                continue;
            case '@':
                text++;
                if (*text >= '0' && *text <= '9') {
                    page->color = gTextState[TEXT_COLOR] = (15 - (*text - '0')) & 15;
                    text++;
                    continue;
                } else if (*text == 'M') {
                    text++;
                    if (TEXT_PROFILE_VARIANT == 1) {
                        while (text[0] != '@' || text[1] != 'F') {
                            text++;
                        }
                        text += 2;
                    }
                    continue;
                } else if (*text == 'F') {
                    text++;
                    if (TEXT_PROFILE_VARIANT == 0) {
                        while (text[0] != '@' || text[1] != 'O') {
                            text++;
                        }
                        text += 2;
                    }
                    continue;
                } else if (*text == 'T') {
                    text++;
                    if (*text >= '0' && *text <= '1') {
                        gTextState[TEXT_HALF_COLORS] = *text - '0';
                        text++;
                    }
                    continue;
                } else if (*text == 'x') {
                    text++;
                    allowOpening ^= 1;
                    continue;
                } else if (*text >= 'A' && *text <= 'Z') {
                    switch (*text) {
                    case 'E':
                    default:
                        gTextState[TEXT_SINGLE_BYTE] = TRUE;
                        page->language = gTextState[TEXT_LANGUAGE] = TEXT_LATIN;
                        break;
                    case 'J':
                        gTextState[TEXT_SINGLE_BYTE] = FALSE;
                        page->language = gTextState[TEXT_LANGUAGE] = TEXT_JAPANESE;
                        break;
                    case 'K':
                        gTextState[TEXT_SINGLE_BYTE] = FALSE;
                        page->language = gTextState[TEXT_LANGUAGE] = TEXT_KOREAN;
                        break;
                    case 'O':
                        gTextState[TEXT_SINGLE_BYTE] = previousMode;
                        page->language = gTextState[TEXT_LANGUAGE] = previousLanguage;
                        break;
                    }
                    advance = TextPage_GetGlyphAdvance(page, size);
                    text++;
                    continue;
                }
                break;
            case '\t':
                page->indent = offset;
                text++;
                continue;
            case '\r':
                page->indent = 0;
                text++;
                continue;
            }

            // A marker between words queues a callback at the next draw position.
            if (page->onMarker && *text == page->marker) {
                if (draw == Font_DrawFW4bpp || draw == Font_DrawFW8bpp) {
                    markers++;
                }
                text++;
                continue;
            }
            if (gTextState[TEXT_SINGLE_BYTE]) {
                const u8 *p;

                // The first byte is signed, so only the unsigned scan below can
                // recognize the ellipsis. Keep the original switch for both.
                switch ((s32)*text) {
                case ',':
                case '-':
                case '/':
                case TEXT_ELLIPSIS:
                    end = scan;
                    break;
                }
                while (!end) {
                    switch (*scan) {
                    case ',':
                    case '-':
                    case '.':
                    case '/':
                    case TEXT_ELLIPSIS:
                        // Keep Wi-Fi and the domain suffixes together.
                        if (scan[0] == '-' && scan[1] == 'F' && scan[2] == 'i') {
                            scan++;
                        } else if (scan[0] == '.' && scan[1] == 'n' && scan[2] == 'i' && scan[3] == 'n') {
                            scan++;
                        } else if (scan[0] == '.' && scan[1] == 'c' && scan[2] == 'o' && scan[3] == 'm') {
                            scan++;
                        } else if (scan[1] == '"' || scan[1] == ')' || scan[1] == '.') {
                            scan++;
                        } else {
                            end = ++scan;
                        }
                        break;
                    case ' ':
                        switch (scan[1]) {
                        case '!':
                        case ':':
                        case ';':
                        case '?':
                            scan += 2;
                            break;
                        default:
                            end = scan;
                            break;
                        }
                        break;
                    case '\0':
                    case '\t':
                    case '\n':
                    case '\r':
                    case '@':
                        end = scan;
                        break;
                    case '(':
                        if (scan[1] && scan[2] == ')') {
                            scan++;
                        } else {
                            end = scan;
                        }
                        break;
                    default:
                        scan++;
                        break;
                    }
                }
                for (p = (const u8 *)text; p != scan; p++) {
                    wordWidth += LATIN_ADVANCE(*p);
                }
                // Look ahead through color and language changes for wrapping.
                // Only the bytes up to the first control are drawn in this pass.
                if (scan[0] == '@' && scan[1] >= '0' && scan[1] <= 'Z') {
                    p = scan + 2;
                    while (p && *p) {
                        switch (*p) {
                        case ',':
                        case '-':
                        case '.':
                        case '/':
                        case TEXT_ELLIPSIS:
                            wordWidth += LATIN_ADVANCE(*p);
                            p = NULL;
                            break;
                        case ' ':
                            switch (p[1]) {
                            case '!':
                            case ':':
                            case ';':
                            case '?':
                                wordWidth += SPACE_ADVANCE(advance);
                                p++;
                                wordWidth += LATIN_ADVANCE(*p);
                                p++;
                                break;
                            default:
                                p = NULL;
                                break;
                            }
                            break;
                        case '@':
                            p += 2;
                            break;
                        case '(':
                        case '\0':
                        case '\n':
                            p = NULL;
                            break;
                        default:
                            wordWidth += LATIN_ADVANCE(*p);
                            p++;
                            break;
                        }
                    }
                }
                latinX = x + offset;
                if (wordWidth + latinX + right > width) {
                    if (offset > 0) {
                        WRAP_LINE(latinX);
                        if (page->singleLine) {
                            goto done;
                        }
                    }
                    latinX = x + offset;
                    if (wordWidth + latinX + right > width && y + twoLines + bottom > page->height * 8) {
                        page->full = TRUE;
                        goto done;
                    }
                }
                for (i = 0; i < markers; i++) {
                    page->onMarker(latinX, y);
                }
                markers = 0;
                if (y + line + bottom > page->height * 8) {
                    page->full = TRUE;
                    goto done;
                }
                for (p = (const u8 *)text; p != scan; p++) {
                    if (advance) {
                        latinWidth = advance;
                    } else {
                        latinWidth = Font_GetFWLatinAdvance(*p, size);
                    }
                    if (x + offset + latinWidth + right > width) {
                        WRAP_LINE(x + offset);
                        if (page->singleLine) {
                            text = (const char *)p;
                            goto done;
                        }
                    }
                    draw(page, *p, tiles, x + offset, y, size);
                    offset += latinWidth;
                    if (resume) {
                        text = (const char *)p + 1;
                        break;
                    }
                }
                if (resume) {
                    break;
                }
                text = (const char *)end;
                RECORD_LINE(x + offset);
            } else {
                if (*text >= 0 && gTextState[TEXT_LANGUAGE] != TEXT_KOREAN) {
                    code = (u8)*text;
                    if (page->fixedLatinAdvance) {
                        step = advance >> 1;
                    } else {
                        step = Font_GetFWLatinAdvance(code, size);
                    }
                    next = text + 1;
                    if (x + offset + step + right > width) {
                        WRAP_LINE(x + offset);
                        if (page->singleLine) {
                            goto done;
                        }
                    }
                } else {
                    s32 widths[TEXT_LOOKAHEAD] = { 0 };
                    const char *p;

                    remainingWidth = 0;

                    if (*text >= 0) {
                        code = (u8)*text | TEXT_KOREAN_ASCII;
                        next = text + 1;
                    } else {
                        code = ((u8)text[0] << 8) | (u8)text[1];
                        next = text + 2;
                    }
                    if (gTextState[TEXT_LANGUAGE] == TEXT_KOREAN) {
                        u32 count = 0;
                        stop = FALSE;
                        scan = (const u8 *)text;
                        while (!stop && *scan) {
                            s32 n;
                            switch (*scan) {
                            case ')':
                            case ']':
                            case '+':
                            case '-':
                            case '/':
                                ADD_KOREAN_WIDTH(advance);
                                // Fall through. The closing punctuation ends the word.
                            case ' ':
                            case '\n':
                                stop = TRUE;
                                break;
                            case '(':
                            case '[':
                                if ((const u8 *)text != scan) {
                                    stop = TRUE;
                                } else {
                                    scan++;
                                    ADD_KOREAN_WIDTH(advance);
                                }
                                break;
                            case '@':
                                scan += 2;
                                break;
                            case '\t':
                            case '\r':
                                scan++;
                                break;
                            default:
                                n = Font_GetKoreanAdvance((*scan & 0x80) ? (scan[0] << 8) | scan[1] : *scan, size);
                                if (!n) {
                                    n = advance;
                                }
                                ADD_KOREAN_WIDTH(n);
                                if (*scan & 0x80) {
                                    scan += 2;
                                } else {
                                    scan++;
                                }
                                break;
                            }
                        }
                        if (remainingWidth > 0) {
                            remainingWidth -= widths[0];
                        }
                    } else {
                        widths[0] = widths[1] = widths[2] = widths[3] = size;
                    }
                    if (gTextState[TEXT_LANGUAGE] == TEXT_KOREAN) {
                        s32 ch = (u8)*text;
                        if (*text & 0x80) {
                            ch = (ch << 8) | (u8)text[1];
                        }
                        step = Font_GetKoreanAdvance(ch, size);
                        if (!step) {
                            step = advance;
                        }
                    } else {
                        step = advance;
                    }

                    // Keep up to two forbidden line starts with the preceding
                    // glyph. Opening punctuation can require a fourth position.
                    wideX = x + offset;
                    if (widths[0] + wideX + right + remainingWidth > width) {
                        WRAP_WIDE_LINE(wideX);
                        if (page->singleLine) {
                            goto done;
                        }
                    } else if (widths[0] + wideX + widths[1] + right > width) {
                        p = Text_NextVisible(text);
                        if (Text_IsProhibitedLineStart(p)) {
                            WRAP_WIDE_LINE(wideX);
                            if (page->singleLine) {
                                goto done;
                            }
                        } else if (!allowOpening && IS_OPENING(code)) {
                            WRAP_WIDE_LINE(wideX);
                            if (page->singleLine) {
                                goto done;
                            }
                        }
                    } else if (widths[0] + wideX + widths[1] + widths[2] + right > width) {
                        if (IS_OPENING(code)) {
                            p = Text_NextVisible(text);
                            if (*p) {
                                p = Text_NextVisible(p);
                                if (Text_IsProhibitedLineStart(p)) {
                                    WRAP_WIDE_LINE(wideX);
                                    if (page->singleLine) {
                                        goto done;
                                    }
                                }
                            }
                        } else {
                            p = Text_NextVisible(text);
                            if (Text_IsProhibitedLineStart(p)) {
                                p = Text_NextVisible(p);
                                if (Text_IsProhibitedLineStart(p)) {
                                    WRAP_WIDE_LINE(wideX);
                                    if (page->singleLine) {
                                        goto done;
                                    }
                                }
                            }
                        }
                    } else if (widths[0] + wideX + widths[1] + widths[2] + widths[3] + right > width) {
                        if (IS_OPENING(code)) {
                            p = Text_NextVisible(text);
                            if (*p) {
                                p = Text_NextVisible(p);
                                if (Text_IsProhibitedLineStart(p)) {
                                    p = Text_NextVisible(p);
                                    if (Text_IsProhibitedLineStart(p)) {
                                        WRAP_WIDE_LINE(wideX);
                                        if (page->singleLine) {
                                            goto done;
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                for (i = 0; i < markers; i++) {
                    page->onMarker(x + offset, y);
                }
                markers = 0;
                if (y + line + bottom > page->height * 8) {
                    page->full = TRUE;
                    goto done;
                }
                draw(page, code, tiles, x + offset, y, size);
                offset += step;
                text = next;
                if (resume) {
                    break;
                }
            }

            // Unlike maxLineX, the global maximum ignores trailing spaces.
            if (x + offset > gTextState[TEXT_MAX_X]) {
                gTextState[TEXT_MAX_X] = x + offset;
            }
        } while (*text);
    }
done:
    page->next = (char *)text;
    page->x = x + offset;
    page->y = y;
    page->maxLineX = maxLineX;
    gTextState[TEXT_SINGLE_BYTE] = previousMode;
    gTextState[TEXT_LANGUAGE] = previousLanguage;
}

void TextPage_Draw(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawFW4bpp);
}

void TextPage_Measure(TextPage *page, const char *text, s32 x, s32 y, s32 size)
{
    TextPage_Render(page, text, NULL, x, y, size, Font_SkipGlyph);
}

void TextPage_DrawShadowed(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    TextPage_SetMargins(page, 0, 0);
    TextPage_Render(page, text, tiles, x + 1, y + 1, size, Font_DrawFWMask);
    TextPage_SetMargins(page, 1, 1);
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawFW4bpp);
}

void TextPage_DrawFWOutlined(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    s32 color = page->color;
    s32 shadow = page->shadow;

    TextPage_SetMargins(page, 2, 2);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y - 1, size, Font_DrawFWWideMask);

    TextPage_SetMargins(page, 2, 1);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y, size, Font_DrawFWWideMask);

    TextPage_SetMargins(page, 2, 0);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y + 1, size, Font_DrawFWWideMask);

    TextPage_SetMargins(page, 1, 1);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawFW4bpp);
}

void TextPage_DrawOutlined(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    TextPage_DrawFWOutlined(page, text, tiles, x, y, size);
}

void TextPage_DrawFW8bpp(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    gTextState[TEXT_COLOR] = page->color;
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawFW8bpp);
}

void TextPage_DrawFW8bppOutlined(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    s32 color = page->color;
    s32 shadow = page->shadow;

    TextPage_SetMargins(page, 2, 2);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y - 1, size, Font_DrawFW8bppWideMask);

    TextPage_SetMargins(page, 2, 1);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y, size, Font_DrawFW8bppWideMask);

    TextPage_SetMargins(page, 2, 0);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y + 1, size, Font_DrawFW8bppWideMask);

    TextPage_SetMargins(page, 1, 1);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawFW8bpp);
}

void TextPage_DrawLinear(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawFWLinear);
}

// Visit all eight neighbors, starting at the bottom right, before painting the face.
void TextPage_DrawLinearOutlined(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    s32 color = page->color;
    s32 shadow = page->shadow;

    TextPage_SetMargins(page, 0, 0);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x + 1, y + 1, size, Font_DrawFWLinearMask);

    TextPage_SetMargins(page, 2, 2);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y - 1, size, Font_DrawFWLinearMask);

    TextPage_SetMargins(page, 1, 2);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x, y - 1, size, Font_DrawFWLinearMask);

    TextPage_SetMargins(page, 0, 2);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x + 1, y - 1, size, Font_DrawFWLinearMask);

    TextPage_SetMargins(page, 2, 1);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y, size, Font_DrawFWLinearMask);

    TextPage_SetMargins(page, 0, 1);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x + 1, y, size, Font_DrawFWLinearMask);

    TextPage_SetMargins(page, 2, 0);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y + 1, size, Font_DrawFWLinearMask);

    TextPage_SetMargins(page, 1, 0);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x, y + 1, size, Font_DrawFWLinearMask);

    TextPage_SetMargins(page, 1, 1);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawFWLinear);
}

void TextPage_DrawSinglePass(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    gTextState[TEXT_SHADOW_PASS] = 0;
    gTextState[TEXT_COLOR] = page->color;
    page->fixedLatinAdvance = TRUE;
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawLC4bpp);
}

void TextPage_DrawLCShadowed(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    s32 color = page->color;
    s32 shadow = page->shadow;

    page->fixedLatinAdvance = TRUE;
    gTextState[TEXT_SHADOW_PASS] = 1;
    gTextState[TEXT_SHADOW] = shadow;
    TextPage_SetMargins(page, 0, 0);
    TextPage_Render(page, text, tiles, x + 1, y + 1, size, Font_DrawLC4bpp);

    gTextState[TEXT_SHADOW_PASS] = 0;
    gTextState[TEXT_COLOR] = color;
    TextPage_SetMargins(page, 1, 1);
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawLC4bpp);
}

// The last widened pass and the face each use their own clipping margins.
void TextPage_DrawLCOutlined(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    s32 color = page->color;
    s32 shadow = page->shadow;

    page->fixedLatinAdvance = TRUE;
    gTextState[TEXT_SHADOW_PASS] = 1;
    gTextState[TEXT_SHADOW] = shadow;
    TextPage_SetMargins(page, 1, 2);
    TextPage_Render(page, text, tiles, x - 1, y - 1, size, Font_DrawLCWideMask);
    TextPage_SetMargins(page, 1, 1);
    TextPage_Render(page, text, tiles, x - 1, y, size, Font_DrawLCWideMask);
    TextPage_SetMargins(page, 2, 1);
    TextPage_Render(page, text, tiles, x - 1, y + 1, size, Font_DrawLCWideMask);

    gTextState[TEXT_SHADOW_PASS] = 0;
    gTextState[TEXT_COLOR] = color;
    TextPage_SetMargins(page, 2, 2);
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawLC4bpp);
}

void TextPage_DrawLC8bpp(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    gTextState[TEXT_SHADOW_PASS] = 0;
    gTextState[TEXT_COLOR] = page->color;
    page->fixedLatinAdvance = TRUE;
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawLC8bpp);
}

// The width helpers return the final pen x, even when the input spans multiple lines.
s32 Text_MeasureWidth(const char *text, s32 size)
{
    return Text_MeasureWidthWithAdvance(text, 0, size);
}

s32 Text_MeasureWidthWithAdvance(const char *text, s32 advance, s32 size)
{
    TextPage page;

    if (!text) {
        return 0;
    }
    TextPage_Init(&page, MEASURE_WIDTH_TILES, MEASURE_HEIGHT_TILES);
    TextPage_SetAdvances(&page, advance, size);
    TextPage_Render(&page, text, NULL, 0, 0, size, Font_SkipGlyph);
    return page.x;
}

// Track the furthest x across lines in the high half and the final y in the low half.
u32 Text_MeasureBounds(const char *text, s32 width, s32 height, s32 advance, s32 line, s32 x, s32 y, s32 size)
{
    TextPage page;

    TextPage_Init(&page, width, height);
    TextPage_SetAdvances(&page, advance, line);
    TextPage_Render(&page, text, NULL, x, y, size, Font_SkipGlyph);
    return page.y | ((u32)gTextState[TEXT_MAX_X] << 16);
}

// Add the last x above the maximum x. Widths over 255 carry into the top byte.
u32 Text_MeasurePackedPen(const char *text, s32 width, s32 height, s32 advance, s32 line, s32 x, s32 y, s32 size)
{
    TextPage page;

    TextPage_Init(&page, width, height);
    TextPage_SetAdvances(&page, advance, line);
    TextPage_Render(&page, text, NULL, x, y, size, Font_SkipGlyph);
    return ((gTextState[TEXT_MAX_X] + (page.x << 8)) << 16) | page.y;
}

s32 Text_MeasureLineIndex(const char *text, s32 width, s32 height, s32 advance, s32 line, s32 x, s32 y, s32 size)
{
    return (u16)Text_MeasureBounds(text, width, height, advance, line, x, y, size) / line;
}

s32 Text_MeasureFixedWidth(const char *text, s32 size, s32 advance)
{
    TextPage page;

    TextPage_Init(&page, MEASURE_WIDTH_TILES, MEASURE_HEIGHT_TILES);
    TextPage_SetAdvances(&page, advance, 0);
    TextPage_Render(&page, text, NULL, 0, 0, size, Font_SkipGlyph);
    return page.x;
}

s32 Text_MeasureWidthWithSpace(const char *text, s32 size, s32 space)
{
    TextPage page;

    TextPage_Init(&page, MEASURE_WIDTH_TILES, MEASURE_HEIGHT_TILES);
    TextPage_SetSpaceAdvance(&page, space);
    TextPage_Render(&page, text, NULL, 0, 0, size, Font_SkipGlyph);
    return page.x;
}

BOOL TextPage_Resume(TextPage *page)
{
    BOOL done = FALSE;

    if (!page->next) {
        return TRUE;
    }
    if (page->resumeCountdown-- == 0) {
        page->resumeCountdown = page->resumeDelay;
        if (page->resumeDraw) {
            page->resumeDraw(page, page->next, page->resumeTiles, page->resumeX, page->y, page->resumeSize);
            page->resumeOffset = page->x - page->resumeX;
            if (!*page->next) {
                page->next = NULL;
                // Only the next call reports completion. mwcc keeps this explicit result across the callback.
                done = FALSE;
            }
        }
    }
    return done;
}

BOOL Text_CannotStartLine(const char *text)
{
    return Text_IsProhibitedLineStart(text);
}
