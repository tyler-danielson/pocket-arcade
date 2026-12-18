"""Build disposable EmulationStation views without rewriting original gamelists."""
import copy
import hashlib
import json
import logging
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
from .common import atomic_json, game_id
from .artwork import cover_url
from .game_metadata import IMAGES
from .ratings import catalog_rating
from .favorites import Favorites, projected_filename
from .nas_library import library_catalog

ROOT = Path('/userdata/system/arcade-access')
ES = Path('/userdata/system/configs/emulationstation')
BASE = Path('/usr/share/emulationstation/es_systems.cfg')
MARKER = 'es_systems_arcade_access.cfg'
LOCKSCREEN = Path(__file__).resolve().parent.parent/'lockscreen'


def definitions(base=BASE, es=ES, originals=None):
    result = {}
    main = es/'es_systems.cfg'
    paths = [main if main.exists() else base] + sorted(es.glob('es_systems_*.cfg'))
    for path in paths:
        if path.name == MARKER:
            continue
        source = originals.get(str(path)) if originals else None
        root = ET.fromstring(source) if source is not None else ET.parse(path).getroot()
        for system in root.findall('system'):
            name = system.findtext('name')
            if not name:
                continue
            target = result.setdefault(name, ET.Element('system'))
            for child in system:
                old = target.find(child.tag)
                if old is not None:
                    target.remove(old)
                target.append(copy.deepcopy(child))
    return result


def catalog(systems):
    result = {}
    for system, definition in systems.items():
        raw = definition.findtext('path', '')
        folder = Path(os.path.expanduser(raw))
        if not raw or not folder.is_absolute() or not folder.is_dir() or not str(folder).startswith('/userdata/roms/'):
            continue
        extensions = set(definition.findtext('extension', '').lower().split())
        metadata = {}
        try:
            for entry in ET.parse(folder/'gamelist.xml').getroot().findall('game'):
                relative = entry.findtext('path', '')
                candidate = (folder/relative).absolute()
                try:
                    rel = candidate.relative_to(folder).as_posix()
                except ValueError:
                    continue
                if '..' in Path(rel).parts:
                    continue
                metadata[rel] = entry
        except (OSError, ET.ParseError):
            pass
        for directory, dirs, files in os.walk(folder, followlinks=False):
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('images','videos','manuals','media')]
            candidates = files + [d for d in dirs if Path(d).suffix.lower() in extensions]
            dirs[:] = [d for d in dirs if Path(d).suffix.lower() not in extensions]
            for filename in candidates:
                if filename.startswith('.') or Path(filename).suffix.lower() not in extensions:
                    continue
                path = Path(directory)/filename
                rel = path.relative_to(folder).as_posix()
                entry = metadata.get(rel)
                if entry is not None and entry.findtext('hidden', '').lower() == 'true':
                    continue
                identity = game_id(system, rel)
                title = entry.findtext('name', path.stem) if entry is not None else path.stem
                result[identity] = {"id": identity, "system": system,
                                    "system_name": definition.findtext('fullname', system),
                                    "relative": rel, "path": str(path),
                                    "name": title,
                                    "cover_url": cover_url(identity, entry, folder),
                                    **catalog_rating(entry, system, title),
                                    "metadata": ET.tostring(entry, encoding='unicode') if entry is not None else ''}
    return result


