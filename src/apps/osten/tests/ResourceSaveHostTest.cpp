/* SPDX-License-Identifier: MIT */
#include "OSTenResourceSave.h"
#include "OSTenLayoutDocument.h"
#include "OSTenPresentationText.h"

#include <assert.h>
#include <fstream>
#include <iterator>

using Result = OSTenResourceSaveResult;

static int replacements;
static unsigned failAt;

static int
Replace(const char* from, const char* to)
{
    if ((failAt & (1u << ++replacements)) != 0) {
        errno = EACCES;
        return -1;
    }
    return rename(from, to);
}

static void
Write(const std::string& path, const std::string& bytes)
{
    std::ofstream output(path, std::ios::binary);
    output << bytes;
    output.close();
    assert(output);
}

static std::string
Read(const std::string& path)
{
    std::ifstream input(path, std::ios::binary);
    assert(input);
    return std::string(std::istreambuf_iterator<char>(input),
        std::istreambuf_iterator<char>());
}

static void
AssertMode(const std::string& path, mode_t mode)
{
    struct stat info;
    assert(stat(path.c_str(), &info) == 0);
    assert((info.st_mode & 07777) == mode);
}

static void
TestPresentationText()
{
    const std::map<std::string, std::string> tokens = {
        {"value", "1.00"}, {"label", "{width} %n"},
        {"width", "32"}, {"height", "64"},
        {"type", "SND"}, {"filename", "{bytes} %n.wav"}, {"bytes", "1234"}
    };
    std::string result;
    assert(OSTenRenderPresentationText("{value} GB", tokens, result));
    assert(result == "1.00 GB");
    assert(OSTenRenderPresentationText("GiB: {value} %% %n", tokens, result));
    assert(result == "GiB: 1.00 %% %n");
    assert(OSTenRenderPresentationText(
        "{label}  |  {width} x {height} RGBA  |  paint with mouse",
        tokens, result));
    assert(result == "{width} %n  |  32 x 64 RGBA  |  paint with mouse");
    assert(OSTenRenderPresentationText("{width} x {height}", tokens, result));
    assert(result == "32 x 64");
    assert(OSTenRenderPresentationText("{height} high, {width} wide", tokens, result));
    assert(result == "64 high, 32 wide");
    assert(OSTenRenderPresentationText(
        "{type}  |  {filename}  |  {bytes} bytes", tokens, result));
    assert(result == "SND  |  {bytes} %n.wav  |  1234 bytes");
    assert(OSTenRenderPresentationText("{bytes} B: {filename} ({type})", tokens, result));
    assert(result == "1234 B: {bytes} %n.wav (SND)");
    assert(OSTenRenderPresentationText("{unknown} {value}{value}", tokens, result));
    assert(result == "{unknown} 1.001.00");
    const std::map<std::string, std::string> diagnostic = {
        {"x", "-10"}, {"y", "20"}, {"width", "32"}, {"height", "64"},
        {"position", "-10, 20"}, {"size_label", " size "},
        {"size", "32x64"}, {"result", "-1"}
    };
    assert(OSTenRenderPresentationText("{x}, {y}", diagnostic, result));
    assert(result == "-10, 20");
    assert(OSTenRenderPresentationText("{width}x{height}", diagnostic, result));
    assert(result == "32x64");
    assert(OSTenRenderPresentationText(
        "{position}{size_label}{size}", diagnostic, result));
    assert(result == "-10, 20 size 32x64");
    assert(OSTenRenderPresentationText("{position} {size}", diagnostic, result));
    assert(result == "-10, 20 32x64");
    assert(OSTenRenderPresentationText("{result})", diagnostic, result));
    assert(result == "-1)");
    assert(OSTenRenderPresentationText(
        "Dimensions: {size}; origin: {position}", diagnostic, result));
    assert(result == "Dimensions: 32x64; origin: -10, 20");
    const std::string previous = result;
    assert(!OSTenRenderPresentationText(std::string(4097, 'x'), tokens, result));
    assert(result == previous);
    assert(OSTenRenderPresentationText(std::string(4096, 'x'), tokens, result));
    assert(result.size() == 4096);
}

