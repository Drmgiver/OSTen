/* SPDX-License-Identifier: MIT */
// OSTen classic Control Strip: independent, collapsible desktop accessory.
// Module descriptors are intentionally separate from rendering and hit testing.
#include <Application.h>
#include <Font.h>
#include <InterfaceDefs.h>
#include <MenuItem.h>
#include <Message.h>
#include <PopUpMenu.h>
#include <Screen.h>
#include <String.h>
#include <View.h>
#include <Window.h>

#include "ControlStrip.h"
#include "OSTenResources.h"
#include <stdio.h>
#include <sstream>
#include <set>
#include <vector>

namespace {

const uint32 kToggleStrip = 'cstg';
const uint32 kCloseStrip = 'csch';

// Control Strip modules are identified by arbitrary stable resource IDs.
// System no longer has a compiled-in list of permissible module slots.
static float _HandleWidth() {
    return OSTenSystemResources().Number("strip.handle.width", 23, 18, 60);
}
static float _ModuleWidth() {
    return OSTenSystemResources().Number("strip.module.width", 42, 28, 100);
}
static float _StripHeight() {
    return OSTenSystemResources().Number("layout.control_strip.height", 30, 24, 60);
}

// The Owner can reorder, omit or duplicate module slots. A shortened list
// changes the actual Control Strip width; the application never restores
// omitted slots just because a developer considered them essential.
static const std::vector<std::string>& _VisibleModules()
{
    static std::vector<std::string> visible;
    static bool initialized = false;
    if (!initialized) {
        initialized = true;
        const char* raw = OSTenSystemResources().String(
            "strip.module.order", "0,1,2,3,4,5,6");
        std::stringstream source(raw);
        std::string token;
        while (std::getline(source, token, ',')) {
            if (token.empty() || token.size() > 128
                || token.find_first_not_of(
                    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
                    "0123456789._-") != std::string::npos)
                continue;
            visible.push_back(token);
        }
    }
    return visible;
}

static const std::string* _ModuleForSlot(int position)
{
    const std::vector<std::string>& visible = _VisibleModules();
    if (position < 0 || (size_t)position >= visible.size())
        return NULL;
    return &visible[position];
}

static const char* _ModuleText(const std::string& id, const char* suffix,
    const char* fallback)
{
    std::string key = "strip.module." + id + "." + suffix;
    return OSTenSystemResources().String(key.c_str(), fallback);
}


class StripView : public BView {
public:
    explicit StripView(BRect frame)
        : BView(frame, "OSTen Control Strip", B_FOLLOW_ALL,
            B_WILL_DRAW | B_FRAME_EVENTS), fCollapsed(true)
    {
        SetViewColor(B_TRANSPARENT_COLOR);
    }

    void Draw(BRect) override
    {
        const BRect bounds = Bounds();
        SetHighColor(OSTenSystemResources().Color("color.strip.border", rgb_color{48, 48, 52, 255}));
        FillRect(bounds);
        SetHighColor(OSTenSystemResources().Color("color.strip.background", rgb_color{222, 222, 225, 255}));
        const float borderInset = OSTenSystemResources().Number("strip.edge.border_inset", 1, 0, 12);
        FillRect(bounds.InsetByCopy(borderInset, borderInset));
        SetHighColor(OSTenSystemResources().Color("color.strip.highlight", rgb_color{255, 255, 255, 255}));
        const float edgeInset = OSTenSystemResources().Number("strip.edge.line_inset", 2, 0, 12);
        StrokeLine(BPoint(edgeInset, edgeInset),
            BPoint(bounds.right - edgeInset, edgeInset));
        SetHighColor(OSTenSystemResources().Color("color.strip.shadow", rgb_color{110, 110, 116, 255}));
        StrokeLine(BPoint(edgeInset, bounds.bottom - edgeInset),
            BPoint(bounds.right - edgeInset, bounds.bottom - edgeInset));

        SetHighColor(OSTenSystemResources().Color("color.strip.handle_text", rgb_color{25, 25, 28, 255}));
        BFont handleFont = OSTenSystemResources().Font(
            "strip.font.handle", be_bold_font);
        SetFont(&handleFont);
        DrawString(fCollapsed ? OSTenSystemResources().String(
                "strip.handle.collapsed", ">")
                : OSTenSystemResources().String("strip.handle.expanded", "<"),
            BPoint(OSTenSystemResources().Number(
                "strip.handle.label_x", 8, 1, 30),
                OSTenSystemResources().Number("strip.text_baseline", 20, 10, 50)));
        if (fCollapsed)
            return;

        BFont moduleFont = OSTenSystemResources().Font(
            "strip.font.modules", be_plain_font);
        SetFont(&moduleFont);
        const float dividerInset = OSTenSystemResources().Number("strip.divider.vertical_inset", 4, 0, 16);
        const float highlightOffset = OSTenSystemResources().Number("strip.divider.highlight_offset", 1, 0, 12);
        for (size_t i = 0; i < _VisibleModules().size(); ++i) {
            const float left = _HandleWidth() + i * _ModuleWidth();
            SetHighColor(OSTenSystemResources().Color("color.strip.divider", rgb_color{130, 130, 134, 255}));
            StrokeLine(BPoint(left, dividerInset),
                BPoint(left, bounds.bottom - dividerInset));
            SetHighColor(OSTenSystemResources().Color("color.strip.divider_highlight", rgb_color{250, 250, 250, 255}));
            StrokeLine(BPoint(left + highlightOffset, dividerInset),
                BPoint(left + highlightOffset, bounds.bottom - dividerInset));
            SetHighColor(OSTenSystemResources().Color("color.strip.module_text", rgb_color{20, 20, 25, 255}));
            const std::string* module = _ModuleForSlot(i);
            if (module == NULL) continue;
            const char* label = _ModuleText(*module, "label",
                module->c_str());
            const float width = StringWidth(label);
            DrawString(label, BPoint(left + (_ModuleWidth() - width) / 2,
                OSTenSystemResources().Number(
                    "strip.text_baseline", 20, 10, 50)));
        }
    }

