/* SPDX-License-Identifier: MIT */

// OSTen's Classic Mac-inspired About This Computer window. Values are read
// from the running system, not hard-coded from the developer's build machine.

#include <Bitmap.h>
#include <Font.h>
#include <ListItem.h>
#include <ListView.h>
#include <Message.h>
#include <MessageRunner.h>
#include <Messenger.h>
#include <OS.h>
#include <Roster.h>
#include <ScrollView.h>
#include <String.h>
#include <View.h>
#include <Window.h>

#include <algorithm>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <vector>

#include "AboutComputer.h"
#include "OSTenResources.h"
#include "OSTenPresentationText.h"
#include "OSTenDialogLayout.h"
#include "OSTenLayoutDocument.h"
#include "OSTenAboutWordmark.h"


namespace {

const uint32 kRefreshAbout = 'osar';
const uint32 kFocusAbout = 'osaf';

const rgb_color kPaper = OSTenSystemResources().Color("about.color.paper", rgb_color{ 242, 242, 238, 255 });
const rgb_color kInk = OSTenSystemResources().Color("about.color.ink", rgb_color{ 34, 34, 34, 255 });
const rgb_color kMuted = OSTenSystemResources().Color("about.color.muted", rgb_color{ 95, 95, 95, 255 });
const rgb_color kBlue = OSTenSystemResources().Color("about.color.accent", rgb_color{ 74, 113, 167, 255 });
const rgb_color kPaleBlue = OSTenSystemResources().Color("about.color.selection", rgb_color{ 226, 233, 243, 255 });
const rgb_color kBorder = OSTenSystemResources().Color("about.color.border", rgb_color{ 155, 155, 155, 255 });
const rgb_color kWhite = OSTenSystemResources().Color("about.color.white", rgb_color{ 255, 255, 255, 255 });

struct ApplicationUsage {
    team_id team;
    BString name;
    uint64 residentBytes;
};


static BString
FormatMemory(uint64 bytes)
{
    char value[64];
    const char* pattern;
    const char* fallback;
    if (bytes >= 1024ULL * 1024ULL * 1024ULL) {
        snprintf(value, sizeof(value), "%.2f",
            (double)bytes / (1024.0 * 1024.0 * 1024.0));
        fallback = "{value} GB";
        pattern = OSTenSystemResources().String("about.memory_format.gb", fallback);
    } else if (bytes >= 1024ULL * 1024ULL) {
        snprintf(value, sizeof(value), "%.1f",
            (double)bytes / (1024.0 * 1024.0));
        fallback = "{value} MB";
        pattern = OSTenSystemResources().String("about.memory_format.mb", fallback);
    } else {
        snprintf(value, sizeof(value), "%.0f",
            (double)bytes / 1024.0);
        fallback = "{value} KB";
        pattern = OSTenSystemResources().String("about.memory_format.kb", fallback);
    }
    const std::map<std::string, std::string> tokens = {{"value", value}};
    std::string result;
    if (!OSTenRenderPresentationText(pattern, tokens, result))
        OSTenRenderPresentationText(fallback, tokens, result);
    return BString(result.c_str());
}


static BBitmap*
CreateWordmark()
{
    const int width = kOSTenAboutWordmarkWidth;
    const int height = kOSTenAboutWordmarkHeight;
    BBitmap* replacement = OSTenSystemResources().Bitmap(
        "about-wordmark", width, height);
    if (replacement != NULL)
        return replacement;
    BBitmap* bitmap = new BBitmap(BRect(0, 0, width - 1, height - 1),
        B_RGBA32);
    if (bitmap->InitCheck() != B_OK) {
        delete bitmap;
        return NULL;
    }

    const char* alphabet =
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    const char* encoded = kOSTenAboutWordmarkData;
    uint8* pixels = (uint8*)bitmap->Bits();
    const int32 stride = bitmap->BytesPerRow();
    int written = 0;
    const int expected = width * height;

    while (*encoded != '\0' && written < expected) {
        int count = 1;
        if (*encoded == '!') {
            ++encoded;
            if (encoded[0] == '\0' || encoded[1] == '\0')
                break;
            const char* runIndex = strchr(alphabet, encoded[0]);
            if (runIndex == NULL)
                break;
            count = runIndex - alphabet;
            ++encoded;
        }
        const char* paletteIndex = strchr(alphabet, *encoded++);
        if (paletteIndex == NULL || count <= 0 || written + count > expected)
            break;

        const uint32 rgba = kOSTenAboutWordmarkPalette[
            paletteIndex - alphabet];
        for (int i = 0; i < count; ++i) {
            const int y = written / width;
            const int x = written % width;
            uint8* bgra = pixels + y * stride + x * 4;
            bgra[0] = (rgba >> 8) & 255;
            bgra[1] = (rgba >> 16) & 255;
            bgra[2] = (rgba >> 24) & 255;
            bgra[3] = rgba & 255;
            ++written;
        }
    }

    if (written != expected || *encoded != '\0') {
        delete bitmap;
        return NULL;
    }
    return bitmap;
}


static uint64
ResidentAreaBytes(team_id team)
{
    // This is resident area memory for this team, not its requested VM size.
    // Shared pages can appear in more than one team's total. This estimate
    // must never be summed and presented as unique system-wide RAM usage.
    uint64 bytes = 0;
    ssize_t cookie = 0;
    area_info area;
    while (get_next_area_info(team, &cookie, &area) == B_OK)
        bytes += area.ram_size;
    return bytes;
}


static std::vector<ApplicationUsage>
RunningApplications()
{
    std::vector<ApplicationUsage> result;
    int32 cookie = 0;
    team_info team;
    BRoster roster;

    while (get_next_team_info(&cookie, &team) == B_OK) {
        app_info app;
        // Only teams registered as applications, not arbitrary OS daemons.
        if (roster.GetRunningAppInfo(team.team, &app) != B_OK)
            continue;

        ApplicationUsage usage;
        usage.team = team.team;
        if (strcmp(app.signature, "application/x-vnd.OSTen-Finder") == 0)
            usage.name = OSTenSystemResources().String("about.app_name.finder", "Finder");
        else if (strcmp(app.signature,
                "application/x-vnd.OSTen-System") == 0) {
            usage.name = OSTenSystemResources().String("about.app_name.system", "OSTen System");
        } else if (app.ref.name != NULL && app.ref.name[0] != '\0')
            usage.name = app.ref.name;
        else
            usage.name = team.name;

        usage.residentBytes = ResidentAreaBytes(team.team);
        result.push_back(usage);
    }

    std::sort(result.begin(), result.end(),
        [](const ApplicationUsage& a, const ApplicationUsage& b) {
            int32 comparison = a.name.ICompare(b.name);
            if (comparison != 0)
                return comparison < 0;
            return a.team < b.team;
        });
    return result;
}


class ApplicationMemoryItem : public BListItem {
public:
    ApplicationMemoryItem(const ApplicationUsage& usage, uint64 largest)
        :
        fTeam(usage.team),
        fName(usage.name),
        fBytes(usage.residentBytes),
        fLargest(largest)
    {
        SetHeight(OSTenSystemResources().Number("about.app_row.height", 34, 14, 96));
    }

