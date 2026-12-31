#!/usr/bin/python3

import json
import csv
import operator
import base64
import os.path
import sys
import requests
import urllib.request, urllib.error, urllib.parse
from bs4 import BeautifulSoup
import time
import decimal
import iiab.iiab_lib as iiab

# requires
# pip3 install beautifulsoup4
# apt install python3-lxml

verbose = False
if len(sys.argv) > 1:
    if sys.argv[1] in ('-v'):
        verbose = True

WWROOT = "{{ doc_root }}"
jsonPath = "{{ iiab_config_dir }}"
iiab_zim_cat_url = "{{ iiab_zim_cat_url }}"

kiwix_include_community = {{ kiwix_include_community | default(True) | bool }}
kiwix_include_zimit = False # check for tag _sw:yes

# for testing
#WWROOT = "/library/www/html"
#jsonPath = "/etc/iiab"
#iiab_zim_cat_url = 'https://raw.githubusercontent.com/iiab-share/iiab-content/main/catalogs/iiab-zim-cat.json'

# As of Jan 1, 2022
# no zims were observed not to have _videos tag, so magic date logic no longer needed
# some zims were observed not to have date attribute

# timeframe inclusion of videos
magicDate = "2017-07"

zimCat = {}
zims = {}

# input file

kiwix_catalog_sources = [
    {"url": "https://library.kiwix.org/catalog/v2/entries?count=-1", "required": True, "is_community": False}
]
if kiwix_include_community:
    kiwix_catalog_sources.append({
        "url": "https://community.library.kiwix.org/catalog/v2/entries?count=-1",
        "required": False,
        "is_community": True,
    })

kiwix_catalog = jsonPath + "/kiwix_catalog.json"

if verbose:
    print("Starting xml download from Kiwix")

zims = []
for cfg in kiwix_catalog_sources:
    try:
        r = requests.get(cfg["url"])
        r.raise_for_status()
    except Exception as e:
        print("Catalog fetch error:", e)
        if cfg["required"]:
            sys.stdout.write("GET-KIWIX-CAT ERROR - Failed to get Catalog")
            sys.stdout.flush()
            sys.exit(1)
        print("WARNING: Skipping optional catalog", cfg["url"])
        continue

    if verbose:
        print("Parsing xml downloads from " + cfg["url"])
    for entry in BeautifulSoup(r.content, "lxml-xml").find_all("entry"):
        zims.append((entry, cfg["is_community"]))

# read our zim catalog
# no try catch as mask our bugs

if verbose:
    print("Reading Our Catalog")

url_handle = urllib.request.urlopen(iiab_zim_cat_url)
iiab_zim_cat_json = url_handle.read()
url_handle.close()
iiab_zim_cat = json.loads(iiab_zim_cat_json)


zimCount = 0

def main():
    global portable_list, zimCount
    zimCount = 0

    if verbose:
        print("Starting of processing xml download from Kiwix to " + kiwix_catalog)

    # go through zims in zim directory and change url to portable if no ftindex
    zim_dict = {}
    for zim, is_community in zims:
        id = zim.find('id').text.split(':')[2]
        zim_attr = parse_root_attr(zim, is_community=is_community)
        if zim_attr['uses_socket_workers'] and not kiwix_include_zimit: # skip service workers for now
            continue

        if len(zim_attr['language'].split(',')) > 1:
            zim_attr['language'] = 'mul' # for now use mul pseudo language cod

        zimCount += 1
        zim_dict[id] = zim_attr

    # now merge our own zim catalog
    if verbose:
        print("Starting of processing our zim catalog into " + kiwix_catalog)
    for zim_id in iiab_zim_cat:
        zim_attr = parse_attr(iiab_zim_cat[zim_id])
        # fix up any fields
        zim_attr['category'] = zim_attr['creator'] # need to match zim_functions.js
        zim_attr['source'] = 'IIAB' # steal field no longer used for portable
        zim_dict[zim_id] = zim_attr

    zimCat['download_date'] = time.strftime("%Y-%m-%d.%H:%M:%S")
    zimCat['zims'] = zim_dict

    if verbose:
        print("Ready to write " + kiwix_catalog)

    with open(kiwix_catalog, 'w') as fp:
        json.dump(zimCat, fp)

    if verbose:
        print("Finished writing to " + kiwix_catalog)

    sys.stdout.write("SUCCESS")
    sys.stdout.flush()
    sys.exit(0)

