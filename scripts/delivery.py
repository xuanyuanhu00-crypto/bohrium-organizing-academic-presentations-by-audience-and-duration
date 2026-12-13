#!/usr/bin/env python3
"""Render the actual editable deck and validate the requested final result."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import unicodedata
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile


SLIDES_NS = '{http://schemas.openxmlformats.org/presentationml/2006/main}'


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as temp:
        staged = Path(temp.name)
        json.dump(data, temp, ensure_ascii=False, indent=2)
        temp.write('\n')
    try:
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command):
    completed = subprocess.run([str(item) for item in command], capture_output=True,
                               text=True, errors='replace', timeout=120)
    if completed.returncode:
        detail = (completed.stderr or completed.stdout).strip()
        raise ValueError(f'{Path(command[0]).name} returned {completed.returncode}: {detail}')
    return (completed.stdout or completed.stderr).strip()


def native_structure(deck):
    with ZipFile(deck) as package:
        content = ElementTree.fromstring(package.read('ppt/presentation.xml'))
    slides = content.find(SLIDES_NS + 'sldIdLst')
    canvas = content.find(SLIDES_NS + 'sldSz')
    if slides is None or len(slides) == 0 or canvas is None:
        raise ValueError('PPTX has no active slides or declares no canvas')
    dimensions = tuple(int(canvas.attrib[attr]) / 12700 for attr in ('cx', 'cy'))
    return len(slides), dimensions


def office_export(deck, directory, renderer):
    office = shutil.which('soffice') or shutil.which('libreoffice')
    if renderer == 'powerpoint':
        shell = shutil.which('pwsh') or shutil.which('powershell')
        if shell is None:
            raise ValueError('PowerShell is required for PowerPoint export')
        pdf = directory / (deck.stem + '.pdf')
        version = run([shell, '-NoProfile', '-File', Path(__file__).with_name('render_powerpoint.ps1'),
                       '-Deck', deck, '-Pdf', pdf])
    elif office:
        version = run([office, '--version'])
        run([office, '-env:UserInstallation=' + (directory / 'profile').as_uri(), '--headless',
             '--convert-to', 'pdf', '--outdir', directory, deck])
        pdf = directory / (deck.stem + '.pdf')
    else:
        raise ValueError('LibreOffice is unavailable. Use the supplied native renderer and --native-pdf.')
    if not pdf.is_file() or not pdf.stat().st_size:
        raise ValueError('the Office renderer produced no PDF')
    return pdf, version


def comparable(text):
    text = unicodedata.normalize('NFKC', text)
    return ' '.join(text.split())


def audit_pdf(pdf, count, size, witnesses):
    from pypdf import PdfReader

    pages = PdfReader(pdf).pages
    if len(pages) != count:
        raise ValueError(f'PDF contains {len(pages)} pages but PPTX contains {count} slides')
    for number, page in enumerate(pages, 1):
        actual_size = [float(page.mediabox.width), float(page.mediabox.height)]
        if int(page.get('/Rotate', 0)) % 180:
            actual_size.reverse()
        if any(abs(expected - actual) > 2.0 for expected, actual in zip(size, actual_size)):
            raise ValueError(f'PDF page {number} size {actual_size} differs from native points {size}')
    checked = []
    for raw_number, passages in witnesses.items():
        number = int(raw_number)
        if not 1 <= number <= count or not isinstance(passages, list) or not passages:
            raise ValueError(f'invalid PDF witness list for page {raw_number}')
        visible_text = comparable(pages[number - 1].extract_text() or '')
        for passage in passages:
            if not isinstance(passage, str) or not comparable(passage):
                raise ValueError(f'empty PDF witness on page {number}')
            if comparable(passage) not in visible_text:
                raise ValueError(f'PDF page {number} does not contain required text {passage!r}')
        checked.append(number)
    return sorted(checked)


def rasterize(pdf, directory, count, dpi):
    converter = shutil.which('pdftoppm')
    if converter is None:
        raise ValueError('pdftoppm is required for PDF page previews')
    run([converter, '-png', '-r', dpi, pdf, directory / 'preview'])
    pages = {}
    for path in directory.glob('preview-*.png'):
        match = re.fullmatch(r'preview-(\d+)\.png', path.name)
        if match:
            pages[int(match[1])] = path
    if sorted(pages) != list(range(1, count + 1)):
        raise ValueError('rasterizer did not produce one preview per PDF page')
    return pages


def render(args):
    deck = args.deck.resolve()
    output = args.output.resolve()
    count, size = native_structure(deck)
    if args.count is not None and args.count != count:
        raise ValueError(f'expected {args.count} active slides, found {count}')
    witnesses = load(args.witnesses) if args.witnesses else {}
    if not isinstance(witnesses, dict):
        raise ValueError('witnesses must map PDF page numbers to lists of required passages')
    output.mkdir(parents=True, exist_ok=True)
    pdf_destination = output / 'presentation.pdf'
    previews = output / 'previews'
    deck_digest = sha(deck)
    with tempfile.TemporaryDirectory(dir=output) as stage_path:
        stage = Path(stage_path).resolve()
        if args.native_pdf:
            pdf = stage / 'native.pdf'
            shutil.copyfile(args.native_pdf, pdf)
            version = args.renderer_version
        else:
            pdf, version = office_export(deck, stage, args.renderer)
        checked = audit_pdf(pdf, count, size, witnesses)
        rasterized = rasterize(pdf, stage, count, args.dpi)
        if deck_digest != sha(deck):
            raise ValueError('editable deck changed while it was being rendered')
        previews.mkdir(exist_ok=True)
        pdf.replace(pdf_destination)
        preview_records = []
        for number, path in sorted(rasterized.items()):
            destination = previews / f'slide-{number:03d}.png'
            path.replace(destination)
            preview_records.append({'slide': number, 'path': str(destination), 'sha256': sha(destination)})
        for obsolete in previews.glob('slide-*.png'):
            match = re.fullmatch(r'slide-(\d+)\.png', obsolete.name)
            if match and int(match[1]) > count:
                obsolete.unlink()
    save(output / 'export_record.json', {
        'editable_source': str(deck), 'editable_sha256': deck_digest, 'renderer': version,
        'pdf': str(pdf_destination), 'pdf_sha256': sha(pdf_destination),
        'pages': count, 'points': list(size), 'dpi': args.dpi, 'previews': preview_records,
        'pages_with_verified_pdf_text': checked, 'visual_review': 'pending',
        'provenance': 'caller_supplied_native_export' if args.native_pdf else 'rendered_from_editable_source',
    })
    print(f'{count} slides exported with PDF and PNG previews. Inspect each PNG for layout and legibility.')


def check_result(args):
    case = load(args.case)
    result = load(args.result)
    contract = case['output_contract']
    if not isinstance(contract, (dict, list)) or not all(isinstance(key, str) for key in contract):
        raise ValueError('output_contract must list or map the original field names')
    if not isinstance(result, dict) or result.get('case_id') != case['case_id']:
        raise ValueError('result.json must preserve the exact case_id')
    missing = set(contract).difference(result)
    if missing:
        raise ValueError('result.json is missing required fields: ' + ', '.join(sorted(missing)))
    for supplied in args.artifact:
        path = Path(supplied)
        if not path.is_absolute():
            path = args.result.parent / path
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f'output artifact is missing or empty: {path}')
    print('Verified the original case_id, required field names, and specified artifacts.')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(dest='action', required=True)
    export = actions.add_parser('render')
    export.add_argument('deck', type=Path)
    export.add_argument('output', type=Path)
    export.add_argument('--count', type=int)
    export.add_argument('--dpi', type=int, choices=range(72, 301), default=120, metavar='72..300')
    export.add_argument('--witnesses', type=Path, help='JSON object mapping page number to required text strings')
    export.add_argument('--renderer', choices=('libreoffice', 'powerpoint'), default='libreoffice')
    export.add_argument('--native-pdf', type=Path, help='Register a PDF already exported by the provided native renderer.')
    export.add_argument('--renderer-version', help='Actual renderer name and version for --native-pdf.')
    result = actions.add_parser('check-result')
    result.add_argument('case', type=Path)
    result.add_argument('result', type=Path)
    result.add_argument('--artifact', action='append', default=[])
    args = cli.parse_args()
    if args.action == 'render' and bool(args.native_pdf) != bool(args.renderer_version):
        cli.error('--native-pdf and --renderer-version must be used together')
    try:
        if args.action == 'render':
            render(args)
        else:
            check_result(args)
    except (OSError, ValueError, KeyError, ImportError, BadZipFile, ElementTree.ParseError,
            subprocess.TimeoutExpired) as error:
        cli.exit(2, f'delivery: {error}\n')


if __name__ == '__main__':
    main()
