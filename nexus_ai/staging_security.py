"""Fail-closed local staging profile; not a replacement for a private VPN or IAM."""
from __future__ import annotations
import hmac
import os
import stat
from pathlib import Path

READ_PATHS = frozenset(('/api/health', '/api/data/archive-status',
                        '/api/predictions/archive', '/api/predictions/archive/performance'))
WRITE_PATHS = frozenset(('/api/predictions/archive/cycle', '/api/predictions/archive/resolve'))


def environment():
    value = os.environ.get('NEXUS_ENV', 'development')
    if value not in ('development', 'staging', 'production'):
        raise ValueError('NEXUS_ENV must be development, staging or production')
    if value == 'production':
        raise ValueError('production profile is not implemented')
    return value


def _private_directory(directory: Path):
    if not directory.is_absolute() or directory.resolve() != directory:
        raise ValueError('private directory must be an absolute path without symlinks')
    st = directory.stat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) & 0o077:
        raise ValueError('private directory must be owned by the service user and inaccessible to group/others')


def _private_file(path: Path, *, must_exist: bool):
    if not path.is_absolute() or path.name in ('', '.', '..'):
        raise ValueError('absolute private file path required')
    _private_directory(path.parent)
    try:
        st = path.lstat()
    except FileNotFoundError:
        if must_exist: raise ValueError('required private file missing')
        return
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) & 0o077:
        raise ValueError('private file must be a regular owner-only file')


def read_token(name: str) -> str:
    raw_path = os.environ.get(name, '')
    if not raw_path:
        raise ValueError(name + ' required')
    path = Path(raw_path)
    _private_file(path, must_exist=True)
    # Path and containing directory are service-user controlled. This does not
    # defend against a compromised service account or hostile root.
    value = path.read_text(encoding='ascii').strip()
    if not 43 <= len(value) <= 256 or any(ord(c) < 33 or ord(c) > 126 for c in value):
        raise ValueError('token must be 43..256 printable non-whitespace ASCII characters')
    return value


def validate_staging():
    if environment() != 'staging':
        raise ValueError('staging profile required')
    reader = read_token('NEXUS_STAGING_READER_TOKEN_FILE')
    operator = read_token('NEXUS_STAGING_OPERATOR_TOKEN_FILE')
    if hmac.compare_digest(reader, operator):
        raise ValueError('reader and operator tokens must differ')
    db, archive = os.environ.get('NEXUS_DB', ''), os.environ.get('NEXUS_HISTORY_DB', '')
    if not db or not archive:
        raise ValueError('staging requires separate persistent NEXUS_DB and NEXUS_HISTORY_DB')
    a, b = Path(db), Path(archive)
    _private_file(a, must_exist=False)
    _private_file(b, must_exist=True)
    if a == b or (a.exists() and os.path.samefile(a, b)):
        raise ValueError('staging ledger and archive must be separate files')
    os.umask(0o077)


def role_for(token: str) -> str | None:
    if not isinstance(token, str) or len(token) > 256 or any(ord(c) > 126 or ord(c) < 33 for c in token):
        return None
    reader, operator = read_token('NEXUS_STAGING_READER_TOKEN_FILE'), read_token('NEXUS_STAGING_OPERATOR_TOKEN_FILE')
    # Always compare both, even if the first matches.
    reader_match = hmac.compare_digest(token, reader)
    operator_match = hmac.compare_digest(token, operator)
    if hmac.compare_digest(reader, operator):
        return None
    return 'operator' if operator_match else 'reader' if reader_match else None
