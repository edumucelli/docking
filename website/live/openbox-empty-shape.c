#include <dlfcn.h>
#include <X11/extensions/shape.h>

void XShapeCombineRectangles(Display *display, Window window, int kind, int x, int y,
                             XRectangle *rectangles, int count, int operation, int order)
{
    /* Openbox adds empty decoration bounds for the undecorated dock. */
    if (kind == ShapeBounding && count == 0 && operation == ShapeUnion)
        return;

    static void (*combine)(Display *, Window, int, int, int, XRectangle *, int, int, int);
    if (!combine)
        combine = dlsym(RTLD_NEXT, "XShapeCombineRectangles");
    combine(display, window, kind, x, y, rectangles, count, operation, order);
}
