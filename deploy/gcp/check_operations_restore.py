"""Rehearse additive review operations on a disposable database restore.

Usage: python -m deploy.gcp.check_operations_restore BACKUP_SQLITE EMPTY_STAGE_DIR
Source content and credentials are not printed or copied to the repository.
"""
import hashlib
import json
import sqlite3
import sys
from pathlib import Path
from intelligence.store import Store
from intelligence import experiments, operations


def fingerprints(db, tables):
    result = {}
    for name in tables:
        quoted = '"' + name.replace('"', '""') + '"'
        rows = sorted(json.dumps(tuple(r), default=str) for r in db.execute('SELECT * FROM '+quoted))
        result[name] = (len(rows), hashlib.sha256('\n'.join(rows).encode()).hexdigest())
    return result


def main(backup, target):
    target = Path(target)
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    source = sqlite3.connect(Path(backup).resolve().as_uri()+'?mode=ro', uri=True)
    restored = sqlite3.connect(str(target/'intelligence.sqlite3'))
    source.backup(restored); source.close()
    assert restored.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
    tables = [r[0] for r in restored.execute("SELECT name FROM sqlite_master WHERE type='table' AND name!='meta' AND name NOT LIKE 'sqlite_%'")]
    before = fingerprints(restored, tables)
    prior_meta = dict(restored.execute('SELECT key,value FROM meta'))
    restored.close()
    store = Store(target)
    try:
        for _ in range(2):
            experiments.initialize(store); operations.initialize(store)
            assert fingerprints(store.db, tables) == before, 'Existing records changed'
            after_meta = dict(store.db.execute('SELECT key,value FROM meta'))
            assert all(after_meta[k] == v for k,v in prior_meta.items()), 'Existing settings changed'
            assert not store.db.execute('PRAGMA foreign_key_check').fetchall()
            assert store.db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        store.purge(); experiments.expire(store); operations.purge_reports(store)
        assert not store.db.execute('PRAGMA foreign_key_check').fetchall()
        print(json.dumps(dict(migration='passed',repeat_initialization='passed',existing_tables_preserved=len(tables),retention_integrity='passed')))
    finally:store.close()


if __name__ == '__main__':main(*sys.argv[1:])
