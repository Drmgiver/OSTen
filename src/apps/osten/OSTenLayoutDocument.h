/* SPDX-License-Identifier: MIT */
#ifndef OSTEN_LAYOUT_DOCUMENT_H
#define OSTEN_LAYOUT_DOCUMENT_H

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
