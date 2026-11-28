"""Rehearse scorecard migration on a disposable restore, never the live directory.

Usage: python -m deploy.gcp.check_scorecard_restore BACKUP_SQLITE EMPTY_STAGE_DIR
Only counts and pass/fail are printed; source text and secrets stay on the host.
"""
import hashlib
import json
import sqlite3
import sys
from pathlib import Path
from intelligence.store import Store
from intelligence import scorecards


def fingerprints(db):
    result = {}
    for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type='table'"):
        if name == 'meta' or name.startswith(('sqlite_', 'sc_')):
            continue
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
    before = fingerprints(restored)
    prior_meta = dict(restored.execute('SELECT key,value FROM meta'))
    restored.close()
    store = Store(target)
    try:
        scorecards.initialize(store)
        scorecards.sync_groups(store, 'live')
        groups = [tuple(r) for r in store.db.execute('SELECT * FROM sc_groups ORDER BY id')]
        scorecards.initialize(store)
        scorecards.sync_groups(store, 'live')
        assert groups == [tuple(r) for r in store.db.execute('SELECT * FROM sc_groups ORDER BY id')]
        assert before == fingerprints(store.db), 'Existing research records changed during migration'
        after_meta = dict(store.db.execute('SELECT key,value FROM meta'))
        assert all(after_meta[k] == v for k,v in prior_meta.items()), 'Existing configuration changed'
        assert not store.db.execute('PRAGMA foreign_key_check').fetchall()
        assert store.db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        # Exercise retention only on the disposable restore, never on the backup.
        store.purge()
        assert not store.db.execute('PRAGMA foreign_key_check').fetchall()
        print(json.dumps({'migration':'passed','repeat_initialization':'passed',
            'existing_tables_preserved':{k:v[0] for k,v in before.items()},
            'review_groups_created':len(groups),'retention_integrity':'passed'}))
    finally:
        store.close()


if __name__ == '__main__':
    main(*sys.argv[1:])
