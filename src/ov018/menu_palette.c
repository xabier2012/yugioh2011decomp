// Palette animation for the main menu dialog.
#pragma optimize_for_size off

#include "ov018/menu_dialog.h"

#include "registers.h"
#include "variables.h"

#define BUTTON_PERIOD     32
#define BUTTON_HALF       (BUTTON_PERIOD / 2)
#define BUTTON_COLOR_1    0x3DE0
#define BUTTON_COLOR_15   0x7FE0
#define CHANNEL_MAX       31
#define SAVE_PULSE_PERIOD 64
#define SAVE_PULSE_HALF   (SAVE_PULSE_PERIOD / 2)
#define SAVE_PULSE_SHIFT  1
#define SUB_OBJ_PALETTE   ((u16 *)SUB_PALETTE + 256)

static inline u16 PackColor(u16 red, u16 green, u16 blue)
{
    if (red > CHANNEL_MAX) {
        red = CHANNEL_MAX;
    }
    if (green > CHANNEL_MAX) {
        green = CHANNEL_MAX;
    }
    if (blue > CHANNEL_MAX) {
        blue = CHANNEL_MAX;
    }
    return red | (green << 5) | (blue << 10);
}

static inline u16 ButtonChannel(s32 channel, s32 tick)
{
    return channel + (CHANNEL_MAX - channel) * tick / BUTTON_HALF;
}

void MainMenuDialog_UpdateButtonPalette(MainMenuDialog *dialog, s32 palette, BOOL closing)
{
    s32 tick = gGameState.unk_38 & (BUTTON_PERIOD - 1);
    u16 indices[2] = { 1, 15 };
    s32 i;

    for (i = 0; i < 2; i++) {
        s32 color = i == 0 ? BUTTON_COLOR_1 : BUTTON_COLOR_15;
        u16 *dest = SUB_OBJ_PALETTE + palette * 16 + indices[i];
        u16 red;
        u16 green;
        u16 blue;

        if (closing) {
            *dest = color;
            continue;
        }

        if (tick < BUTTON_HALF) {
            red = ButtonChannel(color & CHANNEL_MAX, tick);
            green = ButtonChannel((color >> 5) & CHANNEL_MAX, tick);
            blue = ButtonChannel((color >> 10) & CHANNEL_MAX, tick);
        } else {
            red = ButtonChannel(color & CHANNEL_MAX, BUTTON_PERIOD - tick);
            green = ButtonChannel((color >> 5) & CHANNEL_MAX, BUTTON_PERIOD - tick);
            blue = ButtonChannel((color >> 10) & CHANNEL_MAX, BUTTON_PERIOD - tick);
        }

        *dest = PackColor(red, green, blue);
    }
}

// Round the distance to white before scaling it by the current phase.
static inline u16 PulseChannel(s32 channel, s32 tick)
{
    return channel + tick * ((CHANNEL_MAX - channel) >> SAVE_PULSE_SHIFT) / SAVE_PULSE_HALF;
}

void MainMenuDialog_PulseColor(MainMenuDialog *dialog, u16 *dest, const u16 *color)
{
    s32 tick = ++dialog->pulseTick & (SAVE_PULSE_PERIOD - 1);
    u16 red;
    u16 green;
    u16 blue;

    if (tick < SAVE_PULSE_HALF) {
        red = PulseChannel(*color & CHANNEL_MAX, tick);
        green = PulseChannel((*color >> 5) & CHANNEL_MAX, tick);
        blue = PulseChannel((*color >> 10) & CHANNEL_MAX, tick);
    } else {
        red = PulseChannel(*color & CHANNEL_MAX, SAVE_PULSE_PERIOD - tick);
        green = PulseChannel((*color >> 5) & CHANNEL_MAX, SAVE_PULSE_PERIOD - tick);
        blue = PulseChannel((*color >> 10) & CHANNEL_MAX, SAVE_PULSE_PERIOD - tick);
    }

    *dest = PackColor(red, green, blue);
}
