// The mode 5 results screen lists this award separately from collected DP.
#pragma optimize_for_size off

#include "os.h"
#include "ov029/race.h"

extern RaceResult *gRaceScreenResult;
extern char gRaceScreenNumberFormat[];

// Object patterns 0 through 2. Preserve the adjacent fourth word.
s32 gRacePatternAwards[4] = {100, 150, 200, 15};

s32 RaceScreen_GetPatternAward(void) {
    return gRacePatternAwards[gRaceScreenResult->objectPattern];
}

s32 RaceScreen_FormatPatternAward(char *text) {
    s32 award = RaceScreen_GetPatternAward();

    OS_SPrintf(text, gRaceScreenNumberFormat, award);
    return award;
}
