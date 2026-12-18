"""The public map accepts named destinations, never arbitrary coordinates or launch commands."""
import re

FLOORS = {'arcade': ('arcade', '1F'), 'sky': ('arcade', '2F'), 'underground': ('arcade', 'B1'),
          'home': ('home', '1F'), 'upper': ('home', '2F'), 'basement': ('home', 'B1')}


def valid_room(key):
    return (isinstance(key, str) and key.partition(':')[0] in FLOORS
            and re.fullmatch(r'[a-z]+:[a-zA-Z0-9_.+-]{1,64}', key) is not None)


LOCATIONS = frozenset(('arcade', 'home', 'vinyl', 'cinema', 'books', 'pizza', 'diner',
                       'arcade-gold', 'arcade-orchard', 'arcade-boardwalk',
                       'arcade-sunset', 'arcade-ocean',
                       'bakery', 'florist', 'clock', 'beacon', 'cafe', 'bikes', 'bridge',
                       'fountain', 'market', 'wheel', 'court', 'fishing', 'sunset', 'eastpier',
                       'sunup', 'solana', 'copperpot', 'bayou', 'bluefin', 'millhouse', 'moonlit',
                       'orchard', 'willowrun', 'meadow', 'splash', 'fields', 'civic', 'pump', 'skatepark',
                       'energy', 'ecc'))


def travel_order(data):
    if set(data) == {'roomId', 'mode'} and data['mode'] in ('walk', 'jump') and valid_room(data['roomId']):
        return {'roomId': data['roomId'], 'mode': data['mode']}
    if (set(data) != {'location', 'mode'} or data['mode'] not in ('walk', 'jump')
            or not isinstance(data['location'], str) or data['location'] not in LOCATIONS):
        raise ValueError('Choose a destination on the map.')
    return {'location': data['location'], 'mode': data['mode']}
