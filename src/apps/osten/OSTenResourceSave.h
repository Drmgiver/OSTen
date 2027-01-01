/* SPDX-License-Identifier: MIT */
#ifndef OSTEN_RESOURCE_SAVE_H
#define OSTEN_RESOURCE_SAVE_H

#include "OSTenResourceIndex.h"

#include <errno.h>
#include <mutex>
#include <set>
#include <sys/stat.h>
#include <unistd.h>
#include <vector>

enum class OSTenResourceSaveResult {
    Saved, Unchanged, IndexRollbackFailed
};

namespace OSTenResourceSaveDetail {

inline bool Read(const std::string& path, std::string& bytes, mode_t& mode,
    bool* missing = NULL)
{
    if (missing != NULL)
        *missing = false;
    FILE* file = fopen(path.c_str(), "rb");
    if (file == NULL) {
        if (missing != NULL)
            *missing = errno == ENOENT;
        return false;
    }
    struct stat info;
    bool ok = fstat(fileno(file), &info) == 0 && S_ISREG(info.st_mode);
    if (ok) {
        mode = info.st_mode & 07777;
        char chunk[8192];
        size_t count;
        while ((count = fread(chunk, 1, sizeof(chunk), file)) != 0)
            bytes.append(chunk, count);
        ok = !ferror(file);
    }
    return fclose(file) == 0 && ok;
}

class StagedFile {
public:
    StagedFile() = default;
    StagedFile(const StagedFile&) = delete;
    StagedFile& operator=(const StagedFile&) = delete;
    ~StagedFile() { if (!fName.empty()) unlink(fName.c_str()); }

    bool Prepare(const std::string& path, const std::string& bytes, mode_t mode)
    {
        const std::string pattern = path + ".tmp.XXXXXX";
        std::vector<char> name(pattern.begin(), pattern.end());
        name.push_back('\0');
        int fd = mkstemp(name.data());
        if (fd < 0)
            return false;
        fName = name.data();
        bool ok = true;
        size_t written = 0;
        while (ok && written < bytes.size()) {
            const ssize_t count = write(fd, bytes.data() + written,
                bytes.size() - written);
            if (count < 0 && errno == EINTR)
                continue;
            if (count <= 0)
                ok = false;
            else
                written += size_t(count);
        }
        if (ok)
            ok = fchmod(fd, mode) == 0 && fsync(fd) == 0;
        return close(fd) == 0 && ok;
    }

    const std::string& Name() const { return fName; }

    bool Install(const std::string& path,
        int (*replace)(const char*, const char*))
    {
        if (replace(fName.c_str(), path.c_str()) != 0)
            return false;
        fName.clear();
        return true;
    }

private:
    std::string fName;
};

inline bool EndsWith(const std::string& value, const std::string& suffix)
{
    return value.size() >= suffix.size()
        && value.compare(value.size() - suffix.size(), suffix.size(), suffix) == 0;
}

inline const char* FieldType(const std::string& key)
{
    if (EndsWith(key, ".frame") || EndsWith(key, ".frame_key")
        || EndsWith(key, ".window_frame_key"))
        return "WLAY";
    if (EndsWith(key, ".controls"))
        return "DLOG";
    if (EndsWith(key, ".background"))
        return "COLR";
    if (EndsWith(key, ".order"))
        return "MENU";
    return "TEXT";
}

} // namespace OSTenResourceSaveDetail

