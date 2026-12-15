#!/usr/bin/env python3
"""Select an audience-specific, timed sequence of evidence-linked slide variants."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import unicodedata


HAN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U000323af]')
SPOKEN_TOKEN = re.compile(r"[^\W_]+(?:[’'.,-][^\W_]+)*", re.UNICODE)
SENTENCE_BREAK = re.compile(r'(?<=[.!?])\s+|(?<=[。！？])|\n+')
STRENGTHS = {'direct', 'derived', 'interpretation', 'uncertain'}


def integer(value, name, minimum):
    if type(value) is not int or value < minimum:
        raise ValueError(f'{name} must be an integer of at least {minimum}')
    return value


def nonempty(data, field):
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'provide nonempty {field}')
    return value.strip()


def evidence_refs(item, sources):
    refs = item['evidence']
    if not isinstance(refs, list) or not refs or any(key not in sources for key in refs):
        raise ValueError(f'{item.get("id", "item")}: evidence must list verified source identifiers')
    return refs


def optional_evidence_refs(item, field, sources, label):
    refs = item.get(field, [])
    if not isinstance(refs, list) or any(not isinstance(key, str) or key not in sources for key in refs):
        raise ValueError(f'{label}: {field} must list known evidence identifiers')
    return refs


def spoken_seconds(notes, word_rate, han_rate):
    """Approximate delivery time for a complete script. Stage time is accounted separately."""
    han_count = len(HAN.findall(notes))
    other_count = len(SPOKEN_TOKEN.findall(HAN.sub(' ', notes)))
    return max(1, math.ceil(60 * (other_count / word_rate + han_count / han_rate)))


def sentences(text):
    return {normalized for sentence in SENTENCE_BREAK.split(text)
            if (normalized := unicodedata.normalize('NFKC', ' '.join(sentence.split()))
                .casefold().rstrip('.!?。！？').rstrip())}


def missing_spoken_text(notes, witnesses):
    observed = sentences(notes)
    return sorted(key for key, expected in witnesses.items() if not sentences(expected) <= observed)


def evaluate_options(slots, sources, word_rate, han_rate):
    choices = []
    for slot in slots:
        name = nonempty(slot, 'id')
        nonempty(slot, 'role')
        mandatory = optional_evidence_refs(slot, 'required_evidence', sources, name)
        mandatory_spoken = optional_evidence_refs(slot, 'required_spoken_evidence', sources, name)
        witnesses = slot.get('spoken_witnesses')
        if witnesses is not None:
            if not isinstance(witnesses, dict) or set(witnesses) != set(mandatory_spoken):
                raise ValueError(f'{name}: spoken_witnesses must cover exactly the required spoken evidence IDs')
            if any(not isinstance(value, str) or len(sentences(value)) != 1 for value in witnesses.values()):
                raise ValueError(f'{name}: give one complete approved spoken sentence per witness')
        witnesses = witnesses or {}
        options = []
        used = set()
        for variant in slot['variants']:
            candidate = nonempty(variant, 'id')
            if candidate in used:
                raise ValueError(f'{name}: duplicate variant ID {candidate}')
            used.add(candidate)
            nonempty(variant, 'claim')
            nonempty(variant, 'rationale')
            citations = list(evidence_refs(variant, sources))
            spoken_refs = optional_evidence_refs(variant, 'spoken_evidence', sources, f'{name}/{candidate}')
            citations.extend(spoken_refs)
            for operation in [*variant.get('text', []), *variant.get('figures', [])]:
                if 'evidence' in operation:
                    citations.extend(evidence_refs(operation, sources))
            priority = integer(variant['priority'], f'{name}/{candidate} priority', 0)
            if priority > 10:
                raise ValueError(f'{name}/{candidate}: priority must be between 0 and 10')
            notes = nonempty(variant, 'notes')
            overhead = integer(variant.get('reading_seconds', 0), f'{name}/{candidate} reading_seconds', 0)
            spoken = spoken_seconds(notes, word_rate, han_rate)
            measured = variant.get('rehearsal')
            delivery = spoken
            if measured is not None:
                if not isinstance(measured, dict):
                    raise ValueError(f'{name}/{candidate}: provide a rehearsal record')
                nonempty(measured, 'locator')
                if measured.get('notes_sha256') != hashlib.sha256(notes.encode('utf-8')).hexdigest():
                    raise ValueError(f'{name}/{candidate}: rehearsal belongs to a different script')
                delivery = integer(measured['spoken_seconds'], f'{name}/{candidate} rehearsed speech', 1)
            minimum = integer(variant.get('minimum_seconds', 1), f'{name}/{candidate} minimum_seconds', 1)
            omitted = sorted(set(mandatory) - set(citations))
            unspoken = sorted(set(mandatory_spoken) - set(spoken_refs))
            missing_text = missing_spoken_text(notes, witnesses)
            options.append({'variant': variant, 'priority': priority, 'source_ids': list(dict.fromkeys(citations)), 'spoken_seconds': spoken,
                            'reading_seconds': overhead, 'seconds': max(minimum, delivery + overhead),
                            'missing_required_evidence': omitted, 'missing_required_spoken_evidence': unspoken,
                            'missing_spoken_text': missing_text,
                            'eligible': not omitted and not unspoken and not missing_text})
        if not any(candidate['eligible'] for candidate in options):
            if witnesses:
                raise ValueError(f'{name}: no variant covers the required evidence and approved spoken sentences')
            if mandatory_spoken:
                raise ValueError(f'{name}: no variant covers both the required evidence and the spoken evidence requirements')
            raise ValueError(f'{name}: no variant covers the required evidence')
        choices.append(options)
    return choices


def allocate(choices, budget):
    """For each reachable time retain the highest priority, with input order breaking exact ties."""
    records = {0: (0, ())}
    for variants in choices:
        next_records = {}
        for total, (priority, selected) in records.items():
            for index, candidate in enumerate(variants):
                finish = total + candidate['seconds']
                if finish <= budget and candidate['eligible']:
                    proposal = priority + candidate['priority'], selected + (index,)
                    current = next_records.get(finish)
                    if current is None or (-proposal[0], proposal[1]) < (-current[0], current[1]):
                        next_records[finish] = proposal
        records = next_records
    if not records:
        minimum = sum(min(c['seconds'] for c in options if c['eligible']) for options in choices)
        raise ValueError(f'evidence-preserving options need {minimum}s; available {budget}s. Shorten the scripts or authorized reading time.')
    total, (_, selected) = min(records.items(), key=lambda entry: (-entry[1][0], entry[0], entry[1][1]))
    return total, selected


def prepare(work_order):
    audience = nonempty(work_order, 'audience')
    objective = nonempty(work_order, 'objective')
    duration = integer(work_order['duration_seconds'], 'duration_seconds', 1)
    reserved = integer(work_order.get('reserve_seconds', 0), 'reserve_seconds', 0)
    if reserved >= duration:
        raise ValueError('reserve_seconds must leave time for the talk')
    slots = work_order['slots']
    if len(slots) != integer(work_order['slide_count'], 'slide_count', 1) or len({s['id'] for s in slots}) != len(slots):
        raise ValueError('provide exactly one uniquely identified role per required slide')
    sources = work_order['sources']
    for source in sources.values():
        for field in ('source', 'locator', 'statement'):
            nonempty(source, field)
        if source['strength'] not in STRENGTHS:
            raise ValueError(f"unrecognized evidence strength {source['strength']}")
    word_rate = integer(work_order.get('words_per_minute', 130), 'words_per_minute', 1)
    han_rate = integer(work_order.get('han_chars_per_minute', 260), 'han_chars_per_minute', 1)
    budget = duration - reserved
    choices = evaluate_options(slots, sources, word_rate, han_rate)
    total, selection = allocate(choices, budget)
    slides, decisions = [], []
    elapsed = 0
    for slot, variants, selected in zip(slots, choices, selection):
        chosen = variants[selected]
        slide = {**chosen['variant'], 'id': slot['id'], 'seconds': chosen['seconds'], 'evidence': chosen['source_ids']}
        slide.pop('spoken_witnesses', None)
        if slot.get('spoken_witnesses'):
            slide['spoken_witnesses'] = slot['spoken_witnesses']
        slides.append(slide)
        elapsed += chosen['seconds']
        alternatives = [{key: candidate[key] for key in ('priority', 'seconds', 'missing_required_evidence',
                                                         'missing_required_spoken_evidence', 'missing_spoken_text')}
                        | {'id': candidate['variant']['id'], 'reason': candidate['variant']['rationale']}
                        for index, candidate in enumerate(variants) if index != selected]
        decisions.append({'slide_id': slot['id'], 'role': slot['role'], 'variant': chosen['variant']['id'],
                          'claim': slide['claim'], 'source_ids': slide['evidence'], 'reason': slide['rationale'],
                          'declared_spoken_source_ids': slide.get('spoken_evidence', []),
                          'required_spoken_source_ids': slot.get('required_spoken_evidence', []),
                          'verified_spoken_sentences': slot.get('spoken_witnesses', {}),
                          'start_seconds': elapsed - chosen['seconds'], 'end_seconds': elapsed,
                          'estimated_spoken_seconds': chosen['spoken_seconds'], 'reading_seconds': chosen['reading_seconds'],
                          'considered_alternatives': alternatives})
        if chosen['variant'].get('rehearsal') is not None:
            decisions[-1]['rehearsal'] = chosen['variant']['rehearsal']
        for record, option in zip(alternatives, (v for i, v in enumerate(variants) if i != selected)):
            if option['variant'].get('rehearsal') is not None:
                record['rehearsal'] = option['variant']['rehearsal']
    questions = []
    slide_ids = {slide['id'] for slide in slides}
    for question in work_order.get('questions', []):
        for field in ('question', 'answer', 'boundary'):
            nonempty(question, field)
        citations = evidence_refs(question, sources)
        suggested = question.get('slide_ids', [])
        if not isinstance(suggested, list) or any(key not in slide_ids for key in suggested):
            raise ValueError('question slide_ids must refer to the planned slides')
        useful = [slide['id'] for slide in slides if set(slide['evidence']) & set(citations)]
        record = {**question, 'slides_with_support': useful}
        unsupported = [sid for sid in suggested if sid not in useful]
        uncovered = [ref for ref in citations if not any(ref in s['evidence'] for s in slides)]
        if unsupported or uncovered or len(citations) > 1:
            record['support_by_source'] = {
                ref: [s['id'] for s in slides if ref in s['evidence']] for ref in citations}
            record['source_only'] = {ref: {'source': sources[ref]['source'], 'locator': sources[ref]['locator']}
                                     for ref in uncovered}
            if unsupported:
                record['unsubstantiated_slide_ids'] = unsupported
            record['slide_ids'] = useful
        questions.append(record)
    deck = {'template': nonempty(work_order, 'template'), 'audience': audience, 'duration_seconds': budget,
            'slide_count': len(slides), 'sources': sources, 'slides': slides}
    review = {'audience': audience, 'objective': objective, 'time_limit_seconds': duration, 'reserved_seconds': reserved,
              'estimated_talk_seconds': total, 'unused_talk_seconds': budget - total,
              'timing_method': {'words_per_minute': word_rate, 'han_chars_per_minute': han_rate,
                                'verification': 'script estimate; measure rehearsal separately'},
              'decisions': decisions, 'questions': questions, 'sources': sources}
    if any(v.get('rehearsal') is not None for s in slots for v in s['variants']):
        review['timing_method']['verification'] = (
            'Recorded speech for each matching rehearsal and rate estimates elsewhere. '
            'Silent reading is added separately subject to the slide minimum.')
    return deck, review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work_order', type=Path)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--decisions', type=Path, required=True)
    args = parser.parse_args()
    if len({args.work_order.resolve(), args.plan.resolve(), args.decisions.resolve()}) != 3:
        parser.error('use separate work order, plan and decisions files')
    try:
        work_order = json.loads(args.work_order.read_text(encoding='utf-8-sig'))
        plan, decisions = prepare(work_order)
        # Resolve the assets against the work order before moving a plan into a different directory.
        origin = args.work_order.resolve().parent
        plan['template'] = str(origin / plan['template'])
        for ref in plan['sources'].values():
            ref['source'] = str(origin / ref['source'])
        for slide in plan['slides']:
            for figure in slide.get('figures', []):
                figure['source'] = str(origin / figure['source'])
        for path, artifact in ((args.plan, plan), (args.decisions, decisions)):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(2, f'agenda: {error}\n')
    print(json.dumps({'slides': plan['slide_count'], 'estimated_talk_seconds': decisions['estimated_talk_seconds'],
                      'reserved_seconds': decisions['reserved_seconds']}))


if __name__ == '__main__':
    main()
