/* SPDX-License-Identifier: CC0-1.0 */
enum service_status { WAITING, UPDATING, UPDATED, UPDATE_FAILED };
void service_screen(void);
void use_uppercase_graphics(void);
void __fastcall__ service_status(unsigned char status);
