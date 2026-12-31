#ifndef OV011_PASSWORD_ACCESS_H
#define OV011_PASSWORD_ACCESS_H

#include "types.h"

typedef struct PasswordState PasswordState;

BOOL Password_IsAvailable(PasswordState *state, s32 cid);
u16 Password_GetPrice(PasswordState *state, s32 cid);

#endif // OV011_PASSWORD_ACCESS_H
