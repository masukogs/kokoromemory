import unittest, tempfile, sqlite3, json, stat
from pathlib import Path
from backup_db import backup

class BackupTests(unittest.TestCase):
    def test_live_wal_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp)/'live.db', Path(tmp)/'backup.db'
            with sqlite3.connect(src) as c:
                c.execute('PRAGMA journal_mode=WAL')
                c.execute('CREATE TABLE snapshot (id INTEGER PRIMARY KEY,data TEXT)')
                c.execute('INSERT INTO snapshot VALUES (1,?)',(json.dumps({'room':{'secret':42}}),))
                c.commit()
                backup(src,dst)
                c.execute('UPDATE snapshot SET data=?',('{}',)); c.commit()
                with sqlite3.connect(dst) as d:
                    self.assertEqual(json.loads(d.execute('SELECT data FROM snapshot').fetchone()[0]),{'room':{'secret':42}})
                self.assertEqual(stat.S_IMODE(dst.stat().st_mode),0o600)
                with self.assertRaises(FileExistsError): backup(src,dst)
                with self.assertRaises(FileExistsError): backup(src,src)
    def test_invalid_and_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,dst=Path(tmp)/'live.db',Path(tmp)/'backup.db'
            with self.assertRaises(sqlite3.Error): backup(src,dst)
            self.assertFalse(src.exists()); self.assertFalse(dst.exists())
            with sqlite3.connect(src) as c: c.execute('CREATE TABLE unrelated (id INTEGER)')
            with self.assertRaises(sqlite3.Error): backup(src,dst)
            self.assertFalse(dst.exists())
