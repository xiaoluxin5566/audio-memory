import { useState } from 'react';
import { apiRequest } from '../api/client.js';

export function DailyTranscriptUpload({ onUploaded }) {
  const [selection, setSelection] = useState(null);
  const [date, setDate] = useState('');
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState('');

  function select(file) {
    setStatus('');
    if (!file || !/\.(txt|md)$/i.test(file.name)) {
      setSelection(null);
      if (file) setStatus('请选择 TXT 或 Markdown 逐字稿。');
      return;
    }
    setSelection({ file, id: crypto.randomUUID() });
    const match = file.name.match(/(20\d{2})[-_.](\d{1,2})[-_.](\d{1,2})/);
    setDate(match ? [match[1], match[2].padStart(2, '0'), match[3].padStart(2, '0')].join('-') : '');
  }

  async function upload(event) {
    event.preventDefault();
    if (!selection || busy) return;
    setBusy(true);
    setStatus('');
    try {
      const content = await selection.file.text();
      await apiRequest(`/daily-insights/transcripts/${selection.id}`, {
        method: 'PUT', body: JSON.stringify({ date, content }),
      });
      setStatus('逐字稿已上传，正在生成画像和每日洞察。');
      event.target.reset();
      setSelection(null);
      setDate('');
      onUploaded(selection.id);
    } catch (error) {
      setStatus(error.message);
    } finally {
      setBusy(false);
    }
  }

  return <form className="panel upload-panel" onSubmit={upload}>
    <div className="panel-title"><strong>上传逐字稿</strong></div>
    <label>逐字稿文件<input type="file" accept=".txt,.md,text/plain,text/markdown" required disabled={busy}
      onChange={event => select(event.target.files[0])} /></label>
    <label>录音日期<input type="date" value={date} onChange={event => setDate(event.target.value)} required disabled={busy} /></label>
    <button className="primary full" disabled={busy || !selection || !date}>{busy ? '正在上传…' : '生成画像与洞察'}</button>
    {status && <p role="status">{status}</p>}
  </form>;
}
