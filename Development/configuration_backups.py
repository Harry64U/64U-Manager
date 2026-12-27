# SPDX-License-Identifier: GPL-2.0-or-later
"""Local partial inventories, operator-reviewed session restores and recovery points."""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from hashlib import sha256
import hmac
import json
import os
import re
from urllib.parse import quote, unquote, urlsplit

import profiles
from backup_schema import FIELDS
from configuration_safety import RecoveryError, same_state
from configurations import TURBO_TUNING_MODES
from live_fs import StorageError
from settings import save_json_settings
from settings_catalogue import API_VERSION, FIRMWARE_VERSION, STATUS, describe

FORMAT = '64u-manager.configuration/1'
MAX_BYTES = 128 * 1024
SOCKETS = 'SID Sockets Configuration'
BOARD = 'U64 Specific Settings'
CART = 'C64 and Cartridge Settings'
UI = 'User Interface Settings'
DRIVES = {'Drive A Settings': 'a', 'Drive B Settings': 'b'}
PRIVATE = {'Network Settings', 'WiFi settings', 'Ethernet Settings', 'Data Streams'}
PROTECTED = {'UserPort Power Enable', 'System Mode', 'Digital Video Mode', 'HDMI Scan Resolution',
             'RAM Expansion Unit', 'REU Size', 'Map Ultimate Audio $DF20-DFFF', 'IEC printer', 'Bus ID',
             'Drive', 'Drive Type', 'Drive Bus ID'}
SECRET = os.urandom(32)
_pending = ContextVar('configuration_snapshot', default=None)


def policy(category, key):
    if category in PRIVATE or FIELDS[category][key] is None:
        return 'Excluded', 'Private, connectivity, path or free-text field. No value stored. Record separately.'
    if (category,key) in STATUS:
        return 'Read only', 'Reported by the device. Cannot be restored.'
    if category == SOCKETS:
        return 'Read only', 'Review power, capacitors and resistor separately for the installed chip.'
    if key in PROTECTED:
        return 'Read only', 'Use the dedicated controls to review hardware, memory, display or bus dependencies.'
    if key not in profiles.FIELDS.get(category, ()):
        return 'Read only', describe(category, key, profiles.FIELDS)['limitation']
    if category in DRIVES:
        return 'Conditional', 'Requires the same drive model and number, with no mounted disk.'
    if category == profiles.SID:
        return 'Conditional', 'Requires two positively identified empty sockets.'
    if category == BOARD and key in ('Turbo Control','CPU Speed','Badline Timing','SuperCPU Detect (D0BC)'):
        return 'Conditional', 'Requires compatible Turbo mode and timing choices. Review software requirements.'
    return 'Restorable', 'Session setting. Requires matching machine, firmware and live choices.'


def valid(category, key, value):
    spec = FIELDS[category][key]
    if isinstance(spec, tuple):
        return type(value) is int and spec[0] <= value <= spec[1]
    return isinstance(spec, list) and type(value) is str and value in spec


