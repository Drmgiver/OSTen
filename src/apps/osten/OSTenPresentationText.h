/* SPDX-License-Identifier: MIT */
#ifndef OSTEN_PRESENTATION_TEXT_H
#define OSTEN_PRESENTATION_TEXT_H

#include <map>
#include <string>

// Expand literal named display tokens in a single pass. Neither the
// owner-editable template nor inserted labels become a printf format
// or a second template. Unknown tokens and ordinary punctuation remain
// literal. Fail without returning a partial result on excessive output.
inline bool
OSTenRenderPresentationText(const std::string& pattern,
    const std::map<std::string, std::string>& tokens, std::string& result)
{
    const size_t maxBytes = 4096;
    std::string rendered;
    for (size_t at = 0; at < pattern.size();) {
        size_t end = pattern[at] == '{' ? pattern.find('}', at + 1)
            : std::string::npos;
        const auto token = end == std::string::npos ? tokens.end()
            : tokens.find(pattern.substr(at + 1, end - at - 1));
        if (token != tokens.end()) {
            if (token->second.size() > maxBytes - rendered.size())
                return false;
            rendered += token->second;
            at = end + 1;
        } else {
            if (rendered.size() == maxBytes)
                return false;
            rendered += pattern[at++];
        }
    }
    result.swap(rendered);
    return true;
}

#endif
