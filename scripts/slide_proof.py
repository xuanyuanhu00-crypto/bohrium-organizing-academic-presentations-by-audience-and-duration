"""Reopen a deck and check the matching page of its real PDF export against the build ledger."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unicodedata

from deck import NS, Package, tag, target


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compact(text):
    return ''.join(unicodedata.normalize('NFKC', text).split()).replace('−', '-').replace('\u00ad', '')


def paragraphs(doc, notes=False):
    for shape in doc.iter(tag('p:sp')):
        ph = shape.find('p:nvSpPr/p:nvPr/p:ph', NS)
        if notes and (ph is None or ph.get('type') != 'body'):
            continue
        for para in shape.findall('p:txBody/a:p', NS):
            text = ''.join(run.text or '' for run in para.iter(tag('a:t'))).strip()
            if text:
                yield text


def export(deck, pdf):
    tool = shutil.which('soffice') or shutil.which('libreoffice')
    if not tool:
        raise ValueError('Office renderer unavailable. Supply an independently exported PDF')
    if pdf.exists():
        raise ValueError('choose an unused PDF path for --render')
    pdf.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=pdf.parent) as temp:
        root = Path(temp).resolve()
        cmd = [tool, '-env:UserInstallation=' + (root/'profile').as_uri(), '--headless',
               '--convert-to', 'pdf:impress_pdf_Export', '--outdir', str(root), str(deck.resolve())]
        result = subprocess.run(cmd, capture_output=True, timeout=160)
        candidate = root/(deck.stem+'.pdf')
        if result.returncode or not candidate.is_file() or not candidate.read_bytes().startswith(b'%PDF'):
            raise ValueError('Office conversion failed. Reopen the deck and inspect the renderer log')
        candidate.replace(pdf)


def pages(pdf):
    try:
        from pypdf import PdfReader
    except ImportError:
        if not shutil.which('pdftotext'):
            raise ValueError('install pypdf or pdftotext to read the exported pages')
        text = subprocess.check_output(['pdftotext', '-layout', '-enc', 'UTF-8', str(pdf.resolve()), '-'],
                                       timeout=50).decode('utf-8')
        result = text.split('\f')
        if not result[-1].strip():
            result.pop()
        return [(t, None) for t in result]
    doc = PdfReader(str(pdf))
    return [(page.extract_text() or '', [float(page.cropbox.width), float(page.cropbox.height)])
            for page in doc.pages]


def check(deck, pdf, ledger, base):
    package = Package(deck)
    audit = json.loads(ledger.read_text(encoding='utf-8-sig'))
    audit = audit.get('page_evidence', audit)
    if audit.get('pptx_sha256') != digest(deck):
        raise ValueError('deck differs from its build ledger. Rebuild or locate the correct revision')
    exported = pages(pdf)
    if len(package.slides) != len(exported) or len(exported) != len(audit['slides']) or len(exported) != audit['expected_slide_count']:
        raise ValueError('slide, ledger and PDF page counts differ')
    failures, unverified, records, checked = [], [], [], {}
    template = base/audit['template']
    if not template.is_file() or digest(template) != audit['template_sha256']:
        failures.append('missing or changed template')
    for position, ((sid, rid, part), (visible, size), row) in enumerate(zip(package.slides, exported, audit['slides']), 1):
        reasons = []
        if part != row['slide_part'] or position != row['position']:
            reasons.append('slide order differs from ledger')
        chain = []
        parent = part
        for relation in ('slideLayout', 'slideMaster', 'theme'):
            parent = package.related(parent, relation)
            if not parent or parent not in package.parts:
                reasons.append('missing ' + relation)
                break
            chain.append(parent)
        if not chain or chain[0] != row['layout']:
            reasons.append('layout differs from plan')
        doc = package.read(part)
        note = package.related(part, 'notesSlide')
        actual_notes = list(paragraphs(package.read(note), True)) if note in package.parts else []
        if not actual_notes or actual_notes[0] == 'Evidence' or note != row['notes_part']:
            reasons.append('missing or mismatched speaker notes')
        if note and note in package.parts and package.related(note, 'slide') != part:
            reasons.append('notes backlink points to a different slide')
        for key in row['evidence']:
            src = audit['source_evidence'][key]
            source = base/src['source']
            if key not in checked:
                checked[key] = dict(source=src['source'], locator=src['locator'],
                                    sha256=digest(source) if source.is_file() else None)
            if not src.get('sha256') or checked[key]['sha256'] != src['sha256']:
                reasons.append('unverified or changed source '+key)
        pictures = {}
        rels = package.relations(part)
        for pic in doc.iter(tag('p:pic')):
            prop = pic.find('p:nvPicPr/p:cNvPr', NS)
            blip = pic.find('p:blipFill/a:blip', NS)
            if prop is not None and blip is not None:
                rel = rels.get(blip.get(tag('r:embed')))
                if rel is not None and rel.get('TargetMode') != 'External':
                    path = target(part, rel.get('Target'))
                    if path in package.parts:
                        pictures[prop.get('id')] = hashlib.sha256(package.parts[path]).hexdigest()
        for pic in row.get('figures', []):
            if pictures.get(str(pic['shape_id'])) != pic['sha256']:
                reasons.append('figure changed '+pic['id'])
        expected = list(paragraphs(doc))
        observed = compact(visible)
        missing = [s for s in expected if compact(s) and compact(s) not in observed]
        if missing:
            reasons.append('native text missing from this PDF page or extracted in a different order')
        if not expected:
            unverified.append(f'page {position}: no native shape text to compare')
        if size is None:
            unverified.append(f'page {position}: physical page size unverified')
        elif any(abs(actual - emu/12700) > 1.5 for actual, emu in zip(size, (package.width,package.height))):
            reasons.append('PDF page size differs from target')
        if reasons:
            failures.append({'page':position,'issues':reasons})
        records.append(dict(page=position,id=row['id'],claim=row['claim'],seconds=row['seconds'],
                            evidence=row['evidence'],native_paragraphs=len(expected),missing_text=missing,
                            native_notes_paragraphs=len(actual_notes),notes_part=note,template_chain=chain,
                            embedded_pictures=len(pictures),pdf_size_pt=size))
    return dict(status='review' if failures or unverified else 'checked',pptx_sha256=digest(deck),pdf_sha256=digest(pdf),
                audit_sha256=digest(ledger),pages=records,sources=checked,issues=failures,unverified=unverified,
                manual_review=['Research meaning, image crops and axis labels', 'Inspect slide previews for collisions, substitutions and contrast'])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('deck','pdf','ledger'):
        p.add_argument(name,type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--base',type=Path,help='directory of the original build plan')
    p.add_argument('--render',action='store_true',help='create a new PDF with LibreOffice')
    opt=p.parse_args()
    try:
        if len({path.resolve() for path in (opt.deck,opt.pdf,opt.ledger,opt.out)}) != 4:
            raise ValueError('use distinct deck, PDF, build ledger and report paths')
        if opt.render:
            export(opt.deck,opt.pdf)
        report=check(opt.deck,opt.pdf,opt.ledger,opt.base or opt.ledger.resolve().parent)
        opt.out.parent.mkdir(parents=True,exist_ok=True)
        opt.out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(dict(status=report['status'],pages=len(report['pages']),issues=len(report['issues']))))
        if report['status']!='checked':
            p.exit(2,'Review the flagged pages and missing checks in the report.\n')
    except (ValueError,KeyError,TypeError,OSError,subprocess.SubprocessError) as error:
        p.exit(2,f'slide_proof: {error}\n')


if __name__=='__main__':
    main()