    team_id Team() const { return fTeam; }

    void Update(BView* owner, const BFont* font) override
    {
        BListItem::Update(owner, font);
        SetHeight(OSTenSystemResources().Number("about.app_row.height", 34, 14, 96));
    }

    void DrawItem(BView* owner, BRect frame, bool complete) override
    {
        owner->SetHighColor(IsSelected() ? kPaleBlue : kWhite);
        owner->FillRect(frame);
        owner->SetHighColor(kBorder);
        const float dividerInset = std::min(frame.Width() / 2,
            OSTenSystemResources().Number("about.app_row.divider_inset", 0, 0, 512));
        owner->StrokeLine(BPoint(frame.left + dividerInset, frame.bottom),
            BPoint(frame.right - dividerInset, frame.bottom));

        owner->SetHighColor(kInk);
        BFont itemFont = OSTenSystemResources().Font(
            "about.font.app_row", be_plain_font);
        owner->SetFont(&itemFont);
        BFont font;
        owner->GetFont(&font);
        BString label(fName);
        font.TruncateString(&label, B_TRUNCATE_END,
            OSTenSystemResources().Number("about.app_row.label_limit", 288, 24, 1000));
        const float baseline = frame.top
            + OSTenSystemResources().Number("about.app_row.baseline", 20, 2, 96);
        const float labelX = frame.left
            + OSTenSystemResources().Number("about.app_row.label_left", 10, 0, 120);
        owner->DrawString(label.String(), BPoint(labelX, baseline));

        // App bars are scaled against the largest currently listed app.
        // They are not a partition of the computer's physical RAM.
        const float left = frame.right
            - OSTenSystemResources().Number("about.app_row.bar_right_inset", 181, 0, 600);
        const float barTop = frame.top
            + OSTenSystemResources().Number("about.app_row.bar_top", 11, 0, 96);
        const float barWidth = OSTenSystemResources().Number("about.app_row.bar_width", 88, 3, 550);
        const float barHeight = OSTenSystemResources().Number("about.app_row.bar_height", 11, 3, 86);
        const BRect bar(left, barTop, left + barWidth, barTop + barHeight);
        owner->SetHighColor(kBorder);
        owner->StrokeRect(bar);
        float fraction = fLargest > 0
            ? (float)((double)fBytes / (double)fLargest) : 0.0f;
        OSTenMeterFill fill;
        if (OSTenMemoryMeterFill(bar.Width(), bar.Height(),
                OSTenSystemResources().Number("about.app_row.fill_inset_x", 1, 1, 64),
                OSTenSystemResources().Number("about.app_row.fill_inset_y", 1, 1, 64),
                fraction, OSTenSystemResources().Number("about.app_row.fill_minimum", 1, 1, 64),
                true, fill)) {
            owner->SetHighColor(kBlue);
            owner->FillRect(BRect(bar.left + fill.left, bar.top + fill.top,
                bar.left + fill.right, bar.top + fill.bottom));
        }

        BString memory = FormatMemory(fBytes);
        owner->SetHighColor(kInk);
        owner->DrawString(memory.String(),
            BPoint(frame.right
                - OSTenSystemResources().Number("about.app_row.value_right_inset", 83, 0, 600),
                baseline));
    }

private:
    team_id fTeam;
    BString fName;
    uint64 fBytes;
    uint64 fLargest;
};


class AboutOverviewView : public BView {
public:
    AboutOverviewView(BRect frame)
        :
        BView(frame, "About overview", B_FOLLOW_ALL, B_WILL_DRAW),
        fWordmark(CreateWordmark()),
        fHasInfo(false)
    {
        memset(&fInfo, 0, sizeof(fInfo));
        SetViewColor(kPaper);
    }