static void
TestLayoutViewport()
{
    OSTenLayoutViewport view{1, 20, 20};
    // Stock About's window is too tall for the canvas. The full fitted
    // window and far edge of the nested control must become reachable.
    assert(OSTenFitLayoutViewport(0, 0, 580, 559, 723, 451, 20, 20, view));
    assert(std::abs(view.scale - 411.0 / 559.0) < 1e-9);
    assert(std::abs(view.ScreenY(559) - 431.0) < 1e-9);
    assert(view.ScreenX(542) < 703 && view.ScreenY(497) < 431);
    assert(std::abs(view.LogicalDelta(12 * view.scale) - 12) < 1e-9);
    // Negative origin and controls extending beyond the window are included.
    assert(OSTenFitLayoutViewport(-50, -20, 1200, 800, 723, 451, 20, 20, view));
    assert(std::abs(view.ScreenX(-50) - 20.0) < 1e-9);
    assert(std::abs(view.ScreenY(-20) - 20.0) < 1e-9);
    assert(view.ScreenX(1200) <= 703.000001 && view.ScreenY(800) <= 431.000001);
    // Fit never upscales a small layout or modifies the stored coordinates.
    assert(OSTenFitLayoutViewport(0, 0, 100, 50, 723, 451, 20, 20, view));
    assert(view.scale == 1 && view.ScreenX(100) == 120);
    const OSTenLayoutViewport saved = view;
    assert(!OSTenFitLayoutViewport(0, 0, 100, 50, 40, 451, 20, 20, view));
    assert(!OSTenFitLayoutViewport(0, 0, NAN, 50, 723, 451, 20, 20, view));
    assert(!OSTenFitLayoutViewport(10, 0, 9, 50, 723, 451, 20, 20, view));
    assert(view.scale == saved.scale && view.x == saved.x && view.y == saved.y);
}

static void
TestRectanglePreview()
{
    OSTenLayoutViewport view{1, 0, 0};
    // Verify the previous inspector's default margins and extent rules.
    assert(OSTenFitRectanglePreview(25,25,175,61, 238,174,
        19,22,200,130,view));
    assert(view.scale == 1 && view.x == 19 && view.y == 22);
    assert(view.ScreenX(25) == 44 && view.ScreenY(61) == 83);
    assert(OSTenFitRectanglePreview(-100,-50,500,250, 238,174,
        19,22,200,130,view));
    // Legacy extent includes the width as well as the right edge.
    assert(std::abs(view.scale - 200.0/700.0) < 1e-9);
    assert(std::abs(view.ScreenX(-100)-19) < 1e-9);
    assert(std::abs(view.ScreenY(-50)-22) < 1e-9);
    assert(std::abs(view.LogicalDelta(12*view.scale)-12) < 1e-9);
    assert(OSTenFitRectanglePreview(0,0,100,50, 140,100, 10,10,
        240,160,view) && view.scale == 0.5);
    const OSTenLayoutViewport saved = view;
    assert(!OSTenFitRectanglePreview(0,0,100,50, 20,100,10,10,240,160,view));
    assert(!OSTenFitRectanglePreview(0,0,100,50, 140,100,10,10,NAN,160,view));
    assert(view.scale == saved.scale && view.x == saved.x && view.y == saved.y);
    assert(OSTenBoundedLayoutOffset(25,175,20) == 20);
    assert(OSTenBoundedLayoutOffset(8000,8190,20) == 2);
    assert(OSTenBoundedLayoutOffset(-8190,-8000,-20) == -2);
    assert(OSTenBoundedLayoutOffset(-8192,8192,20) == 0);
    assert(OSTenBoundedLayoutOffset(25,175,NAN) == 0);
}

