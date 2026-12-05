"""Conservative adapter capability inventory, not a provider endorsement."""

# These are implemented mappings or API interfaces, not verified entitlements,
# contract identities, provider coverage guarantees or successful connections.
CAPABILITIES = [
    {'source':'BINANCE_PUBLIC','asset_classes':['CRYPTO'],
     'instruments':['BTCUSDT.SPOT','ETHUSDT.SPOT'], 'archive_support':'HOURLY_SPOT',
     'coverage':'Bounded latest windows; explicit range backfill implemented; listing history and availability unverified',
     'resolutions':['1h'], 'update_frequency':'Operator scheduled', 'authentication':'None for public endpoint',
     'rate_limits':'Provider-controlled; verify current limits; backfill pacing and HTTP 429 retry budget apply',
     'restrictions':'Spot only; no cross-venue substitution; access and terms unverified'},
    {'source':'KRAKEN_PUBLIC','asset_classes':['CRYPTO'],
     'instruments':['BTCUSDT.SPOT','ETHUSDT.SPOT'], 'archive_support':'HOURLY_LATEST_WINDOW',
     'coverage':'Bounded latest window; optional raw-receipt capture; no full backfill', 'resolutions':['1h'],
     'update_frequency':'Operator scheduled', 'authentication':'None for public endpoint',
     'rate_limits':'Provider-controlled; verify current limits; HTTP 429 retry budget applies',
     'restrictions':'Separate venue and source; pair identity and terms unverified'},
    {'source':'STOOQ','asset_classes':['FX','ETF','EQUITY','FIXED_INCOME'],
     'instruments':['EURUSD.SPOT','GBPUSD.SPOT','USDJPY.SPOT','SPY.US','AAPL.US','MSFT.US','AGG.US'],
     'archive_support':'NOT_INTEGRATED', 'coverage':'Daily interface only, coverage unknown', 'resolutions':['daily'],
     'update_frequency':'Unknown', 'authentication':'None in existing adapter',
     'rate_limits':'Provider-controlled; unknown',
     'restrictions':'Mappings, session close, adjustment policy, entitlements and publication times unverified; ETF is not a bond'},
    {'source':'CBOE_DELAYED','asset_classes':['OPTION'], 'instruments':[], 'archive_support':'NOT_INTEGRATED',
     'coverage':'Option-chain interface only; coverage unknown', 'resolutions':[], 'update_frequency':'Unknown',
     'authentication':'None in existing adapter', 'rate_limits':'Unknown',
     'restrictions':'Unofficial interface; option contract identity and delay must be verified'},
    {'source':'FRED','asset_classes':['FIXED_INCOME'], 'instruments':['UST10Y.YIELD'],
     'archive_support':'NOT_INTEGRATED', 'coverage':'Series interface only; coverage unknown', 'resolutions':['series-dependent'],
     'update_frequency':'Series-dependent', 'authentication':'API key', 'rate_limits':'Unknown',
     'restrictions':'Yield is a macro series, not bond OHLCV; publication and revision times require verification'},
    {'source':'EDGAR','asset_classes':['FUNDAMENTALS'], 'instruments':[], 'archive_support':'NOT_INTEGRATED',
     'coverage':'Company facts interface; not market bars', 'resolutions':[], 'update_frequency':'Filing-dependent',
     'authentication':'No key; identifying user agent required', 'rate_limits':'Provider-controlled; verify current limits',
     'restrictions':'Fundamentals only; no market prices or archive integration'},
]


def capabilities(conn=None):
    results = []
    for item in CAPABILITIES:
        row = dict(item)
        row.update({'last_successful_acquisition':None, 'last_failed_acquisition':None, 'last_attempt':None,
                    'health':'UNKNOWN_NO_RECORDED_ATTEMPT', 'reliability':'UNVERIFIED'})
        if conn is not None:
            last = conn.execute('SELECT attempted_ts,status FROM acquisition_attempts WHERE source=? ORDER BY id DESC LIMIT 1', (item['source'],)).fetchone()
            success = conn.execute("SELECT attempted_ts FROM acquisition_attempts WHERE source=? AND status='OK' ORDER BY id DESC LIMIT 1", (item['source'],)).fetchone()
            failed = conn.execute("SELECT attempted_ts FROM acquisition_attempts WHERE source=? AND status='FAILED' ORDER BY id DESC LIMIT 1", (item['source'],)).fetchone()
            if failed:
                row['last_failed_acquisition'] = failed[0]
            if last:
                row['last_attempt'] = {'timestamp':last[0], 'status':last[1]}
                row['health'] = 'LAST_RECORDED_ATTEMPT_' + last[1] + '_CURRENT_UNKNOWN'
            if success:
                row['last_successful_acquisition'] = success[0]
        results.append(row)
    return results


def unsupported_archive_instruments():
    from .instruments import all_instruments
    archived = {i for p in CAPABILITIES if p['archive_support'] in ('HOURLY_SPOT', 'HOURLY_LATEST_WINDOW') for i in p['instruments']}
    return [{'instrument_id': i.instrument_id, 'asset_class': i.asset_class,
             'status': 'NO_ARCHIVE_ACQUISITION_MAPPING',
             'reason': 'Contract, calendar, source and/or archive integration not verified.'}
            for i in all_instruments() if i.instrument_id not in archived]
