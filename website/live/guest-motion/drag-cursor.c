/* Measure presentation of a real GTK drag through the XInput pointer cursor. */
typedef struct _XDisplay Display;
typedef unsigned long XID;

typedef struct {
    int deviceid;
    int mask_len;
    unsigned char *mask;
} XIEventMask;
typedef int (*GrabDevice)(Display *, int, XID, unsigned long, XID, int, int, int, XIEventMask *);
typedef int (*UngrabDevice)(Display *, int, unsigned long);

extern void *dlsym(void *, const char *);

enum { MASK_CAPACITY = 32 };
static GrabDevice grab_device;
static UngrabDevice ungrab_device;
static struct {
    Display *display;
    int device;
    XID window;
    int mode;
    int paired_mode;
    int owner_events;
    int mask_device;
    int mask_length;
    unsigned char mask[MASK_CAPACITY];
} last;
static struct {
    Display *display;
    int device;
    XID window;
    XID cursor;
} replacement;

int XIGrabDevice(Display *display, int device, XID window, unsigned long time,
                 XID cursor, int mode, int paired_mode, int owner_events, XIEventMask *mask)
{
    if (!grab_device)
        grab_device = (GrabDevice)dlsym((void *)-1L, "XIGrabDevice");
    if (replacement.cursor && replacement.display == display &&
        replacement.device == device && replacement.window == window)
        cursor = replacement.cursor;
    int status = grab_device(display, device, window, time, cursor, mode, paired_mode, owner_events, mask);
    if (!status) {
        last.display = 0;
        if (mask && mask->mask_len >= 0 && mask->mask_len <= MASK_CAPACITY) {
            last.display = display;
            last.device = device;
            last.window = window;
            last.mode = mode;
            last.paired_mode = paired_mode;
            last.owner_events = owner_events;
            last.mask_device = mask->deviceid;
            last.mask_length = mask->mask_len;
            for (int i = 0; i < mask->mask_len; ++i)
                last.mask[i] = mask->mask[i];
        }
    }
    return status;
}

int XIUngrabDevice(Display *display, int device, unsigned long time)
{
    if (replacement.display == display && replacement.device == device)
        replacement.cursor = 0;
    if (last.display == display && last.device == device)
        last.display = 0;
    if (!ungrab_device)
        ungrab_device = (UngrabDevice)dlsym((void *)-1L, "XIUngrabDevice");
    return ungrab_device(display, device, time);
}

int docking_use_drag_cursor(int device, XID window, XID cursor)
{
    if (!last.display || device != last.device || window != last.window || !cursor)
        return -1;
    XIEventMask mask = {last.mask_device, last.mask_length, last.mask};
    int status = grab_device(last.display, device, window, 0, cursor,
                             last.mode, last.paired_mode, last.owner_events, &mask);
    if (!status) {
        replacement.display = last.display;
        replacement.device = device;
        replacement.window = window;
        replacement.cursor = cursor;
    }
    return status;
}

void docking_clear_drag_cursor(void)
{
    replacement.cursor = 0;
}

typedef struct {
    short x, y;
    unsigned short width, height, xhot, yhot;
    unsigned long serial;
    const unsigned long *pixels;
} CursorImage;

int docking_copy_drag_pointer(int device, XID window, unsigned int *dimensions,
                              unsigned int *pixels, unsigned int capacity)
{
    if (!last.display || device != last.device || window != last.window)
        return 0;
    CursorImage *(*get_cursor)(Display *) = dlsym((void *)-1L, "XFixesGetCursorImage");
    int (*free_cursor)(void *) = dlsym((void *)-1L, "XFree");
    if (!get_cursor || !free_cursor)
        return 0;
    CursorImage *image = get_cursor(last.display);
    if (!image)
        return 0;
    unsigned int count = (unsigned int)image->width * image->height;
    if (!count || count > capacity)
        count = 0;
    else {
        dimensions[0] = image->width;
        dimensions[1] = image->height;
        dimensions[2] = image->xhot;
        dimensions[3] = image->yhot;
        for (unsigned int i = 0; i < count; ++i)
            pixels[i] = (unsigned int)image->pixels[i];
    }
    free_cursor(image);
    return count;
}
