/* SPDX-License-Identifier: MIT */
#ifndef OSTEN_LAYOUT_DOCUMENT_H
#define OSTEN_LAYOUT_DOCUMENT_H

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <map>
#include <set>
#include <string>

inline bool
OSTenLayoutIdentifier(const std::string& value)
{
    return !value.empty() && value.size() <= 128
        && value.find_first_not_of(
            "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
            "0123456789._-") == std::string::npos;
}

inline bool
OSTenParseLayoutFrame(const std::string& value, float& l, float& t,
    float& r, float& b)
{
    char tail;
    return sscanf(value.c_str(), "%f,%f,%f,%f%c", &l, &t, &r, &b, &tail) == 4
        && std::isfinite(l) && std::isfinite(t) && std::isfinite(r)
        && std::isfinite(b) && r > l && b > t;
}

// Shared stock/custom Finder icon-label baseline. The same value drives
// the text, rename hit range, and editor placement.
inline float
OSTenIconLabelBaseline(float top, float height, float requested,
    float hitBelow, float labelBelow, float editorBelow)
{
    return top + std::min(requested, std::max(0.0f,
        height - std::max(hitBelow, std::max(labelBelow, editorBelow))));
}

// Clamp a local drawing coordinate to its own hit area or row.
inline float
OSTenClampLocalCoordinate(float value, float extent)
{
    if (!std::isfinite(value) || !std::isfinite(extent) || extent <= 0)
        return 0;
    return std::max(0.0f, std::min(value, extent));
}

// Map the owner's logical fallback icon geometry to its current artwork
// bounds. Clamp to prevent malformed/custom coordinates from painting
// outside that artwork; the default extent gives an exact 1:1 mapping.
inline float
OSTenIconPartCoordinate(float logical, float referenceExtent, float extent)
{
    if (!std::isfinite(logical) || !std::isfinite(referenceExtent)
        || !std::isfinite(extent) || referenceExtent <= 0 || extent <= 0)
        return 0;
    return std::max(0.0f, std::min(referenceExtent, logical))
        * (extent / referenceExtent);
}

// A bounded relative fill rectangle for System's About memory meters.
// Preserve the original physical-meter inclusive endpoint and the app
// row's exclusive-style endpoint, including its minimum visible pixel.
struct OSTenMeterFill {
    float left, top, right, bottom;
};

inline bool
OSTenMemoryMeterFill(float width, float height, float insetX, float insetY,
    float fraction, float minimum, bool appRow, OSTenMeterFill& result)
{
    if (!std::isfinite(width) || !std::isfinite(height)
        || !std::isfinite(insetX) || !std::isfinite(insetY)
        || !std::isfinite(fraction) || !std::isfinite(minimum)
        || width < 2 || height < 2 || (appRow && fraction <= 0))
        return false;
    insetX = std::max(1.0f, std::min(width / 2, insetX));
    insetY = std::max(1.0f, std::min(height / 2, insetY));
    fraction = std::max(0.0f, std::min(1.0f, fraction));
    const float extent = width - 2 * insetX;
    const float span = std::max(std::max(0.0f, minimum - 1),
        fraction * extent - (appRow ? 1.0f : 0.0f));
    result = {insetX, insetY, insetX + std::min(extent, span), height - insetY};
    return true;
}

// A presentation-only transform. Compute in double precision because an
// owner can have large or negative resource coordinates. Do not modify
// the original logical geometry merely to fit it on screen.
struct OSTenLayoutViewport {
    double scale;
    double x;
    double y;

    double ScreenX(double logical) const { return x + logical * scale; }
    double ScreenY(double logical) const { return y + logical * scale; }
    double LogicalDelta(double pixels) const { return pixels / scale; }
};

inline bool
OSTenFitLayoutViewport(double left, double top, double right, double bottom,
    double width, double height, double marginX, double marginY,
    OSTenLayoutViewport& result)
{
    if (!std::isfinite(left) || !std::isfinite(top)
        || !std::isfinite(right) || !std::isfinite(bottom)
        || !std::isfinite(width) || !std::isfinite(height)
        || !std::isfinite(marginX) || !std::isfinite(marginY)
        || right <= left || bottom <= top || marginX < 0 || marginY < 0
        || width <= 2 * marginX || height <= 2 * marginY)
        return false;
    const double spanX = right - left;
    const double spanY = bottom - top;
    if (!std::isfinite(spanX) || !std::isfinite(spanY)) return false;
    const double scale = std::min(1.0, std::min(
        (width - 2 * marginX) / spanX,
        (height - 2 * marginY) / spanY));
    if (!std::isfinite(scale) || scale <= 0) return false;
    const OSTenLayoutViewport candidate = {scale,
        marginX - left * scale, marginY - top * scale};
    if (!std::isfinite(candidate.x) || !std::isfinite(candidate.y)) return false;
    result = candidate;
    return true;
}

