import {useEffect, useState} from 'react';
import {apiRequest} from '../api/client.js';

function ProfileBody({markdown}) {
  return markdown.trim().split(/^# /m).filter(Boolean).map(block => {
    const [heading,...lines]=block.trim().split('\n');
    const items=lines.filter(line=>line.startsWith('- '));
    return <section key={heading}><h3>{heading}</h3>{items.length
      ? <ul>{items.map((line,i)=><li key={i}>{line.slice(2)}</li>)}</ul>
      : <p className="profile-slot-empty">暂无已确认信息</p>}</section>;
  });
}

function CopyProfileButton({markdown, date}) {
  const [label, setLabel] = useState('复制');
  useEffect(() => {
    if (label === '复制') return;
    const timer = setTimeout(() => setLabel('复制'), 2500);
    return () => clearTimeout(timer);
  }, [label]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(markdown);
      setLabel('已复制');
    } catch {
      setLabel('复制失败，重试');
    }
  }

  return <button type="button" className="secondary compact profile-copy"
    aria-label={label + ' · ' + date + ' 用户画像'} aria-live="polite"
    onClick={copy}>{label}</button>;
}

export function ProfileTimeline() {
  const [history,setHistory]=useState(null), [error,setError]=useState('');
  const [refresh,setRefresh]=useState(0);
  useEffect(()=>{
    let active=true, timer;
    async function read(){
      try {
        const data=await apiRequest('/daily-insights/profile');
        if (!active) return;
        setHistory(data); setError('');
        timer=setTimeout(read,data.pending.length && !data.error ? 1800 : 7000);
      } catch(e) { if(active) setError(e.message); }
    }
    read();
    return ()=>{active=false;clearTimeout(timer);};
  },[refresh]);
  async function retry(){
    try {await apiRequest('/daily-insights/retry',{method:'POST'});setRefresh(n=>n+1);}
    catch(e){setError(e.message);}
  }
  return <main className="page-container daily-profiles">
    <h1>用户画像</h1>
    {error&&<p role="alert">{error} <button onClick={()=>setRefresh(n=>n+1)}>重新读取</button></p>}
    {history?.error&&<p role="alert">{history.error} <button onClick={retry}>重试生成</button></p>}
    {!history&&!error&&<p role="status">正在读取画像…</p>}
    {!!history?.pending.length&&!history.error&&<p role="status">正在更新 {history.pending.join('、')} 的画像…</p>}
    {history&&!history.days.length&&!history.pending.length&&<section className="panel"><h2>尚无画像</h2><a href="/">上传逐字稿</a></section>}
    {history?.days.map((day,index)=><article key={day.date} className="panel daily-profile">
      <header><h2><time dateTime={day.date}>{day.date}</time></h2>{index===0&&<span>最新画像</span>}<CopyProfileButton markdown={day.markdown} date={day.date}/></header>
      <ProfileBody markdown={day.markdown}/>
      {index===0&&<details><summary>{history.days.length>1?'查看与上一版的改动':'首版画像'}</summary>
        {history.days.length===1?<p>这是最早一份画像。</p>:day.changes.length?<ul>{day.changes.map((c,i)=><li key={i}><strong>{c.kind} · {c.section}</strong>{c.before&&<p>{c.before}</p>}{c.after&&<p>{c.after}</p>}</li>)}</ul>:<p>条目没有变化。</p>}
      </details>}
    </article>)}
  </main>;
}
