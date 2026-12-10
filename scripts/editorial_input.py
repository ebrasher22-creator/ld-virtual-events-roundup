"""Approved, immutable editorial exchange. No model calls or eligibility delegation."""
import argparse
from datetime import date, datetime
from pathlib import Path
from pipeline import (ROOT, CENTRAL, read, write, dt, target, fingerprint)


POLICY_PATHS = ('config/qualification.yml', 'config/editorial-rules.yml', 'config/branding.yml',
                'templates/linkedin-roundup.md')


def build_input(root=ROOT, day=None, generated_at=None, source_commit=None, *, direct_presentation=False, article=False):
    """Optional ChatGPT Work exchange, derived from the same automated qualification as the GitHub generator."""
    from editorial import compose, evaluate_week, publication_summary, recovery_summary, render_event, sha_file
    from qualification import CHECKS_PATH, load_checks
    from datetime import time as clock
    root=Path(root)
    day=day or datetime.now(CENTRAL).date()
    label=target(day)
    rules=read(root/'config/editorial-rules.yml')
    brand=read(root/'config/branding.yml')
    reference=dt(generated_at) if generated_at else datetime.combine(day,clock(0,0),tzinfo=CENTRAL)
    included,excluded,outcomes=evaluate_week(root,label,reference,datetime.combine(day,clock(0,0),tzinfo=CENTRAL), article=article)
    checks=load_checks(root)
    description_limit = None if article else compose(root, brand, rules, label, included)[0][2]
    by_id = {outcome['event_id']: outcome for outcome in outcomes}
    events=[]
    for e in included:
        price = by_id[e['event_id']]['pricing_label']
        summary = publication_summary(e)
        central=dt(e['start_datetime']).astimezone(CENTRAL)
        originals=sorted({s['raw']['registration_url'] for s in e.get('submissions',[]) if s.get('raw',{}).get('registration_url')})
        events.append(dict(event_id=e['event_id'],record_sha256=fingerprint(e),title=e['title'],organizer=e['organizer'],organizer_url=e.get('organizer_url'),event_url=e['event_url'],
                           start_datetime=e['start_datetime'],end_datetime=e.get('end_datetime'),timezone=e['timezone'],
                           start_central=central.isoformat(),central_timezone=central.tzname(),event_format=e['event_format'],language=e['language'],
                           registration_url=by_id[e['event_id']]['registration_destination'],canonical_registration_url=e['registration_url'],original_registration_urls=originals,
                           summary=summary,summary_grounding=('Exact canonical summary; no additional outcomes inferred.' if summary == e['summary'] else 'Canonical summary with pricing language removed.'),
                           topics=e['topics'],audience=e['audience'],source_urls=e['source_urls'],
                           price_type_original=e['price_type'],cost_original=e.get('cost'),price_label=price,
                           registration_check=checks.get(e['event_id'],{}).get('classification'),
                           required_fact_block=render_event(e,description_limit,True,price,by_id[e['event_id']]['registration_destination']) if not article else None,qualification='automated'))
    period=label.split('_',1)[1].replace('_to_',' to ')
    payload=dict(format_version=2,roundup_identifier=label,as_of=day.isoformat(),required_heading=f'{brand["name"]} | {period}',
                 export_status='ready' if events else 'blocked',blocking_selected_record_count=0,
                 source_versions=dict(canonical_sha256=sha_file(root/'data/canonical-events.json'),registration_checks_sha256=sha_file(root/CHECKS_PATH)),
                 brand=dict(name=brand['name'],audience='Learning and development professionals, instructional designers, learning leaders and people-development practitioners',voice=['professional and conversational','community-centered','credible','specific without sales hype'],suggested_hashtags=brand.get('hashtags',[])),
                 constraints=dict(character_limit=rules['linkedin_max_characters'],maximum_hashtags=3,required_event_count=len(events),
                                  preserve_event_order=True,required_fact_blocks='Copy each block exactly once, in order, with blank lines separating it from other prose.',
                                  original_urls='Use registration_url exactly; no shortened URLs, rewritten paths or extra links.',
                                  creative_scope=['varied audience-centered hook','themes grounded in supplied summaries and topics','brief professional reflection, never invented personal experience','authentic participation CTA'],
                                  factual_prose_rule='Do not repeat or add dates, clock times, timezone tokens, prices, numeric claims or URLs outside the required heading/fact blocks.',
                                  pricing='Pricing appears only inside fact blocks.',
                                  eligibility='Fixed by automated qualification; no additions, omissions, swaps or future-week padding.',
                                  unsupported_claims='No new speakers, guarantees, personal anecdotes, statistics, scarcity, endorsements or outcomes; semantic accuracy still requires human review.',
                                  publication='Human final approval and manual posting only; validation is not publication approval.'),
                 editorial_advisories=dict(below_target=len(events)<rules['target_min'],target_min=rules['target_min'],target_max=rules['target_max'],minimum_is_not_a_gate=True),events=events)
    if source_commit is not None:
        payload.update(source_commit=source_commit, qualified_at=generated_at, publication_pricing_policy=1,
                       qualification_mode='automated_no_per_event_human_approval')
        payload['qualification_recovery'] = recovery_summary(outcomes, len(events))
        payload['qualification_outcomes'] = outcomes
        payload['editorial_advisories']['pricing'] = [
            dict(event_id=e['event_id'], title=e['title'], warnings=[
                warning for warning in by_id[e['event_id']]['warnings']
                if warning in {'pricing_not_listed', 'canonical_price_not_confirmed_on_current_page',
                               'original_pricing_language_omitted_from_description', 'conflicting_pricing_reports'}])
            for e in events if e['price_label'] == 'Pricing not listed'
            or 'original_pricing_language_omitted_from_description' in by_id[e['event_id']]['warnings']
        ]
        payload['source_versions']['policy_sha256'] = {path: sha_file(root / path) for path in POLICY_PATHS}
        for event, canonical in zip(events, included, strict=True):
            event['source_evidence'] = canonical['evidence']
            event['registration_evidence'] = checks[event['event_id']]
    if article:
        from editorial_article import ARTICLE_LIMIT, event_block
        from editorial_presentation import heading_for
        payload.update(format_version=4, required_heading=heading_for(brand['name'], label),
                       constraints=dict(character_limit=ARTICLE_LIMIT, required_event_count=len(events)),
                       qualification_exclusions=excluded)
        for event in events:
            event['required_fact_block'] = event_block(event)
    elif direct_presentation:
        from editorial_presentation import PRESENTATION_PATH, apply_presentation
        presentation_path = root / PRESENTATION_PATH
        specs = read(presentation_path)['events'] if presentation_path.is_file() else {}
        payload = apply_presentation(payload, rules, brand, specs,
                                     [outcome['event_id'] for outcome in outcomes if outcome['eligible']])
        payload['source_versions']['policy_sha256'][PRESENTATION_PATH] = sha_file(presentation_path)
    payload['editorial_input_sha256']=fingerprint(payload)
    return payload


def export_input(root=ROOT, day=None):
    payload=build_input(root,day)
    folder=Path(root)/'weeks'/payload['roundup_identifier']
    write(folder/'editorial-input.json',payload)
    write(folder/'work-submission-template.json',dict(format_version=1,roundup_identifier=payload['roundup_identifier'],editorial_input_sha256=payload['editorial_input_sha256'],full_caption='',compact_caption=''))
    write(Path(root)/'weeks/editorial-current.json',dict(roundup_identifier=payload['roundup_identifier'],as_of=payload['as_of'],export_status=payload['export_status'],editorial_input_path=(folder/'editorial-input.json').relative_to(Path(root)).as_posix(),editorial_input_sha256=payload['editorial_input_sha256'],event_count=len(payload['events']),agent_instructions_path='agents/linkedin-editor-work.md',return_path='editorial-drafts/'+payload['roundup_identifier'].split('/')[1]+'/work-submission.json',publication_approval_status='awaiting_final_human_review'))
    return folder/'editorial-input.json'


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--as-of',type=date.fromisoformat)
    args=parser.parse_args()
    print(export_input(args.root,args.as_of))
