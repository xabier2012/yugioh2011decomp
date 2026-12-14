// The card database (include/card.h), part 5 of 5: texts. Copying, appending and filling in "%s"
// and "%d" in texts given as text ids or strings, the text overlay 3 composes from tokens, the
// names of races, attributes, types and icons (dialog texts 500-579), and the fields of a
// card's CARD_Prop.bin record. See card_load.c for why the file is split: the dialog text
// reader in front of this part (0x0202a7c4) does not match yet.
#pragma thumb on

#include "card.h"
#include "string.h"

extern const char data_020ab840[]; // "\n"
extern const char data_020ab844[]; // ""

// A large struct of overlay 3 (0x0229ac94, purpose open), of which this file reads only the
// list of tokens that make up a composed text (Text_Get). dsd cut it into several symbols: the
// count is reached through data_ov003_0229dd94 (+0x3100) and overlay 3 reaches the tokens
// through data_ov003_0229ddd0 (+0x313C).
typedef struct {
    /* 0x0000 */ u8 unk_0000[0x3138];
    /* 0x3138 */ s32 textTokenCount;
    /* 0x313C */ u32 textTokens[1]; // how many is not known yet
} UnkStruct_ov003_0229ac94;

extern UnkStruct_ov003_0229ac94 data_ov003_0229ac94;

// A token: the kind in bits 28-31, a value in bits 0-27.
#define TEXT_TOKEN_KIND(token) ((token) >> 28)
#define TEXT_TOKEN_VALUE(token) ((token) & 0x0FFFFFFF)

enum TextTokenKind {
    TEXT_TOKEN_NONE,
    TEXT_TOKEN_DLG,       // append dialog text `value`
    TEXT_TOKEN_NEWLINE,   // append "\n"
    TEXT_TOKEN_FORMAT,    // the text so far goes into the "%s" of dialog text `value`
    TEXT_TOKEN_INSERT,    // dialog text `value`, without its codes, goes into the "%s" so far
    TEXT_TOKEN_CARD_NAME, // the name of card `value` goes into the "%s" so far
    TEXT_TOKEN_RACE,      // the name of race `value`, the same way
    TEXT_TOKEN_ATTRIBUTE, // the name of attribute `value`, the same way
    TEXT_TOKEN_NUMBER,    // `value` goes into the "%d" so far
};

// The composed text.
extern char sComposedText[TEXT_BUFFER_SIZE];

// A dialog text from the ones Card_LoadDialogTexts loaded: `index` counts from CARD_DLG_FIRST.
// A macro: written as a static inline function, mwcc calls it instead of inlining it.
#define DIALOG_TEXT(index) \
    (sCardDb.files->dlgText + sCardDb.files->dlgIndex[index] - sCardDb.files->dlgIndex[0])

// The text functions below take either a text or a text id (TEXT_IS_ID), which they look up
// with Text_Get.
void Text_Copy(char *dest, const char *src) {
    if (TEXT_IS_ID(src)) {
        src = Text_Get((s32)src);
    }
    strcpy(dest, src);
}

void Text_Append(char *dest, const char *src) {
    if (TEXT_IS_ID(src)) {
        src = Text_Get((s32)src);
    }
    strcat(dest, src);
}

// Copies `format` to `dest` with its first "%s" replaced by `arg`.
void Text_FormatString(char *dest, const char *format, const char *arg) {
    *dest = '\0';
    if (TEXT_IS_ID(format)) {
        format = Text_Get((s32)format);
    }
    if (TEXT_IS_ID(arg)) {
        arg = Text_Get((s32)arg);
    }
    if (format == NULL) {
        return;
    }
    while (format[0] != '\0') {
        if (format[0] == '%' && format[1] == 's') {
            *dest = '\0';
            Text_Append(dest, arg);
            Text_Append(dest, format + 2);
            return;
        }
        *dest++ = *format++;
    }
    *dest = '\0';
}