static void
TestLayoutDocuments()
{
    const std::string key = "dialog.controls";
    const std::map<std::string, std::string> original = {
        {key, "name,ok"}, {"dialog.window_frame_key", "window"},
        {"window", "1.5,-2,300,150"},
        {"dialog.control.name.type", "text"},
        {"dialog.control.name.frame_key", "name.geometry"},
        {"name.geometry", "10,15,200,33"},
        {"dialog.control.ok.type", "button"},
        {"dialog.control.ok.frame", "225,100,280,130"},
        {"dialog.control.ok.action", "dialog.accept"}
    };
    assert(OSTenValidateLayoutDocument(original, key));
    std::map<std::string, std::string> edits;
    assert(OSTenStageLayoutEdit(original, edits, "name.geometry", "10,15,200,33"));
    assert(edits.empty());
    assert(OSTenStageLayoutEdit(original, edits, "name.geometry", "22,15,212,33"));
    assert(OSTenStageLayoutEdit(original, edits, "name.geometry", "22,15,212,33"));
    assert(OSTenStageLayoutEdit(original, edits, "name.geometry", "10,15,200,33"));
    assert(!OSTenStageLayoutEdit(original, edits, "name.geometry", "31,15,221,33"));
    assert(edits.size() == 1 && edits.at("name.geometry") == "22,15,212,33");

    const auto reject = [&](const std::string& field, const std::string& value) {
        auto changed = original;
        changed[field] = value;
        assert(!OSTenValidateLayoutDocument(changed, key));
    };
    reject(key, "name,ok,missing");
    reject(key, "name,name");
    reject(key, "name,,ok");
    reject(key, "name,ok,");
    reject("name.geometry", "0,0,nan,12");
    reject("name.geometry", "0,0,10,0");
    reject("name.geometry", "0,0,10,12junk");
    reject("dialog.control.name.frame_key", "missing");
    reject("dialog.control.name.type", "");
    reject("dialog.control.ok.action", "not an action");
    reject("window", "0,0,inf,120");
    auto changed = original;
    changed[key] = "";
    assert(OSTenValidateLayoutDocument(changed, key));
    assert(!OSTenValidateLayoutDocument(changed, "dialog"));
    changed = original;
    changed.erase("name.geometry");
    assert(!OSTenValidateLayoutDocument(changed, key));
    // Existing user-defined widget types and negative origins are allowed.
    changed = original;
    changed["dialog.control.name.type"] = "my.custom_widget";
    changed["name.geometry"] = "-10.125,-50,200,33";
    assert(OSTenValidateLayoutDocument(changed, key));
}

static void
TestInstalledLayouts()
{
    size_t count = 0;
    for (const std::string app : {"Finder", "System", "ResourceEditor"}) {
        std::ifstream input("data/osten/resources/" + app + "/Interface.ostr");
        assert(input);
        std::map<std::string, std::string> fields;
        std::string line;
        while (std::getline(input, line)) {
            if (line.empty() || line[0] == '#' || line[0] == ';') continue;
            const size_t eq = line.find('=');
            assert(eq != std::string::npos);
            assert(fields.emplace(line.substr(0, eq), line.substr(eq + 1)).second);
        }
        for (const auto& field : fields) {
            if (field.first.size() > 9 && field.first.substr(field.first.size() - 9)
                    == ".controls") {
                assert(OSTenValidateLayoutDocument(fields, field.first));
                ++count;
            }
        }
    }
    assert(count == 12);
}

