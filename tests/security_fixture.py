"""Ephemeral local test credentials; not usable outside the test process."""
import os
import tempfile
from pathlib import Path
from unittest.mock import patch


def install(case):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    directory = Path(tmp.name); directory.chmod(0o700)
    # Test-only fixed strings, never production credentials.
    reader, operator = 'r'*48, 'o'*48
    for name, token in (('reader', reader), ('operator', operator)):
        p = directory / name
        p.write_text(token); p.chmod(0o600)
    environment = patch.dict(os.environ, {'NEXUS_ENV':'development',
        'NEXUS_STAGING_READER_TOKEN_FILE':str(directory/'reader'),
        'NEXUS_STAGING_OPERATOR_TOKEN_FILE':str(directory/'operator')})
    environment.start(); case.addCleanup(environment.stop)
    return reader, operator