// Copies `format` to `dest` with its first "%d" replaced by `value` (not negative).
void Text_FormatNumber(char *dest, const char *format, s32 value) {
    char digits[16];
    s32 i;

    *dest = '\0';
    if (TEXT_IS_ID(format)) {
        format = Text_Get((s32)format);
    }
    while (format[0] != '\0') {
        if (format[0] == '%' && format[1] == 'd') {
            *dest = '\0';
            i = sizeof(digits);
            digits[--i] = '\0';
            do {
                digits[--i] = value % 10 + '0';
                value /= 10;
            } while (value != 0);
            Text_Append(dest, &digits[i]);
            Text_Append(dest, format + 2);
            return;
        }
        *dest++ = *format++;
    }
    *dest = '\0';
}

// Copies `src` to `dest` without its codes, "@" followed by a digit.
void Text_StripCodes(char *dest, const char *src) {
    *dest = '\0';
    if (TEXT_IS_ID(src)) {
        src = Text_Get((s32)src);
    }
    if (src == NULL) {
        return;
    }
    while (src[0] != '\0') {
        if (src[0] == '@' && src[1] >= '0' && src[1] <= '9') {
            src += 2;
        } else {
            *dest++ = *src++;
        }
    }
    *dest = '\0';
}

// Text `id` of DLG_Text_#.bin, or, for TEXT_ID_COMPOSED, the text that overlay 3 has put
// together as a list of tokens.
const char *Text_Get(s32 id) {
    char format[TEXT_BUFFER_SIZE];
    char copy[TEXT_BUFFER_SIZE];
    char stripped[TEXT_BUFFER_SIZE];
    char name[TEXT_BUFFER_SIZE];
    char race[TEXT_BUFFER_SIZE];
    char attribute[TEXT_BUFFER_SIZE];
    char number[TEXT_BUFFER_SIZE];
    s32 i;
    u32 token;

    if (id == TEXT_ID_COMPOSED) {
        sComposedText[0] = '\0';
        for (i = 0; i < data_ov003_0229ac94.textTokenCount; i++) {
            token = data_ov003_0229ac94.textTokens[i];
            switch (TEXT_TOKEN_KIND(token)) {
            case TEXT_TOKEN_DLG:
                Text_Append(sComposedText, Text_ReadDialog(TEXT_TOKEN_VALUE(token)));
                break;
            case TEXT_TOKEN_NEWLINE:
                Text_Append(sComposedText, data_020ab840);
                break;
            case TEXT_TOKEN_FORMAT:
                Text_FormatString(format, sComposedText, Text_ReadDialog(TEXT_TOKEN_VALUE(token)));
                Text_Copy(sComposedText, format);
                break;
            case TEXT_TOKEN_INSERT:
                // The original reads the token again here, after the copy.
                Text_Copy(copy, sComposedText);
                Text_StripCodes(stripped,
                                Text_ReadDialog(TEXT_TOKEN_VALUE(data_ov003_0229ac94.textTokens[i])));
                Text_FormatString(sComposedText, copy, stripped);
                break;
            case TEXT_TOKEN_CARD_NAME:
                Text_FormatString(name, sComposedText, Card_GetName(TEXT_TOKEN_VALUE(token)));
                Text_Copy(sComposedText, name);
                break;
            case TEXT_TOKEN_RACE:
                Text_FormatString(race, sComposedText, Card_GetRaceText(TEXT_TOKEN_VALUE(token)));
                Text_Copy(sComposedText, race);
                break;
            case TEXT_TOKEN_ATTRIBUTE:
                Text_FormatString(attribute, sComposedText,
                                  Card_GetAttributeText(TEXT_TOKEN_VALUE(token)));
                Text_Copy(sComposedText, attribute);
                break;
            case TEXT_TOKEN_NUMBER:
                Text_FormatNumber(number, sComposedText, TEXT_TOKEN_VALUE(token));
                Text_Copy(sComposedText, number);
                break;
            }
        }
        return sComposedText;
    }
    return Text_ReadDialog(id);
}