int main()
{
    TestPresentationText();
    TestLayoutViewport();
    TestRectanglePreview();
    OSTenMeterFill meter;
    assert(OSTenMemoryMeterFill(88, 11, 1, 1, 1, 1, true, meter));
    assert(meter.left == 1 && meter.right == 86 && meter.top == 1 && meter.bottom == 10);
    assert(OSTenMemoryMeterFill(440, 18, 1, 1, .5f, 1, false, meter));
    assert(meter.left == 1 && meter.right == 220 && meter.top == 1 && meter.bottom == 17);
    assert(OSTenMemoryMeterFill(88, 11, 3, 2, .5f, 4, true, meter));
    assert(meter.left == 3 && meter.right == 43 && meter.top == 2 && meter.bottom == 9);
    assert(OSTenMemoryMeterFill(88, 11, 3, 2, .001f, 4, true, meter));
    assert(meter.right == 6);
    assert(OSTenMemoryMeterFill(3, 3, 64, 64, 2, 64, true, meter));
    assert(meter.left == 1.5f && meter.right == 1.5f && meter.top == 1.5f && meter.bottom == 1.5f);
    assert(!OSTenMemoryMeterFill(1, 3, 1, 1, 1, 1, false, meter));
    assert(!OSTenMemoryMeterFill(88, 11, 1, 1, 0, 1, true, meter));
    assert(!OSTenMemoryMeterFill(88, 11, NAN, 1, 1, 1, true, meter));
    // Drawing, delayed rename hit, and editor share this baseline.
    assert(OSTenClampLocalCoordinate(9, 17) == 9);
    assert(OSTenClampLocalCoordinate(15, 22) == 15);
    assert(OSTenClampLocalCoordinate(15, 10) == 10);
    assert(OSTenClampLocalCoordinate(-5, 17) == 0);
    assert(OSTenClampLocalCoordinate(8192, 3) == 3);
    assert(OSTenClampLocalCoordinate(NAN, 17) == 0);
    assert(OSTenClampLocalCoordinate(5, NAN) == 0);
    assert(OSTenIconPartCoordinate(27, 40, 40) == 27);
    assert(OSTenIconPartCoordinate(8, 37, 37) == 8);
    assert(OSTenIconPartCoordinate(27, 40, 80) == 54);
    assert(OSTenIconPartCoordinate(8, 37, 74) == 16);
    assert(OSTenIconPartCoordinate(-5, 40, 80) == 0);
    assert(OSTenIconPartCoordinate(8192, 40, 80) == 80);
    assert(OSTenIconPartCoordinate(12, 0, 80) == 0);
    assert(OSTenIconPartCoordinate(NAN, 40, 80) == 0);
    assert(OSTenIconLabelBaseline(8, 80, 65, 5, 3, 8) == 73);
    assert(OSTenIconLabelBaseline(8, 80, 55, 5, 3, 8) == 63);
    assert(OSTenIconLabelBaseline(8, 54, 65, 5, 3, 8) == 54);
    assert(OSTenIconLabelBaseline(8, 54, 65, 20, 3, 8) == 42);

    TestLayoutDocuments();
    TestInstalledLayouts();
    char directory[] = "/tmp/osten-resource-save-XXXXXX";
    assert(mkdtemp(directory) != NULL);
    const std::string root(directory);
    const std::string manifest = root + "/Interface.ostr";
    const std::string index = root + "/ResourceIndex.osti";
    const std::string original = "# keep me\neditor.title=Before\nother=Keep\n";
    const std::string indexBody = "OSTEN-RESOURCE-INDEX/1\n"
        "0x00000001|TEXT|editor.title|Title|0|0\n"
        "0x00000002|TEXT|other|Other|0|0\n";
    const std::map<std::string, std::string> edits = {
        {"editor.title", "After"}, {"dialog.new.frame", "0,0,10,10"}
    };
    for (const std::string app : {"Finder", "System", "ResourceEditor"}) {
        const auto reset = [&] {
            Write(manifest, original);
            Write(index, indexBody);
            assert(chmod(manifest.c_str(), 0640) == 0);
            assert(chmod(index.c_str(), 0644) == 0);
            replacements = 0;
            failAt = 0;
        };
        const auto save = [&] {
            return OSTenSaveResourceValues(manifest, app, edits, true, Replace);
        };
        reset();
        assert(save() == Result::Saved);
        assert(replacements == 2);
        assert(Read(manifest) == "# keep me\neditor.title=After\nother=Keep\n"
            "dialog.new.frame=0,0,10,10\n");
        std::map<std::string, OSTenIndexedResource> entries;
        assert(OSTenReadResourceIndex(index, entries));
        assert(entries.at("dialog.new.frame").id
            == OSTenStableResourceID(app, "dialog.new.frame"));
        assert(entries.at("dialog.new.frame").type == "WLAY");
        assert(entries.at("editor.title").id == 1);
        AssertMode(manifest, 0640);
        AssertMode(index, 0644);
        const std::string installedIndex = Read(index);
        assert(save() == Result::Saved);
        assert(Read(index) == installedIndex && replacements == 3);

        for (unsigned step : {1, 2}) {
            reset();
            failAt = 1u << step;
            assert(save() == Result::Unchanged);
            assert(Read(manifest) == original && Read(index) == indexBody);
            AssertMode(manifest, 0640);
            AssertMode(index, 0644);
        }

        reset();
        failAt = (1u << 2) | (1u << 3);
        assert(save() == Result::IndexRollbackFailed);
        assert(Read(manifest) == original);
        assert(Read(index) == installedIndex); // No added values were exposed.
        failAt = 0;
        assert(save() == Result::Saved);
        assert(Read(index) == installedIndex); // Recovery reuses existing IDs.

        reset();
        Write(index, "broken index\n");
        assert(save() == Result::Unchanged && replacements == 0);
        assert(Read(manifest) == original && Read(index) == "broken index\n");

        reset();
        char collision[100];
        snprintf(collision, sizeof(collision), "0x%08lx|TEXT|collision|Collision|0|0\n",
            (unsigned long)OSTenStableResourceID(app, "dialog.new.frame"));
        Write(index, indexBody + collision);
        assert(save() == Result::Unchanged && replacements == 0);
        assert(Read(manifest) == original);

        reset();
        assert(OSTenSaveResourceValues(manifest, app, edits, false, Replace)
            == Result::Unchanged);
        assert(OSTenSaveResourceValues(manifest, app,
            {{"editor.title", "line\nbreak"}}, false, Replace)
            == Result::Unchanged);
        assert(replacements == 0 && Read(manifest) == original);
        assert(unlink(index.c_str()) == 0);
        assert(save() == Result::Saved && replacements == 1);
        assert(access(index.c_str(), F_OK) != 0); // Legacy remains unindexed.
    }
    assert(std::string(OSTenResourceSaveDetail::FieldType("menu.context.background")) == "MENU");
    assert(std::string(OSTenResourceSaveDetail::FieldType("dialog.new.control.ok.frame")) == "WLAY");
    assert(std::string(OSTenResourceSaveDetail::FieldType("dialog.new.control.ok.action")) == "DLOG");
    assert(std::string(OSTenResourceSaveDetail::FieldType("dialog.new.control.ok.default")) == "NUMB");
    assert(std::string(OSTenResourceSaveDetail::FieldType("dialog.new.control.list.background")) == "COLR");
    const std::string artwork = root + "/trash-empty.rgba";
    const std::string backup = artwork + ".bak";
    using ArtResult = OSTenArtworkSaveResult;
    const std::vector<uint8_t> before = {0, 0, 0, 0, 12, 34, 56, 255};
    const std::vector<uint8_t> after = {220, 42, 47, 255, 12, 34, 56, 255};
    const auto asBytes = [](const std::vector<uint8_t>& pixels) {
        return std::string((const char*)pixels.data(), pixels.size());
    };
    const auto resetArtwork = [&] {
        Write(artwork, asBytes(before));
        assert(chmod(artwork.c_str(), 0640) == 0);
        if (access(backup.c_str(), F_OK) == 0) assert(unlink(backup.c_str()) == 0);
        replacements = 0;
        failAt = 0;
    };
    resetArtwork();
    assert(OSTenSaveArtworkBytes(artwork, before, after, false, Replace)
        == ArtResult::Saved);
    assert(replacements == 1 && Read(artwork) == asBytes(after));
    assert(access(backup.c_str(), F_OK) != 0);
    AssertMode(artwork, 0640);
    assert(OSTenSaveArtworkBytes(artwork, before, after, false, Replace)
        == ArtResult::Conflict);
    assert(replacements == 1 && Read(artwork) == asBytes(after));
    resetArtwork();
    assert(OSTenSaveArtworkBytes(artwork, before, {1,2,3,4}, false, Replace)
        == ArtResult::Unchanged);
    assert(replacements == 0 && Read(artwork) == asBytes(before));
    failAt = 1u << 1;
    assert(OSTenSaveArtworkBytes(artwork, before, after, false, Replace)
        == ArtResult::Unchanged);
    assert(Read(artwork) == asBytes(before) && access(backup.c_str(), F_OK) != 0);
    for (unsigned step : {1, 2}) {
        resetArtwork();
        failAt = 1u << step;
        assert(OSTenSaveArtworkBytes(artwork, before, after, true, Replace)
            == (step == 1 ? ArtResult::SavedWithoutBackup : ArtResult::Unchanged));
        assert(Read(artwork) == asBytes(step == 1 ? after : before));
        if (step == 2) assert(Read(backup) == asBytes(before));
        AssertMode(artwork, 0640);
    }
    resetArtwork();
    assert(OSTenSaveArtworkBytes(artwork, before, after, true, Replace)
        == ArtResult::Saved);
    assert(Read(artwork) == asBytes(after) && Read(backup) == asBytes(before));
    AssertMode(artwork, 0640);
    AssertMode(backup, 0640);
    // A stale manifest editor never overwrites a later revision (including
    // unrelated fields or geometry aliases). No file is staged on conflict.
    Write(manifest, original);
    Write(index, indexBody);
    const std::string stale = original + "other.changed=1\n";
    replacements = 0;
    assert(OSTenSaveResourceValues(manifest, "Finder",
        {{"editor.title", "Different"}}, false, Replace, &stale)
        == Result::Conflict);
    assert(replacements == 0 && Read(manifest) == original
        && Read(index) == indexBody);
    bool kept = false;
    assert(OSTenSaveResourceValues(manifest, "Finder",
        {{"editor.title", "Different"}}, false, Replace, &original, true, &kept)
        == Result::Saved && kept);
    assert(Read(manifest + ".bak") == original);
    assert(Read(index) == indexBody);
    assert(unlink((manifest + ".bak").c_str()) == 0);
    assert(unlink(index.c_str()) == 0);

    using FileResult = OSTenFileSaveResult;
    resetArtwork();
    assert(OSTenReplaceResourceFile(artwork, "stale", asBytes(after), true, Replace)
        == FileResult::Conflict && replacements == 0);
    failAt = 1u << 1; // optional backup unavailable, original replacement still allowed
    assert(OSTenReplaceResourceFile(artwork, asBytes(before), asBytes(after), true, Replace)
        == FileResult::Saved);
    assert(Read(artwork) == asBytes(after) && access(backup.c_str(), F_OK) != 0);
    AssertMode(artwork, 0640);
    resetArtwork();
    failAt = 1u << 2;
    assert(OSTenReplaceResourceFile(artwork, asBytes(before), asBytes(after), true, Replace)
        == FileResult::Unchanged);
    assert(Read(artwork) == asBytes(before) && Read(backup) == asBytes(before));

    using UndoResult = OSTenBackupResult;
    std::string recovery;
    const std::string previous = asBytes(before);
    const std::string current = asBytes(after);
    const auto prepareUndo = [&] {
        resetArtwork();
        Write(artwork, current);
        Write(backup, previous);
        assert(chmod(backup.c_str(), 0600) == 0);
    };
    resetArtwork();
    assert(OSTenSwapResourceBackup(artwork, recovery, before.size(), NULL, Replace)
        == UndoResult::Missing && replacements == 0);
    prepareUndo();
    assert(OSTenSwapResourceBackup(artwork, recovery, before.size(), &previous, Replace)
        == UndoResult::Conflict && replacements == 0);
    Write(backup, "bad");
    assert(OSTenSwapResourceBackup(artwork, recovery, before.size(), &current, Replace)
        == UndoResult::Unchanged && replacements == 0);
    for (unsigned step : {1, 2}) {
        prepareUndo();
        failAt = 1u << step;
        assert(OSTenSwapResourceBackup(artwork, recovery, before.size(), &current, Replace)
            == UndoResult::Unchanged);
        assert(Read(artwork) == current && Read(backup) == previous && recovery.empty());
        AssertMode(artwork, 0640);
        AssertMode(backup, 0600);
    }
    prepareUndo();
    failAt = (1u << 2) | (1u << 3);
    assert(OSTenSwapResourceBackup(artwork, recovery, before.size(), &current, Replace)
        == UndoResult::RecoveryRequired);
    assert(Read(artwork) == previous && Read(backup) == previous);
    assert(!recovery.empty() && Read(recovery) == current);
    AssertMode(recovery, 0640);
    assert(unlink(recovery.c_str()) == 0);
    prepareUndo();
    assert(OSTenSwapResourceBackup(artwork, recovery, before.size(), &current, Replace)
        == UndoResult::Restored);
    assert(Read(artwork) == previous && Read(backup) == current);
    assert(OSTenSwapResourceBackup(artwork, recovery, before.size(), &previous, Replace)
        == UndoResult::Restored);
    assert(Read(artwork) == current && Read(backup) == previous);
    AssertMode(artwork, 0640);
    AssertMode(backup, 0600);
    assert(unlink(artwork.c_str()) == 0 && unlink(backup.c_str()) == 0);
    assert(unlink(manifest.c_str()) == 0);
    assert(rmdir(root.c_str()) == 0); // No temporary files leaked.
    puts("ResEdit resource save and rollback tests: PASS");
}
