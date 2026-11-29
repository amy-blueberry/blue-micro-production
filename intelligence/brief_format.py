"""Compact brief blocks; evidence references are selected, never invented."""
from .core import Invalid, text
from .enrichment import citation


def validate(value,evidence,action):
    if not isinstance(value,dict):raise Invalid('Brief blocks must be an object.')
    suitability=value.get('suitability')
    if not isinstance(suitability,dict):raise Invalid('Provide a suitability assessment.')
    verdict=suitability.get('verdict')
    if verdict not in ('clear','adaptable','unsuitable','unverified'):raise Invalid('Invalid suitability verdict.')
    ids=suitability.get('passage_ids',[])
    passages={p['id']:p['text'] for p in evidence.get('passages',[])}
    if not isinstance(ids,list) or len(ids)>5 or any(not isinstance(i,str) or i not in passages for i in ids):raise Invalid('Suitability requires valid evidence passage references.')
    if verdict!='unverified' and not ids:raise Invalid('A suitability judgment needs cited evidence; otherwise use unverified.')
    reason=text(value.get('recommendation_reason'),'Recommendation reason',300)
    if len(reason.split())>25:raise Invalid('Keep the recommendation reason within 25 words.')
    angle=value.get('story_angle')
    if not isinstance(angle,dict):raise Invalid('Provide the four story-angle lines.')
    return dict(schema_version=2,suitability=dict(verdict=verdict,summary=text(suitability.get('summary'),'Suitability summary',500),
        citations=[citation(evidence,i) for i in ids]),
        recommendation=dict(decision={'INVESTIGATE':'PURSUE','WATCH':'PROMISING','REJECT':'DROP'}[action],reason=reason),
        story_angle={k:text(angle.get(k),k,350) for k in ('mechanism','bumpp_application','alternative','unverified')},
        trend_evidence=dict({k:dict(status='not_collected',reason='No connected measurement for this signal.') for k in ('search_interest','video_views','discussion_volume')},article_attention=evidence.get('attention',dict(status='not_collected',reason='Choose Research deeper to collect article attention.'))))
