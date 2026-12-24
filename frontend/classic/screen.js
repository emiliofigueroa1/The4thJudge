'use strict';
const id = key => document.getElementById(key);
const tabs = Array.from(document.querySelectorAll('[data-view]'));
const base = '/archive';
let release = '', offset = 0, term = '', revision = 0;
const fmt = value => value == null ? '—' : Number(value).toFixed(2);
const make = (tag, text, css) => {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (css) node.className = css;
  return node;
};
function table(headers, rows) {
  const out = make('table');
  for (const [index, line] of [headers, ...rows].entries()) {
    const row = out.insertRow();
    line.forEach(value => row.append(make(index ? 'td' : 'th', value ?? '—')));
  }
  return out;
}
function showError(error) { id('message').textContent = error.message; }
function action(run) {
  return event => {
    event.preventDefault();
    id('message').textContent = '';
    run().catch(showError);
  };
}
async function read(path) {
  const result = await fetch(path, {
    mode:'same-origin', credentials:'omit', cache:'no-store', redirect:'error'
  });
  if (!result.ok) throw Error('Request failed (' + result.status + ').');
  const current = result.headers.get('X-Release-ID');
  if (current && release && current !== release) throw Error('New snapshot available. Reload the page to refresh.');
  if (current) release = current;
  return result.json();
}
function meeting(f) {
  return f.meetings>1 ? 'Meeting '+f.meeting+' of '+f.meetings+' · ' : '';
}
function panel(out, judges, labels) {
  const evidence = judges.evidence || {};
  out.append(make('h3','Judges’ scorecards'));
  if (judges.items.length) {
    out.append(table(['Judge',...labels],judges.items.map(j=>[j.judge,j.first_total,j.second_total])));
  }
  const status = {
    sheet_reviewed:'Checked against the original UFC scorecard',
    compared:'Panel checked against the published totals',
    totals_only:'Final totals only · round scores unavailable',
    single_source:'One source for this panel',
    review:judges.items.length ? 'Totals agree · judge assignments under review' : 'Sources disagree · scorecard held for review',
    unavailable:'No verified scorecard available'
  };
  const note = make('div',null,'evidence');
  note.append(make('small',status[evidence.status] || (judges.items.length ? 'Recorded totals' : 'Scores unavailable')));
  if (evidence.sources?.length) note.append(make('small',evidence.sources.join(' · ')));
  for (const [key,label] of [['sheet','Original UFC card'],['article','UFC results'],['mma','MMA Decisions']]) {
    const href=evidence.links?.[key];
    if (!href) continue;
    const url = new URL(href);
    if (url.protocol!=='https:' || !['ufc.com','www.ufc.com','mmadecisions.com'].includes(url.hostname)) continue;
    const link=make('a',label);
    link.href=url.href; link.target='_blank'; link.rel='noopener noreferrer';
    note.append(link);
  }
  out.append(note);
  if (judges.rounds?.length) {
    const more=make('details');
    more.append(make('summary','Round-by-round judge scores'));
    for (const judge of judges.items) {
      const rows=judges.rounds.filter(r=>r.judge===judge.judge);
      more.append(make('h4',judge.judge),table(['Round',...labels],rows.map(r=>[r.round_no,r.first,r.second])));
    }
    out.append(more);
  }
}
function select(view) {
  tabs.forEach(b => {
    const visible = b.dataset.view === view;
    b.setAttribute('aria-pressed',String(visible));
    id(b.dataset.view).hidden = !visible;
  });
}
async function detail(fight, button) {
  const ticket = ++revision;
  [...id('choices').children].forEach(el => el.setAttribute('aria-pressed',String(el===button)));
  const out = id('detail');
  out.replaceChildren(make('p','Reading round records…'));
  const path = base + '/fights/' + encodeURIComponent(fight.fight_id) + '/';
  const [scored, judges, rounds] = await Promise.all(['statistical-scorecard','judges','rounds'].map(x=>read(path+x)));
  if (ticket!==revision) return;
  const banner = make('div',null,'headline');
  const names = [fight.first_name,fight.second_name];
  const official = fight.first_result==='W'?1:fight.second_result==='W'?2:0;
  const winner = side => side===0?'Draw':names[side-1];
  const v = scored.verdict;
  banner.append(make('div',fight.event+'  /  '+fight.date,'kicker'),make('h2',names.join(' vs. ')),
                make('div',meeting(fight)+fight.division+' · '+fight.method));
  const result=make('div',null,'results');
  for (const [title,text] of [['Official result',winner(official)],
    ['Model verdict',v?winner(v.winner_side)+' · '+Math.max(v.rounds_a,v.rounds_b)+'–'+Math.min(v.rounds_a,v.rounds_b)
       +(v.ties?' · '+v.ties+' even':''):'Unavailable']]) {
    const cell=make('div');
    cell.append(make('div',title,'kicker'),make('strong',text));
    result.append(cell);
  }
  banner.append(result);
  out.replaceChildren(banner);
  if (v && official!==v.winner_side) out.append(make('p','The model and the official result disagree.','different'));
  out.append(make('h3','Model score by round · out of 100'));
  const labels = [names[0],names[1]];
  const results = Array.from({length:fight.end_round},(_,idx)=>idx+1);
  if (v) {
    out.append(table(['Round',...labels],results.map(n=>[n,...scored.fighter_order.map(fid=>
      fmt(scored.items.find(i=>i.round_no===n && i.fighter_id===fid)?.score))])));
    out.append(make('small','Scores use landed strikes, knockdowns, completed takedowns, reversals and control time. Attempts are shown for context only.'));
  } else out.append(make('p','No complete statistical scorecard available.'));
  panel(out,judges,labels);
  out.append(make('h3','Significant strikes · landed / attempted'));
  out.append(table(['Round',...labels],results.map(n=>[n,...[1,2].map(side=>{
    const item=rounds.items.find(i=>i.round_no===n && i.side===side);
    return item ? (item.significant_landed??'—')+' / '+(item.significant_attempted??'—') : '—';
  })])));
}
async function list(start, preferred='') {
  const ticket = ++revision;
  const data = await read(base+'/fights?'+new URLSearchParams({limit:8,offset:start,search:term}));
  if (ticket!==revision) return;
  offset = start;
  id('prev').disabled = !start;
  id('next').disabled = data.next_offset==null;
  id('choices').replaceChildren();
  id('count').textContent = data.total ? (start+1)+'–'+(start+data.items.length)+' of '+data.total+' decisions' : 'No decisions found';
  for (const fight of data.items) {
    const b = make('button',fight.first_name+' / '+fight.second_name);
    b.append(make('small',meeting(fight)+fight.date),make('small',fight.event));
    b.onclick=action(()=>detail(fight,b));
    id('choices').append(b);
  }
  const selected=Math.max(0,data.items.findIndex(f=>f.fight_id===preferred));
  if (data.items.length) await detail(data.items[selected], id('choices').children[selected]);
  else id('detail').replaceChildren();
}
async function rankings() {
  const division = id('division').value.trim() || 'ALL';
  const data=await read(base+'/rankings?limit=25&division='+encodeURIComponent(division));
  id('board').replaceChildren(make('p',division+' · top 25 eligible fighters'),
    data.items.length ? table(['Rank','Fighter','Elo','Bouts'],data.items.map(x=>[x.rank,x.name,fmt(x.rating),x.bouts])) :
    make('p','No ranked fighters for this division.'));
}
async function docs() {
  const spec=await read(base+'/openapi.json');
  const list=id('endpoints');
  list.replaceChildren();
  for (const [path, item] of Object.entries(spec.paths)) {
    const params=(item.get.parameters || []).filter(p=>p.in==='query').map(p=>p.name);
    list.append(make('code','GET '+path),make('p',item.get.description));
    if (params.length) list.lastChild.append(make('small','Query fields · '+params.join(', ')));
  }
}
tabs.forEach(b=>b.onclick=action(async()=>{
  select(b.dataset.view);
  if (b.dataset.view==='ratings') await rankings();
  if (b.dataset.view==='reference') await docs();
}));
id('search').onsubmit=action(async()=>{term=id('term').value.trim();await list(0);});
id('filter').onsubmit=action(rankings);
id('prev').onclick=action(()=>list(Math.max(0,offset-8)));
id('next').onclick=action(()=>list(offset+8));
select('decisions');
const query=new URLSearchParams(location.search);
term=(query.get('search')||'').slice(0,90);
id('term').value=term;
list(0,query.get('fight')).catch(error => {
  id('count').textContent = 'Could not load decisions';
  showError(error);
});
