from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.ratings import age_rating, catalog_rating, _published_ratings


class AgeRatingCase(unittest.TestCase):
    def read(self, fields):
        return age_rating(ET.fromstring(f'<game>{fields}</game>'))

    def test_missing_and_review_scores_are_unrated(self):
        empty = {'age_min': None, 'age_label': 'Unrated', 'age_source': ''}
        self.assertEqual(age_rating(None), empty)
        for fields in ('', '<rating>0.95</rating>', '<rating>18</rating>',
                       '<rating>ESRB E</rating>', '<kidgame>true</kidgame>',
                       '<name>Everyone</name><desc>PEGI 3</desc>',
                       '<age> </age><esrb/>'):
            with self.subTest(fields=fields):
                self.assertEqual(self.read(fields), empty)

    def test_recognized_esrb_categories(self):
        cases = [('E', 0, 'ESRB E'), ('Everyone', 0, 'ESRB E'),
                 ('E10+', 10, 'ESRB E10+'), ('Everyone 10+', 10, 'ESRB E10+'),
                 ('T', 13, 'ESRB T'), ('Teen', 13, 'ESRB T'),
                 ('M', 17, 'ESRB M'), ('Mature 17+', 17, 'ESRB M'),
                 ('AO', 18, 'ESRB AO'), ('Adults Only 18+', 18, 'ESRB AO'),
                 ('EC', 3, 'ESRB EC'), ('Early Childhood', 3, 'ESRB EC')]
        for source, age, label in cases:
            with self.subTest(source=source):
                self.assertEqual(self.read(f'<esrb>{source}</esrb>'),
                                 {'age_min': age, 'age_label': label,
                                  'age_source': source})

    def test_recognized_pegi_categories(self):
        for age in (3, 7, 12, 16, 18):
            with self.subTest(age=age):
                self.assertEqual(self.read(f'<pegi>{age}</pegi>'),
                                 {'age_min': age, 'age_label': f'PEGI {age}',
                                  'age_source': str(age)})
        self.assertEqual(self.read('<pegi>PEGI: 7+</pegi>')['age_min'], 7)

    def test_explicit_labels_in_custom_age_fields(self):
        for tag in ('age', 'ages', 'agerating', 'age_rating'):
            with self.subTest(tag=tag):
                self.assertEqual(self.read(f'<{tag}> esrb: e10+ </{tag}>'),
                                 {'age_min': 10, 'age_label': 'ESRB E10+',
                                  'age_source': ' esrb: e10+ '})
                self.assertEqual(self.read(f'<{tag}>PEGI 12</{tag}>')['age_min'], 12)

    def test_unknown_and_ambiguous_values_never_become_child_safe(self):
        fields = ('<age>3</age>', '<ages>0</ages>', '<age>Everyone</age>',
                  '<esrb>RP</esrb>', '<esrb>Rating Pending Likely Mature 17+</esrb>',
                  '<pegi>!</pegi>', '<pegi>10</pegi>', '<pegi>0</pegi>',
                  '<esrb>PEGI 3</esrb>', '<pegi>ESRB E</pegi>',
                  '<age>CERO A</age>', '<age>USK 0</age>',
                  '<esrb>E - Mild Violence</esrb>', '<esrb>Everyone else</esrb>',
                  '<pegi>7.0</pegi>', '<pegi>-3</pegi>')
        for source in fields:
            with self.subTest(source=source):
                result = self.read(source)
                self.assertIsNone(result['age_min'])
                self.assertEqual(result['age_label'], 'Unrated')
                self.assertTrue(result['age_source'])

    def test_multiple_ratings_choose_highest_and_keep_sources(self):
        self.assertEqual(self.read('<esrb>E</esrb><pegi>12</pegi>'),
                         {'age_min': 12, 'age_label': 'PEGI 12',
                          'age_source': 'E | 12'})
        for separator in ('; ', ', ', ' / ', ' | '):
            source = f'PEGI 12{separator}ESRB T'
            with self.subTest(separator=separator):
                self.assertEqual(self.read(f'<ages>{source}</ages>'),
                                 {'age_min': 13, 'age_label': 'ESRB T',
                                  'age_source': source})

    def test_unrecognized_additional_rating_is_not_silently_discarded(self):
        for fields in ('<esrb>E</esrb><age>unknown</age>',
                       '<ages>ESRB E; CERO Z</ages>',
                       '<pegi>3, bad value</pegi>',
                       '<pegi>3,</pegi>',
                       '<ages><esrb>E</esrb></ages>'):
            with self.subTest(fields=fields):
                self.assertEqual(self.read(fields)['age_label'], 'Unrated')
                self.assertIsNone(self.read(fields)['age_min'])

    def test_xml_is_not_changed(self):
        entry = ET.fromstring('<game><esrb>T</esrb><rating>0.9</rating></game>')
        original = ET.tostring(entry)
        age_rating(entry)
        self.assertEqual(ET.tostring(entry), original)

    def test_published_fallback_requires_exact_title_and_platform(self):
        self.assertEqual(catalog_rating(None, 'steam', 'Super Meat Boy')['age_label'], 'ESRB T')
        for system, name in [('mame', 'Super Meat Boy'), ('steam', 'Super Meat Boy 2'), ('steam', 'King Boo')]:
            self.assertIsNone(catalog_rating(None, system, name)['age_min'])

    def test_explicit_unknown_rating_is_not_hidden_by_published_fallback(self):
        entry = ET.fromstring('<game><age>unknown</age><rating>0.95</rating></game>')
        self.assertIsNone(catalog_rating(entry, 'steam', 'Super Meat Boy')['age_min'])
        entry = ET.fromstring('<game><rating>0.95</rating></game>')
        self.assertEqual(catalog_rating(entry, 'steam', 'Super Meat Boy')['age_min'], 13)

    def test_published_records_have_classifications_and_primary_sources(self):
        for record in _published_ratings().values():
            entry = ET.Element('game')
            ET.SubElement(entry, 'age').text = record['age_label']
            self.assertEqual(age_rating(entry)['age_min'], record['age_min'])
            self.assertTrue(record['age_source'].startswith('https://'))


if __name__ == '__main__':
    unittest.main()