    ~AboutOverviewView() override
    {
        delete fWordmark;
    }

    void SetSystemInfo(const system_info* info)
    {
        fHasInfo = info != NULL;
        if (info != NULL)
            fInfo = *info;
        Invalidate();
    }

    void Draw(BRect update) override
    {
        SetHighColor(kPaper);
        FillRect(Bounds());
        SetHighColor(kInk);

        if (fWordmark != NULL) {
            SetDrawingMode(B_OP_ALPHA);
            SetBlendingMode(B_PIXEL_ALPHA, B_ALPHA_OVERLAY);
            DrawBitmap(fWordmark, fWordmark->Bounds(),
                OSTenSystemResources().Rect("about.wordmark_frame",
                    BRect(20, 18, 267, 86)));
            SetDrawingMode(B_OP_COPY);
        } else {
            BFont title = OSTenSystemResources().Font("about.font.title", be_bold_font);
             title.SetSize(OSTenSystemResources().Number("about.font.title.size", 24, 6, 48));
            SetFont(&title);
            DrawString(OSTenSystemResources().String("about.fallback_name", "OSTen"),
                OSTenSystemResources().Point("about.point.01", BPoint(20, 46)));
        }

        BFont caption = OSTenSystemResources().Font("about.font.caption", be_plain_font);
         caption.SetSize(OSTenSystemResources().Number("about.font.caption.size", 11, 6, 48));
        SetFont(&caption);
        SetHighColor(kMuted);
        DrawString(OSTenSystemResources().String(
            "about.preview", "Developer Preview"), OSTenSystemResources().Point("about.point.02", BPoint(292, 35)));
        DrawString(OSTenSystemResources().String("about.tagline",
            "Classic Macintosh spirit. BeOS foundation."),
            OSTenSystemResources().Point("about.point.03", BPoint(292, 54)));
        DrawString(OSTenSystemResources().String(
            "about.native", "Native OSTen desktop"), OSTenSystemResources().Point("about.point.04", BPoint(292, 74)));

        SetHighColor(kBorder);
        StrokeLine(OSTenSystemResources().Point("about.point.05", BPoint(18, 112)), OSTenSystemResources().Point("about.point.06", BPoint(560, 112)));

        BFont ordinary = OSTenSystemResources().Font("about.font.body", be_plain_font);
         ordinary.SetSize(OSTenSystemResources().Number("about.font.body.size", 12, 6, 48));
        BFont bold = OSTenSystemResources().Font("about.font.heading", be_bold_font);
         bold.SetSize(OSTenSystemResources().Number("about.font.heading.size", 12, 6, 48));

        uint64 installed = 0;
        uint64 inUse = 0;
        uint64 swapTotal = 0;
        uint64 swapUsed = 0;
        if (fHasInfo) {
            uint64 pageSize = (uint64)getpagesize();
            installed = fInfo.max_pages * pageSize;
            uint64 pagesInUse = std::min(fInfo.used_pages, fInfo.max_pages);
            inUse = pagesInUse * pageSize;
            swapTotal = fInfo.max_swap_pages * pageSize;
            swapUsed = (fInfo.max_swap_pages - std::min(fInfo.free_swap_pages,
                fInfo.max_swap_pages)) * pageSize;
        }

        _Label(OSTenSystemResources().String("about.text.label_01", "Built-in Memory:"),
            OSTenSystemResources().Point("about.position.label_01", BPoint(20, 143)), bold);
        _Value(fHasInfo ? FormatMemory(installed) : BString(OSTenSystemResources().String("about.unavailable", "Unavailable")), OSTenSystemResources().Point(
            "about.position.value_01", BPoint(156, 143)), ordinary);
        _Label(OSTenSystemResources().String("about.text.label_02", "Memory In Use:"),
            OSTenSystemResources().Point("about.position.label_02", BPoint(20, 169)), bold);
        _Value(fHasInfo ? FormatMemory(inUse) : BString(OSTenSystemResources().String("about.unavailable", "Unavailable")), OSTenSystemResources().Point(
            "about.position.value_02", BPoint(156, 169)), ordinary);
        _Label(OSTenSystemResources().String("about.text.label_03", "Available Memory:"),
            OSTenSystemResources().Point("about.position.label_03", BPoint(20, 195)), bold);
        _Value(fHasInfo ? FormatMemory(installed - inUse) : BString(OSTenSystemResources().String("about.unavailable", "Unavailable")), OSTenSystemResources().Point(
            "about.position.value_03", BPoint(156, 195)), ordinary);

        _Label(OSTenSystemResources().String("about.text.label_04", "Processors:"),
            OSTenSystemResources().Point("about.position.label_04", BPoint(311, 143)), bold);
        BString processorCount;
        if (fHasInfo)
            processorCount.SetToFormat("%" B_PRIu32, fInfo.cpu_count);
        else
            processorCount = OSTenSystemResources().String("about.unavailable", "Unavailable");
        _Value(processorCount, OSTenSystemResources().Point(
            "about.position.value_04", BPoint(427, 143)), ordinary);

        _Label(OSTenSystemResources().String("about.text.label_05", "Virtual Memory:"),
            OSTenSystemResources().Point("about.position.label_05", BPoint(311, 169)), bold);
        BString swapText;
        if (fHasInfo && swapTotal > 0) {
            swapText = FormatMemory(swapUsed);
            swapText << OSTenSystemResources().String("about.used_suffix", " used");
        } else if (fHasInfo) {
            swapText = OSTenSystemResources().String("about.swap_disabled", "Swap disabled");
        } else {
            swapText = OSTenSystemResources().String("about.unavailable", "Unavailable");
        }
        _Value(swapText, OSTenSystemResources().Point(
            "about.position.value_05", BPoint(427, 169)), ordinary);

        _Label(OSTenSystemResources().String("about.text.label_06", "Swap Capacity:"),
            OSTenSystemResources().Point("about.position.label_06", BPoint(311, 195)), bold);
        _Value(fHasInfo ? FormatMemory(swapTotal) : BString(OSTenSystemResources().String("about.unavailable", "Unavailable")), OSTenSystemResources().Point(
            "about.position.value_06", BPoint(427, 195)), ordinary);

        BRect usageBar = OSTenSystemResources().Rect(
            "about.memory_bar", BRect(20, 212, 560, 230));
        SetHighColor(kWhite);
        FillRect(usageBar);
        SetHighColor(kBorder);
        StrokeRect(usageBar);
        if (installed > 0) {
            float usedFraction = (float)((double)inUse / (double)installed);
            OSTenMeterFill fill;
            if (OSTenMemoryMeterFill(usageBar.Width(), usageBar.Height(),
                    OSTenSystemResources().Number("about.memory_bar.fill_inset_x", 1, 1, 64),
                    OSTenSystemResources().Number("about.memory_bar.fill_inset_y", 1, 1, 64),
                    usedFraction, 1, false, fill)) {
                SetHighColor(kBlue);
                FillRect(BRect(usageBar.left + fill.left, usageBar.top + fill.top,
                    usageBar.left + fill.right, usageBar.top + fill.bottom));
            }
        }

        SetHighColor(kMuted);
        SetFont(&caption);
        DrawString(OSTenSystemResources().String("about.memory_label",
            "Physical memory in use"), OSTenSystemResources().Point("about.point.07", BPoint(20, 246)));

        SetHighColor(kBorder);
        StrokeLine(OSTenSystemResources().Point("about.point.08", BPoint(18, 256)), OSTenSystemResources().Point("about.point.09", BPoint(560, 256)));
        SetHighColor(kInk);
        SetFont(&bold);
        DrawString(OSTenSystemResources().String("about.applications_label",
            "Running Applications"), OSTenSystemResources().Point("about.point.10", BPoint(20, 278)));
        SetFont(&caption);
        SetHighColor(kMuted);
        DrawString(OSTenSystemResources().String("about.text.bar_explanation", "Relative memory bar / approximate resident memory"),
            OSTenSystemResources().Point("about.point.11", BPoint(279, 278)));

        SetHighColor(kMuted);
        DrawString(OSTenSystemResources().String("about.text.footer_first", "App memory counts shared areas and may not add up to the"),
            OSTenSystemResources().Point("about.point.12", BPoint(20, 524)));
        DrawString(OSTenSystemResources().String("about.text.footer_second", "system total. Values refresh every two seconds."),
            OSTenSystemResources().Point("about.point.13", BPoint(20, 539)));
    }

private:
    void _Label(const char* title, BPoint position, const BFont& font)
    {
        SetHighColor(kInk);
        SetFont(&font);
        DrawString(title, position);
    }

