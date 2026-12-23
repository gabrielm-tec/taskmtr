# SPDX-License-Identifier: GPL-3.0-or-later
"""Task Meter translations. English (US) is the source language."""
import gettext
import os
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent/'locale'
SETTING = Path(os.getenv('XDG_CONFIG_HOME') or Path.home()/'.config')/'taskmtr'/'language'


def catalogs():
    result = {'en_US': gettext.NullTranslations()}
    for file in sorted(ROOT.glob('*/LC_MESSAGES/taskmtr.mo')):
        code = file.parent.parent.name
        if code == 'en_US' or not re.fullmatch(r'[a-z]{2,3}(?:_[A-Za-z0-9]+)*',code):
            continue
        try:
            with file.open('rb') as stream:
                result[code] = gettext.GNUTranslations(stream)
        except (OSError, ValueError, LookupError, EOFError, struct.error, IndexError):
            continue
    return result


def resolve(preference, available, env):
    if preference != 'auto':
        return preference if preference in available else 'en_US'
    locale = next((env[k] for k in ('LC_ALL','LC_MESSAGES','LANG') if env.get(k)), '')
    base = locale.split('.')[0]
    if base in ('C','POSIX'):
        return 'en_US'
    for name in (env.get('LANGUAGE','')+':'+locale).split(':'):
        code = name.split('.')[0].split('@')[0].replace('-','_')
        if not re.fullmatch(r'[a-zA-Z]{2,3}(?:_[a-zA-Z0-9]+)*',code):
            continue
        parts = code.split('_')
        lang = parts[0].lower()
        normalized = '_'.join([lang]+[v.upper() if len(v)==2 else v.title() for v in parts[1:]])
        for key in (normalized,lang):
            if key in available:
                return key
        if lang=='en':
            return 'en_US'
        variants = [k for k in available if k.startswith(lang+'_')]
        if len(variants)==1:
            return variants[0]
    return 'en_US'


AVAILABLE = catalogs()
try:
    preference = SETTING.read_text('utf8').strip()
except (OSError,UnicodeError):
    preference = 'auto'
if preference not in AVAILABLE:
    preference = 'auto'
current = resolve(preference,AVAILABLE,os.environ)
tr = AVAILABLE[current].gettext


def save(code):
    if code not in AVAILABLE and code!='auto':
        raise ValueError(code)
    SETTING.parent.mkdir(parents=True,exist_ok=True)
    SETTING.write_text(code,encoding='utf8')


def language_name(code):
    return AVAILABLE[code].info().get('x-language-name', 'English (United States)' if code=='en_US' else code)

