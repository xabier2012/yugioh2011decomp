// Window masks for driver zero's life and effect bars.
#pragma optimize_for_size off

#include "ov029/race.h"
#include "registers.h"

// Round each scaled value before division, including the zero case.
#define GAUGE_VALUE(v) ((v) > 0 ? 0.5f + (v) * 4096 : (v) * 4096 - 0.5f)

static inline u16 GaugeWindow(float value, float maximum)
{
    fx32 current = (fx32)value;
    fx32 limit = (fx32)maximum;
    fx32 ratio = FX_Div(current, limit);
    s32 left = 42 - (FX_Mul(4096 - ratio, 37 * 4096) >> 12);

    return ((left << 8) & 0xFF00) | 42;
}

void Race_UpdateLifeGauge(void)
{
    RaceDriver *driver = gRaceState.context->drivers[0];

    REG_WIN0H = GaugeWindow(GAUGE_VALUE(driver->life), GAUGE_VALUE(driver->maxLife));
    REG_WIN0V = 0x1217;
    REG_WIN1H = GaugeWindow(GAUGE_VALUE(driver->effectTimer), GAUGE_VALUE(driver->maxEffectTimer));
    REG_WIN1V = 0x1B20;
}