    void MouseDown(BPoint point) override
    {
        if (point.x < _HandleWidth()) {
            Window()->PostMessage(kToggleStrip);
            return;
        }
        if (fCollapsed)
            return;
        int index = (int)((point.x - _HandleWidth()) / _ModuleWidth());
        if (index < 0 || (size_t)index >= _VisibleModules().size())
            return;
        const std::string* module = _ModuleForSlot(index);
        if (module == NULL) return;
        const char* name = _ModuleText(*module, "name", module->c_str());
        BPopUpMenu* menu = new BPopUpMenu(name, false, false);
        BMenuItem* title = new BMenuItem(name, NULL);
        title->SetEnabled(false);
        menu->AddItem(title);
        menu->AddSeparatorItem();
        BMenuItem* info = new BMenuItem(_ModuleText(*module,
            "summary", OSTenSystemResources().String(
                "strip.module.summary_fallback", "Module has no description.")), NULL);
        info->SetEnabled(false);
        menu->AddItem(info);
        if (*module == OSTenSystemResources().String(
                "strip.module.settings_id", "6")) {
            menu->AddSeparatorItem();
            menu->AddItem(new BMenuItem(OSTenSystemResources().String(
                "strip.menu.collapse", "Collapse Control Strip"),
                new BMessage(kToggleStrip)));
            menu->AddItem(new BMenuItem(OSTenSystemResources().String(
                "strip.menu.hide", "Hide Control Strip"),
                new BMessage(kCloseStrip)));
        }
        menu->SetTargetForItems(Window());
        menu->SetAsyncAutoDestruct(true);
        ConvertToScreen(&point);
        menu->Go(point, true, false, true);
    }

    void SetCollapsed(bool collapsed)
    {
        fCollapsed = collapsed;
        Invalidate();
    }

private:
    bool fCollapsed;
};

class ControlStripWindow : public BWindow {
public:
    ControlStripWindow()
        : BWindow(_Frame(true),
            OSTenSystemResources().String("strip.title", "Control Strip"),
            B_NO_BORDER_WINDOW_LOOK, B_FLOATING_ALL_WINDOW_FEEL,
            B_NOT_CLOSABLE | B_NOT_ZOOMABLE | B_NOT_MINIMIZABLE
                | B_NOT_RESIZABLE | B_NOT_MOVABLE
                | B_WILL_ACCEPT_FIRST_CLICK),
          fView(NULL), fCollapsed(true)
    {
        fView = new StripView(Bounds());
        AddChild(fView);
    }

    void MessageReceived(BMessage* message) override
    {
        switch (message->what) {
            case kToggleStrip:
                fCollapsed = !fCollapsed;
                ResizeTo(_Width(fCollapsed), _StripHeight() - 1);
                MoveTo(_Frame(fCollapsed).LeftTop());
                fView->SetCollapsed(fCollapsed);
                return;
            case kCloseStrip:
                Hide();
                return;
            default:
                BWindow::MessageReceived(message);
                return;
        }
    }

private:
    static float _Width(bool collapsed)
    {
        return collapsed ? _HandleWidth() : _HandleWidth()
            + _VisibleModules().size() * _ModuleWidth();
    }

    static BRect _Frame(bool collapsed)
    {
        BRect screen = BScreen().Frame();
        const float width = _Width(collapsed);
        // Finder's first collapsed tab begins at screen.bottom - 20.
        // Position the Control Strip just above that row with a 2px gap,
        // retaining the classic fixed-left edge and rightward expansion.
        const float left = screen.left
            + OSTenSystemResources().Number("layout.control_strip.left_inset", 5, 0, 400);
        const float tabTop = screen.bottom
            - OSTenSystemResources().Number("layout.control_strip.bottom_reference", 20, 0, 400);
        const float top = tabTop - OSTenSystemResources().Number(
            "layout.control_strip.gap", 2, 0, 20) - _StripHeight();
        return BRect(left, top, left + width - 1,
            top + _StripHeight() - 1);
    }

    StripView* fView;
    bool fCollapsed;
};

} // namespace

BWindow*
CreateOSTenControlStrip()
{
    return new ControlStripWindow();
}