    void _Value(const BString& value, BPoint position, const BFont& font)
    {
        SetHighColor(kInk);
        SetFont(&font);
        DrawString(value.String(), position);
    }

    BBitmap* fWordmark;
    bool fHasInfo;
    system_info fInfo;
};


class AboutComputerWindow : public BWindow {
public:
    AboutComputerWindow()
        :
        BWindow(OSTenSystemResources().Rect("about.frame",
                BRect(145, 80, 725, 639)),
            OSTenSystemResources().String("about.title", "About OSTen"),
            B_TITLED_WINDOW, B_NORMAL_WINDOW_FEEL,
            B_NOT_ZOOMABLE | B_NOT_RESIZABLE),
        fOverview(NULL),
        fList(NULL),
        fRefreshRunner(NULL)
    {
        BRect frame = Bounds();
        fOverview = new AboutOverviewView(frame);
        AddChild(fOverview);

        // Running-applications list is a resource-defined native control,
        // not a compiled-in rectangle or mandatory widget.
        OSTenDialogControls controls = OSTenCreateDialogControls(
            fOverview, OSTenSystemResources(), "about", NULL, 0);
        OSTenDialogControls::const_iterator list = controls.find("apps");
        if (list != controls.end()
            && strcmp(OSTenSystemResources().String(
                "about.control.apps.type", ""), "list") == 0)
            fList = static_cast<BListView*>(list->second);

        _Refresh();
        BMessage refresh(kRefreshAbout);
        fRefreshRunner = new BMessageRunner(BMessenger(this),
            &refresh, 2000000);
    }

