// Parameters advertised by the local ad-hoc parent.
#pragma thumb on

#include "link_adhoc.h"
#include "mi.h"
#include "os.h"

#define LINK_AD_HOC_GROUP        0x1540
#define LINK_AD_HOC_MAX_CHILDREN 3
#define LINK_AD_HOC_INTERVAL     200

static u16 sLinkAdHocParentData[LINK_AD_HOC_DATA_SIZE / sizeof(u16)];
static LinkAdHocParentParams sLinkAdHocParentParams = {
    sLinkAdHocParentData,
    0,
    0,
    LINK_AD_HOC_GROUP,
    0,
    1,
    LINK_AD_HOC_MAX_CHILDREN,
    { 0 },
    LINK_AD_HOC_INTERVAL,
    { 0 },
    0,
    LINK_AD_HOC_PAYLOAD_SIZE,
    LINK_AD_HOC_PAYLOAD_SIZE,
};

LinkAdHocParentParams *Link_GetAdHocParentParams(void)
{
    return &sLinkAdHocParentParams;
}

// A null pointer clears the whole buffer. Shorter updates leave its tail intact.
void Link_SetAdHocParentData(const void *data, u32 size)
{
    if (data != NULL) {
        if (size > sizeof(sLinkAdHocParentData)) {
            OS_Terminate();
        }
        MIi_CpuCopy16(data, sLinkAdHocParentData, size);
    } else {
        MIi_CpuClear16(0, sLinkAdHocParentData, sizeof(sLinkAdHocParentData));
        size = 0;
    }
    sLinkAdHocParentParams.data = sLinkAdHocParentData;
    sLinkAdHocParentParams.size = size;
}
