#pragma once

#include "art.hpp"
#include "release.hpp"

namespace release {
inline void add(Digest& digest, cairo_surface_t* image) {
    using namespace chops::corner;
    const auto* data = cairo_image_surface_get_data(image);
    check(cairo_image_surface_get_stride(image) == width * 4, "wrong room stride");
#if G_BYTE_ORDER == G_LITTLE_ENDIAN
    digest.bytes(data, width * height * 4);
#else
    for (int i = 0; i < width * height * 4; i += 4) {
        guint32 pixel;
        std::memcpy(&pixel, data + i, sizeof pixel);
        pixel = GUINT32_TO_LE(pixel);
        digest.bytes(&pixel, sizeof pixel);
    }
#endif
}

} // namespace release
