"""Create a private, consistent SQLite backup without stopping the server."""
import argparse
import os
import sqlite3
from pathlib import Path
from contextlib import closing
import json

def check(conn):
    if conn.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
        raise ValueError('SQLite integrity check failed')
    row = conn.execute('SELECT data FROM snapshot WHERE id=1').fetchone()
    if row is not None and not isinstance(json.loads(row[0]), dict):
        raise ValueError('Invalid room snapshot')

def backup(source, destination):
    source, destination = Path(source).resolve(), Path(destination).absolute()
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro', uri=True, timeout=10)) as src:
        fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        try:
            with closing(sqlite3.connect(destination)) as dst:
                src.backup(dst)
                check(dst)
        except BaseException:
            destination.unlink(missing_ok=True)
            raise

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('destination', type=Path)
    a = p.parse_args()
    backup(a.source, a.destination)
    print('PASS: private SQLite backup created and checked')
if __name__ == '__main__':
    main()