class Views:
    def __init__(self, root=ROOT, es=ES, base=BASE):
        self.root, self.es, self.base = Path(root), Path(es), Path(base)
        self.root.mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.root/'originals.json'
        self.manifest = json.loads(self.manifest_path.read_text()) if self.manifest_path.exists() else {}
        self.systems = definitions(self.base, self.es, self.manifest.get('configs') if (self.es/MARKER).exists() else None)
        self._read_games()
        self.favorites = Favorites(self.root, self.es)
        self.error = None

    def preflight(self):
        errors = []
        if not Path('/tmp/es-resume.fifo').exists():
            errors.append('EmulationStation resume pipe is unavailable')
        if not Path('/boot/postshare.sh').exists() or 'arcade-access' not in Path('/boot/postshare.sh').read_text():
            errors.append('Early locked-start hook is not installed')
        for name, definition in self.systems.items():
            if not definition.findtext('path', ''):
                continue
            try:
                self.command(name)
            except ValueError as e:
                errors.append(str(e))
        return {"ready": not errors, "errors": errors, "games": len(self.games)}

    def command(self, system):
        raw = self.systems[system].findtext('command', '')
        tokens = shlex.split(raw)
        split = next((i for i,t in enumerate(tokens) if '%' in t or t.startswith('-')), len(tokens))
        prefix = tokens[:split]
        if not prefix or any(x in raw for x in (';', '&&', '|', '`', '$(')):
            raise ValueError('Unsupported launcher for ' + system)
        return prefix, tokens[split:]

    def _read_games(self):
        self.original_games = catalog(self.systems)
        self.games, self.library_revision = library_catalog(self.root, self.systems, self.original_games)

    def refresh_catalog(self):
        self.systems = definitions(self.base, self.es, self.manifest.get('configs') if (self.es/MARKER).exists() else None)
        self._read_games()
        return self.games

    def backup(self):
        if self.manifest and (self.es/MARKER).exists():
            return
        if self.manifest:
            atomic_json(self.root/'backups'/('baseline-'+str(time.time_ns())+'.json'),self.manifest)
        paths = [self.es/'es_systems.cfg', *self.es.glob('es_systems_*.cfg')]
        configs = {str(p):p.read_text() for p in paths if p.exists() and p.name != MARKER}
        self.manifest = {"configs": configs, "settings": (self.es/'es_settings.cfg').read_text(),
                         "batocera": Path('/userdata/system/batocera.conf').read_text(),
                         "created": time.time()}
        atomic_json(self.manifest_path, self.manifest)

    def prepare(self, allowed, label, login_destination='all_games', favorite_profile=None):
        if login_destination not in ('all_games', 'systems'):
            raise ValueError('Invalid login destination')
        favorite_profile = favorite_profile if allowed else None
        selected = self.favorites.selected(favorite_profile, self.games) if favorite_profile else set()
        identity = hashlib.sha256(json.dumps(sorted(allowed)).encode()).hexdigest()[:20]
        if favorite_profile:
            identity += '-profile-' + hashlib.sha256(favorite_profile.encode()).hexdigest()[:20]
        if allowed and login_destination == 'systems':
            identity += '-systems'
        folder = self.root/'views'/identity
        folder.mkdir(parents=True, exist_ok=True)
        grouped, records = {}, []
        for gid in allowed:
            game = self.games.get(gid)
            if game:
                grouped.setdefault(game['system'], []).append(game)
        for system, entries in grouped.items():
            directory = folder/system
            directory.mkdir(exist_ok=True)
            tree = ET.Element('gameList')
            for game in entries:
                original = Path(game['path'])
                if game.get('launch_stub'):
                    # Keep ES's menu link valid offline, even before the first play.
                    original = Path(game['launch_stub'])
                    if original.resolve() != original:
                        raise ValueError('Invalid on-demand menu path.')
                    original.parent.mkdir(parents=True, exist_ok=True)
                    original.touch(exist_ok=True)
                linkname = projected_filename(game['id'], original.suffix, favorite_profile)
                link = directory/linkname
                if link.is_symlink() and Path(os.readlink(link)) != original:
                    # The ID stays fixed when a managed game changes storage.
                    replacement = directory/('.source-' + str(time.time_ns()))
                    replacement.symlink_to(original)
                    os.replace(replacement, link)
                elif not link.is_symlink():
                    link.symlink_to(original, target_is_directory=not game.get('storage') and original.is_dir())
                entry = ET.fromstring(game['metadata']) if game['metadata'] else ET.Element('game')
                for tag, text in [('path', './'+linkname), ('name', game['name'])]:
                    child = entry.find(tag)
                    if child is None:
                        child = ET.SubElement(entry, tag)
                    child.text = text
                # Original native favorites belong to the original menu. Only the
                # selected profile's durable choices may enter this projection.
                for child in list(entry.findall('favorite')):
                    entry.remove(child)
                ET.SubElement(entry, 'favorite').text = 'true' if game['id'] in selected else 'false'
                for tag in IMAGES + ('video', 'manual', 'magazine'):
                    child = entry.find(tag)
                    if child is not None and child.text and not child.text.startswith('/'):
                        child.text = str(Path(self.systems[system].findtext('path'))/child.text)
                tree.append(entry)
                records.append({'id': game['id'], 'system': system, 'file': linkname})
            self.write_xml(directory/'gamelist.xml', tree)
        status = folder/'arcade_access'
        status.mkdir(exist_ok=True)
        (status/'status.access').write_text('Arcade Access status only; not a game.\n')
        tree = ET.Element('gameList')
        item = ET.SubElement(tree,'game')
        ET.SubElement(item,'path').text = './status.access'
        ET.SubElement(item,'name').text = label
        ET.SubElement(item,'desc').text = 'Use the touchscreen to unlock or manage access. Your games and saves are unchanged.'
        self.write_xml(status/'gamelist.xml', tree)
        if not allowed:
            # A ROM-directory theme overrides only this disposable locked system.
            # Nonempty projections retain the owner's selected theme unchanged.
            for name in ('theme.xml', 'arcade-night.svg'):
                shutil.copy2(LOCKSCREEN/name, status/name)
        if favorite_profile:
            self.favorites.record(folder, favorite_profile, records)
        return folder

    @staticmethod
    def write_xml(path, tree):
        temporary = Path(str(path)+'.access-tmp')
        ET.ElementTree(tree).write(temporary, encoding='utf-8', xml_declaration=True)
        os.replace(temporary, path)

    def _restore_lock_screen_settings(self, tree):
        saved = self.manifest.get('lock_screen_settings')
        if saved is None:
            return False
        for child in list(tree):
            if child.get('name') == 'ScreenSaverTime':
                tree.remove(child)
        for source in saved:
            tree.append(ET.fromstring(source))
        return True

    def _finish_lock_screen_restore(self):
        self.manifest.pop('lock_screen_settings', None)
        atomic_json(self.manifest_path, self.manifest)

    def _restore_favorites_settings(self, tree):
        saved = self.manifest.get('favorites_settings')
        if saved is None:
            return False
        for child in list(tree):
            if child.get('name') == 'SaveGamelistsOnExit':
                tree.remove(child)
        for source in saved:
            tree.append(ET.fromstring(source))
        return True

    def settings(self, admin, locked=False, login_destination='all_games', first_system=None, favorite_profile=None):
        if login_destination not in ('all_games', 'systems'):
            raise ValueError('Invalid login destination')
        if not locked and login_destination == 'systems' and first_system not in self.systems:
            raise ValueError('No allowed system is available for the menu')
        startup = 'arcade_access' if locked else first_system if login_destination == 'systems' else 'all'
        path = self.es/'es_settings.cfg'
        tree = ET.parse(path).getroot()
        if 'favorites_settings' not in self.manifest:
            # This setting was not owned by older deployments: preserve its actual
            # first-change value, including absence, rather than the old baseline.
            self.manifest['favorites_settings'] = [ET.tostring(child, encoding='unicode') for child in tree
                                                   if child.get('name') == 'SaveGamelistsOnExit']
            atomic_json(self.manifest_path, self.manifest)
        for child in list(tree):
            if child.get('name') == 'SaveGamelistsOnExit':
                tree.remove(child)
        restored = False
        if locked:
            if 'lock_screen_settings' not in self.manifest:
                self.manifest['lock_screen_settings'] = [ET.tostring(child, encoding='unicode') for child in tree
                                                        if child.get('name') == 'ScreenSaverTime']
                # Save before changing XML, so recovery can restore even after a crash.
                atomic_json(self.manifest_path, self.manifest)
            for child in list(tree):
                if child.get('name') == 'ScreenSaverTime':
                    tree.remove(child)
        else:
            restored = self._restore_lock_screen_settings(tree)
        values = {'UIMode': ('string','Full' if admin else 'Kiosk'),
                  'UIMode_passkey': ('string',self.manifest.setdefault('passkey',os.urandom(32).hex())),
                  'CollectionSystemsAuto': ('string','' if locked else 'all,favorites' if favorite_profile else 'all'),
                  'CollectionSystemsCustom': ('string',''),
                  'SaveGamelistsOnExit': ('bool','true'),
                  'StartupSystem': ('string',startup),
                  'StartupOnGameList': ('bool','true' if locked or login_destination == 'all_games' else 'false'),
                  'LastSystem': ('string',startup),
                  'ShowHiddenGames': ('bool','false')}
        if locked:
            values['ScreenSaverTime'] = ('int', '0')
        for name, (tag,value) in values.items():
            child = next((e for e in tree if e.get('name') == name),None)
            if child is None:
                child = ET.SubElement(tree,tag, name=name)
            child.set('value',value)
        self.write_xml(path,tree)
        if restored:
            self._finish_lock_screen_restore()

    def install_view(self, folder, admin=False, login_destination='all_games', favorite_profile=None):
        if login_destination not in ('all_games', 'systems'):
            raise ValueError('Invalid login destination')
        locked = (folder/'arcade_access'/'theme.xml').is_file()
        projected = sorted(name for name in self.systems if (folder/name/'gamelist.xml').is_file())
        first_system = projected[0] if projected else None
        if not locked and login_destination == 'systems' and first_system is None:
            raise ValueError('No allowed system is available for the menu')
        self.backup()
        overlay = ET.Element('systemList')
        for name, definition in self.systems.items():
            if not definition.findtext('path',''):
                continue
            prefix, args = self.command(name)
            entry = ET.SubElement(overlay,'system')
            ET.SubElement(entry,'name').text = name
            ET.SubElement(entry,'path').text = str(self.root/'active'/name)
            ET.SubElement(entry,'command').text = 'python3 ' + str(self.root/'current'/'gate.py') + ' --system-key ' + shlex.quote(name) + ' -- ' + ' '.join(args)
        status = ET.SubElement(overlay,'system')
        for tag,value in {'name':'arcade_access','fullname':'Arcade Access','path':str(self.root/'active'/'arcade_access'),
                          'extension':'.access','command':'/bin/false','platform':'ignore','theme':'ports'}.items():
            ET.SubElement(status,tag).text = value
        # Patch existing custom overrides too: merge ordering must not create an unguarded path.
        byname = {s.findtext('name'):s for s in overlay.findall('system')}
        for file, source in self.manifest['configs'].items():
            tree = ET.fromstring(source)
            for system in tree.findall('system'):
                replacement = byname.get(system.findtext('name'))
                if replacement is not None:
                    for tag in ('path','command'):
                        child = system.find(tag)
                        if child is None:
                            child = ET.SubElement(system,tag)
                        child.text = replacement.findtext(tag)
            self.write_xml(Path(file),tree)
        self.write_xml(self.es/MARKER,overlay)
        temporary = self.root/'active-next'
        if temporary.is_symlink():
            temporary.unlink()
        temporary.symlink_to(folder, target_is_directory=True)
        os.replace(temporary, self.root/'active')
        self.settings(admin, locked=locked, login_destination=login_destination, first_system=first_system,
                      favorite_profile=favorite_profile)
        self.retroarch_restrictions(not admin)
        atomic_json(self.root/'commands.json', {name:self.command(name)[0] for name in self.systems if self.systems[name].findtext('path','')})

    def retroarch_restrictions(self, restricted):
        path = Path('/userdata/system/batocera.conf')
        keys = ['global.retroarch.'+k for k in ('kiosk_mode_enable','menu_show_load_content','menu_show_load_core',
                'menu_show_online_updater','menu_show_configurations','menu_show_settings')]
        lines = [line for line in path.read_text().splitlines() if line.split('=',1)[0].strip() not in keys]
        original = [line for line in self.manifest['batocera'].splitlines() if line.split('=',1)[0].strip() in keys]
        lines.extend([key+'='+('true' if key.endswith('kiosk_mode_enable') else 'false') for key in keys] if restricted else original)
        temporary = path.with_suffix('.access-tmp')
        temporary.write_text('\n'.join(lines)+'\n')
        os.replace(temporary,path)

    def restore(self):
        if not self.manifest:
            return
        for path, source in self.manifest['configs'].items():
            Path(path).write_text(source)
        marker = self.es/MARKER
        if marker.exists():
            marker.unlink()
        path = self.es/'es_settings.cfg'
        tree, original = ET.parse(path).getroot(), ET.fromstring(self.manifest['settings'])
        keys = {'UIMode','UIMode_passkey','CollectionSystemsAuto','CollectionSystemsCustom','StartupSystem','StartupOnGameList','LastSystem','ShowHiddenGames'}
        for child in list(tree):
            if child.get('name') in keys:
                tree.remove(child)
        for child in original:
            if child.get('name') in keys:
                tree.append(copy.deepcopy(child))
        restored = self._restore_lock_screen_settings(tree)
        favorites_restored = self._restore_favorites_settings(tree)
        self.write_xml(path,tree)
        if restored:
            self._finish_lock_screen_restore()
        if favorites_restored:
            self.manifest.pop('favorites_settings', None)
            atomic_json(self.manifest_path, self.manifest)
        self.retroarch_restrictions(False)

    def transition(self, allowed, admin, enabled, login_destination='all_games', favorite_profile=None):
        if login_destination not in ('all_games', 'systems'):
            raise ValueError('Invalid login destination')
        subprocess.run(['/etc/init.d/S31emulationstation','suspend'],check=True,timeout=8,stdout=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if subprocess.run(['pidof','emulationstation'],stdout=subprocess.DEVNULL).returncode:
                    break
                time.sleep(.1)
            else:
                raise ValueError('The main menu did not suspend. No view was changed.')
            # ES flushes metadata on exit. Preserve the outgoing owner before any
            # replacement can overwrite a reused projection folder.
            self.favorites.capture_active()
            if enabled:
                folder = self.prepare(allowed, 'Ready to play' if allowed else 'Scan a card or enter PIN',
                                      login_destination, favorite_profile)
                self.install_view(folder,admin,login_destination,favorite_profile)
            else:
                self.restore()
        finally:
            subprocess.run(['/etc/init.d/S31emulationstation','resume'],check=True,timeout=8,stdout=subprocess.DEVNULL)

    def boot_locked(self):
        config = json.loads((self.root/'config.json').read_text())
        if config.get('enabled'):
            try:
                self.favorites.capture_active()
            except (OSError, ValueError) as error:
                self.error = 'Favorites recovery deferred: ' + str(error)
                logging.warning(self.error)
                try:
                    self.favorites.defer_active(error)
                except (OSError, ValueError) as deferred:
                    # Keep the outgoing folder/recovery files intact, even if the
                    # pending pointer cannot be saved. Boot must still lock.
                    self.error += '; pending capture could not be saved: ' + str(deferred)
                    logging.error(self.error)
            self.install_view(self.prepare([], 'Scan a card or enter PIN'),False)