// Preserve the generic inspector's historical minimum logical view and
// asymmetric logical origin. Only the presentation is fitted.
inline bool
OSTenFitRectanglePreview(double left, double top, double right, double bottom,
    double width, double height, double marginX, double marginY,
    double minimumWidth, double minimumHeight, OSTenLayoutViewport& result)
{
    if (!std::isfinite(left) || !std::isfinite(top) || !std::isfinite(right)
        || !std::isfinite(bottom) || !std::isfinite(minimumWidth)
        || !std::isfinite(minimumHeight) || right <= left || bottom <= top
        || minimumWidth <= 0 || minimumHeight <= 0)
        return false;
    const double minX = std::min(0.0, left);
    const double minY = std::min(0.0, top);
    const double extentX = std::max(minimumWidth,
        std::max(right, right - left) - minX);
    const double extentY = std::max(minimumHeight,
        std::max(bottom, bottom - top) - minY);
    return OSTenFitLayoutViewport(minX, minY, minX + extentX,
        minY + extentY, width, height, marginX, marginY, result);
}

// A translated manifest frame must still fit the supported coordinate
// range. Clamp the displacement, not its edges, to preserve dimensions.
inline double
OSTenBoundedLayoutOffset(double first, double last, double requested)
{
    if (!std::isfinite(first) || !std::isfinite(last)
        || !std::isfinite(requested) || first < -8192 || last > 8192
        || last <= first)
        return 0;
    return std::max(-8192 - first, std::min(8192 - last, requested));
}

// Multiple controls may intentionally alias one resource. Only changed
// values are staged; two contradictory changes to the same key must not
// depend on iteration order. The caller may reload and make one edit.
inline bool
OSTenStageLayoutEdit(const std::map<std::string, std::string>& original,
    std::map<std::string, std::string>& edits, const std::string& key,
    const std::string& value)
{
    const auto old = original.find(key);
    if (old != original.end() ? old->second == value : value.empty())
        return true;
    const auto existing = edits.find(key);
    if (existing != edits.end()) return existing->second == value;
    edits.emplace(key, value);
    return true;
}

// The visual editor must never silently omit an invalid resource and then
// publish a shorter control list. The ordinary property editor remains
// available to repair the original fields.
inline bool
OSTenValidateLayoutDocument(const std::map<std::string, std::string>& fields,
    const std::string& orderKey)
{
    const std::string suffix = ".controls";
    if (orderKey.size() <= suffix.size()
        || orderKey.compare(orderKey.size() - suffix.size(), suffix.size(),
            suffix) != 0)
        return false;
    const auto order = fields.find(orderKey);
    if (order == fields.end()) return false;
    const std::string prefix = orderKey.substr(0, orderKey.size() - suffix.size());
    const auto get = [&](const std::string& key) -> std::string {
        const auto found = fields.find(key);
        return found == fields.end() ? "" : found->second;
    };
    const auto validFrame = [&](const std::string& key) {
        float l, t, r, b;
        return OSTenParseLayoutFrame(get(key), l, t, r, b);
    };
    std::string windowKey = get(prefix + ".window_frame_key");
    if (windowKey.empty()) {
        if (fields.count(prefix + ".frame")) windowKey = prefix + ".frame";
        else if (fields.count(prefix + ".window")) windowKey = prefix + ".window";
    }
    if (!windowKey.empty() && !validFrame(windowKey)) return false;
    if (order->second.empty()) return true; // Intentional empty layout.
    std::set<std::string> ids;
    size_t start = 0;
    while (start <= order->second.size()) {
        const size_t end = order->second.find(',', start);
        const std::string id = order->second.substr(start, end == std::string::npos
            ? end : end - start);
        if (!OSTenLayoutIdentifier(id) || !ids.insert(id).second) return false;
        const std::string base = prefix + ".control." + id + ".";
        std::string frameKey = get(base + "frame_key");
        if (frameKey.empty()) frameKey = base + "frame";
        const std::string type = get(base + "type");
        const std::string action = get(base + "action");
        if (!validFrame(frameKey) || !OSTenLayoutIdentifier(type)
            || (!action.empty() && !OSTenLayoutIdentifier(action)))
            return false;
        if (end == std::string::npos) break;
        start = end + 1;
    }
    return true;
}

#endif
