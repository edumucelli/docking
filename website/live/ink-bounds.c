#include <stdint.h>

/* Right and bottom are exclusive. A fully transparent surface has empty bounds. */
void ink_bounds(const uint32_t *pixels, int stride, int width, int height, int bounds[4])
{
    int left = width, top = height, right = 0, bottom = 0;
    for (int y = 0; y < height; y++) {
        const uint32_t *row = pixels + y * stride;
        int first = 0;
        while (first < width && (row[first] >> 24) == 0)
            first++;
        if (first == width)
            continue;
        int last = width - 1;
        while (last > first && (row[last] >> 24) == 0)
            last--;
        if (first < left)
            left = first;
        if (last + 1 > right)
            right = last + 1;
        if (y < top)
            top = y;
        bottom = y + 1;
    }
    bounds[0] = bottom ? left : 0;
    bounds[1] = bottom ? top : 0;
    bounds[2] = right;
    bounds[3] = bottom;
}
