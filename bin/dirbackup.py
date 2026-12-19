#!/usr/bin/env python3
"""Rotating daily / weekly / monthly directory backups using hard links."""

import argparse
import calendar
import contextlib
import datetime
import errno
import fcntl
import os
import re
import stat
import sys
from typing import NamedTuple

__version__ = "1.1.0"

DEFAULT_KEEP = {"daily": 7, "weekly": 4, "monthly": 12}
BACKUP_NAME = re.compile(r"(daily|weekly|monthly)-([0-9]{4}-[0-9]{2}-[0-9]{2})")
TMP_NAME = ".dirbackup-tmp"
TRASH_NAME = ".dirbackup-trash"
LOCK_NAME = ".dirbackup-lock"
CHUNK_SIZE = 1024 * 1024
NS_PER_SECOND = 10**9


class UsageError(Exception):
    """Invalid source or destination."""


class BackupError(Exception):
    """The backup could not be completed."""


class Capabilities(NamedTuple):
    """What the destination file system can store."""

    hardlink: bool
    exact_mtime: bool
    mode: bool


class Backup(NamedTuple):
    date: datetime.date
    kind: str
    path: str


def warn(message):
    print(f"警告: {message}", file=sys.stderr)


def positive_int(text):
    try:
        value = int(text)
    except ValueError:
        value = 0
    if value < 1:
        raise argparse.ArgumentTypeError(f"1以上の整数を指定してください: {text}")
    return value


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="ディレクトリのバックアップをタイプ別に世代管理する")
    parser.add_argument("source", metavar="SOURCE", help="バックアップ元ディレクトリ")
    parser.add_argument("dest", metavar="DEST", help="バックアップ先ディレクトリ")
    parser.add_argument("kind", choices=list(DEFAULT_KEEP), help="バックアップのタイプ")
    parser.add_argument(
        "--keep", type=positive_int, metavar="N",
        help="保持世代数(既定: daily 7, weekly 4, monthly 12)")
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}")
    return parser.parse_args(argv)


def is_within(path, directory):
    """Return True if path is directory itself or lies below it.

    Compares file identity rather than names, so that case-insensitive
    file systems are handled. Missing components of path are skipped.
    """
    while True:
        with contextlib.suppress(FileNotFoundError, NotADirectoryError):
            if os.path.samefile(path, directory):
                return True
        parent = os.path.dirname(path)
        if parent == path:
            return False
        path = parent


def validate_paths(source, dest):
    """Resolve both paths, raising UsageError if they cannot be used."""
    source = os.path.realpath(source)
    dest = os.path.realpath(dest)
    if not os.path.isdir(source):
        raise UsageError(f"バックアップ元がディレクトリではありません: {source}")
    if os.path.lexists(dest) and not os.path.isdir(dest):
        raise UsageError(f"バックアップ先がディレクトリではありません: {dest}")
    if is_within(dest, source):
        raise UsageError("バックアップ先が、バックアップ元と同じか、その中にあります")
    if os.path.isdir(dest) and is_within(source, dest):
        raise UsageError("バックアップ元が、バックアップ先の中にあります")
    return source, dest


def list_backups(dest, kind=None):
    """List completed backups, oldest first."""
    backups = []
    with os.scandir(dest) as entries:
        for entry in entries:
            match = BACKUP_NAME.fullmatch(entry.name)
            if not match or not entry.is_dir(follow_symlinks=False):
                continue
            if kind is not None and match[1] != kind:
                continue
            try:
                date = datetime.date.fromisoformat(match[2])
            except ValueError:
                continue
            backups.append(Backup(date, match[1], entry.path))
    return sorted(backups)


def probe(directory):
    """Find out what the file system holding directory can store."""
    path = os.path.join(directory, "probe")
    link = os.path.join(directory, "probe-link")
    with open(path, "xb"):
        pass
    try:
        try:
            os.link(path, link)
            os.unlink(link)
            hardlink = True
        except OSError:
            hardlink = False

        mtime = 1_700_000_000_123_456_789
        os.utime(path, ns=(mtime, mtime))
        exact_mtime = os.stat(path).st_mtime_ns == mtime

        mode = True
        for wanted in (0o600, 0o644):
            try:
                os.chmod(path, wanted)
            except OSError:
                mode = False
                break
            if stat.S_IMODE(os.stat(path).st_mode) != wanted:
                mode = False
    finally:
        os.unlink(path)
    return Capabilities(hardlink, exact_mtime, mode)


