#define _GNU_SOURCE
#include <dlfcn.h>

typedef struct {
    char *title;
    int event_mask, x, y, width, height, window_class;
    void *visual;
    int window_type;
    void *cursor;
    char *wmclass_name, *wmclass_class;
    int override_redirect;
    int type_hint;
} GdkWindowAttr;

enum { INPUT_ONLY = 1, WINDOW_TEMP = 3, GRAB_ATTRIBUTES = (1 << 2) | (1 << 3) | (1 << 7) };
static _Thread_local int clock_popup;
static _Thread_local void *borrowed, *borrowed_parent;
static _Thread_local void *available, *available_parent;
static void (*destroy_window)(void *);
static void (*hide_window)(void *);
static int (*is_destroyed)(void *);

void docking_clock_menu_transfer(int enabled)
{
    clock_popup = enabled;
}

void *gdk_window_new(void *parent, GdkWindowAttr *attrs, int mask)
{
    static void *(*real)(void *, GdkWindowAttr *, int);
    if (!real)
        real = dlsym(RTLD_NEXT, "gdk_window_new");
    if (!clock_popup || borrowed || !parent || !attrs || mask != GRAB_ATTRIBUTES ||
        attrs->event_mask != 0 || attrs->window_class != INPUT_ONLY ||
        attrs->window_type != WINDOW_TEMP || !attrs->override_redirect ||
        attrs->x != -100 || attrs->y != -100 || attrs->width != 10 || attrs->height != 10)
        return real(parent, attrs, mask);

    if (!is_destroyed) {
        is_destroyed = dlsym(RTLD_NEXT, "gdk_window_is_destroyed");
        hide_window = dlsym(RTLD_NEXT, "gdk_window_hide");
        if (!destroy_window)
            destroy_window = dlsym(RTLD_NEXT, "gdk_window_destroy");
    }
    if (available && available_parent == parent && !is_destroyed(available))
        borrowed = available;
    else {
        if (available)
            destroy_window(available);
        borrowed = real(parent, attrs, mask);
    }
    available = available_parent = 0;
    borrowed_parent = borrowed ? parent : 0;
    return borrowed;
}

void gdk_window_destroy(void *window)
{
    if (!destroy_window)
        destroy_window = dlsym(RTLD_NEXT, "gdk_window_destroy");
    if (window && window == borrowed) {
        void *parent = borrowed_parent;
        borrowed = borrowed_parent = 0;
        if (!available && !is_destroyed(window)) {
            // Keep the window's reference and let GDK unmap it and release its grabs.
            hide_window(window);
            available = window;
            available_parent = parent;
            return;
        }
    }
    destroy_window(window);
}
