/*
 * WINOLDAP implementation
 *
 * Copyright 2000 Alexandre Julliard
 *
 * This library is free software; you can redistribute it and/or
 * modify it under the terms of the GNU Lesser General Public
 * License as published by the Free Software Foundation; either
 * version 2.1 of the License, or (at your option) any later version.
 *
 * This library is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
 * Lesser General Public License for more details.
 *
 * You should have received a copy of the GNU Lesser General Public
 * License along with this library; if not, write to the Free Software
 * Foundation, Inc., 51 Franklin St, Fifth Floor, Boston, MA 02110-1301, USA
 */

#include <stdarg.h>
#include <stdio.h>

#include "windef.h"
#include "winbase.h"
#include "wownt32.h"
#include "wine/winbase16.h"
#include "wine/server.h"
#include "wine/debug.h"

#ifndef WINE_WINOLDAP_GRABBER_KEY
#define WINE_WINOLDAP_GRABBER_KEY "286grabber"
#endif

WINE_DEFAULT_DEBUG_CHANNEL(module);


/***********************************************************************
 *           wait_input_idle
 *
 * user32.WaitForInputIdle releases the win16 lock, so here is a replacement.
 */
static DWORD wait_input_idle( HANDLE process, DWORD timeout )
{
    DWORD ret;
    HANDLE handles[2];

    handles[0] = process;
    SERVER_START_REQ( get_process_idle_event )
    {
        req->handle = wine_server_obj_handle(process);
        if (!(ret = wine_server_call_err( req ))) handles[1] = wine_server_ptr_handle( reply->event );
    }
    SERVER_END_REQ;
    if (ret) return WAIT_FAILED;  /* error */
    if (!handles[1]) return 0;  /* no event to wait on */

    return WaitForMultipleObjects( 2, handles, FALSE, timeout );
}


static DWORD load_video_grabber( HINSTANCE16 *module )
{
    char name[MAX_PATH];
    HINSTANCE16 loaded;
    DWORD len;

    *module = 0;
    len = GetPrivateProfileStringA( "boot", WINE_WINOLDAP_GRABBER_KEY, "",
                                    name, ARRAY_SIZE(name), "SYSTEM.INI" );
    if (!len)
    {
        WINE_TRACE( "no [boot] %s configured; continuing without a video grabber\n",
                    WINE_WINOLDAP_GRABBER_KEY );
        return ERROR_SUCCESS;
    }

    /* A full buffer cannot tell us that the name is complete. Do not
     * try to load a different file with the truncated name.
     */
    if (len >= ARRAY_SIZE(name) - 1)
    {
        WINE_WARN( "too long: [boot] %s in SYSTEM.INI\n",
                   WINE_WINOLDAP_GRABBER_KEY );
        return ERROR_FILENAME_EXCED_RANGE;
    }

    loaded = LoadLibrary16( name );
    if (loaded < 32)
    {
        WINE_WARN( "unable to load [boot] %s=%s (error %u)\n",
                   WINE_WINOLDAP_GRABBER_KEY, wine_dbgstr_a(name), loaded );
        return loaded ? loaded : ERROR_NOT_ENOUGH_MEMORY;
    }
    *module = loaded;

    WINE_TRACE( "loaded [boot] %s=%s as %04x\n",
                WINE_WINOLDAP_GRABBER_KEY, wine_dbgstr_a(name), *module );
    return ERROR_SUCCESS;
}


/**************************************************************************
 *           WINOLDAP entry point
 */
WORD WINAPI WinMain16( HINSTANCE16 inst, HINSTANCE16 prev, LPSTR cmdline, WORD show )
{
    PROCESS_INFORMATION info;
    STARTUPINFOA startup;
    HINSTANCE16 grabber;
    DWORD count, error, exit_code = 1;

    WINE_TRACE( "%x %x %s %u\n", inst, prev, wine_dbgstr_a(cmdline), show );

    if ((error = load_video_grabber( &grabber )))
    {
        HeapFree( GetProcessHeap(), 0, cmdline );
        ExitThread( error );
    }

    memset( &startup, 0, sizeof(startup) );
    startup.cb = sizeof(startup);

    if (CreateProcessA( NULL, cmdline, NULL, NULL, FALSE,
                        0, NULL, NULL, &startup, &info ))
    {
        /* Give 10 seconds to the app to come up */
        if (wait_input_idle( info.hProcess, 10000 ) == WAIT_FAILED)
            WINE_WARN("WaitForInputIdle failed: Error %ld\n", GetLastError() );
        ReleaseThunkLock( &count );
        WaitForSingleObject( info.hProcess, INFINITE );
        RestoreThunkLock( count );

        GetExitCodeProcess( info.hProcess, &exit_code );
        CloseHandle( info.hThread );
        CloseHandle( info.hProcess );
    }

    if (grabber) FreeLibrary16( grabber );
    HeapFree( GetProcessHeap(), 0, cmdline );
    ExitThread( exit_code );
}