def is_unchanged(src_stat, old_stat, caps):
    if not stat.S_ISREG(old_stat.st_mode) or src_stat.st_size != old_stat.st_size:
        return False
    unit = 1 if caps.exact_mtime else NS_PER_SECOND
    if src_stat.st_mtime_ns // unit != old_stat.st_mtime_ns // unit:
        return False
    return not caps.mode or (
        stat.S_IMODE(src_stat.st_mode) == stat.S_IMODE(old_stat.st_mode))


def set_attributes(path, src_stat, caps):
    os.utime(path, ns=(src_stat.st_atime_ns, src_stat.st_mtime_ns))
    if caps.mode:
        os.chmod(path, stat.S_IMODE(src_stat.st_mode))


def copy_file(src, dst, caps):
    """Copy one regular file. Return False if the source is unreadable.

    Errors on the destination side are raised as OSError.
    """
    try:
        infile = open(src, "rb", buffering=0)
    except OSError as e:
        warn(f"読めないため保存しません: {src}: {e.strerror}")
        return False
    with infile:
        # Taken before reading, so a file modified meanwhile is copied next time.
        src_stat = os.fstat(infile.fileno())
        complete = False
        with open(dst, "xb") as outfile:
            while not complete:
                try:
                    chunk = infile.read(CHUNK_SIZE)
                except OSError as e:
                    warn(f"読めないため保存しません: {src}: {e.strerror}")
                    break
                outfile.write(chunk)
                complete = not chunk
    if not complete:
        os.unlink(dst)
        return False
    set_attributes(dst, src_stat, caps)
    return True


def copy_symlink(src, dst):
    """Recreate a symbolic link. Return False if it could not be saved."""
    try:
        src_stat = os.lstat(src)
        link_target = os.readlink(src)
    except OSError as e:
        warn(f"読めないため保存しません: {src}: {e.strerror}")
        return False
    try:
        os.symlink(link_target, dst)
    except OSError as e:
        if e.errno not in (errno.EPERM, errno.ENOTSUP, errno.ENOSYS):
            raise
        warn(f"保存先がシンボリックリンクに対応していません: {src}")
        return False
    # Link timestamps are cosmetic and not supported everywhere.
    with contextlib.suppress(OSError, NotImplementedError):
        os.utime(dst, ns=(src_stat.st_atime_ns, src_stat.st_mtime_ns),
                 follow_symlinks=False)
    return True


def link_unchanged(src_stat, old, dst, caps):
    """Hard link dst to old if the file did not change. Return True if linked."""
    if old is None or not caps.hardlink:
        return False
    try:
        if not is_unchanged(src_stat, os.lstat(old), caps):
            return False
        os.link(old, dst)
    except OSError:
        # Not in the previous backup, or too many links: copy instead.
        return False
    return True


def copy_tree(source, target, base, caps):
    """Fill the existing directory target from source.

    base is the matching directory of the previous backup, or None.
    Return the number of entries that could not be saved.
    """
    failures = 0
    dir_stat = os.stat(source)
    with os.scandir(source) as iterator:
        entries = sorted(iterator, key=lambda entry: entry.name)
    for entry in entries:
        src = entry.path
        dst = os.path.join(target, entry.name)
        old = None if base is None else os.path.join(base, entry.name)
        try:
            src_stat = os.lstat(src)
        except OSError as e:
            warn(f"読めないため保存しません: {src}: {e.strerror}")
            failures += 1
            continue

        if stat.S_ISLNK(src_stat.st_mode):
            failures += not copy_symlink(src, dst)
        elif stat.S_ISDIR(src_stat.st_mode):
            if not os.access(src, os.R_OK | os.X_OK):
                warn(f"読めないため保存しません: {src}")
                failures += 1
                continue
            # Never follow a symbolic link that used to be at this path.
            if old is not None and (os.path.islink(old) or not os.path.isdir(old)):
                old = None
            os.mkdir(dst)
            failures += copy_tree(src, dst, old, caps)
        elif stat.S_ISREG(src_stat.st_mode):
            if not link_unchanged(src_stat, old, dst, caps):
                failures += not copy_file(src, dst, caps)
        else:
            warn(f"特殊ファイルのため保存しません: {src}")
    # Last, because adding entries changes the mtime and needs write permission.
    set_attributes(target, dir_stat, caps)
    return failures


