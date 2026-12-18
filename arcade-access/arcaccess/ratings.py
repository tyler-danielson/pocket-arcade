"""Read explicit age classifications without mistaking review scores for ages.

Batocera's MetaData.cpp currently defines ``rating`` as a review score and has
no native ``age``/``ages`` field. The extra tags accepted below are compatible
custom metadata, not a claim that Batocera scrapes age classifications. Bare
numbers are accepted only in ``pegi``, where the rating system is explicit.

Sources (checked 2026-12-05):
https://github.com/batocera-linux/batocera-emulationstation/blob/master/es-app/src/MetaData.cpp
https://github.com/batocera-linux/batocera-emulationstation/blob/master/GAMELISTS.md
https://www.esrb.org/ratings-guide/
https://www.esrb.org/blog/congressional-senate-testimony-from-esrb-president-patricia-vance/
https://pegi.info/what-do-the-labels-mean
"""

import re
import json
from functools import lru_cache
from pathlib import Path
from xml.etree.ElementTree import Element


_TAGS = frozenset(('esrb', 'pegi', 'age', 'ages', 'agerating', 'age_rating'))
_ESRB = {
    'E': (0, 'ESRB E'),
    'EVERYONE': (0, 'ESRB E'),
    'E10+': (10, 'ESRB E10+'),
    'EVERYONE10+': (10, 'ESRB E10+'),
    'T': (13, 'ESRB T'),
    'TEEN': (13, 'ESRB T'),
    'TEEN13+': (13, 'ESRB T'),
    'M': (17, 'ESRB M'),
    'MATURE': (17, 'ESRB M'),
    'MATURE17+': (17, 'ESRB M'),
    'AO': (18, 'ESRB AO'),
    'ADULTSONLY': (18, 'ESRB AO'),
    'ADULTSONLY18+': (18, 'ESRB AO'),
    'EC': (3, 'ESRB EC'),
    'EARLYCHILDHOOD': (3, 'ESRB EC'),
}
_PEGI = frozenset((3, 7, 12, 16, 18))


def _classification(value: str, tag: str) -> tuple[int, str] | None:
    """Require a known system and a complete recognized category."""
    value = value.strip().upper()
    prefix = re.fullmatch(r'(ESRB|PEGI)\s*[:\-]?\s*(.+)', value)
    if prefix:
        system, value = prefix.groups()
        # A contradictory field is not trustworthy age metadata.
        if tag in ('esrb', 'pegi') and system != tag.upper():
            return None
    elif tag in ('esrb', 'pegi'):
        system = tag.upper()
    else:
        return None

    compact = re.sub(r'\s+', '', value)
    if system == 'ESRB':
        return _ESRB.get(compact)
    if re.fullmatch(r'(3|7|12|16|18)\+?', compact):
        age = int(compact.rstrip('+'))
        if age in _PEGI:
            return age, f'PEGI {age}'
    return None


def age_rating(entry: Element | None) -> dict:
    """Return display/filter metadata; this never grants access to a game.

    Known simultaneous classifications use the greatest recommended age, with
    its original rating-system label. This is a conservative filtering choice,
    not a conversion between rating systems. ESRB Everyone uses zero to mean
    all ages, following the current ESRB guide. Rating Pending is not an age.

    Any nonempty unrecognized age value leaves the result Unrated, even beside
    a known lower rating. Original values are retained for inspection. Review
    ``rating``, ``kidgame``, game names, genres and descriptions are never used.
    """
    raw_values = []
    classifications = []
    unknown = False
    if entry is not None:
        for child in entry:
            if child.tag not in _TAGS:
                continue
            raw = ''.join(child.itertext())
            if not raw.strip():
                continue
            raw_values.append(raw)
            # Nested fields are not a supported flat gamelist value.
            if len(child):
                unknown = True
                continue
            for value in re.split(r'[,;/|]', raw):
                result = _classification(value, child.tag)
                if result is None:
                    unknown = True
                else:
                    classifications.append(result)

    result = {'age_min': None, 'age_label': 'Unrated',
              'age_source': ' | '.join(raw_values)}
    if classifications and not unknown:
        age, label = max(classifications, key=lambda item: item[0])
        result.update(age_min=age, age_label=label)
    return result


@lru_cache(maxsize=1)
def _published_ratings():
    records = json.loads(Path(__file__).with_name('published_ratings.json').read_text(encoding='utf-8'))
    return {(item['system'], item['name']): item for item in records}


def catalog_rating(entry: Element | None, system: str, name: str) -> dict:
    """Use a verified exact title/platform fallback only when age metadata is absent."""
    result = age_rating(entry)
    if result['age_source']:
        return result
    published = _published_ratings().get((system, name))
    if published:
        return {key: published[key] for key in ('age_min', 'age_label', 'age_source')}
    return result