// sCardTextBuffer and its size, for overlay 3.
char *Text_GetBuffer(void) {
    return sCardTextBuffer.text;
}

s32 Text_GetBufferSize(void) {
    return sizeof(sCardTextBuffer.text);
}

// The name of a race (from the dialog texts loaded by Card_LoadDialogTexts).
const char *Card_GetRaceText(s32 race) {
    if (race == CARD_RACE_NONE) {
        return data_020ab844;
    }
    return DIALOG_TEXT(CARD_DLG_RACE + race);
}

// The text of a type ("/Effect", "/Synchro", ...); the tuners share one, and the types between
// the token and the tuners show as effect monsters.
const char *Card_GetTypeText(s32 type) {
    if (type == CARD_TYPE_NORMAL) {
        return data_020ab844;
    }
    switch (type) {
    case CARD_TYPE_TUNER:
        type = CARD_TYPE_TEXT_TUNER;
        break;
    case CARD_TYPE_TUNER_EFFECT:
        type = CARD_TYPE_TEXT_TUNER;
        break;
    case CARD_TYPE_SYNCHRO:
        type = CARD_TYPE_TEXT_SYNCHRO;
        break;
    case CARD_TYPE_SYNCHRO_EFFECT:
        type = CARD_TYPE_TEXT_SYNCHRO_EFFECT;
        break;
    case CARD_TYPE_SYNCHRO_TUNER:
        type = CARD_TYPE_TEXT_SYNCHRO_TUNER;
        break;
    case CARD_TYPE_DARK_TUNER:
        type = CARD_TYPE_TEXT_DARK_TUNER;
        break;
    case CARD_TYPE_DARK_SYNCHRO:
        type = CARD_TYPE_TEXT_DARK_SYNCHRO;
        break;
    default:
        if (type > CARD_TYPE_TOKEN) {
            type = CARD_TYPE_EFFECT;
        }
        break;
    }
    return DIALOG_TEXT(CARD_DLG_TYPE + type);
}

const char *Card_GetAttributeText(s32 attribute) {
    if (attribute == CARD_ATTRIBUTE_NONE) {
        return data_020ab844;
    }
    return DIALOG_TEXT(CARD_DLG_ATTRIBUTE + attribute);
}

const char *Card_GetIconText(s32 icon) {
    if (icon == CARD_ICON_NONE) {
        return data_020ab844;
    }
    return DIALOG_TEXT(CARD_DLG_ICON + icon);
}

// The fields of a card's CARD_Prop.bin record.
s32 Card_GetRace(s32 cid) {
    return Card_GetProp(cid)->race;
}

s32 Card_GetAttribute(s32 cid) {
    return Card_GetProp(cid)->attribute;
}

s32 Card_GetLevel(s32 cid) {
    return Card_GetProp(cid)->level;
}

s32 Card_GetIcon(s32 cid) {
    return Card_GetProp(cid)->icon;
}

s32 Card_GetType(s32 cid) {
    return Card_GetProp(cid)->type;
}

// ATK and DEF; "?" is 0 here and CARD_STAT_UNKNOWN_SHOWN in the two after.
s32 Card_GetAtk(s32 cid) {
    u32 atk = Card_GetProp(cid)->atk;

    if (atk == CARD_STAT_UNKNOWN) {
        return 0;
    }
    return atk * 10;
}

s32 Card_GetDef(s32 cid) {
    u32 def = Card_GetProp(cid)->def;

    if (def == CARD_STAT_UNKNOWN) {
        return 0;
    }
    return def * 10;
}

s32 Card_GetShownAtk(s32 cid) {
    u32 atk = Card_GetProp(cid)->atk;

    if (atk == CARD_STAT_UNKNOWN) {
        return CARD_STAT_UNKNOWN_SHOWN;
    }
    return atk * 10;
}

s32 Card_GetShownDef(s32 cid) {
    u32 def = Card_GetProp(cid)->def;

    if (def == CARD_STAT_UNKNOWN) {
        return CARD_STAT_UNKNOWN_SHOWN;
    }
    return def * 10;
}
