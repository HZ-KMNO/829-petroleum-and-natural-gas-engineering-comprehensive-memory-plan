import { Download, Upload } from 'lucide-react';
import { useRef, useState } from 'react';
import { exportStudyState, parseStudyState } from '../storage';

export function SettingsPage({ state, onChange }) {
  const inputRef = useRef(null);
  const [message, setMessage] = useState('');

  const importFile = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    try {
      const next = await parseStudyState(file);
      onChange(next);
      setMessage('学习进度已恢复');
    } catch (error) {
      setMessage(error.message);
    } finally {
      event.target.value = '';
    }
  };

  return (
    <section className="page settings-page">
      <header className="page-header"><div><p className="date-label">个人计划</p><h1>计划设置</h1></div></header>

      <section className="settings-section backup-section">
        <div><h2>进度备份</h2><p>换电脑或重装系统前，建议先导出一份</p></div>
        <div className="backup-actions">
          <button className="secondary-button" onClick={() => exportStudyState(state)}><Download size={18} />导出</button>
          <button className="secondary-button" onClick={() => inputRef.current?.click()}><Upload size={18} />导入</button>
          <input className="visually-hidden" type="file" accept="application/json" ref={inputRef} onChange={importFile} />
        </div>
      </section>
      {message && <p className="settings-message">{message}</p>}
    </section>
  );
}
