// Little-endian reads from byte buffers with no alignment requirement.
#pragma thumb on

#include "bytes.h"

u32 Bytes_ReadLE32(const u8 *data) {
    u32 value = data[3];

    value = (value << 8) + data[2];
    value = (value << 8) + data[1];
    return (value << 8) + data[0];
}

u16 Bytes_ReadLE16(const u8 *data) {
    // The explicit widening makes mwcc narrow to 16 bits before the shift.
    u16 high = (u32)data[1];

    return (high << 8) + data[0];
}
