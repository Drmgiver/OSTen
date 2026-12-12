/* SPDX-License-Identifier: MIT */
#ifndef OSTEN_RESOURCE_FILE_PANEL_H
#define OSTEN_RESOURCE_FILE_PANEL_H

#include <FilePanel.h>
#include <Window.h>

#include "OSTenResources.h"

// The native chooser still owns navigation, selection, and translation.
// Empty captions and zero sizes deliberately leave those defaults untouched.
inline void
OSTenPrepareResourceFilePanel(BFilePanel& panel,
    const OSTenResourceCatalog& resources, const char* role)
{
    const std::string stem = std::string("file_panel.") + role + ".";
    const char* accept = resources.String((stem + "accept").c_str(), "");
    const char* cancel = resources.String((stem + "cancel").c_str(), "");
    if (*accept)
        panel.SetButtonLabel(B_DEFAULT_BUTTON, accept);
    if (*cancel)
        panel.SetButtonLabel(B_CANCEL_BUTTON, cancel);

    BWindow* window = panel.Window();
    if (window == NULL || !window->Lock())
        return;
    const char* title = resources.String((stem + "title").c_str(), "");
    if (*title)
        window->SetTitle(title);
    const float width = resources.Number((stem + "width").c_str(), 0, 0, 4096);
    const float height = resources.Number((stem + "height").c_str(), 0, 0, 4096);
    if (width > 0 || height > 0) {
        const BRect frame = window->Frame();
        window->ResizeTo(width > 0 ? width : frame.Width(),
            height > 0 ? height : frame.Height());
    }
    window->Unlock();
}

#endif