def remove_tree(path):
    """Delete path, including read-only directories.

    Files are never chmod-ed: they may share an inode with other backups.
    """
    if os.path.islink(path) or not os.path.isdir(path):
        os.unlink(path)
        return
    mode = stat.S_IMODE(os.lstat(path).st_mode)
    if mode & stat.S_IRWXU != stat.S_IRWXU:
        os.chmod(path, mode | stat.S_IRWXU)
    with os.scandir(path) as iterator:
        entries = list(iterator)
    for entry in entries:
        if entry.is_dir(follow_symlinks=False):
            remove_tree(entry.path)
        else:
            os.unlink(entry.path)
    os.rmdir(path)


def rotate(dest, kind, keep, current):
    """Delete the oldest backups of kind, always sparing current."""
    others = [b.path for b in list_backups(dest, kind) if b.path != current]
    trash = os.path.join(dest, TRASH_NAME)
    for path in others[:max(0, len(others) - (keep - 1))]:
        # Renamed first, so an interrupted deletion never looks like a backup.
        os.rename(path, trash)
        remove_tree(trash)
        print(f"削除しました: {path}")


def next_due(kind, last):
    """Return the first date on which kind may run again after last."""
    if kind == "daily":
        return last + datetime.timedelta(days=1)
    if kind == "weekly":
        return last + datetime.timedelta(weeks=1)
    year, month = (last.year, last.month + 1) if last.month < 12 else (last.year + 1, 1)
    # The same day may not exist in the next month: use its last day instead.
    day = min(last.day, calendar.monthrange(year, month)[1])
    return datetime.date(year, month, day)


def already_done(dest, kind, target, today):
    """Return True if the latest backup of kind is still recent enough."""
    if os.path.lexists(target) and (
            os.path.islink(target) or not os.path.isdir(target)):
        raise BackupError(f"同じ名前のファイルがあります: {target}")
    if not os.path.isdir(dest):
        return False
    # Future dates come from a wrong clock and must not block backups.
    past = [b for b in list_backups(dest, kind) if b.date <= today]
    if not past:
        return False
    due = next_due(kind, past[-1].date)
    if today >= due:
        return False
    print(f"作成済みです: {past[-1].path} (次回は {due} 以降)")
    return True


def create_backup(source, dest, target):
    """Create target from source. Return the number of unsaved entries."""
    backups = list_backups(dest)
    base = backups[-1].path if backups else None
    tmp = os.path.join(dest, TMP_NAME)
    os.mkdir(tmp)
    try:
        caps = probe(tmp)
        if not caps.hardlink:
            warn("保存先がハードリンクに対応していないため、すべてコピーします")
        failures = copy_tree(source, tmp, base, caps)
        os.rename(tmp, target)
    except OSError:
        # Best effort: leftovers are removed by the next run.
        with contextlib.suppress(OSError):
            remove_tree(tmp)
        raise
    return failures


def run(source, dest, kind, keep, today):
    """Back up source and return the exit code."""
    source, dest = validate_paths(source, dest)
    target = os.path.join(dest, f"{kind}-{today.isoformat()}")
    if already_done(dest, kind, target, today):
        return 0
    os.makedirs(dest, exist_ok=True)
    with open(os.path.join(dest, LOCK_NAME), "ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        # Another process may have finished while we were waiting.
        if already_done(dest, kind, target, today):
            return 0
        for name in (TMP_NAME, TRASH_NAME):
            leftover = os.path.join(dest, name)
            if os.path.lexists(leftover):
                remove_tree(leftover)

        failures = create_backup(source, dest, target)
        print(f"作成しました: {target}")
        if failures:
            warn(f"{failures}件を保存できなかったため、古い世代は削除しません")
            return 1
        try:
            rotate(dest, kind, keep, target)
        except OSError as e:
            warn(f"古い世代を削除できません: {e}")
            return 1
    return 0


def main(argv=None):
    today = datetime.date.today()
    for stream in (sys.stdout, sys.stderr):
        # File names may not be printable in the current encoding.
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    args = parse_args(argv)
    keep = DEFAULT_KEEP[args.kind] if args.keep is None else args.keep
    try:
        return run(args.source, args.dest, args.kind, keep, today)
    except UsageError as e:
        print(f"エラー: {e}", file=sys.stderr)
        return 2
    except (BackupError, OSError) as e:
        print(f"エラー: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("エラー: 中断しました", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
