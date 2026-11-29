"""Read-only review summaries. No provider calls, scheduling or persistent source copies."""
import html
import re
from . import scorecards


def report(store, dataset, filters):
    data = scorecards.evals(store, dataset, filters)
    questions = {q['key']: q for q in data['questions']}
    issues = []
    for issue in data['error_tags'][:3]:
        examples = []
        for row in data['rows']:
            for key, answer in row['answers'].items():
                if answer['value'] == 'no' and issue['tag'] in answer['tags']:
                    examples.append(dict(submission_id=row['id'], finding_id=row['finding_id'],
                        candidate_id=row['candidate_id'], title=row['title'], brief_version=row['brief_version'],
                        question=questions[key]['text'], question_key=key, comment=answer['comment'],
                        reviewer=row['reviewer'], submitted_at=row['created_at'], feed_ids=row['feed_ids']))
        issues.append(dict(issue, examples=examples[:12], total_examples=len(examples),
            source_ids=list(dict.fromkeys(e['submission_id'] for e in examples))))
    models = {}
    for row in data['rows']:
        key = (row.get('provider'),row.get('model'),row.get('prompt_hash'))
        cohort = models.setdefault(key,dict(provider=key[0],model=key[1],prompt_hash=key[2],submissions=0,brief_ids=set(),ready_yes=0,ready_total=0))
        cohort['submissions'] += 1;cohort['brief_ids'].add(row['finding_id'])
        q=next((q for q in data['questions'] if q.get('metric_key')=='overall_pass'),None)
        val=row['answers'][q['key']]['value'] if q else None
        if val in ('yes','no'):cohort['ready_total']+=1;cohort['ready_yes']+=val=='yes'
    cohorts=[]
    for cohort in models.values():
        cohort['briefs']=len(cohort.pop('brief_ids'));cohorts.append(cohort)
    return dict(evaluations=data,issues=issues,cohorts=cohorts,generated_at=store.clock(),filters={k:v for k,v in filters.items() if k in ('version_id','feed','reviewer','from','to','model','prompt_hash')},
        comparison_note='These are different reviewed briefs, not a controlled model experiment. Differences may reflect titles, sources, reviewers or lessons as well as the model.')


def markdown(result):
    data=result['evaluations']
    # Plain quoted blocks prevent supplied reviewer text from becoming document markup.
    def quote(value):
        escaped=re.sub(r'([\\`*_[\]{}()#+.!|>~-])',r'\\\1',html.escape(str(value or ''),quote=False))
        return '\n'.join('> '+line for line in escaped.splitlines())
    lines=['# Research quality review', '', 'Generated: '+result['generated_at'],
        'Scorecard version: '+data['version_id'], '', '## Scope',
        '\n'.join(k+': '+str(v) for k,v in result['filters'].items()),
        '', f"{data['counts']['submissions']} submissions · {data['counts']['briefs']} brief versions · {data['counts']['titles']} titles.",
        data['note'], '', '## Priorities']
    if not result['issues']:lines+=['No recurring issues can be identified from the completed reviews in this selection.']
    for issue in result['issues']:
        lines+=['',quote(issue['tag']),f"{issue['briefs']} affected brief versions · {issue['answers']} failed answers."]
        for e in issue['examples']:
            lines += ['',quote(e['title']+' · v'+str(e['brief_version'])),quote(e['question']),quote(e['comment']),
                'Review: https://intelligence.bumpp.gg/#title='+e['candidate_id']+'&brief='+e['finding_id']]
        if issue['total_examples']>len(issue['examples']):lines.append('Examples shown: '+str(len(issue['examples']))+' of '+str(issue['total_examples']))
    lines+=['','## Next action','Use the linked feedback to revise individual briefs or propose a scoped editorial lesson. A proposed lesson affects no research until explicitly approved.','',result['comparison_note'],'','This report is generated on request from retained records. It is not a scheduled message and does not train a model.']
    return '\n'.join(lines)+'\n'
