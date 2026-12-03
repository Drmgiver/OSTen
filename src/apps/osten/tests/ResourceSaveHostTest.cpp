/* SPDX-License-Identifier: MIT */
#include "OSTenResourceSave.h"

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

int main()
{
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
    assert(unlink(manifest.c_str()) == 0);
    assert(rmdir(root.c_str()) == 0); // No temporary files leaked.
    puts("ResEdit resource save and rollback tests: PASS");
}