// Indexed saves publish the index first: a crash between renames can leave
// unused IDs, but never newly visible values without their stable IDs.
// Ordinary manifest replacement failure rolls the index back. This is not an
// atomic two-file snapshot for other processes or a power-loss guarantee.
inline OSTenResourceSaveResult OSTenSaveResourceValues(
    const std::string& manifestPath, const std::string& application,
    const std::map<std::string, std::string>& edits, bool allowNew,
    int (*replace)(const char*, const char*) = rename)
{
    using namespace OSTenResourceSaveDetail;
    using Result = OSTenResourceSaveResult;
    static std::mutex saveLock;
    std::lock_guard<std::mutex> lock(saveLock);
    if (edits.empty())
        return Result::Unchanged;
    for (const auto& edit : edits) {
        if (edit.first.empty() || edit.first.find_first_not_of(
                "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-")
                    != std::string::npos
            || edit.second.find_first_of("\r\n") != std::string::npos
            || edit.second.find('\0') != std::string::npos
            || edit.first.size() + edit.second.size() > 8189)
            return Result::Unchanged;
    }
    std::string oldManifest;
    mode_t manifestMode;
    if (!Read(manifestPath, oldManifest, manifestMode))
        return Result::Unchanged;
    std::string manifest;
    std::set<std::string> found;
    for (size_t start = 0; start < oldManifest.size();) {
        const size_t end = oldManifest.find('\n', start);
        const size_t length = end == std::string::npos
            ? oldManifest.size() - start : end + 1 - start;
        const std::string line = oldManifest.substr(start, length);
        const size_t eq = line.find('=');
        const auto edit = eq == std::string::npos ? edits.end()
            : edits.find(line.substr(0, eq));
        if (edit == edits.end())
            manifest += line;
        else {
            if (!found.insert(edit->first).second)
                return Result::Unchanged;
            manifest += edit->first + "=" + edit->second + "\n";
        }
        start += length;
    }
    std::set<std::string> added;
    for (const auto& edit : edits) {
        if (found.count(edit.first) != 0)
            continue;
        if (!allowNew)
            return Result::Unchanged;
        if (!manifest.empty() && manifest.back() != '\n')
            manifest += '\n';
        manifest += edit.first + "=" + edit.second + "\n";
        added.insert(edit.first);
    }

    StagedFile stagedManifest;
    if (!stagedManifest.Prepare(manifestPath, manifest, manifestMode))
        return Result::Unchanged;
    if (added.empty())
        return stagedManifest.Install(manifestPath, replace)
            ? Result::Saved : Result::Unchanged;

    const size_t slash = manifestPath.rfind('/');
    const std::string indexPath = (slash == std::string::npos
        ? "" : manifestPath.substr(0, slash + 1)) + "ResourceIndex.osti";
    std::string oldIndex;
    bool missing = false;
    mode_t indexMode;
    if (!Read(indexPath, oldIndex, indexMode, &missing)) {
        if (missing)
            return stagedManifest.Install(manifestPath, replace)
                ? Result::Saved : Result::Unchanged;
        return Result::Unchanged;
    }
    std::map<std::string, OSTenIndexedResource> entries;
    if (!OSTenReadResourceIndex(indexPath, entries))
        return Result::Unchanged;
    std::set<uint32_t> ids;
    for (const auto& entry : entries)
        ids.insert(entry.second.id);
    std::string newIndex = oldIndex;
    for (const auto& key : added) {
        if (entries.count(key) != 0)
            continue;
        const uint32_t id = OSTenStableResourceID(application, key);
        if (id == 0 || !ids.insert(id).second)
            return Result::Unchanged;
        char number[16];
        snprintf(number, sizeof(number), "0x%08lx", (unsigned long)id);
        newIndex += std::string(number) + "|" + FieldType(key) + "|"
            + key + "|" + key + "|0|0\n";
    }
    if (newIndex == oldIndex)
        return stagedManifest.Install(manifestPath, replace)
            ? Result::Saved : Result::Unchanged;
    StagedFile stagedIndex, oldIndexCopy;
    std::map<std::string, OSTenIndexedResource> validated;
    if (!stagedIndex.Prepare(indexPath, newIndex, indexMode)
        || !OSTenReadResourceIndex(stagedIndex.Name(), validated)
        || !oldIndexCopy.Prepare(indexPath, oldIndex, indexMode)
        || !stagedIndex.Install(indexPath, replace))
        return Result::Unchanged;
    if (stagedManifest.Install(manifestPath, replace))
        return Result::Saved;
    return oldIndexCopy.Install(indexPath, replace)
        ? Result::Unchanged : Result::IndexRollbackFailed;
}

enum class OSTenArtworkSaveResult { Saved, Conflict, Unchanged, BackupFailed };

// Publish the completed RGBA file with a single atomic replacement. An
// optional backup is a COPY of the previous artwork, never a rename that
// removes the original before the new file is safely staged. Serialize
// editor saves in this process and decline an outdated editor snapshot.
// This is not a lock against arbitrary writers in other processes.
inline OSTenArtworkSaveResult OSTenSaveArtworkBytes(
    const std::string& path, const std::vector<uint8_t>& expected,
    const std::vector<uint8_t>& edited, bool keepBackup,
    int (*replace)(const char*, const char*) = rename)
{
    using namespace OSTenResourceSaveDetail;
    using Result = OSTenArtworkSaveResult;
    static std::mutex artworkLock;
    std::lock_guard<std::mutex> lock(artworkLock);
    if (expected.empty() || expected.size() != edited.size()
        || expected.size() > 512u * 512u * 4u || expected.size() % 4 != 0)
        return Result::Unchanged;
    FILE* input = fopen(path.c_str(), "rb");
    if (input == NULL)
        return Result::Conflict;
    struct stat info;
    std::vector<uint8_t> current(expected.size());
    const bool matches = fstat(fileno(input), &info) == 0
        && S_ISREG(info.st_mode) && info.st_size == (off_t)expected.size()
        && fread(current.data(), 1, current.size(), input) == current.size()
        && fgetc(input) == EOF && !ferror(input) && current == expected;
    if (fclose(input) != 0 || !matches)
        return Result::Conflict;
    const mode_t mode = info.st_mode & 07777;
    const std::string next((const char*)edited.data(), edited.size());
    StagedFile replacement;
    if (!replacement.Prepare(path, next, mode))
        return Result::Unchanged;
    if (keepBackup) {
        const std::string backupPath = path + ".bak";
        const std::string previous((const char*)current.data(), current.size());
        StagedFile backup;
        if (!backup.Prepare(backupPath, previous, mode)
            || !backup.Install(backupPath, replace))
            return Result::BackupFailed;
    }
    return replacement.Install(path, replace) ? Result::Saved : Result::Unchanged;
}

#endif
