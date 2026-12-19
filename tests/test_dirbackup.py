import contextlib
import datetime
import errno
import fcntl
import io
import os
import stat
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bin"))
import dirbackup  # noqa: E402

DAY = datetime.date(2026, 12, 19)
ONE_DAY = datetime.timedelta(days=1)
FULL = dirbackup.Capabilities(hardlink=True, exact_mtime=True, mode=True)


class TestCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = os.path.realpath(tmp.name)
        self.src = os.path.join(self.root, "src")
        self.dest = os.path.join(self.root, "dest")
        os.mkdir(self.src)

    def write(self, name, text="data"):
        path = os.path.join(self.src, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        return path

    def read(self, *parts):
        with open(os.path.join(self.dest, *parts)) as f:
            return f.read()

    def inode(self, *parts):
        return os.lstat(os.path.join(self.dest, *parts)).st_ino

    def names(self):
        return sorted(n for n in os.listdir(self.dest) if n != dirbackup.LOCK_NAME)

    def capture(self, func, *args):
        self.out, self.err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(self.out), \
                contextlib.redirect_stderr(self.err):
            return func(*args)

    def run_backup(self, kind="daily", day=DAY, keep=7):
        return self.capture(
            dirbackup.run, self.src, self.dest, kind, keep, day)

    def main(self, *argv):
        try:
            return self.capture(dirbackup.main, list(argv))
        except SystemExit as e:
            return e.code


class SaveTest(TestCase):
    def test_content_and_attributes(self):
        path = self.write("sub/日本語.txt", "hello")
        os.chmod(path, 0o640)
        os.utime(path, ns=(1, 1_600_000_000_123_456_789))
        os.mkdir(os.path.join(self.src, "empty"))
        os.symlink("nowhere", os.path.join(self.src, "broken"))
        os.chmod(os.path.join(self.src, "sub"), 0o750)
        os.utime(os.path.join(self.src, "sub"), (1000, 1000))
        self.assertEqual(self.run_backup(), 0)

        saved = os.path.join(self.dest, "daily-2026-12-19")
        info = os.stat(os.path.join(saved, "sub/日本語.txt"))
        self.assertEqual(self.read(saved, "sub/日本語.txt"), "hello")
        self.assertEqual(stat.S_IMODE(info.st_mode), 0o640)
        self.assertEqual(info.st_mtime_ns, 1_600_000_000_123_456_789)
        self.assertEqual(os.listdir(os.path.join(saved, "empty")), [])
        self.assertEqual(os.readlink(os.path.join(saved, "broken")), "nowhere")
        info = os.stat(os.path.join(saved, "sub"))
        self.assertEqual((stat.S_IMODE(info.st_mode), info.st_mtime), (0o750, 1000))
        self.assertEqual(self.names(), ["daily-2026-12-19"])

    def test_links_unchanged_and_copies_changed(self):
        self.write("same")
        self.write("edited", "old")
        self.write("removed")
        mode = self.write("mode")
        self.run_backup()
        self.write("edited", "new!")
        os.unlink(os.path.join(self.src, "removed"))
        os.chmod(mode, 0o600)
        self.assertEqual(self.run_backup("weekly", DAY + ONE_DAY), 0)

        old, new = "daily-2026-12-19", "weekly-2026-12-20"
        self.assertEqual(self.inode(old, "same"), self.inode(new, "same"))
        self.assertNotEqual(self.inode(new, "same"),
                            os.stat(os.path.join(self.src, "same")).st_ino)
        self.assertEqual(self.read(old, "edited"), "old")
        self.assertEqual(self.read(new, "edited"), "new!")
        self.assertNotEqual(self.inode(old, "mode"), self.inode(new, "mode"))
        self.assertEqual(sorted(os.listdir(os.path.join(self.dest, new))),
                         ["edited", "mode", "same"])

    def test_entry_type_changes(self):
        self.write("a")
        self.write("outside/f")
        os.symlink("outside", os.path.join(self.src, "b"))
        self.run_backup()
        os.unlink(os.path.join(self.src, "a"))
        os.unlink(os.path.join(self.src, "b"))
        self.write("a/inner", "1")
        self.write("b/f", "2")
        self.assertEqual(self.run_backup(day=DAY + ONE_DAY), 0)
        self.assertEqual(self.read("daily-2026-12-20", "a/inner"), "1")
        self.assertEqual(self.read("daily-2026-12-20", "b/f"), "2")

    def test_special_file_is_not_a_failure(self):
        os.mkfifo(os.path.join(self.src, "fifo"))
        self.assertEqual(self.run_backup(), 0)
        self.assertIn("特殊ファイル", self.err.getvalue())

    def test_no_hardlink_support(self):
        self.write("f")
        with mock.patch("os.link", side_effect=OSError(errno.EPERM, "no")):
            self.run_backup()
            self.assertEqual(self.run_backup(day=DAY + ONE_DAY), 0)
        self.assertEqual(self.err.getvalue().count("ハードリンクに対応"), 1)
        self.assertNotEqual(self.inode("daily-2026-12-19", "f"),
                            self.inode("daily-2026-12-20", "f"))

    def test_comparison_follows_capabilities(self):
        path = self.write("f")
        os.chmod(path, 0o600)
        os.utime(path, ns=(0, 5_000_000_001))
        first = os.stat(path)
        os.utime(path, ns=(0, 5_000_000_002))
        second = os.stat(path)
        self.assertTrue(dirbackup.is_unchanged(first, first, FULL))
        self.assertFalse(dirbackup.is_unchanged(first, second, FULL))
        self.assertTrue(dirbackup.is_unchanged(
            first, second, FULL._replace(exact_mtime=False)))
        os.utime(path, ns=(0, 5_000_000_001))
        os.chmod(path, 0o644)
        third = os.stat(path)
        self.assertFalse(dirbackup.is_unchanged(first, third, FULL))
        self.assertTrue(dirbackup.is_unchanged(
            first, third, FULL._replace(mode=False)))


class IntervalTest(TestCase):
    def test_next_due(self):
        for kind, last, due in (
                ("daily", "2026-12-31", "2027-01-01"),
                ("weekly", "2026-12-28", "2027-01-04"),
                ("monthly", "2026-11-19", "2026-12-19"),
                ("monthly", "2026-12-31", "2027-01-31"),
                ("monthly", "2027-01-31", "2027-02-28"),
                ("monthly", "2028-01-31", "2028-02-29")):
            with self.subTest(kind=kind, last=last):
                self.assertEqual(
                    dirbackup.next_due(kind, datetime.date.fromisoformat(last)),
                    datetime.date.fromisoformat(due))

    def test_skips_until_due(self):
        for kind, due in (("daily", datetime.date(2026, 12, 20)),
                          ("weekly", datetime.date(2026, 12, 26)),
                          ("monthly", datetime.date(2027, 1, 19))):
            with self.subTest(kind=kind):
                self.run_backup(kind)
                before = self.names()
                self.assertEqual(self.run_backup(kind, due - ONE_DAY), 0)
                self.assertIn(f"{kind}-2026-12-19 (次回は {due} 以降)",
                              self.out.getvalue())
                self.assertEqual(self.names(), before)
                self.assertEqual(self.run_backup(kind, due), 0)
                self.assertIn(f"{kind}-{due}", self.names())

    def test_future_backup_does_not_block(self):
        os.makedirs(os.path.join(self.dest, "weekly-2099-01-01"))
        self.assertEqual(self.run_backup("weekly"), 0)
        self.assertIn("weekly-2026-12-19", self.names())
        self.run_backup("weekly", DAY + ONE_DAY)
        self.assertIn("作成済み", self.out.getvalue())

    def test_second_run_changes_nothing(self):
        self.write("f", "1")
        self.run_backup()
        self.write("f", "22")
        self.assertEqual(self.run_backup(), 0)
        self.assertIn("作成済み", self.out.getvalue())
        self.assertEqual(self.read("daily-2026-12-19", "f"), "1")

    def test_other_kind_on_same_day(self):
        self.run_backup("daily")
        self.assertEqual(self.run_backup("monthly"), 0)
        self.assertEqual(self.names(), ["daily-2026-12-19", "monthly-2026-12-19"])

    def test_leftovers_are_removed(self):
        self.write("f")
        for name in (dirbackup.TMP_NAME, dirbackup.TRASH_NAME):
            os.makedirs(os.path.join(self.dest, name, "ro"))
            os.chmod(os.path.join(self.dest, name, "ro"), 0)
        self.assertEqual(self.run_backup(), 0)
        self.assertEqual(self.names(), ["daily-2026-12-19"])

    def test_waits_for_lock(self):
        os.mkdir(self.dest)
        result = []
        with open(os.path.join(self.dest, dirbackup.LOCK_NAME), "ab") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            thread = threading.Thread(
                target=lambda: result.append(self.run_backup()))
            thread.start()
            thread.join(0.3)
            self.assertTrue(thread.is_alive())
            self.assertEqual(self.names(), [])
        thread.join(10)
        self.assertEqual(result, [0])


class RotationTest(TestCase):
    def test_keeps_newest_across_year_end(self):
        start = datetime.date(2026, 12, 30)
        for i in range(3):
            self.run_backup(day=start + i * ONE_DAY, keep=3)
        self.assertEqual(len(self.names()), 3)
        self.assertEqual(self.run_backup(day=start + 3 * ONE_DAY, keep=3), 0)
        self.assertEqual(self.names(), [
            "daily-2026-12-31", "daily-2027-01-01", "daily-2027-01-02"])
        self.assertIn("削除しました", self.out.getvalue())

    def test_unrelated_names_survive(self):
        names = ["daily-2020-02-30", "daily-2020-01-01.bak", "other",
                 "weekly-2020-01-01"]
        for name in names + ["daily-2020-01-01"]:
            os.makedirs(os.path.join(self.dest, name))
        os.symlink("other", os.path.join(self.dest, "daily-2020-01-02"))
        self.run_backup(keep=1)
        self.assertEqual(self.names(),
                         sorted(names + ["daily-2020-01-02", "daily-2026-12-19"]))

    def test_current_survives_future_dates(self):
        os.makedirs(os.path.join(self.dest, "daily-2099-01-01"))
        self.run_backup(keep=1)
        self.assertEqual(self.names(), ["daily-2026-12-19"])

    def test_removes_read_only_directories(self):
        self.write("ro/f")
        ro = os.path.join(self.src, "ro")
        os.chmod(ro, 0o555)
        self.addCleanup(os.chmod, ro, 0o755)
        self.run_backup(keep=1)
        self.assertEqual(self.run_backup(day=DAY + ONE_DAY, keep=1), 0)
        self.assertEqual(self.names(), ["daily-2026-12-20"])
        os.chmod(os.path.join(self.dest, "daily-2026-12-20", "ro"), 0o755)

    def test_deletion_failure_is_reported(self):
        self.run_backup(keep=1)
        with mock.patch("dirbackup.remove_tree", side_effect=OSError("busy")):
            self.assertEqual(self.run_backup(day=DAY + ONE_DAY, keep=1), 1)
        self.assertIn("daily-2026-12-20", self.names())


class ErrorTest(TestCase):
    def test_invalid_arguments(self):
        for argv in ([], [self.src, self.dest], [self.src, self.dest, "hourly"],
                     ["--keep", "0", self.src, self.dest, "daily"],
                     ["--keep", "x", self.src, self.dest, "daily"]):
            with self.subTest(argv=argv):
                self.assertEqual(self.main(*argv), 2)
        self.assertFalse(os.path.exists(self.dest))

    def test_help_and_version(self):
        self.assertEqual(self.main("--help"), 0)
        self.assertEqual(self.main("--version"), 0)
        self.assertIn(dirbackup.__version__, self.out.getvalue())

    def test_invalid_paths(self):
        file = self.write("file")
        os.symlink(self.src, os.path.join(self.root, "alias"))
        for source, dest in (
                (os.path.join(self.root, "missing"), self.dest),
                (file, self.dest),
                (self.src, file),
                (self.src, self.src),
                (self.src, os.path.join(self.src, "new", "dest")),
                (self.src, self.root),
                (self.src, os.path.join(self.root, "alias", "dest"))):
            with self.subTest(source=source, dest=dest):
                self.assertEqual(self.main(source, dest, "daily"), 2)
                self.assertIn("エラー: ", self.err.getvalue())
        self.assertEqual(sorted(os.listdir(self.root)), ["alias", "src"])
        self.assertEqual(os.listdir(self.src), ["file"])

    def test_main_uses_default_keep(self):
        with mock.patch("dirbackup.run", return_value=0) as run:
            for kind, keep in (("daily", 7), ("weekly", 4), ("monthly", 12)):
                self.main(self.src, self.dest, kind)
                self.assertEqual(run.call_args.args[3], keep)
            self.main("--keep", "3", self.src, self.dest, "daily")
            self.assertEqual(run.call_args.args[3], 3)

    def test_target_name_taken_by_file(self):
        os.mkdir(self.dest)
        today = datetime.date.today().isoformat()
        with open(os.path.join(self.dest, f"daily-{today}"), "w"):
            pass
        self.assertEqual(self.main(self.src, self.dest, "daily"), 1)

    @unittest.skipIf(os.geteuid() == 0, "root can read everything")
    def test_unreadable_entries(self):
        self.write("good")
        bad = self.write("bad")
        bad_dir = os.path.dirname(self.write("bad_dir/f"))
        self.run_backup(keep=1)
        os.utime(bad, (1, 1))
        os.chmod(bad, 0)
        os.chmod(bad_dir, 0)
        self.addCleanup(os.chmod, bad_dir, 0o755)
        self.assertEqual(self.run_backup(day=DAY + ONE_DAY, keep=1), 1)
        self.assertIn("2件", self.err.getvalue())
        self.assertEqual(self.names(), ["daily-2026-12-19", "daily-2026-12-20"])
        self.assertEqual(os.listdir(os.path.join(self.dest, "daily-2026-12-20")),
                         ["good"])

    @unittest.skipIf(os.geteuid() == 0, "root can read everything")
    def test_unreadable_source_root(self):
        os.chmod(self.src, 0)
        self.addCleanup(os.chmod, self.src, 0o755)
        self.assertEqual(self.main(self.src, self.dest, "daily"), 1)
        self.assertEqual(self.names(), [])

    def test_write_failure_aborts_and_can_be_retried(self):
        self.write("f")
        today = datetime.date.today().isoformat()
        with mock.patch("dirbackup.set_attributes",
                        side_effect=OSError(errno.ENOSPC, "No space left")):
            self.assertEqual(self.main(self.src, self.dest, "daily"), 1)
        self.assertEqual(self.names(), [])
        self.assertEqual(self.main(self.src, self.dest, "daily"), 0)
        self.assertEqual(self.names(), [f"daily-{today}"])


if __name__ == "__main__":
    unittest.main()