def digest(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def text(value):
    return value if type(value) is str and 0 < len(value) <= 100 and value.isprintable() else None


def machine(request):
    info = request('GET', '/v1/info', 'backup machine identity')
    identity = None
    for key in ('unique_id','ethernet_mac','wifi_mac'):
        value = info.get(key)
        if type(value) not in (int,str):
            continue
        raw = re.sub(r'[:.\s-]', '', str(value)).lower()
        if (re.fullmatch('[a-z0-9]{6,128}',raw) and raw not in ('unknown','unavailable','undefined')
                and set(raw) not in ({'0'}, {'f'}) and (key == 'unique_id' or re.fullmatch('[a-f0-9]{12}',raw))):
            identity = digest([key,raw])
            break
    return dict(product=text(info.get('product')), firmware=text(info.get('firmware_version')),
                machine=identity)


def read_category(request, category):
    if category in PRIVATE:
        return {}
    payload = request('GET', '/v1/configs/'+quote(category,safe='')+'/*', 'backup settings', allow_missing=True)
    report = payload.get(category) if isinstance(payload,dict) else None
    return report if isinstance(report,dict) else {}


def hardware(settings):
    return {'model':settings[BOARD]['C64U Model'],
            'detectedSids':[settings[SOCKETS][f'SID Detected Socket {i}'] for i in (1,2)],
            'configuredDrives':[settings[c]['Drive Type'] for c in DRIVES]}


def inventory(request, version, kind):
    device = machine(request)
    try:
        api = text(request('GET','/v1/version','backup API version').get('version'))
    except (StorageError, OSError):
        api = None
    metadata, settings = {}, {}
    for category, keys in FIELDS.items():
        try:
            report = read_category(request,category)
        except (StorageError, OSError):
            report = {}
        values = settings[category] = {}
        for key in keys:
            field = report.get(key)
            value = field.get('current') if isinstance(field,dict) else None
            values[key] = value if valid(category,key,value) and category not in PRIVATE else None
            if isinstance(field,dict) and values[key] is not None:
                metadata[category,key] = field
    if not any(v is not None for group in settings.values() for v in group.values()):
        raise StorageError('No supported settings could be read. Check the connection before continuing.')
    if machine(request) != device:
        raise StorageError('Machine identity changed during capture. Refresh and try again.')
    doc = dict(format=FORMAT, kind=kind, created=datetime.now(timezone.utc).isoformat(),
               manager=version, api=api, **device, hardware=hardware(settings), partial=True, settings=settings)
    return doc, metadata


def summary(doc):
    values = doc['settings']
    count = sum(v is not None for group in values.values() for v in group.values())
    return {**{k:v for k,v in doc.items() if k != 'settings'}, 'id':digest(doc), 'partial':True,
            'count':count, 'total':sum(map(len,FIELDS.values())), 'model':values[BOARD]['C64U Model'],
            'sids':[values[SOCKETS][f'SID Detected Socket {n}'] for n in (1,2)],
            'drives':[values[c]['Drive Type'] for c in DRIVES]}


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def require(condition):
    if not condition:
        raise ValueError


def decode(raw):
    """Never trust coverage, write policy, paths or field names provided by a client."""
    try:
        require(isinstance(raw,str) and len(raw.encode()) <= MAX_BYTES)
        envelope = json.loads(raw, object_pairs_hook=unique)
        require(type(envelope) is dict and set(envelope) == {'backup','sha256'})
        doc = envelope['backup']
        require(type(doc) is dict and set(doc) == {'format','created','manager','kind','product','firmware',
                                                   'api','machine','hardware','partial','settings'})
        require(doc['format']==FORMAT and doc['kind'] in ('Manual','Before change','Before restore'))
        require(digest(doc)==envelope['sha256'])
        require(text(doc['created']) and datetime.fromisoformat(doc['created']).tzinfo is not None)
        require(text(doc['manager']))
        for key in ('product','firmware','api'):
            require(doc[key] is None or text(doc[key]))
        require(doc['machine'] is None or re.fullmatch('[a-f0-9]{64}',doc['machine']))
        settings = doc['settings']
        require(type(settings) is dict and settings.keys()==FIELDS.keys())
        for category,keys in FIELDS.items():
            items = settings[category]
            require(type(items) is dict and items.keys()==keys.keys())
            for key,value in items.items():
                require(value is None or (category not in PRIVATE and valid(category,key,value)))
        require(doc['partial'] is True and doc['hardware']==hardware(settings))
        require(summary(doc)['count'])
        return doc
    except (ValueError,TypeError,OverflowError,RecursionError,KeyError) as error:
        raise StorageError('Invalid backup. Check the format, checksum, timestamp and all 213 settings.') from error


class Archive:
    def __init__(self, settings_path):
        self.folder = settings_path.parent / 'configuration-backups'

    def check_folder(self):
        if self.folder.is_symlink():
            raise StorageError('Check the backup directory. Symbolic links are unsupported.')

    def read(self, identifier):
        self.check_folder()
        if not isinstance(identifier,str) or not re.fullmatch('[0-9a-f]{64}',identifier):
            raise StorageError('Select a valid backup.')
        path = self.folder / (identifier+'.json')
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
            raise StorageError('Backup missing or invalid. Select another backup.')
        try:
            doc = decode(path.read_bytes().decode('utf-8'))
        except UnicodeError as error:
            raise StorageError('Invalid backup encoding. Select a UTF-8 backup.') from error
        if digest(doc) != identifier:
            raise StorageError('The stored backup changed. Select another backup.')
        return doc

    def save(self, doc):
        self.check_folder()
        identifier = digest(doc)
        body = dict(backup=doc, sha256=identifier)
        decode(json.dumps(body))
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = self.folder / (identifier+'.json')
        if not path.exists():
            save_json_settings(path, body)
        return summary(self.read(identifier))

    def listing(self):
        self.check_folder()
        records, damaged = [], 0
        for path in self.folder.glob('*.json'):
            try:
                records.append(summary(self.read(path.stem)))
            except (StorageError, OSError, UnicodeError):
                damaged += 1
        return dict(backups=sorted(records,key=lambda r:r['created'],reverse=True), damaged=damaged)


def compatible(source, live):
    for key in ('product','firmware','api','machine','model'):
        if not source[key] or not live[key] or source[key] != live[key]:
            return 'Comparison only. Missing or different '+key+' identity.'
    if (live['product'],live['firmware'],live['api']) != ('C64 Ultimate',FIRMWARE_VERSION,API_VERSION):
        return 'Comparison only. This machine or firmware has not been qualified.'
    if None in live['sids'] or source['sids'] != live['sids']:
        return 'Comparison only. Socket identification is missing or has changed.'
    return ''


def permission(category, key, value, field):
    if (not field or field.get('readOnly') or field.get('readonly') or field.get('writable') is False
            or not valid(category,key,value)):
        return False
    if type(value) is int:
        return (type(field.get('min')) is int and type(field.get('max')) is int
                and field['min'] <= value <= field['max'])
    return isinstance(field.get('values'),list) and value in field['values']


def drive_available(request, category):
    try:
        drive = profiles.drive_status(request)[DRIVES[category]]
        return not (drive['image_file'] or drive['image_path'])
    except (KeyError,TypeError,StorageError,OSError):
        return False


def comparison(source, live, metadata, request):
    old, now = summary(source), summary(live)
    saved = request is None
    blocked = 'Comparing two saved backups. Choose Current machine to restore.' if saved else compatible(old,now)
    if not blocked and live['settings'][UI]['Auto Save Config'] not in ('No','Ask'):
        blocked = 'Set native Auto Save Config to No or Ask and compare again.'
    rows = []
    for category, keys in FIELDS.items():
        proposed, actual = source['settings'][category], live['settings'][category]
        dependency = ''
        if category in DRIVES and not blocked:
            if (any(proposed[k] is None or actual[k]!=proposed[k] for k in profiles.DRIVE_IDENTITY)
                    or not drive_available(request,category)):
                dependency = 'Check matching drive settings and eject mounted media first.'
        if category == profiles.SID and now['sids'] != ['None','None']:
            dependency = 'Physical socket state prevents SID routing restore.'
        for key in keys:
            status, reason = policy(category,key)
            value, current = proposed[key], actual[key]
            writable = status in ('Restorable','Conditional')
            if status != 'Excluded' and (current is None or value is None):
                status, reason, writable = 'Unavailable', 'Missing or unsupported reading. Kept unchanged.', False
            if writable and not saved:
                field = metadata.get((category,key))
                if not all(permission(category,key,v,field) for v in (current,value)):
                    status, reason, writable = 'Read only', 'Live firmware cannot verify both choices.', False
            if (category == BOARD and key in ('CPU Speed','Badline Timing','SuperCPU Detect (D0BC)')
                    and proposed[profiles.TURBO] not in TURBO_TUNING_MODES
                    and actual[profiles.TURBO] not in TURBO_TUNING_MODES):
                reason, writable = 'Review Turbo mode separately before restoring tuning.', False
            if dependency and writable:
                reason, writable = dependency, False
            rows.append(dict(category=category,key=key,current=current,proposed=value,status=status,reason=reason,
                             eligible=bool(writable and not blocked and current!=value)))
    # Bind the preview to all observed settings, including eligibility and dependency changes.
    context = [old['id'],now['machine'],now['firmware'],now['api'],rows,blocked]
    token = hmac.digest(SECRET,digest(context).encode(),'sha256').hex() if not blocked else None
    return dict(source=old,current=now,rows=rows,blocked=blocked,token=token)


def check_target(request, baseline):
    if machine(request) != {k:baseline[k] for k in ('machine','product','firmware')}:
        raise StorageError('Machine identity changed. Check the selected machine.')
    if request('GET','/v1/version','backup version guard').get('version') != baseline['api']:
        raise StorageError('API version changed.')
    for category, keys in ((BOARD,['C64U Model']), (SOCKETS,[f'SID Detected Socket {i}' for i in (1,2)])):
        report = read_category(request,category)
        for key in keys:
            if report.get(key,{}).get('current') != baseline['settings'][category][key]:
                raise StorageError('Model or socket detection changed. Compare again.')
    profiles.session_guard(request)


def live_values(report, keys):
    return {key: report.get(key,{}).get('current') for key in keys}


def write_step(request, baseline, category, edits, expected, attempted=None):
    check_target(request, baseline)
    report = read_category(request,category)
    if not same_state(live_values(report,expected), expected):
        raise StorageError('A selected setting changed independently.')
    if category in DRIVES:
        if not drive_available(request,category) or any(
                report.get(k,{}).get('current') != baseline['settings'][category][k]
                for k in profiles.DRIVE_IDENTITY):
            raise StorageError('Drive state changed. Check the mounted media.')
    for key,value in edits.items():
        if not all(permission(category,key,v,report.get(key)) for v in (value,expected[key])):
            raise StorageError('The firmware no longer permits this change.')
    if attempted is not None:
        attempted.append((category,edits))
    profiles.apply_settings(request,{category:edits})


def verify(request, settings):
    for category, items in settings.items():
        if not same_state(live_values(read_category(request,category),items),items):
            raise StorageError('Readback mismatch in '+category+'.')


def restore(request, archive, before, plan, args):
    selected = args.get('categories')
    if (not plan['token'] or args.get('confirmed') is not True or args.get('token') != plan['token']
            or not isinstance(selected,list) or not selected or not all(isinstance(c,str) for c in selected)
            or len(set(selected)) != len(selected)):
        raise StorageError(plan['blocked'] or 'Settings or selection changed. Compare again before restoring.')
    original, proposed = {}, {}
    for row in plan['rows']:
        category, key = row['category'], row['key']
        if category in selected and row['eligible']:
            original.setdefault(category,{})[key] = row['current']
            proposed.setdefault(category,{})[key] = row['proposed']
    if set(selected) != set(proposed):
        raise StorageError('Only categories with eligible differences can be restored.')
    check_target(request,before)
    snapshot = archive.save(before)
    attempted = []
    # Keep neighboring fields under observation, but never overwrite independent edits.
    baseline = {c:{k:v for k,v in before['settings'][c].items() if v is not None} for c in original}
    state = {c:dict(v) for c,v in baseline.items()}
    try:
        for change in profiles.restore_steps(original,proposed):
            category, edits = next(iter(change.items()))
            write_step(request,before,category,edits,state[category],attempted)
            state[category].update(edits)
        check_target(request,before)
        verify(request,state)
    except (StorageError,OSError,KeyError,ValueError,TypeError,AttributeError) as failure:
        if not attempted:
            raise StorageError('Safety check failed before the first write. No values applied. Compare again.') from failure
        ref = snapshot['id'][:12]
        message = StorageError('Restore interrupted. Recovery snapshot '+ref+'.')
        try:
            for category, edits in reversed(attempted):
                check_target(request,before)
                live = live_values(read_category(request,category),edits)
                undo = {}
                for key,value in live.items():
                    prior = original[category][key]
                    if type(value) is not type(prior) or value not in (prior,edits[key]):
                        raise StorageError('A value changed independently.')
                    if value != prior:
                        undo[key] = prior
                if undo:
                    write_step(request,before,category,undo,live)
            check_target(request,before)
            verify(request,baseline)
        except (StorageError,OSError,TypeError,KeyError,AttributeError,ValueError) as error:
            raise RecoveryError(message,'unverified',proposed,
                                'Rollback unverified. Stop further changes, check machine identity and the native menu, '
                                'then compare the recovery snapshot. Restore only verified differences.') from error
        raise RecoveryError(message,'verified',proposed,
                            'Original selected values restored and verified. Compare again before retrying.') from failure
    return dict(verified=sum(map(len,proposed.values())),snapshot=snapshot['id'],categories=list(proposed))


def command(action, args, archive, request, version):
    if action == 'backup-list':
        return archive.listing()
    if action == 'backup-import':
        return archive.save(decode(args.get('text')))
    if action == 'backup-export':
        doc = archive.read(args.get('id'))
        return dict(backup=doc,sha256=digest(doc))
    if action == 'backup-create':
        return archive.save(inventory(request,version,'Manual')[0])
    source = archive.read(args.get('id'))
    if action == 'backup-compare' and args.get('other'):
        return comparison(source,archive.read(args['other']),{},None)
    if action not in ('backup-compare','backup-restore') or args.get('other'):
        raise StorageError('Select Current machine to restore.')
    before, metadata = inventory(request,version,'Before restore')
    plan = comparison(source,before,metadata,request)
    if action == 'backup-compare':
        return plan
    return restore(request,archive,before,plan,args)


@contextmanager
def protect_changes(archive, version, transport):
    """Per request, defer capture until the first actual configuration mutation."""
    token = _pending.set(dict(archive=archive, version=version, transport=transport, saved=False))
    try:
        yield
    finally:
        _pending.reset(token)


def before_write(host, method, path, body=None):
    job = _pending.get()
    if not job or method not in ('POST','PUT') or not (
            path in ('/v1/configs', '/v1/configs:save_to_flash') or path.startswith('/v1/configs/')):
        return
    if job.get('failed'):
        raise StorageError('Configuration snapshot failed. No further writes allowed for this operation.')

    def read(verb, route, service, **opts):
        return job['transport'](host,verb,route,service,**opts)
    try:
        if not job['saved']:
            doc, _ = inventory(read,job['version'],'Before change')
            job['archive'].save(doc)
            job['saved'] = doc
        # Do not permit a partial read to hide the prior value of a writable field.
        fields = []
        if isinstance(body,dict):
            fields = [(c,k) for c,items in body.items() if isinstance(items,dict) for k in items]
        elif method == 'PUT':
            route = urlsplit(path).path.split('/')
            if len(route) == 5:
                fields = [(unquote(route[3]),unquote(route[4]))]
        for c,k in fields:
            if k in FIELDS.get(c,{}) and policy(c,k)[0] in ('Restorable','Conditional'):
                if job['saved']['settings'][c][k] is None:
                    raise StorageError('Missing original setting.')
    except (StorageError,OSError,KeyError,ValueError,TypeError,AttributeError) as error:
        if job['saved']:
            # A previous step may require rollback using other captured fields.
            raise StorageError('Original setting unavailable in the snapshot. Compare before proceeding.') from error
        job['failed'] = True
        raise StorageError('Pre-change snapshot failed. Check local storage and machine access before retrying.') from error
