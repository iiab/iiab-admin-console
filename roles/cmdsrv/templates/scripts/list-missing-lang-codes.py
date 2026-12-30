#!/usr/bin/python3

"""
List the language codes in the Kiwix catalog that are missing from lang_codes.json
"""

import argparse
import json
import xml.etree.ElementTree as ET
import requests

KIWIX_LANGUAGES_URL = 'https://library.kiwix.org/catalog/v2/languages'
LANG_CODES_URL = ('https://raw.githubusercontent.com/iiab/iiab/master/'
                  'roles/www_base/files/html/assets/lang_codes.json')
ATOM = '{http://www.w3.org/2005/Atom}'
DC = '{http://purl.org/dc/terms/}'
THREADING = '{http://purl.org/syndication/thread/1.0}'

def main():
    args = parse_args()
    lang_codes = read_lang_codes(args.lang_file)

    kiwix_langs = get_kiwix_languages()
    missing = [lang for lang in kiwix_langs if lang['code'] not in lang_codes]
    missing.sort(key=lambda lang: (-lang['zim_count'], lang['code']))

    print('Code  ZIMs  Name')
    for lang in missing:
        print('%-5s %4d  %s' % (lang['code'], lang['zim_count'], lang['name']))
    print('%d of %d Kiwix language codes are missing from %s' %
          (len(missing), len(kiwix_langs), args.lang_file or LANG_CODES_URL))

def read_lang_codes(lang_file):
    if lang_file:
        with open(lang_file, 'r', encoding='utf8') as f:
            return json.load(f)
    response = requests.get(LANG_CODES_URL, timeout=60)
    response.raise_for_status()
    return response.json()

def get_kiwix_languages():
    response = requests.get(KIWIX_LANGUAGES_URL, timeout=60)
    response.raise_for_status()
    languages = []
    for entry in ET.fromstring(response.content).iterfind(ATOM + 'entry'):
        languages.append({
            'code': entry.findtext(DC + 'language'),
            'name': entry.findtext(ATOM + 'title'),
            'zim_count': int(entry.findtext(THREADING + 'count'))
        })
    if not languages:
        raise SystemExit('No languages found at ' + KIWIX_LANGUAGES_URL)
    return languages

def parse_args():
    parser = argparse.ArgumentParser(
        description='List Kiwix catalog language codes missing from lang_codes.json.')
    parser.add_argument('lang_file', nargs='?',
                        help='check this lang_codes.json instead of the one in iiab/iiab master')
    return parser.parse_args()

if __name__ == "__main__":
    main()
