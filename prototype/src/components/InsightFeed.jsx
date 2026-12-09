import { useEffect, useState } from 'react';
import { apiRequest } from '../api/client.js';
import './insight-feed.css';

const statuses = {
  profile: '正在生成当日画像',
  profile_failed: '当日画像生成失败',
  generating: '正在根据画像生成洞察',
  failed: '洞察生成失败',
};
const sections = [['场景回顾', 'recap'], ['核心洞察', 'insight'], ['建议方案', 'solution']];

export function InsightFeed({ upload, renderBody }) {
  const [days, setDays] = useState([]);
  const [error, setError] = useState('');
  const [opened, setOpened] = useState(null);
  useEffect(() => {
    let cancelled = false;
    let timer;
    async function poll() {
      try {
        const result = await apiRequest('/daily-insights');
        if (!cancelled) { setDays(result); setError(''); }
      } catch (err) {
        if (!cancelled) setError(err.message);
      }
      if (!cancelled) timer = setTimeout(poll, 4000);
    }
    poll();
    return () => { cancelled = true; clearTimeout(timer); };
  }, [upload]);

  async function retry() {
    try {
      setDays(await apiRequest('/daily-insights/retry', { method: 'POST' }));
    } catch (err) {
      setError(err.message);
    }
  }

  const day = days.find(item => item.revision === opened?.revision);
  const card = day?.cards?.find(item => item.event_id === opened?.eventId);
  if (card) return <article className="insights ins-detail">
    <button className="secondary" onClick={() => setOpened(null)}>返回每日洞察</button>
    <p>{day.date} · {card.scene}</p>
    <h1>{card.title}</h1>
    {sections.map(([title, field]) => <section key={field}><h2>{title}</h2>
      {field === 'recap' && card.scene_hint && <p>{card.scene_hint}</p>}
      {renderBody(card[field])}
    </section>)}
    {card.sources.length > 0 && <section><h2>外部资料</h2><ul>{card.sources.map(source =>
      <li key={source.url}><a href={source.url} target="_blank" rel="noreferrer">{source.title}</a></li>
    )}</ul></section>}
  </article>;

  return <section className="insights" aria-label="每日洞察">
    {error && <p role="alert">{error}</p>}
    {days.map(item => <section key={item.date} className="day-block">
      <div className="date-divider"><b>{item.date}</b></div>
      {item.status !== 'ready' && <p role="status">{statuses[item.status]} {['profile_failed', 'failed'].includes(item.status) &&
        <button className="secondary compact" onClick={retry}>重试</button>}</p>}
      {item.status === 'ready' && item.cards.length === 0 && <p>这一天没有达到选题标准的洞察。</p>}
      {item.cards?.map(entry => <article className="result-card" key={entry.event_id}>
        <span className="scene-badge analysis">{entry.scene}</span><h3>{entry.title}</h3>
        {entry.scene_hint && <p>{entry.scene_hint}</p>}
        <button className="secondary compact" onClick={() => setOpened({ revision: item.revision, eventId: entry.event_id })}>查看洞察 ›</button>
      </article>)}
    </section>)}
  </section>;
}
