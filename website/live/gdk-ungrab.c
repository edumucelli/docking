#define _GNU_SOURCE
#include <X11/Xlib.h>
#include <dlfcn.h>
#include <stdint.h>
#include <string.h>

static int (*ungrab_server)(Display *);
static int (*sync_display)(Display *, Bool);
static _Thread_local Display *ungrabbed_display;
static _Thread_local unsigned long ungrab_serial;

__attribute__((constructor)) static void load_xlib(void)
{
    ungrab_server = dlsym(RTLD_NEXT, "XUngrabServer");
    sync_display = dlsym(RTLD_NEXT, "XSync");
}

int XUngrabServer(Display *display)
{
    ungrab_serial = XNextRequest(display);
    ungrabbed_display = XLastKnownRequestProcessed(display) == ungrab_serial - 1
        ? display : NULL;
    return ungrab_server(display);
}

static Bool gdk_error_trap(const void *caller)
{
    Dl_info library;
    // The build script checks the exact libgdk binary containing this call site.
    return dladdr(caller, &library) &&
        strstr(library.dli_fname, "libgdk-3.so.0") &&
        (uintptr_t)caller - (uintptr_t)library.dli_fbase == 0x9470c;
}

int XSync(Display *display, Bool discard)
{
    if (display == ungrabbed_display) {
        ungrabbed_display = NULL;
        // GTK has the earlier replies, and UngrabServer can report no protocol errors.
        if (!discard && XNextRequest(display) == ungrab_serial + 1 &&
            XLastKnownRequestProcessed(display) == ungrab_serial - 1 &&
            gdk_error_trap(__builtin_extract_return_addr(__builtin_return_address(0))))
            return XFlush(display);
    }
    return sync_display(display, discard);
}
