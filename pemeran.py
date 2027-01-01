"""Pemeran: tokoh cerita selain tokoh utama (semut, raksasa, putri, dan seterusnya) untuk tema Cerita dan Serial.

Bentuknya ada di mesin2d/pemeran.json. Gemini memilih dari daftar itu, lalu berkas ini memastikan tokoh yang diceritakan memang tampil di layar.
"""
import json
import os
import re

DAFTAR = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mesin2d', 'pemeran.json'), encoding='utf-8'))
MAKS = 4
SUARA = {'id': {'m': ('Charon', 'Puck', 'Fenrir', 'Algieba'), 'f': ('Aoede', 'Sulafat', 'Zephyr', 'Vindemiatrix', 'Kore')},
         'en': {'m': ('am_michael', 'am_fenrir', 'bm_george', 'am_puck'), 'f': ('af_bella', 'bf_emma', 'af_heart')}}


def aktif(ch):
    """Mode Google Flow tidak memakai pemeran, karena gambarnya dibuat pembeli."""
    return ch.get('theme') in ('story', 'serial') and ch.get('render') != 'flow'


def perintah(ch, dongeng, lama=()):
    serial = ch.get('theme') == 'serial'; figur = ', '.join(k if k == v['en'] else f"{k} ({v['en']})" for k, v in DAFTAR.items())
    tetap = 'the host or the best friend' if serial else 'the host'
    return ('\n\nCAST RULES (very important: the viewer must SEE everyone the story talks about; these WIN over the rules for "other" above):'
            f'\n- Add a top-level "cast" to the video: {"1 to" if dongeng else "0 to"} {MAKS} characters that are not {tetap}. Each has "name" (the name used in "say") and "figure" (the drawing that fits best). '
            f'"figure" is exactly one of: {figur}. Every character needs a different figure. If a traditional character is missing in this list, choose the closest one.'
            + (f'\n- Characters from the previous part keep their name and figure: {"; ".join(f"{a} = {b}" for a, b in lama)}.' if lama else '')
            + '\n- Add "star" to every scene: who stands in the main place and performs "action" with "expression": "host" or a cast name.'
            f'\n- "other" is the second character in the scene: none{", friend" if serial else ""} or a cast name. Never use boss, mom or cat.'
            '\n- "speaker" is "star" or "other" when that character says the line out loud in the first person, or "narrator" when the host tells what happens while cast characters act it out.'
            '\n- When "say" mentions a cast character, or that character does something, it MUST be the "star" or the "other" of that same scene. Never talk about somebody who is not visible.'
            '\n- "action" and "expression" belong to the star: if the grasshopper dances, the grasshopper is the star.'
            + ('\n- The host is the storyteller: the star of the first and the last scene only. In ALL other scenes the star is a cast character, and at least 3 scenes show two cast characters together talking to each other.' if dongeng and not serial else
               '\n- At least two thirds of the scenes show a cast character. In 3 to 5 scenes two cast characters, or one alone, act without the two friends; the others show a friend together with a cast character.' if dongeng else
               '\n- Use the cast whenever the story needs somebody else, and let them speak.'))


def _kunci(nama):
    return re.sub(r'^(si|sang|the)\s+', '', re.sub(r'\s+', ' ', str(nama or '')).strip().lower())


def rapikan(v):
    """Cast yang sah: [{name, figure, kunci}]. Nama dan gambar yang kembar dibuang."""
    out = []
    for c in v.get('cast') if isinstance(v.get('cast'), list) else []:
        if not isinstance(c, dict):
            continue
        f, n = str(c.get('figure') or '').strip().lower().replace(' ', '_').replace('-', '_'), re.sub(r'[<>\r\n]+', ' ', str(c.get('name') or '')).strip()[:30]
        if f in DAFTAR and len(_kunci(n)) > 1 and f not in [o['figure'] for o in out] and _kunci(n) not in [o['kunci'] for o in out]:
            out.append({'name': n, 'figure': f, 'kunci': _kunci(n)})
    return out[:MAKS]


def pasang(v, serial=False):
    """Isi star, other, dan speaker tiap adegan menjadi kode yang pasti, lalu tampilkan tokoh yang disebut tapi belum terlihat.

    Hasil: bagian adegan (0 sampai 1) yang menampilkan pemeran."""
    cast = rapikan(v); v['cast'] = cast; nama = {}
    for c in cast:
        nama[c['kunci']] = nama[c['figure']] = c['figure']
    ada = [c['figure'] for c in cast]; pola = [(c['figure'], re.compile(r'(?<!\w)' + re.escape(c['kunci']) + r'(?!\w)', re.I)) for c in cast]

    def kode(x, lain):
        x = _kunci(x); return nama.get(x) or (x if x in lain else None)
    tampil = 0
    for s in v['scenes']:
        star = kode(s.get('star'), ('host',)) or 'host'
        other = kode(s.get('other'), ('none', 'friend', 'boss', 'mom', 'cat') if not cast else ('none', 'friend') if serial else ('none',)) or 'none'
        if other == star:
            other = 'none'
        sp = _kunci(s.get('speaker')); siapa = nama.get(sp)  # Gemini kadang menulis namanya langsung
        sp = 'other' if siapa and siapa == other else 'star' if siapa and siapa == star else 'other' if sp in ('other', 'friend') else 'star' if sp == 'star' else 'narrator'
        tidur = str(s.get('action')).lower() == 'sleep'
        for f in [f for f, p in pola if p.search(str(s['say']))]:
            if f in (star, other):
                continue
            if other == 'none' and not tidur:
                other = f
            elif star == 'host' and sp == 'other':  # yang berbicara tetap di tempatnya, tokoh yang diceritakan mengisi tempat utama
                star = f
            elif other == 'friend':
                other = f
            elif star == 'host' and ada:  # tokoh utama menjadi pencerita di luar layar
                star, sp = f, 'narrator'
        if sp == 'other' and other == 'none':
            sp = 'narrator'
        if sp == 'star' and star == 'host':
            sp = 'narrator'  # tokoh utama di layar: suaranya sama dengan pencerita
        s['star'], s['other'], s['speaker'] = star, other, sp
        tampil += star in ada or other in ada
    return tampil / max(1, len(v['scenes']))


def suara(cast, bahasa, dipakai):
    """Suara tiap pemeran: cocok dengan tokohnya dan sebisa mungkin berbeda satu sama lain."""
    out, habis = {}, set(dipakai)
    for c in cast:
        pilih = SUARA['id' if bahasa == 'id' else 'en'][DAFTAR[c['figure']]['suara']]
        out[c['figure']] = next((s for s in pilih if s not in habis), pilih[len(out) % len(pilih)]); habis.add(out[c['figure']])
    return out