def parse_root_attr(entity, is_community=False):
    # definitely a shortcut to have a separate function for parsing the OPDS catalog
    # we should revisit this

    # zim catalog keys
    # dict_keys(['path', 'title', 'description', 'language', 'creator', 'publisher', 'name', 'tags', 'date', 'url', 'articleCount', 'mediaCount', 'size', 'download_url', 'file_ref', 'perma_ref', 'category', 'sequence', 'has_embedded_index', 'has_details', 'has_pictures', 'has_videos', 'uses_socket_workers', 'source'])


    zim = entity
    zim_attr = {}
    has_embedded_index = False
    has_details = False
    has_pictures = False
    has_videos = False
    uses_socket_workers = False
    source = "zims"

    zim_attr['title'] = zim.find('title').text.strip()
    zim_attr['description'] = zim.find('summary').text.strip()
    # zim_attr['language'] = zim.find('language').text.strip()

    for attr in ['language', 'name', 'publisher', 'flavour']:
        el = zim.find(attr)
        zim_attr[attr] = el.text.strip() if el and el.text else ''

    zim_attr['date'] = zim.find('updated').text.strip().split('T')[0]

    tags = zim.find('tags').text.split(';')
    tag_dict = {}
    for tag in tags:
        pair = tag.split(':')
        tag_dict[pair[0]] = pair[1] if len(pair) == 2 else None

    # messy to have tags and tag_dict, but makes parsing easier

    if '_ftindex:yes' in tags:
        has_embedded_index = True
    else:
        has_embedded_index = False

    if '_pictures:yes' in tags:
        has_pictures = True
    else:
        has_pictures = False

    if '_videos:yes' in tags:
        has_videos = True
    else:
        has_videos = False

    if '_details:yes' in tags:
        has_details = True
    else:
        has_details = False

    if '_sw:yes' in tags:
        uses_socket_workers = True
    else:
        uses_socket_workers = False


    url = zim.find('link', type = "application/x-zim")['href']
    zim_attr['url'] = url
    urlSlash = url.split('/')
    urlEnd = urlSlash[-1] # last element
    fileRef = urlEnd.split('.zim')[0] # true for both internal and external index
    permaRef = iiab.calc_zim_perma_ref(zim_attr['url'])

    size = zim.find('link', type = "application/x-zim")['length']
    # size = str(round(int(size) / 1024)) # size in K - not sure if fits in 32 bit OS
    size = str(round(decimal.Decimal(size) / 1024)) # size in K

    # not sure what is the best source for category - explicit element or tags

    if is_community:
        category = "Community"
    else:
        category = tag_dict.get("_category") or (urlSlash[4].replace("_", " ") if len(urlSlash) > 4 else "Other")
        category = category.title()

    zim_attr['creator'] = zim.find('author').text.strip()
    # category = attributes['creator'] not a good choice now

    sequence = 8 - (4 * has_videos + 2 * has_pictures + 1 * has_details)
    downloadUrl = url.replace(".zim.meta4", ".zim")

    # print zimCount, attributes['language'], attributes['title'], attributes['description']

    if 'description' in zim_attr:
        zim_attr['description'] = zim_attr['description'].replace('"', '&quot;') # replace quotes that break parsing

    zim_attr['articleCount'] = zim.find('articleCount').text.strip()
    zim_attr['mediaCount'] = zim.find('mediaCount').text.strip()


    zim_attr['download_url'] = downloadUrl
    zim_attr['size'] = size
    zim_attr['file_ref'] = fileRef
    zim_attr['perma_ref'] = permaRef
    zim_attr['category'] = category
    zim_attr['sequence'] = sequence
    zim_attr['has_embedded_index'] = has_embedded_index
    zim_attr['has_details'] = has_details
    zim_attr['has_pictures'] = has_pictures
    zim_attr['has_videos'] = has_videos
    zim_attr['uses_socket_workers'] = uses_socket_workers
    zim_attr['source'] = source
    return(zim_attr)

def parse_attr(attributes):

    zimAttr = {}
    has_embedded_index = False
    has_details = True
    has_pictures = True
    has_videos = True
    source = "zims"

    lang = attributes['language']
    category = attributes['creator']

    tags = attributes['tags'].split(';') if 'tags' in attributes else []
    if '_ftindex:yes' in tags:
        has_embedded_index = True

    if 'nodet' in tags:
        has_details = False
        has_pictures = False
        has_videos = False

    if 'nopic' in tags:
        has_pictures = False
        has_videos = False

    if 'novid' in tags:
        has_videos = False
    if attributes['date'] < magicDate:
        has_videos = False

    url = attributes['url']
    permaRef = iiab.calc_zim_perma_ref(url)

    urlSlash = url.split('/')
    urlEnd = urlSlash[-1] # last element
    fileRef = urlEnd.split('.zim')[0] # true for both internal and external index
    permaRef = iiab.calc_zim_perma_ref(url)
    category = urlSlash[4].replace('_',' ').title()
    sequence = 8 - (4 * has_videos + 2 * has_pictures + 1 * has_details)

    downloadUrl = url.replace(".zim.meta4", ".zim")

    # print zimCount, attributes['language'], attributes['title'], attributes['description']
    for key in attributes:
        if key not in ['id','favicon','faviconMimeType']:
            zimAttr[key] = attributes[key]
    if 'description' in zimAttr:
        zimAttr['description'] = zimAttr['description'].replace('"', '&quot;') # replace quotes that break parsing
    zimAttr['download_url'] = downloadUrl
    zimAttr['file_ref'] = fileRef
    zimAttr['perma_ref'] = permaRef
    zimAttr['category'] = category
    zimAttr['sequence'] = sequence
    zimAttr['has_embedded_index'] = has_embedded_index
    zimAttr['has_details'] = has_details
    zimAttr['has_pictures'] = has_pictures
    zimAttr['has_videos'] = has_videos
    zimAttr['source'] = source
    return(zimAttr)

if __name__ == "__main__":
    main()