    ~AboutComputerWindow() override
    {
        delete fRefreshRunner;
        if (fList != NULL) {
            for (int32 i = 0; i < fList->CountItems(); ++i)
                delete fList->ItemAt(i);
            fList->MakeEmpty();
        }
    }

    void MessageReceived(BMessage* message) override
    {
        switch (message->what) {
            case kFocusAbout:
                Activate(true);
                break;
            case kRefreshAbout:
                _Refresh();
                break;
            default:
                BWindow::MessageReceived(message);
        }
    }

private:
    void _Refresh()
    {
        system_info info;
        fOverview->SetSystemInfo(get_system_info(&info) == B_OK
            ? &info : NULL);
        if (fList == NULL)
            return; // Owner removed/retyped the list: the rest still works.

        std::vector<ApplicationUsage> apps = RunningApplications();
        uint64 largest = 0;
        for (size_t i = 0; i < apps.size(); ++i)
            largest = std::max(largest, apps[i].residentBytes);

        team_id selected = -1;
        int32 selectedIndex = fList->CurrentSelection();
        if (selectedIndex >= 0)
            selected = static_cast<ApplicationMemoryItem*>(
                fList->ItemAt(selectedIndex))->Team();
        float previousScroll = fList->Bounds().top;

        while (fList->CountItems() > 0)
            delete fList->RemoveItem((int32)0);

        for (size_t i = 0; i < apps.size(); ++i) {
            fList->AddItem(new ApplicationMemoryItem(apps[i], largest));
            if (apps[i].team == selected)
                fList->Select((int32)i);
        }
        fList->ScrollTo(0, previousScroll);
    }

    AboutOverviewView* fOverview;
    BListView* fList;
    BMessageRunner* fRefreshRunner;
};

} // namespace


BWindow*
CreateAboutComputerWindow()
{
    return new AboutComputerWindow();
}
